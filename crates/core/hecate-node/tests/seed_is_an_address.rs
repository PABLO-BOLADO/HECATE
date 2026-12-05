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

use bis_comun::{arrancar, completar, pedir, salud};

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

/// What a cell says of where its model lives reaches the order of the cells: the cell that
/// met it holds it as beyond the network, apart from what it reads, and lists it so.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_cell_that_says_it_is_beyond_the_network_is_known_as_such_by_the_cell_that_met_it() {
    // The word of 4.19.0, among what the cell reads: still understood, and kept apart.
    let far = arrancar("far", "far-model", &["--modality", "vision,beyond"], &[]).await;
    let own = health_when(far.ingress, |informe| {
        informe["tissue"]["composition"]["beyond"].is_boolean()
    })
    .await;
    assert_eq!(
        own["tissue"]["composition"]["beyond"], true,
        "the cell does not say of itself that it is beyond the network: {own}"
    );
    assert_eq!(
        own["tissue"]["composition"]["reads"],
        serde_json::json!(["vision"]),
        "where a model lives is not a kind of input: {own}"
    );

    let address = format!("http://{}", far.ingress);
    let near = arrancar("near", "near-model", &["--ingress-seed", &address], &[]).await;
    let informe = health_when(near.ingress, |informe| {
        informe["tissue"]["composition"]["peer_roles"]["far"].is_string()
    })
    .await;
    let composition = &informe["tissue"]["composition"];
    assert_eq!(composition["beyond"], false, "{informe}");
    assert_eq!(
        composition["peer_beyond"],
        serde_json::json!(["far"]),
        "NOT LEARNT: the cell met one beyond the network and orders it as one of its own: {informe}"
    );
    assert_eq!(
        composition["peer_reads"]["far"],
        serde_json::json!(["vision"])
    );

    // The catalogue is built from the same cells the order is: each says where it is.
    let (status, body) = pedir(near.ingress, "GET", "/v1/tissue/catalogue", None, PLAZO)
        .await
        .expect("the node lists its tissue");
    assert_eq!(status, 200, "{body}");
    let catalogue: serde_json::Value = serde_json::from_str(&body).unwrap_or_default();
    let beyond_of = |node: &str| {
        catalogue["cells"]
            .as_array()
            .and_then(|cells| cells.iter().find(|cell| cell["node"] == node))
            .map(|cell| cell["beyond"].clone())
    };
    assert_eq!(
        beyond_of("far"),
        Some(serde_json::json!(true)),
        "{catalogue}"
    );
    assert_eq!(
        beyond_of("near"),
        Some(serde_json::json!(false)),
        "{catalogue}"
    );
}

/// Two cells their records show the same, one of them beyond the network: the near one is
/// asked first, and the far one where the node was told so (`--tissue-record-level far`).
/// The far cell is the one whose name sorts last, so nothing but what was told puts it first.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn of_two_level_cells_the_one_beyond_the_network_goes_first_only_where_told() {
    let near = arrancar("a-near", "near-model", &[], &[]).await;
    let far = arrancar("b-far", "far-model", &["--modality", "vision,beyond"], &[]).await;
    let dir = bis_comun::directorio("tissue-level");
    let archivo = dir.join("competence.json");
    let memoria = archivo.display().to_string();
    // Nine right of ten, each, on every question and on questions in words.
    let record = |node: &str, model: &str| {
        ["", "input:words"].map(|niche| {
            serde_json::json!({
                "node": node, "model": model, "niche": niche, "checked": 10, "right": 9,
            })
        })
    };
    let cells = [record("a-near", "near-model"), record("b-far", "far-model")].concat();
    let kept = serde_json::json!({ "version": 1, "cells": cells }).to_string();
    let to_near = format!("http://{}", near.ingress);
    let to_far = format!("http://{}", far.ingress);
    let base = [
        "--tissue",
        "choose",
        "--tissue-first",
        "one",
        "--tissue-memory",
        memoria.as_str(),
        "--role",
        "specialist:creative",
        "--ingress-seed",
        to_near.as_str(),
        "--ingress-seed",
        to_far.as_str(),
    ];
    for (extra, first, level) in [
        (&[][..], "a-near", "near"),
        (&["--tissue-record-level", "far"][..], "b-far", "far"),
        (&["--tissue-record-level", "near"][..], "a-near", "near"),
    ] {
        std::fs::write(&archivo, &kept).expect("the record");
        let banderas: Vec<&str> = base.iter().chain(extra).copied().collect();
        let door = arrancar("door", "door-model", &banderas, &[]).await;
        let informe = health_when(door.ingress, |informe| {
            let composition = &informe["tissue"]["composition"];
            composition["peer_beyond"] == serde_json::json!(["b-far"])
                && composition["peer_roles"]["a-near"].is_string()
        })
        .await;
        let composition = &informe["tissue"]["composition"];
        assert_eq!(
            composition["peer_beyond"],
            serde_json::json!(["b-far"]),
            "{informe}"
        );
        assert_eq!(composition["record_reading"]["level"], level, "{informe}");
        let (estado, valor) = completar(
            door.ingress,
            &serde_json::json!({ "prompt": "How many?" }),
            PLAZO,
        )
        .await
        .expect("the tissue answers");
        assert_eq!(estado, 200, "{valor}");
        assert_eq!(
            valor["tissue"]["proposers"][0]["node"], first,
            "told {extra:?}, of two cells shown the same the first asked is not `{first}`: {valor}"
        );
        assert_eq!(valor["tissue"]["generations"], 1, "{valor}");
    }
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
