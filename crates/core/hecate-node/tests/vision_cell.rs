//! A question about an image is answered by the cell that reads images.
//!
//! # What is measured
//!
//! Real nodes, and a fake engine that records what it is sent. Each test counts what a cell or an
//! engine **received**:
//!
//! * asked through a text-only cell, a question with an image reaches the vision cell of the
//!   tissue, with the image, and the text cell's own engine is not asked;
//! * the engine of the vision cell receives the image as a content part of the user turn;
//! * a tissue with no cell that reads images says so, and no cell is sent the picture;
//! * a text cell that is asked directly refuses, instead of answering about a picture it was
//!   not shown;
//! * a question that is only text is not affected.

#![allow(clippy::unwrap_used, clippy::expect_used)]

mod bis_comun;

use std::time::Duration;

use bis_comun::{arrancar, arrancar_sin_motor, pedir, servidor_falso_que_contesta};

const PLAZO: Duration = Duration::from_secs(60);
const PICTURE: &str = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGP4z8DwHwAFAAH/q842iQAAAABJRU5ErkJggg==";
const SEEN: &str = "A single red pixel.";

fn question() -> serde_json::Value {
    serde_json::json!({
        "model": "hecate",
        "messages": [{ "role": "user", "content": [
            { "type": "text", "text": "What is in this picture?" },
            { "type": "image_url", "image_url": { "url": PICTURE } },
        ] }],
    })
}

async fn chat(nodo: std::net::SocketAddr, cuerpo: &serde_json::Value) -> (u16, serde_json::Value) {
    let (estado, texto) = pedir(
        nodo,
        "POST",
        "/v1/chat/completions",
        Some(&cuerpo.to_string()),
        PLAZO,
    )
    .await
    .expect("the node answers");
    (estado, serde_json::from_str(&texto).unwrap_or_default())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_question_with_an_image_reaches_the_cell_that_reads_images() {
    // The engine of the vision cell: it records what it receives and answers what it "saw".
    let engine = servidor_falso_que_contesta("engine", false, SEEN.to_owned()).await;
    let eyes = arrancar_sin_motor(
        "eyes",
        "vision-model",
        &[
            "--backend",
            "llama_cpp",
            "--backend-endpoint",
            &format!("http://{}", engine.direccion),
            "--modality",
            "vision",
        ],
        &[],
    )
    .await;
    // The cell the caller talks to reads text only. It knows the other one, and what it reads.
    let front = arrancar(
        "words",
        "text-model",
        &[
            // With the tissue off a question in text stays with this cell, and a picture still
            // reaches the cell that reads pictures: that is what is tested here.
            "--tissue",
            "off",
            "--ingress-seed",
            &format!("eyes=http://{},vision-model,modality:vision", eyes.ingress),
        ],
        &[],
    )
    .await;

    let (estado, valor) = chat(front.ingress, &question()).await;
    assert_eq!(estado, 200, "{valor}");
    assert_eq!(
        valor["choices"][0]["message"]["content"],
        serde_json::json!(SEEN),
        "the answer is the vision cell's: {valor}"
    );
    let detalle = &valor["hecate"];
    assert_eq!(detalle["served_by"], serde_json::json!("eyes"), "{valor}");
    let excluidas = detalle["tissue"]["excluded"].as_array().expect("a list");
    assert!(
        excluidas
            .iter()
            .any(|celula| celula["node"] == serde_json::json!("words")
                && celula["reason"] == serde_json::json!("cannot_read")),
        "the text cell is left out, and the reply says why: {valor}"
    );

    // What the engine of the vision cell received: one request, with the picture in the turn.
    let recibidas = engine.cuerpos("/v1/chat/completions");
    assert_eq!(
        recibidas.len(),
        1,
        "one generation, on the cell that can do it"
    );
    let turno = recibidas[0]["messages"]
        .as_array()
        .expect("messages")
        .last()
        .expect("a user turn")
        .clone();
    let partes = turno["content"].as_array().expect("content parts");
    assert_eq!(partes[0]["type"], serde_json::json!("text"));
    assert_eq!(
        partes[0]["text"],
        serde_json::json!("What is in this picture?")
    );
    assert_eq!(
        partes[1]["image_url"]["url"],
        serde_json::json!(PICTURE),
        "IMAGE LOST: the engine was asked about a picture it was not sent"
    );

    // A question that is only text is served where it was asked, as before.
    let (estado, valor) = chat(
        front.ingress,
        &serde_json::json!({ "messages": [{ "role": "user", "content": "Say hello." }] }),
    )
    .await;
    assert_eq!(estado, 200, "{valor}");
    assert_eq!(
        valor["hecate"]["served_by"],
        serde_json::json!("words"),
        "{valor}"
    );
    assert_eq!(
        engine.cuerpos("/v1/chat/completions").len(),
        1,
        "the vision cell was not asked a text question"
    );

    // /health says what each cell reads.
    let (_, texto) = pedir(front.ingress, "GET", "/health", None, PLAZO)
        .await
        .expect("/health");
    let informe: serde_json::Value = serde_json::from_str(&texto).expect("JSON");
    let composicion = &informe["tissue"]["composition"];
    assert_eq!(composicion["reads"], serde_json::json!([]), "{informe}");
    assert_eq!(
        composicion["peer_reads"]["eyes"],
        serde_json::json!(["vision"])
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_tissue_with_no_cell_that_reads_images_says_so_and_sends_the_picture_to_nobody() {
    let other = servidor_falso_que_contesta("other", false, "I see a cat.".to_owned()).await;
    let front = arrancar(
        "words",
        "text-model",
        &[
            "--tissue",
            "synthesize",
            "--ingress-seed",
            &format!("other=http://{},another-text-model", other.direccion),
        ],
        &[],
    )
    .await;

    let (estado, valor) = chat(front.ingress, &question()).await;
    assert_eq!(estado, 422, "{valor}");
    assert!(
        valor["error"]["message"]
            .as_str()
            .is_some_and(|mensaje| mensaje.contains("reads images")),
        "{valor}"
    );
    assert_eq!(
        other.cuerpos("/v1/completions").len(),
        0,
        "BLIND ANSWER: a text cell was sent a question about a picture"
    );

    // A cell that is alone and reads text only refuses the same way.
    let alone = arrancar("alone", "text-model", &[], &[]).await;
    let (estado, valor) = chat(alone.ingress, &question()).await;
    assert_eq!(estado, 422, "{valor}");
    assert!(
        valor["error"]["message"]
            .as_str()
            .is_some_and(|mensaje| mensaje.contains("does not read images")),
        "{valor}"
    );
}
