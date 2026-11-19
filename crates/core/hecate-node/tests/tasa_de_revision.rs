//! The review layer fires on everything, and what it fires never leaves the node.
//!
//! # The first defect: the order of two calls
//!
//! `complete` runs `revisar_capa5` **before** `anotar_calidad`. The review reads the confidence of
//! the answer from its `quality_score`, which does not exist yet; it falls through a lookup of
//! the local quality that never hits, and lands on `CONFIANZA_DESCONOCIDA = 0.5`. The review
//! threshold is `UMBRAL_REVISION = 0.7`, and `0.5 < 0.7` always. So every answer of a node that
//! knows at least one other cell asks for a review, whatever the judge is about to say of it.
//!
//! The first test makes the judge say the answer is good —the "peer" answers the reference of a
//! task of the bank, so the node's own `quality_score` is far above the threshold— and counts
//! the reviews. The right count is zero.
//!
//! # The second defect: the review is counted and not sent
//!
//! `revisar_si_duda` builds the review request and drops it (`let _peticion = ...`). The bus
//! counts one more `self_correction`; nothing travels to the reviewer. The second test puts a
//! fake peer on the other end and counts what reaches it.
//!
//! The two defects have to be fixed **in that order**. Sending the reviews while the layer still
//! fires on everything would turn every answer into two requests.
//!
//! This file only **reproduces**. No fix for either is in round 101's phases.

#![allow(clippy::unwrap_used, clippy::expect_used)]

mod bis_comun;

use std::time::Duration;

use bis_comun::{Nodo, ServidorFalso, arrancar, completar, salud, servidor_falso_que_contesta};

/// Longer than the node's own judge deadline (30 s): the first score starts the embedding
/// sidecar, and with the whole workspace running that start has taken more than 20 s.
const PLAZO: Duration = Duration::from_secs(90);
/// `cableado::UMBRAL_REVISION`.
const UMBRAL_REVISION: f64 = 0.7;
/// Forwarded answers per test.
const RESPUESTAS: usize = 10;
/// A task of the bank whose reference is a sentence, not a single token.
const TAREA: &str = "r20";

/// What the fake peer answers: the task's reference, or noise no judge can score above zero.
#[derive(Clone, Copy)]
enum Respuesta {
    LaReferencia,
    Ruido,
}

/// An origin that knows one peer, and that peer is a fake that answers as told.
async fn montar(banderas: &[&str], respuesta: Respuesta) -> (ServidorFalso, Nodo, &'static str) {
    let tarea = hecate_node::benchmark_quality::TAREAS
        .iter()
        .find(|tarea| tarea.id == TAREA)
        .expect("the task is in the bank");
    let texto = match respuesta {
        Respuesta::LaReferencia => tarea.referencia.to_owned(),
        Respuesta::Ruido => "zzz qqq xxx".to_owned(),
    };
    let par = servidor_falso_que_contesta("celula-b", false, texto).await;
    let semilla = format!("celula-b=http://{},modelo-b", par.direccion);
    let mut extra = vec!["--review", "--ingress-seed", semilla.as_str()];
    extra.extend_from_slice(banderas);
    let origen = arrancar("celula-a", "modelo-a", &extra, &[]).await;
    (par, origen, tarea.prompt)
}

/// Sends the task to the origin, forwarded to the peer, and returns the replies.
async fn preguntar(origen: &Nodo, prompt: &str) -> Vec<serde_json::Value> {
    let mut respuestas = Vec::with_capacity(RESPUESTAS);
    for _ in 0..RESPUESTAS {
        let cuerpo = serde_json::json!({ "prompt": prompt, "model_id": "modelo-b" });
        let (estado, valor) = completar(origen.ingress, &cuerpo, PLAZO)
            .await
            .expect("the origin answers");
        assert_eq!(estado, 200, "{valor}");
        assert_eq!(valor["forwarded"], serde_json::json!(true), "{valor}");
        respuestas.push(valor);
    }
    respuestas
}

async fn revisiones(origen: &Nodo) -> u64 {
    let (_, informe) = salud(origen.ingress, PLAZO).await.expect("/health");
    informe["tissue"]["bus"]["self_correction"]
        .as_u64()
        .expect("the bus counts its reviews")
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn una_respuesta_que_el_juez_aprueba_no_pide_revision() {
    let (_par, origen, prompt) = montar(&["--evaluate-quality"], Respuesta::LaReferencia).await;
    let respuestas = preguntar(&origen, prompt).await;

    // The precondition, read from the replies themselves: the node's own score of every answer
    // is above the review threshold. It holds with either judge, because the answer **is** the
    // reference.
    let notas: Vec<f64> = respuestas
        .iter()
        .map(|valor| valor["quality_score"].as_f64().expect("quality_score"))
        .collect();
    let minima = notas.iter().copied().fold(f64::INFINITY, f64::min);
    assert!(
        minima >= UMBRAL_REVISION,
        "precondition: every answer is scored at or above {UMBRAL_REVISION}; lowest {minima}"
    );

    let pedidas = revisiones(&origen).await;
    println!(
        "bis: review fire rate {pedidas}/{RESPUESTAS} on answers whose own quality_score was \
         >= {minima} (threshold {UMBRAL_REVISION})"
    );
    assert_eq!(
        pedidas, 0,
        "DEFECT REPRODUCED: {pedidas} of {RESPUESTAS} answers asked for a review although the \
         node's own judge scored each of them {minima} or more, above the threshold \
         {UMBRAL_REVISION}: the review runs before the score exists and reads the constant 0.5"
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn una_revision_contada_es_una_revision_enviada() {
    // Adapted in prompt 102-bis. This test used to rely on the layer firing on every answer;
    // that was the defect, and it is fixed. For the layer to fire now the answer has to be bad:
    // the peer answers noise, which the node scores when it arrives (a forwarded answer is
    // always scored for the routing table, with or without `--evaluate-quality`).
    let (par, origen, prompt) = montar(&[], Respuesta::Ruido).await;
    let _ = preguntar(&origen, prompt).await;
    // A review sent from a detached task would still be on its way.
    tokio::time::sleep(Duration::from_millis(800)).await;

    let contadas = revisiones(&origen).await;
    let recibidas = par
        .vistas
        .lock()
        .expect("lock")
        .iter()
        .filter(|(metodo, _, _)| metodo == "POST")
        .count();
    // The peer is the only other cell: every forward and every review can only go to it.
    let por_el_cable = recibidas.saturating_sub(RESPUESTAS);
    println!(
        "bis: {contadas} reviews counted for {RESPUESTAS} answers; the only peer received \
         {recibidas} requests, {RESPUESTAS} of them the forwards: {por_el_cable} review requests \
         on the wire"
    );
    assert!(
        contadas > 0,
        "the layer has to fire for this test to measure anything: {contadas} reviews counted"
    );
    assert_eq!(
        por_el_cable as u64, contadas,
        "DEFECT REPRODUCED: the bus counted {contadas} reviews and {por_el_cable} review requests \
         reached the only peer: the request is built and dropped, so `self_correction` counts a \
         layer that does not run"
    );
}
