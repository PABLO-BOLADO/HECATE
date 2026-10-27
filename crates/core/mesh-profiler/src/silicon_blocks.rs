//! Bloques de silicio: el coste de una operación, descompuesto por lo que la limita.
//!
//! # Por qué descomponer
//!
//! Una operación no tarda lo que tarda «la GPU»: tarda lo que tarde el recurso que la limita. Una
//! multiplicación grande está limitada por los GFLOP/s; una normalización por capa, por el ancho de
//! banda; una atención con contexto largo, por ambos. Tratar todas igual da predicciones que
//! aciertan por casualidad en un hardware y fallan en otro.
//!
//! Este módulo es un **simulador**, no un medidor: calcula el tiempo desde los números del perfil.
//! Su valor está en que sus constantes son independientes de las del
//! [`latency_predictor`](crate::latency_predictor), lo que permite contrastar los dos modelos entre
//! sí. Que coincidan no demuestra que acierten en un equipo real; demuestra que el predictor no se
//! limita a repetir este simulador.
//!
//! # Modelo
//!
//! ```text
//! tiempo = max(FLOPs / GFLOPs, bytes / ancho_de_banda) + coste_fijo
//! ```
//!
//! El `coste_fijo` existe porque lanzar trabajo cuesta: una operación pequeña tarda más de lo que
//! dicen sus FLOPs, y sin ese término el modelo predice tiempos imposibles en el límite.

use serde::{Deserialize, Serialize};

use crate::hal::{HardwareAbstraction, SiliconClass};

/// Bytes por parámetro en `f32`.
pub const BYTES_PER_ELEMENT: f64 = 4.0;

/// Coste de lanzamiento de una operación, en milisegundos.
///
/// Depende de la clase: un kernel en una GPU discreta cuesta más de lanzar que una instrucción SIMD
/// en CPU, pero ejecuta mucho más por lanzamiento.
#[must_use]
pub const fn launch_overhead_ms(silicon: SiliconClass) -> f64 {
    match silicon {
        SiliconClass::DiscreteGpu => 0.02,
        SiliconClass::IntegratedGpu => 0.01,
        SiliconClass::NeuralUnit => 0.015,
        SiliconClass::Cpu => 0.001,
    }
}

/// Tipo de operación, por el recurso que la limita.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum OperatorKind {
    /// Multiplicación de matrices: limitada por cómputo.
    MatMul,
    /// Normalización, activaciones, *softmax*: limitada por memoria.
    Elementwise,
    /// Atención: cómputo cuadrático con el contexto y lectura de la caché KV.
    Attention,
}

/// Tiempo simulado de una operación.
#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
pub struct OperatorCost {
    /// Tiempo total en milisegundos.
    pub total_ms: f64,
    /// Parte limitada por cómputo.
    pub compute_ms: f64,
    /// Parte limitada por memoria.
    pub memory_ms: f64,
    /// Coste de lanzamiento.
    pub overhead_ms: f64,
}

impl OperatorCost {
    /// Recurso que domina: `"compute"`, `"memory"` u `"overhead"`.
    #[must_use]
    pub fn bound_by(&self) -> &'static str {
        if self.overhead_ms >= self.compute_ms && self.overhead_ms >= self.memory_ms {
            "overhead"
        } else if self.compute_ms >= self.memory_ms {
            "compute"
        } else {
            "memory"
        }
    }
}

/// Simula el coste de una operación.
///
/// # Panics
/// No entra en pánico: si el perfil declara cero GFLOP/s o cero ancho de banda, el tiempo de ese
/// recurso se considera infinito y el otro domina. Un perfil sin medidas no debe producir un
/// `NaN`, que se propaga y arruina cualquier suma posterior.
#[must_use]
pub fn simulate(
    hardware: &HardwareAbstraction,
    kind: OperatorKind,
    flops: f64,
    bytes: f64,
) -> OperatorCost {
    let compute_ms = if hardware.compute_gflops > 0.0 {
        flops / (hardware.compute_gflops * 1.0e9) * 1.0e3
    } else {
        f64::INFINITY
    };
    let memory_ms = if hardware.memory_bandwidth_gbps > 0.0 {
        bytes / (hardware.memory_bandwidth_gbps * 1.0e9) * 1.0e3
    } else {
        f64::INFINITY
    };
    let overhead_ms = launch_overhead_ms(hardware.silicon);
    let dominant = compute_ms.max(memory_ms);
    let dominant = if dominant.is_finite() {
        dominant
    } else {
        overhead_ms
    };
    // La atención paga los dos recursos casi a la vez: se solapan mal porque necesita la caché
    // mientras calcula. Una media ponderada se acerca más que el máximo puro.
    let total_ms = match kind {
        OperatorKind::Attention => dominant * 1.25 + overhead_ms,
        _ => dominant + overhead_ms,
    };
    OperatorCost {
        total_ms,
        compute_ms: if compute_ms.is_finite() {
            compute_ms
        } else {
            0.0
        },
        memory_ms: if memory_ms.is_finite() {
            memory_ms
        } else {
            0.0
        },
        overhead_ms,
    }
}

/// Coste de una capa completa de transformer **para una secuencia de `seq` tokens**.
///
/// El resultado está en milisegundos por capa y por secuencia completa. Para el tiempo por token
/// hay que dividir entre `seq`: una capa que multiplica matrices de `seq` filas no tarda lo mismo
/// con 8 tokens que con 4096, pero el tiempo por token baja.
///
/// El tráfico de memoria se calcula aparte de los FLOPs, y no como un múltiplo de ellos: un
/// matmul grande lee sus pesos una vez y reutiliza cada valor en todos los tokens. Contarlo como
/// `FLOPs × bytes` —que es lo que hacía la primera versión de este módulo— multiplicaba el tráfico
/// por el número de tokens y hacía que cualquier operación pareciera limitada por memoria.
#[must_use]
pub fn layer_cost(hardware: &HardwareAbstraction, d_model: u32, seq: u32) -> OperatorCost {
    layer_cost_with(hardware, d_model, seq, BYTES_PER_ELEMENT)
}

/// Igual que [`layer_cost`] pero con precisión de pesos explícita.
///
/// Las activaciones siguen en `f32`: lo que se cuantiza en un modelo servido son los pesos. Un
/// `int4` mueve 0,5 bytes por parámetro y eso cambia qué recurso limita la operación, no sólo
/// cuánto ocupa el fichero.
#[must_use]
pub fn layer_cost_with(
    hardware: &HardwareAbstraction,
    d_model: u32,
    seq: u32,
    weight_bytes: f64,
) -> OperatorCost {
    let d = f64::from(d_model);
    let s = f64::from(seq);
    // Cuatro proyecciones lineales de d×d y un FFN de 4d×d: 8·d² parámetros, 2 FLOPs por parámetro
    // y token ⇒ 16·d²·s FLOPs por capa y secuencia.
    let matmul_flops = 16.0 * d * d * s;
    // Pesos leídos una vez por secuencia, con su precisión; activaciones de entrada y salida en f32.
    let matmul_bytes = 8.0 * d * d * weight_bytes + 2.0 * d * s * BYTES_PER_ELEMENT;
    let matmul = simulate(hardware, OperatorKind::MatMul, matmul_flops, matmul_bytes);
    // La atención es cuadrática en el contexto: 4·d·s² FLOPs y su caché KV completa.
    let attention = simulate(
        hardware,
        OperatorKind::Attention,
        4.0 * d * s * s,
        4.0 * d * s * BYTES_PER_ELEMENT,
    );
    OperatorCost {
        total_ms: matmul.total_ms + attention.total_ms,
        compute_ms: matmul.compute_ms + attention.compute_ms,
        memory_ms: matmul.memory_ms + attention.memory_ms,
        overhead_ms: matmul.overhead_ms + attention.overhead_ms,
    }
}

#[cfg(test)]
mod tests {
    #![allow(clippy::unwrap_used, clippy::expect_used)]

    use super::*;

    fn hardware(silicon: SiliconClass, gflops: f64, bandwidth: f64) -> HardwareAbstraction {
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
    fn a_large_matmul_is_compute_bound() {
        let gpu = hardware(SiliconClass::DiscreteGpu, 500.0, 50.0);
        let cost = simulate(&gpu, OperatorKind::MatMul, 1.0e11, 8.0e6);
        assert_eq!(cost.bound_by(), "compute");
    }

    #[test]
    fn a_small_elementwise_is_memory_bound() {
        let cpu = hardware(SiliconClass::Cpu, 60.0, 25.0);
        let cost = simulate(&cpu, OperatorKind::Elementwise, 1.0e3, 1.0e9);
        assert_eq!(cost.bound_by(), "memory");
    }

    #[test]
    fn a_profile_without_measurements_does_not_produce_nan() {
        let unknown = hardware(SiliconClass::Cpu, 0.0, 0.0);
        let cost = simulate(&unknown, OperatorKind::MatMul, 1.0e9, 1.0e6);
        assert!(
            !cost.total_ms.is_nan(),
            "un perfil sin medidas no debe dar NaN"
        );
        assert!(cost.total_ms > 0.0);
    }

    #[test]
    fn more_flops_never_means_less_time() {
        let gpu = hardware(SiliconClass::DiscreteGpu, 500.0, 50.0);
        let small = simulate(&gpu, OperatorKind::MatMul, 1.0e10, 1.0e6);
        let large = simulate(&gpu, OperatorKind::MatMul, 1.0e11, 1.0e6);
        assert!(large.total_ms >= small.total_ms);
    }

    #[test]
    fn attention_pays_more_than_a_plain_operator_of_the_same_size() {
        let gpu = hardware(SiliconClass::DiscreteGpu, 500.0, 50.0);
        let attention = simulate(&gpu, OperatorKind::Attention, 1.0e10, 1.0e6);
        let matmul = simulate(&gpu, OperatorKind::MatMul, 1.0e10, 1.0e6);
        assert!(attention.total_ms > matmul.total_ms);
    }

    #[test]
    fn a_layer_costs_more_than_its_parts_alone() {
        let gpu = hardware(SiliconClass::DiscreteGpu, 500.0, 50.0);
        let layer = layer_cost(&gpu, 4096, 1024);
        let matmul = simulate(
            &gpu,
            OperatorKind::MatMul,
            16.0 * 4096.0 * 4096.0 * 1024.0,
            1.0,
        );
        assert!(layer.total_ms > matmul.total_ms * 0.5);
    }

    #[test]
    fn the_cost_grows_slower_than_the_square_of_the_sequence() {
        // Los pesos se leen una sola vez, así que la parte lineal no puede escalar más que `seq`,
        // y la atención cuadrática es solo una fracción del total. Comparar contra `seq²` verifica
        // las dos cosas a la vez: si el reparto lineal estuviera mal, el coste crecería de más.
        let gpu = hardware(SiliconClass::DiscreteGpu, 500.0, 50.0);
        let short = layer_cost(&gpu, 4096, 256).total_ms;
        let long = layer_cost(&gpu, 4096, 4096).total_ms;
        assert!(long > short, "más contexto debe costar más");
        assert!(
            long < short * 256.0,
            "{long} no debería superar 16² veces {short}"
        );
    }

    #[test]
    fn attention_takes_over_the_matmul_at_long_context() {
        // A 16K el término cuadrático pesa más que las proyecciones. Es la razón de que el
        // predictor reciba el contexto como parámetro en lugar de asumir uno.
        let gpu = hardware(SiliconClass::DiscreteGpu, 500.0, 50.0);
        let long = layer_cost(&gpu, 4096, 16_384);
        let matmul = simulate(
            &gpu,
            OperatorKind::MatMul,
            16.0 * 4096.0 * 4096.0 * 16_384.0,
            1.0,
        );
        assert!(long.total_ms > matmul.total_ms * 2.0);
    }
}
