//! Capacidades declaradas por cada nodo del clúster.

use serde::{Deserialize, Serialize};

use crate::{error::ShardingError, weights::CapacityWeights};

/// Suelo de la puntuación para evitar divisiones por cero en nodos casi vacíos.
pub const MIN_SCORE: f64 = 1e-3;

/// Capacidades declaradas por un nodo del clúster.
///
/// Todos los campos numéricos son no negativos; `current_load` además debe estar en
/// `[0, 1]`. La validación se hace en [`NodeCapacity::validate`] para que la
/// deserialización de un fichero de configuración pueda informar del problema exacto.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct NodeCapacity {
    /// Identificador estable y único dentro del clúster.
    pub node_id: String,
    /// VRAM utilizable en gigabytes.
    pub vram_gb: f64,
    /// RAM del sistema en gigabytes (los expertos NCM viven aquí).
    pub ram_gb: f64,
    /// Potencia de la NPU en TOPS (0.0 si el nodo no tiene NPU).
    #[serde(default)]
    pub npu_tops: f64,
    /// Latencia base medida hacia el nodo, en milisegundos.
    #[serde(default = "default_latency_ms")]
    pub latency_ms: f64,
    /// Carga actual normalizada en `[0, 1]`.
    #[serde(default)]
    pub current_load: f64,
    /// Dirección de escucha del nodo.
    #[serde(default = "default_host")]
    pub host: String,
    /// Puerto de escucha del worker (0 = asignado por el sistema).
    #[serde(default)]
    pub port: u16,
}

const fn default_latency_ms() -> f64 {
    1.0
}

fn default_host() -> String {
    "127.0.0.1".to_owned()
}

impl NodeCapacity {
    /// Crea un nodo con valores por defecto para NPU, latencia, carga y red.
    #[must_use]
    pub fn new(node_id: impl Into<String>, vram_gb: f64, ram_gb: f64) -> Self {
        Self {
            node_id: node_id.into(),
            vram_gb,
            ram_gb,
            npu_tops: 0.0,
            latency_ms: default_latency_ms(),
            current_load: 0.0,
            host: default_host(),
            port: 0,
        }
    }

    /// Añade NPU declarada.
    #[must_use]
    pub const fn with_npu(mut self, npu_tops: f64) -> Self {
        self.npu_tops = npu_tops;
        self
    }

    /// Añade la latencia base declarada.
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

    /// Fija la dirección de escucha.
    #[must_use]
    pub fn with_address(mut self, host: impl Into<String>, port: u16) -> Self {
        self.host = host.into();
        self.port = port;
        self
    }

    /// Valida los rangos de todos los campos.
    ///
    /// # Errors
    /// Devuelve [`ShardingError::NoNodes`] si el identificador está vacío y
    /// [`ShardingError::InvalidWeights`] si algún valor está fuera de rango.
    pub fn validate(&self) -> Result<(), ShardingError> {
        if self.node_id.is_empty() {
            return Err(ShardingError::NoNodes);
        }
        let axes = [
            ("vram_gb", self.vram_gb),
            ("ram_gb", self.ram_gb),
            ("npu_tops", self.npu_tops),
            ("latency_ms", self.latency_ms),
            ("current_load", self.current_load),
        ];
        for (name, value) in axes {
            if !value.is_finite() || value < 0.0 {
                return Err(ShardingError::InvalidWeights(format!(
                    "{}: {name} debe ser finito y no negativo ({value})",
                    self.node_id
                )));
            }
        }
        if self.current_load > 1.0 {
            return Err(ShardingError::InvalidWeights(format!(
                "{}: current_load debe estar en [0, 1] ({})",
                self.node_id, self.current_load
            )));
        }
        Ok(())
    }

    /// Puntuación de capacidad con la penalización de carga aplicada.
    ///
    /// # Errors
    /// Propaga los errores de [`NodeCapacity::validate`] y de la normalización de pesos.
    pub fn capacity_score(&self, weights: CapacityWeights) -> Result<f64, ShardingError> {
        self.validate()?;
        let weights = weights.normalized()?;
        Ok(self.score_with(weights, true))
    }

    /// Puntuación de capacidad sin volver a normalizar ni validar (uso interno).
    pub(crate) fn score_with(&self, weights: CapacityWeights, apply_load: bool) -> f64 {
        let score =
            weights.vram * self.vram_gb + weights.ram * self.ram_gb + weights.npu * self.npu_tops
                - weights.latency * (self.latency_ms / 100.0);
        let adjusted = if apply_load {
            score * (1.0 - 0.5 * self.current_load)
        } else {
            score
        };
        adjusted.max(MIN_SCORE)
    }

    /// Dirección de escucha como `host:port`.
    #[must_use]
    pub fn address(&self) -> String {
        format!("{}:{}", self.host, self.port)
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

    fn cluster() -> Vec<NodeCapacity> {
        vec![
            NodeCapacity::new("gpu", 6.0, 32.0).with_latency_ms(2.0),
            NodeCapacity::new("mini", 0.0, 16.0)
                .with_npu(8.0)
                .with_latency_ms(4.0),
            NodeCapacity::new("laptop", 2.0, 16.0)
                .with_npu(2.0)
                .with_latency_ms(8.0),
        ]
    }

    #[test]
    fn builder_sets_defaults() {
        let node = NodeCapacity::new("n1", 6.0, 32.0);
        assert_eq!(node.node_id, "n1");
        assert!((node.latency_ms - 1.0).abs() < f64::EPSILON);
        assert_eq!(node.host, "127.0.0.1");
        assert_eq!(node.port, 0);
        assert_eq!(node.address(), "127.0.0.1:0");
        assert!(node.validate().is_ok());
    }

    #[test]
    fn score_orders_gpu_above_npu_only_node() {
        let nodes = cluster();
        let scores: Vec<f64> = nodes
            .iter()
            .map(|node| {
                node.capacity_score(CapacityWeights::default())
                    .expect("válido")
            })
            .collect();
        assert!(scores[0] > scores[1], "{scores:?}");
        assert!(scores[1] > scores[2], "{scores:?}");
        assert!(scores[2] > 0.0);
    }

    #[test]
    fn load_and_latency_penalise() {
        let idle = NodeCapacity::new("a", 4.0, 8.0);
        let busy = NodeCapacity::new("b", 4.0, 8.0).with_load(1.0);
        let slow = NodeCapacity::new("c", 4.0, 8.0).with_latency_ms(500.0);
        let weights = CapacityWeights::default().normalized().expect("válidos");
        let idle_score = idle.score_with(weights, true);
        assert!(((busy.score_with(weights, true)) - idle_score * 0.5).abs() < 1e-12);
        assert!(slow.score_with(weights, true) < idle_score);
        assert!((busy.score_with(weights, false) - idle_score).abs() < 1e-12);
    }

    #[test]
    fn rejects_invalid_values() {
        assert!(NodeCapacity::new("", 1.0, 1.0).validate().is_err());
        assert!(NodeCapacity::new("n", -1.0, 1.0).validate().is_err());
        assert!(
            NodeCapacity::new("n", 1.0, 1.0)
                .with_load(1.5)
                .validate()
                .is_err()
        );
        assert!(NodeCapacity::new("n", f64::NAN, 1.0).validate().is_err());
    }

    #[test]
    fn score_never_below_floor() {
        let node = NodeCapacity::new("void", 0.0, 0.0);
        let weights = CapacityWeights::default().normalized().expect("válidos");
        assert!((node.score_with(weights, true) - MIN_SCORE).abs() < f64::EPSILON);
    }

    #[test]
    fn json_roundtrip() {
        let node = NodeCapacity::new("n1", 6.0, 32.0)
            .with_npu(4.0)
            .with_address("10.0.0.9", 7010);
        let json = serde_json::to_string(&node).expect("serializa");
        let restored: NodeCapacity = serde_json::from_str(&json).expect("deserializa");
        assert_eq!(node, restored);
    }
}
