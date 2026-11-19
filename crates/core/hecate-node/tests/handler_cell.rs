//! A cell whose model does not write text is asked through the tissue like any other.
//!
//! # What is measured
//!
//! Two real nodes and a fake handlers sidecar that records what it is sent. A text cell is asked,
//! by model name, for the model of a segmentation cell and of a concept cell:
//!
//! * the sidecar of the segmentation cell **receives the image** the request carried;
//! * the reply carries the sentence as the message and the **mask itself** beside it, relayed
//!   untouched by the cell that was asked;
//! * the vector of a concept cell arrives the same way;
//! * a text reply carries no `output` at all;
//! * asked as one thing (`"model": "hecate"`) for a mask, the tissue finds the cell that
//!   produces masks without the caller naming a model or the operator declaring a modality, and
//!   a question in words is never sent to that cell;
//! * a tissue with no cell that produces what is wanted says so, and no cell is asked.

#![allow(clippy::unwrap_used, clippy::expect_used)]

mod bis_comun;

use std::sync::{Arc, Mutex};
use std::time::Duration;

use bis_comun::{arrancar, arrancar_sin_motor, pedir};
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::TcpListener;

const PLAZO: Duration = Duration::from_secs(60);
const PIXELS: &str = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGP4z8DwHwAFAAH/q842iQAAAABJRU5ErkJggg==";
const MASK_SENTENCE: &str =
    "The mask covers 3 of 4 pixels (75.0% of the 2x2 image), inside the box x 0-1, y 0-1.";

/// A handlers sidecar that answers a mask to `SAM` and a vector to `LCM`, and keeps the bodies.
async fn fake_sidecar() -> (String, Arc<Mutex<Vec<serde_json::Value>>>) {
    let listener = TcpListener::bind("127.0.0.1:0").await.expect("bind");
    let address = listener.local_addr().expect("address").to_string();
    let bodies = Arc::new(Mutex::new(Vec::new()));
    let kept = Arc::clone(&bodies);
    tokio::spawn(async move {
        loop {
            let Ok((mut socket, _)) = listener.accept().await else {
                return;
            };
            let mut data = Vec::new();
            let mut buffer = vec![0_u8; 8192];
            loop {
                let read = socket.read(&mut buffer).await.unwrap_or(0);
                if read == 0 {
                    break;
                }
                data.extend_from_slice(&buffer[..read]);
                let text = String::from_utf8_lossy(&data);
                if let Some(end) = text.find("\r\n\r\n") {
                    let length = text[..end]
                        .lines()
                        .find_map(|line| line.strip_prefix("Content-Length: "))
                        .and_then(|value| value.trim().parse::<usize>().ok())
                        .unwrap_or(0);
                    if data.len() >= end + 4 + length {
                        break;
                    }
                }
            }
            let request = String::from_utf8_lossy(&data).into_owned();
            let reply = if request.starts_with("GET /health") {
                serde_json::json!({ "tipos": { "LAM": "sin_cargar", "LCM": "cargado", "SAM": "cargado" } })
            } else {
                let received: serde_json::Value =
                    serde_json::from_str(request.split("\r\n\r\n").nth(1).unwrap_or_default())
                        .unwrap_or(serde_json::Value::Null);
                kept.lock().expect("lock").push(received.clone());
                if received["tipo"] == "SAM" {
                    serde_json::json!({
                        "tipo": "texto_y_mascara", "texto": MASK_SENTENCE,
                        "mascara": [[0, 1], [1, 3]], "accion": null, "vector": null,
                    })
                } else {
                    serde_json::json!({
                        "tipo": "vector",
                        "texto": "1 concept(s) of dimension 2; the mean concept has norm 1.0000.",
                        "mascara": null, "accion": null, "vector": [0.6, 0.8],
                    })
                }
            };
            let reply = reply.to_string();
            let answer = format!(
                "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n\
                 Content-Length: {}\r\nConnection: close\r\n\r\n{reply}",
                reply.len()
            );
            let _ = socket.write_all(answer.as_bytes()).await;
            let _ = socket.shutdown().await;
        }
    });
    (address, bodies)
}

async fn chat(node: std::net::SocketAddr, body: &serde_json::Value) -> (u16, serde_json::Value) {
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
async fn the_mask_and_the_vector_of_a_cell_reach_whoever_asked_the_tissue() {
    let (sidecar, bodies) = fake_sidecar().await;
    let segmentation_engine = format!("http://{sidecar}/SAM");
    let concept_engine = format!("http://{sidecar}/LCM");
    let segments = arrancar_sin_motor(
        "segments",
        "segmentation-model",
        &[
            "--backend",
            "py_torch",
            "--backend-endpoint",
            &segmentation_engine,
            "--modality",
            "vision",
            "--role",
            "specialist:segmentation",
        ],
        &[],
    )
    .await;
    let concepts = arrancar_sin_motor(
        "concepts",
        "concept-model",
        &[
            "--backend",
            "py_torch",
            "--backend-endpoint",
            &concept_engine,
            "--role",
            "specialist:concept",
        ],
        &[],
    )
    .await;
    let seed_segments = format!(
        "segments=http://{},segmentation-model,role:specialist:segmentation,modality:vision",
        segments.ingress
    );
    let seed_concepts = format!(
        "concepts=http://{},concept-model,role:specialist:concept",
        concepts.ingress
    );
    let words = arrancar(
        "words",
        "text-model",
        &[
            "--ingress-seed",
            &seed_segments,
            "--ingress-seed",
            &seed_concepts,
        ],
        &[],
    )
    .await;

    // A picture and a point, asked of the text cell for the model of the segmentation cell.
    let (status, reply) = chat(
        words.ingress,
        &serde_json::json!({
            "model": "segmentation-model",
            "messages": [{ "role": "user", "content": [
                { "type": "text", "text": "0.25, 0.75" },
                { "type": "image_url", "image_url": { "url": format!("data:image/png;base64,{PIXELS}") } },
            ] }],
        }),
    )
    .await;
    assert_eq!(status, 200, "{reply}");
    assert_eq!(reply["choices"][0]["message"]["content"], MASK_SENTENCE);
    assert_eq!(reply["hecate"]["served_by"], "segments", "{reply}");
    assert_eq!(
        reply["hecate"]["output"],
        serde_json::json!({ "kind": "texto_y_mascara", "mask": [[0, 1], [1, 3]] }),
        "NO MASK: the cell segmented the picture and the mask did not reach whoever asked: {reply}"
    );
    {
        let bodies = bodies.lock().expect("lock");
        assert_eq!(bodies.len(), 1, "one cell was asked, once");
        assert_eq!(bodies[0]["tipo"], "SAM");
        assert_eq!(
            bodies[0]["imagen_b64"], PIXELS,
            "NO IMAGE: the segmentation cell was not handed the picture"
        );
        assert_eq!(bodies[0]["texto"], "0.25, 0.75");
    }

    // Sentences, asked for the model of the concept cell: the vector is the answer.
    let (status, reply) = chat(
        words.ingress,
        &serde_json::json!({
            "model": "concept-model",
            "messages": [{ "role": "user", "content": "A tissue is asked as one thing." }],
        }),
    )
    .await;
    assert_eq!(status, 200, "{reply}");
    assert_eq!(reply["hecate"]["served_by"], "concepts", "{reply}");
    assert_eq!(
        reply["hecate"]["output"],
        serde_json::json!({ "kind": "vector", "vector": [0.6, 0.8] }),
        "NO VECTOR: {reply}"
    );

    // A cell that writes text says nothing of an output.
    let (status, reply) = chat(
        words.ingress,
        &serde_json::json!({
            "model": "text-model",
            "messages": [{ "role": "user", "content": "Say hello." }],
        }),
    )
    .await;
    assert_eq!(status, 200, "{reply}");
    assert!(reply["hecate"].get("output").is_none(), "{reply}");
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn asked_as_one_thing_the_tissue_finds_the_cell_that_produces_what_is_wanted() {
    let (sidecar, bodies) = fake_sidecar().await;
    let segmentation_engine = format!("http://{sidecar}/SAM");
    // No `--modality` and no `--role`: the cell says what it reads and answers by its type.
    let segments = arrancar_sin_motor(
        "segments",
        "segmentation-model",
        &[
            "--backend",
            "py_torch",
            "--backend-endpoint",
            &segmentation_engine,
        ],
        &[],
    )
    .await;
    let seed = format!(
        "segments=http://{},segmentation-model,modality:mask+vision",
        segments.ingress
    );
    let words = arrancar(
        "words",
        "text-model",
        &["--tissue", "choose", "--ingress-seed", &seed],
        &[],
    )
    .await;
    let picture = serde_json::json!([
        { "type": "text", "text": "0.5, 0.5" },
        { "type": "image_url", "image_url": { "url": format!("data:image/png;base64,{PIXELS}") } },
    ]);

    // A mask is wanted, of the tissue: nobody names the model that makes masks.
    let (status, reply) = chat(
        words.ingress,
        &serde_json::json!({
            "model": "hecate",
            "modalities": ["mask"],
            "messages": [{ "role": "user", "content": picture.clone() }],
        }),
    )
    .await;
    assert_eq!(status, 200, "{reply}");
    assert_eq!(reply["hecate"]["served_by"], "segments", "{reply}");
    assert_eq!(
        reply["hecate"]["output"]["mask"],
        serde_json::json!([[0, 1], [1, 3]]),
        "NOT FOUND: the tissue has a cell that makes masks and did not hand the request to it: {reply}"
    );
    let excluded = reply["hecate"]["tissue"]["excluded"]
        .as_array()
        .cloned()
        .unwrap_or_default();
    assert!(
        excluded
            .iter()
            .any(|cell| cell["node"] == "words" && cell["reason"] == "cannot_read"),
        "the reply says the text cell was left out —it does not read the picture—: {reply}"
    );
    assert_eq!(bodies.lock().expect("lock").len(), 1);

    // A question in words, of the tissue: the cell that answers masks is not asked.
    let (status, reply) = chat(
        words.ingress,
        &serde_json::json!({
            "model": "hecate",
            "messages": [{ "role": "user", "content": "Say hello." }],
        }),
    )
    .await;
    assert_eq!(status, 200, "{reply}");
    assert_eq!(reply["hecate"]["served_by"], "words", "{reply}");
    assert_eq!(
        bodies.lock().expect("lock").len(),
        1,
        "SENT: a question in words reached the cell that answers with a mask"
    );

    // The same from a node that was not told to answer as a tissue: who makes a mask is
    // recruitment whatever the mode.
    let plain = arrancar("plain", "text-model", &["--ingress-seed", &seed], &[]).await;
    let (status, reply) = chat(
        plain.ingress,
        &serde_json::json!({
            "model": "hecate",
            "modalities": ["mask"],
            "messages": [{ "role": "user", "content": picture }],
        }),
    )
    .await;
    assert_eq!(status, 200, "{reply}");
    assert_eq!(
        reply["hecate"]["served_by"], "segments",
        "KEPT: a node without --tissue kept for its own text model a request for a mask: {reply}"
    );
    assert_eq!(bodies.lock().expect("lock").len(), 2);

    // A vector is wanted and no cell of this tissue produces one: said, and nobody is asked.
    let (status, reply) = chat(
        words.ingress,
        &serde_json::json!({
            "model": "hecate",
            "modalities": ["text", "vector"],
            "messages": [{ "role": "user", "content": "A tissue is asked as one thing." }],
        }),
    )
    .await;
    assert_eq!(status, 422, "{reply}");
    assert!(
        reply["error"]["message"]
            .as_str()
            .is_some_and(|why| why.contains("produces a vector")),
        "{reply}"
    );
    assert_eq!(bodies.lock().expect("lock").len(), 2);

    // A kind of answer nobody knows is refused at the door.
    let (status, reply) = chat(
        words.ingress,
        &serde_json::json!({
            "model": "hecate",
            "modalities": ["hologram"],
            "messages": [{ "role": "user", "content": "x" }],
        }),
    )
    .await;
    assert_eq!(status, 400, "{reply}");
}
