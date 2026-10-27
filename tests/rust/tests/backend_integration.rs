//! Integración con un motor de inferencia **real**.
//!
//! # Qué prueba este fichero y qué no
//!
//! Prueba que HECATE sabe hablar con `llama.cpp` de verdad: un binario compilado, un modelo GGUF
//! cargado y un socket escuchando. Lo que se verifica es **el cableado contra un motor real** —
//! ruta, cuerpo, lectura de la respuesta, tiempos—, no la calidad de los tokens.
//!
//! # Por qué está detrás de `#[ignore]`
//!
//! Porque `just check` tiene que funcionar en una máquina sin `llama.cpp`. Un test que exige un
//! proceso externo y un fichero de 470 MB no puede ser obligatorio: la primera vez que alguien
//! clone el repositorio, `cargo test` fallaría por una razón que no tiene nada que ver con su
//! cambio. Se ejecuta a propósito:
//!
//! ```bash
//! # 1. Arrancar el motor (en otra terminal)
//! llama-server -m models/qwen2.5-0.5b-instruct-q4_k_m.gguf --port 8080 --no-webui
//!
//! # 2. Ejecutar sólo estos tests
//! HECATE_LLAMA_CPP_URL=http://127.0.0.1:8080 cargo test -p mesh-integration-tests \
//!     --test backend_integration -- --ignored --nocapture
//! ```
//!
//! Sin la variable de entorno se usa `http://127.0.0.1:8080`, que es el puerto por defecto de
//! `llama-server`.
//!
//! # Qué se puede afirmar con esto
//!
//! Que el adaptador `LlamaCpp` y el motor real coinciden en el contrato. Lo que **no** se puede
//! afirmar es que el rendimiento del pipeline sea el de un motor real bajo carga: para eso hace
//! falta medir latencia del pipeline completo, y eso está en
//! `docs/benchmarks/backend-federation-real.md` con su propio método.

#![allow(clippy::unwrap_used, clippy::expect_used, clippy::panic)]

use std::time::Duration;

use mesh_worker_net::{
    BackendKind, CompletionRequest, InferenceBackend, LlamaCpp, MockBackend, from_kind,
};

/// Endpoint del motor real. Se puede sobreescribir con `HECATE_LLAMA_CPP_URL`.
fn engine_url() -> String {
    std::env::var("HECATE_LLAMA_CPP_URL").unwrap_or_else(|_| String::from("http://127.0.0.1:8080"))
}

/// Margen amplio: un modelo de 0,5 B en CPU puede tardar segundos en el primer token, y la
/// primera petición paga la carga del *prompt*.
const ENGINE_TIMEOUT: Duration = Duration::from_secs(120);

fn engine() -> LlamaCpp {
    LlamaCpp::new(&engine_url(), ENGINE_TIMEOUT).expect("endpoint del motor válido")
}

#[tokio::test]
#[ignore = "requiere llama-server en HECATE_LLAMA_CPP_URL"]
async fn the_real_engine_answers_health() {
    let backend = engine();
    backend
        .health()
        .await
        .expect("el motor real debe responder a /health");
    assert_eq!(backend.kind(), BackendKind::LlamaCpp);
    assert_eq!(backend.route(), "/completion");
}

#[tokio::test]
#[ignore = "requiere llama-server en HECATE_LLAMA_CPP_URL"]
async fn the_real_engine_generates_text_and_reports_timings() {
    let backend = engine();
    let request = CompletionRequest::greedy("La capital de Francia es", 24);
    let response = backend
        .complete(request)
        .await
        .expect("el motor real debe completar");

    assert!(
        !response.text.trim().is_empty(),
        "un motor real no devuelve texto vacío"
    );
    assert_eq!(response.backend, BackendKind::LlamaCpp);
    // `llama.cpp` devuelve `timings.predicted_n` y `timings.predicted_ms`. Si el motor dejara de
    // mandarlos, el adaptador devolvería `None` y esto lo detectaría: es el campo que usa el
    // medidor de latencia, y perderlo en silencio dejaría los benchmarks sin datos.
    assert!(
        response.tokens.is_some_and(|tokens| tokens > 0),
        "el motor debe informar de tokens generados: {response:?}"
    );
    assert!(
        response.latency_ms.is_some_and(|ms| ms > 0.0),
        "el motor debe informar de milisegundos: {response:?}"
    );
}

#[tokio::test]
#[ignore = "requiere llama-server en HECATE_LLAMA_CPP_URL"]
async fn greedy_generation_is_reproducible() {
    // Con temperatura 0 el motor debe ser determinista. Si no lo fuera, cualquier comparación
    // A/B de este proyecto estaría midiendo ruido de muestreo además de ruido del sistema.
    let backend = engine();
    let request = CompletionRequest::greedy("2 + 2 =", 12);
    let first = backend.complete(request.clone()).await.expect("primera");
    let second = backend.complete(request).await.expect("segunda");
    assert_eq!(
        first.text, second.text,
        "temperatura 0 debería ser reproducible"
    );
}

#[tokio::test]
#[ignore = "requiere llama-server en HECATE_LLAMA_CPP_URL"]
async fn a_pipeline_mixes_a_real_engine_and_the_in_memory_one() {
    // El caso que la federación promete: dos nodos, dos motores, un pipeline. Un extremo es un
    // binario real; el otro, el motor en memoria. Que convivan es lo que se comprueba; que el
    // primero sea más lento es esperado y no se mide aquí.
    let real: Box<dyn InferenceBackend> = Box::new(engine());
    let simulated: Box<dyn InferenceBackend> =
        Box::new(MockBackend::new("nodo-simulado").with_latency(Duration::from_millis(1)));

    let mut current = String::from("Escribe una lista de tres colores:");
    for stage in [&real, &simulated] {
        let response = stage
            .complete(CompletionRequest::greedy(current.clone(), 16))
            .await
            .expect("los dos motores deben responder");
        assert!(
            !response.text.trim().is_empty(),
            "el motor {} devolvió texto vacío",
            response.backend.as_str()
        );
        current = response.text;
    }
    assert!(
        !current.trim().is_empty(),
        "el pipeline debe producir texto"
    );
}

#[tokio::test]
#[ignore = "requiere llama-server en HECATE_LLAMA_CPP_URL"]
async fn the_factory_builds_the_real_engine_the_same_way() {
    // `from_kind` es lo que usa el orquestador. Se comprueba que la fábrica produce el mismo
    // adaptador que la construcción directa, para que no haya dos caminos distintos.
    let built = from_kind(BackendKind::LlamaCpp, &engine_url(), ENGINE_TIMEOUT)
        .expect("la fábrica debe aceptar el endpoint");
    assert_eq!(built.kind(), BackendKind::LlamaCpp);
    built.health().await.expect("el motor debe responder");
}

#[tokio::test]
#[ignore = "requiere llama-server en HECATE_LLAMA_CPP_URL"]
async fn an_unreachable_engine_is_reported_not_swallowed() {
    // El puerto 1 no escucha. El adaptador debe devolver un error de transporte tipado, no un
    // texto vacío que parezca una respuesta válida.
    let unreachable = LlamaCpp::new("http://127.0.0.1:1", Duration::from_millis(200))
        .expect("endpoint sintácticamente válido");
    let error = unreachable
        .complete(CompletionRequest::greedy("hola", 4))
        .await
        .expect_err("un motor inalcanzable no puede responder");
    assert!(
        matches!(
            error,
            mesh_worker_net::BackendError::Transport(_)
                | mesh_worker_net::BackendError::Engine { .. }
        ),
        "se esperaba un error de transporte, llegó {error:?}"
    );
}
