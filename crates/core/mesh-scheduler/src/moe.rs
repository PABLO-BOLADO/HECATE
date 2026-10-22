//! Sharding de modelos de mezcla de expertos con **cero tráfico de inferencia**
//! entre nodos.
//!
//! # La idea
//!
//! Un modelo MoE no necesita partirse por capas. El tronco (atención,
//! normalizaciones, embeddings) es el mismo para todos los tokens; lo que cambia
//! es qué expertos se activan. Por eso la estrategia dominante es **replicar el
//! tronco completo en cada nodo y repartir sólo los expertos**: cada nodo
//! ejecuta su propio servidor de inferencia y una sesión queda fijada a un nodo,
//! de modo que no hay ni un byte de activaciones cruzando la red durante la
//! generación.
//!
//! Es el diseño que valida Mesh-LLM y el que convierte a HECATE en un sistema
//! multi-paradigma:
//!
//! | Modelo | Paradigma | Tráfico por token |
//! |---|---|---|
//! | denso (NCM, LLaMA) | pipeline por capas / sub-bloques | sí, un salto por etapa |
//! | MoE (Mixtral, Qwen-MoE, OLMoE) | tronco replicado + expertos repartidos | **cero** |
//!
//! # El precio
//!
//! Replicar el tronco cuesta memoria: en un modelo con `L` capas y `E` expertos
//! por capa, cada nodo paga el tronco completo más su parte de expertos. Con
//! troncos grandes y muchos nodos eso puede no caber, y el planificador lo
//! detecta y devuelve error en vez de generar un plan que falle en ejecución.
//!
//! # Sesiones
//!
//! [`route_session`] usa un *hash* FNV-1a de 64 bits, determinista y estable
//! entre procesos y máquinas: la misma sesión cae siempre en el mismo nodo, lo
//! que permite caché de contexto local sin coordinación.

use std::collections::{BTreeMap, BTreeSet};

use serde::Serialize;

use crate::error::ShardingError;
use crate::profile::NodeProfile;

/// Bytes por gibibyte, para convertir los perfiles de nodo a memoria.
pub const BYTES_PER_GIB: f64 = 1_073_741_824.0;

/// Descripción de un modelo MoE, sin depender del framework.
#[derive(Debug, Clone, PartialEq, Serialize)]
pub struct MoEProfile {
    /// Identificador del modelo.
    pub model_id: String,
    /// Capas con expertos.
    pub layers: u32,
    /// Expertos por capa.
    pub experts_per_layer: u32,
    /// Expertos activos por token (*top-k*). No cambia el reparto, pero sí el
    /// coste de cómputo, y se publica en el plan para el enrutador.
    pub active_experts: u32,
    /// Bytes del tronco replicado (atención + embeddings + normas).
    pub trunk_bytes: u64,
    /// Bytes de un experto.
    pub expert_bytes: u64,
}

impl MoEProfile {
    /// Construye y valida el perfil.
    ///
    /// # Errors
    ///
    /// Devuelve [`ShardingError::InvalidConfig`] si algún campo obligatorio es
    /// cero o inconsistente.
    pub fn new(
        model_id: impl Into<String>,
        layers: u32,
        experts_per_layer: u32,
        active_experts: u32,
        trunk_bytes: u64,
        expert_bytes: u64,
    ) -> Result<Self, ShardingError> {
        let profile = Self {
            model_id: model_id.into(),
            layers,
            experts_per_layer,
            active_experts,
            trunk_bytes,
            expert_bytes,
        };
        profile.validate()?;
        Ok(profile)
    }

    /// Perfil aproximado de OLMoE-1B-7B: 16 capas, 64 expertos por capa, 8
    /// activos.
    #[must_use]
    pub fn olmoe() -> Self {
        Self {
            model_id: "olmoe-1b-7b".to_owned(),
            layers: 16,
            experts_per_layer: 64,
            active_experts: 8,
            trunk_bytes: 120 * 1024 * 1024,
            expert_bytes: 7 * 1024 * 1024,
        }
    }

    /// Perfil aproximado de Mixtral-8x7B: 32 capas, 8 expertos por capa, 2
    /// activos.
    #[must_use]
    pub fn mixtral() -> Self {
        Self {
            model_id: "mixtral-8x7b".to_owned(),
            layers: 32,
            experts_per_layer: 8,
            active_experts: 2,
            trunk_bytes: 900 * 1024 * 1024,
            expert_bytes: 1_500 * 1024 * 1024,
        }
    }

    /// Valida el perfil.
    ///
    /// # Errors
    ///
    /// Devuelve [`ShardingError::InvalidConfig`] si el perfil es degenerado.
    pub fn validate(&self) -> Result<(), ShardingError> {
        if self.model_id.trim().is_empty() {
            return Err(ShardingError::InvalidConfig(
                "el modelo MoE necesita un identificador".to_owned(),
            ));
        }
        if self.layers == 0 || self.experts_per_layer == 0 {
            return Err(ShardingError::InvalidConfig(
                "un modelo MoE necesita capas y expertos".to_owned(),
            ));
        }
        if self.active_experts == 0 || self.active_experts > self.experts_per_layer {
            return Err(ShardingError::InvalidConfig(
                "los expertos activos deben estar entre 1 y el total por capa".to_owned(),
            ));
        }
        if self.trunk_bytes == 0 || self.expert_bytes == 0 {
            return Err(ShardingError::InvalidConfig(
                "el tronco y los expertos deben ocupar memoria".to_owned(),
            ));
        }
        Ok(())
    }

    /// Expertos totales del modelo.
    #[must_use]
    pub fn total_experts(&self) -> u64 {
        u64::from(self.layers) * u64::from(self.experts_per_layer)
    }

    /// Memoria necesaria si un solo nodo alojara el modelo entero.
    #[must_use]
    pub fn full_footprint_bytes(&self) -> u64 {
        self.trunk_bytes.saturating_add(
            u64::from(self.layers) * u64::from(self.experts_per_layer) * self.expert_bytes,
        )
    }
}

/// Un experto concreto de una capa concreta.
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Serialize)]
pub struct ExpertSlot {
    /// Capa del transformer.
    pub layer: u32,
    /// Índice del experto dentro de la capa.
    pub expert: u32,
}

impl ExpertSlot {
    /// Construye la referencia al experto.
    #[must_use]
    pub const fn new(layer: u32, expert: u32) -> Self {
        Self { layer, expert }
    }
}

/// Estado de un nodo dentro del plan MoE.
#[derive(Debug, Clone, PartialEq, Serialize)]
pub struct MoENode {
    /// Identificador del nodo.
    pub node_id: String,
    /// Expertos alojados, en orden ascendente.
    pub experts: Vec<ExpertSlot>,
    /// Siempre `true` en un plan válido: sin tronco completo no hay servicio
    /// local. Se expone para poder auditar el plan.
    pub holds_trunk: bool,
    /// Memoria ocupada por tronco + expertos.
    pub footprint_bytes: u64,
    /// Memoria disponible en el nodo.
    pub capacity_bytes: u64,
}

impl MoENode {
    /// `true` si el nodo tiene al menos un experto.
    #[must_use]
    pub fn is_active(&self) -> bool {
        !self.experts.is_empty()
    }

    /// Utilización de memoria del nodo, en tanto por uno.
    #[must_use]
    pub fn memory_utilization(&self) -> f64 {
        if self.capacity_bytes == 0 {
            return 1.0;
        }
        self.footprint_bytes as f64 / self.capacity_bytes as f64
    }
}

/// Plan de reparto de expertos.
#[derive(Debug, Clone, PartialEq, Serialize)]
pub struct MoEShardPlan {
    /// Modelo repartido.
    pub model_id: String,
    /// Nodos con tronco y su parte de expertos.
    pub nodes: Vec<MoENode>,
    /// Cuántos nodos alojan cada experto.
    pub overlap: u32,
    /// Expertos con al menos un dueño.
    pub covered_experts: u64,
    /// Total de expertos del modelo.
    pub total_experts: u64,
    /// `true` si el reparto está equilibrado (diferencia ≤ 1 experto).
    pub balanced: bool,
}

impl MoEShardPlan {
    /// Nodos que alojan el experto indicado.
    #[must_use]
    pub fn hosts(&self, slot: ExpertSlot) -> Vec<&str> {
        self.nodes
            .iter()
            .filter(|node| node.experts.contains(&slot))
            .map(|node| node.node_id.as_str())
            .collect()
    }

    /// Nodos activos del plan.
    #[must_use]
    pub fn active_nodes(&self) -> Vec<&MoENode> {
        self.nodes.iter().filter(|node| node.is_active()).collect()
    }

    /// Utilización de memoria máxima entre los nodos, en tanto por uno.
    #[must_use]
    pub fn peak_memory_utilization(&self) -> f64 {
        self.nodes
            .iter()
            .map(MoENode::memory_utilization)
            .fold(0.0_f64, f64::max)
    }

    /// Tráfico de activaciones por token entre nodos, en bytes.
    ///
    /// Es **cero por construcción**: cada nodo aloja el tronco completo y las
    /// sesiones se fijan a un nodo, así que la generación no cruza la red. El
    /// plan sólo es válido si todos los nodos tienen el tronco; de ahí que este
    /// valor no sea una promesa sino una consecuencia verificable de
    /// [`Self::validate`].
    #[must_use]
    pub const fn per_token_cross_node_traffic() -> u64 {
        0
    }

    /// Comprueba las invariantes del plan.
    ///
    /// # Errors
    ///
    /// Devuelve [`ShardingError::InvalidPlan`] si un nodo no tiene el tronco, si
    /// algún experto quedó sin dueño o si un nodo excede su memoria.
    pub fn validate(&self, model: &MoEProfile) -> Result<(), ShardingError> {
        if self.nodes.is_empty() {
            return Err(ShardingError::InvalidPlan(
                "el plan MoE no tiene nodos".to_owned(),
            ));
        }
        for node in &self.nodes {
            if !node.holds_trunk {
                return Err(ShardingError::InvalidPlan(format!(
                    "el nodo {} no replica el tronco: sin él no puede servir",
                    node.node_id
                )));
            }
            if node.footprint_bytes > node.capacity_bytes {
                return Err(ShardingError::InvalidPlan(format!(
                    "el nodo {} ocupa {} bytes y sólo caben {}",
                    node.node_id, node.footprint_bytes, node.capacity_bytes
                )));
            }
        }
        for layer in 0..model.layers {
            for expert in 0..model.experts_per_layer {
                if self.hosts(ExpertSlot::new(layer, expert)).is_empty() {
                    return Err(ShardingError::InvalidPlan(format!(
                        "el experto {expert} de la capa {layer} no tiene dueño"
                    )));
                }
            }
        }
        Ok(())
    }

    /// Nodos ordenados por identificador, para publicar el plan sin ruido.
    #[must_use]
    pub fn node_ids(&self) -> Vec<&str> {
        let mut identifiers: Vec<&str> = self
            .nodes
            .iter()
            .map(|node| node.node_id.as_str())
            .collect();
        identifiers.sort_unstable();
        identifiers
    }
}

/// Opciones del reparto MoE.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize)]
pub struct MoEOptions {
    /// Cuántos nodos deben alojar cada experto. `1` maximiza la memoria útil;
    /// valores mayores dan tolerancia a fallos a cambio de duplicar expertos.
    pub overlap: u32,
}

impl Default for MoEOptions {
    fn default() -> Self {
        Self { overlap: 1 }
    }
}

impl MoEOptions {
    /// Fija el solapamiento (se recorta al número de nodos).
    #[must_use]
    pub const fn with_overlap(mut self, overlap: u32) -> Self {
        self.overlap = overlap;
        self
    }
}

/// Memoria disponible de un nodo, en bytes.
///
/// Suma VRAM y RAM: en un MoE los expertos pueden vivir en memoria del sistema
/// (es justo lo que hace viable un modelo de 7B activos en 6 GB de VRAM).
#[must_use]
pub fn node_capacity_bytes(profile: &NodeProfile) -> u64 {
    let gib = profile.vram_gb + profile.ram_gb;
    // Se deja un 15 % de margen para el runtime, el tokenizador y el contexto.
    (gib * BYTES_PER_GIB * 0.85).max(0.0) as u64
}

/// Hash FNV-1a de 64 bits.
///
/// Se usa FNV por ser determinista, sin dependencias y estable entre plataformas
/// y versiones: el mismo `session_id` cae en el mismo nodo hoy y dentro de un
/// año, que es lo que permite cachear contexto localmente.
#[must_use]
pub fn stable_hash(value: &str) -> u64 {
    let mut hash: u64 = 0xcbf2_9ce4_8422_2325;
    for byte in value.as_bytes() {
        hash ^= u64::from(*byte);
        hash = hash.wrapping_mul(0x0000_0100_0000_01b3);
    }
    hash
}

/// Reparte los expertos entre los nodos replicando el tronco en todos.
///
/// # Errors
///
/// * [`ShardingError::NoNodes`] si no hay nodos.
/// * [`ShardingError::InvalidConfig`] si el perfil es degenerado.
/// * [`ShardingError::InsufficientCapacity`] si el tronco no cabe en ningún
///   nodo, o si algún experto no cabe en ninguno tras replicar el tronco.
pub fn plan_moe_experts(
    model: &MoEProfile,
    nodes: &[NodeProfile],
    options: MoEOptions,
) -> Result<MoEShardPlan, ShardingError> {
    model.validate()?;
    if nodes.is_empty() {
        return Err(ShardingError::NoNodes);
    }
    for node in nodes {
        node.validate()?;
    }

    let capacities: Vec<u64> = nodes.iter().map(node_capacity_bytes).collect();
    // Sólo los nodos que pueden alojar el tronco entran en el reparto.
    let eligible: Vec<usize> = (0..nodes.len())
        .filter(|index| capacities[*index] >= model.trunk_bytes)
        .collect();
    if eligible.is_empty() {
        let best = capacities.iter().copied().max().unwrap_or(0);
        return Err(ShardingError::InsufficientCapacity(format!(
            "el tronco de {} ocupa {} bytes y el nodo con más memoria tiene {}",
            model.model_id, model.trunk_bytes, best
        )));
    }

    let overlap = options
        .overlap
        .max(1)
        .min(u32::try_from(eligible.len()).unwrap_or(1));
    let mut experts_per_node: BTreeMap<usize, Vec<ExpertSlot>> = BTreeMap::new();
    let mut used: Vec<u64> = capacities.clone();
    for index in &eligible {
        experts_per_node.insert(*index, Vec::new());
        used[*index] = capacities[*index].saturating_sub(model.trunk_bytes);
    }

    let mut covered = 0_u64;
    let total = model.total_experts();
    // El reparto de expertos es round-robin, no por hash: la colocación debe quedar
    // equilibrada al experto, mientras que el hash se reserva para fijar sesiones
    // (donde lo que importa es la estabilidad, no el empate exacto).
    let stride = eligible
        .len()
        .div_ceil(usize::try_from(overlap).unwrap_or(1))
        .max(1);
    let mut slot_index = 0_usize;
    for layer in 0..model.layers {
        for expert in 0..model.experts_per_layer {
            let slot = ExpertSlot::new(layer, expert);
            let anchor = slot_index % eligible.len();
            slot_index = slot_index.wrapping_add(1);
            let mut placed = 0_u32;
            for round in 0..eligible.len() {
                if placed >= overlap {
                    break;
                }
                let target = eligible[(anchor + round * stride) % eligible.len()];
                if used[target] < model.expert_bytes {
                    continue;
                }
                used[target] -= model.expert_bytes;
                if let Some(list) = experts_per_node.get_mut(&target) {
                    list.push(slot);
                }
                placed += 1;
            }
            if placed == 0 {
                return Err(ShardingError::InsufficientCapacity(format!(
                    "el experto {expert} de la capa {layer} no cabe en ningún nodo con el tronco replicado"
                )));
            }
            covered += 1;
        }
    }

    let mut plan_nodes = Vec::with_capacity(eligible.len());
    for index in &eligible {
        let mut experts = experts_per_node.remove(index).unwrap_or_default();
        experts.sort_unstable();
        let footprint = model
            .trunk_bytes
            .saturating_add(model.expert_bytes.saturating_mul(experts.len() as u64));
        plan_nodes.push(MoENode {
            node_id: nodes[*index].node_id.clone(),
            experts,
            holds_trunk: true,
            footprint_bytes: footprint,
            capacity_bytes: capacities[*index],
        });
    }

    let counts: Vec<usize> = plan_nodes.iter().map(|node| node.experts.len()).collect();
    let balanced = match (counts.iter().min(), counts.iter().max()) {
        (Some(minimum), Some(maximum)) => maximum.saturating_sub(*minimum) <= 1,
        _ => false,
    };

    let plan = MoEShardPlan {
        model_id: model.model_id.clone(),
        nodes: plan_nodes,
        overlap,
        covered_experts: covered,
        total_experts: total,
        balanced,
    };
    plan.validate(model)?;
    Ok(plan)
}

/// Elige el nodo que atiende una sesión, por hash determinista.
///
/// # Errors
///
/// Devuelve [`ShardingError::NoNodes`] si el plan no tiene nodos activos.
pub fn route_session(session_id: &str, plan: &MoEShardPlan) -> Result<String, ShardingError> {
    let active: Vec<&MoENode> = plan.active_nodes();
    if active.is_empty() {
        return Err(ShardingError::NoNodes);
    }
    let index = usize::try_from(stable_hash(session_id)).unwrap_or(0) % active.len();
    Ok(active[index].node_id.clone())
}

/// Reparte un conjunto de sesiones y devuelve cuántas caen en cada nodo.
///
/// Sirve para verificar empíricamente que el hash no concentra sesiones en un
/// nodo, que es el riesgo real de cualquier enrutamiento por hash.
#[must_use]
pub fn distribute_sessions<'a, I>(sessions: I, plan: &MoEShardPlan) -> BTreeMap<String, usize>
where
    I: IntoIterator<Item = &'a str>,
{
    let mut histogram: BTreeMap<String, usize> = BTreeMap::new();
    for node in plan.active_nodes() {
        histogram.insert(node.node_id.clone(), 0);
    }
    for session in sessions {
        if let Ok(node) = route_session(session, plan) {
            *histogram.entry(node).or_insert(0) += 1;
        }
    }
    histogram
}

/// Expertos distintos alojados en el plan, útil para auditar solapamiento.
#[must_use]
pub fn unique_experts(plan: &MoEShardPlan) -> usize {
    let mut seen: BTreeSet<ExpertSlot> = BTreeSet::new();
    for node in &plan.nodes {
        for slot in &node.experts {
            seen.insert(*slot);
        }
    }
    seen.len()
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

    fn big() -> NodeProfile {
        NodeProfile::new("gpu", 6.0, 32.0)
    }

    fn medium() -> NodeProfile {
        NodeProfile::new("laptop", 4.0, 16.0)
    }

    fn cluster() -> Vec<NodeProfile> {
        vec![big(), medium()]
    }

    #[test]
    fn trunk_is_replicated_on_every_node() {
        let model = MoEProfile::olmoe();
        let plan = plan_moe_experts(&model, &cluster(), MoEOptions::default()).expect("plan");
        assert_eq!(plan.nodes.len(), 2);
        assert!(plan.nodes.iter().all(|node| node.holds_trunk));
        assert_eq!(MoEShardPlan::per_token_cross_node_traffic(), 0);
    }

    #[test]
    fn every_expert_has_an_owner() {
        let model = MoEProfile::olmoe();
        let plan = plan_moe_experts(&model, &cluster(), MoEOptions::default()).expect("plan");
        assert_eq!(plan.covered_experts, model.total_experts());
        for layer in 0..model.layers {
            for expert in 0..model.experts_per_layer {
                assert!(
                    !plan.hosts(ExpertSlot::new(layer, expert)).is_empty(),
                    "capa {layer} experto {expert} sin dueño"
                );
            }
        }
        plan.validate(&model).expect("plan válido");
    }

    #[test]
    fn experts_are_spread_and_balanced() {
        let model = MoEProfile::olmoe();
        let plan = plan_moe_experts(&model, &cluster(), MoEOptions::default()).expect("plan");
        assert!(plan.balanced, "el reparto no está equilibrado");
        assert_eq!(unique_experts(&plan), model.total_experts() as usize);
        let total: usize = plan.nodes.iter().map(|node| node.experts.len()).sum();
        assert_eq!(total, model.total_experts() as usize);
    }

    #[test]
    fn overlap_places_each_expert_on_several_nodes() {
        let model = MoEProfile::olmoe();
        let plan = plan_moe_experts(&model, &cluster(), MoEOptions::default().with_overlap(2))
            .expect("plan");
        assert_eq!(plan.overlap, 2);
        for slot in [
            ExpertSlot::new(0, 0),
            ExpertSlot::new(7, 13),
            ExpertSlot::new(15, 63),
        ] {
            assert_eq!(
                plan.hosts(slot).len(),
                2,
                "el solapamiento 2 debía replicar el experto {slot:?}"
            );
        }
    }

    #[test]
    fn overlap_is_clamped_to_the_node_count() {
        let model = MoEProfile::olmoe();
        let plan = plan_moe_experts(&model, &cluster(), MoEOptions::default().with_overlap(9))
            .expect("plan");
        assert_eq!(plan.overlap, 2);
    }

    #[test]
    fn session_routing_is_deterministic_and_stable() {
        let model = MoEProfile::olmoe();
        let plan = plan_moe_experts(&model, &cluster(), MoEOptions::default()).expect("plan");
        let first = route_session("sesion-42", &plan).expect("ruta");
        let second = route_session("sesion-42", &plan).expect("ruta");
        assert_eq!(first, second);
        // El mismo hash debe valer entre planes equivalentes.
        let rebuilt = plan_moe_experts(&model, &cluster(), MoEOptions::default()).expect("plan");
        assert_eq!(route_session("sesion-42", &rebuilt).expect("ruta"), first);
    }

    #[test]
    fn sessions_do_not_pile_up_on_one_node() {
        let model = MoEProfile::olmoe();
        let plan = plan_moe_experts(&model, &cluster(), MoEOptions::default()).expect("plan");
        let sessions: Vec<String> = (0..2_000).map(|index| format!("s-{index}")).collect();
        let histogram = distribute_sessions(sessions.iter().map(String::as_str), &plan);
        assert_eq!(histogram.len(), 2);
        for (node, count) in &histogram {
            assert!(
                *count > 500,
                "el nodo {node} sólo recibió {count} de 2000 sesiones: el hash concentra"
            );
        }
    }

    #[test]
    fn hash_is_stable_across_calls() {
        assert_eq!(stable_hash("hecate"), stable_hash("hecate"));
        assert_ne!(stable_hash("hecate"), stable_hash("hecate2"));
    }

    #[test]
    fn memory_footprint_respects_capacity() {
        let model = MoEProfile::olmoe();
        let plan = plan_moe_experts(&model, &cluster(), MoEOptions::default()).expect("plan");
        for node in &plan.nodes {
            assert!(node.footprint_bytes <= node.capacity_bytes);
            assert!(node.memory_utilization() <= 1.0);
        }
        assert!(plan.peak_memory_utilization() > 0.0);
    }

    #[test]
    fn rejects_when_the_trunk_does_not_fit_anywhere() {
        let model = MoEProfile {
            trunk_bytes: 64 * 1024 * 1024 * 1024,
            ..MoEProfile::olmoe()
        };
        match plan_moe_experts(&model, &cluster(), MoEOptions::default()) {
            Err(ShardingError::InsufficientCapacity(message)) => {
                assert!(message.contains("tronco"), "{message}");
            }
            other => panic!("se esperaba InsufficientCapacity, llegó {other:?}"),
        }
    }

    #[test]
    fn rejects_experts_that_fit_nowhere() {
        let model = MoEProfile {
            expert_bytes: 48 * 1024 * 1024 * 1024,
            ..MoEProfile::olmoe()
        };
        match plan_moe_experts(&model, &cluster(), MoEOptions::default()) {
            Err(ShardingError::InsufficientCapacity(message)) => {
                assert!(message.contains("experto"), "{message}");
            }
            other => panic!("se esperaba InsufficientCapacity, llegó {other:?}"),
        }
    }

    #[test]
    fn rejects_degenerate_profiles() {
        let model = MoEProfile::olmoe();
        assert!(matches!(
            plan_moe_experts(&model, &[], MoEOptions::default()),
            Err(ShardingError::NoNodes)
        ));
        let bad = MoEProfile {
            active_experts: 0,
            ..MoEProfile::olmoe()
        };
        assert!(bad.validate().is_err());
        let bad = MoEProfile {
            active_experts: 999,
            ..MoEProfile::olmoe()
        };
        assert!(bad.validate().is_err());
    }

    #[test]
    fn validate_catches_a_plan_without_trunk() {
        let model = MoEProfile::olmoe();
        let mut plan = plan_moe_experts(&model, &cluster(), MoEOptions::default()).expect("plan");
        plan.nodes[0].holds_trunk = false;
        assert!(matches!(
            plan.validate(&model),
            Err(ShardingError::InvalidPlan(_))
        ));
    }

    #[test]
    fn validate_catches_an_orphan_expert() {
        let model = MoEProfile {
            layers: 2,
            experts_per_layer: 2,
            active_experts: 1,
            ..MoEProfile::olmoe()
        };
        let mut plan = plan_moe_experts(&model, &cluster(), MoEOptions::default()).expect("plan");
        for node in &mut plan.nodes {
            node.experts.retain(|slot| *slot != ExpertSlot::new(0, 0));
        }
        assert!(matches!(
            plan.validate(&model),
            Err(ShardingError::InvalidPlan(_))
        ));
    }

    #[test]
    fn full_footprint_matches_the_sum_of_parts() {
        let model = MoEProfile::olmoe();
        assert_eq!(
            model.full_footprint_bytes(),
            model.trunk_bytes + model.total_experts() * model.expert_bytes
        );
        let plan = plan_moe_experts(&model, &cluster(), MoEOptions::default()).expect("plan");
        // El tronco se paga UNA vez por nodo: replicarlo es el precio de no tener
        // tráfico de activaciones.
        let distributed: u64 = plan
            .nodes
            .iter()
            .map(|node| model.trunk_bytes + node.experts.len() as u64 * model.expert_bytes)
            .sum();
        let expected = model.trunk_bytes * plan.nodes.len() as u64
            + model.total_experts() * model.expert_bytes;
        assert_eq!(distributed, expected);
    }

    #[test]
    fn mixtral_does_not_fit_a_two_node_cluster_and_says_so() {
        // Es el resultado honesto: 32 capas × 8 expertos × 1.5 GB son 384 GB de
        // expertos. Repartirlos en dos nodos domésticos no cabe, y el planificador
        // debe decirlo en lugar de generar un plan que reviente al cargar.
        let model = MoEProfile::mixtral();
        let nodes = vec![
            NodeProfile::new("workstation", 24.0, 128.0),
            NodeProfile::new("server", 16.0, 256.0),
        ];
        match plan_moe_experts(&model, &nodes, MoEOptions::default()) {
            Err(ShardingError::InsufficientCapacity(message)) => {
                assert!(message.contains("experto"), "{message}");
            }
            other => panic!("se esperaba InsufficientCapacity, llegó {other:?}"),
        }
    }

    #[test]
    fn a_moe_that_fits_is_planned_across_heterogeneous_nodes() {
        // OLMoE (112 MB de tronco, 1 GB de expertos) sí cabe en un clúster real.
        let model = MoEProfile::olmoe();
        let nodes = vec![
            NodeProfile::new("workstation", 24.0, 64.0),
            NodeProfile::new("laptop", 6.0, 16.0),
        ];
        let plan = plan_moe_experts(&model, &nodes, MoEOptions::default()).expect("plan");
        assert_eq!(plan.nodes.len(), 2);
        assert_eq!(plan.covered_experts, model.total_experts());
        plan.validate(&model).expect("plan válido");
        assert!(plan.peak_memory_utilization() <= 1.0);
    }

    #[test]
    fn session_routing_rejects_an_empty_plan() {
        let plan = MoEShardPlan {
            model_id: "vacio".to_owned(),
            nodes: Vec::new(),
            overlap: 1,
            covered_experts: 0,
            total_experts: 0,
            balanced: false,
        };
        assert!(matches!(
            route_session("x", &plan),
            Err(ShardingError::NoNodes)
        ));
    }
}
