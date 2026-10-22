//! Perfilado completo de un nodo: detección + benchmarks + clasificación.
//!
//! [`profile_node`] es la función que arranca el nodo al incorporarse a la malla. Devuelve
//! un [`NodeReport`] con el perfil, sus fuentes y el tier calculado, más los números crudos
//! de los benchmarks para poder auditar de dónde sale cada decisión.

use crate::bench::{BenchmarkSuite, bench_matmul, run_benchmarks};
use crate::capability::{
    CapabilityTier, FieldSource, NodeCapabilityProfile, TierThresholds, classify_tier,
};
use crate::detect::{detect, detect_nvidia};
use crate::error::ProfilerError;
use crate::host::{contention_from_slowdown, unix_millis};

/// Opciones del perfilado.
#[derive(Debug, Clone, PartialEq)]
pub struct ProfileOptions {
    /// Identificador del nodo.
    pub node_id: String,
    /// TOPS de NPU declarados por el operador; `None` deja el campo ausente.
    pub declared_npu_tops: Option<f64>,
    /// Si es `false`, se omiten los benchmarks de disco y red (perfil rápido).
    pub include_slow_benchmarks: bool,
    /// Umbrales de clasificación.
    pub thresholds: TierThresholds,
}

impl ProfileOptions {
    /// Opciones por defecto para un nodo con benchmarks completos.
    #[must_use]
    pub fn new(node_id: impl Into<String>) -> Self {
        Self {
            node_id: node_id.into(),
            declared_npu_tops: None,
            include_slow_benchmarks: true,
            thresholds: TierThresholds::default(),
        }
    }

    /// Declara los TOPS de NPU.
    #[must_use]
    pub const fn with_npu_tops(mut self, tops: f64) -> Self {
        self.declared_npu_tops = Some(tops);
        self
    }

    /// Activa o desactiva los benchmarks de disco y red.
    #[must_use]
    pub const fn with_slow_benchmarks(mut self, include: bool) -> Self {
        self.include_slow_benchmarks = include;
        self
    }

    /// Fija los umbrales de clasificación.
    #[must_use]
    pub const fn with_thresholds(mut self, thresholds: TierThresholds) -> Self {
        self.thresholds = thresholds;
        self
    }
}

/// Perfil de un nodo junto con los números que lo justifican.
#[derive(Debug, Clone, PartialEq, serde::Serialize)]
pub struct NodeReport {
    /// Perfil listo para el selector.
    pub profile: NodeCapabilityProfile,
    /// Tier calculado por umbrales.
    pub tier: CapabilityTier,
    /// Benchmarks ejecutados.
    pub benchmarks: BenchmarkSuite,
}

/// Perfila el nodo local con las opciones por defecto.
///
/// # Errors
///
/// Devuelve el error del benchmark si el nodo no puede ejecutar ni la multiplicación de
/// matrices (un entorno sin CPU utilizable), o [`ProfilerError::InvalidProfile`] si el
/// perfil resultante no sirve para decidir.
pub async fn profile_node(node_id: impl Into<String>) -> Result<NodeReport, ProfilerError> {
    profile_node_with(ProfileOptions::new(node_id)).await
}

/// Perfila el nodo local con opciones explícitas.
///
/// # Errors
///
/// Ver [`profile_node`].
pub async fn profile_node_with(options: ProfileOptions) -> Result<NodeReport, ProfilerError> {
    let hardware = detect();

    let suite = if options.include_slow_benchmarks {
        run_benchmarks().await?
    } else {
        fast_suite()?
    };

    // Segunda pasada del mismo trabajo: la diferencia con la primera es la contención del
    // host **durante el perfilado**, medida y no supuesta.
    let confirmation = bench_matmul(suite.matmul.size, suite.matmul.rounds)?;
    let current_load = contention_from_slowdown(suite.matmul.gflops, confirmation.gflops);

    let mut profile = NodeCapabilityProfile {
        node_id: options.node_id.clone(),
        cpu_cores: hardware.cpu_cores,
        cpu_ghz: hardware.cpu_ghz,
        cpu_gflops: suite.matmul.gflops,
        ram_gb: hardware.ram_gb,
        ram_available_gb: hardware.ram_available_gb,
        memory_bandwidth_gbps: suite.memory.gbps,
        gpu_vram_gb: hardware.gpu.as_ref().map_or(0.0, |gpu| gpu.vram_gb),
        gpu_name: hardware.gpu.as_ref().map(|gpu| gpu.name.clone()),
        npu_tops: 0.0,
        disk_type: hardware.disk_kind,
        disk_read_mbps: suite.disk.map_or(0.0, |disk| disk.read_mbps),
        network_latency_ms: suite.network.map_or(0.0, |net| net.rtt_ms),
        current_load,
        sources: NodeCapabilityProfile::empty(&options.node_id).sources,
        profiled_unix_ms: unix_millis(),
    };

    // Detección: lo que aporta el sistema operativo y el driver.
    for field in [
        "cpu_cores",
        "cpu_ghz",
        "ram_gb",
        "ram_available_gb",
        "disk_type",
    ] {
        profile.set_source(field, FieldSource::Detected);
    }
    if hardware.gpu.is_some() {
        profile.set_source("gpu_vram_gb", FieldSource::Detected);
    }
    // Medición: lo que se ha cronometrado.
    for field in ["cpu_gflops", "memory_bandwidth_gbps", "current_load"] {
        profile.set_source(field, FieldSource::Measured);
    }
    if suite.disk.is_some() {
        profile.set_source("disk_read_mbps", FieldSource::Measured);
        // El benchmark mide el medio real; si discrepa del tipo reportado, manda la
        // medición.
        let measured = crate::bench::infer_storage_kind(profile.disk_read_mbps);
        if measured != crate::capability::StorageKind::Unknown {
            profile.disk_type = measured;
        }
    }
    if suite.network.is_some() {
        profile.set_source("network_latency_ms", FieldSource::Measured);
    }
    if let Some(tops) = options.declared_npu_tops {
        profile = profile.with_declared_npu(tops);
    }

    profile.validate()?;
    let tier = classify_tier(&profile, options.thresholds)?;
    Ok(NodeReport {
        profile,
        tier,
        benchmarks: suite,
    })
}

/// Batería mínima: sólo cómputo y memoria, sin tocar disco ni red.
fn fast_suite() -> Result<BenchmarkSuite, ProfilerError> {
    let started = std::time::Instant::now();
    let matmul = bench_matmul(crate::bench::MATMUL_SIZE, crate::bench::MATMUL_ROUNDS)?;
    let memory = crate::bench::bench_memory(crate::bench::MEMORY_BYTES)?;
    Ok(BenchmarkSuite {
        matmul,
        memory,
        disk: None,
        network: None,
        total_ms: started.elapsed().as_secs_f64() * 1000.0,
    })
}

/// Comprueba si `nvidia-smi` está disponible sin ejecutar un perfilado completo.
#[must_use]
pub fn gpu_available() -> bool {
    detect_nvidia().is_some()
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

    #[tokio::test]
    async fn full_profile_is_valid_and_sourced() {
        let report = profile_node("nodo-local").await.expect("perfila");
        assert_eq!(report.profile.node_id, "nodo-local");
        assert!(report.profile.cpu_cores >= 1);
        assert!(report.profile.cpu_gflops > 0.0);
        assert!(report.profile.memory_bandwidth_gbps > 0.0);
        assert!(report.profile.ram_gb > 0.0, "sysinfo debe reportar RAM");
        assert!(report.profile.profiled_unix_ms > 1_600_000_000_000);

        // Procedencia: los campos medidos y los detectados deben distinguirse.
        assert_eq!(report.profile.source("cpu_gflops"), FieldSource::Measured);
        assert_eq!(
            report.profile.source("memory_bandwidth_gbps"),
            FieldSource::Measured
        );
        assert_eq!(report.profile.source("ram_gb"), FieldSource::Detected);
        assert_eq!(report.profile.source("current_load"), FieldSource::Measured);

        assert!(CapabilityTier::all().contains(&report.tier));
        assert!(report.benchmarks.total_ms > 0.0);
    }

    #[tokio::test]
    async fn fast_profile_skips_disk_and_network() {
        let report = profile_node_with(ProfileOptions::new("rapido").with_slow_benchmarks(false))
            .await
            .expect("perfila");
        assert!(report.benchmarks.disk.is_none());
        assert!(report.benchmarks.network.is_none());
        assert_eq!(report.profile.source("disk_read_mbps"), FieldSource::Absent);
        assert_eq!(
            report.profile.source("network_latency_ms"),
            FieldSource::Absent
        );
        assert!(report.profile.cpu_gflops > 0.0);
    }

    #[tokio::test]
    async fn declared_npu_is_marked_as_such() {
        let report = profile_node_with(ProfileOptions::new("npu").with_npu_tops(11.0))
            .await
            .expect("perfila");
        assert_eq!(report.profile.npu_tops, 11.0);
        assert_eq!(report.profile.source("npu_tops"), FieldSource::Declared);
        assert!(report.profile.is_accelerated());
    }

    #[tokio::test]
    async fn gpu_is_only_reported_when_detected() {
        let report = profile_node_with(ProfileOptions::new("gpu").with_slow_benchmarks(false))
            .await
            .expect("perfila");
        if gpu_available() {
            assert!(report.profile.gpu_vram_gb > 0.0);
            assert!(report.profile.gpu_name.is_some());
            assert_eq!(report.profile.source("gpu_vram_gb"), FieldSource::Detected);
        } else {
            assert_eq!(report.profile.gpu_vram_gb, 0.0);
            assert!(report.profile.gpu_name.is_none());
            assert_eq!(report.profile.source("gpu_vram_gb"), FieldSource::Absent);
        }
    }

    #[tokio::test]
    async fn custom_thresholds_change_the_tier() {
        let strict = profile_node_with(ProfileOptions::new("estricto").with_thresholds(
            TierThresholds {
                high: 1.0e9,
                low: 1.0e8,
            },
        ))
        .await
        .expect("perfila");
        assert_eq!(strict.tier, CapabilityTier::Low);

        let lenient =
            profile_node_with(ProfileOptions::new("laxo").with_thresholds(TierThresholds {
                high: 1.0e-9,
                low: 1.0e-10,
            }))
            .await
            .expect("perfila");
        assert_eq!(lenient.tier, CapabilityTier::High);
    }

    #[test]
    fn options_default_to_full_profiling() {
        let options = ProfileOptions::new("x");
        assert!(options.include_slow_benchmarks);
        assert!(options.declared_npu_tops.is_none());
        assert_eq!(options.thresholds, TierThresholds::default());
    }
}
