//! Planificador de grano fino: parte cabezas de atención y sub-bloques FFN, no
//! sólo capas completas.
//!
//! # Qué problema resuelve
//!
//! El reparto por capas (ver [`crate::assign`]) tiene una unidad indivisible: la
//! capa. En un clúster heterogéneo eso desperdicia capacidad, porque un nodo que
//! sólo puede alojar 0.4 capas no puede aceptar ninguna: o se le da una entera
//! (y desborda) o se queda ocioso y el trabajo se acumula en los nodos lentos.
//! Ese desperdicio es **pérdida de cuantización**, y es la razón por la que
//! Splitwise obtiene entre 1.4× y 2.8× menos latencia partiendo el transformer
//! en cabezas de atención y sub-bloques *feed-forward*.
//!
//! Este módulo implementa esa idea con un modelo de coste explícito —cómputo,
//! red, sincronización y energía— y elige la granularidad que minimiza latencia.
//! No hay DRL: se evalúan las tres granularidades y se toma la mejor, que para
//! tres candidatos es exactamente lo que haría un agente entrenado, sin el coste
//! de entrenarlo ni la opacidad de su política. El documento
//! `docs/deep-research/decomposition.md` explica cuándo habría que sustituir
//! esta búsqueda exhaustiva por un controlador adaptativo.
//!
//! # Modelo de coste
//!
//! ```text
//! latencia = Σ w_i·base/throughput_i        (cómputo, secuencial en pipeline)
//!          + desbordamiento·SPILL_MS        (trabajo que no cabe en el nodo)
//!          + saltos·hop_ms                  (red entre etapas)
//!          + cortes·SYNC_MS                (sincronización intra-capa)
//! ```
//!
//! Las constantes están calibradas a mano y son sustituibles: el planificador las
//! recibe en [`PlanOptions`] para que una campaña de medidas pueda alimentarlas
//! con números reales sin tocar el código.

use std::collections::BTreeMap;
use std::ops::Range;

use serde::Serialize;

use crate::error::ShardingError;
use crate::profile::NodeProfile;

/// Fracción del coste de una capa atribuible a la atención (el resto es FFN).
///
/// `0.35` es la proporción típica en transformers decoder-only, donde el FFN
/// tiene 4× la anchura del modelo y domina el cómputo.
pub const ATTENTION_SHARE: f64 = 0.35;

/// Milisegundos por capa en un nodo de throughput unidad.
pub const MS_PER_LAYER: f64 = 1.5;

/// Coste de sincronización por corte dentro de una capa, en milisegundos.
///
/// Partir una capa obliga a sincronizar activaciones a mitad de bloque, lo que
/// añade una barrera que el corte por capas no tiene. Es el precio de la
/// granularidad fina.
pub const SYNC_MS_PER_CUT: f64 = 0.12;

/// Penalización por capa de trabajo que no cabe en la memoria del nodo.
///
/// Representa el *spill* a memoria del sistema o a NVMe: órdenes de magnitud más
/// caro que tener los pesos residentes.
pub const SPILL_MS_PER_LAYER: f64 = 40.0;

/// Energía por operación en coma flotante, en julios (orden de magnitud de una
/// GPU moderna).
pub const J_PER_FLOP: f64 = 4.0e-12;

/// Energía fija por corte intra-capa, en julios (barrera + transferencia).
pub const CUT_ENERGY_J: f64 = 0.02;

/// Umbral de utilización para declarar estable la cola de un plan.
///
/// Por debajo de `1.0` la deriva de Lyapunov es negativa, pero se deja margen
/// para picos de llegada y para el error del modelo de coste.
pub const STABILITY_MARGIN: f64 = 0.95;

/// Granularidad de partición.
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum Granularity {
    /// Una capa entera por unidad. Equivale al reparto clásico.
    Layer,
    /// Cabezas de atención sueltas; el FFN queda entero por capa.
    Attention,
    /// Cabezas de atención y sub-bloques FFN sueltos. Máxima libertad.
    AttentionAndFfn,
}

impl Granularity {
    /// Nombre estable para logs y JSON.
    #[must_use]
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::Layer => "layer",
            Self::Attention => "attention",
            Self::AttentionAndFfn => "attention_and_ffn",
        }
    }

    /// Número de unidades en que esta granularidad parte el modelo.
    #[must_use]
    pub fn unit_count(self, model: &ModelProfile) -> u32 {
        match self {
            Self::Layer => model.layers,
            Self::Attention => model.layers.saturating_mul(model.heads.saturating_add(1)),
            Self::AttentionAndFfn => model
                .layers
                .saturating_mul(model.heads.saturating_add(model.ffn_blocks.max(1))),
        }
    }

    /// `true` si la granularidad puede partir dentro de una capa.
    #[must_use]
    pub const fn is_fine(self) -> bool {
        !matches!(self, Self::Layer)
    }

    /// Las tres granularidades, de gruesa a fina.
    #[must_use]
    pub const fn all() -> [Self; 3] {
        [Self::Layer, Self::Attention, Self::AttentionAndFfn]
    }
}

/// Descripción del modelo a partir, independiente del framework.
#[derive(Debug, Clone, PartialEq, Serialize)]
pub struct ModelProfile {
    /// Identificador del modelo (`ncm-base`, `llama-7b`, ...).
    pub model_id: String,
    /// Capas del transformer.
    pub layers: u32,
    /// Cabezas de atención por capa.
    pub heads: u32,
    /// Sub-bloques en que se puede partir el FFN de cada capa.
    pub ffn_blocks: u32,
    /// Parámetros totales, para estimar energía.
    pub params: u64,
}

impl ModelProfile {
    /// Construye el perfil y valida los campos.
    ///
    /// # Errors
    ///
    /// Devuelve [`ShardingError::InvalidConfig`] si `layers`, `heads` o `params`
    /// son cero.
    pub fn new(
        model_id: impl Into<String>,
        layers: u32,
        heads: u32,
        ffn_blocks: u32,
        params: u64,
    ) -> Result<Self, ShardingError> {
        let profile = Self {
            model_id: model_id.into(),
            layers,
            heads,
            ffn_blocks: ffn_blocks.max(1),
            params,
        };
        profile.validate()?;
        Ok(profile)
    }

    /// Perfil de un transformer de referencia: 32 capas, 32 cabezas, FFN en 4
    /// bloques, ~7 000 M de parámetros (orden de LLaMA-7B).
    #[must_use]
    pub fn llama_7b() -> Self {
        Self {
            model_id: "llama-7b".to_owned(),
            layers: 32,
            heads: 32,
            ffn_blocks: 4,
            params: 6_738_415_616,
        }
    }

    /// Perfil del transformer NCM por defecto del proyecto.
    #[must_use]
    pub fn ncm(layers: u32) -> Self {
        Self {
            model_id: "ncm-base".to_owned(),
            layers,
            heads: 8,
            ffn_blocks: 2,
            params: u64::from(layers) * 12_000_000,
        }
    }

    /// Valida los campos del perfil.
    ///
    /// # Errors
    ///
    /// Devuelve [`ShardingError::InvalidConfig`] si falta algún campo obligatorio.
    pub fn validate(&self) -> Result<(), ShardingError> {
        if self.model_id.trim().is_empty() {
            return Err(ShardingError::InvalidConfig(
                "el modelo necesita un identificador".to_owned(),
            ));
        }
        if self.layers == 0 || self.heads == 0 {
            return Err(ShardingError::InvalidConfig(
                "el modelo necesita al menos una capa y una cabeza de atención".to_owned(),
            ));
        }
        if self.params == 0 {
            return Err(ShardingError::InvalidConfig(
                "el modelo necesita parámetros para estimar energía".to_owned(),
            ));
        }
        Ok(())
    }

    /// Parámetros por capa (media).
    #[must_use]
    pub fn params_per_layer(&self) -> u64 {
        if self.layers == 0 {
            return 0;
        }
        self.params / u64::from(self.layers)
    }
}

/// Un tramo de una capa alojado en un nodo.
///
/// Si `attention_heads` y `ffn_blocks` cubren el rango completo de la capa, la
/// partición es una capa entera; si no, es un sub-bloque.
#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct SubLayerPartition {
    /// Nodo que aloja el tramo.
    pub node_id: String,
    /// Capa del transformer.
    pub layer: u32,
    /// Cabezas de atención incluidas (`0..0` si el tramo es sólo FFN).
    pub attention_heads: Range<u32>,
    /// Sub-bloques FFN incluidos (`0..0` si el tramo es sólo atención).
    pub ffn_blocks: Range<u32>,
}

impl SubLayerPartition {
    /// `true` si el tramo cubre una capa completa.
    #[must_use]
    pub fn is_whole_layer(&self, model: &ModelProfile) -> bool {
        self.attention_heads == (0..model.heads) && self.ffn_blocks == (0..model.ffn_blocks)
    }

    /// Peso del tramo en capas-equivalentes.
    #[must_use]
    pub fn weight(&self, model: &ModelProfile) -> f64 {
        let heads = f64::from(
            self.attention_heads
                .end
                .saturating_sub(self.attention_heads.start),
        );
        let blocks = f64::from(self.ffn_blocks.end.saturating_sub(self.ffn_blocks.start));
        let head_share = ATTENTION_SHARE / f64::from(model.heads.max(1));
        let block_share = (1.0 - ATTENTION_SHARE) / f64::from(model.ffn_blocks.max(1));
        heads.mul_add(head_share, blocks * block_share)
    }
}

/// Desglose del coste estimado de un plan.
#[derive(Debug, Clone, Copy, PartialEq, Serialize)]
pub struct PlanCost {
    /// Latencia total estimada por petición, en milisegundos.
    pub latency_ms: f64,
    /// Parte de la latencia debida al cómputo.
    pub compute_ms: f64,
    /// Parte debida a la red entre etapas.
    pub network_ms: f64,
    /// Parte debida a sincronización intra-capa.
    pub sync_ms: f64,
    /// Parte debida a trabajo que no cabe en memoria.
    pub spill_ms: f64,
    /// Energía estimada por petición, en julios.
    pub energy_j: f64,
    /// Diferencia entre el nodo más cargado y el reparto ideal, en capas.
    pub balance_gap: f64,
}

/// Plan de partición de grano fino.
#[derive(Debug, Clone, PartialEq, Serialize)]
pub struct FineGrainedPlan {
    /// Modelo particionado.
    pub model_id: String,
    /// Granularidad elegida.
    pub granularity: Granularity,
    /// Tramos, en orden de pipeline (capa ascendente).
    pub partitions: Vec<SubLayerPartition>,
    /// Coste estimado.
    pub cost: PlanCost,
    /// Utilización estimada por nodo a la tasa de llegada configurada.
    pub utilization: BTreeMap<String, f64>,
    /// Número de cortes dentro de una capa.
    pub intra_layer_cuts: u32,
    /// Capas-equivalentes asignadas por nodo.
    pub load: BTreeMap<String, f64>,
    /// Tasa de llegada usada para el cálculo de estabilidad (peticiones/s).
    pub request_rate_rps: f64,
}

impl FineGrainedPlan {
    /// Nodos implicados, en orden de pipeline.
    #[must_use]
    pub fn pipeline(&self) -> Vec<String> {
        let mut ordered: Vec<String> = Vec::new();
        for partition in &self.partitions {
            if ordered.last() != Some(&partition.node_id) {
                ordered.push(partition.node_id.clone());
            }
        }
        ordered
    }

    /// Tramos alojados por un nodo.
    #[must_use]
    pub fn partitions_of(&self, node_id: &str) -> Vec<&SubLayerPartition> {
        self.partitions
            .iter()
            .filter(|partition| partition.node_id == node_id)
            .collect()
    }

    /// Nodo más cargado según la utilización estimada.
    #[must_use]
    pub fn bottleneck(&self) -> Option<(&str, f64)> {
        self.utilization
            .iter()
            .max_by(|left, right| left.1.total_cmp(right.1))
            .map(|(node, utilization)| (node.as_str(), *utilization))
    }

    /// Comprueba que cada cabeza y cada sub-bloque de cada capa tiene exactamente
    /// un dueño.
    ///
    /// Es la invariante que impide publicar un plan que parezca razonable y deje
    /// un trozo del modelo sin ejecutar.
    #[must_use]
    pub fn covers_model(&self, model: &ModelProfile) -> bool {
        let mut heads: BTreeMap<u32, BTreeMap<u32, u32>> = BTreeMap::new();
        let mut blocks: BTreeMap<u32, BTreeMap<u32, u32>> = BTreeMap::new();
        for partition in &self.partitions {
            for head in partition.attention_heads.clone() {
                *heads
                    .entry(partition.layer)
                    .or_default()
                    .entry(head)
                    .or_insert(0) += 1;
            }
            for block in partition.ffn_blocks.clone() {
                *blocks
                    .entry(partition.layer)
                    .or_default()
                    .entry(block)
                    .or_insert(0) += 1;
            }
        }
        (0..model.layers).all(|layer| {
            let layer_heads = heads.get(&layer);
            let layer_blocks = blocks.get(&layer);
            let heads_ok = (0..model.heads).all(|head| {
                layer_heads
                    .and_then(|map| map.get(&head))
                    .is_some_and(|count| *count == 1)
            });
            let blocks_ok = (0..model.ffn_blocks).all(|block| {
                layer_blocks
                    .and_then(|map| map.get(&block))
                    .is_some_and(|count| *count == 1)
            });
            heads_ok && blocks_ok
        })
    }

    /// Capas-equivalentes totales del plan.
    #[must_use]
    pub fn total_load(&self) -> f64 {
        self.load.values().sum()
    }
}

/// Parámetros del planificador.
#[derive(Debug, Clone, Copy, PartialEq, Serialize)]
pub struct PlanOptions {
    /// Tokens por petición, para estimar energía.
    pub tokens: u32,
    /// Peticiones por segundo previstas; alimenta el test de estabilidad.
    pub request_rate_rps: f64,
    /// Coste de un salto de red entre etapas, en milisegundos.
    pub hop_ms: f64,
    /// Si se indica, se usa esa granularidad en lugar de buscar la mejor.
    pub force_granularity: Option<Granularity>,
}

impl Default for PlanOptions {
    fn default() -> Self {
        Self {
            tokens: 128,
            request_rate_rps: 4.0,
            hop_ms: 0.4,
            force_granularity: None,
        }
    }
}

impl PlanOptions {
    /// Ajusta el coste del salto de red (por ejemplo desde
    /// [`mesh_worker_net::TransportBackend::reference_rtt_us`]).
    #[must_use]
    pub const fn with_hop_ms(mut self, hop_ms: f64) -> Self {
        self.hop_ms = hop_ms;
        self
    }

    /// Fija la tasa de llegada.
    #[must_use]
    pub const fn with_request_rate(mut self, request_rate_rps: f64) -> Self {
        self.request_rate_rps = request_rate_rps;
        self
    }

    /// Fuerza una granularidad concreta.
    #[must_use]
    pub const fn with_granularity(mut self, granularity: Granularity) -> Self {
        self.force_granularity = Some(granularity);
        self
    }
}

/// Throughput relativo del nodo, en unidades de capa por milisegundo.
///
/// Modelo de juguete: pondera VRAM (pesos residentes), NPU (TOPS) y RAM
/// (capacidad de expertos). Se documenta como aproximación porque el perfil de
/// nodo no transporta una medida de rendimiento real; cuando la haya, esta
/// función es el único sitio que hay que cambiar.
#[must_use]
pub fn node_throughput(profile: &NodeProfile) -> f64 {
    let score = 4.0_f64.mul_add(
        profile.vram_gb,
        0.5_f64.mul_add(profile.npu_tops, 0.05 * profile.ram_gb),
    );
    score.max(0.5)
}

/// Capas-equivalentes que caben en la memoria del nodo.
#[must_use]
pub fn node_capacity(profile: &NodeProfile) -> f64 {
    (0.9_f64.mul_add(profile.vram_gb, 0.06 * profile.ram_gb)).max(0.1)
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum SegmentKind {
    Whole,
    Attention,
    Ffn,
}

#[derive(Debug, Clone, Copy)]
struct Segment {
    layer: u32,
    kind: SegmentKind,
    start: u32,
    span: u32,
    weight: f64,
}

fn build_segments(model: &ModelProfile, granularity: Granularity) -> Vec<Segment> {
    let mut segments = Vec::with_capacity(granularity.unit_count(model) as usize);
    let head_weight = ATTENTION_SHARE / f64::from(model.heads.max(1));
    let block_weight = (1.0 - ATTENTION_SHARE) / f64::from(model.ffn_blocks.max(1));
    for layer in 0..model.layers {
        match granularity {
            Granularity::Layer => segments.push(Segment {
                layer,
                kind: SegmentKind::Whole,
                start: 0,
                span: 0,
                weight: 1.0,
            }),
            Granularity::Attention => {
                for head in 0..model.heads {
                    segments.push(Segment {
                        layer,
                        kind: SegmentKind::Attention,
                        start: head,
                        span: 1,
                        weight: head_weight,
                    });
                }
                segments.push(Segment {
                    layer,
                    kind: SegmentKind::Ffn,
                    start: 0,
                    span: model.ffn_blocks,
                    weight: 1.0 - ATTENTION_SHARE,
                });
            }
            Granularity::AttentionAndFfn => {
                for head in 0..model.heads {
                    segments.push(Segment {
                        layer,
                        kind: SegmentKind::Attention,
                        start: head,
                        span: 1,
                        weight: head_weight,
                    });
                }
                for block in 0..model.ffn_blocks {
                    segments.push(Segment {
                        layer,
                        kind: SegmentKind::Ffn,
                        start: block,
                        span: 1,
                        weight: block_weight,
                    });
                }
            }
        }
    }
    segments
}

/// Orden de despliegue: nodos de mayor a menor throughput, con desempate por
/// identificador para que el plan sea determinista.
fn deployment_order(nodes: &[NodeProfile]) -> Vec<usize> {
    let mut order: Vec<usize> = (0..nodes.len()).collect();
    order.sort_by(|left, right| {
        node_throughput(&nodes[*right])
            .total_cmp(&node_throughput(&nodes[*left]))
            .then_with(|| nodes[*left].node_id.cmp(&nodes[*right].node_id))
    });
    order
}

fn plan_for_granularity(
    nodes: &[NodeProfile],
    model: &ModelProfile,
    granularity: Granularity,
    options: PlanOptions,
) -> FineGrainedPlan {
    let segments = build_segments(model, granularity);
    let order = deployment_order(nodes);
    let mut remaining: Vec<f64> = order
        .iter()
        .map(|index| node_capacity(&nodes[*index]))
        .collect();
    let mut owner: Vec<usize> = Vec::with_capacity(segments.len());
    let mut spill = 0.0_f64;

    let mut cursor = 0_usize;
    for segment in &segments {
        // Avanza mientras el nodo actual no pueda alojar el segmento completo.
        // La granularidad fina hace que ese "no cabe" sea cada vez más raro: es
        // exactamente el ahorro de cuantización.
        while cursor + 1 < order.len() && remaining[cursor] + f64::EPSILON < segment.weight {
            cursor += 1;
        }
        if remaining[cursor] + f64::EPSILON < segment.weight {
            spill += segment.weight;
        }
        remaining[cursor] = (remaining[cursor] - segment.weight).max(0.0);
        owner.push(cursor);
    }

    // Agrupa segmentos consecutivos del mismo nodo, capa y tipo en un tramo.
    let mut partitions: Vec<SubLayerPartition> = Vec::new();
    let mut loads: Vec<f64> = vec![0.0; order.len()];
    let mut index = 0_usize;
    while index < segments.len() {
        let first = segments[index];
        let node = order[owner[index]];
        let mut end = index + 1;
        while end < segments.len()
            && owner[end] == owner[index]
            && segments[end].layer == first.layer
            && segments[end].kind == first.kind
            && segments[end].start == segments[end - 1].start + segments[end - 1].span
        {
            end += 1;
        }
        let group = &segments[index..end];
        let weight: f64 = group.iter().map(|segment| segment.weight).sum();
        let span: u32 = group.iter().map(|segment| segment.span).sum();
        let (attention_heads, ffn_blocks) = match first.kind {
            SegmentKind::Whole => (0..model.heads, 0..model.ffn_blocks),
            SegmentKind::Attention => (first.start..first.start + span, 0..0),
            SegmentKind::Ffn => (0..0, first.start..first.start + span),
        };
        loads[owner[index]] += weight;
        partitions.push(SubLayerPartition {
            node_id: nodes[node].node_id.clone(),
            layer: first.layer,
            attention_heads,
            ffn_blocks,
        });
        index = end;
    }

    let mut compute_ms = 0.0;
    let mut load_map = BTreeMap::new();
    let mut utilization = BTreeMap::new();
    let mut stages = 0_usize;
    for (position, node_index) in order.iter().enumerate() {
        let node = &nodes[*node_index];
        let throughput = node_throughput(node);
        let load = loads[position];
        if load > f64::EPSILON {
            stages += 1;
        }
        let node_ms = load * MS_PER_LAYER / throughput;
        compute_ms += node_ms;
        // Cada etapa atiende todas las peticiones: la utilización es común, pero
        // la tasa de servicio depende del tiempo que cada etapa pasa por petición.
        let utilization_node = options.request_rate_rps * node_ms / 1000.0;
        utilization.insert(node.node_id.clone(), utilization_node);
        load_map.insert(node.node_id.clone(), load);
    }

    let intra_layer_cuts = if granularity.is_fine() {
        u32::try_from(partitions.len())
            .unwrap_or(u32::MAX)
            .saturating_sub(model.layers)
    } else {
        0
    };
    let hops = u32::try_from(stages.saturating_sub(1)).unwrap_or(0);
    let network_ms = f64::from(hops) * options.hop_ms;
    let sync_ms = f64::from(intra_layer_cuts) * SYNC_MS_PER_CUT;
    let spill_ms = spill * SPILL_MS_PER_LAYER;
    let ideal_load = loads.iter().copied().sum::<f64>() / (loads.len().max(1) as f64);
    let max_load = loads.iter().copied().fold(0.0_f64, f64::max);
    let balance_gap = (max_load - ideal_load).max(0.0);
    let energy_j = 2.0 * (model.params as f64) * f64::from(options.tokens) * J_PER_FLOP
        + f64::from(intra_layer_cuts) * CUT_ENERGY_J;

    FineGrainedPlan {
        model_id: model.model_id.clone(),
        granularity,
        partitions,
        cost: PlanCost {
            latency_ms: compute_ms + network_ms + sync_ms + spill_ms,
            compute_ms,
            network_ms,
            sync_ms,
            spill_ms,
            energy_j,
            balance_gap,
        },
        utilization,
        intra_layer_cuts,
        load: load_map,
        request_rate_rps: options.request_rate_rps,
    }
}

/// Planifica la partición de grano fino, eligiendo la granularidad más rápida.
///
/// # Errors
///
/// Devuelve [`ShardingError::NoNodes`] si no hay nodos y
/// [`ShardingError::InvalidConfig`] si el perfil del modelo no es válido.
pub fn plan_fine_grained(
    nodes: &[NodeProfile],
    model: &ModelProfile,
    options: PlanOptions,
) -> Result<FineGrainedPlan, ShardingError> {
    if nodes.is_empty() {
        return Err(ShardingError::NoNodes);
    }
    model.validate()?;
    for node in nodes {
        node.validate()?;
    }

    if let Some(forced) = options.force_granularity {
        return Ok(plan_for_granularity(nodes, model, forced, options));
    }

    let mut best: Option<FineGrainedPlan> = None;
    for granularity in Granularity::all() {
        let candidate = plan_for_granularity(nodes, model, granularity, options);
        let better = best.as_ref().is_none_or(|current| {
            let ordering = candidate
                .cost
                .latency_ms
                .total_cmp(&current.cost.latency_ms);
            // Ante empate gana la granularidad más gruesa: menos cortes,
            // menos puntos de fallo y menos sincronización.
            ordering.is_lt() || (ordering.is_eq() && candidate.granularity < current.granularity)
        });
        if better {
            best = Some(candidate);
        }
    }
    best.ok_or(ShardingError::NoNodes)
}

/// Comprueba la condición de deriva de Lyapunov del plan.
///
/// En una pipeline cada etapa ve **todas** las peticiones, así que la cola de la
/// etapa `i` es estable si `λ < μ_i`, con `μ_i = 1000 / latencia_i` y `λ` la tasa
/// de llegada. La función exige que todas las etapas estén por debajo de
/// [`STABILITY_MARGIN`]; si una sola se satura, el backlog crece sin cota y la
/// latencia diverge, por muy rápido que sea el resto.
#[must_use]
pub fn lyapunov_stability_check(plan: &FineGrainedPlan) -> bool {
    !plan.utilization.is_empty()
        && plan
            .utilization
            .values()
            .all(|utilization| *utilization < STABILITY_MARGIN)
}

/// Tasa de llegada máxima que el plan sostiene sin divergir, en peticiones/s.
#[must_use]
pub fn sustainable_rate(plan: &FineGrainedPlan) -> f64 {
    let worst = plan.utilization.values().copied().fold(0.0_f64, f64::max);
    if worst <= f64::EPSILON || !worst.is_finite() {
        return f64::INFINITY;
    }
    plan.request_rate_rps * STABILITY_MARGIN / worst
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

    fn gpu() -> NodeProfile {
        NodeProfile::new("gpu", 6.0, 32.0).with_npu(2.0)
    }

    fn mini() -> NodeProfile {
        NodeProfile::new("mini", 0.0, 16.0).with_npu(8.0)
    }

    fn laptop() -> NodeProfile {
        NodeProfile::new("laptop", 2.0, 16.0).with_npu(2.0)
    }

    fn cluster() -> Vec<NodeProfile> {
        vec![gpu(), mini(), laptop()]
    }

    #[test]
    fn plan_covers_every_head_and_block() {
        let model = ModelProfile::ncm(12);
        for granularity in Granularity::all() {
            let plan = plan_fine_grained(
                &cluster(),
                &model,
                PlanOptions::default().with_granularity(granularity),
            )
            .expect("plan");
            assert!(
                plan.covers_model(&model),
                "la granularidad {} dejó huecos",
                granularity.as_str()
            );
        }
    }

    #[test]
    fn fine_granularity_splits_inside_a_layer() {
        let model = ModelProfile::ncm(12);
        let fine = plan_fine_grained(
            &cluster(),
            &model,
            PlanOptions::default().with_granularity(Granularity::AttentionAndFfn),
        )
        .expect("plan");
        let has_partial = fine
            .partitions
            .iter()
            .any(|partition| !partition.is_whole_layer(&model));
        assert!(has_partial, "sin tramos parciales no hay grano fino");
        assert!(fine.intra_layer_cuts > 0);
    }

    #[test]
    fn whole_layer_granularity_never_partially_covers() {
        let model = ModelProfile::ncm(12);
        let plan = plan_fine_grained(
            &cluster(),
            &model,
            PlanOptions::default().with_granularity(Granularity::Layer),
        )
        .expect("plan");
        assert!(
            plan.partitions
                .iter()
                .all(|partition| partition.is_whole_layer(&model))
        );
        assert_eq!(plan.intra_layer_cuts, 0);
    }

    #[test]
    fn fine_granularity_wins_when_the_model_does_not_fit_coarsely() {
        // Un modelo grande contra nodos pequeños: con capas enteras sobra trabajo
        // que no cabe y se paga `SPILL_MS_PER_LAYER`. Partir la capa permite
        // rellenar la capacidad justa.
        let model = ModelProfile::ncm(26);
        let plan = plan_fine_grained(&cluster(), &model, PlanOptions::default()).expect("plan");
        assert!(
            plan.granularity.is_fine(),
            "se eligió {} pese al desbordamiento",
            plan.granularity.as_str()
        );
        assert!(
            plan.cost.spill_ms < 26.0 * SPILL_MS_PER_LAYER,
            "el plan elegido no redujo el desbordamiento"
        );
    }

    #[test]
    fn coarse_granularity_wins_when_the_model_fits() {
        // Un modelo diminuto cabe de sobra: partir sólo añadiría barreras.
        let model = ModelProfile::ncm(4);
        let plan = plan_fine_grained(&cluster(), &model, PlanOptions::default()).expect("plan");
        assert_eq!(plan.granularity, Granularity::Layer);
        assert_eq!(plan.cost.sync_ms, 0.0);
    }

    #[test]
    fn partitions_are_ordered_as_a_pipeline() {
        let model = ModelProfile::ncm(10);
        let plan = plan_fine_grained(&cluster(), &model, PlanOptions::default()).expect("plan");
        let mut previous = 0_u32;
        for partition in &plan.partitions {
            assert!(
                partition.layer >= previous,
                "las capas deben ir en orden ascendente"
            );
            previous = partition.layer;
        }
        let pipeline = plan.pipeline();
        assert_ne!(pipeline.len(), 0);
        assert_eq!(
            pipeline.len(),
            plan.load.values().filter(|load| **load > 0.0).count()
        );
    }

    #[test]
    fn stability_rejects_a_saturated_pipeline() {
        let model = ModelProfile::ncm(24);
        let plan = plan_fine_grained(
            &cluster(),
            &model,
            PlanOptions::default()
                .with_granularity(Granularity::Layer)
                .with_request_rate(10_000.0),
        )
        .expect("plan");
        assert!(!lyapunov_stability_check(&plan));
        assert!(
            plan.bottleneck()
                .is_some_and(|(_, utilization)| utilization > 1.0)
        );
    }

    #[test]
    fn stability_accepts_a_relaxed_pipeline() {
        let model = ModelProfile::ncm(12);
        let plan = plan_fine_grained(
            &cluster(),
            &model,
            PlanOptions::default().with_request_rate(1.0),
        )
        .expect("plan");
        assert!(lyapunov_stability_check(&plan));
    }

    #[test]
    fn sustainable_rate_reports_the_bottleneck() {
        let model = ModelProfile::ncm(12);
        let plan = plan_fine_grained(
            &cluster(),
            &model,
            PlanOptions::default().with_request_rate(2.0),
        )
        .expect("plan");
        let rate = sustainable_rate(&plan);
        assert!(rate > 0.0, "la tasa sostenible debe ser positiva");
        // Subir la llegada hasta justo por encima de la sostenible debe romper.
        let strained = plan_fine_grained(
            &cluster(),
            &model,
            PlanOptions::default().with_request_rate(rate * 1.1),
        )
        .expect("plan");
        assert!(!lyapunov_stability_check(&strained));
    }

    #[test]
    fn network_hops_cost_proportionally() {
        let model = ModelProfile::ncm(12);
        let cheap = plan_fine_grained(
            &cluster(),
            &model,
            PlanOptions::default()
                .with_granularity(Granularity::Layer)
                .with_hop_ms(0.1),
        )
        .expect("plan");
        let expensive = plan_fine_grained(
            &cluster(),
            &model,
            PlanOptions::default()
                .with_granularity(Granularity::Layer)
                .with_hop_ms(5.0),
        )
        .expect("plan");
        assert!(expensive.cost.network_ms > cheap.cost.network_ms);
    }

    #[test]
    fn energy_scales_with_tokens() {
        let model = ModelProfile::ncm(12);
        let few = plan_fine_grained(
            &cluster(),
            &model,
            PlanOptions {
                tokens: 64,
                ..PlanOptions::default()
            },
        )
        .expect("plan");
        let many = plan_fine_grained(
            &cluster(),
            &model,
            PlanOptions {
                tokens: 512,
                ..PlanOptions::default()
            },
        )
        .expect("plan");
        assert!(many.cost.energy_j > few.cost.energy_j);
    }

    #[test]
    fn single_node_plan_is_stable_and_complete() {
        let model = ModelProfile::ncm(6);
        let plan = plan_fine_grained(&[gpu()], &model, PlanOptions::default()).expect("plan");
        assert!(plan.covers_model(&model));
        assert_eq!(plan.pipeline(), vec!["gpu".to_owned()]);
        assert_eq!(plan.cost.network_ms, 0.0);
    }

    #[test]
    fn rejects_degenerate_inputs() {
        let model = ModelProfile::ncm(6);
        assert!(matches!(
            plan_fine_grained(&[], &model, PlanOptions::default()),
            Err(ShardingError::NoNodes)
        ));
        let bad = ModelProfile {
            model_id: String::new(),
            ..model.clone()
        };
        assert!(matches!(
            plan_fine_grained(&cluster(), &bad, PlanOptions::default()),
            Err(ShardingError::InvalidConfig(_))
        ));
    }

    #[test]
    fn plan_is_deterministic() {
        let model = ModelProfile::ncm(20);
        let first = plan_fine_grained(&cluster(), &model, PlanOptions::default()).expect("plan");
        let second = plan_fine_grained(&cluster(), &model, PlanOptions::default()).expect("plan");
        assert_eq!(first, second);
    }

    #[test]
    fn llama_profile_plans_without_panicking() {
        let model = ModelProfile::llama_7b();
        let plan = plan_fine_grained(&cluster(), &model, PlanOptions::default()).expect("plan");
        assert!(plan.covers_model(&model));
        assert!(plan.cost.latency_ms > 0.0);
        assert_eq!(plan.model_id, "llama-7b");
    }

    #[test]
    fn throughput_and_capacity_follow_the_profile() {
        assert!(node_throughput(&gpu()) > node_throughput(&laptop()));
        assert!(node_capacity(&gpu()) > node_capacity(&mini()));
        // Sin VRAM ni NPU, un nodo sigue teniendo capacidad por RAM.
        let bare = NodeProfile::new("bare", 0.0, 8.0);
        assert!(node_capacity(&bare) > 0.0);
        assert!(node_throughput(&bare) >= 0.5);
    }
}
