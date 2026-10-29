//! Un nodo se cae, vuelve con **otra** dirección, y la cabeza lo reencuentra.
//!
//! # Qué se comprueba
//!
//! El gossip es la única vía por la que un nodo aprende de otro sin que se lo digan al arrancar.
//! Hasta la `v3.3.0` estaba probado que un anuncio **registra** a un par, pero no que una segunda
//! vida del mismo nodo —mismo `node_id`, otro puerto— **sustituya** la dirección vieja. Ese es el
//! caso que se da de verdad: un contenedor que se reprograma, un proceso que se reinicia con
//! `:0`, una máquina que cambia de IP en DHCP.
//!
//! El test hace lo siguiente:
//!
//! 1. Levanta la cabeza **A** (modelo `ncm-chat`) y el par **B** (modelo `ncm-math`). A conoce a B
//!    sólo porque B se lo anuncia por gossip; no hay `--ingress-seed` de B en A.
//! 2. Pide `ncm-math`: la respuesta tiene que venir de B (`served_by == "nodo-b"`, `forwarded`).
//! 3. **Mata B.**
//! 4. Levanta **B′** con el mismo `node_id` y **puertos nuevos**, anunciándose a A.
//! 5. Pide `ncm-math` otra vez y espera a que vuelva a contestar B.
//!
//! Que el paso 5 devuelva `200` **prueba por sí solo** que A aprendió la dirección nueva: el puerto
//! viejo está muerto, así que una respuesta correcta no puede venir de la entrada antigua del
//! registro.
//!
//! # Dos desviaciones del ticket, y por qué
//!
//! * **El intervalo de gossip es de 200 ms, no de 5 s.** El ticket decía «espera 30 segundos (el
//!   intervalo de gossip por defecto)»; el valor por defecto real es **5000 ms**
//!   (`--gossip-interval-ms`, `main.rs`). El test usa 200 ms para no tardar medio minuto en algo
//!   que se mide igual, y la espera se hace **sondeando** en vez de durmiendo: en cuanto A
//!   aprende, el test sigue. El mecanismo probado es el mismo; lo único que cambia es cuánto se
//!   espera.
//! * **`--peer-failure-threshold 0`.** Con el umbral por omisión (3), tres peticiones fallidas
//!   seguidas apartan al par treinta segundos (`PEER_DEMOTION_COOLDOWN`) y el test mediría el
//!   cortacircuitos en vez del gossip. Con `0` el cortacircuitos queda desactivado y lo que se
//!   mide es sólo el reencuentro. El cortacircuitos tiene sus propias pruebas en `ingress.rs`.

#![allow(clippy::unwrap_used, clippy::expect_used)]

use std::net::SocketAddr;
use std::process::{Child, Command, Stdio};
use std::time::{Duration, Instant};

use tokio::io::{AsyncReadExt, AsyncWriteExt};

/// Periodo de anuncio de gossip en el test. Ver la cabecera: el valor por omisión es 5000 ms.
const INTERVALO_MS: u64 = 200;
/// Cuánto se espera a que A reencuentre a B′. Generoso: el anuncio tarda 200 ms, y lo que se mide
/// es que ocurre, no cuándo.
const ESPERA_MAXIMA: Duration = Duration::from_secs(20);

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

impl Nodo {
    /// Mata el proceso y espera a que el sistema lo recoja.
    fn matar(&mut self) {
        let _ = self.child.kill();
        let _ = self.child.wait();
    }
}

/// Un nodo con su ingress en un puerto libre. `extra` se añade tal cual a la línea de órdenes.
async fn arrancar(node_id: &str, modelo: &str, extra: &[String]) -> Nodo {
    let puerto = mesh_worker_net::testing::free_port();
    let listen: SocketAddr = format!("127.0.0.1:{puerto}").parse().expect("direccion");
    let puerto_ingress = mesh_worker_net::testing::free_port();
    let ingress: SocketAddr = format!("127.0.0.1:{puerto_ingress}")
        .parse()
        .expect("direccion del ingress");
    let child = Command::new(env!("CARGO_BIN_EXE_hecate-node"))
        .arg("serve")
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

/// Una petición HTTP cruda. Devuelve `(estado, cuerpo)`.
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
    let (cabeceras, cuerpo) = texto.split_once("\r\n\r\n").unwrap_or((&texto, ""));
    let estado = cabeceras
        .split_whitespace()
        .nth(1)
        .and_then(|codigo| codigo.parse().ok())
        .unwrap_or(0);
    (estado, cuerpo.to_owned())
}

/// Pide `ncm-math` a la cabeza. `Ok(json)` si contestó `200`.
async fn pedir_matematicas(cabeza: SocketAddr) -> Result<serde_json::Value, (u16, String)> {
    let (estado, cuerpo) = pedir(
        cabeza,
        "POST",
        "/v1/completions",
        r#"{"prompt":"resuelve la integral de x","model_id":"ncm-math"}"#,
    )
    .await;
    if estado != 200 {
        return Err((estado, cuerpo));
    }
    Ok(serde_json::from_str(&cuerpo).expect("la respuesta es JSON"))
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn un_par_que_vuelve_con_otra_direccion_es_reencontrado_por_gossip() {
    // --- A: la cabeza. No sabe nada de B hasta que B se anuncie. ---
    let nodo_a = arrancar(
        "nodo-a",
        "ncm-chat",
        &[
            "--gossip-ingest".to_owned(),
            "--peer-failure-threshold".to_owned(),
            "0".to_owned(),
        ],
    )
    .await;

    // --- B: el par. Sólo conoce a A porque se lo decimos con `--ingress-seed`, y a partir de ahí
    // se anuncia él solo cada `INTERVALO_MS`. ---
    let semilla_a = format!("nodo-a=http://{}", nodo_a.ingress);
    let args_b = vec![
        "--gossip-emit".to_owned(),
        "--gossip-ingest".to_owned(),
        "--gossip-interval-ms".to_owned(),
        INTERVALO_MS.to_string(),
        "--ingress-seed".to_owned(),
        semilla_a.clone(),
        "--peer-failure-threshold".to_owned(),
        "0".to_owned(),
    ];
    let mut nodo_b = arrancar("nodo-b", "ncm-math", &args_b).await;

    // --- 1. Antes de matar nada: A tiene que reenviar a B. Se sondea porque el anuncio tarda un
    // periodo en llegar y dormir un número fijo haría el test o lento o frágil. ---
    let primer_contacto = esperar_respuesta(nodo_a.ingress, "nodo-b").await;
    assert_eq!(
        primer_contacto["served_by"], "nodo-b",
        "la primera respuesta tiene que venir de B: {primer_contacto}"
    );
    assert_eq!(
        primer_contacto["forwarded"],
        serde_json::Value::Bool(true),
        "y tiene que estar reenviada, no servida en local: {primer_contacto}"
    );

    // --- 2. B muere. Sus dos puertos dejan de escuchar. ---
    nodo_b.matar();

    // --- 3. B′: **mismo** `node_id`, puertos nuevos, y se anuncia otra vez. Éste es el caso que
    // el test existe para probar: el registro tiene una entrada para `nodo-b` con la dirección
    // vieja, y el anuncio nuevo tiene que reemplazarla. ---
    let nodo_b_prima = arrancar("nodo-b", "ncm-math", &args_b).await;
    let arranque_del_reencuentro = Instant::now();
    assert_ne!(
        nodo_b_prima.ingress, nodo_b.ingress,
        "B′ tiene que escuchar en otro puerto, o el test no probaría nada"
    );

    // --- 4. A reencuentra a B′. `served_by == "nodo-b"` y `200` sobre un puerto nuevo: el puerto
    // viejo está muerto, así que la respuesta no puede venir de la entrada antigua. ---
    let reencuentro = esperar_respuesta(nodo_a.ingress, "nodo-b").await;
    eprintln!(
        "gossip · reencuentro en {:.0} ms desde que B′ escuchaba (intervalo {INTERVALO_MS} ms)",
        arranque_del_reencuentro.elapsed().as_secs_f64() * 1000.0
    );
    assert_eq!(
        reencuentro["served_by"], "nodo-b",
        "A tiene que volver a enrutar a nodo-b tras el anuncio: {reencuentro}"
    );
    assert_eq!(
        reencuentro["forwarded"],
        serde_json::Value::Bool(true),
        "y por reenvío, no en local: {reencuentro}"
    );

    // Y la cabeza lo cuenta en `/v1/metrics`: hay al menos un par con ingress vivo. Es el gauge
    // que un operador miraría, y sin esta comprobación el test diría «A reenrutó» sin decir si A
    // sabe que el par existe.
    let (estado, cuerpo) = pedir(nodo_a.ingress, "GET", "/v1/metrics", "").await;
    assert_eq!(estado, 200);
    let metricas: serde_json::Value = serde_json::from_str(&cuerpo).expect("métricas en JSON");
    assert!(
        metricas["peers_alive"].as_u64().unwrap_or_default() >= 1,
        "la cabeza tiene que ver al par reencontrado: {metricas}"
    );
}

/// Sondea hasta que la cabeza conteste `200` **desde** `esperado`.
///
/// Se espera a `200` y no a «que B esté en el registro» porque un registro puede tener la entrada
/// y la dirección seguir siendo la vieja: lo que prueba el reencuentro es la respuesta.
async fn esperar_respuesta(cabeza: SocketAddr, esperado: &str) -> serde_json::Value {
    let arranque = Instant::now();
    let mut ultimo_error = String::from("sin intentos");
    while arranque.elapsed() < ESPERA_MAXIMA {
        match pedir_matematicas(cabeza).await {
            Ok(cuerpo) if cuerpo["served_by"] == esperado => return cuerpo,
            Ok(cuerpo) => ultimo_error = format!("contestó otro nodo: {cuerpo}"),
            Err((estado, cuerpo)) => ultimo_error = format!("{estado}: {cuerpo}"),
        }
        tokio::time::sleep(Duration::from_millis(100)).await;
    }
    panic!(
        "tras {} s la cabeza no enrutó a {esperado}: {ultimo_error}",
        ESPERA_MAXIMA.as_secs()
    );
}
