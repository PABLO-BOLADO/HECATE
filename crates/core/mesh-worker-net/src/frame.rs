//! Protocolo de trama entre nodos del pipeline.
//!
//! Cada mensaje ocupa una trama con dos longitudes al principio:
//!
//! ```text
//! +----------------+----------------+------------------+---------------------+
//! | u32 BE         | u32 BE         | JSON (UTF-8)     | payload binario     |
//! | longitud total | longitud cabec. | cabecera        | activaciones f32 LE |
//! +----------------+----------------+------------------+---------------------+
//!        4 B              4 B            variable            rows*cols*4 B
//! ```
//!
//! La cabecera es JSON porque pesa ~120 bytes frente a los megabytes de activaciones
//! de una petición real: se puede leer con `tcpdump` y no mueve la aguja del coste,
//! mientras que el payload va en binario crudo y se reenvía sin reinterpretarlo.

use bytes::Bytes;
use serde::{Deserialize, Serialize};
use tokio::io::{AsyncRead, AsyncReadExt, AsyncWrite, AsyncWriteExt};

use crate::error::WorkerError;

/// Longitud máxima de una cabecera JSON (8 KiB).
pub const MAX_HEADER_BYTES: usize = 8 * 1024;

/// Longitud máxima de un payload (64 MiB).
pub const MAX_PAYLOAD_BYTES: usize = 64 * 1024 * 1024;

/// Operación transportada en la cabecera.
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Op {
    /// Operación ausente (cabecera en construcción).
    #[default]
    Unknown,
    /// Ejecuta las capas locales y reenvía o responde.
    Forward,
    /// Respuesta final del último nodo del pipeline.
    ForwardResult,
    /// Estado del nodo (contrato `alive`/`load`/`latency_ms`).
    Health,
    /// Descripción del nodo: capas, `d_model`, siguiente salto.
    Describe,
    /// Detiene el nodo de forma ordenada.
    Shutdown,
    /// Error controlado; el cliente lo convierte en excepción.
    Error,
}

impl Op {
    /// Representación textual para logs.
    #[must_use]
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::Unknown => "unknown",
            Self::Forward => "forward",
            Self::ForwardResult => "forward_result",
            Self::Health => "health",
            Self::Describe => "describe",
            Self::Shutdown => "shutdown",
            Self::Error => "error",
        }
    }
}

/// Cabecera de un mensaje del pipeline.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct HopHeader {
    /// Operación solicitada.
    pub op: Op,
    /// Identificador de traza de la petición.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub request_id: Option<String>,
    /// Capa por la que debe empezar el fragmento a ejecutar.
    #[serde(default, skip_serializing_if = "is_zero_u32")]
    pub next_layer: u32,
    /// Filas (tokens) del payload.
    #[serde(default, skip_serializing_if = "is_zero_u32")]
    pub rows: u32,
    /// Columnas (`d_model`) del payload.
    #[serde(default, skip_serializing_if = "is_zero_u32")]
    pub cols: u32,
    /// Nodos que han participado, en orden.
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub trace: Vec<String>,
    /// Nodo que responde.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub node_id: Option<String>,
    /// Última capa ejecutada (inclusive) en la respuesta.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub last_layer: Option<u32>,
    /// Tiempo de cómputo del plano de datos, en microsegundos.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub compute_us: Option<u64>,
    /// Mensaje de error, si `op == Error`.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub error: Option<String>,
    /// Carga normalizada del nodo (0..1) en `health` y `forward_result`.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub load: Option<f64>,
    /// Latencia EWMA del plano de datos, en milisegundos.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub latency_ms: Option<f64>,
    /// Peticiones servidas por el nodo.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub served_requests: Option<u64>,
    /// Peticiones fallidas del nodo.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub failed_requests: Option<u64>,
    /// Capas servibles del nodo, en formato `[[first, last], ...]`.
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub layers: Vec<(u32, u32)>,
    /// Dimensión de activaciones del nodo.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub d_model: Option<u32>,
    /// Siguiente salto configurado (`host:port`), si lo hay.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub next_hop: Option<String>,
    /// Token compartido del enjambre.
    ///
    /// Viaja en cada trama, no sólo en el saludo: una trama se atiende o se rechaza por sí
    /// sola, así que la comprobación no puede depender del estado de la conexión. Un worker
    /// con token configurado descarta cualquier trama que no lo traiga.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub auth: Option<String>,
}

/// Predicado de `serde` para omitir campos numéricos con valor cero.
///
/// `serde` exige la firma `fn(&T) -> bool`, de ahí el paso por referencia de un tipo
/// `Copy`.
#[allow(clippy::trivially_copy_pass_by_ref)]
fn is_zero_u32(value: &u32) -> bool {
    *value == 0
}

impl HopHeader {
    /// Cabecera de una petición de inferencia.
    #[must_use]
    pub fn forward(request_id: Option<String>, next_layer: u32, rows: u32, cols: u32) -> Self {
        Self {
            op: Op::Forward,
            request_id,
            next_layer,
            rows,
            cols,
            ..Self::default()
        }
    }

    /// Cabecera de error.
    #[must_use]
    pub fn error(request_id: Option<String>, message: impl Into<String>) -> Self {
        Self {
            op: Op::Error,
            request_id,
            error: Some(message.into()),
            ..Self::default()
        }
    }

    /// Cabecera de una consulta simple (`health`, `describe`, `shutdown`).
    #[must_use]
    pub fn query(op: Op) -> Self {
        Self {
            op,
            ..Self::default()
        }
    }

    /// Añade el token de enjambre a la cabecera.
    #[must_use]
    pub fn with_auth(mut self, token: Option<String>) -> Self {
        self.auth = token;
        self
    }
}

/// Trama completa: cabecera decodificada y payload crudo.
#[derive(Debug, Clone)]
pub struct Frame {
    /// Cabecera decodificada.
    pub header: HopHeader,
    /// Activaciones `f32` little-endian.
    pub payload: Bytes,
}

impl Frame {
    /// Construye una trama.
    #[must_use]
    pub fn new(header: HopHeader, payload: impl Into<Bytes>) -> Self {
        Self {
            header,
            payload: payload.into(),
        }
    }

    /// Serializa la trama a bytes listos para un único `write_all`.
    ///
    /// # Errors
    /// Devuelve [`WorkerError::FrameTooLarge`] si la cabecera o el payload exceden los
    /// límites del protocolo.
    pub fn encode(&self) -> Result<Vec<u8>, WorkerError> {
        let header = serde_json::to_vec(&self.header)
            .map_err(|err| WorkerError::Header(format!("no serializable: {err}")))?;
        if header.len() > MAX_HEADER_BYTES {
            return Err(WorkerError::FrameTooLarge {
                actual: header.len(),
                max: MAX_HEADER_BYTES,
            });
        }
        if self.payload.len() > MAX_PAYLOAD_BYTES {
            return Err(WorkerError::FrameTooLarge {
                actual: self.payload.len(),
                max: MAX_PAYLOAD_BYTES,
            });
        }
        let header_len = u32::try_from(header.len())
            .map_err(|_| WorkerError::Header("cabecera demasiado larga".to_owned()))?;
        let total_len = u32::try_from(header.len() + self.payload.len()).map_err(|_| {
            WorkerError::FrameTooLarge {
                actual: header.len() + self.payload.len(),
                max: MAX_PAYLOAD_BYTES,
            }
        })?;
        let mut buffer = Vec::with_capacity(8 + header.len() + self.payload.len());
        buffer.extend_from_slice(&total_len.to_be_bytes());
        buffer.extend_from_slice(&header_len.to_be_bytes());
        buffer.extend_from_slice(&header);
        buffer.extend_from_slice(&self.payload);
        Ok(buffer)
    }

    /// Escribe la trama en un stream (una sola llamada de escritura).
    ///
    /// # Errors
    /// Devuelve [`WorkerError::Io`] si la escritura falla.
    pub async fn write_to<W>(&self, writer: &mut W) -> Result<(), WorkerError>
    where
        W: AsyncWrite + Unpin,
    {
        let bytes = self.encode()?;
        writer
            .write_all(&bytes)
            .await
            .map_err(|source| io_error("escritura de trama", source))?;
        writer
            .flush()
            .await
            .map_err(|source| io_error("flush de trama", source))
    }

    /// Decodifica una trama de un buffer ya leído.
    ///
    /// Existe porque [`Frame::read_from`] exige un `AsyncRead`, y un motor de transporte genérico
    /// (ver [`crate::TransportEngine`]) entrega **bytes**, no streams. Separar el análisis del
    /// transporte permite que la misma trama viaje por TCP, por un canal en memoria o por lo que
    /// venga, sin duplicar el formato.
    ///
    /// # Errors
    /// Devuelve [`WorkerError::FrameTooLarge`] si las longitudes declaradas no cuadran con el
    /// buffer o exceden los límites, y [`WorkerError::Header`] si la cabecera no es decodificable.
    pub fn decode(bytes: &[u8]) -> Result<Self, WorkerError> {
        if bytes.len() < 8 {
            return Err(WorkerError::Header(format!(
                "prefijo incompleto: {} bytes",
                bytes.len()
            )));
        }
        let total_len = u32::from_be_bytes([bytes[0], bytes[1], bytes[2], bytes[3]]) as usize;
        let header_len = u32::from_be_bytes([bytes[4], bytes[5], bytes[6], bytes[7]]) as usize;
        if header_len > MAX_HEADER_BYTES {
            return Err(WorkerError::FrameTooLarge {
                actual: header_len,
                max: MAX_HEADER_BYTES,
            });
        }
        if total_len < header_len || total_len - header_len > MAX_PAYLOAD_BYTES {
            return Err(WorkerError::FrameTooLarge {
                actual: total_len,
                max: MAX_PAYLOAD_BYTES + MAX_HEADER_BYTES,
            });
        }
        if bytes.len() - 8 < total_len {
            return Err(WorkerError::Header(format!(
                "trama truncada: se esperaban {} bytes de cuerpo y llegaron {}",
                total_len,
                bytes.len() - 8
            )));
        }
        let body = &bytes[8..8 + total_len];
        let header: HopHeader = serde_json::from_slice(&body[..header_len])
            .map_err(|err| WorkerError::Header(format!("no decodificable: {err}")))?;
        let payload = Bytes::copy_from_slice(&body[header_len..]);
        Ok(Self { header, payload })
    }

    /// Lee una trama de un stream.
    ///
    /// Delega el análisis en [`Frame::decode`] para que el formato esté escrito **una sola vez**:
    /// con dos copias, un cambio en el prefijo se aplicaría en una y no en la otra, y el desajuste
    /// sólo se vería en producción.
    ///
    /// # Errors
    /// Devuelve [`WorkerError::Io`] si el par cierra la conexión y
    /// [`WorkerError::FrameTooLarge`] si la trama declarada excede el límite.
    pub async fn read_from<R>(reader: &mut R) -> Result<Self, WorkerError>
    where
        R: AsyncRead + Unpin,
    {
        let mut prefix = [0_u8; 8];
        reader
            .read_exact(&mut prefix)
            .await
            .map_err(|source| io_error("lectura de prefijo", source))?;
        let total_len = u32::from_be_bytes([prefix[0], prefix[1], prefix[2], prefix[3]]) as usize;
        let header_len = u32::from_be_bytes([prefix[4], prefix[5], prefix[6], prefix[7]]) as usize;
        // Estas dos comprobaciones van **antes** de leer el cuerpo y no se delegan en `decode`,
        // aunque éste también las haga: si `total_len` es absurdo, leer primero para rechazar
        // después significa reservar memoria según lo que diga un par hostil.
        if header_len > MAX_HEADER_BYTES {
            return Err(WorkerError::FrameTooLarge {
                actual: header_len,
                max: MAX_HEADER_BYTES,
            });
        }
        if total_len < header_len || total_len - header_len > MAX_PAYLOAD_BYTES {
            return Err(WorkerError::FrameTooLarge {
                actual: total_len,
                max: MAX_PAYLOAD_BYTES + MAX_HEADER_BYTES,
            });
        }
        let mut body = vec![0_u8; total_len];
        reader
            .read_exact(&mut body)
            .await
            .map_err(|source| io_error("lectura de cuerpo", source))?;
        let mut completa = Vec::with_capacity(8 + total_len);
        completa.extend_from_slice(&prefix);
        completa.extend_from_slice(&body);
        Self::decode(&completa)
    }
}

pub(crate) fn io_error(context: &str, source: std::io::Error) -> WorkerError {
    WorkerError::Io {
        context: context.to_owned(),
        source,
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

    #[tokio::test]
    async fn frame_roundtrip() {
        let header = HopHeader::forward(Some("req-1".to_owned()), 7, 2, 3);
        let frame = Frame::new(header.clone(), vec![1_u8, 2, 3, 4]);
        let encoded = frame.encode().expect("codifica");
        let mut cursor = &encoded[..];
        let decoded = Frame::read_from(&mut cursor).await.expect("decodifica");
        assert_eq!(decoded.header, header);
        assert_eq!(decoded.payload.as_ref(), &[1_u8, 2, 3, 4]);
    }

    #[tokio::test]
    async fn empty_payload_is_valid() {
        let frame = Frame::new(HopHeader::query(Op::Health), Vec::new());
        let encoded = frame.encode().expect("codifica");
        let mut cursor = &encoded[..];
        let decoded = Frame::read_from(&mut cursor).await.expect("decodifica");
        assert_eq!(decoded.header.op, Op::Health);
        assert!(decoded.payload.is_empty());
    }

    #[test]
    fn header_json_is_compact() {
        let header = HopHeader::forward(Some("abc".to_owned()), 7, 512, 1024);
        let json = serde_json::to_string(&header).expect("serializa");
        assert!(json.len() < 200, "{json}");
        assert!(json.contains("\"op\":\"forward\""));
    }

    #[tokio::test]
    async fn rejects_oversized_header() {
        let huge = "x".repeat(MAX_HEADER_BYTES + 10);
        let mut bytes = Vec::new();
        let total = u32::try_from(huge.len()).expect("cabe");
        bytes.extend_from_slice(&total.to_be_bytes());
        bytes.extend_from_slice(&total.to_be_bytes());
        bytes.extend_from_slice(huge.as_bytes());
        let mut cursor = &bytes[..];
        assert!(matches!(
            Frame::read_from(&mut cursor).await,
            Err(WorkerError::FrameTooLarge { .. })
        ));
    }

    #[tokio::test]
    async fn rejects_inconsistent_lengths() {
        let mut bytes = Vec::new();
        bytes.extend_from_slice(&4_u32.to_be_bytes());
        bytes.extend_from_slice(&8_u32.to_be_bytes());
        let mut cursor = &bytes[..];
        assert!(matches!(
            Frame::read_from(&mut cursor).await,
            Err(WorkerError::FrameTooLarge { .. })
        ));
    }

    #[tokio::test]
    async fn truncated_stream_is_an_io_error() {
        let mut cursor = &b"\x00\x00"[..];
        assert!(matches!(
            Frame::read_from(&mut cursor).await,
            Err(WorkerError::Io { .. })
        ));
    }

    #[test]
    fn error_and_query_helpers() {
        let err = HopHeader::error(Some("r".to_owned()), "boom");
        assert_eq!(err.op, Op::Error);
        assert_eq!(err.error.as_deref(), Some("boom"));
        assert_eq!(Op::ForwardResult.as_str(), "forward_result");
        assert_eq!(Op::Describe.as_str(), "describe");
        assert_eq!(Op::Shutdown.as_str(), "shutdown");
        assert_eq!(Op::Error.as_str(), "error");
    }
}
