//! A review that fires is a request that reaches the reviewer (T20), and the layer publishes
//! its own fire rate (T21, R199).
//!
//! # The defect
//!
//! `revisar_si_duda` built the review request and dropped it. The bus counted one more
//! `self_correction` and nothing travelled: 840 reviews counted on the bank, 0 sent.
//!
//! # The instrument
//!
//! One fake peer answers noise to a task of the bank, so every answer is below the threshold and
//! fires the layer. The fake records everything it receives. Each forwarded request is one
//! `POST`; whatever arrives beyond those, marked as a review, is a review that was really sent.
//!
//! The second test is the empty case: a node that knows nobody has nobody to ask, sends
//! nothing, and says so with a zero that is a real zero.

#![allow(clippy::unwrap_used, clippy::expect_used)]

mod bis_comun;

use std::time::Duration;

use bis_comun::{arrancar, completar, salud, servidor_falso_que_contesta};

/// Longer than the node's own judge deadline (30 s): the first score starts the embedding
/// sidecar, and with the whole workspace running that start has taken more than 20 s.
const PLAZO: Duration = Duration::from_secs(90);
const RESPUESTAS: usize = 8;
const TAREA: &str = "r20";
const RUIDO: &str = "zzz qqq xxx";

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn cada_revision_que_dispara_llega_al_revisor() {
    let tarea = hecate_node::benchmark_quality::TAREAS
        .iter()
        .find(|tarea| tarea.id == TAREA)
        .expect("the task is in the bank");
    let par = servidor_falso_que_contesta("celula-b", false, RUIDO.to_owned()).await;
    let semilla = format!("celula-b=http://{},modelo-b", par.direccion);
    let origen = arrancar(
        "celula-a",
        "modelo-a",
        &["--review", "--evaluate-quality", "--ingress-seed", &semilla],
        &[],
    )
    .await;

    for _ in 0..RESPUESTAS {
        let cuerpo = serde_json::json!({ "prompt": tarea.prompt, "model_id": "modelo-b" });
        let (estado, valor) = completar(origen.ingress, &cuerpo, PLAZO)
            .await
            .expect("the origin answers");
        assert_eq!(estado, 200, "{valor}");
        assert_eq!(valor["forwarded"], serde_json::json!(true), "{valor}");
    }
    // The reviews leave from detached tasks: the client is not made to wait for them.
    tokio::time::sleep(Duration::from_millis(1_000)).await;

    let cuerpos = par.cuerpos("/v1/completions");
    let de_revision = cuerpos
        .iter()
        .filter(|cuerpo| cuerpo["es_revision"] == serde_json::json!(true))
        .count();
    let reenvios = cuerpos.len() - de_revision;
    let (_, informe) = salud(origen.ingress, PLAZO).await.expect("/health");
    let revision = &informe["tissue"]["review"];
    println!(
        "bis102: the peer received {reenvios} forwards and {de_revision} review requests; the \
         node publishes {revision}"
    );
    assert_eq!(reenvios, RESPUESTAS, "one forward per answer");
    assert_eq!(
        de_revision, RESPUESTAS,
        "DEFECT REPRODUCED: {RESPUESTAS} answers below the threshold and {de_revision} review \
         requests reached the reviewer: the layer fires and does not send"
    );

    // R199: the layer declares its fire rate, with its denominator, and what it sent.
    assert_eq!(
        revision["opportunities"].as_u64(),
        Some(RESPUESTAS as u64),
        "{revision}"
    );
    assert_eq!(
        revision["fired"].as_u64(),
        Some(RESPUESTAS as u64),
        "{revision}"
    );
    assert_eq!(
        revision["sent"].as_u64(),
        Some(RESPUESTAS as u64),
        "{revision}"
    );
    assert_eq!(
        revision["answered"].as_u64(),
        Some(RESPUESTAS as u64),
        "{revision}"
    );
    assert_eq!(revision["fire_rate"].as_f64(), Some(1.0), "{revision}");

    // A review request does not start a review of its own on the node that receives it.
    let pregunta = cuerpos
        .iter()
        .find(|cuerpo| cuerpo["es_revision"] == serde_json::json!(true))
        .and_then(|cuerpo| cuerpo["prompt"].as_str())
        .expect("a review request with its question");
    assert!(
        pregunta.contains(tarea.prompt),
        "the review asks a question derived from the original prompt: {pregunta}"
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn sin_pares_no_hay_oportunidad_y_no_se_envia_nada() {
    let solo = arrancar(
        "celula-sola",
        "modelo-a",
        &["--review", "--evaluate-quality"],
        &[],
    )
    .await;
    for indice in 0..5 {
        let cuerpo = serde_json::json!({ "prompt": bis_comun::prompt_del_banco(indice) });
        let (estado, valor) = completar(solo.ingress, &cuerpo, PLAZO)
            .await
            .expect("the node answers");
        assert_eq!(estado, 200, "{valor}");
    }
    let (_, informe) = salud(solo.ingress, PLAZO).await.expect("/health");
    let revision = &informe["tissue"]["review"];
    assert_eq!(
        revision["opportunities"].as_u64(),
        Some(0),
        "DEFECT REPRODUCED if the field is missing: a node without peers has no opportunity to \
         review and has to say so: {revision}"
    );
    assert_eq!(revision["sent"].as_u64(), Some(0), "{revision}");
    assert!(
        revision["fire_rate"].is_null(),
        "with no opportunity there is no rate: a 0.0 would be a measurement nobody made: \
         {revision}"
    );
}
