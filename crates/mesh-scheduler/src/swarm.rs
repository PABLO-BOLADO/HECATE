//! Plan de enjambre: varias instancias del modelo conviviendo a la vez.
//!
//! Un [`SwarmPlan`] responde a la pregunta del **Pilar A**: con `N` nodos, ¿cuántas
//! copias completas del modelo puedo mantener y qué nodo ejecuta cada tramo de cada
//! copia? El `redundancy_map` deja de ser solo una red de seguridad para el failover y
//! pasa a ser el **mapa de despliegue**: la misma capa puede vivir en varios nodos y
//! alimentar a varios pipelines a la vez.
//!
//! La construcción es determinista: el orden de los nodos se fija por puntuación
//! descendente y, en caso de empate, por identificador ascendente, de modo que dos
//! ejecuciones con la misma entrada producen exactamente el mismo plan.

use std::collections::{BTreeMap, BTreeSet};

use serde::{Deserialize, Serialize};

use crate::{
    error::ShardingError,
    plan::{LayerRange, merge_ranges},
    profile::NodeProfile,
    weights::CapacityWeights,
};

/// Identificador de modelo que se asigna a los pipelines cuando no se indica otro.
pub const DEFAULT_MODEL_ID: &str = "ncm-base";

/// Etapa de un pipeline: un nodo y el tramo contiguo de capas que ejecuta.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct PipelineStage {
    /// Nodo que ejecuta la etapa.
    pub node_id: String,
    /// Capas globales que ejecuta, contiguas e inclusivas en ambos extremos.
    pub layers: LayerRange,
}

impl PipelineStage {
    /// Crea una etapa.
    #[must_use]
    pub fn new(node_id: impl Into<String>, layers: LayerRange) -> Self {
        Self {
            node_id: node_id.into(),
            layers,
        }
    }

    /// Primera capa de la etapa.
    #[must_use]
    pub const fn first_layer(&self) -> u32 {
        self.layers.first
    }

    /// Última capa de la etapa (inclusive).
    #[must_use]
    pub const fn last_layer(&self) -> u32 {
        self.layers.last
    }

    /// Número de capas de la etapa.
    #[must_use]
    pub const fn len(&self) -> u32 {
        self.layers.len()
    }

    /// Una etapa siempre tiene al menos una capa.
    #[must_use]
    pub const fn is_empty(&self) -> bool {
        false
    }
}

/// Una instancia completa del modelo repartida por un conjunto de nodos.
///
/// Varias réplicas del mismo modelo comparten `model_id` y se distinguen por
/// `replica`: el enrutador elige entre ellas por coste, y eso es lo que convierte el
/// clúster en un enjambre de pipelines concurrentes en lugar de un único pipeline.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Pipeline {
    /// Identificador único de la instancia, p. ej. `ncm-base#1`.
    pub pipeline_id: String,
    /// Modelo servido; es la clave de enrutamiento del Pilar A.
    pub model_id: String,
    /// Índice de la réplica dentro del modelo (0 = primera).
    pub replica: u32,
    /// Etapas en orden ascendente de capa: la primera es la cabeza.
    pub stages: Vec<PipelineStage>,
    /// Suma de las puntuaciones de los nodos que lo forman.
    pub score: f64,
}

impl Pipeline {
    /// Crea un pipeline vacío con su identificador derivado.
    #[must_use]
    pub fn new(model_id: impl Into<String>, replica: u32) -> Self {
        let model_id = model_id.into();
        Self {
            pipeline_id: format!("{model_id}#{replica}"),
            model_id,
            replica,
            stages: Vec::new(),
            score: 0.0,
        }
    }

    /// Nodos del pipeline en orden de ejecución.
    #[must_use]
    pub fn nodes(&self) -> Vec<String> {
        self.stages
            .iter()
            .map(|stage| stage.node_id.clone())
            .collect()
    }

    /// Cabeza del pipeline (nodo que recibe la entrada).
    #[must_use]
    pub fn head(&self) -> Option<&PipelineStage> {
        self.stages.first()
    }

    /// Cola del pipeline (nodo que produce la salida).
    #[must_use]
    pub fn tail(&self) -> Option<&PipelineStage> {
        self.stages.last()
    }

    /// Número de saltos de red.
    #[must_use]
    pub fn hops(&self) -> usize {
        self.stages.len().saturating_sub(1)
    }

    /// Etapa que ejecuta una capa concreta.
    #[must_use]
    pub fn stage_for_layer(&self, layer: u32) -> Option<&PipelineStage> {
        self.stages
            .iter()
            .find(|stage| stage.layers.contains(layer))
    }

    /// Nodo que ejecuta una capa concreta dentro de este pipeline.
    #[must_use]
    pub fn node_for_layer(&self, layer: u32) -> Option<&str> {
        self.stage_for_layer(layer)
            .map(|stage| stage.node_id.as_str())
    }

    /// Ventana de capas cubierta, si el pipeline no está vacío.
    #[must_use]
    pub fn window(&self) -> Option<(u32, u32)> {
        match (self.head(), self.tail()) {
            (Some(head), Some(tail)) => Some((head.first_layer(), tail.last_layer())),
            _ => None,
        }
    }

    /// Comprueba que las etapas son contiguas y cubren `0..model_layers`.
    ///
    /// # Errors
    /// Devuelve [`ShardingError::Unassignable`] describiendo el hueco o el solape.
    pub fn validate(&self, model_layers: u32) -> Result<(), ShardingError> {
        if self.stages.is_empty() {
            return Err(ShardingError::Unassignable(format!(
                "{}: pipeline sin etapas",
                self.pipeline_id
            )));
        }
        let mut expected = 0_u32;
        for stage in &self.stages {
            if stage.layers.first != expected {
                return Err(ShardingError::Unassignable(format!(
                    "{}: se esperaba la capa {expected} y la etapa empieza en {}",
                    self.pipeline_id, stage.layers.first
                )));
            }
            expected = stage.layers.last + 1;
        }
        if expected != model_layers {
            return Err(ShardingError::Unassignable(format!(
                "{}: cubre {expected} capas de {model_layers}",
                self.pipeline_id
            )));
        }
        Ok(())
    }
}

/// Planificación completa del enjambre.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct SwarmPlan {
    /// Capas del modelo que se despliega.
    pub model_layers: u32,
    /// Modelo desplegado en todos los pipelines del plan.
    pub model_id: String,
    /// Pipelines que se pidieron.
    pub requested_pipelines: usize,
    /// Pipelines realmente construidos (puede ser menor si faltan nodos).
    pub pipelines: Vec<Pipeline>,
    /// Por capa, nodos que pueden servirla. Base del failover y del despliegue.
    pub redundancy_map: BTreeMap<u32, Vec<String>>,
    /// Por nodo, tramos que debe tener cargados (unión de todos sus pipelines).
    pub deployments: BTreeMap<String, Vec<LayerRange>>,
    /// Puntuación de capacidad usada en el reparto.
    pub scores: BTreeMap<String, f64>,
    /// `true` si se construyeron menos pipelines de los pedidos.
    pub saturated: bool,
}

impl SwarmPlan {
    /// Número de pipelines construidos.
    #[must_use]
    pub fn pipeline_count(&self) -> usize {
        self.pipelines.len()
    }

    /// Pipelines que sirven un modelo concreto (Pilar A: enrutamiento por `model`).
    #[must_use]
    pub fn pipeline_for_model<'a>(&'a self, model_id: &str) -> Vec<&'a Pipeline> {
        self.pipelines
            .iter()
            .filter(|pipeline| pipeline.model_id == model_id)
            .collect()
    }

    /// Pipeline por identificador.
    #[must_use]
    pub fn pipeline(&self, pipeline_id: &str) -> Option<&Pipeline> {
        self.pipelines
            .iter()
            .find(|pipeline| pipeline.pipeline_id == pipeline_id)
    }

    /// Nodos que pueden servir una capa concreta.
    #[must_use]
    pub fn holders(&self, layer: u32) -> &[String] {
        self.redundancy_map.get(&layer).map_or(&[], Vec::as_slice)
    }

    /// Número de nodos que pueden servir una capa.
    #[must_use]
    pub fn replicas_of(&self, layer: u32) -> usize {
        self.holders(layer).len()
    }

    /// Menor número de réplicas de cualquier capa.
    #[must_use]
    pub fn min_replicas(&self) -> usize {
        self.redundancy_map
            .values()
            .map(Vec::len)
            .min()
            .unwrap_or(0)
    }

    /// Media de réplicas por capa.
    #[must_use]
    pub fn mean_replicas(&self) -> f64 {
        if self.redundancy_map.is_empty() {
            return 0.0;
        }
        let total: usize = self.redundancy_map.values().map(Vec::len).sum();
        total as f64 / self.redundancy_map.len() as f64
    }

    /// Tramos que un nodo debe tener cargados.
    #[must_use]
    pub fn node_layers(&self, node_id: &str) -> &[LayerRange] {
        self.deployments.get(node_id).map_or(&[], Vec::as_slice)
    }

    /// Identificadores de todos los nodos con despliegue.
    #[must_use]
    pub fn node_ids(&self) -> Vec<&str> {
        self.deployments.keys().map(String::as_str).collect()
    }

    /// Capas sin ningún nodo que las sirva.
    #[must_use]
    pub fn uncovered_layers(&self) -> Vec<u32> {
        (0..self.model_layers)
            .filter(|layer| self.replicas_of(*layer) == 0)
            .collect()
    }

    /// Valida las invariantes del plan completo.
    ///
    /// # Errors
    /// Devuelve [`ShardingError::NoLayers`] si no hay capas y
    /// [`ShardingError::Unassignable`] si algún pipeline no cubre el modelo, hay capas
    /// sin dueño o un nodo despliega capas que ningún pipeline le asigna.
    pub fn validate(&self) -> Result<(), ShardingError> {
        if self.model_layers == 0 {
            return Err(ShardingError::NoLayers);
        }
        if self.pipelines.is_empty() {
            return Err(ShardingError::NoPipelines);
        }
        for pipeline in &self.pipelines {
            pipeline.validate(self.model_layers)?;
        }
        let uncovered = self.uncovered_layers();
        if !uncovered.is_empty() {
            return Err(ShardingError::Unassignable(format!(
                "{} capas sin dueño (primera: {})",
                uncovered.len(),
                uncovered[0]
            )));
        }
        // Cada tramo desplegado debe corresponder a una etapa real de algún pipeline.
        let mut expected: BTreeMap<&str, Vec<LayerRange>> = BTreeMap::new();
        for pipeline in &self.pipelines {
            for stage in &pipeline.stages {
                expected
                    .entry(stage.node_id.as_str())
                    .or_default()
                    .push(stage.layers);
            }
        }
        for (node_id, ranges) in &expected {
            let merged = merge_ranges(ranges)?;
            let actual = self.node_layers(node_id);
            if merged != actual {
                return Err(ShardingError::Unassignable(format!(
                    "{node_id}: despliegue {actual:?} no coincide con sus etapas {merged:?}"
                )));
            }
        }
        Ok(())
    }
}

/// Reparte el modelo en `target_pipelines` copias completas sobre los nodos dados.
///
/// Estrategia, en tres pasos:
///
/// 1. **Ordenar** los nodos por puntuación de capacidad descendente (empate por
///    identificador) para que el reparto sea determinista.
/// 2. **Repartir los nodos entre pipelines** en round-robin sobre esa lista. El
///    round-robin mezcla nodos fuertes y débiles en cada copia, así que los pipelines
///    salen equilibrados en vez de uno rápido y otro lento.
/// 3. **Trocear las capas dentro de cada pipeline** de forma proporcional a la
///    puntuación de sus nodos, con un mínimo de una capa por nodo y bloques
///    contiguos: es lo que permite ejecutar el modelo como una cadena.
///
/// El número de pipelines se limita a `nodes.len()`: cada copia necesita al menos un
/// nodo que la arranque. Si se piden más, el plan se marca `saturated` y se construyen
/// los que caben.
///
/// # Errors
/// Devuelve [`ShardingError::NoNodes`] sin nodos, [`ShardingError::NoLayers`] sin capas,
/// [`ShardingError::NoPipelines`] si se piden cero pipelines,
/// [`ShardingError::DuplicateNode`] con identificadores repetidos y
/// [`ShardingError::MinimumTooLarge`] si algún pipeline tiene más nodos que capas.
pub fn plan_swarm(
    nodes: &[NodeProfile],
    model_layers: u32,
    target_pipelines: usize,
) -> Result<SwarmPlan, ShardingError> {
    plan_swarm_named(nodes, model_layers, target_pipelines, DEFAULT_MODEL_ID)
}

/// Como [`plan_swarm`], fijando el identificador del modelo desplegado.
///
/// # Errors
/// Las mismas que [`plan_swarm`].
pub fn plan_swarm_named(
    nodes: &[NodeProfile],
    model_layers: u32,
    target_pipelines: usize,
    model_id: &str,
) -> Result<SwarmPlan, ShardingError> {
    if nodes.is_empty() {
        return Err(ShardingError::NoNodes);
    }
    if model_layers == 0 {
        return Err(ShardingError::NoLayers);
    }
    if target_pipelines == 0 {
        return Err(ShardingError::NoPipelines);
    }
    if model_id.is_empty() {
        return Err(ShardingError::InvalidWeights(
            "el identificador de modelo no puede estar vacío".to_owned(),
        ));
    }
    let mut seen = BTreeSet::new();
    for node in nodes {
        node.validate()?;
        if !seen.insert(node.node_id.as_str()) {
            return Err(ShardingError::DuplicateNode(node.node_id.clone()));
        }
    }

    let weights = CapacityWeights::default();
    let mut scores: BTreeMap<String, f64> = BTreeMap::new();
    for node in nodes {
        scores.insert(node.node_id.clone(), node.capacity_score(weights)?);
    }

    // Orden determinista: capacidad descendente, identificador ascendente.
    let mut ordered: Vec<&NodeProfile> = nodes.iter().collect();
    ordered.sort_by(|left, right| {
        scores[&right.node_id]
            .total_cmp(&scores[&left.node_id])
            .then_with(|| left.node_id.cmp(&right.node_id))
    });

    let copies = target_pipelines.min(ordered.len());
    let groups = split_round_robin(&ordered, copies);

    let mut pipelines: Vec<Pipeline> = Vec::with_capacity(copies);
    let mut redundancy_map: BTreeMap<u32, Vec<String>> =
        (0..model_layers).map(|layer| (layer, Vec::new())).collect();
    let mut deployments: BTreeMap<String, Vec<LayerRange>> = BTreeMap::new();

    for (replica, group) in groups.iter().enumerate() {
        if u32::try_from(group.len()).unwrap_or(u32::MAX) > model_layers {
            return Err(ShardingError::MinimumTooLarge {
                nodes: group.len(),
                minimum: 1,
                total: model_layers,
            });
        }
        let group_scores: Vec<f64> = group.iter().map(|node| scores[&node.node_id]).collect();
        let counts = allocate(&group_scores, model_layers);

        #[allow(clippy::cast_possible_truncation)]
        let mut pipeline = Pipeline::new(model_id, replica as u32);
        let mut cursor = 0_u32;
        for (node, count) in group.iter().zip(counts.iter()) {
            if *count == 0 {
                continue;
            }
            let range = LayerRange::new(cursor, cursor + count - 1)?;
            cursor = range.last + 1;
            pipeline
                .stages
                .push(PipelineStage::new(node.node_id.clone(), range));
            pipeline.score += scores[&node.node_id];

            for layer in range.first..=range.last {
                let holders = redundancy_map.get_mut(&layer).ok_or_else(|| {
                    ShardingError::Unassignable(format!("capa {layer} fuera de rango"))
                })?;
                if !holders.iter().any(|holder| holder == &node.node_id) {
                    holders.push(node.node_id.clone());
                }
            }
            deployments
                .entry(node.node_id.clone())
                .or_default()
                .push(range);
        }
        if cursor != model_layers {
            return Err(ShardingError::Unassignable(format!(
                "réplica {replica}: cubre {cursor} capas de {model_layers}"
            )));
        }
        pipeline.validate(model_layers)?;
        pipelines.push(pipeline);
    }

    let deployments = deployments
        .into_iter()
        .map(|(node_id, ranges)| Ok((node_id, merge_ranges(&ranges)?)))
        .collect::<Result<BTreeMap<_, _>, ShardingError>>()?;

    let plan = SwarmPlan {
        model_layers,
        model_id: model_id.to_owned(),
        requested_pipelines: target_pipelines,
        saturated: copies < target_pipelines,
        pipelines,
        redundancy_map,
        deployments,
        scores,
    };
    plan.validate()?;
    Ok(plan)
}

/// Reparte los nodos en `copies` grupos mezclando capacidad (round-robin).
fn split_round_robin<'a>(ordered: &[&'a NodeProfile], copies: usize) -> Vec<Vec<&'a NodeProfile>> {
    let mut groups: Vec<Vec<&NodeProfile>> = vec![Vec::new(); copies];
    for (index, node) in ordered.iter().enumerate() {
        groups[index % copies].push(node);
    }
    groups
}

/// Reparte `total` capas proporcionalmente a `scores`, con un mínimo de una por nodo.
///
/// Es el método del resto mayor: se asignan las partes enteras y se reparten las
/// sobrantes por fracción descendente (empate por índice), que es la única forma de
/// garantizar que la suma sea exactamente `total` sin sesgar siempre al primero.
#[allow(
    clippy::cast_precision_loss,
    clippy::cast_possible_truncation,
    clippy::cast_sign_loss
)]
fn allocate(scores: &[f64], total: u32) -> Vec<u32> {
    let count = scores.len();
    if count == 0 || total == 0 {
        return vec![0; count];
    }
    let sum: f64 = scores.iter().sum();

    let mut counts = vec![0_u32; count];
    if sum <= 0.0 {
        // Sin información de capacidad: reparto uniforme con el resto al principio.
        let base = total / count as u32;
        counts.fill(base);
        let mut rest = total - base * (count as u32);
        let mut index = 0;
        while rest > 0 {
            counts[index % count] += 1;
            rest -= 1;
            index += 1;
        }
        return counts;
    }

    // Una capa reservada por nodo para que todos participen del pipeline. Si hay menos
    // capas que nodos, se reservan solo las que hay y los últimos nodos quedan fuera.
    let reserved = u32::try_from(count).unwrap_or(u32::MAX).min(total);
    let flexible = total - reserved;
    let mut fractions: Vec<(usize, f64)> = Vec::with_capacity(count);
    for (index, score) in scores.iter().enumerate() {
        let exact = (score / sum) * f64::from(flexible);
        let base = exact.floor();
        counts[index] = base as u32;
        fractions.push((index, exact - base));
    }
    let assigned: u32 = counts.iter().sum();
    let mut remainder = flexible - assigned;
    fractions.sort_by(|left, right| {
        right
            .1
            .total_cmp(&left.1)
            .then_with(|| left.0.cmp(&right.0))
    });
    let mut cursor = 0;
    while remainder > 0 {
        counts[fractions[cursor % count].0] += 1;
        remainder -= 1;
        cursor += 1;
    }
    for value in counts.iter_mut().take(reserved as usize) {
        *value += 1;
    }
    debug_assert_eq!(counts.iter().sum::<u32>(), total);
    counts
}

#[cfg(test)]
mod tests {
    #![allow(clippy::unwrap_used, clippy::expect_used, clippy::float_cmp)]

    use super::*;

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
    fn single_pipeline_covers_every_layer_once() {
        let plan = plan_swarm(&swarm(), 24, 1).expect("plan");
        assert_eq!(plan.pipeline_count(), 1);
        assert_eq!(plan.min_replicas(), 1);
        assert_eq!(plan.uncovered_layers().len(), 0);
        plan.validate().expect("válido");
    }

    #[test]
    fn two_pipelines_replicate_every_layer() {
        let plan = plan_swarm(&swarm(), 24, 2).expect("plan");
        assert_eq!(plan.pipeline_count(), 2);
        assert!(!plan.saturated);
        assert_eq!(plan.min_replicas(), 2);
        assert_eq!(plan.mean_replicas(), 2.0);
        for layer in 0..24 {
            assert_eq!(plan.replicas_of(layer), 2, "capa {layer}");
        }
        plan.validate().expect("válido");
    }

    #[test]
    fn three_pipelines_require_every_node_but_one() {
        let plan = plan_swarm(&swarm(), 12, 3).expect("plan");
        assert_eq!(plan.pipeline_count(), 3);
        // 3 grupos de 1 nodo: cada pipeline es un único nodo con las 12 capas.
        for pipeline in &plan.pipelines {
            assert_eq!(pipeline.stages.len(), 1);
            assert_eq!(pipeline.stages[0].layers.len(), 12);
        }
        assert_eq!(plan.min_replicas(), 3);
    }

    #[test]
    fn more_pipelines_than_nodes_saturates() {
        let plan = plan_swarm(&swarm(), 24, 10).expect("plan");
        assert!(plan.saturated);
        assert_eq!(plan.requested_pipelines, 10);
        assert_eq!(plan.pipeline_count(), 3);
    }

    #[test]
    fn pipeline_ids_are_stable_and_unique() {
        let plan = plan_swarm(&[] as &[NodeProfile], 4, 1);
        assert!(matches!(plan, Err(ShardingError::NoNodes)));

        let plan = plan_swarm(&swarm(), 24, 2).expect("plan");
        let ids = plan
            .pipelines
            .iter()
            .map(|pipeline| pipeline.pipeline_id.clone())
            .collect::<Vec<_>>();
        assert_eq!(ids, vec!["ncm-base#0", "ncm-base#1"]);
        assert_eq!(plan.pipeline_for_model(DEFAULT_MODEL_ID).len(), 2);
        assert_eq!(plan.pipeline_for_model("otro").len(), 0);
    }

    #[test]
    fn stages_are_contiguous_and_ordered() {
        let plan = plan_swarm(&swarm(), 24, 2).expect("plan");
        for pipeline in &plan.pipelines {
            let mut expected = 0;
            for stage in &pipeline.stages {
                assert_eq!(stage.first_layer(), expected);
                expected = stage.last_layer() + 1;
            }
            assert_eq!(expected, 24);
        }
    }

    #[test]
    fn deployments_union_overlapping_pipelines() {
        // Con 1 nodo y 1 pipeline, el nodo despliega todo el modelo.
        let single = vec![NodeProfile::new("solo", 8.0, 32.0)];
        let plan = plan_swarm(&single, 8, 1).expect("plan");
        assert_eq!(plan.node_layers("solo").len(), 1);
        assert_eq!(plan.node_layers("solo")[0].len(), 8);
    }

    #[test]
    fn allocate_always_sums_exactly() {
        for total in [1_u32, 2, 3, 7, 12, 24, 101] {
            let counts = allocate(&[3.0, 1.0, 0.5], total);
            assert_eq!(counts.iter().sum::<u32>(), total, "total {total}");
            // Con menos capas que nodos no todos pueden recibir una; en cuanto hay
            // capas suficientes, el reparto garantiza participación.
            if total >= 3 {
                assert!(counts.iter().all(|count| *count >= 1), "total {total}");
            }
        }
    }

    #[test]
    fn allocate_handles_zero_scores_uniformly() {
        let counts = allocate(&[0.0, 0.0, 0.0, 0.0], 10);
        assert_eq!(counts.iter().sum::<u32>(), 10);
        assert_eq!(counts, vec![3, 3, 2, 2]);
    }

    #[test]
    fn validation_rejects_bad_input() {
        assert!(matches!(
            plan_swarm(&swarm(), 0, 1),
            Err(ShardingError::NoLayers)
        ));
        assert!(matches!(
            plan_swarm(&swarm(), 12, 0),
            Err(ShardingError::NoPipelines)
        ));
        let duplicated = vec![
            NodeProfile::new("a", 1.0, 8.0),
            NodeProfile::new("a", 2.0, 8.0),
        ];
        assert!(matches!(
            plan_swarm(&duplicated, 4, 1),
            Err(ShardingError::DuplicateNode(_))
        ));
        let too_many = vec![
            NodeProfile::new("a", 1.0, 8.0),
            NodeProfile::new("b", 1.0, 8.0),
            NodeProfile::new("c", 1.0, 8.0),
        ];
        assert!(matches!(
            plan_swarm(&too_many, 2, 1),
            Err(ShardingError::MinimumTooLarge { .. })
        ));
    }

    #[test]
    fn plan_is_deterministic() {
        let first = plan_swarm(&swarm(), 24, 2).expect("plan");
        let second = plan_swarm(&swarm(), 24, 2).expect("plan");
        assert_eq!(first, second);
    }

    #[test]
    fn stronger_nodes_get_more_layers() {
        let plan = plan_swarm(&swarm(), 30, 1).expect("plan");
        let single = &plan.pipelines[0];
        let gpu = single
            .stages
            .iter()
            .find(|stage| stage.node_id == "gpu")
            .expect("gpu presente")
            .len();
        let laptop = single
            .stages
            .iter()
            .find(|stage| stage.node_id == "laptop")
            .expect("laptop presente")
            .len();
        assert!(gpu > laptop, "{gpu} vs {laptop}");
    }
}
