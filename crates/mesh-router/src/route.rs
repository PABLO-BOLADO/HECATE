//! Camino mínimo por fronteras de fragmento y failover por réplica.

use std::cmp::Ordering;
use std::collections::BTreeMap;

use mesh_scheduler::ShardingPlan;
use serde::{Deserialize, Serialize};

use crate::{
    cost::{
        HOP_PENALTY_MS, NodeStates, Route, RouteWeights, RoutingRequest, node_cost, resolve_window,
        route_cost,
    },
    error::RoutingError,
    state::NodeState,
};

/// Modelo reducido usado cuando no hay réplica para las capas perdidas.
pub const DEFAULT_FALLBACK_MODEL: &str = "ncm-tiny";

/// Resultado del camino mínimo: secuencia de etapas y coste acumulado.
#[derive(Debug, Clone, PartialEq)]
pub struct Chain {
    /// Nodos que forman el pipeline, en orden de ejecución.
    pub states: Vec<NodeState>,
    /// Coste del camino, en milisegundos equivalentes.
    pub cost: f64,
}

/// Decide si un camino candidato mejora al actual.
///
/// Orden de preferencia: menor coste, después menos etapas, después el orden
/// lexicográfico de los identificadores. Se usa `total_cmp` para comparar `f64` de
/// forma total (incluye `NaN` sin pánicos) y el orden lexicográfico como último
/// criterio, de modo que el resultado es determinista.
fn prefer(candidate: (f64, &[NodeState]), current: (f64, &[NodeState])) -> bool {
    match candidate.0.total_cmp(&current.0) {
        Ordering::Less => true,
        Ordering::Greater => false,
        Ordering::Equal => {
            let (candidate_path, current_path) = (candidate.1, current.1);
            if candidate_path.len() != current_path.len() {
                return candidate_path.len() < current_path.len();
            }
            let left = candidate_path.iter().map(|node| node.node_id.as_str());
            let right = current_path.iter().map(|node| node.node_id.as_str());
            left.lt(right)
        }
    }
}

/// Calcula la cadena de nodos de coste mínimo que cubre `[first, last]`.
///
/// El problema se resuelve como un camino mínimo en un grafo acíclico cuyos vértices
/// son las **fronteras de capa** y cuyas aristas son los fragmentos que empiezan en
/// esa frontera. Las transiciones solo se admiten en fronteras reales porque un
/// fragmento se ejecuta completo: un nodo no puede retomar el pipeline en mitad de un
/// fragmento sin recalcular capas.
///
/// Dos fragmentos consecutivos del mismo nodo cuentan como **una sola etapa**, de
/// modo que un nodo con tramo propio + réplica contigua no paga un salto ficticio.
#[must_use]
pub fn best_chain(
    states: &NodeStates,
    first: u32,
    last: u32,
    weights: RouteWeights,
) -> Option<Chain> {
    let mut reached: BTreeMap<u32, Chain> = BTreeMap::from([(
        first,
        Chain {
            states: Vec::new(),
            cost: 0.0,
        },
    )]);

    for layer in first..=last {
        let Some(entry) = reached.get(&layer).cloned() else {
            continue;
        };
        let mut options: Vec<&NodeState> = states
            .values()
            .filter(|state| state.alive && state.starts_at(layer))
            .collect();
        options.sort_by(|left, right| left.node_id.cmp(&right.node_id));
        for state in options {
            let Some(end) = state.run_from(layer) else {
                continue;
            };
            let continues = entry
                .states
                .last()
                .is_some_and(|previous| previous.node_id == state.node_id);
            let step = if continues {
                0.0
            } else {
                node_cost(state, weights) + weights.hop * HOP_PENALTY_MS
            };
            let mut path = entry.states.clone();
            if !continues {
                path.push(state.clone());
            }
            let cost = entry.cost + step;
            let target = end + 1;
            let better = reached.get(&target).is_none_or(|current| {
                prefer(
                    (cost, path.as_slice()),
                    (current.cost, current.states.as_slice()),
                )
            });
            if better {
                reached.insert(target, Chain { states: path, cost });
            }
        }
    }

    reached.remove(&(last + 1))
}

/// Elige la ruta de menor coste para la petición.
///
/// # Errors
/// Devuelve [`RoutingError::NoAliveNodes`] si todos los nodos están caídos y
/// [`RoutingError::NoRouteAvailable`] si ningún nodo vivo cubre la ventana.
pub fn score_route(
    request: RoutingRequest,
    nodes_state: &NodeStates,
    weights: RouteWeights,
    model: &str,
) -> Result<Route, RoutingError> {
    let weights = weights.validate()?;
    for state in nodes_state.values() {
        state.validate()?;
    }
    let alive: Vec<&NodeState> = nodes_state.values().filter(|state| state.alive).collect();
    if alive.is_empty() {
        return Err(RoutingError::NoAliveNodes);
    }
    let (first, last) = resolve_window(request, &alive)?;
    let chain = best_chain(nodes_state, first, last, weights)
        .ok_or(RoutingError::NoRouteAvailable { first, last })?;
    let states: Vec<&NodeState> = chain.states.iter().collect();
    let cost = route_cost(&states, weights, request.prompt_tokens);
    Ok(Route::new(
        chain
            .states
            .iter()
            .map(|state| state.node_id.clone())
            .collect(),
        cost,
        model,
    )
    .with_reason(format!(
        "camino de coste mínimo para las capas {first}-{last}"
    )))
}

/// Opciones del failover.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct FailoverOptions<'a> {
    /// Modelo reducido para el modo degradado. `None` prohíbe degradar.
    pub fallback_model: Option<&'a str>,
    /// Pesos del coste.
    pub weights: RouteWeights,
}

impl Default for FailoverOptions<'_> {
    fn default() -> Self {
        Self {
            fallback_model: Some(DEFAULT_FALLBACK_MODEL),
            weights: RouteWeights::default(),
        }
    }
}

/// Reconstruye la ruta tras la caída de `failed_node`.
///
/// Estrategia, en orden:
/// 1. Buscar en `redundancy_map` un nodo vivo distinto del caído para cada capa que
///    este servía. Si existen sustitutos para todas, se empalman en la ruta.
/// 2. Si falta alguna capa, degradar el modelo a `fallback_model` conservando los
///    nodos vivos de la ruta.
/// 3. Si no se permite degradar, devolver [`RoutingError::Unrecoverable`].
///
/// # Errors
/// Devuelve [`RoutingError::Unrecoverable`] si no hay réplica viable y la degradación
/// está deshabilitada.
pub fn failover(
    route: &Route,
    plan: &ShardingPlan,
    failed_node: &str,
    nodes_state: &NodeStates,
    options: FailoverOptions<'_>,
) -> Result<Route, RoutingError> {
    let weights = options.weights.validate()?;
    let Some(position) = route.position(failed_node) else {
        return Ok(Route {
            reason: format!("{failed_node} no participa en la ruta; sin cambios"),
            ..route.clone()
        });
    };
    debug_assert!(position < route.nodes.len());

    let layers = layers_of(failed_node, plan, nodes_state);
    let mut replacements: Vec<String> = Vec::new();
    let mut uncovered: Vec<u32> = Vec::new();
    for layer in &layers {
        let mut holders: Vec<String> = plan
            .holders(*layer)
            .iter()
            .filter(|node| node.as_str() != failed_node)
            .filter(|node| nodes_state.get(*node).is_none_or(|state| state.alive))
            .cloned()
            .collect();
        holders.sort_by(|left, right| {
            let left_cost = nodes_state
                .get(left)
                .map_or(0.0, |state| node_cost(state, weights));
            let right_cost = nodes_state
                .get(right)
                .map_or(0.0, |state| node_cost(state, weights));
            left_cost
                .total_cmp(&right_cost)
                .then_with(|| left.cmp(right))
        });
        match holders.first() {
            Some(best) => {
                if !replacements.contains(best) {
                    replacements.push(best.clone());
                }
            }
            None => uncovered.push(*layer),
        }
    }

    if uncovered.is_empty() && !replacements.is_empty() {
        let mut nodes: Vec<String> = Vec::with_capacity(route.nodes.len());
        for node_id in &route.nodes {
            let incoming: &[String] = if node_id == failed_node {
                &replacements
            } else {
                std::slice::from_ref(node_id)
            };
            for candidate in incoming {
                // Solo se colapsan duplicados consecutivos: un nodo puede reaparecer
                // más adelante si además es dueño de otro tramo del pipeline.
                if nodes.last() != Some(candidate) {
                    nodes.push(candidate.clone());
                }
            }
        }
        let states: Vec<&NodeState> = nodes
            .iter()
            .map(|node| {
                nodes_state
                    .get(node)
                    .expect("los sustitutos están en el mapa de estados")
            })
            .collect();
        let cost = route_cost(&states, weights, 0);
        return Ok(Route {
            reason: format!(
                "réplica de capas {}-{} en {}",
                layers.first().copied().unwrap_or_default(),
                layers.last().copied().unwrap_or_default(),
                replacements.join(", ")
            ),
            cost,
            nodes,
            degraded: false,
            model: route.model.clone(),
            failed_node: Some(failed_node.to_owned()),
            replaced: replacements,
            pipeline_id: route.pipeline_id.clone(),
        });
    }

    let remaining: Vec<String> = route
        .nodes
        .iter()
        .filter(|node| node.as_str() != failed_node)
        .filter(|node| nodes_state.get(*node).is_none_or(|state| state.alive))
        .cloned()
        .collect();
    let detail = match (uncovered.first(), uncovered.last()) {
        (Some(first), Some(last)) => format!("sin réplica para las capas {first}-{last}"),
        _ => "no se pudo determinar una réplica viable".to_owned(),
    };
    let Some(fallback) = options.fallback_model else {
        return Err(RoutingError::Unrecoverable(format!(
            "{failed_node} caído y {detail}; degradación deshabilitada"
        )));
    };
    let states: Vec<&NodeState> = remaining
        .iter()
        .filter_map(|node| nodes_state.get(node))
        .collect();
    let cost = route_cost(&states, weights, 0);
    Ok(Route {
        nodes: remaining,
        cost,
        degraded: true,
        model: fallback.to_owned(),
        reason: format!("{failed_node} caído y {detail}; modelo degradado a {fallback}"),
        failed_node: Some(failed_node.to_owned()),
        replaced: Vec::new(),
        pipeline_id: None,
    })
}

/// Capas que el nodo caído debía servir dentro de la ventana del clúster.
fn layers_of(failed_node: &str, plan: &ShardingPlan, nodes_state: &NodeStates) -> Vec<u32> {
    let declared: Vec<u32> = match nodes_state.get(failed_node) {
        Some(state) => state
            .served_layers
            .iter()
            .flat_map(|range| range.first..=range.last)
            .collect(),
        None => plan
            .redundancy_map
            .iter()
            .filter(|(_, holders)| holders.iter().any(|node| node == failed_node))
            .map(|(layer, _)| *layer)
            .collect(),
    };
    if declared.is_empty() {
        return Vec::new();
    }
    let others: Vec<&NodeState> = nodes_state
        .values()
        .filter(|state| state.node_id != failed_node)
        .collect();
    let window = resolve_window(RoutingRequest::default(), &others).ok();
    let mut layers: Vec<u32> = declared
        .into_iter()
        .filter(|layer| window.is_none_or(|(first, last)| *layer >= first && *layer <= last))
        .collect();
    layers.sort_unstable();
    layers.dedup();
    layers
}

/// Resumen serializable de una decisión de enrutamiento (para telemetría).
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct RoutingTrace {
    /// Nodos elegidos.
    pub nodes: Vec<String>,
    /// Coste estimado.
    pub cost: f64,
    /// Ventana cubierta.
    pub window: (u32, u32),
    /// Coste por etapa.
    pub stage_costs: BTreeMap<String, f64>,
}

impl RoutingTrace {
    /// Construye la traza a partir de una ruta y los estados conocidos.
    #[must_use]
    pub fn from_route(route: &Route, states: &NodeStates, weights: RouteWeights) -> Self {
        let stage_costs = route
            .nodes
            .iter()
            .filter_map(|node| {
                states
                    .get(node)
                    .map(|state| (node.clone(), node_cost(state, weights)))
            })
            .collect();
        let window = states
            .values()
            .filter(|state| state.alive)
            .filter_map(|state| Some((state.first_served_layer()?, state.last_served_layer()?)))
            .fold((u32::MAX, 0), |(first, last), (a, b)| {
                (first.min(a), last.max(b))
            });
        Self {
            nodes: route.nodes.clone(),
            cost: route.cost,
            window,
            stage_costs,
        }
    }
}

#[cfg(test)]
mod tests {
    #![allow(
        clippy::len_zero,
        clippy::unwrap_used,
        clippy::expect_used,
        clippy::panic
    )]

    use super::*;
    use mesh_scheduler::{AssignOptions, LayerRange, NodeCapacity, assign_layers};

    fn states() -> NodeStates {
        NodeStates::from([
            (
                "gpu".to_owned(),
                NodeState::new("gpu", vec![LayerRange { first: 0, last: 3 }])
                    .with_latency_ms(40.0)
                    .with_load(0.8)
                    .with_capacity_score(10.0),
            ),
            (
                "mini".to_owned(),
                NodeState::new(
                    "mini",
                    vec![
                        LayerRange { first: 0, last: 3 },
                        LayerRange { first: 4, last: 7 },
                    ],
                )
                .with_latency_ms(6.0)
                .with_load(0.2)
                .with_capacity_score(6.0),
            ),
            (
                "laptop".to_owned(),
                NodeState::new("laptop", vec![LayerRange { first: 8, last: 11 }])
                    .with_latency_ms(9.0)
                    .with_capacity_score(3.0),
            ),
        ])
    }

    fn redundancy() -> BTreeMap<u32, Vec<String>> {
        let mut map = BTreeMap::new();
        for layer in 0..4 {
            map.insert(layer, vec!["gpu".to_owned(), "mini".to_owned()]);
        }
        for layer in 4..8 {
            map.insert(layer, vec!["mini".to_owned()]);
        }
        for layer in 8..12 {
            map.insert(layer, vec!["laptop".to_owned()]);
        }
        map
    }

    fn plan_with(map: BTreeMap<u32, Vec<String>>) -> ShardingPlan {
        let mut primary_owner = BTreeMap::new();
        for (layer, holders) in &map {
            primary_owner.insert(*layer, holders[0].clone());
        }
        ShardingPlan {
            total_layers: 12,
            assignments: BTreeMap::new(),
            primary_owner,
            redundancy_map: map,
            scores: BTreeMap::new(),
            head_layers: None,
            replica_holders: Vec::new(),
        }
    }

    #[test]
    fn routes_to_the_cheapest_covering_chain() {
        let route = score_route(
            RoutingRequest::default(),
            &states(),
            RouteWeights::default(),
            "ncm",
        )
        .expect("ruta");
        assert_eq!(route.nodes, vec!["mini".to_owned(), "laptop".to_owned()]);
        assert!(!route.degraded);
        assert_eq!(route.hops(), 1);
        assert!(route.reason.contains("0-11"));
    }

    #[test]
    fn respects_explicit_window() {
        let route = score_route(
            RoutingRequest::window(8, 11),
            &states(),
            RouteWeights::default(),
            "ncm",
        )
        .expect("ruta");
        assert_eq!(route.nodes, vec!["laptop".to_owned()]);
    }

    #[test]
    fn fails_when_every_node_is_down() {
        let mut down = states();
        for state in down.values_mut() {
            state.alive = false;
        }
        assert!(matches!(
            score_route(
                RoutingRequest::default(),
                &down,
                RouteWeights::default(),
                "ncm"
            ),
            Err(RoutingError::NoAliveNodes)
        ));
    }

    #[test]
    fn fails_on_coverage_gap() {
        let mut states = states();
        states.remove("laptop");
        assert!(matches!(
            score_route(
                RoutingRequest::window(0, 11),
                &states,
                RouteWeights::default(),
                "ncm"
            ),
            Err(RoutingError::NoRouteAvailable { .. })
        ));
    }

    #[test]
    fn invalid_request_window_is_rejected() {
        assert!(matches!(
            score_route(
                RoutingRequest::window(5, 1),
                &states(),
                RouteWeights::default(),
                "ncm"
            ),
            Err(RoutingError::InvalidWindow { .. })
        ));
    }

    #[test]
    fn invalid_node_state_is_rejected() {
        let mut broken = states();
        broken.get_mut("gpu").expect("existe").current_load = 2.0;
        assert!(matches!(
            score_route(
                RoutingRequest::default(),
                &broken,
                RouteWeights::default(),
                "ncm"
            ),
            Err(RoutingError::InvalidNodeState(_))
        ));
    }

    #[test]
    fn consecutive_fragments_of_one_node_count_as_one_stage() {
        let states = NodeStates::from([(
            "solo".to_owned(),
            NodeState::new(
                "solo",
                vec![
                    LayerRange { first: 0, last: 3 },
                    LayerRange { first: 4, last: 7 },
                ],
            )
            .with_latency_ms(5.0)
            .with_capacity_score(5.0),
        )]);
        let route = score_route(
            RoutingRequest::window(0, 7),
            &states,
            RouteWeights::default(),
            "ncm",
        )
        .expect("ruta");
        assert_eq!(route.nodes, vec!["solo".to_owned()]);
        assert_eq!(route.hops(), 0);
    }

    #[test]
    fn failover_splices_a_replica() {
        let route = Route::new(
            vec!["gpu".to_owned(), "mini".to_owned(), "laptop".to_owned()],
            100.0,
            "ncm",
        );
        let repaired = failover(
            &route,
            &plan_with(redundancy()),
            "gpu",
            &states(),
            FailoverOptions::default(),
        )
        .expect("failover");
        assert_eq!(repaired.nodes, vec!["mini".to_owned(), "laptop".to_owned()]);
        assert!(!repaired.degraded);
        assert_eq!(repaired.failed_node.as_deref(), Some("gpu"));
        assert_eq!(repaired.replaced, vec!["mini".to_owned()]);
    }

    #[test]
    fn failover_degrades_without_replica() {
        let mut map = BTreeMap::new();
        for layer in 0..4 {
            map.insert(layer, vec!["gpu".to_owned()]);
        }
        for layer in 4..8 {
            map.insert(layer, vec!["mini".to_owned()]);
        }
        for layer in 8..12 {
            map.insert(layer, vec!["laptop".to_owned()]);
        }
        let route = Route::new(
            vec!["gpu".to_owned(), "mini".to_owned(), "laptop".to_owned()],
            100.0,
            "ncm",
        );
        let degraded = failover(
            &route,
            &plan_with(map.clone()),
            "gpu",
            &states(),
            FailoverOptions::default(),
        )
        .expect("failover");
        assert!(degraded.degraded);
        assert_eq!(degraded.model, "ncm-tiny");
        assert_eq!(degraded.nodes, vec!["mini".to_owned(), "laptop".to_owned()]);
        assert!(degraded.reason.contains("degradado"));

        let strict = failover(
            &route,
            &plan_with(map),
            "gpu",
            &states(),
            FailoverOptions {
                fallback_model: None,
                ..FailoverOptions::default()
            },
        );
        assert!(matches!(strict, Err(RoutingError::Unrecoverable(_))));
    }

    #[test]
    fn failover_ignores_nodes_outside_the_route() {
        let route = Route::new(vec!["mini".to_owned(), "laptop".to_owned()], 50.0, "ncm");
        let untouched = failover(
            &route,
            &plan_with(redundancy()),
            "gpu",
            &states(),
            FailoverOptions::default(),
        )
        .expect("failover");
        assert_eq!(untouched.nodes, route.nodes);
        assert!(untouched.reason.contains("no participa"));
    }

    #[test]
    fn failover_restores_owner_later_in_the_chain() {
        // 'laptop' sirve la cabeza replicada y además la cola: debe reaparecer.
        let mut states = states();
        states.insert(
            "laptop".to_owned(),
            NodeState::new(
                "laptop",
                vec![
                    LayerRange { first: 0, last: 3 },
                    LayerRange { first: 8, last: 11 },
                ],
            )
            .with_latency_ms(9.0)
            .with_capacity_score(3.0),
        );
        let route = Route::new(
            vec!["gpu".to_owned(), "mini".to_owned(), "laptop".to_owned()],
            100.0,
            "ncm",
        );
        let repaired = failover(
            &route,
            &plan_with(redundancy()),
            "gpu",
            &states,
            FailoverOptions::default(),
        )
        .expect("failover");
        assert_eq!(repaired.nodes, vec!["mini".to_owned(), "laptop".to_owned()]);
    }

    #[test]
    fn failover_skips_replicas_that_are_down() {
        let mut states = states();
        states.get_mut("mini").expect("existe").alive = false;
        let route = Route::new(
            vec!["gpu".to_owned(), "mini".to_owned(), "laptop".to_owned()],
            100.0,
            "ncm",
        );
        let result = failover(
            &route,
            &plan_with(redundancy()),
            "gpu",
            &states,
            FailoverOptions::default(),
        )
        .expect("failover");
        // 'mini' está caído, así que no puede ser sustituto: se degrada.
        assert!(result.degraded);
        assert_eq!(result.nodes, vec!["laptop".to_owned()]);
    }

    #[test]
    fn trace_reports_stage_costs() {
        let route = Route::new(vec!["mini".to_owned(), "laptop".to_owned()], 10.0, "ncm");
        let trace = RoutingTrace::from_route(&route, &states(), RouteWeights::default());
        assert_eq!(trace.nodes.len(), 2);
        assert_eq!(trace.window, (0, 11));
        assert!(trace.stage_costs["mini"] > 0.0);
    }

    #[test]
    fn plan_with_real_scheduler_and_failover() {
        let nodes = vec![
            NodeCapacity::new("head", 6.0, 32.0).with_latency_ms(1.0),
            NodeCapacity::new("tail", 6.0, 32.0).with_latency_ms(1.0),
        ];
        let plan = assign_layers(
            &nodes,
            12,
            AssignOptions {
                replicate_head_ratio: 0.5,
                ..AssignOptions::default()
            },
        )
        .expect("plan");
        let states: NodeStates = nodes
            .iter()
            .map(|node| {
                (
                    node.node_id.clone(),
                    NodeState::new(node.node_id.clone(), plan.ranges_of(&node.node_id).to_vec()),
                )
            })
            .collect();
        let route = Route::new(vec!["head".to_owned(), "tail".to_owned()], 10.0, "ncm");
        let repaired =
            failover(&route, &plan, "head", &states, FailoverOptions::default()).expect("failover");
        assert_eq!(repaired.nodes, vec!["tail".to_owned()]);
        assert!(!repaired.degraded);
    }
}
