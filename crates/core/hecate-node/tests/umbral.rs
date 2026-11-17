//! The review thresholds are points of a distribution, and the node says which (T19, R200).
//!
//! # The defect
//!
//! `UMBRAL_REVISION = 0.7` was an absolute number. Against the node's own score on the bank it
//! sits at the 92nd percentile: even reading the real score, the layer would have sent nine
//! answers of every ten to review. A threshold with no distribution behind it is an opinion.
//!
//! # What is asserted
//!
//! `scripts/bis102-revision.py` scores the 840 existing answers with the two signals the review
//! reads and writes their percentiles to `examples/bis102-revision.json`. The node publishes the
//! thresholds it applies and the percentile they claim. This test fails unless the two agree: a
//! constant edited by hand, without re-measuring, goes red here.

#![allow(clippy::unwrap_used, clippy::expect_used)]

mod bis_comun;

use std::path::PathBuf;
use std::time::Duration;

use bis_comun::{arrancar, salud};

const PLAZO: Duration = Duration::from_secs(20);

fn artefacto() -> serde_json::Value {
    let ruta =
        PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../../examples/bis102-revision.json");
    let texto = std::fs::read_to_string(&ruta)
        .unwrap_or_else(|error| panic!("{}: {error}", ruta.display()));
    serde_json::from_str(&texto).expect("the artifact is JSON")
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn los_umbrales_que_el_nodo_publica_son_los_percentiles_medidos() {
    let medido = artefacto();
    let nodo = arrancar("nodo-umbral", "ncm-test", &[], &[]).await;
    let (_, informe) = salud(nodo.ingress, PLAZO).await.expect("/health");
    let revision = &informe["tissue"]["review"];
    assert!(
        revision.is_object(),
        "DEFECT REPRODUCED: the node does not publish the thresholds of its review layer: \
         `/health.tissue.review` is {revision}"
    );

    for (senal, clave) in [
        ("nota", "threshold_score"),
        ("confianza", "threshold_confidence"),
    ] {
        let del_nodo = revision[clave].as_f64().expect(clave);
        let del_banco = medido[senal]["umbral"]
            .as_f64()
            .expect("the measured threshold");
        let percentil = medido[senal]["percentil_del_umbral"]
            .as_u64()
            .expect("percentile");
        println!(
            "bis102: {clave} = {del_nodo}; P{percentil} of the bank's {senal} = {del_banco}; the \
             old 0.7 sits at P{}",
            medido[senal]["donde_cae_el_umbral_anterior"]["percentil"]
        );
        assert!(
            (del_nodo - del_banco).abs() < 1e-6,
            "the node applies {del_nodo} as `{clave}` and P{percentil} of the measured \
             distribution is {del_banco}: re-run scripts/bis102-revision.py or fix the constant"
        );
        assert_eq!(
            revision["percentile"].as_u64(),
            Some(percentil),
            "the node declares the percentile its thresholds are"
        );
        // The value really is that percentile of the published distribution.
        let publicado = medido[senal]["percentiles"][percentil.to_string()]
            .as_f64()
            .expect("the percentile is in the published distribution");
        assert!((publicado - del_banco).abs() < 1e-9);
    }
}
