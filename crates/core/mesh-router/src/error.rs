//! Errores del subsistema de enrutamiento.

use thiserror::Error;

/// Error base del router.
#[derive(Debug, Clone, PartialEq, Eq, Error)]
pub enum RoutingError {
    /// No hay ningún nodo vivo.
    #[error("todos los nodos están caídos")]
    NoAliveNodes,
    /// Ningún nodo vivo cubre la ventana de capas solicitada.
    #[error("ningún nodo vivo cubre las capas {first}-{last}")]
    NoRouteAvailable {
        /// Primera capa de la ventana.
        first: u32,
        /// Última capa de la ventana.
        last: u32,
    },
    /// La ventana de capas solicitada es inválida.
    #[error("ventana de capas inválida: {first} > {last}")]
    InvalidWindow {
        /// Primera capa.
        first: u32,
        /// Última capa.
        last: u32,
    },
    /// Un nodo declara un estado inconsistente.
    #[error("estado de nodo inválido: {0}")]
    InvalidNodeState(String),
    /// No hay réplica viable y la degradación está deshabilitada.
    #[error("fallo de enrutamiento: {0}")]
    Unrecoverable(String),
    /// Los pesos del coste son inválidos.
    #[error("pesos de coste inválidos: {0}")]
    InvalidWeights(String),
    /// Ningún pipeline del enjambre sirve el modelo solicitado.
    #[error("ningún pipeline sirve el modelo {0:?}")]
    NoSuchModel(String),
    /// Una entrada de configuración no es utilizable.
    ///
    /// Se añadió con el catálogo de expertos: registrar dos veces el mismo identificador, o uno
    /// sin modelo, es un error que se descubre en la primera petición si no se rechaza al cargar.
    #[error("configuración inválida: {0}")]
    Configuracion(String),
}

/// Alias histórico: el fallo controlado de failover es un [`RoutingError`].
pub type RoutingFailure = RoutingError;
