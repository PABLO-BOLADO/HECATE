//! D1 / R198 in its most literal form: `/health` answers **while** the judge is stuck.
//!
//! # What is reproduced
//!
//! The scoring call is blocking I/O. Made from an async task it occupies a Tokio worker thread for
//! as long as the sidecar stays mute; the next scored request blocks another worker on the
//! client's mutex. With as many stuck scored requests as worker threads, the runtime has nobody
//! left to accept a connection, and `/health` —which shares that runtime— stops answering: the
//! node looks dead while alive.
//!
//! # Why the deadline alone is not enough (the ablation, R106)
//!
//! The node is started with a **long** read deadline (20 s) and `/health` is asked for an answer
//! within 3 s. With the deadline but without `spawn_blocking` this test stays red: the workers
//! are still occupied until the deadline expires. It only turns green when the blocking call
//! leaves the async runtime.

#![allow(clippy::unwrap_used, clippy::expect_used)]

mod bis_comun;

use std::time::{Duration, Instant};

use bis_comun::{
    arrancar, completar, directorio, entorno_del_falso, escribir_falso, prompt_del_banco, salud,
    viajes,
};

/// Long on purpose: the judge must still be stuck while `/health` is asked.
const PLAZO_MS: u64 = 20_000;
/// What `/health` and an unscored request are given to answer.
const PLAZO_DE_SALUD: Duration = Duration::from_secs(3);

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn health_contesta_mientras_el_juez_esta_colgado() {
    let dir = directorio("health-colgado");
    let script = escribir_falso(&dir);
    let registro = dir.join("viajes.log");
    let nodo = arrancar(
        "nodo-salud",
        "ncm-test",
        &["--evaluate-quality"],
        &entorno_del_falso(&script, "mudo", &registro, PLAZO_MS),
    )
    .await;

    // More stuck scored requests than the node has worker threads, whatever the machine.
    let hilos = std::thread::available_parallelism().map_or(8, std::num::NonZeroUsize::get);
    let colgadas = hilos + 2;
    let mut tareas = Vec::with_capacity(colgadas);
    for indice in 0..colgadas {
        let direccion = nodo.ingress;
        let cuerpo = serde_json::json!({ "prompt": prompt_del_banco(indice % 8) });
        tareas.push(tokio::spawn(async move {
            completar(direccion, &cuerpo, Duration::from_secs(60)).await
        }));
    }

    // Wait until the judge is really in flight, then give the rest time to pile up behind it.
    let espera = Instant::now();
    while viajes(&registro) == 0 {
        assert!(
            espera.elapsed() < Duration::from_secs(20),
            "SEAM MISSING: no scoring request ever reached the fake sidecar. This tree has no \
             run-time seam for the judge's path (the base commit has none), so the node never \
             started the fake and this test could not reach the hang"
        );
        tokio::time::sleep(Duration::from_millis(20)).await;
    }
    tokio::time::sleep(Duration::from_millis(1_500)).await;

    let inicio = Instant::now();
    let respuesta = salud(nodo.ingress, PLAZO_DE_SALUD).await;
    let tardo = inicio.elapsed();
    let Some((estado, _)) = respuesta else {
        panic!(
            "HANG REPRODUCED: /health did not answer in {} ms with {colgadas} scored requests \
             stuck behind a mute sidecar ({hilos} hardware threads)",
            PLAZO_DE_SALUD.as_millis()
        );
    };
    println!(
        "bis: /health answered {estado} in {} ms with {colgadas} scored requests stuck",
        tardo.as_millis()
    );
    assert_eq!(estado, 200, "/health answers 2xx while the judge is stuck");

    // A request outside the bank never touches the sidecar and must be served too.
    let fuera = serde_json::json!({ "prompt": "bis: a prompt that is not in the bank" });
    let (estado, valor) = completar(nodo.ingress, &fuera, PLAZO_DE_SALUD)
        .await
        .expect("a request outside the bank answers while the judge is stuck");
    assert_eq!(estado, 200, "{valor}");

    // And the stuck ones are released by the deadline, all of them.
    for tarea in tareas {
        let (estado, _) = tarea
            .await
            .expect("task")
            .expect("every stuck request comes back once the deadline expires");
        assert_eq!(estado, 200);
    }
    assert_eq!(
        viajes(&registro),
        1,
        "only the first request travelled: the rest found the sidecar fallen"
    );
}
