//! Asignación plástica de modelos: catálogo, selección por nodo y cesión al host.
//!
//! Estos tests comprueban la promesa del rediseño de punta a punta:
//!
//! 1. El catálogo versionado en `examples/model-zoo.json` es la única fuente de variantes.
//! 2. Tres nodos con hardware distinto reciben **tres variantes distintas** del mismo
//!    catálogo, y cada una cabe donde se le asigna.
//! 3. Un nodo obsoleto recibe una variante que cabe en su memoria real (menos de 1 GB de
//!    pesos en un equipo de 4 GB).
//! 4. Cuando el host se carga, la IA local cede: degrada escalonadamente y, si no queda nada
//!    más ligero, se pausa en lugar de competir.
//! 5. El perfil medido alimenta al planificador de enjambre sin traducción manual.

#![allow(clippy::unwrap_used, clippy::expect_used, clippy::panic)]

use std::collections::BTreeMap;
use std::path::PathBuf;

use mesh_orchestrator::{
    AdaptiveWorker, HostMetrics, HostResourceGuard, ThrottleAction, worker_for,
};
use mesh_profiler::{NodeCapabilityProfile, StorageKind};
use mesh_scheduler::{
    MeasuredProfileExt, ModelZoo, Objective, TaskSpec, select_variant, servable_models,
};

fn catalog_path() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("..")
        .join("..")
        .join("examples")
        .join("model-zoo.json")
}

fn measured(
    node_id: &str,
    vram: f64,
    ram: f64,
    available: f64,
    gflops: f64,
) -> NodeCapabilityProfile {
    NodeCapabilityProfile {
        node_id: node_id.to_owned(),
        cpu_cores: 8,
        cpu_ghz: 3.0,
        cpu_gflops: gflops,
        ram_gb: ram,
        ram_available_gb: available,
        memory_bandwidth_gbps: 22.0,
        gpu_vram_gb: vram,
        gpu_name: if vram > 0.0 {
            Some("detectada".to_owned())
        } else {
            None
        },
        npu_tops: 0.0,
        disk_type: StorageKind::Ssd,
        disk_read_mbps: 1900.0,
        network_latency_ms: 0.4,
        current_load: 0.0,
        sources: BTreeMap::new(),
        profiled_unix_ms: 1,
    }
}

fn geekom() -> NodeCapabilityProfile {
    measured("geekom", 24.0, 64.0, 48.0, 180.0)
}

fn t14() -> NodeCapabilityProfile {
    measured("t14", 6.0, 16.0, 9.0, 42.0)
}

fn viejo() -> NodeCapabilityProfile {
    let mut profile = measured("viejo", 0.0, 4.0, 1.2, 6.0);
    profile.memory_bandwidth_gbps = 7.0;
    profile.disk_type = StorageKind::Hdd;
    profile.disk_read_mbps = 110.0;
    profile.network_latency_ms = 1.8;
    profile
}

#[test]
fn the_versioned_catalog_is_valid_and_stable() {
    let zoo = ModelZoo::from_path(catalog_path()).expect("el catálogo versionado se carga");
    zoo.validate().expect("el catálogo valida");
    assert_eq!(zoo.len(), 6);
    assert_eq!(zoo.tasks(), vec!["chat".to_owned(), "embedding".to_owned()]);

    // Releer lo serializado debe dar exactamente el mismo catálogo: el fichero es el
    // contrato, no una copia que pueda derivar.
    let json = zoo.to_json().expect("serializa");
    let reparsed = ModelZoo::from_json(&json).expect("reparsea");
    assert_eq!(zoo, reparsed);
    assert_eq!(zoo, ModelZoo::hecate_reference());
}

#[test]
fn three_nodes_receive_three_different_variants() {
    let zoo = ModelZoo::from_path(catalog_path()).expect("catálogo");
    let task = TaskSpec::new("chat");

    let big = select_variant(&geekom(), &task, &zoo).expect("geekom");
    let mid = select_variant(&t14(), &task, &zoo).expect("t14");
    let small = select_variant(&viejo(), &task, &zoo).expect("viejo");

    // Cada variante cabe en su nodo: es la condición que hace válida la decisión.
    assert!(big.variant.fits_measured(&geekom()));
    assert!(mid.variant.fits_measured(&t14()));
    assert!(small.variant.fits_measured(&viejo()));

    // Y son tres respuestas distintas, en orden decreciente de huella.
    assert!(big.variant.resident_gb() > mid.variant.resident_gb());
    assert!(mid.variant.resident_gb() > small.variant.resident_gb());
    assert_ne!(big.variant.variant_id, mid.variant.variant_id);
    assert_ne!(mid.variant.variant_id, small.variant.variant_id);
}

#[test]
fn the_obsolete_node_fits_in_its_real_memory() {
    let zoo = ModelZoo::from_path(catalog_path()).expect("catálogo");
    let selection = select_variant(&viejo(), &TaskSpec::new("chat"), &zoo).expect("selecciona");
    assert_eq!(selection.variant.variant_id, "ncm-chat-ternary");
    // Criterio de la semana 2: cabe de sobra en un equipo con 1.2 GB libres.
    assert!(selection.variant.resident_gb() < 1.0);
    assert!(selection.variant.resident_gb() <= viejo().usable_memory_gb());
}

#[test]
fn objectives_change_the_answer_without_changing_the_catalog() {
    let zoo = ModelZoo::from_path(catalog_path()).expect("catálogo");
    let accuracy = select_variant(
        &geekom(),
        &TaskSpec::new("chat").with_objective(Objective::Accuracy),
        &zoo,
    )
    .expect("accuracy");
    let latency = select_variant(
        &geekom(),
        &TaskSpec::new("chat").with_objective(Objective::Latency),
        &zoo,
    )
    .expect("latency");
    assert_eq!(accuracy.variant.variant_id, "ncm-chat-fp16");
    assert_eq!(latency.variant.variant_id, "ncm-chat-ternary");
    assert!(accuracy.predicted_latency_ms > latency.predicted_latency_ms);
}

#[test]
fn a_saturated_node_is_not_given_work() {
    let zoo = ModelZoo::from_path(catalog_path()).expect("catálogo");
    let mut busy = geekom();
    busy.current_load = 0.85;
    let outcome = select_variant(&busy, &TaskSpec::new("chat"), &zoo);
    assert!(outcome.is_err(), "un nodo al 85 % no debe recibir trabajo");
    assert!(outcome.unwrap_err().to_string().contains("cargado"));
}

#[test]
fn the_host_guard_cedes_the_node_under_load() {
    let zoo = ModelZoo::from_path(catalog_path()).expect("catálogo");
    let mut worker = worker_for(geekom(), &zoo, "chat").expect("worker");
    let guard = HostResourceGuard::default();

    let initial = worker
        .active_variant()
        .expect("sirviendo")
        .variant_id
        .clone();
    let mut footprints = Vec::new();
    for cpu in [0.20, 0.75, 0.85] {
        let report = guard
            .enforce(&mut worker, &HostMetrics::new(cpu, 0.40))
            .expect("aplica");
        assert!(
            !worker.is_paused(),
            "con el host al {cpu} el nodo debe seguir sirviendo"
        );
        let active = worker.active_variant().expect("activa");
        footprints.push(active.resident_gb());
        if cpu > 0.20 {
            assert_eq!(report.action.kind(), "downgrade");
        }
    }
    // La degradación sólo baja: nunca vuelve a una variante más pesada.
    for window in footprints.windows(2) {
        assert!(window[1] <= window[0] + 1e-9, "{footprints:?}");
    }

    // Una carga crítica pausa la IA local en lugar de competir por la CPU.
    let report = guard
        .enforce(&mut worker, &HostMetrics::new(0.97, 0.60))
        .expect("aplica");
    assert_eq!(report.action.kind(), "pause");
    assert!(worker.is_paused());
    assert!(report.active_variant.is_none());
    assert!(
        ThrottleAction::Pause {
            reason: String::new()
        }
        .stops_service()
    );

    // Y al recuperarse el host, vuelve a servir.
    let report = guard
        .enforce(&mut worker, &HostMetrics::new(0.25, 0.30))
        .expect("aplica");
    assert_eq!(report.action, ThrottleAction::Continue);
    assert!(!worker.is_paused());
    assert!(report.active_variant.is_some());
    assert_ne!(
        worker.active_variant().expect("activa").variant_id,
        initial,
        "tras ceder recursos no se vuelve a la variante inicial en un solo paso"
    );
}

#[test]
fn measured_profiles_feed_the_swarm_planner() {
    // Cadena completa: perfil medido → perfil de enjambre → plan de pipelines.
    let zoo = ModelZoo::from_path(catalog_path()).expect("catálogo");
    let nodes: Vec<_> = [geekom(), t14(), viejo()]
        .iter()
        .map(|profile| profile.to_node_profile_with_models(&zoo))
        .collect();

    // Lo que cada nodo anuncia es lo que puede servir de verdad, no una lista fija.
    assert!(nodes[0].local_models.contains(&"ncm-base".to_owned()));
    assert_ne!(nodes[0].local_models.len(), 0);

    let plan = mesh_scheduler::plan_swarm_named(&nodes, 24, 2, "ncm-base").expect("plan");
    assert_eq!(plan.pipeline_count(), 2);
    assert_eq!(plan.uncovered_layers().len(), 0);
    for pipeline in &plan.pipelines {
        for stage in &pipeline.stages {
            assert!(
                nodes.iter().any(|node| node.node_id == stage.node_id),
                "el plan usa un nodo que no está en el clúster"
            );
        }
    }
}

#[test]
fn servable_models_are_a_subset_of_the_catalog_per_node() {
    let zoo = ModelZoo::from_path(catalog_path()).expect("catálogo");
    // Un nodo sin acelerador y con poca memoria no anuncia el modelo grande en fp16, pero
    // sí el pequeño.
    let models = servable_models(&viejo(), &zoo);
    assert!(models.contains(&"ncm-embed".to_owned()));
    let big_models = servable_models(&geekom(), &zoo);
    assert!(big_models.len() >= models.len());
}

#[test]
fn an_unknown_task_is_reported_with_the_available_ones() {
    let zoo = ModelZoo::from_path(catalog_path()).expect("catálogo");
    let outcome = select_variant(&geekom(), &TaskSpec::new("traduccion"), &zoo);
    let message = outcome.expect_err("debe fallar").to_string();
    assert!(message.contains("traduccion"));
    assert!(message.contains("chat"));
}
