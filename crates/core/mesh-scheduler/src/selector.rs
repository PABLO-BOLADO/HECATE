//! Selector device-aware: elige la variante que mejor encaja en **este** nodo.
//!
//! # El problema
//!
//! Con un catálogo de variantes y el perfil medido de cada nodo, la pregunta es cuál
//! servir. La respuesta ingenua ("la más precisa que quepa") es mala por dos motivos: deja
//! sin servicio a los nodos modestos que sí pueden atender con una variante menor, y
//! desaprovecha los nodos grandes sirviéndoles latencia innecesaria.
//!
//! La respuesta que implementa este módulo es **puntuación multi-criterio con
//! restricciones duras**:
//!
//! ```text
//!   filtro duro:  ¿cabe en memoria?  ¿cumple presupuesto de latencia?  ¿supera el mínimo de precisión?
//!                              │
//!                              ▼
//!   puntuación:   w_acc · precisión + w_lat · (1 − latencia) + w_ene · (1 − energía)
//!                              │
//!                              ▼
//!   la mejor puntuación gana; empate → identificador menor (determinismo)
//! ```
//!
//! Las tres componentes se normalizan **entre las candidatas viables**, no contra un
//! máximo absoluto: así el peso de cada criterio significa lo mismo en un nodo con seis
//! variantes y en uno con dos.
//!
//! # Predicción de latencia
//!
//! No se usa la latencia de referencia del catálogo directamente: se reescala con un modelo
//! *roofline* sobre las medidas del nodo.
//!
//! ```text
//!   cómputo  = 2 · params · tokens / (gflops_efectivos · 10^9)      segundos
//!   memoria  = bytes_pesos / (ancho_de_banda · 10^9)                segundos
//!   latencia = max(cómputo, memoria) · (1 + contención_medida)
//! ```
//!
//! Es una **predicción**, no una medición: sirve para ordenar candidatas, que es lo que
//! necesita el selector. El campo `predicted_latency_ms` de cada decisión lo dice en su
//! nombre para que nadie lo publique como si fuera un benchmark.

use serde::{Deserialize, Serialize};

use mesh_profiler::{NodeCapabilityProfile, StorageKind};

use crate::error::ShardingError;
use crate::model_zoo::{ModelVariant, ModelZoo, ReferenceDevice};

/// Tokens por petición que se asumen si la tarea no lo especifica.
pub const DEFAULT_TOKENS: u32 = 128;

/// Margen de memoria que debe quedar libre, en tanto por uno.
pub const MEMORY_HEADROOM: f64 = 0.1;

/// Pérdida relativa de precisión que se acepta a cambio de latencia o energía.
///
/// El objetivo [`Objective::Balanced`] no compara todas las variantes entre sí: primero
/// descarta las que pierden más de un 5 % de precisión **relativa** frente a la mejor
/// viable. Sin ese filtro, la normalización min-max da a la variante más pequeña un `1.0`
/// en latencia y en energía, y el criterio colapsa siempre a la más barata: el nodo acabaría
/// sirviendo 0.798 de precisión cuando tenía hardware para 0.905.
///
/// Quien quiera sacrificar más precisión lo pide explícitamente con
/// [`Objective::Latency`] y, si hace falta, un mínimo en
/// [`TaskSpec::with_min_accuracy`].
pub const MAX_ACCURACY_LOSS: f64 = 0.05;

/// Criterio que se optimiza al elegir variante.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Objective {
    /// Equilibrio entre precisión, latencia y energía.
    Balanced,
    /// Minimizar latencia, sacrificando algo de precisión.
    Latency,
    /// Maximizar precisión, aceptando más latencia.
    Accuracy,
    /// Minimizar energía por petición.
    Energy,
}

impl Objective {
    /// Pesos de cada criterio; suman `1.0`.
    #[must_use]
    pub const fn weights(self) -> CriterionWeights {
        match self {
            Self::Balanced => CriterionWeights {
                accuracy: 0.45,
                latency: 0.35,
                energy: 0.20,
            },
            Self::Latency => CriterionWeights {
                accuracy: 0.20,
                latency: 0.70,
                energy: 0.10,
            },
            Self::Accuracy => CriterionWeights {
                accuracy: 0.80,
                latency: 0.10,
                energy: 0.10,
            },
            Self::Energy => CriterionWeights {
                accuracy: 0.20,
                latency: 0.15,
                energy: 0.65,
            },
        }
    }

    /// Nombre estable para logs y JSON.
    #[must_use]
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::Balanced => "balanced",
            Self::Latency => "latency",
            Self::Accuracy => "accuracy",
            Self::Energy => "energy",
        }
    }
}

/// Pesos de los tres criterios.
#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
pub struct CriterionWeights {
    /// Peso de la precisión.
    pub accuracy: f64,
    /// Peso de la latencia (invertida: menos es mejor).
    pub latency: f64,
    /// Peso de la energía (invertida: menos es mejor).
    pub energy: f64,
}

impl CriterionWeights {
    /// Suma de los pesos.
    #[must_use]
    pub const fn total(&self) -> f64 {
        self.accuracy + self.latency + self.energy
    }
}

/// Especificación de la tarea que se quiere servir.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct TaskSpec {
    /// Nombre de la tarea (`chat`, `embedding`, ...).
    pub task: String,
    /// Criterio a optimizar.
    pub objective: Objective,
    /// Presupuesto máximo de latencia por petición, en ms.
    pub max_latency_ms: Option<f64>,
    /// Precisión mínima aceptable en `[0, 1]`.
    pub min_accuracy: Option<f64>,
    /// Tokens por petición, para la predicción.
    pub tokens: u32,
}

impl TaskSpec {
    /// Especificación con el objetivo equilibrado y sin restricciones.
    #[must_use]
    pub fn new(task: impl Into<String>) -> Self {
        Self {
            task: task.into(),
            objective: Objective::Balanced,
            max_latency_ms: None,
            min_accuracy: None,
            tokens: DEFAULT_TOKENS,
        }
    }

    /// Fija el criterio a optimizar.
    #[must_use]
    pub const fn with_objective(mut self, objective: Objective) -> Self {
        self.objective = objective;
        self
    }

    /// Impone un presupuesto de latencia.
    #[must_use]
    pub const fn with_latency_budget(mut self, max_latency_ms: f64) -> Self {
        self.max_latency_ms = Some(max_latency_ms);
        self
    }

    /// Impone una precisión mínima.
    #[must_use]
    pub const fn with_min_accuracy(mut self, min_accuracy: f64) -> Self {
        self.min_accuracy = Some(min_accuracy);
        self
    }

    /// Fija los tokens por petición.
    #[must_use]
    pub const fn with_tokens(mut self, tokens: u32) -> Self {
        self.tokens = if tokens == 0 { 1 } else { tokens };
        self
    }

    /// Valida la especificación.
    ///
    /// # Errors
    ///
    /// Devuelve [`ShardingError::InvalidConfig`] si falta la tarea o alguna restricción
    /// está fuera de rango.
    pub fn validate(&self) -> Result<(), ShardingError> {
        if self.task.trim().is_empty() {
            return Err(ShardingError::InvalidConfig(
                "la tarea necesita un nombre".to_owned(),
            ));
        }
        if let Some(budget) = self.max_latency_ms
            && (!budget.is_finite() || budget <= 0.0)
        {
            return Err(ShardingError::InvalidConfig(format!(
                "el presupuesto de latencia debe ser positivo, vale {budget}"
            )));
        }
        if let Some(floor) = self.min_accuracy
            && !(0.0..=1.0).contains(&floor)
        {
            return Err(ShardingError::InvalidConfig(format!(
                "la precisión mínima debe estar en [0,1], vale {floor}"
            )));
        }
        Ok(())
    }
}

/// Motivo por el que una variante fue descartada.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(tag = "kind", rename_all = "snake_case")]
pub enum RejectReason {
    /// La variante exige más memoria de la que el nodo puede ofrecer.
    InsufficientMemory {
        /// Huella residente de los pesos.
        footprint_gb: f64,
        /// Memoria útil del nodo.
        available_gb: f64,
    },
    /// La latencia predicha supera el presupuesto de la tarea.
    OverLatencyBudget {
        /// Latencia predicha.
        predicted_ms: f64,
        /// Presupuesto.
        budget_ms: f64,
    },
    /// La precisión esperada no llega al mínimo exigido.
    BelowAccuracyFloor {
        /// Precisión esperada.
        expected: f64,
        /// Mínimo exigido.
        minimum: f64,
    },
    /// La cuantización exige más aceleración de la que el nodo tiene.
    ///
    /// No es falta de memoria: la variante cabría, pero en un nodo sin acelerador sería la
    /// peor forma de gastarlo. Ver `docs/adr/0001-acceleration-ratio.md`.
    NeedsAcceleration {
        /// Fracción de aceleración que exige la cuantización.
        demand: f64,
        /// Fracción de aceleración del nodo.
        available: f64,
    },
}

impl RejectReason {
    /// Explicación legible del descarte.
    #[must_use]
    pub fn describe(&self) -> String {
        match self {
            Self::InsufficientMemory {
                footprint_gb,
                available_gb,
            } => format!(
                "no cabe: {footprint_gb:.2} GB de pesos frente a {available_gb:.2} GB disponibles"
            ),
            Self::OverLatencyBudget {
                predicted_ms,
                budget_ms,
            } => format!(
                "excede latencia: {predicted_ms:.1} ms predichos frente a {budget_ms:.1} ms de presupuesto"
            ),
            Self::BelowAccuracyFloor { expected, minimum } => {
                format!("precisión insuficiente: {expected:.3} frente a {minimum:.3} exigido")
            }
            Self::NeedsAcceleration { demand, available } => format!(
                "exige aceleración: la cuantización pide {demand:.2} y el nodo ofrece {available:.2}"
            ),
        }
    }
}

/// Variante descartada junto con su motivo.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct Rejection {
    /// Identificador de la variante.
    pub variant_id: String,
    /// Motivo del descarte.
    pub reason: RejectReason,
}

impl Rejection {
    /// Explicación legible.
    #[must_use]
    pub fn describe(&self) -> String {
        format!("{}: {}", self.variant_id, self.reason.describe())
    }
}

/// Desglose de la puntuación de la variante elegida.
#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
pub struct ScoreBreakdown {
    /// Componente de precisión, ya normalizada.
    pub accuracy: f64,
    /// Componente de latencia, ya normalizada (mayor es mejor, o sea menor latencia).
    pub latency: f64,
    /// Componente de energía, ya normalizada.
    pub energy: f64,
    /// Puntuación total ponderada, en `[0, 1]`.
    pub total: f64,
}

/// Decisión del selector.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct Selection {
    /// Variante elegida.
    pub variant: ModelVariant,
    /// Tarea servida.
    pub task: String,
    /// Criterio aplicado.
    pub objective: Objective,
    /// Latencia predicha por petición, en ms.
    pub predicted_latency_ms: f64,
    /// Energía predicha por petición, en julios.
    pub predicted_energy_j: f64,
    /// Tiempo estimado de arranque en frío (lectura de pesos del disco), en ms.
    pub cold_start_ms: f64,
    /// Puntuación con su desglose.
    pub score: ScoreBreakdown,
    /// Variantes evaluadas.
    pub considered: usize,
    /// Variantes descartadas, con el motivo.
    pub rejected: Vec<Rejection>,
    /// Identificador del nodo para el que se decidió.
    pub node_id: String,
}

impl Selection {
    /// Resumen de una línea para logs.
    #[must_use]
    pub fn summary(&self) -> String {
        format!(
            "{} → {} ({}) · {:.1} ms predichos · precisión {:.3} · {:.2} de puntuación",
            self.node_id,
            self.variant.variant_id,
            self.variant.quantization.as_str(),
            self.predicted_latency_ms,
            self.variant.expected_accuracy,
            self.score.total
        )
    }
}

/// Error de selección.
#[derive(Debug, Clone, PartialEq, Eq, thiserror::Error)]
pub enum SelectionError {
    /// La tarea no existe en el catálogo.
    #[error("la tarea {task} no existe en el catálogo (disponibles: {available:?})")]
    UnknownTask {
        /// Tarea pedida.
        task: String,
        /// Tareas disponibles.
        available: Vec<String>,
    },
    /// Ninguna variante satisface las restricciones del nodo y de la tarea.
    #[error("ninguna variante sirve la tarea {task} en este nodo: {detail}")]
    NoVariantFits {
        /// Tarea pedida.
        task: String,
        /// Resumen legible de los descartes.
        detail: String,
    },
    /// El nodo no cumple el 30 % de uso máximo: no debe recibir trabajo.
    #[error("el nodo está demasiado cargado para recibir la tarea {task}")]
    NodeSaturated {
        /// Tarea pedida.
        task: String,
    },
}

/// Carga máxima de host que se tolera para asignar un modelo.
///
/// Es el criterio de la semana 4 del plan: la IA local no debe acaparar el nodo. Un nodo
/// por encima de este umbral se queda sin asignación y el trabajo va a otro.
pub const MAX_HOST_LOAD_FOR_ELIGIBILITY: f64 = 0.70;

/// Predice la latencia por petición de una variante en un nodo concreto.
///
/// # Cómo se escala la latencia del catálogo
///
/// El catálogo mide cada variante en un **dispositivo de referencia** (por defecto 40 GFLOPS
/// y 20 GB/s). Para otro nodo, la latencia se reescala por la **restricción dominante**:
///
/// ```text
///   ratio_cómputo  = gflops_efectivos / gflops_referencia
///   ratio_memoria  = bps_efectivos    / bps_referencia
///   speed          = min(ratio_cómputo, ratio_memoria)     ← el cuello de botella manda
///   latencia       = latencia_referencia / speed · (tokens/128) · (1 + contención)
/// ```
///
/// `gflops_efectivos` y `bps_efectivos` son las medidas del nodo multiplicadas por su
/// multiplicador de aceleración, que tiene dos factores declarados:
///
/// 1. la **ganancia por VRAM** (`accelerator_speedup`), que ordena dos GPU distintas entre
///    sí —de `1×` sin GPU a `~12×` con 24 GB, con saturación—;
/// 2. la **fracción de aceleración de la referencia** (`acceleration_ratio`), que ordena GPU
///    contra NPU contra CPU y vale `1.0` / `0.7` / `0.35`.
///
/// Están separados a propósito: el primero describe el hierro, el segundo es una política.
/// Sin el segundo, un nodo sin acelerador se comparaba contra la referencia —medida con
/// GPU— como si fueran la misma clase de máquina. Ver
/// `docs/adr/0001-acceleration-ratio.md`.
///
/// **Por qué no un roofline clásico**: los GFLOPS medidos aquí vienen de una multiplicación
/// de matrices escalar escrita a mano, sin SIMD ni BLAS. Un motor de inferencia real es uno
/// o dos órdenes de magnitud más rápido, así que un roofline sobre esa cifra predeciría
/// segundos donde hay milisegundos. Anclar el cálculo a la latencia medida en el catálogo y
/// escalarla por capacidades relativas evita ese error sin inventar una constante de
/// «aceleración del runtime».
///
/// Sigue siendo una **predicción**: sirve para ordenar candidatas, no para publicar como
/// benchmark. El nombre del campo lo dice.
#[must_use]
pub fn predict_latency_ms(
    variant: &ModelVariant,
    profile: &NodeCapabilityProfile,
    tokens: u32,
    reference: &ReferenceDevice,
) -> f64 {
    let ratio = profile.accelerator_speedup() * profile.acceleration_ratio();
    let effective_gflops = profile.cpu_gflops * ratio;
    let effective_bandwidth = profile.memory_bandwidth_gbps * ratio;
    let compute_ratio = effective_gflops / reference.cpu_gflops.max(1e-9);
    let bandwidth_ratio = effective_bandwidth / reference.bandwidth_gbps.max(1e-9);
    // El suelo de 0,05 evita que un nodo patológicamente lento produzca infinito.
    let speed = compute_ratio.min(bandwidth_ratio).max(0.05);
    let token_factor = f64::from(tokens.max(1)) / f64::from(DEFAULT_TOKENS);
    let load_factor = 1.0 + profile.current_load.clamp(0.0, 1.0);
    variant.reference_latency_ms / speed * token_factor * load_factor
}

/// Predice el tiempo de arranque en frío: leer los pesos desde el disco.
///
/// Es lo que cuesta el *lazy loading*: la primera petición paga la carga. Se publica aparte
/// de la latencia para que el orquestador pueda decidir si precarga o espera.
#[must_use]
pub fn predict_cold_start_ms(variant: &ModelVariant, profile: &NodeCapabilityProfile) -> f64 {
    let bandwidth_disk = if profile.disk_read_mbps > 0.0 {
        profile.disk_read_mbps
    } else {
        // Sin medida de disco se usa la penalización del tipo reportado.
        match profile.disk_type {
            StorageKind::Ssd => 2000.0,
            StorageKind::Hdd => 110.0,
            StorageKind::Unknown => 500.0,
        }
    };
    variant.resident_gb() * 1000.0 / bandwidth_disk * 1000.0
}

/// Predice la energía por petición, escalando por tokens.
#[must_use]
pub fn predict_energy_j(variant: &ModelVariant, tokens: u32) -> f64 {
    let scale = f64::from(tokens.max(1)) / f64::from(DEFAULT_TOKENS);
    variant.expected_energy_j * scale
}

/// Selecciona la variante óptima para un nodo y una tarea.
///
/// # Errors
///
/// * [`SelectionError::UnknownTask`] si la tarea no está en el catálogo.
/// * [`SelectionError::NoVariantFits`] si todas las variantes se descartan, con el detalle
///   de cada descarte para poder explicar por qué ese nodo no sirve esa tarea.
/// * [`SelectionError::NodeSaturated`] si el host está por encima de
///   [`MAX_HOST_LOAD_FOR_ELIGIBILITY`].
pub fn select_variant(
    profile: &NodeCapabilityProfile,
    task: &TaskSpec,
    zoo: &ModelZoo,
) -> Result<Selection, SelectionError> {
    select_variant_excluding(profile, task, zoo, &[])
}

/// Igual que [`select_variant`] pero descartando variantes por identificador.
///
/// Es lo que usa el guardián de recursos para **degradar**: selecciona la mejor variante
/// que no sea la actualmente activa.
///
/// # Errors
///
/// Ver [`select_variant`].
pub fn select_variant_excluding(
    profile: &NodeCapabilityProfile,
    task: &TaskSpec,
    zoo: &ModelZoo,
    excluded: &[&str],
) -> Result<Selection, SelectionError> {
    if profile.current_load > MAX_HOST_LOAD_FOR_ELIGIBILITY {
        return Err(SelectionError::NodeSaturated {
            task: task.task.clone(),
        });
    }

    let candidates = zoo.variants_for_task(&task.task);
    if candidates.is_empty() {
        return Err(SelectionError::UnknownTask {
            task: task.task.clone(),
            available: zoo.tasks(),
        });
    }

    let considered = candidates.len();
    let mut rejected: Vec<Rejection> = Vec::new();
    let mut viable: Vec<(&ModelVariant, f64, f64)> = Vec::new();
    let usable = profile.usable_memory_gb();
    let acceleration = profile.acceleration_ratio();

    for variant in candidates {
        if excluded.contains(&variant.variant_id.as_str()) {
            continue;
        }
        if !variant.fits_measured(profile) {
            rejected.push(Rejection {
                variant_id: variant.variant_id.clone(),
                reason: RejectReason::InsufficientMemory {
                    footprint_gb: variant.resident_gb(),
                    available_gb: usable,
                },
            });
            continue;
        }
        // El techo de cuantización se comprueba **después** de la memoria: que el modelo no
        // quepa es un hecho más básico que la clase del acelerador, y es el motivo que el
        // operador espera leer primero. Ver `docs/adr/0001-acceleration-ratio.md`.
        if !variant.quantization.is_admissible_with(acceleration) {
            rejected.push(Rejection {
                variant_id: variant.variant_id.clone(),
                reason: RejectReason::NeedsAcceleration {
                    demand: variant.quantization.acceleration_demand(),
                    available: acceleration,
                },
            });
            continue;
        }
        let latency = predict_latency_ms(variant, profile, task.tokens, &zoo.reference_device);
        if let Some(budget) = task.max_latency_ms
            && latency > budget
        {
            rejected.push(Rejection {
                variant_id: variant.variant_id.clone(),
                reason: RejectReason::OverLatencyBudget {
                    predicted_ms: latency,
                    budget_ms: budget,
                },
            });
            continue;
        }
        if let Some(floor) = task.min_accuracy
            && variant.expected_accuracy < floor
        {
            rejected.push(Rejection {
                variant_id: variant.variant_id.clone(),
                reason: RejectReason::BelowAccuracyFloor {
                    expected: variant.expected_accuracy,
                    minimum: floor,
                },
            });
            continue;
        }
        viable.push((variant, latency, predict_energy_j(variant, task.tokens)));
    }

    if viable.is_empty() {
        let detail = if rejected.is_empty() {
            "todas las variantes están excluidas por política".to_owned()
        } else {
            rejected
                .iter()
                .map(Rejection::describe)
                .collect::<Vec<String>>()
                .join("; ")
        };
        return Err(SelectionError::NoVariantFits {
            task: task.task.clone(),
            detail,
        });
    }

    let weights = task.objective.weights();
    let (best_index, score) = best_candidate(&viable, task.objective, weights);
    let (variant, latency, energy) = viable[best_index];
    Ok(Selection {
        variant: variant.clone(),
        task: task.task.clone(),
        objective: task.objective,
        predicted_latency_ms: latency,
        predicted_energy_j: energy,
        cold_start_ms: predict_cold_start_ms(variant, profile),
        score,
        considered,
        rejected,
        node_id: profile.node_id.clone(),
    })
}

/// Puntúa las candidatas y devuelve la mejor según el objetivo.
///
/// * `Accuracy`, `Latency` y `Energy` comparan una sola magnitud; las demás sólo desempatan.
/// * `Balanced` puntúa con los pesos del objetivo, pero **sólo dentro de la banda de
///   calidad**: las variantes que pierden más de [`MAX_ACCURACY_LOSS`] relativo quedan
///   fuera de la comparación.
fn best_candidate(
    viable: &[(&ModelVariant, f64, f64)],
    objective: Objective,
    weights: CriterionWeights,
) -> (usize, ScoreBreakdown) {
    let best_accuracy = viable
        .iter()
        .map(|(variant, _, _)| variant.expected_accuracy)
        .fold(f64::NEG_INFINITY, f64::max);
    let floor = best_accuracy * (1.0 - MAX_ACCURACY_LOSS);

    let eligible: Vec<usize> = match objective {
        Objective::Balanced => (0..viable.len())
            .filter(|index| viable[*index].0.expected_accuracy >= floor - 1e-12)
            .collect(),
        _ => (0..viable.len()).collect(),
    };

    let best_index = if objective == Objective::Balanced {
        balanced_choice(viable, &eligible, weights)
    } else {
        let mut best = eligible[0];
        for index in eligible.iter().copied().skip(1) {
            if preferred(viable, objective, index, best) {
                best = index;
            }
        }
        best
    };

    // El desglose se publica sobre todas las candidatas viables, para que el informe no
    // esconda las que quedaron fuera de la banda de calidad.
    let accuracies: Vec<f64> = viable
        .iter()
        .map(|(variant, _, _)| variant.expected_accuracy)
        .collect();
    let latencies: Vec<f64> = viable.iter().map(|(_, latency, _)| *latency).collect();
    let energies: Vec<f64> = viable.iter().map(|(_, _, energy)| *energy).collect();
    let accuracy = normalize_higher_better(accuracies[best_index], &accuracies);
    let latency = normalize_lower_better(latencies[best_index], &latencies);
    let energy = normalize_lower_better(energies[best_index], &energies);
    let breakdown = ScoreBreakdown {
        accuracy,
        latency,
        energy,
        total: weights.accuracy * accuracy + weights.latency * latency + weights.energy * energy,
    };
    (best_index, breakdown)
}

/// Elección del objetivo equilibrado: puntuación ponderada **dentro de la banda de calidad**.
///
/// Normalizar sólo dentro de la banda es lo que evita el colapso a la variante más barata:
/// si se normalizara contra todas, la más pequeña obtendría `1.0` en latencia y energía y
/// ganaría siempre.
fn balanced_choice(
    viable: &[(&ModelVariant, f64, f64)],
    eligible: &[usize],
    weights: CriterionWeights,
) -> usize {
    let accuracies: Vec<f64> = eligible
        .iter()
        .map(|index| viable[*index].0.expected_accuracy)
        .collect();
    let latencies: Vec<f64> = eligible.iter().map(|index| viable[*index].1).collect();
    let energies: Vec<f64> = eligible.iter().map(|index| viable[*index].2).collect();

    let mut best = eligible[0];
    let mut best_total = f64::NEG_INFINITY;
    for (position, index) in eligible.iter().copied().enumerate() {
        let total = weights.accuracy * normalize_higher_better(accuracies[position], &accuracies)
            + weights.latency * normalize_lower_better(latencies[position], &latencies)
            + weights.energy * normalize_lower_better(energies[position], &energies);
        // Desempate determinista por identificador: dos ejecuciones idénticas eligen lo mismo.
        let better = total > best_total + 1e-12
            || ((total - best_total).abs() <= 1e-12
                && viable[index].0.variant_id < viable[best].0.variant_id);
        if better {
            best = index;
            best_total = total;
        }
    }
    best
}

/// Decide si `candidate` debe ganar a `current` para el objetivo dado.
fn preferred(
    viable: &[(&ModelVariant, f64, f64)],
    objective: Objective,
    candidate: usize,
    current: usize,
) -> bool {
    let (variant_c, latency_c, energy_c) = viable[candidate];
    let (variant_r, latency_r, energy_r) = viable[current];
    let accuracy_c = variant_c.expected_accuracy;
    let accuracy_r = variant_r.expected_accuracy;
    match objective {
        Objective::Accuracy | Objective::Balanced => {
            let primary = accuracy_c.total_cmp(&accuracy_r);
            if !primary.is_eq() {
                return primary.is_gt();
            }
            // A igual precisión gana la menor latencia, luego la menor energía.
            let secondary = latency_c.total_cmp(&latency_r);
            if !secondary.is_eq() {
                return secondary.is_lt();
            }
            let tertiary = energy_c.total_cmp(&energy_r);
            if !tertiary.is_eq() {
                return tertiary.is_lt();
            }
            variant_c.variant_id < variant_r.variant_id
        }
        Objective::Latency => {
            let primary = latency_c.total_cmp(&latency_r);
            if !primary.is_eq() {
                return primary.is_lt();
            }
            let secondary = accuracy_c.total_cmp(&accuracy_r);
            if !secondary.is_eq() {
                return secondary.is_gt();
            }
            let tertiary = energy_c.total_cmp(&energy_r);
            if !tertiary.is_eq() {
                return tertiary.is_lt();
            }
            variant_c.variant_id < variant_r.variant_id
        }
        Objective::Energy => {
            let primary = energy_c.total_cmp(&energy_r);
            if !primary.is_eq() {
                return primary.is_lt();
            }
            let secondary = accuracy_c.total_cmp(&accuracy_r);
            if !secondary.is_eq() {
                return secondary.is_gt();
            }
            let tertiary = latency_c.total_cmp(&latency_r);
            if !tertiary.is_eq() {
                return tertiary.is_lt();
            }
            variant_c.variant_id < variant_r.variant_id
        }
    }
}

fn normalize_higher_better(value: f64, values: &[f64]) -> f64 {
    let minimum = values.iter().copied().fold(f64::INFINITY, f64::min);
    let maximum = values.iter().copied().fold(f64::NEG_INFINITY, f64::max);
    if (maximum - minimum).abs() < 1e-12 {
        return 1.0;
    }
    ((value - minimum) / (maximum - minimum)).clamp(0.0, 1.0)
}

fn normalize_lower_better(value: f64, values: &[f64]) -> f64 {
    let minimum = values.iter().copied().fold(f64::INFINITY, f64::min);
    let maximum = values.iter().copied().fold(f64::NEG_INFINITY, f64::max);
    if (maximum - minimum).abs() < 1e-12 {
        return 1.0;
    }
    (1.0 - (value - minimum) / (maximum - minimum)).clamp(0.0, 1.0)
}

/// Indica si un nodo es elegible para recibir trabajo.
#[must_use]
pub fn is_eligible(profile: &NodeCapabilityProfile) -> bool {
    profile.current_load <= MAX_HOST_LOAD_FOR_ELIGIBILITY
}

/// Cadena de degradación: variantes más ligeras que la activa, de mayor a menor.
///
/// Es lo que consulta el guardián de recursos cuando el host se satura: la primera de la
/// lista es la que menos capacidad pide.
#[must_use]
pub fn lighter_variants(active: &ModelVariant, task: &str, zoo: &ModelZoo) -> Vec<ModelVariant> {
    let mut lighter: Vec<ModelVariant> = zoo
        .variants_for_task(task)
        .into_iter()
        .filter(|variant| {
            variant.variant_id != active.variant_id
                && variant.resident_gb() < active.resident_gb() - 1e-9
        })
        .cloned()
        .collect();
    lighter.sort_by(|left, right| {
        left.resident_gb()
            .total_cmp(&right.resident_gb())
            .then_with(|| left.variant_id.cmp(&right.variant_id))
    });
    lighter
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
    use mesh_profiler::NodeCapabilityProfile;
    use std::collections::BTreeMap;

    fn profile(node_id: &str, vram: f64, ram: f64, avail: f64) -> NodeCapabilityProfile {
        NodeCapabilityProfile {
            node_id: node_id.to_owned(),
            cpu_cores: 8,
            cpu_ghz: 3.0,
            cpu_gflops: 60.0,
            ram_gb: ram,
            ram_available_gb: avail,
            memory_bandwidth_gbps: 25.0,
            gpu_vram_gb: vram,
            gpu_name: if vram > 0.0 {
                Some("test-gpu".to_owned())
            } else {
                None
            },
            npu_tops: 0.0,
            disk_type: StorageKind::Ssd,
            disk_read_mbps: 2000.0,
            network_latency_ms: 0.3,
            current_load: 0.0,
            sources: BTreeMap::new(),
            profiled_unix_ms: 1,
        }
    }

    fn workstation() -> NodeCapabilityProfile {
        profile("geekom", 24.0, 64.0, 48.0)
    }

    fn laptop() -> NodeCapabilityProfile {
        profile("t14", 6.0, 16.0, 9.0)
    }

    fn old_node() -> NodeCapabilityProfile {
        let mut node = profile("viejo", 0.0, 4.0, 1.2);
        // Un portátil de 2012: poca CPU y poca memoria. Si se le dan cifras modernas, el
        // modelo de latencia le atribuye un rendimiento que no tiene.
        node.cpu_gflops = 6.0;
        node.memory_bandwidth_gbps = 7.0;
        node.disk_read_mbps = 110.0;
        node.disk_type = StorageKind::Hdd;
        node
    }

    fn zoo() -> ModelZoo {
        ModelZoo::hecate_reference()
    }

    #[test]
    fn each_node_gets_a_different_variant() {
        // El corazón del rediseño: el mismo catálogo, tres respuestas distintas y cada una
        // cabe donde se le asigna.
        let task = TaskSpec::new("chat");
        let big = select_variant(&workstation(), &task, &zoo()).expect("selecciona");
        let mid = select_variant(&laptop(), &task, &zoo()).expect("selecciona");
        let small = select_variant(&old_node(), &task, &zoo()).expect("selecciona");

        assert!(big.variant.fits_measured(&workstation()));
        assert!(mid.variant.fits_measured(&laptop()));
        assert!(small.variant.fits_measured(&old_node()));

        // El nodo modesto recibe una variante más agresiva que el potente.
        assert!(big.variant.resident_gb() > mid.variant.resident_gb());
        assert!(mid.variant.resident_gb() > small.variant.resident_gb());
        assert_eq!(small.variant.variant_id, "ncm-chat-ternary");

        let identifiers: std::collections::BTreeSet<&str> = [
            big.variant.variant_id.as_str(),
            mid.variant.variant_id.as_str(),
            small.variant.variant_id.as_str(),
        ]
        .into_iter()
        .collect();
        assert_eq!(identifiers.len(), 3, "los tres nodos deben diferir");
    }

    #[test]
    fn old_node_fits_in_eight_gigabytes() {
        // Criterio de aceptación de la semana 2: el nodo antiguo recibe una variante que
        // cabe en su memoria real.
        let selection = select_variant(&old_node(), &TaskSpec::new("chat"), &zoo()).expect("elige");
        assert!(selection.variant.resident_gb() <= old_node().usable_memory_gb());
        assert!(selection.variant.resident_gb() < 1.0);
        assert_eq!(
            selection.variant.quantization,
            crate::model_zoo::Quantization::Ternary
        );
    }

    #[test]
    fn latency_objective_prefers_the_fastest_variant() {
        let task = TaskSpec::new("chat").with_objective(Objective::Latency);
        let selection = select_variant(&workstation(), &task, &zoo()).expect("elige");
        assert_eq!(selection.variant.variant_id, "ncm-chat-ternary");
        assert_eq!(selection.score.latency, 1.0);
    }

    #[test]
    fn accuracy_objective_prefers_the_most_accurate_variant() {
        let task = TaskSpec::new("chat").with_objective(Objective::Accuracy);
        let selection = select_variant(&workstation(), &task, &zoo()).expect("elige");
        assert_eq!(selection.variant.variant_id, "ncm-chat-fp16");
        assert_eq!(selection.score.accuracy, 1.0);
    }

    #[test]
    fn energy_objective_prefers_the_thriftiest_variant() {
        let task = TaskSpec::new("chat").with_objective(Objective::Energy);
        let selection = select_variant(&workstation(), &task, &zoo()).expect("elige");
        assert_eq!(selection.variant.variant_id, "ncm-chat-ternary");
        assert_eq!(selection.score.energy, 1.0);
    }

    #[test]
    fn latency_budget_is_a_hard_constraint() {
        // El nodo viejo no puede cumplir 10 ms ni con la variante más ligera: se queda sin
        // variante y lo explica.
        let task = TaskSpec::new("chat").with_latency_budget(10.0);
        match select_variant(&old_node(), &task, &zoo()) {
            Err(SelectionError::NoVariantFits { detail, .. }) => {
                assert!(detail.contains("ncm-chat-ternary"), "{detail}");
                assert!(detail.contains("excede latencia"), "{detail}");
            }
            other => panic!("se esperaba NoVariantFits, llegó {other:?}"),
        }
        // La workstation cumple ese presupuesto, pero descartando la variante fp16.
        let selection = select_variant(&workstation(), &task, &zoo()).expect("elige");
        assert!(selection.predicted_latency_ms <= 10.0);
        assert!(
            selection
                .rejected
                .iter()
                .any(|rejection| rejection.variant_id == "ncm-chat-fp16")
        );
    }

    #[test]
    fn accuracy_floor_is_a_hard_constraint() {
        let task = TaskSpec::new("chat").with_min_accuracy(0.90);
        let selection = select_variant(&workstation(), &task, &zoo()).expect("elige");
        assert!(selection.variant.expected_accuracy >= 0.90);
        // El nodo viejo sólo puede con la ternaria (0.798): no cumple el 0.90.
        assert!(select_variant(&old_node(), &task, &zoo()).is_err());
    }

    #[test]
    fn rejections_explain_every_discard() {
        let selection = select_variant(&laptop(), &TaskSpec::new("chat"), &zoo()).expect("elige");
        assert_eq!(selection.considered, 4);
        assert_eq!(selection.rejected.len(), 1);
        let rejection = &selection.rejected[0];
        assert_eq!(rejection.variant_id, "ncm-chat-fp16");
        assert!(matches!(
            rejection.reason,
            RejectReason::InsufficientMemory { .. }
        ));
        assert!(rejection.describe().contains("no cabe"));
    }

    #[test]
    fn unknown_task_lists_the_available_ones() {
        match select_variant(&workstation(), &TaskSpec::new("musica"), &zoo()) {
            Err(SelectionError::UnknownTask { task, available }) => {
                assert_eq!(task, "musica");
                assert!(available.contains(&"chat".to_owned()));
                assert!(available.contains(&"embedding".to_owned()));
            }
            other => panic!("se esperaba UnknownTask, llegó {other:?}"),
        }
    }

    #[test]
    fn saturated_node_is_not_eligible() {
        let mut busy = workstation();
        busy.current_load = 0.8;
        assert!(!is_eligible(&busy));
        match select_variant(&busy, &TaskSpec::new("chat"), &zoo()) {
            Err(SelectionError::NodeSaturated { task }) => assert_eq!(task, "chat"),
            other => panic!("se esperaba NodeSaturated, llegó {other:?}"),
        }
        // Justo en el umbral sigue siendo elegible.
        let mut borderline = workstation();
        borderline.current_load = MAX_HOST_LOAD_FOR_ELIGIBILITY;
        assert!(is_eligible(&borderline));
        assert!(select_variant(&borderline, &TaskSpec::new("chat"), &zoo()).is_ok());
    }

    #[test]
    fn saturating_behavior_comes_from_node_saturation_not_from_missing_variants() {
        let mut busy = laptop();
        busy.current_load = 0.9;
        match select_variant(&busy, &TaskSpec::new("chat"), &zoo()) {
            Err(SelectionError::NodeSaturated { .. }) => {}
            other => panic!("se esperaba NodeSaturated, llegó {other:?}"),
        }
    }

    #[test]
    fn exclusion_gives_the_downgrade_target() {
        let profile = workstation();
        let task = TaskSpec::new("chat");
        let first = select_variant(&profile, &task, &zoo()).expect("elige");
        let second = select_variant_excluding(
            &profile,
            &task,
            &zoo(),
            &[first.variant.variant_id.as_str()],
        )
        .expect("elige alternativas");
        assert_ne!(first.variant.variant_id, second.variant.variant_id);
        assert!(second.variant.resident_gb() < first.variant.resident_gb());
    }

    #[test]
    fn excluding_everything_reports_no_variant() {
        let zoo = zoo();
        let all: Vec<&str> = zoo
            .variants_for_task("chat")
            .iter()
            .map(|variant| variant.variant_id.as_str())
            .collect();
        assert!(matches!(
            select_variant_excluding(&workstation(), &TaskSpec::new("chat"), &zoo, &all),
            Err(SelectionError::NoVariantFits { .. })
        ));
    }

    #[test]
    fn latency_prediction_is_monotonic_in_tokens() {
        let variant = zoo().by_id("ncm-chat-int8").expect("existe").clone();
        let profile = laptop();
        let short = predict_latency_ms(&variant, &profile, 16, &ReferenceDevice::default());
        let long = predict_latency_ms(&variant, &profile, 512, &ReferenceDevice::default());
        assert!(long > short, "{long} debería superar a {short}");
    }

    #[test]
    fn latency_prediction_penalises_a_busy_host() {
        let variant = zoo().by_id("ncm-chat-int8").expect("existe").clone();
        let idle = laptop();
        let mut busy = laptop();
        busy.current_load = 0.5;
        let idle_ms = predict_latency_ms(&variant, &idle, 128, &ReferenceDevice::default());
        let busy_ms = predict_latency_ms(&variant, &busy, 128, &ReferenceDevice::default());
        assert!(busy_ms > idle_ms);
        assert!((busy_ms / idle_ms - 1.5).abs() < 1e-6);
    }

    #[test]
    fn acceleration_lowers_the_prediction() {
        let variant = zoo().by_id("ncm-chat-fp16").expect("existe").clone();
        let with_gpu = workstation();
        let without_gpu = profile("cpu", 0.0, 64.0, 48.0);
        let gpu_ms = predict_latency_ms(&variant, &with_gpu, 128, &ReferenceDevice::default());
        let cpu_ms = predict_latency_ms(&variant, &without_gpu, 128, &ReferenceDevice::default());
        assert!(gpu_ms < cpu_ms, "GPU {gpu_ms} debería batir a CPU {cpu_ms}");
    }

    #[test]
    fn cold_start_reflects_the_disk() {
        let variant = zoo().by_id("ncm-chat-fp16").expect("existe").clone();
        let mut ssd = workstation();
        ssd.disk_read_mbps = 3000.0;
        let mut hdd = workstation();
        hdd.disk_read_mbps = 110.0;
        assert!(
            predict_cold_start_ms(&variant, &hdd) > predict_cold_start_ms(&variant, &ssd),
            "un disco mecánico debe tardar más en cargar los pesos"
        );
    }

    #[test]
    fn energy_scales_with_tokens() {
        let variant = zoo().by_id("ncm-chat-int8").expect("existe").clone();
        assert!(predict_energy_j(&variant, 256) > predict_energy_j(&variant, 128));
        assert!(
            (predict_energy_j(&variant, DEFAULT_TOKENS) - variant.expected_energy_j).abs() < 1e-9
        );
    }

    #[test]
    fn lighter_variants_form_a_downgrade_chain() {
        let zoo = zoo();
        let active = zoo.by_id("ncm-chat-fp16").expect("existe").clone();
        let chain = lighter_variants(&active, "chat", &zoo);
        assert_eq!(chain.len(), 3);
        assert_eq!(chain[0].variant_id, "ncm-chat-ternary");
        for window in chain.windows(2) {
            assert!(window[0].resident_gb() <= window[1].resident_gb());
        }
        // La más ligera no tiene nada por debajo.
        let lightest = chain[0].clone();
        assert_eq!(lighter_variants(&lightest, "chat", &zoo).len(), 0);
    }

    #[test]
    fn selection_is_deterministic_and_serializable() {
        let profile = laptop();
        let task = TaskSpec::new("chat");
        let first = select_variant(&profile, &task, &zoo()).expect("elige");
        let second = select_variant(&profile, &task, &zoo()).expect("elige");
        assert_eq!(first, second);
        let json = serde_json::to_string(&first).expect("serializa");
        assert!(json.contains(&first.variant.variant_id));
        assert!(json.contains("predicted_latency_ms"));
        assert!(first.summary().contains("t14"));
    }

    #[test]
    fn task_spec_validation() {
        assert!(TaskSpec::new("chat").validate().is_ok());
        assert!(TaskSpec::new("  ").validate().is_err());
        assert!(
            TaskSpec::new("chat")
                .with_latency_budget(0.0)
                .validate()
                .is_err()
        );
        assert!(
            TaskSpec::new("chat")
                .with_min_accuracy(2.0)
                .validate()
                .is_err()
        );
        assert_eq!(TaskSpec::new("chat").with_tokens(0).tokens, 1);
    }

    #[test]
    fn objective_weights_sum_to_one() {
        for objective in [
            Objective::Balanced,
            Objective::Latency,
            Objective::Accuracy,
            Objective::Energy,
        ] {
            let weights = objective.weights();
            assert!((weights.total() - 1.0).abs() < 1e-9, "{objective:?}");
            assert_ne!(objective.as_str().len(), 0);
        }
    }

    #[test]
    fn scores_stay_in_the_unit_interval() {
        let selection =
            select_variant(&workstation(), &TaskSpec::new("chat"), &zoo()).expect("elige");
        assert!((0.0..=1.0).contains(&selection.score.total));
        assert!((0.0..=1.0).contains(&selection.score.accuracy));
        assert!((0.0..=1.0).contains(&selection.score.latency));
        assert!((0.0..=1.0).contains(&selection.score.energy));
    }

    #[test]
    fn embedding_task_works_on_a_cpu_node() {
        let task = TaskSpec::new("embedding").with_objective(Objective::Energy);
        let selection = select_variant(&old_node(), &task, &zoo()).expect("elige");
        // Ambas variantes de embedding caben sin GPU; gana la int4 por energía.
        assert_eq!(selection.variant.variant_id, "ncm-embed-int4");
        assert!(selection.variant.fits_measured(&old_node()));
    }
}
