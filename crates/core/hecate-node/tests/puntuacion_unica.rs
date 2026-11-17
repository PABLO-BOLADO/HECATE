//! D2: one answer, one trip to the judge.
//!
//! Before prompt 101-bis a forwarded answer was scored up to three times on the node that
//! forwarded it: once to feed the routing (`medir_calidad`, unconditional), once for the tap
//! (`tapar`, with the tap on) and once for the `quality_score` of the reply (`anotar_calidad`,
//! with `--evaluate-quality`). Each was a round trip to the embedding sidecar.
//!
//! The counter here is not a number the node reports about itself: it is the log of the fake
//! sidecar, one line per scoring request that **arrived**.

#![allow(clippy::unwrap_used, clippy::expect_used)]

mod bis_comun;

use std::time::Duration;

use bis_comun::{
    Nodo, arrancar, completar, directorio, entorno_del_falso, escribir_falso, prompt_del_banco,
    salud, viajes,
};

const PLAZO: Duration = Duration::from_secs(20);
/// What the fake answers for every pair.
const NOTA_DEL_FALSO: f64 = 0.75;

/// A peer that only answers, and an origin that forwards to it with the given flags.
async fn montar(nombre: &str, banderas: &[&str]) -> (Nodo, Nodo, std::path::PathBuf) {
    let dir = directorio(nombre);
    let script = escribir_falso(&dir);
    let registro_del_par = dir.join("viajes-par.log");
    let registro = dir.join("viajes-origen.log");
    let par = arrancar(
        "nodo-b",
        "ncm-remoto",
        &[],
        &entorno_del_falso(&script, "contesta", &registro_del_par, 10_000),
    )
    .await;
    let semilla = format!("nodo-b=http://{},ncm-remoto", par.ingress);
    let mut extra = vec!["--ingress-seed", semilla.as_str()];
    extra.extend_from_slice(banderas);
    let origen = arrancar(
        "nodo-a",
        "ncm-chat",
        &extra,
        &entorno_del_falso(&script, "contesta", &registro, 10_000),
    )
    .await;
    (par, origen, registro)
}

/// Sends `cuantas` distinct prompts of the bank to the origin, forwarded to the peer.
async fn reenviar(origen: &Nodo, cuantas: usize) -> Vec<serde_json::Value> {
    let mut respuestas = Vec::with_capacity(cuantas);
    for indice in 0..cuantas {
        let cuerpo = serde_json::json!({
            "prompt": prompt_del_banco(indice),
            "model_id": "ncm-remoto",
        });
        let (estado, valor) = completar(origen.ingress, &cuerpo, PLAZO)
            .await
            .expect("the origin answers");
        assert_eq!(estado, 200, "{valor}");
        assert_eq!(
            valor["forwarded"],
            serde_json::json!(true),
            "the request has to be forwarded, or there is no peer answer to score: {valor}"
        );
        respuestas.push(valor);
    }
    respuestas
}

/// The headline of D2: with `--evaluate-quality` **and** the tap on, one trip per request.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn con_nota_y_tap_encendidos_cada_peticion_viaja_una_vez_al_juez() {
    let dir = directorio("unica-tap");
    let tap = dir.join("tap.jsonl");
    let (_par, origen, registro) = montar(
        "unica-ambos",
        &["--evaluate-quality", "--tap", tap.to_str().expect("utf-8")],
    )
    .await;

    let peticiones = 5;
    let respuestas = reenviar(&origen, peticiones).await;
    let total = viajes(&registro);
    println!(
        "bis: {total} trips to the judge for {peticiones} forwarded requests \
         (--evaluate-quality and tap on)"
    );
    assert_ne!(
        total, 0,
        "SEAM MISSING: no scoring request reached the fake sidecar. This tree has no run-time          seam for the judge's path (the base commit has none), so the trips cannot be counted"
    );
    assert_eq!(
        total, peticiones,
        "DEFECT REPRODUCED: judge calls per request must be 1, not 3: {total} trips for          {peticiones} requests"
    );

    // The single score is the one every consumer sees: the reply, the tap and the routing table.
    for valor in &respuestas {
        assert_eq!(
            valor["quality_score"].as_f64(),
            Some(NOTA_DEL_FALSO),
            "{valor}"
        );
    }
    let lineas = std::fs::read_to_string(&tap).expect("the tap exists");
    let lineas: Vec<serde_json::Value> = lineas
        .lines()
        .filter(|l| !l.trim().is_empty())
        .map(|l| serde_json::from_str(l).expect("each tap line is JSON"))
        .collect();
    assert_eq!(lineas.len(), peticiones, "one tap line per request");
    for linea in &lineas {
        assert_eq!(
            linea["quality_score"].as_f64(),
            Some(NOTA_DEL_FALSO),
            "{linea}"
        );
    }
    let (_, informe) = salud(origen.ingress, PLAZO).await.expect("/health");
    assert!(
        informe["peer_quality"]["nodo-b"].is_number(),
        "the routing table still receives the score of the peer: {informe}"
    );
}

/// The other three corners of the matrix. None of them may cost more than one trip either, and
/// none may cost **zero**: the routing score is unconditional.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn ninguna_combinacion_de_banderas_cuesta_mas_de_un_viaje() {
    let dir = directorio("unica-matriz");
    let tap = dir.join("tap.jsonl");
    let tap = tap.to_str().expect("utf-8");
    let casos: [(&str, Vec<&str>); 3] = [
        ("unica-ninguna", vec![]),
        ("unica-nota", vec!["--evaluate-quality"]),
        ("unica-solo-tap", vec!["--tap", tap]),
    ];
    for (nombre, banderas) in casos {
        let (_par, origen, registro) = montar(nombre, &banderas).await;
        let _ = reenviar(&origen, 3).await;
        let total = viajes(&registro);
        println!("bis: {nombre}: {total} trips for 3 forwarded requests");
        assert_ne!(
            total, 0,
            "SEAM MISSING: {nombre}: no scoring request reached the fake sidecar"
        );
        assert_eq!(
            total, 3,
            "DEFECT REPRODUCED: {nombre}: one trip per request, got {total} for 3"
        );
    }
}

/// A request served **locally** with `--evaluate-quality` is scored once, as before.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn una_respuesta_local_puntuada_viaja_una_vez() {
    let (_par, origen, registro) = montar("unica-local", &["--evaluate-quality"]).await;
    let cuerpo = serde_json::json!({ "prompt": prompt_del_banco(0) });
    let (estado, valor) = completar(origen.ingress, &cuerpo, PLAZO)
        .await
        .expect("the origin answers");
    assert_eq!(estado, 200, "{valor}");
    assert_eq!(valor["forwarded"], serde_json::json!(false), "{valor}");
    assert_ne!(
        viajes(&registro),
        0,
        "SEAM MISSING: the local score never reached the fake sidecar. This tree has no \
         run-time seam for the judge's path (the base commit has none)"
    );
    assert_eq!(
        valor["quality_score"].as_f64(),
        Some(NOTA_DEL_FALSO),
        "{valor}"
    );
    assert_eq!(viajes(&registro), 1, "one local answer, one trip");
}
