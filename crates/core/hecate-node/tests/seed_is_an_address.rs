//! A seed is an address: the cell at it says who it is.
//!
//! # What is measured
//!
//! Real nodes. A cell is told where another is and nothing else —or is told its name and its
//! model wrong— and the test reads what it then knows and what it can then be asked for:
//!
//! * given an address alone, it learns the name, the model, the role and the kinds of the cell
//!   from the cell itself, and serves a request for that model through it;
//! * given a wrong name and a wrong model, what the cell says replaces what was written: the
//!   cell is listed once, under its own name, and the model nobody serves is not offered;
//! * a cell that asks for a token does not say who it is to a cell that has none, and nothing
//!   is invented about it.

#![allow(clippy::unwrap_used, clippy::expect_used)]

mod bis_comun;

use std::time::Duration;

use bis_comun::{arrancar, pedir, salud};

const PLAZO: Duration = Duration::from_secs(30);

/// Waits until `/health` of `node` satisfies `ready`, and returns it.
async fn health_when(
    node: std::net::SocketAddr,
    ready: impl Fn(&serde_json::Value) -> bool,
) -> serde_json::Value {
    let mut last = serde_json::Value::Null;
    for _ in 0..200 {
        if let Some((200, informe)) = salud(node, PLAZO).await {
            if ready(&informe) {
                return informe;
            }
            last = informe;
        }
        tokio::time::sleep(Duration::from_millis(50)).await;
    }
    last
}

async fn models(node: std::net::SocketAddr) -> Vec<(String, String)> {
    let (_, body) = pedir(node, "GET", "/v1/models", None, PLAZO)
        .await
        .expect("the node lists its models");
    let listing: serde_json::Value = serde_json::from_str(&body).unwrap_or_default();
    listing["data"]
        .as_array()
        .cloned()
        .unwrap_or_default()
        .iter()
        .flat_map(|model| {
            let id = model["id"].as_str().unwrap_or_default().to_owned();
            model["served_by"]
                .as_array()
                .cloned()
                .unwrap_or_default()
                .into_iter()
                .map(move |node| (id.clone(), node.as_str().unwrap_or_default().to_owned()))
        })
        .collect()
}

async fn ask_for(node: std::net::SocketAddr, model: &str) -> (u16, serde_json::Value) {
    let body = serde_json::json!({
        "model": model,
        "messages": [{ "role": "user", "content": "Say hello." }],
    });
    let (status, text) = pedir(
        node,
        "POST",
        "/v1/chat/completions",
        Some(&body.to_string()),
        PLAZO,
    )
    .await
    .expect("the node answers");
    (status, serde_json::from_str(&text).unwrap_or_default())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_cell_given_an_address_learns_the_rest_from_the_cell() {
    let coder = arrancar(
        "coder",
        "code-model",
        &["--role", "specialist:code", "--modality", "vision"],
        &[],
    )
    .await;

    // 1 · an address and nothing else.
    let address = format!("http://{}", coder.ingress);
    let words = arrancar("words", "text-model", &["--ingress-seed", &address], &[]).await;
    let informe = health_when(words.ingress, |informe| {
        informe["tissue"]["composition"]["peer_roles"]["coder"].is_string()
    })
    .await;
    let composition = &informe["tissue"]["composition"];
    assert_eq!(
        composition["peer_roles"]["coder"], "specialist:code",
        "NOT MET: the cell was told an address and never learnt who is there: {informe}"
    );
    assert_eq!(
        composition["peer_reads"]["coder"],
        serde_json::json!(["vision"])
    );
    let listed = models(words.ingress).await;
    assert!(
        listed.contains(&("code-model".to_owned(), "coder".to_owned())),
        "{listed:?}"
    );
    assert!(
        !listed.iter().any(|(_, node)| node.starts_with("unmet@")),
        "the placeholder is gone once the cell said its name: {listed:?}"
    );
    let (status, reply) = ask_for(words.ingress, "code-model").await;
    assert_eq!(status, 200, "{reply}");
    assert_eq!(reply["hecate"]["served_by"], "coder", "{reply}");

    // 2 · a name and a model that are not the cell's.
    let wrong = format!(
        "somebody=http://{},another-model,role:reserve",
        coder.ingress
    );
    let misled = arrancar("misled", "text-model", &["--ingress-seed", &wrong], &[]).await;
    let informe = health_when(misled.ingress, |informe| {
        informe["tissue"]["composition"]["peer_roles"]["coder"].is_string()
    })
    .await;
    assert_eq!(
        informe["tissue"]["composition"]["peer_roles"]["coder"], "specialist:code",
        "what the cell says of itself replaces what was written about it: {informe}"
    );
    let listed = models(misled.ingress).await;
    assert!(
        listed.contains(&("code-model".to_owned(), "coder".to_owned())),
        "{listed:?}"
    );
    assert!(
        !listed
            .iter()
            .any(|(model, node)| model == "another-model" || node == "somebody"),
        "TWICE: the cell is listed under a name or a model that is not its own: {listed:?}"
    );
    let (status, reply) = ask_for(misled.ingress, "code-model").await;
    assert_eq!(status, 200, "{reply}");
    assert_eq!(reply["hecate"]["served_by"], "coder", "{reply}");
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_cell_behind_a_token_says_nothing_to_a_cell_without_it() {
    let guarded = arrancar("guarded", "secret-model", &["--token", "s3cret"], &[]).await;
    let address = format!("http://{}", guarded.ingress);
    let outsider = arrancar("outsider", "text-model", &["--ingress-seed", &address], &[]).await;
    tokio::time::sleep(Duration::from_millis(1500)).await;
    let listed = models(outsider.ingress).await;
    assert!(
        !listed
            .iter()
            .any(|(model, node)| model == "secret-model" || node == "guarded"),
        "LEAKED: a cell learnt the name or the model of a cell whose token it does not hold: {listed:?}"
    );

    // With the token, it is met like any other.
    let insider = arrancar(
        "insider",
        "text-model",
        &["--token", "s3cret", "--ingress-seed", &address],
        &[],
    )
    .await;
    let mut listed = Vec::new();
    for _ in 0..100 {
        let (_, body) = pedir_with_token(insider.ingress, "/v1/models").await;
        listed = body;
        if listed.iter().any(|(_, node)| node == "guarded") {
            break;
        }
        tokio::time::sleep(Duration::from_millis(50)).await;
    }
    assert!(
        listed.contains(&("secret-model".to_owned(), "guarded".to_owned())),
        "{listed:?}"
    );
}

/// `GET` a path of a node that asks for the token `s3cret`, and the models it lists.
async fn pedir_with_token(node: std::net::SocketAddr, path: &str) -> (u16, Vec<(String, String)>) {
    use tokio::io::{AsyncReadExt, AsyncWriteExt};
    let mut stream = tokio::net::TcpStream::connect(node).await.expect("connect");
    let request = format!(
        "GET {path} HTTP/1.1\r\nHost: {node}\r\nAuthorization: Bearer s3cret\r\nConnection: close\r\n\r\n"
    );
    stream.write_all(request.as_bytes()).await.expect("write");
    let mut raw = Vec::new();
    stream.read_to_end(&mut raw).await.expect("read");
    let text = String::from_utf8_lossy(&raw).into_owned();
    let (head, body) = text.split_once("\r\n\r\n").unwrap_or_default();
    let status = head
        .split_whitespace()
        .nth(1)
        .and_then(|code| code.parse().ok())
        .unwrap_or(0);
    let listing: serde_json::Value = serde_json::from_str(body).unwrap_or_default();
    let listed = listing["data"]
        .as_array()
        .cloned()
        .unwrap_or_default()
        .iter()
        .flat_map(|model| {
            let id = model["id"].as_str().unwrap_or_default().to_owned();
            model["served_by"]
                .as_array()
                .cloned()
                .unwrap_or_default()
                .into_iter()
                .map(move |node| (id.clone(), node.as_str().unwrap_or_default().to_owned()))
        })
        .collect();
    (status, listed)
}
