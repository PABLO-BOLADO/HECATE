//! The confidence of an answer reaches the node's reply, and it is not a constant (T10 to T12).
//!
//! The engine already computes the probability of every token it writes. Before prompt 102-bis
//! the node never asked for it, and a reply carried no confidence at all; inside the bus the
//! stand-in was the constant `CONFIANZA_DESCONOCIDA = 0.5`.
//!
//! The "engine" here is a fake `llama-server`: it answers the chat dialect and attaches
//! per-token log-probabilities that depend on the prompt. No model is loaded and nothing is
//! generated. The node is the real binary with `--backend llama_cpp`.
//!
//! Three things are asserted, and the last two are the same bet with the opposite sign:
//!
//! * the field travels from the engine to the JSON of `/v1/completions`;
//! * two different answers publish **different** confidences (a field that always says the same
//!   is worse than no field: it looks like a measurement);
//! * an answer without log-probabilities publishes `null`, never `0.5`.

#![allow(clippy::unwrap_used, clippy::expect_used)]

mod bis_comun;

use std::time::Duration;

use bis_comun::{Nodo, ServidorFalso, arrancar_sin_motor, completar, servidor_falso_programable};

const PLAZO: Duration = Duration::from_secs(20);

/// Token log-probabilities the fake engine attaches, by what the prompt contains.
fn logprobs_de(prompt: &str) -> Option<Vec<f64>> {
    if prompt.contains("segura") {
        Some(vec![-0.01, -0.02, -0.03])
    } else if prompt.contains("dudosa") {
        Some(vec![-1.2, -0.9, -2.1])
    } else {
        None
    }
}

/// `exp(mean(logprobs))`, the formula the adapter documents.
fn confianza_esperada(logprobs: &[f64]) -> f64 {
    (logprobs.iter().sum::<f64>() / logprobs.len() as f64).exp()
}

/// A fake `llama-server` and a node whose backend is that fake.
async fn montar() -> (ServidorFalso, Nodo) {
    let motor = servidor_falso_programable(
        false,
        std::sync::Arc::new(|_, cuerpo| {
            let peticion: serde_json::Value = serde_json::from_str(cuerpo).unwrap_or_default();
            let prompt = peticion["messages"][1]["content"]
                .as_str()
                .or_else(|| peticion["prompt"].as_str())
                .unwrap_or_default()
                .to_owned();
            let mut eleccion = serde_json::json!({ "message": { "content": "una respuesta" } });
            if let Some(logprobs) = logprobs_de(&prompt) {
                let contenido: Vec<serde_json::Value> = logprobs
                    .iter()
                    .map(|valor| serde_json::json!({ "token": "x", "logprob": valor }))
                    .collect();
                eleccion["logprobs"] = serde_json::json!({ "content": contenido });
            }
            serde_json::json!({
                "status": "ok",
                "choices": [eleccion],
                "usage": { "completion_tokens": 3 },
            })
        }),
    )
    .await;
    let extremo = format!("http://{}", motor.direccion);
    let nodo = arrancar_sin_motor(
        "nodo-confianza",
        "ncm-test",
        &["--backend", "llama_cpp", "--backend-endpoint", &extremo],
        &[],
    )
    .await;
    (motor, nodo)
}

async fn preguntar(nodo: &Nodo, prompt: &str) -> serde_json::Value {
    let cuerpo = serde_json::json!({ "prompt": prompt });
    let (estado, valor) = completar(nodo.ingress, &cuerpo, PLAZO)
        .await
        .expect("the node answers");
    assert_eq!(estado, 200, "{valor}");
    valor
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn dos_respuestas_distintas_publican_confianzas_distintas() {
    let (motor, nodo) = montar().await;
    let segura = preguntar(&nodo, "bis102: una pregunta segura").await;
    let dudosa = preguntar(&nodo, "bis102: una pregunta dudosa").await;

    // The node asked the engine for the probabilities: without that nothing below can hold.
    let pedidas = motor
        .cuerpos("/v1/chat/completions")
        .iter()
        .filter(|cuerpo| cuerpo["logprobs"] == serde_json::json!(true))
        .count();
    assert_eq!(
        pedidas, 2,
        "DEFECT REPRODUCED: the node did not ask the engine for log-probabilities in its 2 \
         requests ({pedidas} asked)"
    );

    let (alta, baja) = (segura["confianza"].as_f64(), dudosa["confianza"].as_f64());
    println!("bis102: confidence of the sure answer {alta:?}, of the doubtful one {baja:?}");
    let (Some(alta), Some(baja)) = (alta, baja) else {
        panic!(
            "DEFECT REPRODUCED: the reply carries no `confianza`: sure {segura}, doubtful {dudosa}"
        );
    };
    let esperada_alta = confianza_esperada(&logprobs_de("segura").expect("logprobs"));
    let esperada_baja = confianza_esperada(&logprobs_de("dudosa").expect("logprobs"));
    assert!(
        (alta - esperada_alta).abs() < 1e-4 && (baja - esperada_baja).abs() < 1e-4,
        "the confidence is exp(mean logprob): expected {esperada_alta} and {esperada_baja}, got \
         {alta} and {baja}"
    );
    assert!(
        alta > baja && (alta - baja).abs() > 0.1,
        "two different answers publish different confidences: {alta} and {baja}"
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn sin_logprobs_la_confianza_es_null_y_nunca_un_medio() {
    let (_motor, nodo) = montar().await;
    let valor = preguntar(&nodo, "bis102: el motor no dice nada de esta").await;
    println!(
        "bis102: confidence without log-probabilities: {}",
        valor["confianza"]
    );
    assert!(
        valor.get("confianza").is_some(),
        "DEFECT REPRODUCED: the reply has no `confianza` key at all, so a reader cannot tell a \
         node that has no signal from a node that does not know the field: {valor}"
    );
    assert!(
        valor["confianza"].is_null(),
        "without log-probabilities the confidence is null, never a number: {}",
        valor["confianza"]
    );
}
