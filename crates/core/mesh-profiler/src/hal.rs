//! Capa de abstracción de hardware: qué acelerador hay, no qué marca es.
//!
//! # El problema
//!
//! El planificador ya elige variante por VRAM y motor por perfil. Lo que no tenía era una
//! descripción **portable** del silicio: cada consulta preguntaba por `gpu_vram_gb > 0.0` o
//! `npu_tops > 0.0`, que es una forma de escribir «NVIDIA o Intel» sin decirlo.
//!
//! Con una clase de silicio, el resto del sistema pregunta por **capacidades** —«¿hay una unidad
//! matricial?», «¿comparte memoria con la CPU?»— y añadir un acelerador nuevo es añadir una
//! variante al enum, no buscar los `if` repartidos por el árbol.
//!
//! # Lo que esta capa no hace
//!
//! No detecta nada: eso es [`detect_hal`](crate::detect_hal). No mide: toma el perfil ya medido.
//! Y no promete que exista un *backend* para cada clase —`mesh-worker-net::BackendKind` es quien
//! sabe qué motor hay—. La HAL describe el hardware; el motor elige cómo usarlo.

use serde::{Deserialize, Serialize};

/// Clase de acelerador, por capacidades y no por fabricante.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum SiliconClass {
    /// GPU discreta con memoria propia (CUDA o equivalente).
    DiscreteGpu,
    /// GPU integrada que comparte memoria con la CPU.
    IntegratedGpu,
    /// Unidad neuronal dedicada.
    NeuralUnit,
    /// Sólo CPU.
    Cpu,
}

impl SiliconClass {
    /// Nombre estable para JSON y logs.
    #[must_use]
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::DiscreteGpu => "discrete_gpu",
            Self::IntegratedGpu => "integrated_gpu",
            Self::NeuralUnit => "neural_unit",
            Self::Cpu => "cpu",
        }
    }

    /// `true` si la memoria del acelerador es **exclusiva** y no compite con el sistema.
    ///
    /// Es la diferencia que decide si un modelo cabe de verdad: en un chip integrado, «caben 8
    /// GB» significa «caben 8 GB que la CPU también necesita para dibujar el escritorio».
    #[must_use]
    pub const fn has_exclusive_memory(self) -> bool {
        matches!(self, Self::DiscreteGpu)
    }

    /// `true` si puede ejecutar multiplicaciones de matrices aceleradas.
    #[must_use]
    pub const fn has_matrix_units(self) -> bool {
        !matches!(self, Self::Cpu)
    }

    /// Velocidad relativa frente a la CPU para cómputo matricial.
    ///
    /// No es una medición: es el orden de magnitud que separa las clases, y sólo se usa cuando no
    /// hay medida del nodo. Cuando la hay, manda la medida.
    #[must_use]
    pub const fn relative_speedup(self) -> f64 {
        match self {
            Self::DiscreteGpu => 12.0,
            Self::IntegratedGpu => 4.0,
            Self::NeuralUnit => 6.0,
            Self::Cpu => 1.0,
        }
    }
}

/// Descripción portable del hardware de un nodo.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct HardwareAbstraction {
    /// Clase del acelerador principal.
    pub silicon: SiliconClass,
    /// Memoria del acelerador en gigabytes (0 en CPU pura).
    pub accelerator_memory_gb: f64,
    /// Memoria del sistema en gigabytes.
    pub system_memory_gb: f64,
    /// Ancho de banda de memoria en GB/s, medido si existe.
    pub memory_bandwidth_gbps: f64,
    /// Capacidad de cómputo en GFLOP/s, medida si existe.
    pub compute_gflops: f64,
    /// Hilos de CPU utilizables (núcleos físicos, no lógicos).
    pub cpu_threads: u32,
    /// `true` si el perfil procede de una medición y no de una ficha técnica.
    pub measured: bool,
}

impl HardwareAbstraction {
    /// Memoria utilizable de verdad por el modelo.
    ///
    /// Con memoria exclusiva se puede usar casi toda la del acelerador; con memoria compartida hay
    /// que dejar margen al sistema, y ese margen es más grande que el de una GPU discreta porque
    /// el escritorio compite por el mismo bus.
    #[must_use]
    pub fn usable_memory_gb(&self) -> f64 {
        if self.silicon.has_exclusive_memory() {
            self.accelerator_memory_gb.max(0.0)
        } else {
            (self.system_memory_gb * 0.5).max(0.0)
        }
    }

    /// `true` si el nodo puede ejecutar un modelo que necesita `required_gb`.
    #[must_use]
    pub fn fits(&self, required_gb: f64) -> bool {
        self.usable_memory_gb() >= required_gb
    }

    /// Velocidad relativa aplicable a este nodo.
    ///
    /// Con medida usa la medida; sin ella, el orden de magnitud de la clase.
    #[must_use]
    pub fn effective_speedup(&self) -> f64 {
        if self.measured && self.compute_gflops > 0.0 {
            // Normalizado contra una CPU de referencia de 60 GFLOP/s.
            (self.compute_gflops / 60.0).max(1.0)
        } else {
            self.silicon.relative_speedup()
        }
    }
}

#[cfg(test)]
mod tests {
    #![allow(clippy::unwrap_used, clippy::expect_used, clippy::float_cmp)]

    use super::*;

    fn hardware(silicon: SiliconClass, vram: f64, ram: f64) -> HardwareAbstraction {
        HardwareAbstraction {
            silicon,
            accelerator_memory_gb: vram,
            system_memory_gb: ram,
            memory_bandwidth_gbps: 25.0,
            compute_gflops: 60.0,
            cpu_threads: 8,
            measured: false,
        }
    }

    #[test]
    fn exclusive_memory_is_usable_in_full() {
        let gpu = hardware(SiliconClass::DiscreteGpu, 24.0, 128.0);
        assert_eq!(gpu.usable_memory_gb(), 24.0);
        assert!(gpu.fits(20.0));
    }

    #[test]
    fn shared_memory_leaves_half_to_the_system() {
        let integrated = hardware(SiliconClass::IntegratedGpu, 8.0, 64.0);
        assert_eq!(integrated.usable_memory_gb(), 32.0);
        assert!(
            !integrated.silicon.has_exclusive_memory(),
            "la memoria del integrado compite con el escritorio"
        );
    }

    #[test]
    fn a_cpu_only_node_still_has_memory() {
        let cpu = hardware(SiliconClass::Cpu, 0.0, 32.0);
        assert_eq!(cpu.usable_memory_gb(), 16.0);
        assert!(!cpu.silicon.has_matrix_units());
    }

    #[test]
    fn a_measured_profile_overrides_the_class_estimate() {
        let mut measured = hardware(SiliconClass::Cpu, 0.0, 64.0);
        measured.measured = true;
        measured.compute_gflops = 120.0;
        assert_eq!(measured.effective_speedup(), 2.0);
        let declared = hardware(SiliconClass::Cpu, 0.0, 64.0);
        assert_eq!(declared.effective_speedup(), 1.0);
    }

    #[test]
    fn the_classes_are_ordered_by_speed() {
        assert!(
            SiliconClass::DiscreteGpu.relative_speedup()
                > SiliconClass::NeuralUnit.relative_speedup()
        );
        assert!(
            SiliconClass::NeuralUnit.relative_speedup()
                > SiliconClass::IntegratedGpu.relative_speedup()
        );
        assert!(SiliconClass::IntegratedGpu.relative_speedup() > 1.0);
    }
}
