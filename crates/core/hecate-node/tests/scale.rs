//! Diez nodos a la vez: lo que el README afirma y hasta ahora nadie había medido.
//!
//! # La premisa del ticket era parcialmente falsa
//!
//! El ticket pedía «10 procesos con latencias simuladas distintas (10 ms, 20 ms, …, 100 ms)». Eso
//! no se puede hacer desde la línea de órdenes: `--ingress-seed` sólo lleva `id=url[,modelo]`, y
//! `IngressSeed` en `main.rs` no tiene campo de latencia. Un par declarado a mano entra al registro
//! con el modelo que se le diga y **sin** `latency_ms`, así que el router le asigna
//! [`UNKNOWN_PEER_LATENCY_MS`] a todos por igual.
//!
//! Lo que sí se puede medir —y es lo que mide este fichero— es **diez procesos reales con modelos
//! distintos**, cien peticiones repartidas entre los nueve pares, y la latencia y la tasa de éxito
//! de esa cadena. Lo que no se mide es una flota heterogénea en latencia, y se dice en el documento
//! en vez de inventar los números.
//!
//! # Por qué modelos distintos y no nueve copias iguales
//!
//! Porque el router es **determinista**: con nueve pares idénticos, el desempate es por latencia
//! (igual), luego por identificador, luego por nodo, así que las cien peticiones irían todas al
//! mismo par y ocho procesos estarían de adorno. Eso no mediría escala, mediría un `if`.
//! Dándoles modelos distintos y pidiendo cada modelo por turno se ejercitan los diez procesos.
//!
//! # Qué mide, entonces
//!
//! El coste de un ingress que tiene que elegir entre nueve vecinos vivos y hablar con cada uno por
//! HTTP en loopback: selección, serialización, conexión y respuesta. No mide el cómputo del modelo
//! (el motor es `--mock-backend`) ni una red real.

#![allow(clippy::unwrap_used, clippy::expect_used)]

use std::net::SocketAddr;
use std::process::{Child, Command, Stdio};
use std::time::{Duration, Instant};

use tokio::io::{AsyncReadExt, AsyncWriteExt};

/// Pares que se levantan además de la cabeza.
const PARES: usize = 9;
/// Pares del test de veinte. Diecinueve pares y una cabeza son veinte procesos.
const PARES_VEINTE: usize = 19;
/// Especialistas que se reclutan por consulta en el test de veinte.
const TOP_K: usize = 3;
/// Peticiones de la muestra.
const PETICIONES: usize = 100;

struct Nodo {
    child: Child,
    ingress: SocketAddr,
}

impl Drop for Nodo {
    fn drop(&mut self) {
        let _ = self.child.kill();
        let _ = self.child.wait();
    }
}

async fn arrancar(node_id: &str, modelo: &str, extra: &[String]) -> Nodo {
    let puerto = mesh_worker_net::testing::free_port();
    let listen: SocketAddr = format!("127.0.0.1:{puerto}").parse().expect("direccion");
    let puerto_ingress = mesh_worker_net::testing::free_port();
    let ingress: SocketAddr = format!("127.0.0.1:{puerto_ingress}")
        .parse()
        .expect("direccion del ingress");
    let mut comando = Command::new(env!("CARGO_BIN_EXE_hecate-node"));
    comando
        .arg("serve")
        // The single-expert path is what is tested here; a node answers as a tissue unless
        // told otherwise.
        .arg("--tissue")
        .arg("off")
        .arg("--node-id")
        .arg(node_id)
        .arg("--model")
        .arg(modelo)
        .arg("--listen")
        .arg(listen.to_string())
        .arg("--ingress")
        .arg(ingress.to_string())
        .arg("--layers")
        .arg("0-11")
        .arg("--mock-backend")
        .arg("--no-guard")
        .arg("--no-discovery")
        .args(extra)
        .stdout(Stdio::null())
        .stderr(Stdio::null());
    let child = comando.spawn().expect("arranca hecate-node serve");
    esperar_escucha(ingress).await;
    Nodo { child, ingress }
}

async fn esperar_escucha(direccion: SocketAddr) {
    for _ in 0..600 {
        if tokio::net::TcpStream::connect(direccion).await.is_ok() {
            return;
        }
        tokio::time::sleep(Duration::from_millis(10)).await;
    }
    panic!("el puerto {direccion} no aceptó conexiones");
}

/// Una petición de completions. Devuelve `(estado, cuerpo)`.
async fn pedir(direccion: SocketAddr, modelo: &str, prompt: &str) -> (u16, String) {
    let mut flujo = tokio::net::TcpStream::connect(direccion)
        .await
        .expect("conecta al ingress");
    let cuerpo = format!("{{\"prompt\":\"{prompt}\",\"model_id\":\"{modelo}\"}}");
    let peticion = format!(
        "POST /v1/completions HTTP/1.1\r\nHost: localhost\r\nContent-Length: {}\r\n\
         Content-Type: application/json\r\nConnection: close\r\n\r\n{cuerpo}",
        cuerpo.len()
    );
    flujo.write_all(peticion.as_bytes()).await.expect("escribe");
    let mut buffer = Vec::new();
    let mut trozo = [0u8; 8192];
    loop {
        let leido = tokio::time::timeout(Duration::from_secs(20), flujo.read(&mut trozo))
            .await
            .expect("responde en 20 s")
            .expect("lee");
        if leido == 0 {
            break;
        }
        buffer.extend_from_slice(&trozo[..leido]);
    }
    let texto = String::from_utf8_lossy(&buffer).into_owned();
    let (cabeceras, cuerpo) = texto.split_once("\r\n\r\n").unwrap_or((&texto, ""));
    let estado = cabeceras
        .split_whitespace()
        .nth(1)
        .and_then(|codigo| codigo.parse().ok())
        .unwrap_or(0);
    (estado, cuerpo.to_owned())
}

fn percentil(ordenadas: &[f64], p: f64) -> f64 {
    if ordenadas.is_empty() {
        return 0.0;
    }
    // Vecino más cercano, no interpolación: con 100 muestras la diferencia es despreciable y el
    // número que se publica es una medida real, no un promedio de dos medidas.
    let indice = ((ordenadas.len() as f64 - 1.0) * p).round() as usize;
    ordenadas[indice.min(ordenadas.len() - 1)]
}

/// Diez procesos, cien peticiones repartidas entre nueve pares.
///
/// Imprime p50, p95 y la tasa de éxito. El test sólo exige que las cien respondan: una comparación
/// de latencias entre un nodo y diez en loopback mide el andamio, no el diseño, y ya se dijo lo
/// mismo en `tests/pipeline.rs`.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn diez_nodos_atienden_cien_peticiones_repartidas() {
    // Los nueve pares, cada uno con su modelo, para que el router tenga que distinguirlos.
    let mut pares = Vec::new();
    for i in 0..PARES {
        pares.push(arrancar(&format!("par-{i:02}"), &format!("ncm-p{i}"), &[]).await);
    }

    // La cabeza los conoce por semilla: `--ingress-seed id=url,modelo`. Sin el modelo, el par no
    // es destino (el router necesita saber qué sirve).
    let mut semillas = Vec::new();
    for (i, par) in pares.iter().enumerate() {
        semillas.push(format!("par-{i:02}=http://{},ncm-p{i}", par.ingress));
    }
    let mut extra = Vec::new();
    for semilla in &semillas {
        extra.push("--ingress-seed".to_owned());
        extra.push(semilla.clone());
    }
    let cabeza = arrancar("cabeza", "ncm-chat", &extra).await;

    // Calentamiento: la primera petición a cada par paga la conexión y no representa nada.
    for i in 0..PARES {
        let _ = pedir(cabeza.ingress, &format!("ncm-p{i}"), "calentamiento").await;
    }

    let mut latencias = Vec::with_capacity(PETICIONES);
    let mut exitos = 0usize;
    let mut destinos = std::collections::BTreeSet::new();
    for n in 0..PETICIONES {
        let modelo = format!("ncm-p{}", n % PARES);
        let arranque = Instant::now();
        let (estado, cuerpo) = pedir(cabeza.ingress, &modelo, "cuanto es 2 + 2").await;
        latencias.push(arranque.elapsed().as_secs_f64() * 1000.0);
        if estado == 200 {
            exitos += 1;
            if let Ok(valor) = serde_json::from_str::<serde_json::Value>(&cuerpo)
                && let Some(nota) = valor.get("routing_note").and_then(|v| v.as_str())
            {
                destinos.insert(nota.to_owned());
            }
        }
    }
    let mut ordenadas = latencias.clone();
    ordenadas.sort_by(f64::total_cmp);
    let p50 = percentil(&ordenadas, 0.50);
    let p95 = percentil(&ordenadas, 0.95);
    println!(
        "escala · {} nodos · {} peticiones · exitos {}/{} · p50 {p50:.2} ms · p95 {p95:.2} ms",
        PARES + 1,
        PETICIONES,
        exitos,
        PETICIONES
    );
    assert_eq!(
        exitos, PETICIONES,
        "las {PETICIONES} peticiones tienen que responder 200"
    );
    assert!(
        p50 > 0.0 && p95 >= p50,
        "las latencias tienen que ser medibles y p95 no puede ser menor que p50: p50 {p50} p95 {p95}"
    );
    // La cabeza tiene que haber estado eligiendo entre vecinos distintos: si un solo destino
    // contestara todo, el test mediria un `if` y no un enrutado entre diez procesos.
    assert!(
        destinos.len() >= PARES,
        "las peticiones no se repartieron entre los {PARES} pares: solo {} destinos distintos",
        destinos.len()
    );
}

/// Veinte procesos y `--skill-top-k 3`: veinte nodos, tres especialistas por consulta.
///
/// # Qué cambia respecto del test de diez
///
/// No es «el mismo test con más nodos». En el de diez cada petición **nombra** el modelo que quiere,
/// así que el router elige un destino y el coste es un reenvío. Aquí la petición **no** nombra
/// modelo: se clasifica la skill del prompt (`resolve_skill`, heurística léxica → `code`), el
/// operador ha declarado `--skill` para cada modelo remoto, y con `--skill-top-k 3` el ingress
/// recluta tres especialistas distintos y celebra una carrera. Es el camino completo —clasificar,
/// seleccionar, reclutar, correr y quedarse con la primera respuesta— sobre veinte procesos.
///
/// # Por qué los tres reclutados son alcanzables sin gossip
///
/// Porque `--skill modelo=skill` en la cabeza marca los modelos **remotos** por nombre:
/// `build_registry` etiqueta cada experto remoto con la skill que el operador declaró para su
/// modelo. Sin esas declaraciones el router no sabría que `ncm-p7` es de código y no reclutaría a
/// nadie; el test no dependería de un anuncio ni de mDNS, que es lo que lo hace determinista.
///
/// # El p95 y el punto de ruptura
///
/// El ticket pedía documentar el punto de ruptura si el p95 superaba los 100 ms. Con el
/// `--mock-backend` el motor no genera texto: lo que se mide es el andamio. Si sale por encima de
/// 100 ms, lo que se documenta es el andamio; si el motor fuera real, el número no diría nada de
/// esto.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn veinte_nodos_atienden_cien_peticiones_con_tres_especialistas() {
    // Los diecinueve pares, cada uno con su modelo.
    let mut pares = Vec::new();
    for i in 0..PARES_VEINTE {
        pares.push(arrancar(&format!("par-{i:02}"), &format!("ncm-p{i}"), &[]).await);
    }

    // La cabeza: semillas (id=url,modelo) y, además, la skill de **cada** modelo remoto. El
    // vocabulario es del operador y vive en la cabeza; los pares no necesitan saberlo.
    let mut extra = Vec::new();
    for (i, par) in pares.iter().enumerate() {
        extra.push("--ingress-seed".to_owned());
        extra.push(format!("par-{i:02}=http://{},ncm-p{i}", par.ingress));
        extra.push("--skill".to_owned());
        extra.push(format!("ncm-p{i}=code"));
    }
    extra.push("--skill".to_owned());
    extra.push("ncm-chat=chat".to_owned());
    extra.push("--skill-top-k".to_owned());
    extra.push(TOP_K.to_string());
    // El fan-out replicado se deja en 1: esta prueba mide reclutamiento por skill, no la carrera
    // entre réplicas del mismo modelo, que ya tiene su propia prueba.
    extra.push("--replicated-read-fanout".to_owned());
    extra.push("1".to_owned());
    extra.push("--discovery-wait-ms".to_owned());
    extra.push("0".to_owned());
    let cabeza = arrancar("cabeza", "ncm-chat", &extra).await;

    // # El calentamiento es la medida de los veinte procesos
    //
    // La primera petición a cada par paga la conexión y por eso no entra en las latencias, pero **sí
    // se cuenta**: es la unica prueba de que los diecinueve pares estan vivos y responden. Antes se
    // descartaba con `let _ =`, y entonces el test decia medir veinte procesos sin comprobar que
    // existieran.
    let mut pares_vivos = 0usize;
    for i in 0..PARES_VEINTE {
        let (estado, _) = pedir(cabeza.ingress, &format!("ncm-p{i}"), "calentamiento").await;
        if estado == 200 {
            pares_vivos += 1;
        }
    }
    assert_eq!(
        pares_vivos, PARES_VEINTE,
        "solo respondieron {pares_vivos} de {PARES_VEINTE} pares: sin los diecinueve vivos este \
         test no mide veinte procesos"
    );

    // `funcion` y `rust` están en la lista de `CODE_KEYWORDS`: la consulta se clasifica como
    // `code`, que es lo que activa el selector por skill. Sin modelo explícito, para que la skill
    // pueda elegir en vez de filtrar.
    let mut latencias = Vec::with_capacity(PETICIONES);
    let mut exitos = 0usize;
    let mut reclutados = std::collections::BTreeSet::new();
    for _ in 0..PETICIONES {
        let arranque = Instant::now();
        let (estado, cuerpo) =
            pedir_sin_modelo(cabeza.ingress, "escribe una funcion en rust").await;
        latencias.push(arranque.elapsed().as_secs_f64() * 1000.0);
        if estado == 200 {
            exitos += 1;
            if let Ok(valor) = serde_json::from_str::<serde_json::Value>(&cuerpo) {
                if let Some(modelos) = valor["skill_moe_models"].as_array() {
                    for modelo in modelos {
                        if let Some(nombre) = modelo.as_str() {
                            reclutados.insert(nombre.to_owned());
                        }
                    }
                }
                assert_eq!(
                    valor["skill_moe"].as_u64(),
                    Some(u64::try_from(TOP_K).expect("TOP_K cabe en u64")),
                    "cada consulta tiene que reclutar {TOP_K} especialistas: {valor}"
                );
            }
        }
    }
    let mut ordenadas = latencias.clone();
    ordenadas.sort_by(f64::total_cmp);
    let p50 = percentil(&ordenadas, 0.50);
    let p95 = percentil(&ordenadas, 0.95);
    let p99 = percentil(&ordenadas, 0.99);
    println!(
        "escala · {} nodos · top-k {TOP_K} · {} peticiones · exitos {exitos}/{} · p50 {p50:.2} ms · p95 {p95:.2} ms · p99 {p99:.2} ms",
        PARES_VEINTE + 1,
        PETICIONES,
        PETICIONES
    );
    assert_eq!(
        exitos, PETICIONES,
        "las {PETICIONES} peticiones tienen que responder 200"
    );
    // # Por que aqui se afirma `== TOP_K` y no `> TOP_K`
    //
    // La version anterior pedia mas de tres modelos distintos en cien consultas, con el argumento de
    // que «si solo aparecen tres, el test mide la misma terna cien veces». El argumento era bueno y
    // la conclusion falsa: **el selector es determinista**. `route()` no recibe semilla por peticion,
    // asi que con los diecinueve pares declarando `code` y sin latencias que los separen, las cien
    // consultas devuelven **el mismo trio**, y eso es el comportamiento disenado, no un fallo.
    //
    // Lo que si hay que exigir es que el trio sea real: tres modelos **distintos**, y todos entre los
    // diecinueve declarados. Que los veinte procesos se ejerciten lo garantiza el calentamiento, que
    // ahora se cuenta y se comprueba arriba. Afirmar `> TOP_K` habria dejado el test en rojo por una
    // propiedad que el sistema nunca prometio.
    assert_eq!(
        reclutados.len(),
        TOP_K,
        "cada consulta tiene que reclutar {TOP_K} modelos distintos y recluto {}: {reclutados:?}",
        reclutados.len()
    );
    for modelo in &reclutados {
        let declarado = (0..PARES_VEINTE).any(|i| format!("ncm-p{i}") == *modelo);
        assert!(
            declarado,
            "se recluto «{modelo}», que no es ninguno de los diecinueve modelos declarados"
        );
    }
}

/// Pide sin nombrar modelo, que es como la skill puede elegir en vez de filtrar.
async fn pedir_sin_modelo(direccion: SocketAddr, prompt: &str) -> (u16, String) {
    let mut flujo = tokio::net::TcpStream::connect(direccion)
        .await
        .expect("conecta al ingress");
    let cuerpo = format!("{{\"prompt\":\"{prompt}\"}}");
    let peticion = format!(
        "POST /v1/completions HTTP/1.1\r\nHost: localhost\r\nContent-Length: {}\r\n\
         Content-Type: application/json\r\nConnection: close\r\n\r\n{cuerpo}",
        cuerpo.len()
    );
    flujo.write_all(peticion.as_bytes()).await.expect("escribe");
    let mut buffer = Vec::new();
    let mut trozo = [0u8; 8192];
    loop {
        let leido = tokio::time::timeout(Duration::from_secs(20), flujo.read(&mut trozo))
            .await
            .expect("responde en 20 s")
            .expect("lee");
        if leido == 0 {
            break;
        }
        buffer.extend_from_slice(&trozo[..leido]);
    }
    let texto = String::from_utf8_lossy(&buffer).into_owned();
    let (cabeceras, resto) = texto.split_once("\r\n\r\n").unwrap_or((&texto, ""));
    let estado = cabeceras
        .split_whitespace()
        .nth(1)
        .and_then(|codigo| codigo.parse().ok())
        .unwrap_or(0);
    (estado, resto.to_owned())
}
