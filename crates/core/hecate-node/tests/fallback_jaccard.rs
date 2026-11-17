//! D5: without its interpreter the judge falls back to Jaccard, and the node does not say so.
//!
//! # The defect
//!
//! A binary copied to a machine without the virtual environment cannot start the embedding
//! sidecar. It keeps scoring —with Jaccard, another judge— and that score feeds the routing. The
//! client counts the fall and has a stable label for its state (`no_arranco`, documented as "for
//! `/health`"), but `/health` publishes neither. Two nodes score the same answer with different
//! judges and nothing an operator can read tells them apart.
//!
//! # What is asserted
//!
//! 1. The precondition, by behaviour: the `quality_score` of the answer **is** the Jaccard score.
//! 2. The defect: `/health` has to say that the judge did not start. Red today.
//!
//! This file only **reproduces**. The fix belongs to round 101.

#![allow(clippy::unwrap_used, clippy::expect_used)]

mod bis_comun;

use std::time::Duration;

use bis_comun::{
    VARIABLE_PYTHON, VARIABLE_SCRIPT, arrancar, completar, directorio, prompt_del_banco, salud,
};

const PLAZO: Duration = Duration::from_secs(30);

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn sin_venv_el_juez_cae_a_jaccard_y_health_tiene_que_decirlo() {
    // A machine without the environment: neither the interpreter nor the script exist.
    let vacio = directorio("fallback");
    let entorno = vec![
        (
            VARIABLE_PYTHON.to_owned(),
            vacio
                .join("no-venv")
                .join("python.exe")
                .display()
                .to_string(),
        ),
        (
            VARIABLE_SCRIPT.to_owned(),
            vacio.join("no-script.py").display().to_string(),
        ),
    ];
    let nodo = arrancar(
        "nodo-copiado",
        "ncm-test",
        &["--evaluate-quality"],
        &entorno,
    )
    .await;

    let tarea = &hecate_node::benchmark_quality::TAREAS[0];
    let cuerpo = serde_json::json!({ "prompt": prompt_del_banco(0) });
    let (estado, valor) = completar(nodo.ingress, &cuerpo, PLAZO)
        .await
        .expect("the node answers without its sidecar");
    assert_eq!(estado, 200, "{valor}");
    let texto = valor["text"].as_str().expect("text");
    let nota = valor["quality_score"].as_f64().expect("quality_score");
    let jaccard = f64::from(mesh_quality::reference::jaccard_con_referencia(
        tarea.referencia,
        texto,
    ));
    println!(
        "bis: quality_score {nota} with the sidecar absent; Jaccard of the same pair {jaccard}"
    );
    assert!(
        (nota - jaccard).abs() < 1e-6,
        "precondition: without the sidecar the score is the Jaccard fallback ({jaccard}), got \
         {nota}. If this fails the node found a working sidecar and the test measured nothing"
    );

    let (_, informe) = salud(nodo.ingress, PLAZO).await.expect("/health");
    let publicado = informe.to_string();
    assert!(
        publicado.contains("no_arranco"),
        "DEFECT REPRODUCED: the judge fell back to Jaccard (score {nota}) and `/health` does not \
         say so anywhere: the stable label `no_arranco` is absent from {publicado}"
    );
}
