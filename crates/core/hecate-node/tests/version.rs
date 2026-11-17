//! Package 6: an unknown field in a request between nodes is ignored in silence.
//!
//! # The defect
//!
//! The text contract between nodes (`PromptRequest`, `PromptResponse`) is JSON and lives in
//! `ingress.rs`, not in `proto/hecate.proto`. It carries no `protocol_version` and no
//! `schema_version`, and its structs do not reject unknown fields. A node of a newer version that
//! sends a field with new semantics to an older node gets a `200` back: the older node dropped
//! the field and neither side can tell.
//!
//! # What is asserted
//!
//! The request below carries a version from the future and a field nobody knows. The node may
//! **refuse** it (`400`) or **serve it and say what it ignored**; what it may not do is answer
//! `200` with no trace of either. That is exactly what it does today.
//!
//! This file only **reproduces**. The proposal is in `docs/operations/decisiones-v101bis.md`.

#![allow(clippy::unwrap_used, clippy::expect_used)]

mod bis_comun;

use std::time::Duration;

use bis_comun::{arrancar, completar};

const PLAZO: Duration = Duration::from_secs(20);

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn un_campo_desconocido_no_se_acepta_en_silencio() {
    let nodo = arrancar("nodo-version", "ncm-test", &[], &[]).await;

    // The control: the same request without the unknown fields is served.
    let conocida = serde_json::json!({ "prompt": "bis: a known request" });
    let (estado, valor) = completar(nodo.ingress, &conocida, PLAZO)
        .await
        .expect("the node answers");
    assert_eq!(estado, 200, "{valor}");

    let del_futuro = serde_json::json!({
        "prompt": "bis: a request from a newer node",
        "protocol_version": 999,
        "campo_que_este_nodo_no_conoce": { "semantica": "nueva" },
    });
    let (estado, valor) = completar(nodo.ingress, &del_futuro, PLAZO)
        .await
        .expect("the node answers");
    let texto = valor.to_string();
    let lo_dice =
        texto.contains("campo_que_este_nodo_no_conoce") || texto.contains("protocol_version");
    println!(
        "bis: a request with `protocol_version: 999` and an unknown field got {estado}; the \
         reply mentions either of them: {lo_dice}"
    );
    assert!(
        estado == 400 || lo_dice,
        "DEFECT REPRODUCED: a request with `protocol_version: 999` and an unknown field was \
         answered {estado} with no trace of either: two versions cannot detect a change of \
         semantics. Reply: {texto}"
    );
}
