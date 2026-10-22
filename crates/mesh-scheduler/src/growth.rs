//! Protocolo de crecimiento: qué hacer con un nodo que se acaba de unir.
//!
//! Cuando aparece hardware nuevo, el enjambre no se reinicia: decide **cómo** usarlo.
//! La decisión se inspira en **FSENNL**, que combina una puntuación de extensión del
//! dispositivo con la información de los parámetros para decidir cuándo y dónde
//! expandir. Aquí solo entra la parte observable desde el plano de control (hardware y
//! topología); la parte de parámetros corresponde a la telomerasa.
//!
//! Las tres salidas corresponden a los tres paradigmas que el enjambre sabe explotar:
//!
//! * [`GrowthAction::Replicate`] — el nodo entra como copia de un fragmento. Es la vía
//!   barata: aumenta la redundancia y el throughput sin cambiar el modelo.
//! * [`GrowthAction::ExtendDepth`] — el nodo alarga el modelo con capas nuevas, al
//!   estilo de *Growing Transformers*: composición modular sobre un sustrato congelado.
//! * [`GrowthAction::AddExpert`] — el nodo entra como experto de una *Composition of
//!   Experts*: aporta su propia IA local en lugar de más capas del mismo modelo.

use serde::{Deserialize, Serialize};

use crate::{
    error::ShardingError,
    plan::LayerRange,
    profile::{ExtensionWeights, NodeProfile},
    swarm::{Pipeline, SwarmPlan},
};

/// Réplicas por capa que el enjambre considera sanas por defecto.
///
/// Con dos copias de cada capa, la caída de un nodo siempre tiene sustituto y el
/// enrutador puede repartir carga entre dos pipelines.
pub const DEFAULT_TARGET_REPLICAS: f64 = 2.0;

/// Qué hacer con el nodo recién llegado.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(tag = "action", rename_all = "snake_case")]
pub enum GrowthAction {
    /// Entra como réplica: se replica un tramo en el nodo nuevo.
    Replicate {
        /// Pipeline que se toma como referencia para la réplica.
        pipeline_id: String,
        /// Capas que el nodo debe alojar. Si abarca todo el modelo, el nodo puede
        /// hospedar una copia completa; si no, replica un tramo concreto.
        layers: Vec<LayerRange>,
        /// Motivo legible de la decisión.
        reason: String,
    },
    /// Añade capas nuevas al final del pipeline: el modelo crece en profundidad.
    ExtendDepth {
        /// Pipeline que se alarga.
        pipeline_id: String,
        /// Capas nuevas que el nodo aporta, inmediatamente después de `model_layers`.
        new_layers: u32,
        /// Motivo legible de la decisión.
        reason: String,
    },
    /// Entra como experto independiente dentro del enjambre.
    AddExpert {
        /// Identificador del experto nuevo.
        expert_id: String,
        /// Modelo local que ejecutará.
        model_id: String,
        /// Motivo legible de la decisión.
        reason: String,
    },
}

impl GrowthAction {
    /// Nombre corto de la acción, para telemetría y serialización laxa.
    #[must_use]
    pub const fn kind(&self) -> &'static str {
        match self {
            Self::Replicate { .. } => "replicate",
            Self::ExtendDepth { .. } => "extend_depth",
            Self::AddExpert { .. } => "add_expert",
        }
    }

    /// Explicación legible de la decisión.
    #[must_use]
    pub fn reason(&self) -> &str {
        match self {
            Self::Replicate { reason, .. }
            | Self::ExtendDepth { reason, .. }
            | Self::AddExpert { reason, .. } => reason,
        }
    }

    /// Pipeline de referencia de la acción, si aplica.
    #[must_use]
    pub fn pipeline_id(&self) -> Option<&str> {
        match self {
            Self::Replicate { pipeline_id, .. } | Self::ExtendDepth { pipeline_id, .. } => {
                Some(pipeline_id)
            }
            Self::AddExpert { .. } => None,
        }
    }
}

/// Decide cómo integrar `new_node` en el enjambre descrito por `current_plan`.
///
/// La decisión es una cascada explícita, en este orden:
///
/// 1. **Faltan pipelines** — si el plan se quedó corto respecto a lo pedido
///    (`saturated`), el nodo se usa para completar uno de los que faltan. Es la
///    ganancia más directa: una copia entera más del modelo.
/// 2. **Faltan réplicas** — si la media de réplicas por capa no llega a
///    [`DEFAULT_TARGET_REPLICAS`], el nodo entra como réplica. Sin esa redundancia el
///    failover no tiene a quién recurrir.
/// 3. **Aporta inteligencia** — si el nodo tiene telomerasa y modelos locales y además
///    supera el umbral de extensión, entra como **experto**: su valor no es más
///    cómputo del mismo modelo, sino conocimiento distinto.
/// 4. **Puede alargar** — si supera el umbral de extensión, aporta capas nuevas y el
///    modelo crece en profundidad.
/// 5. **Nodo débil** — si no llega al umbral, lo único útil que puede hacer es
///    replicar. Un nodo lento sumando réplicas sigue siendo mejor que un nodo ocioso.
///
/// # Errors
/// Propaga los errores de validación del perfil y de los pesos.
pub fn growth_decision(
    new_node: &NodeProfile,
    current_plan: &SwarmPlan,
) -> Result<GrowthAction, ShardingError> {
    growth_decision_with(
        new_node,
        current_plan,
        ExtensionWeights::default(),
        DEFAULT_TARGET_REPLICAS,
    )
}

/// Como [`growth_decision`], con pesos y objetivo de réplicas configurables.
///
/// # Errors
/// Propaga los errores de validación del perfil y de los pesos.
pub fn growth_decision_with(
    new_node: &NodeProfile,
    current_plan: &SwarmPlan,
    weights: ExtensionWeights,
    target_replicas: f64,
) -> Result<GrowthAction, ShardingError> {
    let node = new_node.node_id.as_str();
    let score = new_node.extension_score(weights)?;
    if !target_replicas.is_finite() || target_replicas < 1.0 {
        return Err(ShardingError::InvalidWeights(
            "target_replicas debe ser finito y >= 1".to_owned(),
        ));
    }
    let reference = current_plan
        .pipelines
        .first()
        .ok_or(ShardingError::NoPipelines)?;

    // 1. Falta capacidad para los pipelines pedidos.
    if current_plan.saturated {
        return Ok(GrowthAction::Replicate {
            pipeline_id: reference.pipeline_id.clone(),
            layers: reference.stages.iter().map(|stage| stage.layers).collect(),
            reason: format!(
                "el plan se saturó en {} de {} pipelines; {node} desbloquea una copia más",
                current_plan.pipeline_count(),
                current_plan.requested_pipelines
            ),
        });
    }

    // 2. Faltan réplicas para que el failover tenga sustituto.
    let mean_replicas = current_plan.mean_replicas();
    if mean_replicas + f64::EPSILON < target_replicas {
        return Ok(GrowthAction::Replicate {
            pipeline_id: reference.pipeline_id.clone(),
            layers: reference.stages.iter().map(|stage| stage.layers).collect(),
            reason: format!(
                "replicas medias {mean_replicas:.2} < objetivo {target_replicas:.2}; \
                 {node} reduce el riesgo de failover"
            ),
        });
    }

    // 3. El nodo aporta conocimiento propio: experto.
    if new_node.has_local_intelligence() && score >= weights.extend_threshold {
        let local_model = new_node
            .local_models
            .first()
            .cloned()
            .unwrap_or_else(|| current_plan.model_id.clone());
        return Ok(GrowthAction::AddExpert {
            expert_id: format!("{}@{}", local_model, new_node.node_id),
            model_id: local_model,
            reason: format!(
                "{node} tiene IA local con telomerasa y puntuación {score:.2} >= {:.2}; \
                 entra como experto en lugar de repetir el modelo base",
                weights.extend_threshold
            ),
        });
    }

    // 4. Capacidad suficiente para alargar el modelo.
    if score >= weights.extend_threshold {
        let new_layers = layers_for(new_node, weights, current_plan);
        return Ok(GrowthAction::ExtendDepth {
            pipeline_id: reference.pipeline_id.clone(),
            new_layers,
            reason: format!(
                "puntuación {score:.2} >= {:.2}; {node} extiende el modelo {new_layers} capas",
                weights.extend_threshold
            ),
        });
    }

    // 5. Nodo débil: solo puede sumar redundancia.
    Ok(GrowthAction::Replicate {
        pipeline_id: reference.pipeline_id.clone(),
        layers: reference.stages.iter().map(|stage| stage.layers).collect(),
        reason: format!(
            "puntuación {score:.2} < {:.2}: {node} no sostiene un tramo nuevo, \
             pero sí una réplica",
            weights.extend_threshold
        ),
    })
}

/// Capas nuevas que aporta un nodo, proporcionales a su VRAM.
///
/// Se usa `layers_per_vram_gb` (una capa por GB por defecto) y se acota a la mitad del
/// modelo: crecer más que eso de golpe convertiría la expansión en una migración y el
/// sustrato dejaría de estar congelado.
fn layers_for(new_node: &NodeProfile, weights: ExtensionWeights, plan: &SwarmPlan) -> u32 {
    #[allow(clippy::cast_possible_truncation, clippy::cast_sign_loss)]
    let raw = (new_node.vram_gb * weights.layers_per_vram_gb).floor() as u32;
    let cap = (plan.model_layers / 2).max(1);
    raw.clamp(1, cap)
}

/// Aplica una acción de crecimiento al plan, devolviendo el plan y la topología nuevos.
///
/// Es una función pura: no muta nada ni habla con la red. El orquestador es quien
/// despliega el resultado.
///
/// # Errors
/// Devuelve [`ShardingError::Unassignable`] si la acción no encaja con el plan (por
/// ejemplo, extender un pipeline que no existe) y propaga los errores del recálculo.
pub fn apply_growth(
    plan: &SwarmPlan,
    nodes: &[NodeProfile],
    new_node: &NodeProfile,
    action: &GrowthAction,
) -> Result<SwarmPlan, ShardingError> {
    let mut updated: Vec<NodeProfile> = nodes.to_vec();
    if !updated.iter().any(|node| node.node_id == new_node.node_id) {
        updated.push(new_node.clone());
    }

    match action {
        GrowthAction::Replicate { .. } => {
            let target = plan.requested_pipelines.max(plan.pipeline_count() + 1);
            crate::swarm::plan_swarm_named(&updated, plan.model_layers, target, &plan.model_id)
        }
        GrowthAction::ExtendDepth { new_layers, .. } => {
            let layers = plan.model_layers.checked_add(*new_layers).ok_or_else(|| {
                ShardingError::Unassignable("desbordamiento al extender la profundidad".to_owned())
            })?;
            crate::swarm::plan_swarm_named(
                &updated,
                layers,
                plan.requested_pipelines,
                &plan.model_id,
            )
        }
        GrowthAction::AddExpert { model_id, .. } => {
            // Un experto es otro modelo: se planifica aparte y se **fusiona** con el
            // plan base, porque los pipelines base deben seguir vivos. Devolver solo el
            // plan del experto borraría el enjambre que ya estaba sirviendo.
            let mut expert_nodes = vec![new_node.clone()];
            expert_nodes.extend(
                nodes
                    .iter()
                    .filter(|node| node.local_models.iter().any(|model| model == model_id))
                    .cloned(),
            );
            let expert =
                crate::swarm::plan_swarm_named(&expert_nodes, plan.model_layers, 1, model_id)?;
            merge_expert(plan, &expert)
        }
    }
}

/// Fusiona el plan de un experto con el plan base, dejando ambos pipelines vivos.
///
/// # Errors
/// Devuelve [`ShardingError::NoPipelines`] si alguno de los planes no tiene pipelines.
pub fn merge_expert(base: &SwarmPlan, expert: &SwarmPlan) -> Result<SwarmPlan, ShardingError> {
    if base.pipelines.is_empty() || expert.pipelines.is_empty() {
        return Err(ShardingError::NoPipelines);
    }
    let mut merged = base.clone();
    let offset = u32::try_from(merged.pipelines.len()).unwrap_or(0);
    for (index, pipeline) in expert.pipelines.iter().enumerate() {
        #[allow(clippy::cast_possible_truncation)]
        let replica = offset + index as u32;
        let mut cloned = pipeline.clone();
        cloned.replica = replica;
        cloned.pipeline_id = format!("{}#{replica}", cloned.model_id);
        // El modelo del experto puede declarar menos capas que el base; se proyectan
        // sobre la ventana del base para que el enrutador compare costes homogéneos.
        for stage in &mut cloned.stages {
            stage.layers = LayerRange::new(
                stage.layers.first.min(base.model_layers.saturating_sub(1)),
                stage.layers.last.min(base.model_layers.saturating_sub(1)),
            )?;
        }
        merged.pipelines.push(cloned);
    }
    for (layer, holders) in &expert.redundancy_map {
        if *layer >= base.model_layers {
            continue;
        }
        let entry = merged.redundancy_map.entry(*layer).or_default();
        for holder in holders {
            if !entry.iter().any(|existing| existing == holder) {
                entry.push(holder.clone());
            }
        }
    }
    for (node_id, ranges) in &expert.deployments {
        let entry = merged.deployments.entry(node_id.clone()).or_default();
        for range in ranges {
            entry.push(*range);
        }
    }
    for ranges in merged.deployments.values_mut() {
        *ranges = crate::plan::merge_ranges(ranges)?;
    }
    for (node_id, score) in &expert.scores {
        merged
            .scores
            .entry(node_id.clone())
            .or_insert_with(|| *score);
    }
    merged.validate()?;
    Ok(merged)
}

/// Identificador de pipeline de referencia del plan, si hay alguno.
#[must_use]
pub fn reference_pipeline(plan: &SwarmPlan) -> Option<&Pipeline> {
    plan.pipelines.first()
}

#[cfg(test)]
mod tests {
    #![allow(clippy::unwrap_used, clippy::expect_used, clippy::float_cmp)]

    use super::*;
    use crate::swarm::{plan_swarm, plan_swarm_named};

    fn swarm() -> Vec<NodeProfile> {
        vec![
            NodeProfile::new("gpu", 6.0, 32.0).with_latency_ms(2.0),
            NodeProfile::new("mini", 0.0, 16.0)
                .with_npu(8.0)
                .with_latency_ms(4.0),
            NodeProfile::new("laptop", 2.0, 16.0)
                .with_npu(2.0)
                .with_latency_ms(8.0),
        ]
    }

    #[test]
    fn weak_node_becomes_a_replica() {
        let plan = plan_swarm(&swarm(), 24, 2).expect("plan");
        let weak = NodeProfile::new("slow", 0.0, 2.0).with_latency_ms(80.0);
        let action = growth_decision(&weak, &plan).expect("decisión");
        assert_eq!(action.kind(), "replicate");
        assert!(action.reason().contains("réplica"));
    }

    #[test]
    fn missing_pipelines_take_priority() {
        let plan = plan_swarm(&swarm(), 12, 8).expect("plan");
        assert!(plan.saturated);
        let strong = NodeProfile::new("beast", 24.0, 64.0).with_npu(16.0);
        let action = growth_decision(&strong, &plan).expect("decisión");
        assert_eq!(action.kind(), "replicate");
        assert!(action.reason().contains("saturó"));
    }

    #[test]
    fn strong_node_with_telomerase_becomes_expert() {
        let plan = plan_swarm(&swarm(), 12, 3).expect("plan");
        // 3 pipelines sobre 3 nodos => 3 réplicas por capa, no falta redundancia.
        assert!(plan.mean_replicas() >= DEFAULT_TARGET_REPLICAS);
        let expert = NodeProfile::new("seer", 12.0, 32.0)
            .with_npu(10.0)
            .with_latency_ms(3.0)
            .with_telomerase(true)
            .with_local_model("ncm-vision");
        let action = growth_decision(&expert, &plan).expect("decisión");
        assert_eq!(action.kind(), "add_expert");
        match action {
            GrowthAction::AddExpert {
                expert_id,
                model_id,
                ..
            } => {
                assert_eq!(model_id, "ncm-vision");
                assert_eq!(expert_id, "ncm-vision@seer");
            }
            other => panic!("se esperaba AddExpert, llegó {other:?}"),
        }
    }

    #[test]
    fn strong_node_without_telomerase_extends_depth() {
        let plan = plan_swarm(&swarm(), 12, 3).expect("plan");
        let strong = NodeProfile::new("beast", 20.0, 64.0).with_npu(12.0);
        let action = growth_decision(&strong, &plan).expect("decisión");
        assert_eq!(action.kind(), "extend_depth");
        match action {
            GrowthAction::ExtendDepth { new_layers, .. } => {
                assert!(new_layers >= 1);
                assert!(new_layers <= plan.model_layers / 2);
            }
            other => panic!("se esperaba ExtendDepth, llegó {other:?}"),
        }
    }

    #[test]
    fn telomerase_without_local_model_is_not_an_expert() {
        let plan = plan_swarm(&swarm(), 12, 3).expect("plan");
        let node = NodeProfile::new("t", 20.0, 64.0)
            .with_npu(12.0)
            .with_telomerase(true);
        let action = growth_decision(&node, &plan).expect("decisión");
        assert_eq!(action.kind(), "extend_depth");
    }

    #[test]
    fn thresholds_are_configurable() {
        let plan = plan_swarm(&swarm(), 12, 3).expect("plan");
        let node = NodeProfile::new("mid", 5.0, 16.0);
        let strict = ExtensionWeights {
            extend_threshold: 100.0,
            ..ExtensionWeights::default()
        };
        let action =
            growth_decision_with(&node, &plan, strict, DEFAULT_TARGET_REPLICAS).expect("decisión");
        assert_eq!(action.kind(), "replicate");

        let lax = ExtensionWeights {
            extend_threshold: 0.1,
            ..ExtensionWeights::default()
        };
        let action =
            growth_decision_with(&node, &plan, lax, DEFAULT_TARGET_REPLICAS).expect("decisión");
        assert_eq!(action.kind(), "extend_depth");
    }

    #[test]
    fn invalid_target_replicas_is_rejected() {
        let plan = plan_swarm(&swarm(), 12, 1).expect("plan");
        let node = NodeProfile::new("n", 4.0, 16.0);
        assert!(growth_decision_with(&node, &plan, ExtensionWeights::default(), 0.5).is_err());
    }

    #[test]
    fn apply_replicate_adds_a_pipeline() {
        let nodes = swarm();
        let plan = plan_swarm(&nodes, 12, 2).expect("plan");
        let new_node = NodeProfile::new("spare", 4.0, 16.0).with_npu(4.0);
        let action = GrowthAction::Replicate {
            pipeline_id: plan.pipelines[0].pipeline_id.clone(),
            layers: Vec::new(),
            reason: "test".to_owned(),
        };
        let grown = apply_growth(&plan, &nodes, &new_node, &action).expect("crecimiento");
        assert_eq!(grown.pipeline_count(), 3);
        assert!(grown.node_ids().contains(&"spare"));
        grown.validate().expect("válido");
    }

    #[test]
    fn apply_extend_depth_adds_layers() {
        let nodes = swarm();
        let plan = plan_swarm(&nodes, 12, 1).expect("plan");
        let new_node = NodeProfile::new("deep", 8.0, 32.0);
        let action = GrowthAction::ExtendDepth {
            pipeline_id: plan.pipelines[0].pipeline_id.clone(),
            new_layers: 6,
            reason: "test".to_owned(),
        };
        let grown = apply_growth(&plan, &nodes, &new_node, &action).expect("crecimiento");
        assert_eq!(grown.model_layers, 18);
        grown.validate().expect("válido");
    }

    #[test]
    fn expert_plan_merges_without_losing_coverage() {
        let nodes = swarm();
        let base = plan_swarm(&nodes, 12, 2).expect("plan");
        let expert_node = NodeProfile::new("vision", 8.0, 32.0)
            .with_telomerase(true)
            .with_local_model("ncm-vision");
        let expert = plan_swarm_named(&[expert_node], 12, 1, "ncm-vision").expect("plan");
        let merged = merge_expert(&base, &expert).expect("fusión");
        assert_eq!(merged.pipeline_count(), 3);
        assert_eq!(merged.pipeline_for_model("ncm-vision").len(), 1);
        assert_eq!(merged.uncovered_layers().len(), 0);
        merged.validate().expect("válido");
    }

    #[test]
    fn reference_pipeline_helper() {
        let plan = plan_swarm(&swarm(), 12, 1).expect("plan");
        assert!(reference_pipeline(&plan).is_some());
    }
}
