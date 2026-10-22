//! Errores del planificador de capas.

use thiserror::Error;

/// Error de configuración del plan de reparto.
#[derive(Debug, Clone, PartialEq, Eq, Error)]
pub enum ShardingError {
    /// No se ha proporcionado ningún nodo.
    #[error("se necesita al menos un nodo para construir el plan")]
    NoNodes,
    /// `total_layers` debe ser positivo.
    #[error("total_layers debe ser positivo")]
    NoLayers,
    /// Se pidió un enjambre sin ningún pipeline.
    #[error("se necesita al menos un pipeline")]
    NoPipelines,
    /// Hay dos nodos con el mismo identificador.
    #[error("identificador de nodo duplicado: {0}")]
    DuplicateNode(String),
    /// El mínimo de capas por nodo no cabe en el modelo.
    #[error("{nodes} nodos con mínimo {minimum} capas no caben en {total} capas")]
    MinimumTooLarge {
        /// Número de nodos.
        nodes: usize,
        /// Mínimo configurado.
        minimum: u32,
        /// Capas totales.
        total: u32,
    },
    /// La fracción de cabeza replicada está fuera de `[0, 1)`.
    #[error("replicate_head_ratio debe estar en [0, 1)")]
    InvalidHeadRatio,
    /// Los pesos de capacidad son inválidos.
    #[error("pesos de capacidad inválidos: {0}")]
    InvalidWeights(String),
    /// El reparto no pudo completarse (invariante interno).
    #[error("no se pudo repartir: {0}")]
    Unassignable(String),
    /// Perfil de modelo o de nodo con campos inconsistentes.
    #[error("configuración inválida: {0}")]
    InvalidConfig(String),
    /// El plan generado no satisface sus invariantes.
    #[error("plan inválido: {0}")]
    InvalidPlan(String),
    /// La memoria disponible no permite alojar el modelo.
    #[error("capacidad insuficiente: {0}")]
    InsufficientCapacity(String),
}
