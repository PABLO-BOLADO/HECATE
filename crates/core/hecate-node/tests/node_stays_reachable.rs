//! A node stays reachable: idle sockets do not hold it, and a dead peer does not hold a request.
//!
//! # The two defects
//!
//! * A connection that sent nothing kept one of the 32 permits of the ingress for ever. Thirty-two
//!   of them and the node answered nobody, `/health` included: any host on the network could
//!   take a node out with thirty-two idle sockets.
//! * Before forwarding to its only candidate, a node probes it. The probe waited the whole
//!   forward timeout, 60 s, and its failure was not counted: the circuit breaker never opened on
//!   that path, so every request to a dead peer paid the probe again.
//!
//! # The instrument
//!
//! A real node, raw sockets that connect and send nothing, and a peer that accepts connections
//! and never answers. Each test measures **time to an answer**.

#![allow(clippy::unwrap_used, clippy::expect_used)]

mod bis_comun;

use std::time::{Duration, Instant};

use bis_comun::{arrancar, completar, salud};
use tokio::io::AsyncReadExt;

/// The number of connections the ingress serves at once (`MAX_CONCURRENT_REQUESTS`).
const PERMITS: usize = 32;

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn idle_connections_are_told_to_go_and_the_node_answers_again() {
    let nodo = arrancar("cell-a", "model-a", &["--read-timeout-ms", "400"], &[]).await;

    // Every permit taken by a socket that says nothing.
    let mut ociosas = Vec::with_capacity(PERMITS);
    for _ in 0..PERMITS {
        ociosas.push(
            tokio::net::TcpStream::connect(nodo.ingress)
                .await
                .expect("connect"),
        );
    }
    tokio::time::sleep(Duration::from_millis(100)).await;
    let (estado, _) = salud(nodo.ingress, Duration::from_secs(5))
        .await
        .expect("a saturated node still answers that it is saturated");
    assert_eq!(estado, 503, "all the permits are held by idle sockets");

    // After the read timeout the idle sockets are answered 408 and let go.
    tokio::time::sleep(Duration::from_millis(700)).await;
    let (estado, informe) = salud(nodo.ingress, Duration::from_secs(5))
        .await
        .expect("the node answers again");
    assert_eq!(
        estado, 200,
        "DEFECT REPRODUCED if this is 503: the idle sockets still hold the node: {informe}"
    );

    // And each idle client was told why, instead of being dropped in silence.
    let mut respuesta = Vec::new();
    let leido = tokio::time::timeout(
        Duration::from_secs(5),
        ociosas[0].read_to_end(&mut respuesta),
    )
    .await;
    assert!(leido.is_ok(), "the idle connection was closed by the node");
    let texto = String::from_utf8_lossy(&respuesta);
    assert!(texto.starts_with("HTTP/1.1 408"), "{texto}");
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_peer_that_never_answers_does_not_hold_the_request_for_the_forward_timeout() {
    // A peer that accepts the connection and then says nothing, for as long as the test lives.
    let mudo = tokio::net::TcpListener::bind("127.0.0.1:0")
        .await
        .expect("bind");
    let direccion = mudo.local_addr().expect("address");
    tokio::spawn(async move {
        let mut abiertas = Vec::new();
        while let Ok((flujo, _)) = mudo.accept().await {
            abiertas.push(flujo);
        }
    });
    let semilla = format!("silent=http://{direccion},model-silent");
    let nodo = arrancar("cell-a", "model-a", &["--ingress-seed", &semilla], &[]).await;

    let cuerpo = serde_json::json!({ "prompt": "Anything.", "model_id": "model-silent" });
    let inicio = Instant::now();
    let (estado, valor) = completar(nodo.ingress, &cuerpo, Duration::from_secs(30))
        .await
        .expect("the node answers that the peer is not there");
    let tardo = inicio.elapsed();
    assert!(estado >= 500, "{estado}: {valor}");
    assert!(
        tardo < Duration::from_secs(10),
        "DEFECT REPRODUCED: the request waited {tardo:?} for a peer that never answers; the \
         probe has two seconds"
    );

    // The failed probe counts: after the threshold (3) the peer is set aside and the node says so.
    for _ in 0..3 {
        let _ = completar(nodo.ingress, &cuerpo, Duration::from_secs(30)).await;
    }
    let (_, informe) = salud(nodo.ingress, Duration::from_secs(5))
        .await
        .expect("/health");
    let apartados = informe["peers_degraded"].to_string();
    assert!(
        apartados.contains("silent"),
        "DEFECT REPRODUCED: four probes without an answer and the peer is not degraded: {informe}"
    );
}
