//! The confidence the review sees is the answer's real score, not a constant (T17, T18).
//!
//! # The defect
//!
//! `complete` ran `revisar_capa5` before `anotar_calidad`. The review read `quality_score` before
//! it existed and fell to `CONFIANZA_DESCONOCIDA = 0.5`, below the threshold, for **every**
//! answer: it could not tell a good answer from a bad one, because it had not looked at either.
//!
//! # The instrument
//!
//! Two fake peers answer the same task of the bank. One answers the task's reference, which any
//! judge scores at the top; the other answers noise, which any judge scores at the bottom. The
//! node forwards the same number of requests to each. A review layer that reads the real score
//! fires on the noise and only on the noise.
//!
//! Before the fix it fired on all of them; this file was run against that code and seen red.

#![allow(clippy::unwrap_used, clippy::expect_used)]

mod bis_comun;

use std::time::Duration;

use bis_comun::{arrancar, completar, salud, servidor_falso_que_contesta};

/// Longer than the node's own judge deadline (30 s): the first score starts the embedding
/// sidecar, and with the whole workspace running that start has taken more than 20 s.
const PLAZO: Duration = Duration::from_secs(90);
/// Answers forwarded to each of the two peers.
const POR_PAR: usize = 6;
const TAREA: &str = "r20";
/// Shares no word and no meaning with any reference of the bank.
const RUIDO: &str = "zzz qqq xxx";

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn la_revision_dispara_en_las_respuestas_malas_y_solo_en_ellas() {
    let tarea = hecate_node::benchmark_quality::TAREAS
        .iter()
        .find(|tarea| tarea.id == TAREA)
        .expect("the task is in the bank");
    let bueno = servidor_falso_que_contesta("par-bueno", false, tarea.referencia.to_owned()).await;
    let malo = servidor_falso_que_contesta("par-malo", false, RUIDO.to_owned()).await;
    let semilla_buena = format!("par-bueno=http://{},modelo-bueno", bueno.direccion);
    let semilla_mala = format!("par-malo=http://{},modelo-malo", malo.direccion);
    let origen = arrancar(
        "celula-a",
        "modelo-a",
        &[
            "--review",
            "--evaluate-quality",
            "--ingress-seed",
            &semilla_buena,
            "--ingress-seed",
            &semilla_mala,
        ],
        &[],
    )
    .await;

    let mut notas_buenas = Vec::new();
    let mut notas_malas = Vec::new();
    for _ in 0..POR_PAR {
        for (modelo, notas) in [
            ("modelo-bueno", &mut notas_buenas),
            ("modelo-malo", &mut notas_malas),
        ] {
            let cuerpo = serde_json::json!({ "prompt": tarea.prompt, "model_id": modelo });
            let (estado, valor) = completar(origen.ingress, &cuerpo, PLAZO)
                .await
                .expect("the origin answers");
            assert_eq!(estado, 200, "{valor}");
            assert_eq!(valor["forwarded"], serde_json::json!(true), "{valor}");
            notas.push(valor["quality_score"].as_f64().expect("quality_score"));
        }
    }
    // The precondition: the node's own judge puts the two kinds of answer far apart.
    let peor_buena = notas_buenas.iter().copied().fold(f64::INFINITY, f64::min);
    let mejor_mala = notas_malas
        .iter()
        .copied()
        .fold(f64::NEG_INFINITY, f64::max);
    assert!(
        peor_buena > 0.9 && mejor_mala < 0.3,
        "precondition: good answers score above 0.9 and bad ones below 0.3; got {peor_buena} \
         and {mejor_mala}"
    );

    let (_, informe) = salud(origen.ingress, PLAZO).await.expect("/health");
    let pedidas = informe["tissue"]["bus"]["self_correction"]
        .as_u64()
        .expect("the bus counts its reviews");
    println!(
        "bis102: {pedidas} reviews for {POR_PAR} good answers (score >= {peor_buena}) and \
         {POR_PAR} bad ones (score <= {mejor_mala})"
    );
    assert_eq!(
        pedidas,
        POR_PAR as u64,
        "DEFECT REPRODUCED: {pedidas} reviews for {POR_PAR} good answers and {POR_PAR} bad ones: \
         the review has to fire on the bad ones and only on them. Firing on all {} means it \
         does not read the score",
        2 * POR_PAR
    );
}
