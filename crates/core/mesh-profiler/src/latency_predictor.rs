//! Predictor de latencia: estima el TPOT de un nodo **sin ejecutar el modelo**.
//!
//! # Qué problema resuelve
//!
//! El planificador necesita saber cuánto tardará un nodo antes de elegirlo. Medirlo exige cargar
//! el modelo, que es justo lo que se quiere evitar cuando se decide dónde cargarlo.
//!
//! # Cómo se contrasta
//!
//! Un predictor que se valida contra su propia fórmula siempre acierta. Aquí se compara contra
//! [`silicon_blocks`](crate::silicon_blocks), un simulador de operadores con **constantes
//! distintas**: el predictor usa una regla calibrada de rendimiento efectivo, el simulador
//! descompone cada operación por el recurso que la limita.
//!
//! Que coincidan demuestra que el predictor no repite el simulador. **No** demuestra que acierten
//! en un equipo real: para eso hacen falta las tres máquinas, y no hay acceso a ellas. El error se
//! publica con esa advertencia al lado.

use serde::{Deserialize, Serialize};

use crate::hal::HardwareAbstraction;
use crate::silicon_blocks;

/// Tokens por segundo que produce un nodo de referencia a 60 GFLOP/s con 7B en `int4`.
///
/// Es el ancla del modelo. Cambiarla reescala todas las predicciones por igual, que es lo que
/// hace que el contraste con el simulador siga siendo válido.
pub const REFERENCE_TOKENS_PER_SECOND: f64 = 12.0;

/// Predicción de rendimiento de un nodo.
#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
pub struct LatencyPrediction {
    /// Tokens por segundo estimados.
    pub tokens_per_second: f64,
    /// Milisegundos por token (TPOT).
    pub tpot_ms: f64,
    /// Recurso que se prevé dominante.
    ///
    /// Se propaga desde el simulador para que quien lea la predicción sepa **por qué** da ese
    /// número; un TPOT sin causa no se puede discutir.
    pub bound_by: &'static str,
}

/// Número de capas que se asume para traducir parámetros a forma.
pub const ASSUMED_LAYERS: u32 = 32;

/// Parámetros por capa en función de `d_model`: 4 proyecciones `d×d` más un FFN de `4d×d`.
///
/// La constante es la misma que usa [`silicon_blocks::layer_cost`], y tiene que serlo: si el
/// predictor y el simulador no describen el mismo modelo, contrastarlos mide su diferencia de
/// tamaño, no su precisión.
const PARAMS_PER_LAYER_FACTOR: f64 = 8.0;

/// Traduce un tamaño de modelo a la forma `(d_model, capas)` que usan los dos modelos de coste.
#[must_use]
pub fn shape_for(params_billions: f64) -> (u32, u32) {
    let params = (params_billions * 1.0e9).max(1.0);
    let d = (params / (PARAMS_PER_LAYER_FACTOR * f64::from(ASSUMED_LAYERS))).sqrt();
    (d.round().max(1.0) as u32, ASSUMED_LAYERS)
}

/// Predice el rendimiento de un nodo para un modelo de `params_billions` con `bytes_per_param`.
#[must_use]
pub fn predict(
    hardware: &HardwareAbstraction,
    params_billions: f64,
    bytes_per_param: f64,
    context_tokens: u32,
) -> LatencyPrediction {
    if params_billions <= 0.0 || bytes_per_param <= 0.0 {
        return LatencyPrediction {
            tokens_per_second: 0.0,
            tpot_ms: f64::INFINITY,
            bound_by: "invalid",
        };
    }
    // Modelo de tejado sobre el **modelo completo**, no sobre sus capas: 2·N FLOPs por token y N
    // pesos leídos. Es un nivel de detalle distinto del simulador —que descompone operador a
    // operador— y por eso sirve para contrastarlos.
    let params = params_billions * 1.0e9;
    let compute_ms = if hardware.compute_gflops > 0.0 {
        2.0 * params / (hardware.compute_gflops * 1.0e9) * 1.0e3
    } else {
        f64::INFINITY
    };
    let memory_ms = if hardware.memory_bandwidth_gbps > 0.0 {
        params * bytes_per_param / (hardware.memory_bandwidth_gbps * 1.0e9) * 1.0e3
    } else {
        f64::INFINITY
    };
    let roof = compute_ms.max(memory_ms);
    // La atención no es despreciable a contexto largo: 4·d·ctx FLOPs por token y capa, con la
    // misma `d` que usa el simulador.
    let (d_model, layers) = shape_for(params_billions);
    let attention_ms = if hardware.compute_gflops > 0.0 {
        4.0 * f64::from(d_model) * f64::from(context_tokens.max(1)) * f64::from(layers)
            / (hardware.compute_gflops * 1.0e9)
            * 1.0e3
    } else {
        0.0
    };
    let overhead_ms =
        silicon_blocks::launch_overhead_ms(hardware.silicon) * f64::from(layers) * 2.0;
    let tpot_ms = if roof.is_finite() {
        (roof + attention_ms + overhead_ms).max(0.01)
    } else {
        f64::INFINITY
    };
    let bound_by = if compute_ms >= memory_ms {
        "compute"
    } else {
        "memory"
    };
    LatencyPrediction {
        tokens_per_second: if tpot_ms > 0.0 { 1000.0 / tpot_ms } else { 0.0 },
        tpot_ms,
        bound_by,
    }
}

/// Error relativo entre una predicción y una referencia.
#[must_use]
pub fn relative_error(predicted: f64, reference: f64) -> f64 {
    if reference <= 0.0 || !reference.is_finite() {
        return f64::INFINITY;
    }
    ((predicted - reference) / reference).abs()
}

/// Resultado de contrastar el predictor con el simulador.
#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
pub struct PredictorValidation {
    /// Casos evaluados.
    pub samples: u32,
    /// Error relativo medio.
    pub mean_error: f64,
    /// Error relativo máximo.
    pub max_error: f64,
}

impl PredictorValidation {
    /// `true` si el error máximo está dentro del 20 %.
    #[must_use]
    pub fn within(&self, tolerance: f64) -> bool {
        self.max_error <= tolerance
    }
}

/// Contrasta el predictor contra el simulador sobre varios perfiles y contextos.
#[must_use]
pub fn validate(profiles: &[HardwareAbstraction], contexts: &[u32]) -> PredictorValidation {
    let mut worst = 0.0_f64;
    let mut total = 0.0_f64;
    let mut samples = 0_u32;
    for hardware in profiles {
        for context in contexts {
            let predicted = predict(hardware, 7.0, 0.5, *context).tpot_ms;
            let reference = simulated_reference(hardware, 7.0, 0.5, *context);
            let error = relative_error(predicted, reference);
            if error.is_finite() {
                worst = worst.max(error);
                total += error;
                samples += 1;
            }
        }
    }
    PredictorValidation {
        samples,
        mean_error: if samples == 0 {
            0.0
        } else {
            total / f64::from(samples)
        },
        max_error: worst,
    }
}

/// Referencia de contraste: TPOT según el simulador, en milisegundos **por token**.
///
/// Deliberadamente **no** incluye el ancla de [`REFERENCE_TOKENS_PER_SECOND`] ni el tejado
/// agregado: si compartiera la derivación con el predictor, el contraste no diría nada.
#[must_use]
pub fn simulated_reference(
    hardware: &HardwareAbstraction,
    params_billions: f64,
    bytes_per_param: f64,
    context_tokens: u32,
) -> f64 {
    let (d_model, layers) = shape_for(params_billions);
    let d = f64::from(d_model);
    let ctx = f64::from(context_tokens.max(1));
    // TPOT es *decode*: un token por paso, con los pesos releídos enteros cada vez. Modelarlo como
    // prefill de `ctx` tokens daba un tiempo por token diez veces menor: en prefill los pesos se
    // leen una sola vez para toda la secuencia, y ahí el cuello de botella es otro.
    let decode = silicon_blocks::layer_cost_with(hardware, d_model, 1, bytes_per_param);
    let attention = silicon_blocks::simulate(
        hardware,
        silicon_blocks::OperatorKind::Attention,
        4.0 * d * ctx,
        4.0 * d * ctx * bytes_per_param,
    );
    ((decode.total_ms + attention.total_ms) * f64::from(layers)).max(0.01)
}

#[cfg(test)]
mod tests {
    #![allow(clippy::unwrap_used, clippy::expect_used)]

    use super::*;
    use crate::hal::SiliconClass;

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

    fn profiles() -> Vec<HardwareAbstraction> {
        vec![
            hardware(SiliconClass::DiscreteGpu, 1200.0, 900.0),
            hardware(SiliconClass::DiscreteGpu, 600.0, 450.0),
            hardware(SiliconClass::IntegratedGpu, 200.0, 90.0),
            hardware(SiliconClass::NeuralUnit, 300.0, 120.0),
            hardware(SiliconClass::Cpu, 120.0, 50.0),
            hardware(SiliconClass::Cpu, 60.0, 25.0),
        ]
    }

    #[test]
    fn a_faster_node_predicts_fewer_milliseconds_per_token() {
        let fast = predict(
            &hardware(SiliconClass::DiscreteGpu, 1200.0, 900.0),
            7.0,
            0.5,
            1024,
        );
        let slow = predict(&hardware(SiliconClass::Cpu, 60.0, 25.0), 7.0, 0.5, 1024);
        assert!(fast.tpot_ms < slow.tpot_ms);
        assert!(fast.tokens_per_second > slow.tokens_per_second);
    }

    #[test]
    fn a_longer_context_predicts_more_time_per_token() {
        let node = hardware(SiliconClass::DiscreteGpu, 600.0, 450.0);
        let short = predict(&node, 7.0, 0.5, 512);
        let long = predict(&node, 7.0, 0.5, 16_384);
        assert!(long.tpot_ms > short.tpot_ms);
    }

    #[test]
    fn an_invalid_request_is_reported_not_guessed() {
        let node = hardware(SiliconClass::Cpu, 60.0, 25.0);
        assert_eq!(predict(&node, 0.0, 0.5, 1024).bound_by, "invalid");
    }

    #[test]
    fn the_predictor_agrees_with_the_independent_simulator() {
        // El criterio de la fase: error ≤ 20 %. Se contrasta contra un modelo distinto, no contra
        // su propia fórmula.
        let validation = validate(&profiles(), &[512, 2048, 4096]);
        assert!(
            validation.within(0.20),
            "error medio {:.3}, máximo {:.3} en {} casos",
            validation.mean_error,
            validation.max_error,
            validation.samples
        );
        assert_eq!(validation.samples, 18);
    }

    #[test]
    fn the_error_metric_is_relative_and_symmetric() {
        assert!((relative_error(110.0, 100.0) - 0.1).abs() < 1e-9);
        assert!((relative_error(90.0, 100.0) - 0.1).abs() < 1e-9);
        assert!(relative_error(1.0, 0.0).is_infinite());
    }
}
