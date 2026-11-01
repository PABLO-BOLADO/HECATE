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

/// Versión del formato compacto.
///
/// Está en el byte 1 de cada trama compacta y sirve para dos cosas: rechazar bytes que no son de
/// este formato y poder cambiar el formato después sin adivinar qué se está leyendo.
pub const COMPACT_VERSION: u8 = 1;

/// Bytes fijos de la cabecera compacta.
///
/// # Por qué 16 y no los 14 que suman los campos propuestos
///
/// La propuesta original de este formato enumeraba `op(1) + version(1) + total_len(2) + hop(1) +
/// flags(1) + checksum(4) + reserved(4)`, que son **14**, no 16. Aquí se usan los 16 bytes con
/// campos que hacen falta de verdad:
///
/// ```text
/// [0]      op            u8
/// [1]      version       u8    = COMPACT_VERSION
/// [2..4]   total_len     u16 BE   TLV + payload
/// [4]      hop_count     u8
/// [5]      flags         u8
/// [6..10]  checksum      u32 BE   CRC32 del resto
/// [10..12] next_layer    u16 BE
/// [12..14] rows          u16 BE
/// [14..16] cols          u16 BE
/// ```
///
/// `reserved` desaparece a propósito: en un enlace LoRa de 220 bytes, cuatro bytes reservados son
/// el 1,8 % de la trama a cambio de nada. `next_layer`, `rows` y `cols` son campos que
/// `Forward` necesita siempre y que, en TLV, costarían tres bytes de etiqueta y longitud cada uno.
pub const COMPACT_HEADER_BYTES: usize = 16;

/// Códec con el que se serializa una trama.
///
/// Los dos extremos tienen que usar el mismo: un receptor en `compact` no acepta JSON y viceversa,
/// salvo que se use [`Frame::decode_auto`], que distingue por la versión y el CRC.
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq)]
pub enum Codec {
    /// Cabecera JSON con prefijo de dos longitudes. Por omisión: legible con `tcpdump`.
    #[default]
    Json,
    /// Cabecera binaria de 16 bytes más TLV. Para enlaces restringidos.
    Compact,
}

impl Codec {
    /// Nombre para logs y para la bandera de línea de órdenes.
    #[must_use]
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::Json => "json",
            Self::Compact => "compact",
        }
    }

    /// Interpreta el valor de `--frame-codec`.
    ///
    /// # Errors
    ///
    /// Devuelve el valor recibido si no es `json` ni `compact`.
    pub fn parse(raw: &str) -> Result<Self, String> {
        match raw.trim().to_ascii_lowercase().as_str() {
            "json" => Ok(Self::Json),
            "compact" => Ok(Self::Compact),
            other => Err(format!(
                "códec de trama desconocido: {other:?} (usa `json` o `compact`)"
            )),
        }
    }
}

impl std::fmt::Display for Codec {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        formatter.write_str(self.as_str())
    }
}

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
    /// Direcciones ya intentadas para este salto, en orden (`host:puerto`).
    ///
    /// Es la regla anti-bucle del ADR 0022, y son direcciones y no identificadores porque la
    /// decisión de a quién reenviar se toma sobre la tabla de reenvío, que está indexada por
    /// dirección. `trace` dice **qué nodos han servido**; esto dice **a quién se ha llamado ya**,
    /// que no es lo mismo: un nodo que rechaza la conexión no llega a servir y aun así no se debe
    /// volver a llamar en el mismo salto.
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub tried: Vec<String>,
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
    /// Cabecera del payload federado por la NCM, si el payload viene como residuo de rango.
    ///
    /// # Por qué es opcional y no un `bool`
    ///
    /// Un `federado: bool` diría que el payload va comprimido y nada más; el receptor necesita
    /// además **cuántas posiciones** y **cuál es la primera**, porque el residuo no las lleva. Y
    /// necesita el vocabulario, para rechazar el payload en vez de reconstruir basura cuando los dos
    /// extremos tienen fragmentos distintos.
    ///
    /// # Compatibilidad de cable
    ///
    /// Es `Option` con `serde(default)`: un nodo antiguo ignora el campo y trata el payload como
    /// crudo. Eso hace la federación **negociable sin cambiar la versión del protocolo**, que es lo
    /// que permite desplegarla en un enjambre ya vivo.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub federated: Option<crate::ncm_federated::FederatedHeader>,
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

    /// Escribe la trama en un stream **tal y como viaja por el cable**.
    ///
    /// El cable no es la trama: desde la `v2.3.0` el transporte antepone su propia longitud
    /// ([`crate::transport::FRAME_LEN_BYTES`]), y el códec deja de importar. Esta función escribe
    /// ese formato completo, así que un cliente hecho a mano y el `TcpStreamChannel` hablan lo
    /// mismo.
    ///
    /// Para el formato **en memoria** (un `Vec<u8>` que se pasa a otra capa, o que se compara en un
    /// test) se usa [`Frame::encode`], que no lleva el prefijo del transporte.
    ///
    /// # Errors
    /// Devuelve [`WorkerError::Io`] si la escritura falla.
    pub async fn write_to<W>(&self, writer: &mut W) -> Result<(), WorkerError>
    where
        W: AsyncWrite + Unpin,
    {
        let bytes = self.encode()?;
        let longitud = u32::try_from(bytes.len())
            .map_err(|_| WorkerError::Header("trama demasiado larga".to_owned()))?;
        writer
            .write_all(&longitud.to_be_bytes())
            .await
            .map_err(|source| io_error("escritura de longitud", source))?;
        writer
            .write_all(&bytes)
            .await
            .map_err(|source| io_error("escritura de trama", source))?;
        writer
            .flush()
            .await
            .map_err(|source| io_error("flush de trama", source))
    }

    /// Serializa la trama con el códec indicado.
    ///
    /// # Errors
    /// Las mismas que [`Frame::encode`] y [`Frame::encode_compact`].
    pub fn encode_with(&self, codec: Codec) -> Result<Vec<u8>, WorkerError> {
        match codec {
            Codec::Json => self.encode(),
            Codec::Compact => self.encode_compact(),
        }
    }

    /// Deserializa la trama con el códec indicado.
    ///
    /// # Errors
    /// Las mismas que [`Frame::decode`] y [`Frame::decode_compact`].
    pub fn decode_with(bytes: &[u8], codec: Codec) -> Result<Self, WorkerError> {
        match codec {
            Codec::Json => Self::decode(bytes),
            Codec::Compact => Self::decode_compact(bytes),
        }
    }

    /// Serializa la trama con la cabecera compacta de [`COMPACT_HEADER_BYTES`] más TLV.
    ///
    /// # Qué se gana
    ///
    /// La cabecera JSON de un `Forward` ronda los 110 bytes; la compacta son **16** más los campos
    /// variables que de verdad lleven valor. En un enlace LoRaWAN, donde la trama entera tiene que
    /// caber en 220 bytes, eso es la diferencia entre poder mandar activaciones o no poder.
    ///
    /// # Qué se pierde, y por qué se falla en vez de recortar
    ///
    /// El formato compacto **no puede representar todo** lo que el JSON:
    ///
    /// * Campos de texto de más de 255 bytes (la longitud del TLV es un `u8`).
    /// * `next_layer`, `rows` y `cols` por encima de `u16::MAX` (65 535). Un modelo con `d_model`
    ///   mayor existe; una trama de ese modelo no cabe aquí.
    /// * Más de `u16::MAX` bytes entre TLV y payload.
    ///
    /// Cuando alguno de esos límites se cruza, esta función devuelve **error**. La alternativa
    /// —recortar en silencio— mandaría una trama que el receptor interpretaría como otra cosa: sin
    /// `auth` no hay autenticación, sin `request_id` no hay cancelación. Un error se ve; un campo
    /// perdido, no.
    ///
    /// # Errors
    /// Devuelve [`WorkerError::Header`] si un campo no cabe en el formato y
    /// [`WorkerError::FrameTooLarge`] si el payload excede el máximo del protocolo.
    pub fn encode_compact(&self) -> Result<Vec<u8>, WorkerError> {
        // El bloque de `flags` del formato compacto es un `u8` y los ocho bits estan ocupados. La
        // cabecera federada no cabe, y **perderla en silencio seria el peor resultado posible**: el
        // receptor trataria el residuo como payload crudo y devolveria basura sin error. Un error se
        // ve; un campo perdido, no. Es la misma regla que ya documenta esta funcion para los campos
        // que no caben.
        if self.header.federated.is_some() {
            return Err(WorkerError::Header(
                "el codec compacto no puede representar una cabecera federada: el bloque de flags \
                 es un u8 y sus ocho bits estan ocupados. Usa `encode`, que es el formato que el \
                 transporte usa de verdad."
                    .to_owned(),
            ));
        }
        if self.payload.len() > MAX_PAYLOAD_BYTES {
            return Err(WorkerError::FrameTooLarge {
                actual: self.payload.len(),
                max: MAX_PAYLOAD_BYTES,
            });
        }
        let header = &self.header;
        let next_layer = u16::try_from(header.next_layer).map_err(|_| {
            WorkerError::Header(format!(
                "el códec compacto no admite next_layer={} (máximo {})",
                header.next_layer,
                u16::MAX
            ))
        })?;
        for (name, valor) in [("rows", header.rows), ("cols", header.cols)] {
            if valor > u32::from(u16::MAX) {
                return Err(WorkerError::Header(format!(
                    "el códec compacto no admite {name}={valor} (máximo {})",
                    u16::MAX
                )));
            }
        }

        let mut tlv = Vec::with_capacity(64);
        let mut flags = 0_u8;
        // El orden es parte del formato: el decodificador recorre los campos en este mismo orden
        // guiándose por `flags`. Un bloque TLV sin longitud propia no puede autodetectarse, así que
        // **el orden es el delimitador** y no se puede reordenar sin cambiar la versión.
        if let Some(value) = header.request_id.as_deref() {
            tlv_str(&mut tlv, TAG_REQUEST_ID, value)?;
            flags |= FLAG_REQUEST_ID;
        }
        if let Some(value) = header.node_id.as_deref() {
            tlv_str(&mut tlv, TAG_NODE_ID, value)?;
            flags |= FLAG_NODE_ID;
        }
        if let Some(value) = header.error.as_deref() {
            tlv_str(&mut tlv, TAG_ERROR, value)?;
            flags |= FLAG_ERROR;
        }
        if let Some(value) = header.auth.as_deref() {
            tlv_str(&mut tlv, TAG_AUTH, value)?;
            flags |= FLAG_AUTH;
        }
        if let Some(value) = header.next_hop.as_deref() {
            tlv_str(&mut tlv, TAG_NEXT_HOP, value)?;
            flags |= FLAG_NEXT_HOP;
        }
        if !header.trace.is_empty() {
            // Una sola entrada TLV con las cadenas concatenadas y su longitud delante de cada una.
            // Repetir la etiqueta TRACE obligaría al decodificador a adivinar cuántas hay: la
            // primera que no fuera TRACE sería el payload, y un payload que empiece por 0x11 sería
            // indistinguible.
            let mut value = Vec::new();
            for entry in &header.trace {
                let len = u8::try_from(entry.len()).map_err(|_| {
                    WorkerError::Header(format!(
                        "una entrada de la traza mide {} bytes y el TLV admite 255",
                        entry.len()
                    ))
                })?;
                value.push(len);
                value.extend_from_slice(entry.as_bytes());
            }
            tlv_num(&mut tlv, TAG_TRACE, &value);
            flags |= FLAG_TRACE;
        }
        if !header.layers.is_empty() {
            let mut value = Vec::new();
            for (first, last) in &header.layers {
                value.extend_from_slice(&first.to_be_bytes());
                value.extend_from_slice(&last.to_be_bytes());
            }
            tlv_num(&mut tlv, TAG_LAYERS, &value);
            flags |= FLAG_LAYERS;
        }
        let mut metricas = Vec::with_capacity(40);
        let mut bitmap = 0_u8;
        if let Some(value) = header.last_layer {
            bitmap |= METRIC_LAST_LAYER;
            metricas.extend_from_slice(&value.to_be_bytes());
        }
        if let Some(value) = header.compute_us {
            bitmap |= METRIC_COMPUTE_US;
            metricas.extend_from_slice(&value.to_be_bytes());
        }
        if let Some(value) = header.load {
            bitmap |= METRIC_LOAD;
            metricas.extend_from_slice(&value.to_bits().to_be_bytes());
        }
        if let Some(value) = header.latency_ms {
            bitmap |= METRIC_LATENCY_MS;
            metricas.extend_from_slice(&value.to_bits().to_be_bytes());
        }
        if let Some(value) = header.served_requests {
            bitmap |= METRIC_SERVED;
            metricas.extend_from_slice(&value.to_be_bytes());
        }
        if let Some(value) = header.failed_requests {
            bitmap |= METRIC_FAILED;
            metricas.extend_from_slice(&value.to_be_bytes());
        }
        if bitmap != 0 {
            let mut value = Vec::with_capacity(metricas.len() + 1);
            value.push(bitmap);
            value.extend_from_slice(&metricas);
            tlv_num(&mut tlv, TAG_METRICS, &value);
            flags |= FLAG_METRICS;
        }

        let total = tlv.len() + self.payload.len();
        if total > usize::from(u16::MAX) {
            return Err(WorkerError::FrameTooLarge {
                actual: total,
                max: usize::from(u16::MAX),
            });
        }
        let total = u16::try_from(total).map_err(|_| WorkerError::FrameTooLarge {
            actual: total,
            max: usize::from(u16::MAX),
        })?;

        let mut buffer = Vec::with_capacity(COMPACT_HEADER_BYTES + tlv.len() + self.payload.len());
        buffer.push(op_code(header.op));
        buffer.push(COMPACT_VERSION);
        buffer.extend_from_slice(&total.to_be_bytes());
        // El byte de saltos es la longitud de la traza: es el número de nodos que han tocado la
        // trama, que es exactamente lo que un contador de saltos significa, y no exige añadir un
        // campo nuevo al `HopHeader` que nadie rellenaría. Se satura a 255 en vez de fallar: una
        // traza de más de 255 nodos no cabe en una red restringida, y ahí el dato ya se perdió.
        buffer.push(u8::try_from(header.trace.len()).unwrap_or(u8::MAX));
        buffer.push(flags);
        buffer.extend_from_slice(&[0, 0, 0, 0]); // hueco del CRC
        buffer.extend_from_slice(&next_layer.to_be_bytes());
        buffer.extend_from_slice(&(header.rows as u16).to_be_bytes());
        buffer.extend_from_slice(&(header.cols as u16).to_be_bytes());
        debug_assert_eq!(buffer.len(), COMPACT_HEADER_BYTES);
        buffer.extend_from_slice(&tlv);
        buffer.extend_from_slice(&self.payload);

        let crc = crc32(&buffer);
        buffer[6..10].copy_from_slice(&crc.to_be_bytes());
        Ok(buffer)
    }

    /// Decodifica una trama del formato compacto.
    ///
    /// # Errors
    /// Devuelve [`WorkerError::Header`] si la versión no es la esperada, si el CRC no cuadra, si
    /// las longitudes no encajan o si aparece un TLV de longitud imposible.
    pub fn decode_compact(bytes: &[u8]) -> Result<Self, WorkerError> {
        if bytes.len() < COMPACT_HEADER_BYTES {
            return Err(WorkerError::Header(format!(
                "cabecera compacta incompleta: {} bytes de {}",
                bytes.len(),
                COMPACT_HEADER_BYTES
            )));
        }
        if bytes[1] != COMPACT_VERSION {
            return Err(WorkerError::Header(format!(
                "versión de trama compacta desconocida: {}",
                bytes[1]
            )));
        }
        let total = u16::from_be_bytes([bytes[2], bytes[3]]) as usize;
        if bytes.len() - COMPACT_HEADER_BYTES < total {
            return Err(WorkerError::Header(format!(
                "trama compacta truncada: se esperaban {total} bytes de cuerpo y llegaron {}",
                bytes.len() - COMPACT_HEADER_BYTES
            )));
        }
        if total > MAX_PAYLOAD_BYTES {
            return Err(WorkerError::FrameTooLarge {
                actual: total,
                max: MAX_PAYLOAD_BYTES,
            });
        }
        let declarado = u32::from_be_bytes([bytes[6], bytes[7], bytes[8], bytes[9]]);
        let mut copia = Vec::with_capacity(bytes.len());
        copia.extend_from_slice(bytes);
        copia[6..10].copy_from_slice(&[0, 0, 0, 0]);
        let calculado = crc32(&copia);
        if declarado != calculado {
            return Err(WorkerError::Header(format!(
                "CRC de trama compacta no coincide: dice {declarado:#010x} y es {calculado:#010x}"
            )));
        }

        let op = op_from_code(bytes[0])?;
        // El byte de saltos se **lee y se descarta** a propósito: al codificar se rellenó con la
        // longitud de la traza, y la traza viaja entera en el TLV. Reconstruir un contador desde
        // una lista sería crear un segundo sitio donde el mismo dato puede discrepar; aquí manda
        // la lista y el byte queda como diagnóstico para quien mire el cable.
        let flags = bytes[5];
        let next_layer = u32::from(u16::from_be_bytes([bytes[10], bytes[11]]));
        let rows = u32::from(u16::from_be_bytes([bytes[12], bytes[13]]));
        let cols = u32::from(u16::from_be_bytes([bytes[14], bytes[15]]));

        let cuerpo = &bytes[COMPACT_HEADER_BYTES..COMPACT_HEADER_BYTES + total];
        let mut header = HopHeader {
            op,
            request_id: None,
            next_layer,
            rows,
            cols,
            trace: Vec::new(),
            tried: Vec::new(),
            node_id: None,
            last_layer: None,
            compute_us: None,
            error: None,
            load: None,
            latency_ms: None,
            served_requests: None,
            failed_requests: None,
            layers: Vec::new(),
            d_model: None,
            next_hop: None,
            auth: None,
            federated: None,
        };
        let mut cursor = 0;
        // Lectura guiada por `flags`: se consume **exactamente** un TLV por campo presente, en el
        // orden en que se escribieron. Así el final del bloque es donde acaba el último campo
        // declarado, y lo que queda es el payload. Con un bucle «hasta que no queden bytes» el
        // primer byte del payload se interpretaba como etiqueta y la trama se rechazaba.
        let mut siguiente = |esperada: u8, nombre: &str| -> Result<&[u8], WorkerError> {
            if cursor + 2 > cuerpo.len() {
                return Err(WorkerError::Header(format!(
                    "falta el TLV de {nombre} que los flags anuncian"
                )));
            }
            let tag = cuerpo[cursor];
            if tag != esperada {
                return Err(WorkerError::Header(format!(
                    "se esperaba el TLV {esperada:#04x} ({nombre}) y llegó {tag:#04x}"
                )));
            }
            let len = usize::from(cuerpo[cursor + 1]);
            let inicio = cursor + 2;
            let fin = inicio + len;
            if fin > cuerpo.len() {
                return Err(WorkerError::Header(format!(
                    "el TLV de {nombre} declara {len} bytes y sólo quedan {}",
                    cuerpo.len() - inicio
                )));
            }
            cursor = fin;
            Ok(&cuerpo[inicio..fin])
        };

        if flags & FLAG_REQUEST_ID != 0 {
            header.request_id = Some(tlv_text(siguiente(TAG_REQUEST_ID, "request_id")?)?);
        }
        if flags & FLAG_NODE_ID != 0 {
            header.node_id = Some(tlv_text(siguiente(TAG_NODE_ID, "node_id")?)?);
        }
        if flags & FLAG_ERROR != 0 {
            header.error = Some(tlv_text(siguiente(TAG_ERROR, "error")?)?);
        }
        if flags & FLAG_AUTH != 0 {
            header.auth = Some(tlv_text(siguiente(TAG_AUTH, "auth")?)?);
        }
        if flags & FLAG_NEXT_HOP != 0 {
            header.next_hop = Some(tlv_text(siguiente(TAG_NEXT_HOP, "next_hop")?)?);
        }
        if flags & FLAG_TRACE != 0 {
            let value = siguiente(TAG_TRACE, "trace")?;
            header.trace = leer_cadenas(value)?;
        }
        if flags & FLAG_LAYERS != 0 {
            let value = siguiente(TAG_LAYERS, "layers")?;
            if value.len() % 8 != 0 {
                return Err(WorkerError::Header(format!(
                    "el TLV de capas mide {} bytes y debería ser múltiplo de 8",
                    value.len()
                )));
            }
            for trozo in value.as_chunks::<8>().0 {
                let first = u32::from_be_bytes([trozo[0], trozo[1], trozo[2], trozo[3]]);
                let last = u32::from_be_bytes([trozo[4], trozo[5], trozo[6], trozo[7]]);
                header.layers.push((first, last));
            }
        }
        if flags & FLAG_METRICS != 0 {
            let value = siguiente(TAG_METRICS, "metrics")?;
            let mut resto = value;
            if resto.is_empty() {
                return Err(WorkerError::Header(
                    "el TLV de métricas no trae ni el mapa de bits".to_owned(),
                ));
            }
            let bitmap = resto[0];
            resto = &resto[1..];
            // Cada campo tiene tamaño fijo y se recorta **antes** de leerlo: pasarle el resto
            // entero a `tlv_u32` lo rechazaba («44 bytes, esperaba 4»), que es como se descubrió
            // que la lectura cómoda estaba mal.
            let mut tomar = |n: usize| -> Result<&[u8], WorkerError> {
                if resto.len() < n {
                    return Err(WorkerError::Header(format!(
                        "el TLV de métricas se corta: quedan {} bytes y hacen falta {n}",
                        resto.len()
                    )));
                }
                let (recorte, resto_del_resto) = resto.split_at(n);
                resto = resto_del_resto;
                Ok(recorte)
            };
            if bitmap & METRIC_LAST_LAYER != 0 {
                header.last_layer = Some(tlv_u32(tomar(4)?)?);
            }
            if bitmap & METRIC_COMPUTE_US != 0 {
                header.compute_us = Some(tlv_u64(tomar(8)?)?);
            }
            if bitmap & METRIC_LOAD != 0 {
                header.load = Some(tlv_f64(tomar(8)?)?);
            }
            if bitmap & METRIC_LATENCY_MS != 0 {
                header.latency_ms = Some(tlv_f64(tomar(8)?)?);
            }
            if bitmap & METRIC_SERVED != 0 {
                header.served_requests = Some(tlv_u64(tomar(8)?)?);
            }
            if bitmap & METRIC_FAILED != 0 {
                header.failed_requests = Some(tlv_u64(tomar(8)?)?);
            }
        }
        let _ = flags;
        let payload = Bytes::copy_from_slice(&cuerpo[cursor..]);
        Ok(Self { header, payload })
    }

    /// Deduce el códec con el que están escritos unos bytes.
    ///
    /// Es la misma regla que usa [`Frame::decode_auto`], escrita **una sola vez**: una trama
    /// compacta empieza por un código de operación válido y lleva [`COMPACT_VERSION`] en el byte 1.
    /// Aquí se añade además el CRC como condición, para que un JSON que casualmente tenga 0x01 en
    /// el byte 1 no se confunda con una trama binaria.
    #[must_use]
    pub fn detect_codec(bytes: &[u8]) -> Codec {
        let parece_compacta = bytes.len() >= COMPACT_HEADER_BYTES
            && bytes[1] == COMPACT_VERSION
            && op_from_code(bytes[0]).is_ok();
        if parece_compacta && Self::decode_compact(bytes).is_ok() {
            return Codec::Compact;
        }
        Codec::Json
    }

    /// Decodifica aceptando cualquiera de los dos códecs.
    /// # Cómo distingue, y por qué no se equivoca
    ///
    /// Una trama JSON empieza por `total_len` como `u32` big-endian, así que sus dos primeros bytes
    /// son `0x00` para cualquier trama de menos de 16 MiB. Una compacta empieza por el código de
    /// operación (1..=6) y lleva [`COMPACT_VERSION`] en el byte 1. La comprobación exige las tres
    /// cosas —op válido, versión correcta y **CRC correcto**— antes de tratar los bytes como
    /// compactos, así que la probabilidad de confundir un JSON con una trama compacta no es
    /// «baja»: es la de que un CRC32 coincida por azar.
    ///
    /// # Errors
    /// Las de [`Frame::decode`] si resulta ser JSON.
    pub fn decode_auto(bytes: &[u8]) -> Result<Self, WorkerError> {
        let parece_compacta = bytes.len() >= COMPACT_HEADER_BYTES
            && bytes[1] == COMPACT_VERSION
            && op_from_code(bytes[0]).is_ok();
        if parece_compacta {
            // Si el CRC no cuadra se intenta como JSON: no se descarta un formato por un byte.
            if let Ok(frame) = Self::decode_compact(bytes) {
                return Ok(frame);
            }
        }
        Self::decode(bytes)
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

    /// Lee una trama de un stream **tal y como viaja por el cable**.
    ///
    /// Es el simétrico de [`Frame::write_to`]: lee la longitud del transporte
    /// ([`crate::transport::FRAME_LEN_BYTES`]) y después la trama entera, que se analiza con
    /// [`Frame::decode`] para que el formato esté escrito **una sola vez**. Con dos copias, un
    /// cambio en el prefijo se aplicaría en una y no en la otra, y el desajuste sólo se vería en
    /// producción.
    ///
    /// Para leer de un buffer ya en memoria se usa [`Frame::decode`], que no lleva prefijo.
    ///
    /// # Errors
    /// Devuelve [`WorkerError::Io`] si el par cierra la conexión y
    /// [`WorkerError::FrameTooLarge`] si la trama declarada excede el límite.
    pub async fn read_from<R>(reader: &mut R) -> Result<Self, WorkerError>
    where
        R: AsyncRead + Unpin,
    {
        let mut cabecera = [0_u8; crate::transport::FRAME_LEN_BYTES];
        reader
            .read_exact(&mut cabecera)
            .await
            .map_err(|source| io_error("lectura de longitud", source))?;
        let longitud = u32::from_be_bytes(cabecera) as usize;
        // La comprobación va **antes** de reservar, no después: si un par hostil declara 60 MiB,
        // leer primero para rechazar después significa asignar esa memoria por su cara.
        if longitud > MAX_PAYLOAD_BYTES {
            return Err(WorkerError::FrameTooLarge {
                actual: longitud,
                max: MAX_PAYLOAD_BYTES,
            });
        }
        let mut cuerpo = vec![0_u8; longitud];
        reader
            .read_exact(&mut cuerpo)
            .await
            .map_err(|source| io_error("lectura de cuerpo", source))?;
        Self::decode(&cuerpo)
    }
}

pub(crate) fn io_error(context: &str, source: std::io::Error) -> WorkerError {
    WorkerError::Io {
        context: context.to_owned(),
        source,
    }
}

// --------------------------------------------------------------- códec compacto

/// Bits de `flags`: qué campos variables viajan en el bloque TLV.
const FLAG_REQUEST_ID: u8 = 0b0000_0001;
const FLAG_TRACE: u8 = 0b0000_0010;
const FLAG_NODE_ID: u8 = 0b0000_0100;
const FLAG_ERROR: u8 = 0b0000_1000;
const FLAG_METRICS: u8 = 0b0001_0000;
const FLAG_LAYERS: u8 = 0b0010_0000;
const FLAG_AUTH: u8 = 0b0100_0000;
const FLAG_NEXT_HOP: u8 = 0b1000_0000;

/// Etiquetas del bloque TLV. Los valores son parte del cable y no se reutilizan.
const TAG_REQUEST_ID: u8 = 0x01;
const TAG_NODE_ID: u8 = 0x02;
const TAG_ERROR: u8 = 0x03;
const TAG_AUTH: u8 = 0x04;
const TAG_NEXT_HOP: u8 = 0x05;
const TAG_TRACE: u8 = 0x11;
const TAG_LAYERS: u8 = 0x12;
const TAG_METRICS: u8 = 0x13;

/// Bits del mapa que va dentro del TLV de métricas.
///
/// Las métricas van agrupadas y con su propio mapa en vez de con una etiqueta cada una porque hay
/// seis y sólo quedaban ocho bits de `flags`: con etiquetas sueltas haría falta un flag por campo o
/// inferir el final del grupo desde los bytes, y lo segundo es exactamente lo que hacía que el
/// payload se leyera como cabecera.
const METRIC_LAST_LAYER: u8 = 0b0000_0001;
const METRIC_COMPUTE_US: u8 = 0b0000_0010;
const METRIC_LOAD: u8 = 0b0000_0100;
const METRIC_LATENCY_MS: u8 = 0b0000_1000;
const METRIC_SERVED: u8 = 0b0001_0000;
const METRIC_FAILED: u8 = 0b0010_0000;

/// Código de cable de cada operación.
///
/// Se fija a mano en vez de usar el índice del enum: reordenar `Op` cambiaría el protocolo sin que
/// el compilador dijera nada, y dos versiones dejarían de entenderse en silencio.
const fn op_code(op: Op) -> u8 {
    match op {
        Op::Unknown => 0,
        Op::Forward => 1,
        Op::ForwardResult => 2,
        Op::Health => 3,
        Op::Describe => 4,
        Op::Shutdown => 5,
        Op::Error => 6,
    }
}

/// Operación a partir de su código de cable.
fn op_from_code(code: u8) -> Result<Op, WorkerError> {
    match code {
        0 => Ok(Op::Unknown),
        1 => Ok(Op::Forward),
        2 => Ok(Op::ForwardResult),
        3 => Ok(Op::Health),
        4 => Ok(Op::Describe),
        5 => Ok(Op::Shutdown),
        6 => Ok(Op::Error),
        otro => Err(WorkerError::Header(format!(
            "operación desconocida en trama compacta: {otro}"
        ))),
    }
}

/// Añade un TLV de texto.
///
/// La longitud es un `u8`, así que un texto de 256 bytes no cabe. Se devuelve error en vez de
/// recortarlo: un `auth` truncado no autentica y un `request_id` truncado no cancela nada.
fn tlv_str(out: &mut Vec<u8>, tag: u8, value: &str) -> Result<(), WorkerError> {
    let len = u8::try_from(value.len()).map_err(|_| {
        WorkerError::Header(format!(
            "el campo {tag:#04x} mide {} bytes y el TLV admite 255",
            value.len()
        ))
    })?;
    out.push(tag);
    out.push(len);
    out.extend_from_slice(value.as_bytes());
    Ok(())
}

/// Añade un TLV de tamaño fijo ya serializado.
fn tlv_num(out: &mut Vec<u8>, tag: u8, value: &[u8]) {
    out.push(tag);
    out.push(u8::try_from(value.len()).unwrap_or(u8::MAX));
    out.extend_from_slice(value);
}

/// Lee un TLV de texto.
fn tlv_text(value: &[u8]) -> Result<String, WorkerError> {
    String::from_utf8(value.to_vec())
        .map_err(|error| WorkerError::Header(format!("TLV de texto no es UTF-8: {error}")))
}

/// Lee un TLV de `u32`.
fn tlv_u32(value: &[u8]) -> Result<u32, WorkerError> {
    match value.len() {
        4 => Ok(u32::from_be_bytes([value[0], value[1], value[2], value[3]])),
        otro => Err(WorkerError::Header(format!(
            "TLV de u32 con {otro} bytes (esperaba 4)"
        ))),
    }
}

/// Lee un TLV de `u64`.
fn tlv_u64(value: &[u8]) -> Result<u64, WorkerError> {
    if value.len() != 8 {
        return Err(WorkerError::Header(format!(
            "TLV de u64 con {} bytes (esperaba 8)",
            value.len()
        )));
    }
    let mut bytes = [0_u8; 8];
    bytes.copy_from_slice(value);
    Ok(u64::from_be_bytes(bytes))
}

/// Lee un TLV de `f64` guardado como sus bits.
fn tlv_f64(value: &[u8]) -> Result<f64, WorkerError> {
    Ok(f64::from_bits(tlv_u64(value)?))
}

/// Lee la lista de cadenas de una entrada de traza: `[len u8][bytes]` repetido.
fn leer_cadenas(value: &[u8]) -> Result<Vec<String>, WorkerError> {
    let mut salida = Vec::new();
    let mut cursor = 0;
    while cursor < value.len() {
        let len = usize::from(value[cursor]);
        let inicio = cursor + 1;
        let fin = inicio + len;
        if fin > value.len() {
            return Err(WorkerError::Header(format!(
                "la traza declara una cadena de {len} bytes y sólo quedan {}",
                value.len() - inicio
            )));
        }
        salida.push(tlv_text(&value[inicio..fin])?);
        cursor = fin;
    }
    Ok(salida)
}

/// CRC-32 IEEE (polinomio reflejado `0xEDB88320`).
///
/// Se implementa aquí en vez de añadir un crate: son diez líneas, no hay dependencias nuevas y el
/// resultado es el mismo que el de `crc32fast` (hay un test que lo fija con vectores conocidos).
///
/// Va **bit a bit** y no con tabla: en LoRa el ancho de banda es de kilobits por segundo, así que
/// el ciclo de CPU que ahorra una tabla de 1 KiB no se nota, y la tabla ocuparía más código del que
/// ahorra.
fn crc32(bytes: &[u8]) -> u32 {
    let mut crc = 0xFFFF_FFFF_u32;
    for byte in bytes {
        crc ^= u32::from(*byte);
        for _ in 0..8 {
            if crc & 1 != 0 {
                crc = (crc >> 1) ^ 0xEDB8_8320;
            } else {
                crc >>= 1;
            }
        }
    }
    !crc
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
        // `decode` es el formato **en memoria**; `read_from` sería el del cable (con la longitud
        // del transporte delante).
        let decoded = Frame::decode(&encoded).expect("decodifica");
        assert_eq!(decoded.header, header);
        assert_eq!(decoded.payload.as_ref(), &[1_u8, 2, 3, 4]);
    }

    #[tokio::test]
    async fn empty_payload_is_valid() {
        let frame = Frame::new(HopHeader::query(Op::Health), Vec::new());
        let encoded = frame.encode().expect("codifica");
        let decoded = Frame::decode(&encoded).expect("decodifica");
        assert_eq!(decoded.header.op, Op::Health);
        assert!(decoded.payload.is_empty());
    }

    /// El cable completo: lo que escribe `write_to` lo lee `read_from`.
    #[tokio::test]
    async fn el_cable_lleva_la_longitud_del_transporte_delante() {
        let frame = Frame::new(HopHeader::query(Op::Health), vec![9_u8, 9]);
        let mut cable = Vec::new();
        frame.write_to(&mut cable).await.expect("escribe");
        let trama = frame.encode().expect("codifica");
        // 4 bytes de longitud + la trama, ni uno más.
        assert_eq!(
            cable.len(),
            crate::transport::FRAME_LEN_BYTES + trama.len(),
            "el cable tiene que ser la longitud del transporte más la trama"
        );
        assert_eq!(
            u32::from_be_bytes([cable[0], cable[1], cable[2], cable[3]]) as usize,
            trama.len(),
            "el prefijo declara el tamaño de la trama, no el de la cabecera JSON"
        );
        let mut cursor = &cable[..];
        let vuelta = Frame::read_from(&mut cursor).await.expect("lee");
        assert_eq!(vuelta.header.op, Op::Health);
        assert_eq!(vuelta.payload.as_ref(), &[9_u8, 9]);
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
        let mut trama = Vec::new();
        let total = u32::try_from(huge.len()).expect("cabe");
        trama.extend_from_slice(&total.to_be_bytes());
        trama.extend_from_slice(&total.to_be_bytes());
        trama.extend_from_slice(huge.as_bytes());
        // Por el cable: la longitud del transporte delante, y la trama detrás.
        let mut bytes = Vec::new();
        bytes.extend_from_slice(&u32::try_from(trama.len()).expect("cabe").to_be_bytes());
        bytes.extend_from_slice(&trama);
        let mut cursor = &bytes[..];
        assert!(matches!(
            Frame::read_from(&mut cursor).await,
            Err(WorkerError::FrameTooLarge { .. })
        ));
    }

    #[tokio::test]
    async fn rejects_inconsistent_lengths() {
        let mut trama = Vec::new();
        trama.extend_from_slice(&4_u32.to_be_bytes());
        trama.extend_from_slice(&8_u32.to_be_bytes());
        let mut bytes = Vec::new();
        bytes.extend_from_slice(&u32::try_from(trama.len()).expect("cabe").to_be_bytes());
        bytes.extend_from_slice(&trama);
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

    // ------------------------------------------------------------ códec compacto

    #[test]
    fn el_crc32_coincide_con_los_vectores_conocidos() {
        // Vectores estándar de CRC-32/IEEE. Si alguien cambia el polinomio o el reflejado, esto lo
        // dice sin necesidad de comparar contra otra implementación en tiempo de ejecución.
        assert_eq!(crc32(b""), 0x0000_0000);
        assert_eq!(crc32(b"123456789"), 0xCBF4_3926);
        assert_eq!(crc32(b"a"), 0xE8B7_BE43);
    }

    #[test]
    fn la_cabecera_compacta_son_dieciseis_bytes_y_no_mas() {
        // La cifra es el contrato: si alguien añade un campo fijo, el presupuesto de LoRa cambia y
        // este test lo obliga a decirlo en voz alta.
        let frame = Frame::new(HopHeader::query(Op::Health), Vec::new());
        let compacto = frame.encode_compact().expect("codifica compacto");
        assert_eq!(compacto.len(), COMPACT_HEADER_BYTES);
        // Los dos primeros bytes son el contrato del formato: operación en el 0 y versión en el 1.
        // No se compara el vector entero porque el CRC no es cero ni tiene por qué serlo.
        assert_eq!(compacto[0], op_code(Op::Health));
        assert_eq!(compacto[1], COMPACT_VERSION);
        assert_eq!(&compacto[2..4], &[0, 0], "sin TLV ni payload");
        assert_eq!(compacto[4], 0, "sin traza no hay saltos");
    }

    #[test]
    fn una_trama_compacta_vuelve_igual_a_su_cabecera() {
        let header = HopHeader {
            op: Op::ForwardResult,
            request_id: Some("req-7".to_owned()),
            next_layer: 12,
            rows: 3,
            cols: 1024,
            trace: vec!["a".to_owned(), "b".to_owned()],
            tried: Vec::new(),
            node_id: Some("nodo-b".to_owned()),
            last_layer: Some(17),
            compute_us: Some(4_200),
            error: None,
            load: Some(0.75),
            latency_ms: Some(12.5),
            served_requests: Some(99),
            failed_requests: Some(1),
            layers: vec![(0, 5), (6, 11)],
            d_model: Some(1024),
            next_hop: Some("10.0.0.2:8080".to_owned()),
            auth: Some("secreto".to_owned()),
            federated: None,
        };
        let frame = Frame::new(header.clone(), vec![9_u8; 40]);
        let compacto = frame.encode_compact().expect("codifica compacto");
        let vuelta = Frame::decode_compact(&compacto).expect("decodifica compacto");
        // `d_model` es el único campo que el formato compacto no transporta: se declara abajo en
        // lugar de fingir que se ha conservado.
        let mut esperado = header;
        esperado.d_model = None;
        assert_eq!(vuelta.header, esperado);
        assert_eq!(vuelta.payload.as_ref(), &[9_u8; 40]);
    }

    #[test]
    fn el_codigo_de_operacion_va_y_vuelve_por_los_dos_lados() {
        for op in [
            Op::Unknown,
            Op::Forward,
            Op::ForwardResult,
            Op::Health,
            Op::Describe,
            Op::Shutdown,
            Op::Error,
        ] {
            let frame = Frame::new(HopHeader::query(op), Vec::new());
            let vuelta = Frame::decode_compact(&frame.encode_compact().expect("codifica"))
                .expect("decodifica");
            assert_eq!(vuelta.header.op, op, "se perdió {op:?}");
        }
    }

    #[test]
    fn un_campo_que_no_cabe_falla_en_vez_de_recortarse() {
        // Un `auth` truncado no autentica y un `request_id` truncado no cancela nada. Recortar en
        // silencio enviaría una trama que el receptor interpretaría como otra cosa.
        let largo = "x".repeat(300);
        let frame = Frame::new(
            HopHeader::query(Op::Forward).with_auth(Some(largo.clone())),
            Vec::new(),
        );
        assert!(matches!(
            frame.encode_compact(),
            Err(WorkerError::Header(_))
        ));

        let grande = HopHeader {
            op: Op::Forward,
            rows: u32::from(u16::MAX) + 1,
            ..HopHeader::default()
        };
        assert!(matches!(
            Frame::new(grande, Vec::new()).encode_compact(),
            Err(WorkerError::Header(_))
        ));
    }

    #[test]
    fn un_byte_corrupto_se_detecta_por_el_crc() {
        let frame = Frame::new(HopHeader::query(Op::Health), vec![1_u8, 2, 3]);
        let mut compacto = frame.encode_compact().expect("codifica");
        let ultimo = compacto.len() - 1;
        compacto[ultimo] ^= 0xFF;
        assert!(matches!(
            Frame::decode_compact(&compacto),
            Err(WorkerError::Header(mensaje)) if mensaje.contains("CRC")
        ));
    }

    #[test]
    fn una_version_desconocida_se_rechaza() {
        let mut compacto = Frame::new(HopHeader::query(Op::Health), Vec::new())
            .encode_compact()
            .expect("codifica");
        compacto[1] = 99;
        assert!(matches!(
            Frame::decode_compact(&compacto),
            Err(WorkerError::Header(mensaje)) if mensaje.contains("versión")
        ));
    }

    #[test]
    fn el_auto_detecta_el_codigo_y_no_confunde_json_con_compacto() {
        let compacto = Frame::new(
            HopHeader::forward(Some("r".to_owned()), 1, 2, 3),
            vec![7_u8],
        )
        .encode_compact()
        .expect("compacto");
        let json = Frame::new(
            HopHeader::forward(Some("r".to_owned()), 1, 2, 3),
            vec![7_u8],
        )
        .encode()
        .expect("json");
        assert_eq!(
            Frame::decode_auto(&compacto)
                .expect("compacto auto")
                .header
                .op,
            Op::Forward
        );
        assert_eq!(
            Frame::decode_auto(&json).expect("json auto").header.op,
            Op::Forward
        );
        // Y no se cruzan: los bytes de uno no se leen como el otro.
        assert!(Frame::decode_compact(&json).is_err());
        assert_eq!(
            Frame::decode_auto(&compacto)
                .expect("auto")
                .payload
                .as_ref(),
            [7_u8]
        );
    }

    #[test]
    fn el_compacto_ahorra_mas_de_la_mitad_en_una_cabecera_de_forward() {
        // La cifra que justifica el formato, medida y no estimada. Se compara la cabecera sola
        // (que es lo que se paga por trama) y se deja el número en el mensaje del test para que
        // quien lo ejecute lo vea sin abrir el benchmark.
        let header = HopHeader {
            op: Op::Forward,
            request_id: Some("req-0001".to_owned()),
            next_layer: 6,
            rows: 16,
            cols: 1024,
            trace: vec!["nodo-a".to_owned()],
            tried: Vec::new(),
            node_id: None,
            last_layer: None,
            compute_us: None,
            error: None,
            load: None,
            latency_ms: None,
            served_requests: None,
            failed_requests: None,
            layers: Vec::new(),
            d_model: None,
            next_hop: None,
            auth: Some("token-de-enjambre".to_owned()),
            federated: None,
        };
        let frame = Frame::new(header, Vec::new());
        let json = frame.encode().expect("json");
        let compacto = frame.encode_compact().expect("compacto");
        // 8 bytes del prefijo de longitudes son parte del formato JSON: se descuentan para
        // comparar cabecera con cabecera.
        let json_cabecera = json.len() - 8;
        eprintln!(
            "cabecera forward: json {json_cabecera} B · compacta {} B · ahorro {:.0} %",
            compacto.len(),
            (1.0 - compacto.len() as f64 / json_cabecera as f64) * 100.0
        );
        assert!(
            compacto.len() * 2 < json_cabecera,
            "el formato compacto tiene que ahorrar más de la mitad: {} B frente a {json_cabecera} B",
            compacto.len()
        );
    }

    #[test]
    fn una_trama_compacta_cabe_en_una_de_lora() {
        // LoRaWAN deja 255 bytes por trama y el transporte UDP gasta 9 de cabecera: 246 útiles.
        // Un `health` con 200 bytes de payload tiene que caber; si no, el formato no sirve para lo
        // que se hizo.
        let frame = Frame::new(HopHeader::query(Op::Health), vec![0_u8; 200]);
        let compacto = frame.encode_compact().expect("codifica");
        assert!(
            compacto.len() <= 246,
            "no cabe en LoRa: {} bytes",
            compacto.len()
        );
    }

    #[test]
    fn la_trama_entera_con_datos_es_mucho_mas_pequena() {
        // Lo que de verdad viaja: cabecera **y** 100 bytes de activaciones. La comparación de
        // cabeceras solas (arriba) mide el formato; ésta mide el cable, y es la que decide si una
        // petición real cabe o no en un enlace restringido.
        let frame = Frame::new(
            HopHeader::forward(Some("req-lora-01".to_owned()), 4, 8, 25),
            vec![0x5a; 100],
        );
        let json = frame.encode().expect("json");
        let compacto = frame.encode_compact().expect("compacto");
        eprintln!(
            "trama forward con 100 B de payload: json {} B · compacta {} B · ahorro {:.0} % · \
             cabe en LoRa: {}",
            json.len(),
            compacto.len(),
            (1.0 - compacto.len() as f64 / json.len() as f64) * 100.0,
            if compacto.len() <= 246 { "sí" } else { "no" }
        );
        assert!(
            compacto.len() <= 246,
            "un forward con 100 B de payload tiene que caber en LoRa: {} bytes",
            compacto.len()
        );
        assert!(
            compacto.len() < json.len(),
            "con payload incluido el compacto sigue ganando: {} frente a {}",
            compacto.len(),
            json.len()
        );
    }
}
