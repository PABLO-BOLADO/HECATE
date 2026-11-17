//! The confidence derived from the engine's log-probabilities, and its formula (T8, T9).
//!
//! ```text
//! confianza = exp( mean over the generated tokens of ln p(token) )
//! ```
//!
//! Dimensionless, in `(0, 1]`: the geometric mean of the token probabilities. This file pins the
//! formula, the two shapes in which `llama-server` publishes the probabilities, and the cases
//! with no signal, which are `None` and never a constant.
//!
//! It uses the field `CompletionResponse::confianza`, so against the code before prompt 102-bis
//! it does not compile: its red is a compile error. The runtime red of the same change is in
//! `logprob.rs`.

#![allow(clippy::unwrap_used, clippy::expect_used)]

use std::time::Duration;

use mesh_worker_net::backend::{CompletionResponse, LlamaCpp, confianza_de_logprobs};
use mesh_worker_net::{CompletionRequest, InferenceBackend};
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::TcpListener;

/// A fake engine that answers `respuesta` to its one request.
async fn motor(respuesta: String) -> String {
    let escucha = TcpListener::bind("127.0.0.1:0").await.expect("bind");
    let direccion = escucha.local_addr().expect("address");
    tokio::spawn(async move {
        let (mut flujo, _) = escucha.accept().await.expect("accept");
        let mut buffer = vec![0_u8; 16384];
        let _ = flujo.read(&mut buffer).await;
        let crudo = format!(
            "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: {}\r\n\
             Connection: close\r\n\r\n{respuesta}",
            respuesta.len()
        );
        let _ = flujo.write_all(crudo.as_bytes()).await;
        let _ = flujo.shutdown().await;
    });
    format!("http://{direccion}")
}

async fn por_chat(respuesta: serde_json::Value) -> CompletionResponse {
    let url = motor(respuesta.to_string()).await;
    let backend = LlamaCpp::new(&url, Duration::from_secs(5)).expect("endpoint");
    backend
        .complete(CompletionRequest::greedy("pregunta", 16).con_sistema(Some("sistema")))
        .await
        .expect("the engine answers")
}

async fn por_continuacion(respuesta: serde_json::Value) -> CompletionResponse {
    let url = motor(respuesta.to_string()).await;
    let backend = LlamaCpp::new(&url, Duration::from_secs(5)).expect("endpoint");
    backend
        .complete(CompletionRequest::greedy("pregunta", 16))
        .await
        .expect("the engine answers")
}

fn cerca(obtenida: Option<f32>, esperada: f64) -> bool {
    obtenida.is_some_and(|valor| (f64::from(valor) - esperada).abs() < 1e-5)
}

#[test]
fn la_formula_es_la_media_geometrica_de_las_probabilidades() {
    // Three tokens with probabilities 0.9, 0.5 and 0.2: their geometric mean.
    let logprobs = [0.9_f64.ln(), 0.5_f64.ln(), 0.2_f64.ln()];
    let esperada = (0.9_f64 * 0.5 * 0.2).powf(1.0 / 3.0);
    assert!(cerca(confianza_de_logprobs(&logprobs), esperada));
    // A certain answer is 1, whatever its length: the mean does not punish length.
    assert!(cerca(confianza_de_logprobs(&[0.0; 40]), 1.0));
}

#[test]
fn sin_senal_no_hay_confianza_y_no_se_inventa() {
    assert_eq!(confianza_de_logprobs(&[]), None, "no tokens, no confidence");
    assert_eq!(
        confianza_de_logprobs(&[-0.1, 0.3]),
        None,
        "a positive value is not a log-probability"
    );
    assert_eq!(confianza_de_logprobs(&[-0.1, f64::NAN]), None);
    assert_eq!(confianza_de_logprobs(&[f64::NEG_INFINITY]), None);
}

#[tokio::test]
async fn el_dialecto_de_chat_trae_la_confianza() {
    let respuesta = por_chat(serde_json::json!({
        "choices": [{
            "message": { "content": "cuatro" },
            "logprobs": { "content": [
                { "token": "cu", "logprob": -0.1, "top_logprobs": [] },
                { "token": "atro", "logprob": -0.3, "top_logprobs": [] },
            ]},
        }],
        "usage": { "completion_tokens": 2 },
    }))
    .await;
    assert_eq!(respuesta.text, "cuatro");
    assert!(
        cerca(respuesta.confianza, (-0.2_f64).exp()),
        "{:?}",
        respuesta.confianza
    );
}

#[tokio::test]
async fn sin_logprobs_el_dialecto_de_chat_da_none() {
    let respuesta = por_chat(serde_json::json!({
        "choices": [{ "message": { "content": "cuatro" } }],
    }))
    .await;
    assert_eq!(respuesta.confianza, None);
    let vacia = por_chat(serde_json::json!({
        "choices": [{ "message": { "content": "" }, "logprobs": { "content": [] } }],
    }))
    .await;
    assert_eq!(
        vacia.confianza, None,
        "an empty list of tokens is no signal"
    );
}

#[tokio::test]
async fn la_continuacion_lee_las_dos_formas_del_servidor() {
    // The current shape: the chosen token's log-probability.
    let nueva = por_continuacion(serde_json::json!({
        "content": "son cuatro",
        "completion_probabilities": [
            { "token": "son", "logprob": -0.2 },
            { "token": " cuatro", "logprob": -0.6 },
        ],
    }))
    .await;
    assert!(
        cerca(nueva.confianza, (-0.4_f64).exp()),
        "{:?}",
        nueva.confianza
    );

    // The older shape: the chosen token as `content`, candidates with linear probabilities.
    let vieja = por_continuacion(serde_json::json!({
        "content": "son cuatro",
        "completion_probabilities": [
            { "content": "son", "probs": [{ "tok_str": "son", "prob": 0.8 }] },
            { "content": " cuatro", "probs": [{ "tok_str": " cuatro", "prob": 0.5 }] },
        ],
    }))
    .await;
    assert!(
        cerca(vieja.confianza, (0.8_f64 * 0.5).sqrt()),
        "{:?}",
        vieja.confianza
    );
}

#[tokio::test]
async fn un_token_elegido_fuera_de_los_candidatos_deja_la_confianza_en_none() {
    // With sampling the engine may choose a token that is not among the candidates it was
    // asked to list. The probability of another token is not this token's.
    let respuesta = por_continuacion(serde_json::json!({
        "content": "son cinco",
        "completion_probabilities": [
            { "content": "son", "probs": [{ "tok_str": "son", "prob": 0.8 }] },
            { "content": " cinco", "probs": [{ "tok_str": " cuatro", "prob": 0.9 }] },
        ],
    }))
    .await;
    assert_eq!(respuesta.confianza, None);
}

#[test]
fn una_respuesta_serializada_antes_del_campo_se_sigue_leyendo() {
    // R154: the contract as it was before the field.
    let vieja = r#"{"text":"hola","tokens":1,"latency_ms":2.0,"backend":"llama_cpp"}"#;
    let leida: CompletionResponse = serde_json::from_str(vieja).expect("the old shape is read");
    assert_eq!(leida.text, "hola");
    assert_eq!(leida.confianza, None);
    // And the new shape, read back.
    let nueva = serde_json::to_string(&leida).expect("serialize");
    let otra: CompletionResponse = serde_json::from_str(&nueva).expect("round trip");
    assert_eq!(otra, leida);
}
