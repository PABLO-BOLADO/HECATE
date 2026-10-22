//! Puente entre el perfil medido y los tipos del enjambre.
//!
//! [`crate::NodeProfile`] es la vista **declarada** que usa el planificador de pipelines:
//! cuatro números y dos banderas. [`mesh_profiler::NodeCapabilityProfile`] es la vista
//! **medida**. Este módulo traduce la segunda a la primera para que un nodo perfilado en
//! caliente pueda entrar en [`crate::plan_swarm`] sin que el planificador tenga que conocer
//! los benchmarks.
//!
//! La traducción es deliberadamente **conservadora**: la latencia que se propaga es la de
//! red medida más la penalización por contención actual, y los modelos locales se calculan
//! a partir de las variantes que el nodo puede servir de verdad, no de una lista fija.
//!
//! ```no_run
//! use mesh_profiler::NodeCapabilityProfile;
//! use mesh_scheduler::{MeasuredProfileExt, ModelZoo};
//! # fn ejemplo(profile: &NodeCapabilityProfile, zoo: &ModelZoo) {
//! let node = profile.to_node_profile_with_models(zoo);
//! # let _ = node;
//! # }
//! ```

use mesh_profiler::NodeCapabilityProfile;

use crate::model_zoo::ModelZoo;
use crate::profile::NodeProfile;

/// Latencia que se declara cuando el nodo no pudo medir su red.
///
/// Es un valor explícito, no una promesa: se documenta para que nadie lo lea como una
/// medición.
pub const FALLBACK_LATENCY_MS: f64 = 1.0;

/// Convierte un perfil medido en el perfil del enjambre.
///
/// * `vram_gb` es la VRAM detectada (0 si no hay acelerador).
/// * `npu_tops` son los TOPS **declarados**, no inventados.
/// * `latency_ms` es la latencia de red medida, endurecida por la contención observada: un
///   nodo cargado se anuncia más lento, que es lo que el enrutador necesita saber.
impl From<&NodeCapabilityProfile> for NodeProfile {
    fn from(profile: &NodeCapabilityProfile) -> Self {
        let latency = if profile.network_latency_ms > 0.0 {
            profile.network_latency_ms * (1.0 + profile.current_load)
        } else {
            FALLBACK_LATENCY_MS
        };
        let mut node = NodeProfile::new(&profile.node_id, profile.gpu_vram_gb, profile.ram_gb)
            .with_latency_ms(latency);
        if profile.npu_tops > 0.0 {
            node = node.with_npu(profile.npu_tops);
        }
        if profile.gpu_vram_gb > 0.0 {
            node = node.with_telomerase(true);
        }
        node
    }
}

/// Extensiones de [`NodeCapabilityProfile`] para el plano de control.
///
/// Se implementa como trait y no como métodos inherentes porque el tipo vive en
/// `mesh_profiler`: un `impl` inherente fuera de su crate no compila. Importar el trait es
/// el precio, y es pequeño.
pub trait MeasuredProfileExt {
    /// Convierte el perfil medido en el perfil declarado del enjambre.
    fn to_node_profile(&self) -> NodeProfile;

    /// Convierte el perfil y anota los modelos que el nodo puede servir.
    ///
    /// Permite que el descubrimiento anuncie **capacidad real** ("puedo con chat en int4")
    /// en lugar de una lista fija de modelos que quizá no quepan.
    fn to_node_profile_with_models(&self, zoo: &ModelZoo) -> NodeProfile;
}

impl MeasuredProfileExt for NodeCapabilityProfile {
    fn to_node_profile(&self) -> NodeProfile {
        NodeProfile::from(self)
    }

    fn to_node_profile_with_models(&self, zoo: &ModelZoo) -> NodeProfile {
        let mut node = NodeProfile::from(self);
        node.local_models = servable_models(self, zoo);
        node
    }
}

/// Modelos base que el nodo puede servir según el catálogo y su memoria medida.
#[must_use]
pub fn servable_models(profile: &NodeCapabilityProfile, zoo: &ModelZoo) -> Vec<String> {
    let mut models: Vec<String> = Vec::new();
    for task in zoo.tasks() {
        for variant in zoo.feasible_measured(&task, profile) {
            if !models.iter().any(|model| model == &variant.base_model) {
                models.push(variant.base_model.clone());
            }
        }
    }
    models.sort();
    models.dedup();
    models
}

#[cfg(test)]
mod tests {
    #![allow(
        clippy::unwrap_used,
        clippy::expect_used,
        clippy::panic,
        clippy::float_cmp
    )]

    use super::*;
    use mesh_profiler::{StorageKind, TierThresholds, classify_tier};
    use std::collections::BTreeMap;

    fn measured(node_id: &str, vram: f64, npu: f64) -> NodeCapabilityProfile {
        NodeCapabilityProfile {
            node_id: node_id.to_owned(),
            cpu_cores: 8,
            cpu_ghz: 3.0,
            cpu_gflops: 60.0,
            ram_gb: 32.0,
            ram_available_gb: 20.0,
            memory_bandwidth_gbps: 25.0,
            gpu_vram_gb: vram,
            gpu_name: None,
            npu_tops: npu,
            disk_type: StorageKind::Ssd,
            disk_read_mbps: 2000.0,
            network_latency_ms: 0.5,
            current_load: 0.0,
            sources: BTreeMap::new(),
            profiled_unix_ms: 1,
        }
    }

    #[test]
    fn measured_profile_becomes_a_swarm_profile() {
        let profile = measured("t14", 6.0, 0.0);
        let node = profile.to_node_profile();
        assert_eq!(node.node_id, "t14");
        assert_eq!(node.vram_gb, 6.0);
        assert_eq!(node.ram_gb, 32.0);
        assert_eq!(node.npu_tops, 0.0);
        assert!((node.latency_ms - 0.5).abs() < 1e-9);
        node.validate().expect("perfil de enjambre válido");
    }

    #[test]
    fn contention_hardens_the_advertised_latency() {
        let mut profile = measured("cargado", 6.0, 0.0);
        profile.current_load = 0.5;
        assert!((profile.to_node_profile().latency_ms - 0.75).abs() < 1e-9);
    }

    #[test]
    fn declaring_an_npu_is_carried_over() {
        assert_eq!(measured("npu", 0.0, 11.0).to_node_profile().npu_tops, 11.0);
    }

    #[test]
    fn missing_network_measurement_uses_an_explicit_default() {
        let mut profile = measured("sin-red", 6.0, 0.0);
        profile.network_latency_ms = 0.0;
        assert_eq!(profile.to_node_profile().latency_ms, FALLBACK_LATENCY_MS);
    }

    #[test]
    fn accelerated_nodes_declare_telomerase() {
        assert!(measured("gpu", 6.0, 0.0).to_node_profile().has_telomerase);
        assert!(!measured("cpu", 0.0, 0.0).to_node_profile().has_telomerase);
    }

    #[test]
    fn servable_models_reflect_the_measured_hardware() {
        let zoo = ModelZoo::hecate_reference();
        let models = servable_models(&measured("big", 24.0, 0.0), &zoo);
        assert!(models.contains(&"ncm-base".to_owned()));
        assert!(models.contains(&"ncm-embed".to_owned()));

        let mut small = measured("small", 0.0, 0.0);
        small.ram_gb = 4.0;
        small.ram_available_gb = 1.2;
        let small_models = servable_models(&small, &zoo);
        assert!(
            small_models.len() <= models.len(),
            "un nodo pequeño no puedo anunciar más modelos: {small_models:?} frente a {models:?}"
        );
        assert!(small_models.contains(&"ncm-embed".to_owned()));
    }

    #[test]
    fn empty_catalog_predicts_nothing() {
        let zoo = ModelZoo::empty("vacio");
        assert_eq!(servable_models(&measured("x", 6.0, 0.0), &zoo).len(), 0);
    }

    #[test]
    fn conversion_feeds_the_swarm_planner() {
        let zoo = ModelZoo::hecate_reference();
        let nodes: Vec<NodeProfile> = [
            measured("geekom", 24.0, 0.0),
            measured("t14", 6.0, 0.0),
            measured("viejo", 0.0, 0.0),
        ]
        .iter()
        .map(|profile| profile.to_node_profile_with_models(&zoo))
        .collect();
        let plan = crate::plan_swarm_named(&nodes, 24, 2, "ncm-base").expect("plan");
        assert_eq!(plan.pipeline_count(), 2);
        assert_eq!(plan.uncovered_layers().len(), 0);
    }

    #[test]
    fn tiers_still_work_with_the_conversion() {
        let profile = measured("geekom", 24.0, 0.0);
        let tier = classify_tier(&profile, TierThresholds::default()).expect("clasifica");
        assert!(matches!(
            tier,
            mesh_profiler::CapabilityTier::Mid | mesh_profiler::CapabilityTier::High
        ));
    }

    #[test]
    fn from_impl_and_trait_agree() {
        let profile = measured("igual", 6.0, 0.0);
        assert_eq!(NodeProfile::from(&profile), profile.to_node_profile());
    }
}
