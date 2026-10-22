//! Errores del worker y del transporte entre nodos.

use thiserror::Error;

/// Error del worker, del protocolo o del plano de datos.
#[derive(Debug, Error)]
pub enum WorkerError {
    /// Fallo de entrada/salida de red.
    #[error("error de red en {context}: {source}")]
    Io {
        /// Operación que fallaba.
        context: String,
        /// Error original.
        #[source]
        source: std::io::Error,
    },
    /// La configuración del nodo es inválida.
    #[error("configuración inválida: {0}")]
    Config(String),
    /// La cabecera recibida no es válida o falta un campo obligatorio.
    #[error("cabecera inválida: {0}")]
    Header(String),
    /// La trama excede el límite permitido.
    #[error("trama de {actual} bytes supera el máximo de {max}")]
    FrameTooLarge {
        /// Tamaño recibido.
        actual: usize,
        /// Tamaño máximo permitido.
        max: usize,
    },
    /// Las activaciones no son válidas.
    #[error("activaciones inválidas: {0}")]
    Activations(String),
    /// El plano de datos devolvió un error gRPC o no está disponible.
    #[error("plano de datos inaccesible: {0}")]
    DataPlane(String),
    /// El nodo remoto no responde o responde con un error.
    #[error("nodo remoto {peer}: {detail}")]
    Peer {
        /// Dirección del nodo remoto.
        peer: String,
        /// Detalle del fallo.
        detail: String,
    },
    /// La operación solicitada no existe.
    #[error("operación desconocida: {0}")]
    UnknownOp(String),
    /// El nodo no puede empezar en esa capa.
    #[error("{node} no puede empezar en la capa {layer} (fragmentos: {layers})")]
    UnservableLayer {
        /// Nodo consultado.
        node: String,
        /// Capa solicitada.
        layer: u32,
        /// Fragmenos disponibles, formateados.
        layers: String,
    },
    /// Fallo del servidor gRPC interno (mock o plano de datos local).
    #[error("servidor gRPC: {0}")]
    Transport(String),
}
