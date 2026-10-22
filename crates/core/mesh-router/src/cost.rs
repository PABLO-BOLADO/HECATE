//! Modelo de coste y ruta elegida.

use std::collections::BTreeMap;

use serde::{Deserialize, Serialize};

use crate::{error::RoutingError, state::NodeState};

/// Coste equivalente, en milisegundos, de un nodo con carga 1.0.
pub const LOAD_PENALTY_MS: f64 = 120.0;

/// Coste fijo por salto de red entre dos nodos del pipeline.
pub const HOP_PENALTY_MS: f64 = 15.0;

/// Coste por cada 1024 tokens de prompt (prefill más largo, más espera).
pub const PROMPT_PENALTY_MS: f64 = 10.0;

/// Pesos del coste de una ruta.
#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
#[serde(default, deny_unknown_fields)]
pub struct RouteWeights {
    /// Peso de la latencia medida.
    pub latency: f64,
    /// Peso de la carga instantánea.
    pub load: f64,
    /// Peso de la penalización por baja capacidad.
    pub capacity: f64,
    /// Peso del coste por salto de red.
    pub hop: f64,
    /// Peso del coste de prefill.
    pub prompt: f64,
}

impl Default for RouteWeights {
    fn default() -> Self {
        Self {
            latency: 1.0,
            load: 1.0,
            capacity: 0.35,
            hop: 0.15,
            prompt: 0.5,
        }
    }
}

impl RouteWeights {
    /// Valida que ningún peso sea negativo.
    ///
    /// # Errors
    /// Devuelve [`RoutingError::InvalidWeights`] si algún peso es negativo o no finito.
    pub fn validate(self) -> Result<Self, RoutingError> {
        let values = [
            self.latency,
            self.load,
            self.capacity,
            self.hop,
            self.prompt,
        ];
        if values
            .iter()
            .any(|value| !value.is_finite() || *value < 0.0)
        {
            return Err(RoutingError::InvalidWeights(
                "los pesos deben ser finitos y no negativos".to_owned(),
            ));
        }
        Ok(self)
    }
}

/// Petición de enrutamiento.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
pub struct RoutingRequest {
    /// Ventana de capas a cubrir. `None` = todas las capas de los nodos vivos.
    pub layer_range: Option<(u32, u32)>,
    /// Longitud estimada del prompt, usada como factor de coste.
    pub prompt_tokens: u32,
}

impl RoutingRequest {
    /// Ventana explícita de capas.
    #[must_use]
    pub const fn window(first: u32, last: u32) -> Self {
        Self {
            layer_range: Some((first, last)),
            prompt_tokens: 0,
        }
    }

    /// Añade el tamaño de prompt.
    #[must_use]
    pub const fn with_prompt_tokens(mut self, prompt_tokens: u32) -> Self {
        self.prompt_tokens = prompt_tokens;
        self
    }

    fn validate(self) -> Result<Self, RoutingError> {
        if let Some((first, last)) = self.layer_range
            && first > last
        {
            return Err(RoutingError::InvalidWindow { first, last });
        }
        Ok(self)
    }
}

/// Coste de ejecutar una etapa en un nodo (milisegundos equivalentes).
#[must_use]
pub fn node_cost(state: &NodeState, weights: RouteWeights) -> f64 {
    let capacity_term = weights.capacity * (1.0 / state.capacity_score.max(0.01)) * 100.0;
    weights.latency * state.latency_ms
        + weights.load * state.current_load * LOAD_PENALTY_MS
        + capacity_term
}

/// Coste total de un pipeline: etapas + saltos + prefill.
#[must_use]
pub fn route_cost(states: &[&NodeState], weights: RouteWeights, prompt_tokens: u32) -> f64 {
    if states.is_empty() {
        return f64::INFINITY;
    }
    let compute_total: f64 = states.iter().map(|state| node_cost(state, weights)).sum();
    let hops = weights.hop
        * HOP_PENALTY_MS
        * f64::from(u32::try_from(states.len().saturating_sub(1)).unwrap_or(u32::MAX));
    let prompt = weights.prompt * PROMPT_PENALTY_MS * (f64::from(prompt_tokens) / 1024.0);
    compute_total + hops + prompt
}

/// Ruta elegida: secuencia ordenada de nodos que forman el pipeline.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct Route {
    /// Nodos en orden de ejecución.
    pub nodes: Vec<String>,
    /// Coste estimado (menor es mejor), en milisegundos equivalentes.
    pub cost: f64,
    /// `true` si se ha degradado el modelo por falta de réplicas.
    pub degraded: bool,
    /// Modelo que servirá la petición.
    pub model: String,
    /// Explicación legible de la decisión.
    pub reason: String,
    /// Nodo que motivó el failover, si lo hubo.
    pub failed_node: Option<String>,
    /// Nodos que sustituyen al caído.
    pub replaced: Vec<String>,
    /// Pipeline del enjambre que sirve la petición, si se enrutó por plan.
    pub pipeline_id: Option<String>,
}

impl Route {
    /// Crea una ruta sana.
    #[must_use]
    pub fn new(nodes: Vec<String>, cost: f64, model: impl Into<String>) -> Self {
        Self {
            nodes,
            cost,
            degraded: false,
            model: model.into(),
            reason: String::new(),
            failed_node: None,
            replaced: Vec::new(),
            pipeline_id: None,
        }
    }

    /// Fija el pipeline del enjambre que sirve la ruta.
    #[must_use]
    pub fn with_pipeline(mut self, pipeline_id: impl Into<String>) -> Self {
        self.pipeline_id = Some(pipeline_id.into());
        self
    }

    /// Marca la ruta como resultado de un failover por la caída de `failed_node`.
    #[must_use]
    pub fn with_failover(mut self, failed_node: impl Into<String>) -> Self {
        self.failed_node = Some(failed_node.into());
        self
    }

    /// Registra los nodos que sustituyen al caído.
    #[must_use]
    pub fn with_replaced(mut self, replaced: Vec<String>) -> Self {
        self.replaced = replaced;
        self
    }

    /// Añade una explicación legible.
    #[must_use]
    pub fn with_reason(mut self, reason: impl Into<String>) -> Self {
        self.reason = reason.into();
        self
    }

    /// Número de saltos de red del pipeline.
    #[must_use]
    pub const fn hops(&self) -> usize {
        self.nodes.len().saturating_sub(1)
    }

    /// Cabeza del pipeline.
    #[must_use]
    pub fn head(&self) -> Option<&str> {
        self.nodes.first().map(String::as_str)
    }

    /// Cola del pipeline.
    #[must_use]
    pub fn tail(&self) -> Option<&str> {
        self.nodes.last().map(String::as_str)
    }

    /// Índice de un nodo en la ruta.
    #[must_use]
    pub fn position(&self, node_id: &str) -> Option<usize> {
        self.nodes.iter().position(|node| node == node_id)
    }
}

/// Mapa de estados indexado por identificador de nodo.
pub type NodeStates = BTreeMap<String, NodeState>;

/// Resuelve la ventana de capas a cubrir.
pub(crate) fn resolve_window(
    request: RoutingRequest,
    alive: &[&NodeState],
) -> Result<(u32, u32), RoutingError> {
    request.validate()?;
    if let Some(window) = request.layer_range {
        return Ok(window);
    }
    if alive.is_empty() {
        return Err(RoutingError::NoAliveNodes);
    }
    let first = alive
        .iter()
        .filter_map(|state| state.first_served_layer())
        .min()
        .ok_or(RoutingError::NoAliveNodes)?;
    let last = alive
        .iter()
        .filter_map(|state| state.last_served_layer())
        .max()
        .ok_or(RoutingError::NoRouteAvailable { first, last: first })?;
    Ok((first, last))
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
    use mesh_scheduler::LayerRange;

    fn state(latency: f64, load: f64, score: f64) -> NodeState {
        NodeState::new("n", vec![LayerRange { first: 0, last: 3 }])
            .with_latency_ms(latency)
            .with_load(load)
            .with_capacity_score(score)
    }

    #[test]
    fn node_cost_scales_with_load_and_capacity() {
        let idle = state(10.0, 0.0, 5.0);
        let loaded = state(10.0, 0.9, 5.0);
        let strong = state(10.0, 0.0, 50.0);
        let weights = RouteWeights::default();
        assert!(node_cost(&loaded, weights) > node_cost(&idle, weights));
        assert!(node_cost(&idle, weights) > node_cost(&strong, weights));
        assert!(node_cost(&strong, weights) > 0.0);
    }

    #[test]
    fn route_cost_adds_hops_and_prompt() {
        let single = state(10.0, 0.0, 5.0);
        let other = state(10.0, 0.0, 5.0);
        let weights = RouteWeights::default();
        assert!(f64::is_infinite(route_cost(&[], weights, 0)));
        let one = route_cost(&[&single], weights, 0);
        let two = route_cost(&[&single, &other], weights, 0);
        assert!(two > one);
        assert!(route_cost(&[&single], weights, 4096) > one);
    }

    #[test]
    fn route_helpers() {
        let route = Route::new(vec!["a".to_owned(), "b".to_owned()], 1.0, "ncm");
        assert_eq!(route.hops(), 1);
        assert_eq!(route.head(), Some("a"));
        assert_eq!(route.tail(), Some("b"));
        assert_eq!(route.position("b"), Some(1));
        assert_eq!(route.position("z"), None);
        assert!(!route.degraded);
        assert_eq!(Route::new(Vec::new(), 0.0, "m").hops(), 0);
    }

    #[test]
    fn weights_validation() {
        assert!(RouteWeights::default().validate().is_ok());
        let bad = RouteWeights {
            latency: -1.0,
            ..RouteWeights::default()
        };
        assert!(bad.validate().is_err());
    }

    #[test]
    fn request_validation_and_window() {
        let bad = RoutingRequest::window(5, 1);
        assert!(bad.validate().is_err());
        let sized = RoutingRequest::window(0, 3).with_prompt_tokens(512);
        assert_eq!(sized.prompt_tokens, 512);
        assert_eq!(sized.layer_range, Some((0, 3)));
    }
}
