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

/// The rule of prompt 102-bis, case by case: which versions are served and which are refused.
#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn las_versiones_que_el_nodo_habla_se_sirven_y_las_demas_se_rechazan_con_su_motivo() {
    let nodo = arrancar("nodo-version", "ncm-test", &[], &[]).await;
    let (_, informe) = bis_comun::salud(nodo.ingress, PLAZO)
        .await
        .expect("/health");
    let propia = informe["tissue"]["protocol_version"]
        .as_u64()
        .expect("the node publishes the version it speaks");

    // Its own version, and the absence of one (every request written before the field).
    for cuerpo in [
        serde_json::json!({ "prompt": "bis102: explicit version", "protocol_version": propia }),
        serde_json::json!({ "prompt": "bis102: no version at all" }),
    ] {
        let (estado, valor) = completar(nodo.ingress, &cuerpo, PLAZO)
            .await
            .expect("the node answers");
        assert_eq!(estado, 200, "{valor}");
        assert!(valor.get("ignored_fields").is_none(), "{valor}");
    }

    // A higher version, zero, and something that is not a number: refused, naming both sides.
    for pedida in [
        serde_json::json!(propia + 1),
        serde_json::json!(0),
        serde_json::json!("dos"),
    ] {
        let cuerpo =
            serde_json::json!({ "prompt": "bis102: other version", "protocol_version": pedida });
        let (estado, valor) = completar(nodo.ingress, &cuerpo, PLAZO)
            .await
            .expect("the node answers");
        assert_eq!(estado, 400, "version {pedida} has to be refused: {valor}");
        assert_eq!(
            valor["protocol_version"]["supported"].as_u64(),
            Some(propia),
            "the refusal says what this node speaks: {valor}"
        );
        assert!(
            valor["error"]["message"]
                .as_str()
                .is_some_and(|mensaje| mensaje.contains("protocol_version")),
            "and says why in words: {valor}"
        );
    }
}

/// An unknown field in a request of a known version is served, and **said**.
#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn un_campo_desconocido_en_una_version_conocida_se_sirve_y_se_declara() {
    let nodo = arrancar("nodo-version", "ncm-test", &[], &[]).await;
    let cuerpo = serde_json::json!({
        "prompt": "bis102: an optional extension",
        "campo_que_este_nodo_no_conoce": 7,
        "otro_campo": "x",
    });
    let (estado, valor) = completar(nodo.ingress, &cuerpo, PLAZO)
        .await
        .expect("the node answers");
    assert_eq!(
        estado, 200,
        "an optional extension does not take the node down: {valor}"
    );
    assert_eq!(
        valor["ignored_fields"],
        serde_json::json!(["campo_que_este_nodo_no_conoce", "otro_campo"]),
        "the reply lists what was not understood: {valor}"
    );
}

/// What a node forwards carries its version, so that the peer can refuse what it would misread.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn lo_que_un_nodo_reenvia_lleva_su_version() {
    let par = bis_comun::servidor_falso("par", false).await;
    let semilla = format!("par=http://{},ncm-remoto", par.direccion);
    let origen = arrancar("origen", "ncm-chat", &["--ingress-seed", &semilla], &[]).await;
    let cuerpo = serde_json::json!({ "prompt": "bis102: forwarded", "model_id": "ncm-remoto" });
    let (estado, valor) = completar(origen.ingress, &cuerpo, PLAZO)
        .await
        .expect("the origin answers");
    assert_eq!(estado, 200, "{valor}");
    let recibidos = par.cuerpos("/v1/completions");
    assert!(
        !recibidos.is_empty()
            && recibidos
                .iter()
                .all(|recibido| recibido["protocol_version"].as_u64() == Some(1)),
        "every forwarded request carries the sender's version: {recibidos:?}"
    );
}
