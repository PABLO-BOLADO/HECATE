//! Estado instantáneo de un nodo tal y como lo ve el router.

use mesh_scheduler::LayerRange;
use serde::{Deserialize, Serialize};

use crate::error::RoutingError;

/// Latencia asumida para nodos sin telemetría disponible.
pub const DEFAULT_LATENCY_MS: f64 = 25.0;

/// Capacidad asumida para nodos sin puntuación conocida.
pub const DEFAULT_CAPACITY_SCORE: f64 = 1.0;

/// Estado instantáneo de un nodo durante el enrutamiento.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct NodeState {
    /// Identificador del nodo.
    pub node_id: String,
    /// Latencia medida (EWMA) hacia el nodo, en milisegundos.
    pub latency_ms: f64,
    /// Carga normalizada en `[0, 1]`.
    pub current_load: f64,
    /// Puntuación de capacidad calculada por el planificador.
    pub capacity_score: f64,
    /// Rangos de capas que el nodo puede ejecutar.
    pub served_layers: Vec<LayerRange>,
    /// `false` si el nodo está marcado como caído.
    pub alive: bool,
}

impl NodeState {
    /// Crea un estado sano con los valores por defecto de telemetría.
    #[must_use]
    pub fn new(node_id: impl Into<String>, served_layers: Vec<LayerRange>) -> Self {
        Self {
            node_id: node_id.into(),
            latency_ms: DEFAULT_LATENCY_MS,
            current_load: 0.0,
            capacity_score: DEFAULT_CAPACITY_SCORE,
            served_layers,
            alive: true,
        }
    }

    /// Añade la latencia medida.
    #[must_use]
    pub const fn with_latency_ms(mut self, latency_ms: f64) -> Self {
        self.latency_ms = latency_ms;
        self
    }

    /// Añade la carga instantánea.
    #[must_use]
    pub const fn with_load(mut self, current_load: f64) -> Self {
        self.current_load = current_load;
        self
    }

    /// Añade la puntuación de capacidad.
    #[must_use]
    pub const fn with_capacity_score(mut self, capacity_score: f64) -> Self {
        self.capacity_score = capacity_score;
        self
    }

    /// Marca el nodo como caído o vivo.
    #[must_use]
    pub const fn with_alive(mut self, alive: bool) -> Self {
        self.alive = alive;
        self
    }

    /// Valida los rangos del estado.
    ///
    /// # Errors
    /// Devuelve [`RoutingError::InvalidNodeState`] si algún campo está fuera de rango.
    pub fn validate(&self) -> Result<(), RoutingError> {
        if self.node_id.is_empty() {
            return Err(RoutingError::InvalidNodeState("node_id vacío".to_owned()));
        }
        if !self.latency_ms.is_finite() || self.latency_ms < 0.0 {
            return Err(RoutingError::InvalidNodeState(format!(
                "{}: latency_ms inválida ({})",
                self.node_id, self.latency_ms
            )));
        }
        if !(0.0..=1.0).contains(&self.current_load) {
            return Err(RoutingError::InvalidNodeState(format!(
                "{}: current_load fuera de [0, 1] ({})",
                self.node_id, self.current_load
            )));
        }
        if !self.capacity_score.is_finite() || self.capacity_score < 0.0 {
            return Err(RoutingError::InvalidNodeState(format!(
                "{}: capacity_score inválida ({})",
                self.node_id, self.capacity_score
            )));
        }
        for range in &self.served_layers {
            if range.first > range.last {
                return Err(RoutingError::InvalidNodeState(format!(
                    "{}: rango inválido {} > {}",
                    self.node_id, range.first, range.last
                )));
            }
        }
        Ok(())
    }

    /// Indica si el nodo puede ejecutar `layer`.
    #[must_use]
    pub fn serves(&self, layer: u32) -> bool {
        self.served_layers.iter().any(|range| range.contains(layer))
    }

    /// Indica si el nodo puede **empezar** en `layer` (frontera de fragmento).
    #[must_use]
    pub fn starts_at(&self, layer: u32) -> bool {
        self.served_layers.iter().any(|range| range.first == layer)
    }

    /// Última capa alcanzable empezando en `layer` sin cambiar de nodo.
    #[must_use]
    pub fn run_from(&self, layer: u32) -> Option<u32> {
        self.served_layers
            .iter()
            .filter(|range| range.first == layer)
            .map(|range| range.last)
            .max()
    }

    /// Primera capa servida (`None` si no sirve ninguna).
    #[must_use]
    pub fn first_served_layer(&self) -> Option<u32> {
        self.served_layers.iter().map(|range| range.first).min()
    }

    /// Última capa servida (`None` si no sirve ninguna).
    #[must_use]
    pub fn last_served_layer(&self) -> Option<u32> {
        self.served_layers.iter().map(|range| range.last).max()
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

    fn state() -> NodeState {
        NodeState::new(
            "n",
            vec![
                LayerRange { first: 0, last: 3 },
                LayerRange { first: 8, last: 11 },
            ],
        )
    }

    #[test]
    fn serves_and_starts() {
        let state = state();
        assert!(state.serves(0));
        assert!(state.serves(9));
        assert!(!state.serves(5));
        assert!(state.starts_at(0));
        assert!(state.starts_at(8));
        assert!(!state.starts_at(1));
        assert_eq!(state.run_from(0), Some(3));
        assert_eq!(state.run_from(1), None);
        assert_eq!(state.first_served_layer(), Some(0));
        assert_eq!(state.last_served_layer(), Some(11));
        state.validate().expect("válido");
    }

    #[test]
    fn empty_state_has_no_layers() {
        let state = NodeState::new("n", Vec::new());
        assert_eq!(state.first_served_layer(), None);
        assert_eq!(state.last_served_layer(), None);
        assert!(!state.serves(0));
    }

    #[test]
    fn validation_rejects_bad_values() {
        assert!(
            NodeState::new("", Vec::new()).validate().is_err(),
            "node_id vacío"
        );
        assert!(
            NodeState::new("n", Vec::new())
                .with_latency_ms(-1.0)
                .validate()
                .is_err()
        );
        assert!(
            NodeState::new("n", Vec::new())
                .with_load(2.0)
                .validate()
                .is_err()
        );
        assert!(
            NodeState::new("n", Vec::new())
                .with_capacity_score(-1.0)
                .validate()
                .is_err()
        );
        let mut broken = NodeState::new("n", Vec::new());
        broken.served_layers.push(LayerRange { first: 5, last: 1 });
        assert!(broken.validate().is_err());
    }

    #[test]
    fn json_roundtrip() {
        let state = state().with_latency_ms(3.5).with_load(0.25);
        let json = serde_json::to_string(&state).expect("serializa");
        let restored: NodeState = serde_json::from_str(&json).expect("deserializa");
        assert_eq!(state, restored);
    }
}
