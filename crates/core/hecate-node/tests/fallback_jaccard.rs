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
//! # The precondition, and why it changed
//!
//! The first version of this test scored the mock engine's text, for which **both** judges say
//! 0: it could not tell the fallback from its absence. The answer now comes from a fake peer and
//! is a real answer of the bank (`examples/emergence-raw-v2.json`, task `r20`, cell
//! `llama-3.2-3b`) on which the two judges disagree by more than half a point: the embedding
//! judge scored it 0.795538 and Jaccard scores it 3/11. `scripts/bis-fallback-v101ter.py` found
//! the pair and checks that these constants are still the ones in its artifact.
//!
//! # What is asserted
//!
//! 1. The precondition, by behaviour: the `quality_score` of the answer **is** the Jaccard score,
//!    and it is far from the embedding score.
//! 2. The defect: `/health` has to say that the judge did not start. Red today.
//!
//! This file only **reproduces**. The fix belongs to round 101.

#![allow(clippy::unwrap_used, clippy::expect_used)]

mod bis_comun;

use std::time::Duration;

use bis_comun::{
    VARIABLE_PYTHON, VARIABLE_PYTHON_101, VARIABLE_SCRIPT, VARIABLE_SCRIPT_101, arrancar,
    completar, directorio, salud, servidor_falso_que_contesta,
};

const PLAZO: Duration = Duration::from_secs(30);

/// The pair. Keep in step with `examples/bis-fallback-v101ter.json`.
const TAREA: &str = "r20";
const RESPUESTA: &str = "Si A implica B y A es cierto, entonces se deduce que B es cierto.";
/// What the embedding judge gave this pair when it was measured.
const NOTA_DE_EMBEDDINGS: f64 = 0.795_538;
/// The smallest gap between the two judges that makes the precondition mean something.
const DIFERENCIA_MINIMA: f64 = 0.1;

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn sin_venv_el_juez_cae_a_jaccard_y_health_tiene_que_decirlo() {
    let tarea = hecate_node::benchmark_quality::TAREAS
        .iter()
        .find(|tarea| tarea.id == TAREA)
        .expect("the task is in the bank");
    let jaccard = f64::from(mesh_quality::reference::jaccard_con_referencia(
        tarea.referencia,
        RESPUESTA,
    ));
    assert!(
        jaccard > 0.0 && (NOTA_DE_EMBEDDINGS - jaccard).abs() > DIFERENCIA_MINIMA,
        "the pair has to separate the two judges: Jaccard {jaccard}, embeddings \
         {NOTA_DE_EMBEDDINGS}"
    );

    // A machine without the environment: neither the interpreter nor the script exist, under
    // either family of variable names.
    let vacio = directorio("fallback");
    let python = vacio
        .join("no-venv")
        .join("python.exe")
        .display()
        .to_string();
    let script = vacio.join("no-script.py").display().to_string();
    let entorno = vec![
        (VARIABLE_PYTHON.to_owned(), python.clone()),
        (VARIABLE_SCRIPT.to_owned(), script.clone()),
        (VARIABLE_PYTHON_101.to_owned(), python),
        (VARIABLE_SCRIPT_101.to_owned(), script),
    ];
    let par = servidor_falso_que_contesta("nodo-par", false, RESPUESTA.to_owned()).await;
    let semilla = format!("nodo-par=http://{},ncm-remoto", par.direccion);
    let nodo = arrancar(
        "nodo-copiado",
        "ncm-test",
        &["--evaluate-quality", "--ingress-seed", &semilla],
        &entorno,
    )
    .await;

    let cuerpo = serde_json::json!({ "prompt": tarea.prompt, "model_id": "ncm-remoto" });
    let (estado, valor) = completar(nodo.ingress, &cuerpo, PLAZO)
        .await
        .expect("the node answers without its sidecar");
    assert_eq!(estado, 200, "{valor}");
    assert_eq!(valor["text"].as_str(), Some(RESPUESTA), "{valor}");
    let nota = valor["quality_score"].as_f64().expect("quality_score");
    println!(
        "bis: quality_score {nota} with the sidecar absent; Jaccard of the pair {jaccard}; the \
         embedding judge gave it {NOTA_DE_EMBEDDINGS}"
    );
    assert!(
        (nota - jaccard).abs() < 1e-6,
        "precondition: without the sidecar the score is the Jaccard fallback ({jaccard}), got \
         {nota}. If it is near {NOTA_DE_EMBEDDINGS} the node found a working sidecar: on a tree \
         without a run-time seam for the judge's path, run this test where there is no virtual \
         environment"
    );

    let (_, informe) = salud(nodo.ingress, PLAZO).await.expect("/health");
    let publicado = informe.to_string();
    assert!(
        publicado.contains("no_arranco"),
        "DEFECT REPRODUCED: the judge fell back to Jaccard (it scored {nota} where the \
         embedding judge scores {NOTA_DE_EMBEDDINGS}) and `/health` does not say so anywhere: \
         the stable label `no_arranco` is absent from it"
    );
}
