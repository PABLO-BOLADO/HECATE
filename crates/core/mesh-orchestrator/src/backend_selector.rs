//! Elección del motor de inferencia **por nodo**, a partir de su perfil medido.
//!
//! # Por qué por nodo y no por clúster
//!
//! Un clúster real es heterogéneo: un portátil sin GPU, una torre con una tarjeta grande y un
//! equipo con NPU. Elegir un solo motor para todos obliga a usar el que funciona en el peor,
//! y ese suele ser el que peor aprovecha al mejor. La elección se toma con el perfil que
//! `mesh-profiler` ya midió, que es la única información real disponible.
//!
//! # La política, y por qué es esa
//!
//! | Situación del nodo | Motor | Razón |
//! | --- | --- | --- |
//! | VRAM ≥ 12 GB | `vLLM` | el *batching* continuo amortiza el coste de gestión entre peticiones concurrentes |
//! | VRAM > 0 | `llama.cpp` | cuantización agresiva: cabe un modelo útil en 6 GB |
//! | Sin VRAM pero con NPU | `MLC-LLM` | compila para el backend nativo del NPU |
//! | Sin acelerador | `llama.cpp` | es el único que rinde en CPU pura |
//!
//! Los umbrales son **política**, no medición. `12 GB` es el punto a partir del cual una
//! tarjeta sostiene varias secuencias a la vez con un modelo de 7B cuantizado; por debajo, el
//! *batching* no tiene con qué llenarse y `vLLM` sólo añade complejidad de despliegue. Está en
//! el ADR 0004 y cambiarlo exige otro ADR.

use serde::{Deserialize, Serialize};

use mesh_profiler::NodeCapabilityProfile;
use mesh_worker_net::BackendKind;

/// VRAM a partir de la cual el *batching* continuo de `vLLM` compensa.
pub const VLLM_VRAM_THRESHOLD_GB: f64 = 12.0;

/// Elección de motor para un nodo, con su justificación.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct BackendChoice {
    /// Nodo al que se refiere.
    pub node_id: String,
    /// Motor elegido.
    pub kind: BackendKind,
    /// Por qué se eligió, en una línea, para el log y el informe.
    pub reason: String,
}

/// Elige el motor que corresponde a un perfil.
#[must_use]
pub fn select_backend(profile: &NodeCapabilityProfile) -> BackendChoice {
    let (kind, reason) = if profile.gpu_vram_gb >= VLLM_VRAM_THRESHOLD_GB {
        (
            BackendKind::Vllm,
            format!(
                "{:.1} GB de VRAM: el batching continuo tiene con qué llenarse",
                profile.gpu_vram_gb
            ),
        )
    } else if profile.gpu_vram_gb > 0.0 {
        (
            BackendKind::LlamaCpp,
            format!(
                "{:.1} GB de VRAM: cuantización agresiva antes que batching",
                profile.gpu_vram_gb
            ),
        )
    } else if profile.npu_tops > 0.0 {
        (
            BackendKind::Mlc,
            format!(
                "sin VRAM y {:.1} TOPS de NPU: MLC compila para el NPU",
                profile.npu_tops
            ),
        )
    } else {
        (
            BackendKind::LlamaCpp,
            "sin acelerador: llama.cpp es el único que rinde en CPU pura".to_owned(),
        )
    };
    BackendChoice {
        node_id: profile.node_id.clone(),
        kind,
        reason,
    }
}

/// Elige el motor de cada nodo y exige que el clúster sea coherente.
///
/// # Errors
/// Devuelve una descripción si hay nodos repetidos o si ningún perfil es utilizable.
pub fn plan_backends(profiles: &[NodeCapabilityProfile]) -> Result<Vec<BackendChoice>, String> {
    if profiles.is_empty() {
        return Err("no hay perfiles de nodo".to_owned());
    }
    let mut seen: Vec<&str> = profiles.iter().map(|node| node.node_id.as_str()).collect();
    seen.sort_unstable();
    for pair in seen.windows(2) {
        if pair[0] == pair[1] {
            return Err(format!("nodo repetido en el clúster: {}", pair[0]));
        }
    }
    Ok(profiles.iter().map(select_backend).collect())
}

/// `true` si el clúster necesita más de un motor.
///
/// No es una curiosidad: si la respuesta es `false`, la federación no aporta nada a ese
/// despliegue concreto y decirlo evita vender una capacidad que no se está usando.
#[must_use]
pub fn is_heterogeneous(choices: &[BackendChoice]) -> bool {
    let mut kinds: Vec<BackendKind> = choices.iter().map(|choice| choice.kind).collect();
    kinds.sort_by_key(|kind| kind.as_str());
    kinds.dedup();
    kinds.len() > 1
}

#[cfg(test)]
mod tests {
    #![allow(clippy::unwrap_used, clippy::expect_used)]

    use super::*;
    use mesh_profiler::StorageKind;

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

    #[test]
    fn a_big_gpu_gets_vllm() {
        let choice = select_backend(&profile("torre", 24.0, 0.0));
        assert_eq!(choice.kind, BackendKind::Vllm);
    }

    #[test]
    fn a_small_gpu_gets_llama_cpp() {
        let choice = select_backend(&profile("portatil", 6.0, 0.0));
        assert_eq!(choice.kind, BackendKind::LlamaCpp);
    }

    #[test]
    fn a_npu_without_gpu_gets_mlc() {
        let choice = select_backend(&profile("t14", 0.0, 8.0));
        assert_eq!(choice.kind, BackendKind::Mlc);
    }

    #[test]
    fn a_cpu_only_node_gets_llama_cpp_and_says_why() {
        let choice = select_backend(&profile("viejo", 0.0, 0.0));
        assert_eq!(choice.kind, BackendKind::LlamaCpp);
        assert!(choice.reason.contains("CPU pura"));
    }

    #[test]
    fn the_three_classes_produce_three_engines() {
        // Criterio de salida de la fase: el mismo clúster no puede acabar con un solo motor.
        let choices = plan_backends(&[
            profile("torre", 24.0, 0.0),
            profile("portatil", 6.0, 0.0),
            profile("t14", 0.0, 8.0),
        ])
        .unwrap();
        let kinds: Vec<BackendKind> = choices.iter().map(|choice| choice.kind).collect();
        assert_eq!(
            kinds,
            vec![BackendKind::Vllm, BackendKind::LlamaCpp, BackendKind::Mlc]
        );
        assert!(is_heterogeneous(&choices));
    }

    #[test]
    fn a_homogeneous_cluster_is_declared_homogeneous() {
        let choices = plan_backends(&[profile("a", 24.0, 0.0), profile("b", 24.0, 0.0)]).unwrap();
        assert!(!is_heterogeneous(&choices));
    }

    #[test]
    fn duplicate_nodes_are_rejected() {
        assert!(plan_backends(&[profile("a", 1.0, 0.0), profile("a", 2.0, 0.0)]).is_err());
        assert!(plan_backends(&[]).is_err());
    }
}
