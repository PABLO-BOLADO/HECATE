//! Reparto ponderado de capas y mapa de redundancia.

use std::collections::BTreeMap;

use crate::{
    capacity::NodeCapacity,
    error::ShardingError,
    plan::{LayerRange, ShardingPlan, merge_ranges},
    weights::CapacityWeights,
};

/// Opciones del reparto de capas.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct AssignOptions {
    /// Pesos de la puntuación de capacidad.
    pub weights: CapacityWeights,
    /// Capas mínimas por nodo; 0 permite nodos espectadores.
    pub min_layers_per_node: u32,
    /// Fracción inicial del modelo a replicar en los nodos más ligeros (0 desactiva).
    pub replicate_head_ratio: f64,
    /// Número de nodos que guardarán la réplica; `None` = automático.
    pub replica_count: Option<usize>,
}

impl Default for AssignOptions {
    fn default() -> Self {
        Self {
            weights: CapacityWeights::default(),
            min_layers_per_node: 1,
            replicate_head_ratio: 0.25,
            replica_count: None,
        }
    }
}

impl AssignOptions {
    /// Configuración sin réplicas (útil para clústeres homogéneos y para tests).
    #[must_use]
    pub const fn without_replicas() -> Self {
        Self {
            weights: CapacityWeights::DEFAULT,
            min_layers_per_node: 1,
            replicate_head_ratio: 0.0,
            replica_count: None,
        }
    }
}

/// Reparte las capas de un modelo NCM entre los nodos del clúster.
///
/// El reparto es proporcional a la puntuación de capacidad y se asigna en **bloques
/// contiguos** en orden de capacidad descendente: el nodo más potente arranca el
/// pipeline y el más ligero lo cierra. Después se replica la cabeza (las primeras
/// `replicate_head_ratio` capas) en los nodos más ligeros que no la posean.
///
/// # Errors
/// Devuelve [`ShardingError`] si no hay nodos, hay identificadores duplicados, el
/// mínimo de capas no cabe o la fracción de cabeza es inválida.
pub fn assign_layers(
    nodes: &[NodeCapacity],
    total_layers: u32,
    options: AssignOptions,
) -> Result<ShardingPlan, ShardingError> {
    if nodes.is_empty() {
        return Err(ShardingError::NoNodes);
    }
    if total_layers == 0 {
        return Err(ShardingError::NoLayers);
    }
    if !(0.0..1.0).contains(&options.replicate_head_ratio) {
        return Err(ShardingError::InvalidHeadRatio);
    }
    let mut seen: Vec<&str> = nodes.iter().map(|node| node.node_id.as_str()).collect();
    seen.sort_unstable();
    for pair in seen.windows(2) {
        if pair[0] == pair[1] {
            return Err(ShardingError::DuplicateNode(pair[0].to_owned()));
        }
    }
    if u32::try_from(nodes.len()).unwrap_or(u32::MAX) * options.min_layers_per_node > total_layers {
        return Err(ShardingError::MinimumTooLarge {
            nodes: nodes.len(),
            minimum: options.min_layers_per_node,
            total: total_layers,
        });
    }

    let weights = options.weights.normalized()?;
    let mut scores: BTreeMap<String, f64> = BTreeMap::new();
    for node in nodes {
        node.validate()?;
        scores.insert(node.node_id.clone(), node.score_with(weights, true));
    }

    let mut counts = largest_remainder(&scores, total_layers)?;
    enforce_minimum(&mut counts, options.min_layers_per_node, total_layers)?;

    // Orden por capacidad descendente; empate por identificador (determinismo).
    let mut ordered: Vec<&NodeCapacity> = nodes.iter().collect();
    ordered.sort_by(|left, right| {
        let left_score = scores[&left.node_id];
        let right_score = scores[&right.node_id];
        right_score
            .total_cmp(&left_score)
            .then_with(|| left.node_id.cmp(&right.node_id))
    });

    let mut assignments: BTreeMap<String, Vec<LayerRange>> = nodes
        .iter()
        .map(|node| (node.node_id.clone(), Vec::new()))
        .collect();
    let mut primary_owner: BTreeMap<u32, String> = BTreeMap::new();
    let mut cursor = 0_u32;
    for node in &ordered {
        let count = counts[&node.node_id];
        if count == 0 {
            continue;
        }
        let range = LayerRange::new(cursor, cursor + count - 1)?;
        for layer in range.first..=range.last {
            primary_owner.insert(layer, node.node_id.clone());
        }
        assignments
            .entry(node.node_id.clone())
            .or_default()
            .push(range);
        cursor += count;
    }
    if cursor != total_layers {
        return Err(ShardingError::Unassignable(format!(
            "el reparto cubrió {cursor} de {total_layers} capas"
        )));
    }

    // Réplica de la cabeza en los nodos más ligeros que no la posean.
    let mut head_layers: Option<LayerRange> = None;
    let mut replica_holders: Vec<String> = Vec::new();
    if nodes.len() > 1 && options.replicate_head_ratio > 0.0 {
        #[allow(clippy::cast_possible_truncation, clippy::cast_sign_loss)]
        let mut head_size =
            ((f64::from(total_layers) * options.replicate_head_ratio).round()) as u32;
        head_size = head_size.max(1).min(total_layers - 1);
        let head = LayerRange::new(0, head_size - 1)?;
        let wanted = options
            .replica_count
            .unwrap_or_else(|| (nodes.len() / 3).max(1));
        let head_owners: Vec<String> = (0..=head.last)
            .filter_map(|layer| primary_owner.get(&layer).cloned())
            .collect();

        let mut candidates: Vec<&&NodeCapacity> = ordered
            .iter()
            .rev()
            .filter(|node| !head_owners.contains(&node.node_id))
            .collect();
        candidates.sort_by(|left, right| {
            scores[&left.node_id]
                .total_cmp(&scores[&right.node_id])
                .then_with(|| left.node_id.cmp(&right.node_id))
        });
        for node in candidates.into_iter().take(wanted) {
            let ranges = assignments.entry(node.node_id.clone()).or_default();
            ranges.push(head);
            *ranges = merge_ranges(ranges)?;
            replica_holders.push(node.node_id.clone());
        }
        head_layers = Some(head);
    }

    let mut redundancy_map: BTreeMap<u32, Vec<String>> = BTreeMap::new();
    for layer in 0..total_layers {
        let owner = primary_owner
            .get(&layer)
            .cloned()
            .ok_or_else(|| ShardingError::Unassignable(format!("capa {layer} sin dueño")))?;
        let mut holders = vec![owner.clone()];
        if head_layers.is_some_and(|head| head.contains(layer)) {
            for node in &replica_holders {
                if node != &owner {
                    holders.push(node.clone());
                }
            }
        }
        redundancy_map.insert(layer, holders);
    }

    let plan = ShardingPlan {
        total_layers,
        assignments,
        primary_owner,
        redundancy_map,
        scores,
        head_layers,
        replica_holders,
    };
    plan.validate()?;
    Ok(plan)
}

/// Reparte `total_layers` proporcionalmente con el método del resto mayor.
fn largest_remainder(
    scores: &BTreeMap<String, f64>,
    total_layers: u32,
) -> Result<BTreeMap<String, u32>, ShardingError> {
    let total_score: f64 = scores.values().sum();
    if total_score <= 0.0 {
        return Err(ShardingError::InvalidWeights(
            "las puntuaciones deben sumar más de cero".to_owned(),
        ));
    }
    let mut exact: Vec<(String, f64)> = scores
        .iter()
        .map(|(node, score)| (node.clone(), f64::from(total_layers) * score / total_score))
        .collect();
    let mut counts: BTreeMap<String, u32> = exact
        .iter()
        .map(|(node, value)| {
            #[allow(clippy::cast_possible_truncation, clippy::cast_sign_loss)]
            let floor = value.floor() as u32;
            (node.clone(), floor)
        })
        .collect();
    let assigned: u32 = counts.values().sum();
    let mut pending = total_layers.saturating_sub(assigned);

    exact.sort_by(|left, right| {
        let left_fraction = left.1 - f64::from(counts[&left.0]);
        let right_fraction = right.1 - f64::from(counts[&right.0]);
        right_fraction
            .total_cmp(&left_fraction)
            .then_with(|| scores[&right.0].total_cmp(&scores[&left.0]))
            .then_with(|| left.0.cmp(&right.0))
    });
    for (node, _) in &exact {
        if pending == 0 {
            break;
        }
        *counts
            .get_mut(node)
            .ok_or_else(|| ShardingError::Unassignable(node.clone()))? += 1;
        pending -= 1;
    }
    Ok(counts)
}

/// Fuerza un mínimo de capas por nodo quitándoselas al nodo más cargado.
fn enforce_minimum(
    counts: &mut BTreeMap<String, u32>,
    minimum: u32,
    total_layers: u32,
) -> Result<(), ShardingError> {
    if minimum == 0 {
        return Ok(());
    }
    if u32::try_from(counts.len()).unwrap_or(u32::MAX) * minimum > total_layers {
        return Err(ShardingError::MinimumTooLarge {
            nodes: counts.len(),
            minimum,
            total: total_layers,
        });
    }
    let mut nodes: Vec<String> = counts.keys().cloned().collect();
    nodes.sort_by_key(|node| (counts[node], node.clone()));
    for node in nodes {
        while counts[&node] < minimum {
            let donor = counts
                .iter()
                .filter(|(other, count)| *other != &node && **count > minimum)
                .max_by_key(|(other, count)| (**count, (*other).clone()))
                .map(|(other, _)| other.clone());
            let Some(donor) = donor else {
                return Err(ShardingError::MinimumTooLarge {
                    nodes: counts.len(),
                    minimum,
                    total: total_layers,
                });
            };
            *counts.get_mut(&donor).expect("existe") -= 1;
            *counts.get_mut(&node).expect("existe") += 1;
        }
    }
    Ok(())
}

/// Recalcula el plan cuando cambia la composición del clúster.
///
/// Mantiene el número total de capas y la proporción de cabeza del plan anterior.
///
/// # Errors
/// Propaga los errores de [`assign_layers`].
pub fn rebalance(
    plan: &ShardingPlan,
    nodes: &[NodeCapacity],
    options: AssignOptions,
) -> Result<ShardingPlan, ShardingError> {
    let ratio = plan.head_layers.map_or(0.0, |head| {
        f64::from(head.last + 1) / f64::from(plan.total_layers)
    });
    let replicas = if plan.replica_holders.is_empty() {
        None
    } else {
        Some(plan.replica_holders.len())
    };
    let min_layers = if u32::try_from(nodes.len()).unwrap_or(u32::MAX) <= plan.total_layers {
        options.min_layers_per_node
    } else {
        0
    };
    assign_layers(
        nodes,
        plan.total_layers,
        AssignOptions {
            weights: options.weights,
            min_layers_per_node: min_layers,
            replicate_head_ratio: ratio.min(0.99),
            replica_count: replicas,
        },
    )
}
