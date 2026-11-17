//! D1 / R198 at the level of the node: a mute judge sidecar must not hang a request.
//!
//! The node runs with `--evaluate-quality`, so the answer to a prompt of the bank is scored, and
//! the score travels to the fake sidecar, which goes mute. Before the read deadline the request
//! **never came back**; this file was run against that code and seen red (the watchdog fired).
//!
//! With the deadline the request returns `200`, scored by the Jaccard fallback.

#![allow(clippy::unwrap_used, clippy::expect_used)]

mod bis_comun;

use std::time::{Duration, Instant};

use bis_comun::{
    arrancar, completar, directorio, entorno_del_falso, escribir_falso, prompt_del_banco, salud,
    viajes,
};

/// The read deadline the node is started with, in milliseconds.
const PLAZO_MS: u64 = 1_500;
/// How long the test waits before declaring the hang reproduced.
///
/// Longer than round 101's fixed read deadline (30 s), so that a node that does fall back at
/// its deadline is not reported as hung.
const VIGILANTE: Duration = Duration::from_secs(45);

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn una_peticion_puntuada_vuelve_aunque_el_sidecar_enmudezca() {
    let dir = directorio("juez-colgado");
    let script = escribir_falso(&dir);
    let registro = dir.join("viajes.log");
    let nodo = arrancar(
        "nodo-juez",
        "ncm-test",
        &["--evaluate-quality"],
        &entorno_del_falso(&script, "mudo", &registro, PLAZO_MS),
    )
    .await;

    let cuerpo = serde_json::json!({ "prompt": prompt_del_banco(0) });
    let inicio = Instant::now();
    let respuesta = completar(nodo.ingress, &cuerpo, VIGILANTE).await;
    let tardo = inicio.elapsed();

    // The fake logs the trip before going mute: without this line the test could be green because
    // the request never reached a sidecar at all.
    assert_eq!(
        viajes(&registro),
        1,
        "SEAM MISSING: the scoring request has to reach the fake sidecar exactly once. With \
         zero trips this tree has no run-time seam for the judge's path (the base commit has \
         none), so the node never started the fake and this test could not reach the hang"
    );
    let Some((estado, valor)) = respuesta else {
        panic!(
            "HANG REPRODUCED: the scored request did not come back in {} ms with a mute sidecar",
            VIGILANTE.as_millis()
        );
    };
    println!(
        "bis: scored request came back in {} ms (read deadline {PLAZO_MS} ms)",
        tardo.as_millis()
    );
    assert_eq!(estado, 200, "the request is served: {valor}");
    assert!(
        valor["quality_score"].is_number(),
        "the Jaccard fallback still scores the answer: {valor}"
    );
    assert!(
        tardo >= Duration::from_millis(PLAZO_MS),
        "the node waited for the deadline before falling back: {} ms",
        tardo.as_millis()
    );

    // The next scored request does not wait again: the sidecar is marked as fallen and released.
    let inicio = Instant::now();
    let segunda = completar(nodo.ingress, &cuerpo, VIGILANTE)
        .await
        .expect("the second scored request answers");
    assert_eq!(segunda.0, 200);
    assert!(
        inicio.elapsed() < Duration::from_millis(PLAZO_MS),
        "a fallen sidecar is not waited for twice: {} ms",
        inicio.elapsed().as_millis()
    );
    assert_eq!(viajes(&registro), 1, "and it is not called again");

    let (estado, _) = salud(nodo.ingress, Duration::from_secs(5))
        .await
        .expect("/health answers after the fall");
    assert_eq!(estado, 200);
}
