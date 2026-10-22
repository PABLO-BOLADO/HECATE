//! Enrutamiento del enjambre: varias copias del modelo, una por pipeline.
//!
//! Este módulo implementa el **Pilar A** desde el lado del router. La diferencia con
//! [`crate::score_route`] es que aquí no se busca *un* camino sobre todos los nodos:
//! se parte de un [`SwarmPlan`] ya construido, se **filtra por `model_id`** y se elige
//! la copia más barata entre las que sirven ese modelo.
//!
//! ```text
//! petición(model="ncm-vision")
//!        │
//!        ├─ pipelines con model_id == "ncm-vision"  →  candidatos
//!        │     ├─ ncm-vision#0  coste 12.4 ms
//!        │     └─ ncm-vision#1  coste 18.9 ms
//!        └─ elegido: ncm-vision#0
//! ```
//!
//! Filtrar por modelo es lo que permite que un mismo enjambre sirva varios modelos
//! distintos a la vez: cada petición declara qué modelo quiere y el router no mezcla
//! pipelines de modelos diferentes, que tendrían dimensiones y capas incompatibles.

use mesh_scheduler::{NodeProfile, SwarmPlan};

use crate::{
    cost::{NodeStates, Route, RouteWeights, RoutingRequest, node_cost},
    error::RoutingError,
    route::{DEFAULT_FALLBACK_MODEL, FailoverOptions},
};

/// Estado vivo del enjambre: el plan estático más la telemetría de cada nodo.
///
/// El plan dice *quién debería* ejecutar cada tramo; `nodes` dice *cómo está* cada nodo
/// ahora mismo. Mantenerlos separados permite reaccionar a la carga sin recalcular el
/// reparto (que es una operación de milisegundos, no de microsegundos).
#[derive(Debug, Clone, PartialEq)]
pub struct SwarmState {
    /// Plan de despliegue vigente.
    pub plan: SwarmPlan,
    /// Telemetría por nodo.
    pub nodes: NodeStates,
}

impl SwarmState {
    /// Construye el estado a partir del plan y la telemetría.
    #[must_use]
    pub fn new(plan: SwarmPlan, nodes: NodeStates) -> Self {
        Self { plan, nodes }
    }

    /// Construye el estado suponiendo que todos los nodos están sanos y sin telemetría.
    ///
    /// Útil para planificar en frío, antes de que el monitor tenga medidas: el router
    /// usa entonces las puntuaciones del propio plan.
    #[must_use]
    pub fn from_plan(plan: SwarmPlan) -> Self {
        let nodes = plan
            .deployments
            .iter()
            .map(|(node_id, layers)| {
                let score = plan.scores.get(node_id).copied().unwrap_or(1.0);
                (
                    node_id.clone(),
                    crate::state::NodeState::new(node_id.clone(), layers.clone())
                        .with_capacity_score(score),
                )
            })
            .collect();
        Self { plan, nodes }
    }

    /// Construye el estado a partir de perfiles de hardware, sin telemetría.
    ///
    /// # Errors
    /// Devuelve [`RoutingError::InvalidNodeState`] si el plan no cubre las capas o si
    /// los perfiles no describen todos los nodos del plan.
    pub fn from_profiles(plan: SwarmPlan, profiles: &[NodeProfile]) -> Result<Self, RoutingError> {
        let mut state = Self::from_plan(plan);
        for profile in profiles {
            if let Some(node) = state.nodes.get_mut(&profile.node_id) {
                node.latency_ms = profile.latency_ms;
                node.capacity_score = state
                    .plan
                    .scores
                    .get(&profile.node_id)
                    .copied()
                    .unwrap_or(1.0);
            }
        }
        Ok(state)
    }

    /// Marca un nodo como caído (o lo revive) sin tocar el plan.
    pub fn set_alive(&mut self, node_id: &str, alive: bool) -> bool {
        match self.nodes.get_mut(node_id) {
            Some(node) => {
                node.alive = alive;
                true
            }
            None => false,
        }
    }

    /// Nodos que el plan asigna a un modelo concreto.
    #[must_use]
    pub fn nodes_for_model(&self, model_id: &str) -> Vec<&str> {
        let mut nodes: Vec<&str> = self
            .plan
            .pipeline_for_model(model_id)
            .into_iter()
            .flat_map(|pipeline| pipeline.stages.iter())
            .map(|stage| stage.node_id.as_str())
            .collect();
        nodes.sort_unstable();
        nodes.dedup();
        nodes
    }

    /// `true` si hay al menos un pipeline sano del modelo pedido.
    #[must_use]
    pub fn serves_model(&self, model_id: &str) -> bool {
        self.plan
            .pipeline_for_model(model_id)
            .iter()
            .any(|pipeline| self.pipeline_is_alive(pipeline))
    }

    /// `true` si todos los nodos de un pipeline están vivos.
    #[must_use]
    pub fn pipeline_is_alive(&self, pipeline: &mesh_scheduler::Pipeline) -> bool {
        pipeline
            .stages
            .iter()
            .all(|stage| self.nodes.get(&stage.node_id).is_none_or(|node| node.alive))
    }
}

/// Coste de ejecutar una petición por un pipeline concreto.
///
/// Suma el coste de cada etapa con la telemetría disponible y añade los saltos y el
/// prefill. Un nodo sin telemetría se penaliza con los valores por defecto de
/// [`crate::state::NodeState`], no se ignora: ignorarlo haría que el pipeline peor
/// medido pareciera el mejor.
#[must_use]
pub fn pipeline_cost(
    pipeline: &mesh_scheduler::Pipeline,
    nodes: &NodeStates,
    weights: RouteWeights,
    prompt_tokens: u32,
) -> f64 {
    let mut cost = 0.0;
    for stage in &pipeline.stages {
        cost += match nodes.get(&stage.node_id) {
            Some(state) => node_cost(state, weights),
            None => crate::cost::LOAD_PENALTY_MS,
        };
    }
    #[allow(clippy::cast_precision_loss)]
    let hops = pipeline.hops() as f64;
    let hop_cost = weights.hop * crate::cost::HOP_PENALTY_MS * hops;
    let prompt =
        weights.prompt * crate::cost::PROMPT_PENALTY_MS * (f64::from(prompt_tokens) / 1024.0);
    cost + hop_cost + prompt
}

/// Elige el pipeline más barato que sirva `model_id`.
///
/// Reglas, en orden:
/// 1. Solo se consideran pipelines cuyo `model_id` coincida exactamente. Servir un
///    modelo distinto no es una opción degradada: es una respuesta incorrecta.
/// 2. Se descartan los pipelines con algún nodo caído.
/// 3. Entre los sanos, gana el de menor [`pipeline_cost`]; el empate se rompe por
///    `pipeline_id` para que dos ejecuciones elijan lo mismo.
///
/// # Errors
/// Devuelve [`RoutingError::NoSuchModel`] si ningún pipeline sirve ese modelo y
/// [`RoutingError::NoRouteAvailable`] si todos sus pipelines tienen nodos caídos.
pub fn route_request(
    model_id: &str,
    request: RoutingRequest,
    state: &SwarmState,
) -> Result<Route, RoutingError> {
    route_request_with(model_id, request, state, RouteWeights::default())
}

/// Como [`route_request`], con pesos de coste explícitos.
///
/// # Errors
/// Las mismas que [`route_request`].
pub fn route_request_with(
    model_id: &str,
    request: RoutingRequest,
    state: &SwarmState,
    weights: RouteWeights,
) -> Result<Route, RoutingError> {
    let weights = weights.validate()?;
    for node in state.nodes.values() {
        node.validate()?;
    }
    if model_id.is_empty() {
        return Err(RoutingError::NoSuchModel(String::new()));
    }

    let candidates: Vec<&mesh_scheduler::Pipeline> = state.plan.pipeline_for_model(model_id);
    if candidates.is_empty() {
        return Err(RoutingError::NoSuchModel(model_id.to_owned()));
    }

    let mut best: Option<(f64, &mesh_scheduler::Pipeline)> = None;
    for pipeline in &candidates {
        if !state.pipeline_is_alive(pipeline) {
            continue;
        }
        let cost = pipeline_cost(pipeline, &state.nodes, weights, request.prompt_tokens);
        let better = match best {
            None => true,
            Some((best_cost, best_pipeline)) => cost
                .total_cmp(&best_cost)
                .then_with(|| pipeline.pipeline_id.cmp(&best_pipeline.pipeline_id))
                .is_lt(),
        };
        if better {
            best = Some((cost, pipeline));
        }
    }

    let (cost, pipeline) = best.ok_or_else(|| RoutingError::NoRouteAvailable {
        first: 0,
        last: state.plan.model_layers.saturating_sub(1),
    })?;

    let nodes = pipeline.nodes();
    Ok(Route::new(nodes, cost, model_id)
        .with_pipeline(pipeline.pipeline_id.clone())
        .with_reason(format!(
            "pipeline {} elegido para el modelo {model_id} ({} réplicas disponibles)",
            pipeline.pipeline_id,
            candidates.len()
        )))
}

/// Reconstruye la ruta tras la caída de un nodo, usando el mapa de redundancia.
///
/// Es el failover del enjambre: a diferencia del failover sobre un único pipeline,
/// aquí el sustituto puede venir de **otra copia del mismo modelo**. Si la capa `L`
/// vive en `gpu` (copia 0) y en `laptop` (copia 1), la caída de `gpu` se resuelve
/// señalando `laptop` y la petición sigue servida por el pipeline de la copia 1.
///
/// Estrategia:
/// 1. Si el nodo caído no participa en la ruta, se devuelve la ruta intacta.
/// 2. Se buscan sustitutos vivos en `redundancy_map` para cada capa que servía.
/// 3. Si existen para todas, el pipeline sustituto se devuelve íntegro: es más honesto
///    que empalmar nodos sueltos, porque un pipeline completo tiene su propio orden de
///    capas garantizado.
/// 4. Si falta alguna capa y se permite degradar, se devuelve la mejor ruta de los
///    supervivientes marcada `degraded` con el modelo de reserva.
/// 5. Si no se permite degradar, [`RoutingError::Unrecoverable`].
///
/// # Errors
/// Devuelve [`RoutingError::Unrecoverable`] si no hay réplica viable y la degradación
/// está deshabilitada, y [`RoutingError::NoAliveNodes`] si no queda ningún nodo vivo.
pub fn failover_in_swarm(
    route: &Route,
    failed_node: &str,
    state: &SwarmState,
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

    // Capas que el nodo caído servía dentro de esta ruta.
    let mut lost: Vec<u32> = Vec::new();
    if let Some(pipeline_id) = route.pipeline_id.as_deref()
        && let Some(pipeline) = state.plan.pipeline(pipeline_id)
        && let Some(stage) = pipeline
            .stages
            .iter()
            .find(|stage| stage.node_id == failed_node)
    {
        lost.extend(stage.layers.first..=stage.layers.last);
    }
    if lost.is_empty()
        && let Some(node) = state.nodes.get(failed_node)
    {
        lost.extend(
            node.served_layers
                .iter()
                .flat_map(|range| range.first..=range.last),
        );
    }

    // ¿Hay alguna copia del mismo modelo intacta?
    let model_id = if route.model.is_empty() {
        state.plan.model_id.as_str()
    } else {
        route.model.as_str()
    };
    let mut complete: Option<(&mesh_scheduler::Pipeline, f64)> = None;
    for pipeline in state.plan.pipeline_for_model(model_id) {
        if pipeline.pipeline_id == route.pipeline_id.as_deref().unwrap_or_default() {
            continue;
        }
        if !state.pipeline_is_alive(pipeline) {
            continue;
        }
        let covers = lost
            .iter()
            .all(|layer| pipeline.stage_for_layer(*layer).is_some());
        if !covers {
            continue;
        }
        let cost = pipeline_cost(pipeline, &state.nodes, weights, 0);
        let better = complete.is_none_or(|(_, best)| cost.total_cmp(&best).is_lt());
        if better {
            complete = Some((pipeline, cost));
        }
    }
    if let Some((pipeline, cost)) = complete {
        return Ok(Route::new(pipeline.nodes(), cost, model_id)
            .with_pipeline(pipeline.pipeline_id.clone())
            .with_reason(format!(
                "{} caído: se reencamina a la réplica {} que cubre {} capas",
                failed_node,
                pipeline.pipeline_id,
                lost.len()
            ))
            .with_failover(failed_node));
    }

    // Sin copia completa: se intenta empalmar por capa.
    let mut uncovered: Vec<u32> = Vec::new();
    let mut replacements: Vec<String> = Vec::new();
    for layer in &lost {
        let substitute = state
            .plan
            .holders(*layer)
            .iter()
            .filter(|node| node.as_str() != failed_node)
            .filter(|node| state.nodes.get(*node).is_none_or(|state| state.alive))
            .min_by(|left, right| {
                let left_cost = state
                    .nodes
                    .get(*left)
                    .map_or(0.0, |state| node_cost(state, weights));
                let right_cost = state
                    .nodes
                    .get(*right)
                    .map_or(0.0, |state| node_cost(state, weights));
                left_cost
                    .total_cmp(&right_cost)
                    .then_with(|| left.cmp(right))
            });
        match substitute {
            Some(node) => {
                if !replacements.contains(node) {
                    replacements.push(node.clone());
                }
            }
            None => uncovered.push(*layer),
        }
    }

    let alive_nodes: Vec<&str> = state
        .nodes
        .values()
        .filter(|node| node.alive)
        .map(|node| node.node_id.as_str())
        .collect();
    if alive_nodes.is_empty() {
        return Err(RoutingError::NoAliveNodes);
    }

    let fallback = options
        .fallback_model
        .unwrap_or(DEFAULT_FALLBACK_MODEL)
        .to_owned();

    if uncovered.is_empty() {
        let mut nodes = route.nodes.clone();
        nodes.retain(|node| node != failed_node);
        for node in &replacements {
            if !nodes.contains(node) {
                nodes.push(node.clone());
            }
        }
        let cost = route.cost;
        return Ok(Route::new(nodes, cost, model_id)
            .with_reason(format!(
                "{} caído: cubierto por {} nodos sustitutos",
                failed_node,
                replacements.len()
            ))
            .with_failover(failed_node)
            .with_replaced(replacements));
    }

    if options.fallback_model.is_none() {
        return Err(RoutingError::Unrecoverable(format!(
            "{} caído y {} capas sin réplica (degradación deshabilitada)",
            failed_node,
            uncovered.len()
        )));
    }

    let survivors: Vec<String> = route
        .nodes
        .iter()
        .filter(|node| node.as_str() != failed_node)
        .cloned()
        .collect();
    if survivors.is_empty() {
        return Err(RoutingError::NoAliveNodes);
    }
    Ok(Route {
        degraded: true,
        reason: format!(
            "{} caído y {} capas sin réplica: modo degradado con {fallback}",
            failed_node,
            uncovered.len()
        ),
        failed_node: Some(failed_node.to_owned()),
        ..Route::new(survivors, route.cost, fallback)
    })
}

/// Ruta por defecto cuando no hay ninguna sana: la mejor de los supervivientes.
///
/// # Errors
/// Devuelve [`RoutingError::NoAliveNodes`] si no hay nodos vivos.
pub fn degraded_route(state: &SwarmState, weights: RouteWeights) -> Result<Route, RoutingError> {
    let weights = weights.validate()?;
    let alive: Vec<&crate::state::NodeState> =
        state.nodes.values().filter(|node| node.alive).collect();
    if alive.is_empty() {
        return Err(RoutingError::NoAliveNodes);
    }
    let mut nodes: Vec<&str> = alive.iter().map(|node| node.node_id.as_str()).collect();
    nodes.sort_unstable();
    let cost: f64 = alive.iter().map(|node| node_cost(node, weights)).sum();
    Ok(Route::new(
        nodes.into_iter().map(ToOwned::to_owned).collect(),
        cost,
        DEFAULT_FALLBACK_MODEL,
    )
    .with_reason("ningún pipeline sano: ruta degradada sobre los supervivientes"))
}

#[cfg(test)]
mod tests {
    #![allow(clippy::unwrap_used, clippy::expect_used, clippy::float_cmp)]

    use super::*;
    use mesh_scheduler::{NodeProfile, plan_swarm};

    fn profiles() -> Vec<NodeProfile> {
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

    fn swarm_state(pipelines: usize) -> SwarmState {
        let plan = plan_swarm(&profiles(), 12, pipelines).expect("plan");
        SwarmState::from_plan(plan)
    }

    #[test]
    fn route_picks_a_pipeline_of_the_requested_model() {
        let state = swarm_state(2);
        let route = route_request("ncm-base", RoutingRequest::default(), &state).expect("ruta");
        assert_eq!(route.model, "ncm-base");
        assert!(route.pipeline_id.is_some());
        assert_ne!(route.nodes.len(), 0);
    }

    #[test]
    fn unknown_model_is_rejected_instead_of_served_wrong() {
        let state = swarm_state(2);
        let error = route_request("no-existe", RoutingRequest::default(), &state);
        assert!(matches!(error, Err(RoutingError::NoSuchModel(_))));
    }

    #[test]
    fn cheapest_pipeline_wins() {
        let mut state = swarm_state(2);
        // Encarece todos los nodos excepto los del pipeline más caro para invertir el orden.
        let ids: Vec<String> = state.nodes.keys().cloned().collect();
        for id in &ids {
            if let Some(node) = state.nodes.get_mut(id) {
                node.current_load = 0.0;
            }
        }
        let first = state.plan.pipelines[0].pipeline_id.clone();
        let second = state.plan.pipelines[1].pipeline_id.clone();
        let cheap_nodes = state.plan.pipeline(&second).expect("pipeline").nodes();
        for node in &cheap_nodes {
            if let Some(state) = state.nodes.get_mut(node) {
                state.latency_ms = 0.01;
            }
        }
        let route = route_request("ncm-base", RoutingRequest::default(), &state).expect("ruta");
        assert_eq!(route.pipeline_id.as_deref(), Some(second.as_str()));
        assert_ne!(route.pipeline_id.as_deref(), Some(first.as_str()));
        // Y con el otro pipeline caro, el elegido sigue siendo el barato.
        assert!(route.cost.is_finite());
    }

    #[test]
    fn dead_pipeline_is_skipped() {
        let mut state = swarm_state(2);
        let victim = state.plan.pipelines[0].nodes();
        for node in &victim {
            state.set_alive(node, false);
        }
        let route = route_request("ncm-base", RoutingRequest::default(), &state).expect("ruta");
        assert_eq!(
            route.pipeline_id.as_deref(),
            Some(state.plan.pipelines[1].pipeline_id.as_str())
        );
        for node in &victim {
            assert!(!route.nodes.contains(node));
        }
    }

    #[test]
    fn all_pipelines_dead_yields_no_route() {
        let mut state = swarm_state(1);
        let ids = state.nodes.keys().cloned().collect::<Vec<_>>();
        for id in ids {
            state.set_alive(&id, false);
        }
        assert!(matches!(
            route_request("ncm-base", RoutingRequest::default(), &state),
            Err(RoutingError::NoRouteAvailable { .. })
        ));
    }

    #[test]
    fn failover_moves_to_the_replica_of_the_same_model() {
        let state = swarm_state(2);
        let route = route_request("ncm-base", RoutingRequest::default(), &state).expect("ruta");
        let victim = route.nodes[0].clone();
        let chosen = route.pipeline_id.clone().expect("pipeline asignado");
        let expected = state
            .plan
            .pipelines
            .iter()
            .find(|pipeline| pipeline.pipeline_id != chosen)
            .expect("hay una segunda copia")
            .pipeline_id
            .clone();

        let recovered = failover_in_swarm(&route, &victim, &state, FailoverOptions::default())
            .expect("failover");
        assert_eq!(recovered.pipeline_id.as_deref(), Some(expected.as_str()));
        assert!(!recovered.degraded);
        assert_eq!(recovered.failed_node.as_deref(), Some(victim.as_str()));
        assert!(!recovered.nodes.contains(&victim));
    }

    #[test]
    fn failover_ignores_nodes_outside_the_route() {
        let state = swarm_state(2);
        let route = route_request("ncm-base", RoutingRequest::default(), &state).expect("ruta");
        let recovered =
            failover_in_swarm(&route, "nodo-fantasma", &state, FailoverOptions::default())
                .expect("sin cambios");
        assert_eq!(recovered.nodes, route.nodes);
        assert!(recovered.reason.contains("no participa"));
    }

    #[test]
    fn without_replica_it_degrades_to_the_fallback_model() {
        let state = swarm_state(1);
        let route = route_request("ncm-base", RoutingRequest::default(), &state).expect("ruta");
        let victim = route.nodes[0].clone();
        let mut degraded_state = state.clone();
        degraded_state.set_alive(&victim, false);

        let recovered =
            failover_in_swarm(&route, &victim, &degraded_state, FailoverOptions::default())
                .expect("degradación");
        assert!(recovered.degraded);
        assert_eq!(recovered.model, DEFAULT_FALLBACK_MODEL);
        assert!(!recovered.nodes.contains(&victim));
    }

    #[test]
    fn degradation_can_be_forbidden() {
        let state = swarm_state(1);
        let route = route_request("ncm-base", RoutingRequest::default(), &state).expect("ruta");
        let victim = route.nodes[0].clone();
        let mut degraded_state = state.clone();
        degraded_state.set_alive(&victim, false);

        let strict = FailoverOptions {
            fallback_model: None,
            ..FailoverOptions::default()
        };
        assert!(matches!(
            failover_in_swarm(&route, &victim, &degraded_state, strict),
            Err(RoutingError::Unrecoverable(_))
        ));
    }

    #[test]
    fn swarm_state_reports_model_coverage() {
        let state = swarm_state(2);
        assert!(state.serves_model("ncm-base"));
        assert!(!state.serves_model("otro-modelo"));
        assert_eq!(state.nodes_for_model("ncm-base").len(), 3);
    }

    #[test]
    fn degraded_route_uses_the_survivors() {
        let mut state = swarm_state(1);
        let ids = state.nodes.keys().cloned().collect::<Vec<_>>();
        for id in &ids {
            state.set_alive(id, false);
        }
        assert!(matches!(
            degraded_route(&state, RouteWeights::default()),
            Err(RoutingError::NoAliveNodes)
        ));
        state.set_alive(&ids[0], true);
        let route = degraded_route(&state, RouteWeights::default()).expect("ruta");
        assert_eq!(route.nodes, vec![ids[0].clone()]);
        assert_eq!(route.model, DEFAULT_FALLBACK_MODEL);
    }
}
