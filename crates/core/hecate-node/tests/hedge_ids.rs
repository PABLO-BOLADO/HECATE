//! D4: the ids of a replicated read collide between origins.
//!
//! # The defect
//!
//! A replicated read tags each replica's request with `hedge-{batch}-{index}`, where `batch` is
//! a per-process counter that starts at 1. Two origins that have each served one replicated read
//! therefore send **the same ids** to the same peers. The peer keeps its cancellable requests in
//! a map keyed by that id: the second `insert` overwrites the first `AbortHandle`.
//!
//! With one origin there are zero collisions, which is why no single-machine test saw it.
//!
//! # Two instruments, both red before any fix
//!
//! 1. Two real origins, freshly started, each send one replicated read to the same two fake
//!    peers. The fakes record the `request_id` they receive. The ids of the two origins must be
//!    disjoint.
//! 2. One real peer, whose engine is a fake that holds the request, receives two requests with
//!    the same id. Both are in flight, so the peer must be tracking two cancellable requests.
//!
//! This file only **reproduces**. The fix belongs to round 101.

#![allow(clippy::unwrap_used, clippy::expect_used)]

mod bis_comun;

use std::collections::BTreeSet;
use std::time::{Duration, Instant};

use bis_comun::{arrancar, arrancar_sin_motor, completar, pedir, salud, servidor_falso};

const PLAZO: Duration = Duration::from_secs(20);

/// The `request_id`s the fakes received for the prompt `marca`.
fn ids_de(cuerpos: &[serde_json::Value], marca: &str) -> BTreeSet<String> {
    cuerpos
        .iter()
        .filter(|cuerpo| cuerpo["prompt"].as_str() == Some(marca))
        .filter_map(|cuerpo| cuerpo["request_id"].as_str().map(str::to_owned))
        .collect()
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn dos_origenes_recien_arrancados_no_mandan_los_mismos_ids() {
    let replica_1 = servidor_falso("r1", false).await;
    let replica_2 = servidor_falso("r2", false).await;
    let semilla_1 = format!("r1=http://{},ncm-remoto", replica_1.direccion);
    let semilla_2 = format!("r2=http://{},ncm-remoto", replica_2.direccion);
    let banderas = [
        "--ingress-seed",
        semilla_1.as_str(),
        "--ingress-seed",
        semilla_2.as_str(),
    ];
    let origen_a = arrancar("origen-a", "ncm-chat", &banderas, &[]).await;
    let origen_b = arrancar("origen-b", "ncm-chat", &banderas, &[]).await;

    for (origen, marca) in [
        (&origen_a, "bis from origin a"),
        (&origen_b, "bis from origin b"),
    ] {
        let cuerpo = serde_json::json!({ "prompt": marca, "model_id": "ncm-remoto" });
        let respuesta = completar(origen.ingress, &cuerpo, PLAZO).await;
        let Some((estado, valor)) = respuesta else {
            panic!(
                "the origin did not answer; the fakes saw {:?} and {:?}",
                replica_1.vistas.lock().expect("lock"),
                replica_2.vistas.lock().expect("lock")
            );
        };
        assert_eq!(estado, 200, "{valor}");
    }
    // The losing replica's request may still be on its way.
    tokio::time::sleep(Duration::from_millis(500)).await;

    let mut cuerpos = replica_1.cuerpos("/v1/completions");
    cuerpos.extend(replica_2.cuerpos("/v1/completions"));
    let ids_a = ids_de(&cuerpos, "bis from origin a");
    let ids_b = ids_de(&cuerpos, "bis from origin b");
    assert!(
        !ids_a.is_empty() && !ids_b.is_empty(),
        "each origin has to send at least one replicated request with an id, or the test \
         measured nothing: a = {ids_a:?}, b = {ids_b:?}"
    );
    let comunes: Vec<&String> = ids_a.intersection(&ids_b).collect();
    let bytes = ids_a.iter().next().map_or(0, String::len);
    println!(
        "bis: origin a sent {ids_a:?}, origin b sent {ids_b:?}; {} ids in common; {bytes} bytes \
         per id",
        comunes.len()
    );
    assert!(
        comunes.is_empty(),
        "COLLISION REPRODUCED: two origins sent the same request ids to the same peers: \
         {comunes:?}"
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn dos_peticiones_en_vuelo_con_el_mismo_id_siguen_siendo_dos_cancelables() {
    // The peer's engine is a fake `llama.cpp` that holds every completion until released: the
    // two requests stay in flight for as long as the test needs.
    let motor = servidor_falso("motor", true).await;
    let extremo = format!("http://{}", motor.direccion);
    let par = arrancar_sin_motor(
        "par",
        "ncm-remoto",
        &["--backend", "llama_cpp", "--backend-endpoint", &extremo],
        &[],
    )
    .await;

    // What two origins with their counters at the start send for their first replicated read.
    let id = "hedge-1-0";
    let mut tareas = Vec::new();
    for origen in ["a", "b"] {
        let direccion = par.ingress;
        let cuerpo = serde_json::json!({
            "prompt": format!("bis request of origin {origen}"),
            "request_id": id,
            "hops": 1,
        });
        tareas.push(tokio::spawn(async move {
            completar(direccion, &cuerpo, Duration::from_secs(40)).await
        }));
    }

    // Both have to be inside the engine before anything is measured.
    let espera = Instant::now();
    let en_el_motor = || {
        motor
            .vistas
            .lock()
            .expect("lock")
            .iter()
            .filter(|(metodo, _, _)| metodo == "POST")
            .count()
    };
    while en_el_motor() < 2 {
        assert!(
            espera.elapsed() < PLAZO,
            "the two requests never reached the engine: {} did; the engine saw {:?}",
            en_el_motor(),
            motor.vistas.lock().expect("lock")
        );
        tokio::time::sleep(Duration::from_millis(20)).await;
    }

    let (_, informe) = salud(par.ingress, PLAZO).await.expect("/health");
    let en_vuelo = informe["in_flight"].as_u64().unwrap_or(u64::MAX);

    // The consequence, observed and printed before asserting: one cancellation, then another.
    let cancelar = serde_json::json!({ "request_id": id }).to_string();
    let primera = pedir(par.ingress, "POST", "/v1/cancel", Some(&cancelar), PLAZO)
        .await
        .expect("the cancel answers");
    let segunda = pedir(par.ingress, "POST", "/v1/cancel", Some(&cancelar), PLAZO)
        .await
        .expect("the second cancel answers");
    tokio::time::sleep(Duration::from_millis(300)).await;
    motor.soltar();
    let mut estados = Vec::new();
    for tarea in tareas {
        estados.push(tarea.await.expect("task").map(|(estado, _)| estado));
    }
    println!(
        "bis: two requests in the engine with id `{id}`; the peer tracked {en_vuelo} as \
         cancellable; first cancel -> {}, second cancel -> {}; the two requests ended {estados:?}",
        primera.1, segunda.1
    );

    assert_eq!(
        en_vuelo, 2,
        "COLLISION REPRODUCED: two requests are in flight with the id `{id}` and the peer tracks \
         {en_vuelo}: the second origin overwrote the first one's abort handle, so one of the two \
         can no longer be cancelled (they ended {estados:?})"
    );
}
