//! Perfilado continuo de nodos heterogéneos: medir, detectar y clasificar.
//!
//! # Qué resuelve
//!
//! Repartir un modelo uniforme entre nodos asume que los nodos son parecidos. Cuando el
//! parque va de un portátil de 8 GB a una workstation con dos GPU, esa suposición falla en
//! las dos direcciones: el nodo grande queda infrautilizado y el pequeño se atraganta.
//! Este crate produce la información que permite **adaptar el modelo al hardware** en lugar
//! de forzar el hardware al modelo:
//!
//! ```text
//!   detect()  ──►  qué hardware hay     (sysinfo, nvidia-smi)
//!   bench()   ──►  cuánto rinde         (matmul, memoria, disco, red)
//!   profile() ──►  NodeCapabilityProfile + tier
//!   host()    ──►  cuánto está ocupado el host (telemetría continua)
//! ```
//!
//! # La regla que ordena el crate
//!
//! **Ningún número se asume.** Un campo que no se puede medir ni detectar queda a cero con
//! [`FieldSource::Absent`], y quien decide lo trata como "sin capacidad" en lugar de como
//! "capacidad típica". Un TOPS de NPU declarado se marca [`FieldSource::Declared`] y no se
//! confunde con una medición.
//!
//! # Ejemplo
//!
//! ```no_run
//! # async fn ejemplo() -> Result<(), Box<dyn std::error::Error>> {
//! use mesh_profiler::{CapabilityTier, profile_node};
//!
//! let report = profile_node("t14").await?;
//! println!(
//!     "{} → {} GFLOPS, {:.1} GB/s, tier {:?}",
//!     report.profile.node_id,
//!     report.profile.cpu_gflops,
//!     report.profile.memory_bandwidth_gbps,
//!     report.tier
//! );
//! assert!(CapabilityTier::all().contains(&report.tier));
//! # Ok(())
//! # }
//! ```

#![deny(missing_docs)]

pub mod bench;
pub mod capability;
pub mod detect;
pub mod detect_hal;
pub mod error;
pub mod hal;
pub mod host;
pub mod latency_predictor;
pub mod operator_split;
pub mod profile;
pub mod silicon_blocks;

pub use bench::{
    BenchmarkSuite, DiskResult, MatmulResult, MemoryResult, NetworkResult, bench_disk,
    bench_matmul, bench_memory, bench_network_latency, infer_storage_kind, median, run_benchmarks,
};
pub use capability::{
    CAPABILITY_REFERENCE, CAPABILITY_WEIGHTS, CPU_ONLY_CLASS, CapabilityTier, FEATURE_COUNT,
    FieldSource, KMeansOutcome, NPU_CLASS, NodeCapabilityProfile, REFERENCE_CLASS, StorageKind,
    TierThresholds, classify_tier, classify_tier_from_history, kmeans,
};
pub use detect::{GpuInfo, HardwareDetection, detect, detect_nvidia};
pub use error::ProfilerError;
pub use host::{
    ContentionBaseline, HostMetrics, HostSampler, contention_from_slowdown, unix_millis,
};
pub use profile::{NodeReport, ProfileOptions, gpu_available, profile_node, profile_node_with};
