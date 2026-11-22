//! D3: with three cells, every review goes to the same one.
//!
//! # The defect
//!
//! Layer 5 of the bus asks another cell to review an answer of low confidence. The reviewer is
//! `calidades().keys().find(|cell| cell != self.model)`: the first key of an ordered map that is
//! not the local model. That is alphabetical order. With three known cells, 100 % of the reviews
//! go to the first one, whatever its quality or its skill.
//!
//! The same lines look up the **local** quality with `calidades().get(&self.model)`, in a map
//! whose keys are **peer node ids**. This test also counts how often that lookup can hit.
//!
//! # Why this test is red for two stacked reasons, and both are published
//!
//! The node does not publish who it asked: `pedir_revision` returns the request and the caller
//! drops it; `/health` only carries the count (`tissue.bus.self_correction`). So today the
//! distribution cannot be observed from outside at all. This test asks for it under
//! `tissue.bus.reviews_by_cell` — a map `cell -> reviews requested`. It is red first because the
//! field is missing, and once the field exists it stays red until the choice stops being the
//! alphabet. The name of the field is this test's proposal, not a contract: the merge owner may
//! rename it here.
//!
//! This file only **reproduces**. The fix belongs to round 101.

#![allow(clippy::unwrap_used, clippy::expect_used)]

mod bis_comun;

use std::time::Duration;

use bis_comun::{arrancar, completar, salud};

/// Longer than the node's own judge deadline (30 s): the first score starts the embedding
/// sidecar, and with the whole workspace running that start has taken more than 20 s.
const PLAZO: Duration = Duration::from_secs(90);
/// Local answers sent after the three cells are known. Each is a prompt of the bank answered
/// by the mock engine, which the judge scores below the review threshold, so each asks for a
/// review.
const LOCALES: usize = 30;

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn con_tres_celulas_las_revisiones_no_van_todas_a_la_misma() {
    // Three peers, each with its own model, so that a request can be sent to each by name.
    let celulas = [
        ("celula-b", "modelo-b"),
        ("celula-c", "modelo-c"),
        ("celula-d", "modelo-d"),
    ];
    let mut pares = Vec::new();
    let mut semillas = Vec::new();
    for (nodo, modelo) in celulas {
        let par = arrancar(nodo, modelo, &[], &[]).await;
        semillas.push(format!("{nodo}=http://{},{modelo}", par.ingress));
        pares.push(par);
    }
    // Layer 5 is opt-in: it runs only when the operator asks for it.
    // The review is a layer of the single-expert path: the tissue is turned off for it.
    let mut banderas = vec!["--review", "--tissue", "off"];
    for semilla in &semillas {
        banderas.push("--ingress-seed");
        banderas.push(semilla.as_str());
    }
    // Adapted in prompt 102-bis: the local answers have to carry a signal for the layer to
    // fire. With `--evaluate-quality` the node scores them, and the mock engine's text scores
    // at the bottom against any reference of the bank.
    banderas.push("--evaluate-quality");
    let origen = arrancar("celula-a", "modelo-a", &banderas, &[]).await;

    // Make the three cells **known with a quality**: two forwarded answers each.
    for (_, modelo) in celulas {
        for indice in 0..2 {
            let cuerpo = serde_json::json!({
                "prompt": format!("bis question {indice} for {modelo}"),
                "model_id": modelo,
            });
            let (estado, valor) = completar(origen.ingress, &cuerpo, PLAZO)
                .await
                .expect("the origin answers");
            assert_eq!(estado, 200, "{valor}");
            assert_eq!(valor["forwarded"], serde_json::json!(true), "{valor}");
        }
    }
    let (_, antes) = salud(origen.ingress, PLAZO).await.expect("/health");
    let conocidas: Vec<String> = antes["peer_quality"]
        .as_object()
        .expect("peer_quality is a map")
        .keys()
        .cloned()
        .collect();
    assert_eq!(
        conocidas.len(),
        3,
        "the three cells have to be known with a quality: {conocidas:?}"
    );
    let revisiones_antes = antes["tissue"]["bus"]["self_correction"]
        .as_u64()
        .expect("the bus counts its reviews");

    // The lookup of the local quality: `calidades().get(&self.model)`.
    let modelo_local = antes["model"].as_str().expect("model").to_owned();
    let mut aciertos = 0;
    for indice in 0..LOCALES {
        let cuerpo = serde_json::json!({ "prompt": bis_comun::prompt_del_banco(indice) });
        let (estado, valor) = completar(origen.ingress, &cuerpo, PLAZO)
            .await
            .expect("the origin answers");
        assert_eq!(estado, 200, "{valor}");
        assert_eq!(valor["forwarded"], serde_json::json!(false), "{valor}");
        let (_, informe) = salud(origen.ingress, PLAZO).await.expect("/health");
        if informe["peer_quality"].get(&modelo_local).is_some() {
            aciertos += 1;
        }
    }
    let (_, despues) = salud(origen.ingress, PLAZO).await.expect("/health");
    println!("bis: review ledger {}", despues["tissue"]["review"]);
    let revisiones = despues["tissue"]["bus"]["self_correction"]
        .as_u64()
        .expect("the bus counts its reviews")
        - revisiones_antes;
    println!(
        "bis: local quality lookup by model id `{modelo_local}` could hit {aciertos} of {LOCALES} \
         times (the map is keyed by {conocidas:?}); {revisiones} reviews requested for {LOCALES} \
         local answers"
    );
    // How many of the local answers ask for a review depends on **which judge scores them**, and
    // this test used to assume one. With the Jaccard reserve (a tree without a `.venv`, where
    // the sidecar cannot start) the mock engine's text scores at the bottom for the 30. With the
    // embedding judge, two of the 30 score above the threshold and correctly ask for nothing:
    // 28. Both are right, so the count is checked against what the node itself says it fired,
    // and the test only demands that a clear majority of the answers asked.
    let disparadas = despues["tissue"]["review"]["fired"]
        .as_u64()
        .expect("the review ledger counts what it fired");
    assert_eq!(
        despues["tissue"]["bus"]["self_correction"].as_u64(),
        Some(disparadas),
        "the bus and the review ledger count the same reviews"
    );
    assert!(
        revisiones <= LOCALES as u64 && revisiones * 2 > LOCALES as u64,
        "most local answers of the mock engine score under the threshold and ask for a review: \
         {revisiones} of {LOCALES}"
    );

    let Some(reparto) = despues["tissue"]["bus"]["reviews_by_cell"].as_object() else {
        panic!(
            "DEFECT REPRODUCED (1 of 2): {revisiones} reviews were requested and the node does \
             not say to whom: `/health.tissue.bus` is {}. Reading the code, all of them went to \
             `{}`, the first known cell in alphabetical order",
            despues["tissue"]["bus"],
            conocidas.first().map_or("?", String::as_str)
        );
    };
    let cuentas: Vec<(String, u64)> = reparto
        .iter()
        .map(|(celula, cuenta)| (celula.clone(), cuenta.as_u64().unwrap_or(0)))
        .collect();
    let total: u64 = cuentas.iter().map(|(_, cuenta)| cuenta).sum();
    let maxima = cuentas.iter().map(|(_, cuenta)| *cuenta).max().unwrap_or(0);
    println!("bis: reviews by cell {cuentas:?}");
    assert!(total > 0, "reviews were requested: {cuentas:?}");
    assert!(
        !reparto.contains_key(&modelo_local) && !reparto.contains_key("celula-a"),
        "a cell never reviews itself: {cuentas:?}"
    );
    assert!(
        maxima < total,
        "DEFECT REPRODUCED (2 of 2): with three cells, 100 % of the reviews went to one: \
         {cuentas:?}"
    );
}

/// The empty case the code already declares: a node without peers has nobody to ask, and it must
/// not pretend it asked.
#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn un_nodo_sin_pares_no_finge_una_revision() {
    let solo = arrancar("celula-sola", "modelo-a", &["--review"], &[]).await;
    for indice in 0..5 {
        let cuerpo = serde_json::json!({ "prompt": format!("bis lonely question {indice}") });
        let (estado, valor) = completar(solo.ingress, &cuerpo, PLAZO)
            .await
            .expect("the node answers");
        assert_eq!(estado, 200, "{valor}");
    }
    let (_, informe) = salud(solo.ingress, PLAZO).await.expect("/health");
    assert_eq!(
        informe["tissue"]["bus"]["self_correction"].as_u64(),
        Some(0),
        "no peers, no review: {}",
        informe["tissue"]["bus"]
    );
}
