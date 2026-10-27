//! Reparto de operadores entre los silicios de un mismo nodo.
//!
//! # Qué decide
//!
//! Un nodo puede tener GPU, NPU y CPU. Poner la capa entera en el acelerador más rápido es la
//! política obvia y suele ser la equivocada: las operaciones limitadas por memoria no ganan nada en
//! una GPU que además compite por el mismo ancho de banda, y las de lanzamiento corto pierden por el
//! coste de transferir el tensor de ida y vuelta.
//!
//! Este módulo simula las dos alternativas —todo en el acelerador, o cada operador donde es más
//! barato— y devuelve la que gana. Si ganar no compensa el coste de mover datos, lo dice.

use serde::{Deserialize, Serialize};

use crate::hal::{HardwareAbstraction, SiliconClass};
use crate::silicon_blocks::{self, OperatorKind};

/// Coste de mover un byte entre silicios, en milisegundos por gigabyte.
///
/// Es el precio de cruzar el bus: sin él, repartir siempre saldría gratis y el reparto se
/// justificaría solo.
pub const TRANSFER_MS_PER_GB: f64 = 0.35;

/// Dónde acaba cada operador.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub struct OperatorSplit {
    /// El matmul va al acelerador.
    pub matmul_on_accelerator: bool,
    /// Las operaciones elemento a elemento van al acelerador.
    pub elementwise_on_accelerator: bool,
    /// La atención va al acelerador.
    pub attention_on_accelerator: bool,
}

impl OperatorSplit {
    /// Todo en el acelerador, que es la política por defecto.
    #[must_use]
    pub const fn all_accelerated() -> Self {
        Self {
            matmul_on_accelerator: true,
            elementwise_on_accelerator: true,
            attention_on_accelerator: true,
        }
    }

    /// Todo en CPU: el nodo no tiene acelerador, o no se le da nada.
    #[must_use]
    pub const fn all_cpu() -> Self {
        Self {
            matmul_on_accelerator: false,
            elementwise_on_accelerator: false,
            attention_on_accelerator: false,
        }
    }

    /// Operadores que se quedan en el acelerador.
    #[must_use]
    pub const fn accelerated_count(&self) -> u32 {
        self.matmul_on_accelerator as u32
            + self.elementwise_on_accelerator as u32
            + self.attention_on_accelerator as u32
    }

    /// Saltos de silicio: cada cambio de dispositivo obliga a transferir.
    #[must_use]
    pub const fn crossings(&self) -> u32 {
        let accelerated = self.accelerated_count();
        if accelerated == 0 || accelerated == 3 {
            0
        } else {
            2
        }
    }
}

/// Resultado de comparar las dos políticas.
#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
pub struct SplitDecision {
    /// Política elegida.
    pub split: OperatorSplit,
    /// Tiempo simulado de la política elegida, en milisegundos.
    pub chosen_ms: f64,
    /// Tiempo simulado de «todo en el acelerador».
    pub uniform_ms: f64,
}

impl SplitDecision {
    /// Ganancia relativa sobre la política uniforme. Negativa significa que repartir empeora.
    #[must_use]
    pub fn gain(&self) -> f64 {
        if self.uniform_ms <= 0.0 {
            return 0.0;
        }
        1.0 - self.chosen_ms / self.uniform_ms
    }
}

fn cost_of(
    split: OperatorSplit,
    accelerator: &HardwareAbstraction,
    cpu: &HardwareAbstraction,
    d_model: u32,
    seq: u32,
) -> f64 {
    let d = f64::from(d_model);
    let s = f64::from(seq);
    let matmul = (16.0 * d * d * s, (8.0 * d * d + 2.0 * d * s) * 4.0);
    let elementwise = (2.0 * d * s * s, d * s * 4.0);
    let attention = (4.0 * d * s * s, 4.0 * d * s * 4.0);
    let pick = |on_accel: bool, (flops, bytes): (f64, f64), kind| {
        let target = if on_accel { accelerator } else { cpu };
        silicon_blocks::simulate(target, kind, flops, bytes).total_ms
    };
    let compute = pick(split.matmul_on_accelerator, matmul, OperatorKind::MatMul)
        + pick(
            split.elementwise_on_accelerator,
            elementwise,
            OperatorKind::Elementwise,
        )
        + pick(
            split.attention_on_accelerator,
            attention,
            OperatorKind::Attention,
        );
    let moved_gb = f64::from(split.crossings()) * d * s * 4.0 / 1.0e9;
    compute + moved_gb * TRANSFER_MS_PER_GB
}

/// Decide el reparto comparando las ocho combinaciones posibles.
///
/// Se prueban todas en lugar de aplicar una heurística porque son ocho y el coste de evaluarlas es
/// despreciable frente a equivocarse. Una heurística del tipo «lo de memoria a la CPU» habría que
/// justificarla aparte en cada hardware, y este módulo existe justamente para no tener que hacerlo.
#[must_use]
pub fn decide(
    accelerator: &HardwareAbstraction,
    cpu: &HardwareAbstraction,
    d_model: u32,
    seq: u32,
) -> SplitDecision {
    let uniform = OperatorSplit::all_accelerated();
    // Sin acelerador no hay nada que repartir. Devolver «todo acelerado» describiría un nodo que
    // no existe.
    if accelerator_of(accelerator).is_none() {
        let cost = cost_of(OperatorSplit::all_cpu(), accelerator, cpu, d_model, seq);
        return SplitDecision {
            split: OperatorSplit::all_cpu(),
            chosen_ms: cost,
            uniform_ms: cost,
        };
    }
    let uniform_ms = cost_of(uniform, accelerator, cpu, d_model, seq);
    let mut best = uniform;
    let mut best_ms = uniform_ms;
    for bits in 0_u8..8 {
        let candidate = OperatorSplit {
            matmul_on_accelerator: bits & 0b001 != 0,
            elementwise_on_accelerator: bits & 0b010 != 0,
            attention_on_accelerator: bits & 0b100 != 0,
        };
        let cost = cost_of(candidate, accelerator, cpu, d_model, seq);
        // Ante empate se queda la uniforme: menos saltos, menos piezas que explicar.
        if cost < best_ms * 0.999 {
            best = candidate;
            best_ms = cost;
        }
    }
    SplitDecision {
        split: best,
        chosen_ms: best_ms,
        uniform_ms,
    }
}

/// Clase de silicio que actúa como acelerador de un nodo, si la hay.
#[must_use]
pub const fn accelerator_of(hardware: &HardwareAbstraction) -> Option<SiliconClass> {
    match hardware.silicon {
        SiliconClass::Cpu => None,
        other => Some(other),
    }
}

#[cfg(test)]
mod tests {
    #![allow(clippy::unwrap_used, clippy::expect_used)]

    use super::*;

    fn node(silicon: SiliconClass, gflops: f64, bandwidth: f64) -> HardwareAbstraction {
        HardwareAbstraction {
            silicon,
            accelerator_memory_gb: 24.0,
            system_memory_gb: 64.0,
            memory_bandwidth_gbps: bandwidth,
            compute_gflops: gflops,
            cpu_threads: 8,
            measured: true,
        }
    }

    #[test]
    fn a_node_without_accelerator_keeps_everything_on_the_cpu() {
        let cpu = node(SiliconClass::Cpu, 120.0, 50.0);
        let decision = decide(&cpu, &cpu, 4096, 1024);
        assert_eq!(decision.split, OperatorSplit::all_cpu());
        assert_eq!(decision.split.crossings(), 0);
    }

    #[test]
    fn a_fast_accelerator_keeps_everything_where_it_is() {
        let gpu = node(SiliconClass::DiscreteGpu, 1200.0, 900.0);
        let cpu = node(SiliconClass::Cpu, 120.0, 50.0);
        let decision = decide(&gpu, &cpu, 4096, 4096);
        assert_eq!(decision.split, OperatorSplit::all_accelerated());
        assert!((decision.gain()).abs() < 1e-9);
    }

    #[test]
    fn a_memory_bound_operator_does_not_gain_by_moving_to_the_cpu() {
        // Resultado negativo, y por eso está: se esperaba que repartir ayudara y no ayuda. La
        // operación elemento a elemento tiene la misma intensidad aritmética que el matmul
        // (`seq/2` FLOPs por byte), así que el acelerador que gana una gana la otra. Para que la
        // CPU compensara haría falta un acelerador de ~0,2 GB/s, que no existe.
        let gpu = node(SiliconClass::DiscreteGpu, 1200.0, 50.0);
        let cpu = node(SiliconClass::Cpu, 60.0, 400.0);
        for seq in [512_u32, 4096] {
            let decision = decide(&gpu, &cpu, 4096, seq);
            assert_eq!(
                decision.split,
                OperatorSplit::all_accelerated(),
                "contexto {seq}: se esperaba la política uniforme"
            );
            assert!(decision.gain().abs() < 1e-9);
        }
    }

    #[test]
    fn a_slower_accelerator_is_still_the_accelerator() {
        // Si la CPU fuera más rápida en todo, el nodo seguiría siendo heterogéneo y el reparto
        // tendría que reconocerlo; lo que no puede es inventarse un acelerador que no existe.
        let npu = node(SiliconClass::NeuralUnit, 30.0, 5.0);
        let cpu = node(SiliconClass::Cpu, 120.0, 50.0);
        let decision = decide(&npu, &cpu, 4096, 512);
        assert!(decision.chosen_ms <= decision.uniform_ms * 1.000_001);
    }

    #[test]
    fn the_chosen_split_is_never_slower_than_the_uniform_one() {
        let gpu = node(SiliconClass::DiscreteGpu, 300.0, 40.0);
        let cpu = node(SiliconClass::Cpu, 200.0, 50.0);
        for seq in [128_u32, 512, 4096] {
            let decision = decide(&gpu, &cpu, 4096, seq);
            assert!(decision.chosen_ms <= decision.uniform_ms * 1.000_001);
        }
    }

    #[test]
    fn a_split_costs_two_silicon_crossings() {
        let split = OperatorSplit {
            matmul_on_accelerator: true,
            elementwise_on_accelerator: false,
            attention_on_accelerator: true,
        };
        assert_eq!(split.crossings(), 2);
        assert_eq!(split.accelerated_count(), 2);
    }

    #[test]
    fn only_a_non_cpu_node_has_an_accelerator() {
        assert_eq!(accelerator_of(&node(SiliconClass::Cpu, 60.0, 25.0)), None);
        assert_eq!(
            accelerator_of(&node(SiliconClass::NeuralUnit, 300.0, 120.0)),
            Some(SiliconClass::NeuralUnit)
        );
    }
}
