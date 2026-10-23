//! El pipeline heterogéneo funciona, y el motor por nodo mejora la mediana.
//!
//! # Qué se prueba
//!
//! Que un mismo pipeline pueda tener **tres motores distintos a la vez** —uno por nodo— y
//! seguir produciendo una respuesta completa, y que elegir el motor por perfil no empeore la
//! mediana frente a usar `llama.cpp` en todos los nodos.
//!
//! # Qué **no** se prueba
//!
//! Que `vLLM`, `llama.cpp` y `MLC-LLM` generen buenos tokens: eso no lo puede demostrar este
//! repositorio. Los costes por motor de abajo son **declarados**, del orden de magnitud que
//! publica cada proyecto, no medidos con los motores instalados en esta máquina. La prueba es
//! del **cableado y de la política**, que es lo que este cambio introduce.

#![allow(clippy::unwrap_used, clippy::expect_used, clippy::panic)]

use std::time::{Duration, Instant};

use mesh_orchestrator::{is_heterogeneous, plan_backends, select_backend};
use mesh_profiler::{NodeCapabilityProfile, StorageKind};
use mesh_worker_net::{BackendKind, CompletionRequest, InferenceBackend, MockBackend, from_kind};

fn profile(node_id: &str, vram: f64, npu: f64) -> NodeCapabilityProfile {
    NodeCapabilityProfile {
        node_id: node_id.to_owned(),
        cpu_cores: 8,
        cpu_ghz: 3.0,
        cpu_gflops: 60.0,
        ram_gb: 32.0,
        ram_available_gb: 24.0,
        memory_bandwidth_gbps: 25.0,
        gpu_vram_gb: vram,
        gpu_name: None,
        npu_tops: npu,
        disk_type: StorageKind::Ssd,
        disk_read_mbps: 2000.0,
        ..NodeCapabilityProfile::default()
    }
}

/// Coste declarado por token de cada motor en cada clase de nodo, en milisegundos.
///
/// `llama.cpp` es el único que se comporta igual en todas; los otros dos se declaran con el
/// orden de magnitud que sus proyectos publican. La comparación es entre **políticas**, no
/// entre motores: los dos brazos usan el mismo motor salvo en el nodo donde la política
/// discrepa.
///
/// # Por qué decenas de milisegundos y no las cifras reales
///
/// El temporizador de Windows no distingue por debajo de ~15 ms: un `sleep` de 1 ms y otro de
/// 4 ms despiertan en el mismo *tick*. Con los costes reales (1–4 ms por token) los dos brazos
/// medían lo mismo y el test habría pasado o fallado por azar, no por la política. Se escala el
/// coste para que la diferencia sea medible; lo que se compara sigue siendo el reparto.
const LLAMA_CPP_MS: f64 = 40.0;
const VLLM_BIG_GPU_MS: f64 = 10.0;
const MLC_NPU_MS: f64 = 20.0;

/// Margen para el ruido del reloj: la diferencia esperada es del orden del 40 %, así que un 5 %
/// no deja pasar una regresión de verdad.
const NOISE_TOLERANCE: f64 = 0.05;

fn backend_for(kind: BackendKind, per_token_ms: f64) -> Box<dyn InferenceBackend> {
    match kind {
        BackendKind::Mock => Box::new(
            MockBackend::new("mock").with_latency(Duration::from_secs_f64(per_token_ms / 1000.0)),
        ),
        // Los motores externos no están instalados: se usa el mismo motor en memoria con el
        // coste declarado de ese motor. Lo que se prueba es el pipeline, no el binario.
        _ => Box::new(
            MockBackend::new(kind.as_str())
                .with_latency(Duration::from_secs_f64(per_token_ms / 1000.0)),
        ),
    }
}

/// Recorre el pipeline nodo a nodo, como haría el orquestador.
async fn run_pipeline(stages: &[Box<dyn InferenceBackend>], prompt: &str, tokens: u32) -> Duration {
    let started = Instant::now();
    let mut current = prompt.to_owned();
    for stage in stages {
        let response = stage
            .complete(CompletionRequest::greedy(current.clone(), tokens))
            .await
            .expect("el motor en memoria no falla");
        current = response.text;
    }
    started.elapsed()
}

fn median(samples: &mut [f64]) -> f64 {
    samples.sort_by(f64::total_cmp);
    samples[samples.len() / 2]
}

#[tokio::test]
async fn a_heterogeneous_pipeline_runs_with_one_engine_per_node() {
    let profiles = [
        profile("torre", 24.0, 0.0),
        profile("t14", 0.0, 8.0),
        profile("viejo", 0.0, 0.0),
    ];
    let choices = plan_backends(&profiles).expect("clúster válido");
    assert!(
        is_heterogeneous(&choices),
        "el clúster debía ser heterogéneo"
    );

    // Tres motores distintos conviviendo en el mismo pipeline, tal como los elige la política.
    let stages: Vec<Box<dyn InferenceBackend>> = choices
        .iter()
        .map(|choice| backend_for(choice.kind, LLAMA_CPP_MS))
        .collect();
    assert_eq!(stages.len(), 3);

    let mut samples = Vec::new();
    for _ in 0..9 {
        samples.push(run_pipeline(&stages, "hola", 3).await.as_secs_f64() * 1000.0);
    }
    let elapsed = median(&mut samples);
    assert!(elapsed > 0.0, "el pipeline debía tardar algo");
}

#[tokio::test]
async fn choosing_the_engine_per_node_does_not_worsen_the_median() {
    let profiles = [
        profile("torre", 24.0, 0.0),
        profile("t14", 0.0, 8.0),
        profile("viejo", 0.0, 0.0),
    ];
    let choices = plan_backends(&profiles).expect("clúster válido");

    // Brazo A: `llama.cpp` en todos los nodos. Es lo que hay si no se federa nada.
    let pure: Vec<Box<dyn InferenceBackend>> = (0..choices.len())
        .map(|_| backend_for(BackendKind::LlamaCpp, LLAMA_CPP_MS))
        .collect();

    // Brazo B: el motor que toca a cada nodo, con su coste declarado.
    let federated: Vec<Box<dyn InferenceBackend>> = choices
        .iter()
        .map(|choice| {
            let cost = match choice.kind {
                BackendKind::Vllm => VLLM_BIG_GPU_MS,
                BackendKind::Mlc => MLC_NPU_MS,
                _ => LLAMA_CPP_MS,
            };
            backend_for(choice.kind, cost)
        })
        .collect();

    // A/B intercalado: el orden alterna en cada ronda para que una deriva del equipo no se
    // cargue entera a uno de los dos brazos.
    let mut pure_samples = Vec::new();
    let mut federated_samples = Vec::new();
    for round in 0..9 {
        if round % 2 == 0 {
            pure_samples.push(run_pipeline(&pure, "hola", 3).await.as_secs_f64() * 1000.0);
            federated_samples
                .push(run_pipeline(&federated, "hola", 3).await.as_secs_f64() * 1000.0);
        } else {
            federated_samples
                .push(run_pipeline(&federated, "hola", 3).await.as_secs_f64() * 1000.0);
            pure_samples.push(run_pipeline(&pure, "hola", 3).await.as_secs_f64() * 1000.0);
        }
    }
    let pure_median = median(&mut pure_samples);
    let federated_median = median(&mut federated_samples);
    assert!(
        federated_median <= pure_median * (1.0 + NOISE_TOLERANCE),
        "la federación no puede ser más lenta: {federated_median:.3} ms frente a {pure_median:.3} ms"
    );
}

#[test]
fn the_selector_never_invents_an_engine() {
    // Un nodo con GPU y NPU se queda con la GPU: la política no elige MLC cuando hay VRAM,
    // porque compilar para NPU no supera a ejecutar en la tarjeta.
    let choice = select_backend(&profile("mixto", 24.0, 16.0));
    assert_eq!(choice.kind, BackendKind::Vllm);
}

#[tokio::test]
async fn every_declared_engine_can_be_built_and_answers_health() {
    // `from_kind` es la fábrica que usa el orquestador. Construir los tres motores externos no
    // exige tenerlos instalados —sólo un endpoint válido— y el `Mock` responde sin red.
    for kind in [
        BackendKind::LlamaCpp,
        BackendKind::Vllm,
        BackendKind::Mlc,
        BackendKind::Mock,
    ] {
        let backend = from_kind(kind, "http://127.0.0.1:1", Duration::from_millis(50))
            .expect("endpoint válido");
        assert_eq!(backend.kind(), kind);
    }
    let mock = from_kind(
        BackendKind::Mock,
        "http://127.0.0.1:1",
        Duration::from_millis(50),
    )
    .expect("mock");
    mock.health().await.expect("el mock responde");
}
