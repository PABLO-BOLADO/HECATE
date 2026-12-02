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

use bis_comun::{
    Nodo, ServidorFalso, arrancar, arrancar_sin_motor, completar, servidor_falso_programable,
};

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

/// Whether the engine was asked for probabilities in the request that carried `mark`.
fn asked_for(motor: &ServidorFalso, mark: &str) -> Option<bool> {
    motor
        .cuerpos("/v1/chat/completions")
        .iter()
        .find(|cuerpo| cuerpo.to_string().contains(mark))
        .map(|cuerpo| cuerpo["logprobs"] == serde_json::json!(true))
}

/// The engine is spared the probabilities only when the caller said it reads none **and**
/// asked one model by its name. Absent, or asked of no model, the request is what it was.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn solo_quien_dice_que_no_la_lee_y_nombra_un_modelo_deja_de_pagarla() {
    let (motor, nodo) = montar().await;
    let ask = |cuerpo: serde_json::Value| {
        let ingress = nodo.ingress;
        async move {
            let (estado, valor) = completar(ingress, &cuerpo, PLAZO)
                .await
                .expect("the node answers");
            assert_eq!(estado, 200, "{valor}");
            valor
        }
    };
    let spared = ask(serde_json::json!({
        "prompt": "mark-spared", "model_id": "ncm-test", "confidence": false,
    }))
    .await;
    assert_eq!(
        asked_for(&motor, "mark-spared"),
        Some(false),
        "NOT SPARED: the caller reads no confidence and the engine was asked for it"
    );
    assert!(
        spared
            .get("confianza")
            .is_some_and(serde_json::Value::is_null),
        "a confidence nobody asked the engine for is null, and the key is there: {spared}"
    );
    // Said nothing: asked, as before the field existed (a cell of an older version).
    ask(serde_json::json!({ "prompt": "mark-silent", "model_id": "ncm-test" })).await;
    assert_eq!(asked_for(&motor, "mark-silent"), Some(true));
    // Said it reads it: asked.
    ask(serde_json::json!({
        "prompt": "mark-wanted", "model_id": "ncm-test", "confidence": true,
    }))
    .await;
    assert_eq!(asked_for(&motor, "mark-wanted"), Some(true));
    // No model named: what answers is the node's to decide, and its doubt needs the signal.
    ask(serde_json::json!({ "prompt": "mark-unnamed", "confidence": false })).await;
    assert_eq!(
        asked_for(&motor, "mark-unnamed"),
        Some(true),
        "LOST: a request that names no model was served without the signal doubt is decided on"
    );
}

/// By the standard door: `"logprobs": false` with a model named spares the engine; the same
/// asked of the tissue by its name does not, because doubt is decided on that signal.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn por_la_puerta_de_chat_logprobs_false_vale_solo_con_un_modelo_nombrado() {
    let (motor, nodo) = montar().await;
    let chat = |model: &'static str, mark: &'static str| {
        let ingress = nodo.ingress;
        async move {
            let cuerpo = serde_json::json!({
                "model": model,
                "messages": [{ "role": "user", "content": mark }],
                "logprobs": false,
            });
            let (estado, texto) = bis_comun::pedir(
                ingress,
                "POST",
                "/v1/chat/completions",
                Some(&cuerpo.to_string()),
                PLAZO,
            )
            .await
            .expect("the node answers");
            assert_eq!(estado, 200, "{texto}");
            serde_json::from_str::<serde_json::Value>(&texto).unwrap_or_default()
        }
    };
    let spared = chat("ncm-test", "mark-chat-named").await;
    assert_eq!(asked_for(&motor, "mark-chat-named"), Some(false));
    assert!(
        spared["hecate"]
            .get("confianza")
            .is_some_and(serde_json::Value::is_null),
        "{spared}"
    );
    chat("hecate", "mark-chat-tissue").await;
    assert_eq!(
        asked_for(&motor, "mark-chat-tissue"),
        Some(true),
        "LOST: asked of the tissue, the cell was served without the signal doubt is decided on"
    );
}

/// A node that reviews reads the confidence of every answer: no caller can tell it not to
/// compute it.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn un_nodo_que_revisa_la_pide_diga_lo_que_diga_quien_pregunta() {
    let motor = servidor_falso_programable(
        false,
        std::sync::Arc::new(|_, _| {
            serde_json::json!({
                "status": "ok",
                "choices": [{ "message": { "content": "una respuesta" } }],
                "usage": { "completion_tokens": 3 },
            })
        }),
    )
    .await;
    let extremo = format!("http://{}", motor.direccion);
    let nodo = arrancar_sin_motor(
        "nodo-que-revisa",
        "ncm-test",
        &[
            "--backend",
            "llama_cpp",
            "--backend-endpoint",
            &extremo,
            "--review",
        ],
        &[],
    )
    .await;
    let cuerpo = serde_json::json!({
        "prompt": "mark-reviewed", "model_id": "ncm-test", "confidence": false,
    });
    let (estado, valor) = completar(nodo.ingress, &cuerpo, PLAZO)
        .await
        .expect("the node answers");
    assert_eq!(estado, 200, "{valor}");
    assert_eq!(
        asked_for(&motor, "mark-reviewed"),
        Some(true),
        "LOST: a node that reviews served an answer without the signal its review reads"
    );
}

/// Asked at one cell for the model of another: what the caller said travels with the request,
/// and the cell that serves it spares its engine. Said nothing, the far cell is asked as ever.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn lo_que_dijo_quien_pregunta_viaja_con_la_peticion_a_la_celula_que_la_sirve() {
    let (motor, lejos) = montar().await;
    let address = format!("http://{}", lejos.ingress);
    let cerca = arrancar("cerca", "otro-modelo", &["--ingress-seed", &address], &[]).await;
    // Until the near cell knows who serves the model.
    let mut known = false;
    for _ in 0..200 {
        if let Some((200, body)) =
            bis_comun::pedir(cerca.ingress, "GET", "/v1/models", None, PLAZO).await
            && body.contains("ncm-test")
        {
            known = true;
            break;
        }
        tokio::time::sleep(Duration::from_millis(50)).await;
    }
    assert!(known, "the near cell never learnt the model of the far one");
    for (mark, said, asked) in [
        ("mark-far-spared", Some(false), false),
        ("mark-far-silent", None, true),
    ] {
        let mut cuerpo = serde_json::json!({ "prompt": mark, "model_id": "ncm-test" });
        if let Some(said) = said {
            cuerpo["confidence"] = serde_json::json!(said);
        }
        let (estado, valor) = completar(cerca.ingress, &cuerpo, PLAZO)
            .await
            .expect("the near cell answers");
        assert_eq!(estado, 200, "{valor}");
        assert_eq!(valor["served_by"], "nodo-confianza", "{valor}");
        assert_eq!(
            asked_for(&motor, mark),
            Some(asked),
            "{mark}: the far cell asked its engine for probabilities when it should not, or              did not when it should"
        );
    }
}
