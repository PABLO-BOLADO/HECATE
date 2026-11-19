//! A tissue with a token answers its own cells and its own callers, and nobody else.
//!
//! # The defect
//!
//! `POST /v1/completions` asked for nothing. Any host that could reach the port could spend the
//! node's compute, and through it the compute of every peer it forwards to; `/health` and the
//! metrics told the same stranger the whole topology.
//!
//! # What is measured
//!
//! Real nodes started with `--token`, driven over raw HTTP:
//!
//! * without the token, with a wrong one, and with the right one;
//! * `/health` without the token says the node is alive and nothing else;
//! * a node forwards to a peer that shares the token, and is turned away by one that does not;
//! * `hecate-node ask` presents the token from `--token` and from the environment.

#![allow(clippy::unwrap_used, clippy::expect_used)]

mod bis_comun;

use std::net::SocketAddr;
use std::process::Command;
use std::time::Duration;

use bis_comun::arrancar;
use tokio::io::{AsyncReadExt, AsyncWriteExt};

const PLAZO: Duration = Duration::from_secs(60);
const SECRET: &str = "s3cret-of-the-tissue";

/// One HTTP request with an optional bearer token. Returns the status and the parsed body.
async fn pedir(
    nodo: SocketAddr,
    metodo: &str,
    ruta: &str,
    cuerpo: Option<&serde_json::Value>,
    token: Option<&str>,
) -> (u16, serde_json::Value) {
    let cuerpo = cuerpo.map(ToString::to_string).unwrap_or_default();
    let credencial = token.map_or_else(String::new, |token| {
        format!("Authorization: Bearer {token}\r\n")
    });
    let peticion = format!(
        "{metodo} {ruta} HTTP/1.1\r\nHost: {nodo}\r\nContent-Length: {}\r\n\
         Content-Type: application/json\r\n{credencial}Connection: close\r\n\r\n{cuerpo}",
        cuerpo.len()
    );
    let trabajo = async {
        let mut flujo = tokio::net::TcpStream::connect(nodo).await.expect("connect");
        flujo.write_all(peticion.as_bytes()).await.expect("write");
        let mut crudo = Vec::new();
        flujo.read_to_end(&mut crudo).await.expect("read");
        String::from_utf8_lossy(&crudo).into_owned()
    };
    let texto = tokio::time::timeout(PLAZO, trabajo)
        .await
        .expect("the node answers");
    let (cabeceras, cuerpo) = texto.split_once("\r\n\r\n").expect("an HTTP reply");
    let estado = cabeceras
        .split_whitespace()
        .nth(1)
        .and_then(|estado| estado.parse().ok())
        .expect("a status");
    (estado, serde_json::from_str(cuerpo).unwrap_or_default())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn every_route_asks_for_the_token_and_health_only_says_alive() {
    let nodo = arrancar("cell-a", "model-a", &["--token", SECRET], &[]).await;
    let chat = serde_json::json!({ "messages": [{ "role": "user", "content": "Hello." }] });
    let completar = serde_json::json!({ "prompt": "Hello." });

    for (metodo, ruta, cuerpo) in [
        ("POST", "/v1/chat/completions", Some(&chat)),
        ("POST", "/v1/completions", Some(&completar)),
        ("GET", "/v1/models", None),
        ("GET", "/v1/metrics", None),
        ("GET", "/v1/tap/export", None),
    ] {
        let (sin, valor) = pedir(nodo.ingress, metodo, ruta, cuerpo, None).await;
        assert_eq!(sin, 401, "{metodo} {ruta} without a token: {valor}");
        let (mal, _) = pedir(nodo.ingress, metodo, ruta, cuerpo, Some("guess")).await;
        assert_eq!(mal, 401, "{metodo} {ruta} with a wrong token");
        let (bien, valor) = pedir(nodo.ingress, metodo, ruta, cuerpo, Some(SECRET)).await;
        assert_ne!(bien, 401, "{metodo} {ruta} with the token: {valor}");
    }
    let (estado, valor) = pedir(
        nodo.ingress,
        "POST",
        "/v1/chat/completions",
        Some(&chat),
        Some(SECRET),
    )
    .await;
    assert_eq!(estado, 200, "{valor}");

    // Alive is not a secret; the topology is.
    let (estado, publico) = pedir(nodo.ingress, "GET", "/health", None, None).await;
    assert_eq!(estado, 200);
    assert_eq!(publico["alive"], serde_json::json!(true));
    assert!(
        publico.get("node").is_none() && publico.get("tissue").is_none(),
        "DISCLOSURE: an unauthenticated /health says more than alive: {publico}"
    );
    let (_, completo) = pedir(nodo.ingress, "GET", "/health", None, Some(SECRET)).await;
    assert_eq!(completo["node"], serde_json::json!("cell-a"), "{completo}");
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn cells_that_share_the_token_reach_each_other_and_a_stranger_is_turned_away() {
    let par = arrancar("cell-b", "model-b", &["--token", SECRET], &[]).await;
    let ajeno = arrancar("cell-x", "model-x", &["--token", "another-secret"], &[]).await;
    let nodo = arrancar(
        "cell-a",
        "model-a",
        &[
            "--token",
            SECRET,
            "--ingress-seed",
            &format!("cell-b=http://{},model-b", par.ingress),
            "--ingress-seed",
            &format!("cell-x=http://{},model-x", ajeno.ingress),
        ],
        &[],
    )
    .await;

    // Forwarded to the peer of the same tissue: the node presents the token for the caller.
    let cuerpo = serde_json::json!({ "prompt": "Hello.", "model_id": "model-b" });
    let (estado, valor) = pedir(
        nodo.ingress,
        "POST",
        "/v1/completions",
        Some(&cuerpo),
        Some(SECRET),
    )
    .await;
    assert_eq!(estado, 200, "{valor}");
    assert_eq!(valor["served_by"], serde_json::json!("cell-b"), "{valor}");
    assert_eq!(valor["forwarded"], serde_json::json!(true));

    // A node that holds another secret is not part of this tissue, whatever a seed says.
    let cuerpo = serde_json::json!({ "prompt": "Hello.", "model_id": "model-x" });
    let (estado, valor) = pedir(
        nodo.ingress,
        "POST",
        "/v1/completions",
        Some(&cuerpo),
        Some(SECRET),
    )
    .await;
    assert_ne!(
        estado, 200,
        "a cell with another token must not answer: {valor}"
    );
    assert!(
        valor.get("text").is_none(),
        "no text crossed from the stranger: {valor}"
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn the_terminal_client_presents_the_token() {
    let nodo = arrancar("cell-a", "model-a", &["--token", SECRET], &[]).await;
    let url = format!("http://{}", nodo.ingress);
    let binario = env!("CARGO_BIN_EXE_hecate-node");

    let sin = Command::new(binario)
        .args(["ask", "--node", &url, "Hello."])
        .env_remove("HECATE_TOKEN")
        .output()
        .expect("run ask");
    assert!(!sin.status.success(), "without the token the node refuses");
    assert!(
        String::from_utf8_lossy(&sin.stderr).contains("401"),
        "{}",
        String::from_utf8_lossy(&sin.stderr)
    );

    let con_bandera = Command::new(binario)
        .args(["ask", "--node", &url, "--token", SECRET, "Hello."])
        .env_remove("HECATE_TOKEN")
        .output()
        .expect("run ask");
    assert!(
        con_bandera.status.success(),
        "{}",
        String::from_utf8_lossy(&con_bandera.stderr)
    );

    let con_entorno = Command::new(binario)
        .args(["tissue", "--node", &url])
        .env("HECATE_TOKEN", SECRET)
        .output()
        .expect("run tissue");
    assert!(
        con_entorno.status.success(),
        "{}",
        String::from_utf8_lossy(&con_entorno.stderr)
    );
    assert!(String::from_utf8_lossy(&con_entorno.stdout).contains("model-a"));
}
