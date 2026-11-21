//! D3: a node that serves TLS can be reached by its peers, or is refused with a reason.
//!
//! # The defect
//!
//! The server knows it speaks TLS. The client that builds the URL of a peer always wrote
//! `http://`, and the HTTP client refused any `https://` URL. So:
//!
//! * a peer declared with an `https://` seed made the node **refuse to start**;
//! * a peer that serves TLS and was learnt any other way was spoken to in plain HTTP, and the
//!   answer —"this port speaks TLS: use https://"— came back to the client as if its own request
//!   were malformed.
//!
//! Forwarding, peer queries, cancellation and metrics against that node all went the same way.
//! With one machine nobody saw it; with a second one the first thing an operator does is turn
//! TLS on.
//!
//! # What these tests can and cannot say (R10, R15)
//!
//! `medido_en: un_proceso`. Both nodes run on this machine and talk over the loopback, with a
//! certificate the test generates. That proves the scheme is carried, the handshake is done and
//! the certificate is verified against the configured authority. It does **not** prove TLS
//! between two real hosts: no name resolution, no clock skew between machines, no certificate
//! issued for another host's address. The command that would measure that is in
//! `docs/operations/decisiones-v102bis.md`.

#![allow(clippy::unwrap_used, clippy::expect_used)]

mod bis_comun;

use std::path::{Path, PathBuf};
use std::time::Duration;

use bis_comun::{Nodo, arrancar, completar, directorio, intentar_arrancar, salud};

const PLAZO: Duration = Duration::from_secs(20);

/// A self-signed certificate for the loopback, and its key.
fn certificado(dir: &Path) -> (PathBuf, PathBuf) {
    let par =
        rcgen::generate_simple_self_signed(vec!["localhost".to_owned(), "127.0.0.1".to_owned()])
            .expect("generate the certificate");
    let cert = dir.join("par.crt");
    let clave = dir.join("par.key");
    std::fs::write(&cert, par.cert.pem()).expect("write the certificate");
    std::fs::write(&clave, par.key_pair.serialize_pem()).expect("write the key");
    (cert, clave)
}

/// A peer that serves its ingress over TLS.
async fn par_con_tls(cert: &Path, clave: &Path) -> Nodo {
    arrancar(
        "par-tls",
        "modelo-tls",
        &[
            "--tls-cert",
            cert.to_str().expect("utf-8"),
            "--tls-key",
            clave.to_str().expect("utf-8"),
        ],
        &[],
    )
    .await
}

/// Asks the origin for the peer's model and returns the reply.
async fn reenviar(origen: &Nodo) -> (u16, serde_json::Value) {
    let cuerpo = serde_json::json!({
        "prompt": "bis102: a question for the TLS peer",
        "model_id": "modelo-tls",
    });
    completar(origen.ingress, &cuerpo, PLAZO)
        .await
        .expect("the origin answers")
}

/// The scheme comes from configuration: an `https://` seed and the authority to verify it.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn un_par_declarado_con_https_se_alcanza() {
    let dir = directorio("esquema-https");
    let (cert, clave) = certificado(&dir);
    let par = par_con_tls(&cert, &clave).await;
    let semilla = format!(
        "par-tls=https://127.0.0.1:{},modelo-tls",
        par.ingress.port()
    );
    let origen = intentar_arrancar(
        "origen",
        "modelo-a",
        &[
            "--mock-backend",
            "--ingress-seed",
            &semilla,
            "--peer-ca",
            cert.to_str().expect("utf-8"),
        ],
        &[],
    )
    .await;
    let origen = match origen {
        Ok(origen) => origen,
        Err(motivo) => panic!(
            "DEFECT REPRODUCED: a node cannot be told that its peer serves TLS; it refuses to \
             start: {motivo}"
        ),
    };

    let (estado, valor) = reenviar(&origen).await;
    println!(
        "bis102: forward to an https peer -> {estado}, served by {}",
        valor["served_by"]
    );
    assert_eq!(estado, 200, "{valor}");
    assert_eq!(valor["forwarded"], serde_json::json!(true), "{valor}");
    assert_eq!(valor["served_by"], serde_json::json!("par-tls"), "{valor}");
}

/// The scheme learnt from the peer itself: declared as `http://`, it answers that it speaks TLS.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn un_par_que_contesta_que_habla_tls_se_alcanza_por_https() {
    let dir = directorio("esquema-aprendido");
    let (cert, clave) = certificado(&dir);
    let par = par_con_tls(&cert, &clave).await;
    // What a node knows of a peer it did not learn from an `https://` seed: host and port.
    let semilla = format!("par-tls=http://127.0.0.1:{},modelo-tls", par.ingress.port());
    let origen = intentar_arrancar(
        "origen",
        "modelo-a",
        &[
            "--mock-backend",
            "--ingress-seed",
            &semilla,
            "--peer-ca",
            cert.to_str().expect("utf-8"),
        ],
        &[],
    )
    .await
    .unwrap_or_else(|motivo| panic!("DEFECT REPRODUCED: `--peer-ca` is not understood: {motivo}"));

    let (estado, valor) = reenviar(&origen).await;
    println!("bis102: forward to a peer that turned out to speak TLS -> {estado}: {valor}");
    assert!(
        estado == 200 && valor["served_by"] == serde_json::json!("par-tls"),
        "DEFECT REPRODUCED: the peer serves TLS, the node spoke plain HTTP to it, and the client \
         got {estado}: {valor}"
    );
    // And the second request does not pay for the discovery again.
    let (estado, valor) = reenviar(&origen).await;
    assert_eq!(estado, 200, "{valor}");
}

/// Without an authority to verify the peer, the node starts and refuses the forward **saying
/// why**. It does not blame the client's request, and it does not count a failure of the peer:
/// the peer is healthy, this node is not configured to trust it.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn sin_autoridad_el_par_con_tls_se_rechaza_con_su_motivo() {
    let dir = directorio("esquema-sin-ca");
    let (cert, clave) = certificado(&dir);
    let par = par_con_tls(&cert, &clave).await;
    let semilla = format!(
        "par-tls=https://127.0.0.1:{},modelo-tls",
        par.ingress.port()
    );
    let origen = intentar_arrancar(
        "origen",
        "modelo-a",
        &["--mock-backend", "--ingress-seed", &semilla],
        &[],
    )
    .await
    .unwrap_or_else(|motivo| {
        panic!(
            "DEFECT REPRODUCED: a peer that serves TLS keeps this node from starting at all: \
             {motivo}"
        )
    });

    let (estado, valor) = reenviar(&origen).await;
    let texto = valor.to_string();
    println!("bis102: forward to an https peer without --peer-ca -> {estado}: {texto}");
    assert_eq!(estado, 502, "refused, and as this node's problem: {texto}");
    assert!(
        texto.contains("--peer-ca") && texto.contains("TLS"),
        "the refusal names the cause and the flag that fixes it: {texto}"
    );
    let (_, informe) = salud(origen.ingress, PLAZO).await.expect("/health");
    assert!(
        informe["peers_degraded"]
            .as_object()
            .is_some_and(serde_json::Map::is_empty),
        "a peer this node cannot verify is not a failed peer: {}",
        informe["peers_degraded"]
    );
    assert_eq!(
        informe["tissue"]["peer_tls_verification"],
        serde_json::json!(false),
        "and the node says it cannot verify TLS peers"
    );
}

/// A run of requests to a peer that serves TLS pays a handful of handshakes, not one each: the
/// connection between two cells is kept under TLS as it is without it.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn una_tanda_hacia_un_par_con_tls_no_paga_un_handshake_por_peticion() {
    let dir = directorio("tls-guardada");
    let (cert, clave) = certificado(&dir);
    let par = par_con_tls(&cert, &clave).await;
    let semilla = format!(
        "par-tls=https://127.0.0.1:{},modelo-tls",
        par.ingress.port()
    );
    let origen = intentar_arrancar(
        "origen",
        "modelo-a",
        &[
            "--mock-backend",
            "--ingress-seed",
            &semilla,
            "--peer-ca",
            cert.to_str().expect("utf-8"),
        ],
        &[],
    )
    .await
    .expect("the origin starts");
    let coste = |informe: &serde_json::Value| {
        (
            informe["peer_connections"]["tls_handshakes"]
                .as_u64()
                .unwrap_or(u64::MAX),
            informe["peer_connections"]["tls_reused"]
                .as_u64()
                .unwrap_or(0),
        )
    };
    let (estado, valor) = reenviar(&origen).await;
    assert_eq!(estado, 200, "{valor}");
    let (_, antes) = salud(origen.ingress, PLAZO).await.expect("/health");
    for _ in 0..20 {
        let (estado, valor) = reenviar(&origen).await;
        assert_eq!(estado, 200, "{valor}");
        assert_eq!(valor["served_by"], serde_json::json!("par-tls"), "{valor}");
    }
    let (_, despues) = salud(origen.ingress, PLAZO).await.expect("/health");
    let (handshakes, reused) = (
        coste(&despues).0.saturating_sub(coste(&antes).0),
        coste(&despues).1.saturating_sub(coste(&antes).1),
    );
    println!("twenty forwards over TLS: {handshakes} handshakes, {reused} on a kept connection");
    assert!(
        handshakes <= 4 && reused >= 16,
        "ONE EACH: twenty requests to a TLS peer made {handshakes} handshakes and {reused} went \
         on a kept connection: {despues}"
    );
}

/// A node announces itself to a peer that serves TLS and the peer takes the announcement: the
/// gossip goes through the client of the peers, not as plain HTTP to a port that speaks TLS.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn un_par_con_tls_oye_el_anuncio_de_gossip() {
    let dir = directorio("gossip-tls");
    let (cert, clave) = certificado(&dir);
    let par = arrancar(
        "par-tls",
        "modelo-tls",
        &[
            "--tls-cert",
            cert.to_str().expect("utf-8"),
            "--tls-key",
            clave.to_str().expect("utf-8"),
            "--gossip-ingest",
        ],
        &[],
    )
    .await;
    // The peer is known by host and port only, as a peer learnt from the network is.
    let semilla = format!("par-tls=http://127.0.0.1:{},modelo-tls", par.ingress.port());
    let origen = intentar_arrancar(
        "origen",
        "modelo-a",
        &[
            "--mock-backend",
            "--ingress-seed",
            &semilla,
            "--peer-ca",
            cert.to_str().expect("utf-8"),
            "--gossip-emit",
            "--gossip-interval-ms",
            "200",
        ],
        &[],
    )
    .await
    .expect("the origin starts");
    let mut ultimo = serde_json::Value::Null;
    for _ in 0..100 {
        let (_, informe) = salud(origen.ingress, PLAZO).await.expect("/health");
        ultimo = informe["gossip"].clone();
        if ultimo["taken"].as_u64().is_some_and(|taken| taken >= 2) {
            return;
        }
        tokio::time::sleep(Duration::from_millis(100)).await;
    }
    panic!(
        "DEFECT REPRODUCED: the peer serves TLS and never took an announcement of this node: \
         {ultimo}"
    );
}
