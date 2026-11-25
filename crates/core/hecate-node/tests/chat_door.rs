//! The tissue has a front door: any node answers the standard chat API.
//!
//! # What is measured
//!
//! A real `hecate-node serve` with a peer, driven from outside over HTTP like any client would:
//!
//! * asked for `hecate`, the node answers in the standard shape and says which cell served it;
//! * asked for a model that lives on **another** cell, the same door reaches it;
//! * `GET /v1/models` lists the tissue and every model with the node that serves it;
//! * `stream: true` returns server-sent events that end in `[DONE]`;
//! * a body that is not a chat request is refused in the standard error shape;
//! * `hecate-node ask` and `hecate-node tissue` do all of it from a terminal.

#![allow(clippy::unwrap_used, clippy::expect_used)]

mod bis_comun;

use std::process::Command;
use std::time::Duration;

use bis_comun::{arrancar, pedir, servidor_falso_que_contesta};

const PLAZO: Duration = Duration::from_secs(60);
const DEL_PAR: &str = "the peer's own words";

async fn chat(nodo: std::net::SocketAddr, cuerpo: &serde_json::Value) -> (u16, String) {
    pedir(
        nodo,
        "POST",
        "/v1/chat/completions",
        Some(&cuerpo.to_string()),
        PLAZO,
    )
    .await
    .expect("the node answers the chat door")
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn any_node_answers_for_the_tissue_and_for_a_model_on_another_cell() {
    let par = servidor_falso_que_contesta("cell-b", false, DEL_PAR.to_owned()).await;
    let semilla = format!("cell-b=http://{},model-b", par.direccion);
    let nodo = arrancar("cell-a", "model-a", &["--ingress-seed", &semilla], &[]).await;

    // 1 · the tissue, asked as one model.
    let (estado, texto) = chat(
        nodo.ingress,
        &serde_json::json!({
            "model": "hecate",
            "messages": [{ "role": "user", "content": "Say something." }],
        }),
    )
    .await;
    let valor: serde_json::Value = serde_json::from_str(&texto).expect("JSON");
    assert_eq!(estado, 200, "{valor}");
    assert_eq!(valor["object"], serde_json::json!("chat.completion"));
    assert_eq!(
        valor["choices"][0]["message"]["role"],
        serde_json::json!("assistant")
    );
    assert!(
        valor["choices"][0]["message"]["content"]
            .as_str()
            .is_some_and(|contenido| !contenido.is_empty()),
        "an answer with text: {valor}"
    );
    assert_eq!(valor["hecate"]["served_by"], serde_json::json!("cell-a"));
    assert_eq!(valor["hecate"]["asked_for"], serde_json::json!("hecate"));

    // 2 · a model that only the other cell serves, through the same door. The tissue asked
    // that cell too in 1: nothing is known of the two cells, so they are two voices.
    let before = par.cuerpos("/v1/completions").len();
    let (estado, texto) = chat(
        nodo.ingress,
        &serde_json::json!({
            "model": "model-b",
            "messages": [{ "role": "user", "content": "Say something." }],
        }),
    )
    .await;
    let valor: serde_json::Value = serde_json::from_str(&texto).expect("JSON");
    assert_eq!(estado, 200, "{valor}");
    assert_eq!(
        valor["choices"][0]["message"]["content"],
        serde_json::json!(DEL_PAR),
        "the answer is the peer's: {valor}"
    );
    assert_eq!(valor["hecate"]["forwarded"], serde_json::json!(true));
    assert_eq!(
        par.cuerpos("/v1/completions").len(),
        before + 1,
        "exactly one more request reached the peer for the model only it serves"
    );

    // 3 · what the tissue can be asked for.
    let (estado, texto) = pedir(nodo.ingress, "GET", "/v1/models", None, PLAZO)
        .await
        .expect("the listing");
    let listado: serde_json::Value = serde_json::from_str(&texto).expect("JSON");
    assert_eq!(estado, 200, "{listado}");
    let modelos: Vec<(&str, String)> = listado["data"]
        .as_array()
        .expect("a list")
        .iter()
        .map(|entrada| {
            (
                entrada["id"].as_str().unwrap_or(""),
                entrada["served_by"].to_string(),
            )
        })
        .collect();
    assert_eq!(modelos[0].0, "hecate", "the tissue goes first: {listado}");
    assert_eq!(listado["data"][0]["cells"], serde_json::json!(2));
    assert!(
        modelos.contains(&("model-a", "[\"cell-a\"]".to_owned())),
        "{listado}"
    );
    assert!(
        modelos.contains(&("model-b", "[\"cell-b\"]".to_owned())),
        "{listado}"
    );

    // 4 · the same answer as server-sent events.
    let (estado, eventos) = chat(
        nodo.ingress,
        &serde_json::json!({
            "model": "model-b",
            "stream": true,
            "messages": [{ "role": "user", "content": "Say something." }],
        }),
    )
    .await;
    assert_eq!(estado, 200, "{eventos}");
    let tramas: Vec<&str> = eventos.split("\n\n").filter(|t| !t.is_empty()).collect();
    assert_eq!(tramas.last().copied(), Some("data: [DONE]"), "{eventos}");
    let primera: serde_json::Value =
        serde_json::from_str(tramas[0].trim_start_matches("data: ")).expect("a chunk");
    assert_eq!(
        primera["choices"][0]["delta"]["content"],
        serde_json::json!(DEL_PAR)
    );

    // 5 · a body that is not a chat request.
    let (estado, texto) = chat(
        nodo.ingress,
        &serde_json::json!({ "prompt": "old dialect" }),
    )
    .await;
    let valor: serde_json::Value = serde_json::from_str(&texto).expect("JSON");
    assert_eq!(estado, 400, "{valor}");
    assert_eq!(
        valor["error"]["type"],
        serde_json::json!("invalid_request_error")
    );
    assert!(
        valor["error"]["message"]
            .as_str()
            .is_some_and(|mensaje| mensaje.contains("messages")),
        "{valor}"
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn the_binary_asks_the_tissue_from_a_terminal() {
    let par = servidor_falso_que_contesta("cell-b", false, DEL_PAR.to_owned()).await;
    let semilla = format!("cell-b=http://{},model-b", par.direccion);
    let nodo = arrancar("cell-a", "model-a", &["--ingress-seed", &semilla], &[]).await;
    let url = format!("http://{}", nodo.ingress);

    let pregunta = Command::new(env!("CARGO_BIN_EXE_hecate-node"))
        .args([
            "ask",
            "--node",
            &url,
            "--model",
            "model-b",
            "Say",
            "something.",
        ])
        .output()
        .expect("run hecate-node ask");
    let salida = String::from_utf8_lossy(&pregunta.stdout);
    let errores = String::from_utf8_lossy(&pregunta.stderr);
    assert!(pregunta.status.success(), "{salida}{errores}");
    assert_eq!(
        salida.trim(),
        DEL_PAR,
        "standard output is the answer alone"
    );
    assert!(
        errores.contains("cell-b") && errores.contains("forwarded"),
        "who answered goes to standard error: {errores}"
    );

    // The node is read from the environment when the flag is absent.
    let listado = Command::new(env!("CARGO_BIN_EXE_hecate-node"))
        .arg("tissue")
        .env("HECATE_NODE", &url)
        .output()
        .expect("run hecate-node tissue");
    let salida = String::from_utf8_lossy(&listado.stdout);
    assert!(listado.status.success(), "{salida}");
    assert!(
        salida.contains("hecate") && salida.contains("2 cells"),
        "{salida}"
    );
    assert!(salida.contains("model-b  served by cell-b"), "{salida}");

    // A node that is not there is an error with the reason, not a hang.
    let nadie = Command::new(env!("CARGO_BIN_EXE_hecate-node"))
        .args([
            "ask",
            "--node",
            "http://127.0.0.1:1",
            "--timeout-s",
            "5",
            "hi",
        ])
        .output()
        .expect("run hecate-node ask");
    assert!(!nadie.status.success());
    assert!(
        String::from_utf8_lossy(&nadie.stderr).contains("did not answer"),
        "{}",
        String::from_utf8_lossy(&nadie.stderr)
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn asked_to_reason_the_cell_works_the_question_out_and_the_message_is_its_conclusion() {
    // A cell that shows its working and marks its conclusion.
    let par = servidor_falso_que_contesta(
        "cell-b",
        false,
        "17 + 25: 7 + 5 = 12, carry 1, 1 + 2 + 1 = 4.\nAnswer: 42".to_owned(),
    )
    .await;
    let semilla = format!("cell-b=http://{},model-b", par.direccion);
    let nodo = arrancar("cell-a", "model-a", &["--ingress-seed", &semilla], &[]).await;

    let (estado, texto) = chat(
        nodo.ingress,
        &serde_json::json!({
            "model": "model-b",
            "reasoning_effort": "medium",
            "messages": [{ "role": "user", "content": "How much is 17 + 25?" }],
        }),
    )
    .await;
    let valor: serde_json::Value = serde_json::from_str(&texto).expect("JSON");
    assert_eq!(estado, 200, "{valor}");
    assert_eq!(
        valor["choices"][0]["message"]["content"],
        serde_json::json!("42"),
        "the message is the conclusion: {valor}"
    );
    assert!(
        valor["hecate"]["reasoning"]
            .as_str()
            .is_some_and(|working| working.contains("carry 1")),
        "the working is kept, apart: {valor}"
    );

    // What the cell was asked: to work it out, with the room to do it.
    let recibidas = par.cuerpos("/v1/completions");
    assert_eq!(recibidas.len(), 1);
    let pregunta = recibidas[0]["prompt"].as_str().expect("a prompt");
    assert!(pregunta.starts_with("How much is 17 + 25?"), "{pregunta}");
    assert!(pregunta.contains("step by step") && pregunta.ends_with("Answer: <final answer>"));
    assert_eq!(
        recibidas[0]["max_tokens"],
        serde_json::json!(512),
        "the whole ceiling of the node, not the bound of a one-line answer"
    );

    // Not asked to reason: the question travels as it was written.
    let _ = chat(
        nodo.ingress,
        &serde_json::json!({
            "model": "model-b",
            "messages": [{ "role": "user", "content": "How much is 17 + 25?" }],
        }),
    )
    .await;
    let recibidas = par.cuerpos("/v1/completions");
    assert_eq!(
        recibidas[1]["prompt"],
        serde_json::json!("How much is 17 + 25?")
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn the_sampling_a_caller_asks_for_reaches_the_engine_and_greedy_is_the_default() {
    let engine = servidor_falso_que_contesta("engine", false, "ok".to_owned()).await;
    let endpoint = format!("http://{}", engine.direccion);
    let cell = bis_comun::arrancar_sin_motor(
        "cell",
        "sampled-model",
        &["--backend", "llama_cpp", "--backend-endpoint", &endpoint],
        &[],
    )
    .await;
    let ask = |extra: serde_json::Value| {
        let mut body = serde_json::json!({
            "model": "sampled-model",
            "messages": [{ "role": "user", "content": "Pick a number." }],
        });
        if let (Some(body), Some(extra)) = (body.as_object_mut(), extra.as_object()) {
            body.extend(extra.clone());
        }
        let ingress = cell.ingress;
        async move {
            pedir(
                ingress,
                "POST",
                "/v1/chat/completions",
                Some(&body.to_string()),
                PLAZO,
            )
            .await
            .expect("the node answers")
            .0
        }
    };
    assert_eq!(ask(serde_json::json!({})).await, 200);
    assert_eq!(
        ask(serde_json::json!({ "temperature": 0.7, "seed": 11 })).await,
        200
    );
    assert_eq!(ask(serde_json::json!({ "temperature": 9.0 })).await, 200);

    let received = engine.cuerpos("/v1/chat/completions");
    assert_eq!(received.len(), 3, "{received:?}");
    assert_eq!(
        received[0]["temperature"],
        serde_json::json!(0.0),
        "greedy unless asked"
    );
    assert!(received[0].get("seed").is_none(), "{}", received[0]);
    assert_eq!(
        (&received[1]["temperature"], &received[1]["seed"]),
        (&serde_json::json!(0.7), &serde_json::json!(11)),
        "IGNORED: the caller asked for sampling and the engine was asked greedily: {}",
        received[1]
    );
    assert_eq!(
        received[2]["temperature"],
        serde_json::json!(2.0),
        "a temperature no engine takes is brought inside what it takes"
    );
}
