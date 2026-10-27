//! Detección de la HAL a partir del perfil ya medido.
//!
//! # Por qué no detecta hardware directamente
//!
//! Porque ya hay un módulo que lo hace —[`detect`](crate::detect)— y hacerlo dos veces produciría
//! dos respuestas distintas a la misma pregunta el día que una de las dos se actualice. Este
//! módulo **traduce**: perfil medido → [`HardwareAbstraction`].
//!
//! La traducción es donde vive la política de clasificación, y por eso está separada de la
//! medición: cambiar el umbral entre GPU integrada y discreta no debe tocar el código que habla con
//! el driver.

use crate::capability::NodeCapabilityProfile;
use crate::hal::{HardwareAbstraction, SiliconClass};

/// VRAM a partir de la cual se asume GPU dedicada.
///
/// Una GPU integrada reserva una fracción de la memoria del sistema; rara vez declara más de 8 GB
/// como propios. Por encima de eso, es una tarjeta.
pub const DISCRETE_VRAM_THRESHOLD_GB: f64 = 4.0;

/// Clasifica el silicio de un perfil.
#[must_use]
pub fn classify(profile: &NodeCapabilityProfile) -> SiliconClass {
    if profile.gpu_vram_gb >= DISCRETE_VRAM_THRESHOLD_GB {
        SiliconClass::DiscreteGpu
    } else if profile.gpu_vram_gb > 0.0 {
        SiliconClass::IntegratedGpu
    } else if profile.npu_tops > 0.0 {
        SiliconClass::NeuralUnit
    } else {
        SiliconClass::Cpu
    }
}

/// Construye la HAL de un perfil medido.
#[must_use]
pub fn from_profile(profile: &NodeCapabilityProfile) -> HardwareAbstraction {
    HardwareAbstraction {
        silicon: classify(profile),
        accelerator_memory_gb: profile.gpu_vram_gb,
        system_memory_gb: profile.ram_gb,
        memory_bandwidth_gbps: profile.memory_bandwidth_gbps,
        compute_gflops: profile.cpu_gflops,
        cpu_threads: profile.cpu_cores,
        // Un perfil construido a mano puede tener ceros; uno medido siempre declara GFLOPS.
        measured: profile.cpu_gflops > 0.0 && profile.profiled_unix_ms > 0,
    }
}

#[cfg(test)]
mod tests {
    #![allow(clippy::unwrap_used, clippy::expect_used)]

    use super::*;
    use crate::capability::StorageKind;

    fn profile(vram: f64, npu: f64) -> NodeCapabilityProfile {
        NodeCapabilityProfile {
            node_id: "n".to_owned(),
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
            profiled_unix_ms: 1,
            ..NodeCapabilityProfile::default()
        }
    }

    #[test]
    fn a_big_card_is_discrete() {
        assert_eq!(classify(&profile(24.0, 0.0)), SiliconClass::DiscreteGpu);
    }

    #[test]
    fn a_small_shared_gpu_is_integrated() {
        assert_eq!(classify(&profile(2.0, 0.0)), SiliconClass::IntegratedGpu);
    }

    #[test]
    fn an_npu_without_gpu_is_a_neural_unit() {
        assert_eq!(classify(&profile(0.0, 8.0)), SiliconClass::NeuralUnit);
    }

    #[test]
    fn a_node_with_nothing_is_cpu() {
        assert_eq!(classify(&profile(0.0, 0.0)), SiliconClass::Cpu);
    }

    #[test]
    fn a_measured_profile_is_marked_as_such() {
        assert!(from_profile(&profile(6.0, 0.0)).measured);
    }
}
