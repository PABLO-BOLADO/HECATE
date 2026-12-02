//! The engine is asked for the probability of what it writes, on both routes (T7).
//!
//! Before prompt 102-bis the request to `llama.cpp` carried `messages`, `max_tokens`,
//! `temperature`, `stream` and `seed`. It never asked for log-probabilities, so outside the bank
//! the confidence of an answer was the constant `CONFIANZA_DESCONOCIDA = 0.5`.
//!
//! This file uses only what existed before the change: it looks at **the bytes the adapter
//! sends**. It was run against the old adapter and seen red. No engine is started: the "engine"
//! is a socket that records the request.
//!
//! The system instruction is not part of this: asking for probabilities changes the request to
//! the engine, never the text the model reads (R149). The last test pins that.

#![allow(clippy::unwrap_used, clippy::expect_used)]

use std::sync::{Arc, Mutex};
use std::time::Duration;

use mesh_worker_net::backend::LlamaCpp;
use mesh_worker_net::{CompletionRequest, InferenceBackend};
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::TcpListener;

/// A fake engine: records `(path, body)` of the one request it gets and answers `respuesta`.
async fn motor(respuesta: &'static str) -> (String, Arc<Mutex<Option<(String, String)>>>) {
    let escucha = TcpListener::bind("127.0.0.1:0").await.expect("bind");
    let direccion = escucha.local_addr().expect("address");
    let visto = Arc::new(Mutex::new(None));
    let registro = Arc::clone(&visto);
    tokio::spawn(async move {
        let (mut flujo, _) = escucha.accept().await.expect("accept");
        let mut buffer = Vec::new();
        let mut trozo = [0_u8; 8192];
        let (cabeceras, mut cuerpo) = loop {
            let leido = flujo.read(&mut trozo).await.expect("read");
            buffer.extend_from_slice(&trozo[..leido]);
            if let Some(fin) = buffer.windows(4).position(|v| v == b"\r\n\r\n") {
                let cabeceras = String::from_utf8_lossy(&buffer[..fin]).into_owned();
                break (cabeceras, buffer[fin + 4..].to_vec());
            }
        };
        let largo = cabeceras
            .lines()
            .filter_map(|linea| linea.split_once(':'))
            .find(|(clave, _)| clave.eq_ignore_ascii_case("content-length"))
            .and_then(|(_, valor)| valor.trim().parse::<usize>().ok())
            .unwrap_or(0);
        while cuerpo.len() < largo {
            let leido = flujo.read(&mut trozo).await.expect("read the body");
            cuerpo.extend_from_slice(&trozo[..leido]);
        }
        let ruta = cabeceras
            .split_whitespace()
            .nth(1)
            .unwrap_or_default()
            .to_owned();
        *registro.lock().expect("lock") =
            Some((ruta, String::from_utf8_lossy(&cuerpo).into_owned()));
        let crudo = format!(
            "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: {}\r\n\
             Connection: close\r\n\r\n{respuesta}",
            respuesta.len()
        );
        let _ = flujo.write_all(crudo.as_bytes()).await;
        let _ = flujo.shutdown().await;
    });
    (format!("http://{direccion}"), visto)
}

/// Sends one request and returns the path and the JSON body the engine received.
async fn lo_que_recibe_el_motor(
    peticion: CompletionRequest,
    respuesta: &'static str,
) -> (String, serde_json::Value) {
    let (url, visto) = motor(respuesta).await;
    let backend = LlamaCpp::new(&url, Duration::from_secs(5)).expect("endpoint");
    let _ = backend
        .complete(peticion)
        .await
        .expect("the engine answers");
    let (ruta, cuerpo) = visto
        .lock()
        .expect("lock")
        .clone()
        .expect("a request arrived");
    (
        ruta,
        serde_json::from_str(&cuerpo).expect("the body is JSON"),
    )
}

#[tokio::test]
async fn la_ruta_de_chat_pide_logprobs() {
    let peticion = CompletionRequest::greedy("cuanto es 2 + 2", 16)
        .con_sistema(Some("Responde de forma breve y directa."));
    let (ruta, cuerpo) = lo_que_recibe_el_motor(
        peticion,
        r#"{"choices":[{"message":{"content":"4"}}],"usage":{"completion_tokens":1}}"#,
    )
    .await;
    assert_eq!(ruta, "/v1/chat/completions");
    assert_eq!(
        cuerpo["logprobs"],
        serde_json::json!(true),
        "DEFECT REPRODUCED: the chat request does not ask the engine for log-probabilities: \
         {cuerpo}"
    );
    assert_eq!(
        cuerpo["top_logprobs"],
        serde_json::json!(1),
        "one alternative per token is enough: only the chosen token's probability is read"
    );
}

#[tokio::test]
async fn la_ruta_de_continuacion_pide_n_probs() {
    let (ruta, cuerpo) = lo_que_recibe_el_motor(
        CompletionRequest::greedy("dos mas dos", 16),
        r#"{"content":"son cuatro","timings":{"predicted_n":2,"predicted_ms":10.0}}"#,
    )
    .await;
    assert_eq!(ruta, "/completion");
    assert_eq!(
        cuerpo["n_probs"],
        serde_json::json!(1),
        "DEFECT REPRODUCED: the completion request does not ask the engine for token \
         probabilities: {cuerpo}"
    );
}

/// A caller that said nobody reads the confidence: the engine is not asked for what costs it
/// a tenth of its speed on a large vocabulary, by either of its two doors.
#[tokio::test]
async fn sin_quien_la_lea_no_se_piden_probabilidades() {
    let peticion = CompletionRequest::greedy("cuanto es 2 + 2", 16)
        .con_sistema(Some("Responde de forma breve y directa."))
        .sin_confianza(true);
    let (ruta, cuerpo) = lo_que_recibe_el_motor(
        peticion,
        r#"{"choices":[{"message":{"content":"4"}}],"usage":{"completion_tokens":1}}"#,
    )
    .await;
    assert_eq!(ruta, "/v1/chat/completions");
    assert!(
        cuerpo.get("logprobs").is_none() && cuerpo.get("top_logprobs").is_none(),
        "the chat request still asks for probabilities nobody reads: {cuerpo}"
    );
    let (ruta, cuerpo) = lo_que_recibe_el_motor(
        CompletionRequest::greedy("dos mas dos", 16).sin_confianza(true),
        r#"{"content":"son cuatro","timings":{"predicted_n":2,"predicted_ms":10.0}}"#,
    )
    .await;
    assert_eq!(ruta, "/completion");
    assert!(
        cuerpo.get("n_probs").is_none(),
        "the completion request still asks for probabilities nobody reads: {cuerpo}"
    );
    // Not asked to skip, the request is what it always was.
    let (_, cuerpo) = lo_que_recibe_el_motor(
        CompletionRequest::greedy("dos mas dos", 16).sin_confianza(false),
        r#"{"content":"son cuatro","timings":{"predicted_n":2,"predicted_ms":10.0}}"#,
    )
    .await;
    assert_eq!(cuerpo["n_probs"], serde_json::json!(1));
}

/// R149: asking for probabilities changes the request, not the instruction the model reads.
#[tokio::test]
async fn pedir_probabilidades_no_toca_la_instruccion_de_sistema() {
    let instruccion = "Responde de forma breve y directa.";
    let peticion = CompletionRequest::greedy("cuanto es 2 + 2", 16).con_sistema(Some(instruccion));
    let (_, cuerpo) =
        lo_que_recibe_el_motor(peticion, r#"{"choices":[{"message":{"content":"4"}}]}"#).await;
    assert_eq!(
        cuerpo["messages"],
        serde_json::json!([
            { "role": "system", "content": instruccion },
            { "role": "user", "content": "cuanto es 2 + 2" },
        ]),
        "the messages are exactly the instruction and the prompt, byte for byte"
    );
    assert_eq!(
        instruccion.len(),
        34,
        "the contract's instruction is 34 bytes"
    );
}
