//! Dos máquinas, simuladas en un solo host: latencias distintas y especialidades distintas.
//!
//! # Qué se puede y qué no se puede simular
//!
//! `docs/operations/two-machines-test.md` describe cómo medir en dos máquinas físicas y **no se ha
//! ejecutado**: no hay segunda máquina. Lo que sí se puede hacer —y es lo que hace este fichero—
//! es montar la misma **topología lógica** en un host, con lo que la v3.4.0 desbloqueó: declarar
//! en `--ingress-seed` la skill y la latencia de cada par.
//!
//! Lo que se mide aquí: que el enrutado **respeta** la especialidad declarada y usa la latencia
//! declarada para desempatar. Lo que **no** se mide: la red real, hardware distinto, la contención
//! entre procesos en kernels separados, ni la varianza de un enlace. Los números de latencia de
//! este test son del andamio en loopback, no del cable.
//!
//! # La topología
//!
//! ```text
//!   cabeza (ncm-chat, skill:chat, latencia 0 por ser local)
//!     ├── par-code  ncm-code  skill:code  latencia declarada 50 ms
//!     └── par-math  ncm-math  skill:math  latencia declarada 10 ms
//! ```
//!
//! **La latencia está puesta al revés a propósito.** `par-code` declara ser cinco veces más lento
//! que `par-math`. Si el enrutado eligiera por latencia —que es lo que hace entre pares cuando no
//! hay skill que los distinga— una consulta de código acabaría en `par-math`, que declara otra
//! especialidad. Que acabe en `par-code` es la prueba de que **la especialidad manda sobre la
//! latencia**, y es lo que la `v3.4.0` hizo declarable desde la línea de órdenes.
//!
//! # Trampa documentada: el experto local gana lo que puede atender
//!
//! La cabeza tiene motor (`--mock-backend`). Su experto local declara `chat`, así que una consulta
//! de código **no** le casa y se reenvía; pero una consulta sin clasificar (sin palabra clave de
//! ninguna lista) tampoco lleva skill, el local sí casa y gana por `LOCAL_PREFERENCE_MS = 0`. Por
//! eso la tanda «general» se queda **entera** en la cabeza, y no es un fallo: es el orden que el
//! proyecto declara. Si se quisiera que también saliera, habría que apagar el motor local.
//!
//! Sin declarar la skill del modelo propio, la cabeza habría ganado **las tres** tandas: lo
//! comprobó este mismo test en su primera versión, y está anotado porque es el error que comete
//! quien monte esta topología esperando ver reenvíos.

#![allow(clippy::unwrap_used, clippy::expect_used)]

use std::net::SocketAddr;
use std::process::{Child, Command, Stdio};
use std::time::{Duration, Instant};

use tokio::io::{AsyncReadExt, AsyncWriteExt};

/// Consultas por categoría.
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
    let child = Command::new(env!("CARGO_BIN_EXE_hecate-node"))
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
        .stderr(Stdio::null())
        .spawn()
        .expect("arranca hecate-node serve");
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

async fn pedir(direccion: SocketAddr, metodo: &str, ruta: &str, cuerpo: &str) -> (u16, String) {
    let mut flujo = tokio::net::TcpStream::connect(direccion)
        .await
        .expect("conecta al ingress");
    let peticion = if metodo == "GET" {
        format!("{metodo} {ruta} HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n")
    } else {
        format!(
            "{metodo} {ruta} HTTP/1.1\r\nHost: localhost\r\nContent-Length: {}\r\n\
             Content-Type: application/json\r\nConnection: close\r\n\r\n{cuerpo}",
            cuerpo.len()
        )
    };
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

/// Una consulta sin modelo explícito, para que la skill pueda elegir y no sólo filtrar.
async fn consultar(direccion: SocketAddr, prompt: &str) -> (u16, serde_json::Value) {
    let cuerpo = serde_json::json!({ "prompt": prompt }).to_string();
    let (estado, texto) = pedir(direccion, "POST", "/v1/completions", &cuerpo).await;
    let valor = serde_json::from_str(&texto).unwrap_or(serde_json::Value::Null);
    (estado, valor)
}

fn percentil(ordenadas: &[f64], p: f64) -> f64 {
    if ordenadas.is_empty() {
        return 0.0;
    }
    let indice = ((ordenadas.len() as f64 - 1.0) * p).round() as usize;
    ordenadas[indice.min(ordenadas.len() - 1)]
}

/// Resumen de una tanda: a quién fue cada consulta y cuánto tardó.
struct Tanda {
    nombre: &'static str,
    destinos: std::collections::BTreeMap<String, usize>,
    latencias: Vec<f64>,
    exitos: usize,
}

impl Tanda {
    fn p50(&self) -> f64 {
        let mut ordenadas = self.latencias.clone();
        ordenadas.sort_by(f64::total_cmp);
        percentil(&ordenadas, 0.50)
    }

    fn p95(&self) -> f64 {
        let mut ordenadas = self.latencias.clone();
        ordenadas.sort_by(f64::total_cmp);
        percentil(&ordenadas, 0.95)
    }
}

/// Lanza `PETICIONES` consultas con ese prompt y resume a quién fueron.
async fn medir(cabeza: SocketAddr, nombre: &'static str, prompt: &str) -> Tanda {
    let mut destinos: std::collections::BTreeMap<String, usize> = std::collections::BTreeMap::new();
    let mut latencias = Vec::with_capacity(PETICIONES);
    let mut exitos = 0usize;
    for _ in 0..PETICIONES {
        let arranque = Instant::now();
        let (estado, valor) = consultar(cabeza, prompt).await;
        latencias.push(arranque.elapsed().as_secs_f64() * 1000.0);
        // `forwarded` dice si se resolvió reenviando; `served_by` quién contestó de verdad.
        let destino = if estado == 200 {
            exitos += 1;
            valor
                .get("served_by")
                .and_then(|v| v.as_str())
                .unwrap_or("?")
                .to_owned()
        } else {
            format!("error-{estado}")
        };
        *destinos.entry(destino).or_insert(0) += 1;
    }
    Tanda {
        nombre,
        destinos,
        latencias,
        exitos,
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn dos_maquinas_simuladas_reenrutan_por_especialidad_declarada() {
    // --- Los dos "pares": cada uno con su modelo, como si fueran dos máquinas. ---
    let par_code = arrancar("par-code", "ncm-code", &[]).await;
    let par_math = arrancar("par-math", "ncm-math", &[]).await;

    // --- La cabeza. Declara su propia especialidad y, por par, la de cada vecino. ---
    //
    // El formato es el que añadió el ticket 1:
    //   `id=url[,modelo][,skill:valor][,latencia:ms]`
    let semilla_code = format!(
        "par-code=http://{},ncm-code,skill:code,latencia:50",
        par_code.ingress
    );
    let semilla_math = format!(
        "par-math=http://{},ncm-math,skill:math,latencia:10",
        par_math.ingress
    );
    let cabeza = arrancar(
        "cabeza",
        "ncm-chat",
        &[
            // La cabeza también declara la suya: `chat`. Sin esto el experto local sería de
            // propósito general y ganaría **todas** las consultas, incluida la de código.
            "--skill".to_owned(),
            "ncm-chat=chat".to_owned(),
            "--ingress-seed".to_owned(),
            semilla_code,
            "--ingress-seed".to_owned(),
            semilla_math,
            "--skill-top-k".to_owned(),
            "1".to_owned(),
            "--replicated-read-fanout".to_owned(),
            "1".to_owned(),
            "--discovery-wait-ms".to_owned(),
            "0".to_owned(),
        ],
    )
    .await;

    // --- Lo que el nodo cree que es cada par: la prueba de que la semilla llegó. ---
    let (estado, cuerpo) = pedir(cabeza.ingress, "GET", "/health", "").await;
    assert_eq!(estado, 200);
    let salud: serde_json::Value = serde_json::from_str(&cuerpo).expect("/health es JSON");
    let skills_por_par = salud["peer_skills"]
        .as_object()
        .expect("`/health` publica las skills por par");
    assert_eq!(
        skills_por_par.get("par-code").and_then(|v| v.as_str()),
        Some("code"),
        "la skill de par-code tiene que llegar al nodo: {salud}"
    );
    assert_eq!(
        skills_por_par.get("par-math").and_then(|v| v.as_str()),
        Some("math"),
        "la skill de par-math también: {salud}"
    );

    // Calentamiento: la primera petición a cada par paga la conexión y no representa nada.
    let _ = consultar(cabeza.ingress, "escribe una funcion en rust").await;
    let _ = consultar(cabeza.ingress, "resuelve la integral de x").await;

    // --- Las tres tandas. Los prompts se eligen por las palabras clave del clasificador. ---
    let codigo = medir(
        cabeza.ingress,
        "code",
        "escribe una funcion en rust que ordene una lista",
    )
    .await;
    let matematicas = medir(
        cabeza.ingress,
        "math",
        "calcula la derivada de x al cuadrado",
    )
    .await;
    // Sin palabra clave de ninguna lista: el clasificador devuelve `None`.
    let general = medir(cabeza.ingress, "general", "hola, que tal estas").await;

    for tanda in [&codigo, &matematicas, &general] {
        println!(
            "dos maquinas · {:8} · exitos {}/{} · p50 {:.2} ms · p95 {:.2} ms · destinos {:?}",
            tanda.nombre,
            tanda.exitos,
            PETICIONES,
            tanda.p50(),
            tanda.p95(),
            tanda.destinos
        );
    }

    for tanda in [&codigo, &matematicas, &general] {
        assert_eq!(
            tanda.exitos, PETICIONES,
            "las {PETICIONES} consultas de {} tienen que responder 200: {:?}",
            tanda.nombre, tanda.destinos
        );
    }

    // --- Lo que el ticket esperaba, comprobado tal cual: la especialidad decide. ---
    //
    // Ésta es la mitad que sí demuestra lo que la v3.4.0 desbloqueó. **La latencia está en contra**:
    // `par-code` declara 50 ms y `par-math` declara 10 ms, así que si el router eligiera por
    // latencia una consulta de código acabaría en `par-math`. Sin `skill:code` en la semilla,
    // `par-code` sería de propósito general y esta aserción no podría pasar.
    assert_eq!(
        codigo.destinos.get("par-code"),
        Some(&PETICIONES),
        "las consultas de código tienen que ir a par-code pese a declararse 5x más lento: {:?}",
        codigo.destinos
    );
    assert!(
        !codigo.destinos.contains_key("par-math"),
        "y nunca a par-math, que declara otra especialidad aunque sea más rápido: {:?}",
        codigo.destinos
    );
    assert_eq!(
        matematicas.destinos.get("par-math"),
        Some(&PETICIONES),
        "las de matemáticas tienen que ir a par-math: {:?}",
        matematicas.destinos
    );
    assert!(
        !matematicas.destinos.contains_key("par-code"),
        "y nunca a par-code: {:?}",
        matematicas.destinos
    );

    // --- Y lo que el ticket daba por supuesto y NO es así: el local gana lo general. ---
    //
    // Sin clasificar, la consulta no lleva skill, el experto local **sí** casa y gana por
    // `LOCAL_PREFERENCE_MS = 0`. La latencia declarada de los pares (10 y 50 ms) no cambia eso:
    // sólo desempata entre pares. Se publica el número en vez de afirmar lo que el ticket suponía.
    assert_eq!(
        general.destinos.get("cabeza"),
        Some(&PETICIONES),
        "las consultas sin clasificar se quedan en local, que es el nodo más rápido: {:?}",
        general.destinos
    );
}
