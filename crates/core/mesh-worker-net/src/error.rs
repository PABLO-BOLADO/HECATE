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
    /// Se agotaron todas las alternativas configuradas para un salto.
    ///
    /// Distinto de [`WorkerError::Peer`], y la diferencia importa al diagnosticar: `Peer` dice que
    /// **un** par falló; esto dice que se probaron **todas** las direcciones que el plano de
    /// control puso para esa capa y ninguna contestó. Con una sola alternativa los dos mensajes
    /// coincidían y por eso el ADR 0022 no pedía una variante nueva; con varias, un error que sólo
    /// nombra la última oculta los intentos anteriores y hace imposible saber si el problema es un
    /// nodo o una cadena entera mal cableada.
    #[error("sin ruta para la capa {layer}: fallaron {tried:?}")]
    NoRoute {
        /// Capa que se intentaba alcanzar.
        layer: u32,
        /// Direcciones probadas, en orden.
        tried: Vec<String>,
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

/// Convierte un fallo de transporte en un fallo de nodo remoto.
///
/// Sin esta conversión, cada llamada a un flujo tendría que envolver el error a mano, y lo que se
/// perdería no es código: es el **motivo**. Un `TransportError::Closed` y un
/// `TransportError::Protocol` significan cosas distintas para quien depura —el par colgó frente a
/// el par nos habló mal— y colapsarlos en un `Io` genérico borra esa distinción.
impl From<crate::transport::TransportError> for WorkerError {
    fn from(error: crate::transport::TransportError) -> Self {
        match error {
            crate::transport::TransportError::Io(source) => Self::Io {
                context: "transporte".to_owned(),
                source,
            },
            otro => Self::Peer {
                peer: "transporte".to_owned(),
                detail: otro.to_string(),
            },
        }
    }
}
