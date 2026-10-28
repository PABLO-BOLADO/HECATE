//! Motor de transporte entre nodos con abstracción de backend.
//!
//! # Por qué existe esta capa
//!
//! En un clúster de inferencia por pipeline, cada token atraviesa todos los
//! nodos. La red deja de ser "el cable" y pasa a estar en el camino crítico, una
//! vez por tramo. Por eso el transporte se aísla detrás de un trait: el
//! orquestador no sabe si las activaciones viajan por RDMA o por TCP, y cambiar
//! de backend no cambia una línea de la lógica de enrutamiento.
//!
//! # Clases de latencia (medidas de la literatura, no de esta máquina)
//!
//! | Backend | RTT típico | Nota |
//! |---|---|---|
//! | `RoceV2` (RDMA sobre Ethernet con pérdida) | 5–10 µs | *kernel bypass* y *zero-copy*; requiere NIC RoCE (Mellanox/ConnectX o equivalente) y `rdma-core` |
//! | `Tcp` (loopback/LAN) | 30–100 µs loopback, 200–800 µs LAN | copia en el kernel, sin *bypass* |
//! | gRPC sobre HTTP/2 con sidecar | ≥ 3× TCP | framing, compresión y salto extra del proxy |
//!
//! La cifra de `mRPC` citada en el estudio (32.8 µs sobre TCP, 7.6 µs sobre
//! RDMA) y la de `BURST` (25.2 % de la latencia de TCP) describen el orden de
//! magnitud alcanzable **con transporte especializado**, no lo que este módulo
//! consigue por sí solo: aquí se implementa TCP correctamente y se detecta RDMA,
//! pero el camino de datos RDMA no está incluido (ver [`probe_rdma`]).
//!
//! # Qué está implementado de verdad
//!
//! * [`TcpEngine`]: motor completo, con framing de longitud, límite de payload,
//!   `TCP_NODELAY` y contabilidad de tráfico. Probado en loopback.
//! * [`probe_rdma`]: detección real de la pila RDMA disponible en la plataforma.
//! * [`open`]: selección de backend con *fallback* explícito y motivo legible.
//!
//! El camino de datos RoCEv2 **no** se simula: si no hay RDMA, `open` devuelve
//! [`TransportError::Unsupported`] con el motivo, en lugar de fingir un motor.

use std::fmt;
use std::net::SocketAddr;
use std::sync::atomic::{AtomicU64, Ordering};
use std::time::Duration;

use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::tcp::{OwnedReadHalf, OwnedWriteHalf};
use tokio::net::{TcpListener, TcpStream};
use tokio::sync::Mutex;

/// Bytes de la cabecera de trama: longitud del payload en big-endian, `u32`.
pub const FRAME_HEADER_BYTES: usize = 4;

/// Payload máximo aceptado en una trama (64 MiB).
///
/// Un lote de activaciones de un transformer grande ronda unos pocos MiB; 64 MiB
/// deja holgura para *batching* agresivo sin permitir que una cabecera corrupta
/// reserve memoria arbitraria.
pub const MAX_PAYLOAD_BYTES: usize = 64 * 1024 * 1024;

/// Backend de transporte seleccionable.
///
/// Sólo existen las variantes que este crate puede ejecutar. No hay variante
/// `Quic` a propósito: un valor del enum que siempre devolviera error sería un
/// stub disfrazado y rompería la promesa de que todo el código es ejecutable.
/// Añadir QUIC (por ejemplo con `quinn`) implica añadir la variante *y* el motor
/// en el mismo cambio.
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, serde::Serialize)]
#[serde(rename_all = "lowercase")]
pub enum TransportBackend {
    /// RDMA sobre Ethernet convergente (RoCEv2): *kernel bypass*, *zero-copy*.
    RoceV2,
    /// TCP con framing de longitud sobre Tokio. Portable, siempre disponible.
    Tcp,
    /// Bluetooth Low Energy (GATT). **No implementado**: sólo declarado.
    ///
    /// Existe como variante para que la política de selección pueda nombrarlo y para que un
    /// despliegue pueda declarar que lo prefiere sin que el código finja hablarlo.
    Ble,
    /// LoRa / LoRaWAN. **No implementado**: sólo declarado.
    ///
    /// Un enlace LoRa tiene un *duty cycle* regulado del 1 % y MTU de decenas de bytes: no
    /// sirve para reenviar activaciones, sí para llevar latidos y membresía.
    LoRa,
}

impl TransportBackend {
    /// Nombre estable para logs y JSON.
    #[must_use]
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::RoceV2 => "rocev2",
            Self::Tcp => "tcp",
            Self::Ble => "ble",
            Self::LoRa => "lora",
        }
    }

    /// RTT de referencia del backend, en microsegundos.
    ///
    /// Son cifras de la literatura usadas para comparar planes, **no** una
    /// medición de la máquina actual. Para presupuestar latencia real hay que
    /// medir con `hecate-node bench` o con el arnés de `docs/benchmarks`.
    #[must_use]
    pub const fn reference_rtt_us(self) -> u32 {
        match self {
            Self::RoceV2 => 8,
            Self::Tcp => 250,
            // BLE: intervalo de conexión típico 7,5–30 ms; se usa el mínimo como referencia.
            Self::Ble => 7_500,
            // LoRaWAN clase A: la ventana de recepción tras transmitir domina el RTT. Las
            // cifras publicadas van de segundos a decenas de segundos; se declara 2 s como
            // orden de magnitud, y se marca como no medido aquí.
            Self::LoRa => 2_000_000,
        }
    }

    /// Ventaja de latencia frente a TCP, como factor (`tcp_rtt / rtt`).
    #[must_use]
    pub fn speedup_over_tcp(self) -> f64 {
        f64::from(Self::Tcp.reference_rtt_us()) / f64::from(self.reference_rtt_us())
    }
}

impl fmt::Display for TransportBackend {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str(self.as_str())
    }
}

/// Errores del motor de transporte.
#[derive(Debug, thiserror::Error)]
pub enum TransportError {
    /// Fallo de entrada/salida del sistema operativo.
    #[error("fallo de E/S en el transporte: {0}")]
    Io(#[from] std::io::Error),
    /// El payload no cabe en una trama.
    #[error("payload de {size} bytes excede el máximo de {max} bytes")]
    PayloadTooLarge {
        /// Tamaño solicitado.
        size: usize,
        /// Límite configurado.
        max: usize,
    },
    /// La cabecera o el cuerpo no respetan el protocolo.
    #[error("trama inválida: {0}")]
    Protocol(String),
    /// El backend pedido no existe en esta plataforma.
    #[error("backend {backend} no disponible: {reason}")]
    Unsupported {
        /// Backend solicitado.
        backend: TransportBackend,
        /// Motivo legible de la indisponibilidad.
        reason: String,
    },
    /// El par cerró la conexión de forma ordenada o abrupta.
    #[error("el par cerró la conexión")]
    Closed,
}

/// Contadores acumulados de un motor.
///
/// Sirven para demostrar afirmaciones que de otro modo serían fe: por ejemplo,
/// que un plan MoE no genera tráfico de inferencia entre nodos.
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq, serde::Serialize)]
pub struct TransportStats {
    /// Bytes de payload enviados (sin cabeceras).
    pub bytes_sent: u64,
    /// Bytes de payload recibidos (sin cabeceras).
    pub bytes_received: u64,
    /// Tramas enviadas.
    pub frames_sent: u64,
    /// Tramas recibidas.
    pub frames_received: u64,
}

impl TransportStats {
    /// Payload total intercambiado, en bytes.
    #[must_use]
    pub const fn total_bytes(&self) -> u64 {
        self.bytes_sent + self.bytes_received
    }
}

/// Motor de transporte bidireccional sobre una conexión ya establecida.
///
/// Los métodos toman `&self` porque el orquestador comparte un motor entre
/// tareas: la exclusión mutua vive dentro del motor, no en quien lo usa.
#[async_trait::async_trait]
pub trait TransportEngine: Send + Sync {
    /// Backend que implementa este motor.
    fn backend(&self) -> TransportBackend;

    /// RTT de referencia del backend (ver [`TransportBackend::reference_rtt_us`]).
    fn expected_rtt(&self) -> Duration;

    /// Instantánea de los contadores.
    fn stats(&self) -> TransportStats;

    /// Dirección del par, si el transporte tiene una.
    ///
    /// Un motor sobre TCP la tiene; uno sobre un canal en memoria o sobre radio no. Se devuelve
    /// opcional en lugar de inventar una dirección: quien la use para diagnóstico debe poder
    /// distinguir «no lo sé» de «es 0.0.0.0».
    fn peer(&self) -> Option<SocketAddr> {
        None
    }

    /// Envía un payload como una trama.
    ///
    /// # Errors
    ///
    /// Devuelve [`TransportError::PayloadTooLarge`] si el payload excede
    /// [`MAX_PAYLOAD_BYTES`], y errores de E/S si el par desaparece.
    async fn send(&self, payload: &[u8]) -> Result<(), TransportError>;

    /// Recibe una trama completa.
    ///
    /// # Errors
    ///
    /// Devuelve [`TransportError::Closed`] si el par cierra, y
    /// [`TransportError::Protocol`] si la cabecera de longitud es inválida.
    async fn recv(&self) -> Result<Vec<u8>, TransportError>;
}

/// Fábrica de motores: lo que el worker necesita para no hablar TCP directamente.
///
/// # Por qué una fábrica y no un motor
///
/// El worker acepta **muchas** conexiones, y cada una necesita su propio motor. Un
/// `Box<dyn TransportEngine>` suelto no puede atender la segunda conexión: está atado a un socket
/// concreto. Por eso lo que se inyecta es una fábrica, y el motor se crea por conexión aceptada.
///
/// # Cómo viaja una trama dentro de un motor
///
/// [`crate::Frame`] y [`TransportEngine`] tienen **formatos de cable distintos**: una trama es
/// `[u32 total][u32 cabecera][cabecera][payload]` y el motor antepone su propio `u32` de longitud.
/// Por eso el worker envía `frame.encode()` como *payload* del motor. Cuesta 4 bytes por trama y
/// una copia de más, y ese es el precio real de tener la abstracción: se paga y se declara. Lo que
/// se gana es que un motor distinto (QUIC, RDMA) sustituya al TCP sin tocar el worker ni el
/// formato de las tramas.
#[async_trait::async_trait]
pub trait TransportFactory: Send + Sync + std::fmt::Debug {
    /// Backend que produce esta fábrica.
    fn backend(&self) -> TransportBackend;

    /// Envuelve una conexión ya aceptada por el listener.
    ///
    /// # Errors
    ///
    /// Devuelve [`TransportError::Io`] si el socket no se puede configurar.
    async fn accept(&self, stream: TcpStream) -> Result<Box<dyn TransportEngine>, TransportError>;

    /// Abre una conexión nueva contra `peer`.
    ///
    /// # Errors
    ///
    /// Devuelve [`TransportError::Io`] si la conexión falla.
    async fn connect(&self, peer: SocketAddr) -> Result<Box<dyn TransportEngine>, TransportError>;
}

/// Fábrica del motor TCP, que es el único implementado.
///
/// Es el valor por defecto del worker: sin inyectar nada, el comportamiento es exactamente el de
/// antes de que existiera la abstracción.
#[derive(Debug, Default, Clone, Copy)]
pub struct TcpTransportFactory;

#[async_trait::async_trait]
impl TransportFactory for TcpTransportFactory {
    fn backend(&self) -> TransportBackend {
        TransportBackend::Tcp
    }

    async fn accept(&self, stream: TcpStream) -> Result<Box<dyn TransportEngine>, TransportError> {
        Ok(Box::new(FrameStreamEngine::from_stream(stream)?))
    }

    async fn connect(&self, peer: SocketAddr) -> Result<Box<dyn TransportEngine>, TransportError> {
        Ok(Box::new(FrameStreamEngine::connect(peer).await?))
    }
}

/// Motor TCP que transporta **tramas completas** sin añadir prefijo propio.
///
/// # Por qué no se reutiliza [`TcpEngine`]
///
/// Porque tienen formatos de cable **distintos**, y mezclarlos rompe el protocolo:
///
/// ```text
/// TcpEngine       (plano de datos):  [u32 len][payload]
/// Frame           (plano de control): [u32 total][u32 cabecera][cabecera][payload]
/// ```
///
/// Un [`TcpEngine`] envolviendo una trama escribiría 4 bytes de longitud **delante** de un prefijo
/// que ya lleva la suya, y el receptor interpretaría el `total` de la trama como si fuera la
/// longitud del motor. El síntoma sería un `early eof` en el cliente y un fallo de análisis en el
/// servidor, que es exactamente lo que apareció al cablear esto por primera vez.
///
/// Este motor no añade nada: `send` escribe los bytes tal cual y `recv` lee una trama completa
/// usando el prefijo de 8 bytes que la propia trama declara. El cable no cambia, así que un cliente
/// antiguo (`WorkerClient`, `probe`, los tests) sigue hablando el mismo protocolo.
pub struct FrameStreamEngine {
    peer: SocketAddr,
    reader: Mutex<OwnedReadHalf>,
    writer: Mutex<OwnedWriteHalf>,
    bytes_sent: AtomicU64,
    bytes_received: AtomicU64,
    frames_sent: AtomicU64,
    frames_received: AtomicU64,
}

impl FrameStreamEngine {
    /// Conecta al par indicado.
    ///
    /// # Errors
    ///
    /// Devuelve el error de E/S de la conexión si el par no acepta.
    pub async fn connect(address: impl tokio::net::ToSocketAddrs) -> Result<Self, TransportError> {
        let stream = TcpStream::connect(address).await?;
        Self::from_stream(stream)
    }

    fn from_stream(stream: TcpStream) -> Result<Self, TransportError> {
        stream.set_nodelay(true)?;
        let peer = stream.peer_addr()?;
        let (reader, writer) = stream.into_split();
        Ok(Self {
            peer,
            reader: Mutex::new(reader),
            writer: Mutex::new(writer),
            bytes_sent: AtomicU64::new(0),
            bytes_received: AtomicU64::new(0),
            frames_sent: AtomicU64::new(0),
            frames_received: AtomicU64::new(0),
        })
    }
}

#[async_trait::async_trait]
impl TransportEngine for FrameStreamEngine {
    fn backend(&self) -> TransportBackend {
        TransportBackend::Tcp
    }

    fn expected_rtt(&self) -> Duration {
        Duration::from_micros(u64::from(TransportBackend::Tcp.reference_rtt_us()))
    }

    fn stats(&self) -> TransportStats {
        TransportStats {
            bytes_sent: self.bytes_sent.load(Ordering::Relaxed),
            bytes_received: self.bytes_received.load(Ordering::Relaxed),
            frames_sent: self.frames_sent.load(Ordering::Relaxed),
            frames_received: self.frames_received.load(Ordering::Relaxed),
        }
    }

    fn peer(&self) -> Option<SocketAddr> {
        Some(self.peer)
    }

    async fn send(&self, payload: &[u8]) -> Result<(), TransportError> {
        if payload.len() > MAX_PAYLOAD_BYTES {
            return Err(TransportError::PayloadTooLarge {
                size: payload.len(),
                max: MAX_PAYLOAD_BYTES,
            });
        }
        let mut writer = self.writer.lock().await;
        writer.write_all(payload).await?;
        writer.flush().await?;
        drop(writer);
        self.bytes_sent
            .fetch_add(payload.len() as u64, Ordering::Relaxed);
        self.frames_sent.fetch_add(1, Ordering::Relaxed);
        Ok(())
    }

    async fn recv(&self) -> Result<Vec<u8>, TransportError> {
        let mut reader = self.reader.lock().await;
        let mut prefix = [0_u8; 8];
        read_exact_or_closed(&mut *reader, &mut prefix).await?;
        let total = u32::from_be_bytes([prefix[0], prefix[1], prefix[2], prefix[3]]) as usize;
        if total > MAX_PAYLOAD_BYTES {
            return Err(TransportError::Protocol(format!(
                "la trama declara {total} bytes, más del máximo de {MAX_PAYLOAD_BYTES}"
            )));
        }
        let mut body = vec![0_u8; total];
        read_exact_or_closed(&mut *reader, &mut body).await?;
        drop(reader);
        self.bytes_received
            .fetch_add((8 + total) as u64, Ordering::Relaxed);
        self.frames_received.fetch_add(1, Ordering::Relaxed);
        let mut whole = Vec::with_capacity(8 + total);
        whole.extend_from_slice(&prefix);
        whole.extend_from_slice(&body);
        Ok(whole)
    }
}

/// Motor TCP con framing de longitud y `TCP_NODELAY`.
///
/// El framing es `u32` big-endian con la longitud del payload seguido del
/// payload crudo. Es el mismo esquema que usa el plano de datos para las
/// activaciones, de modo que un payload puede atravesar ambos sin traducción.
pub struct TcpEngine {
    peer: SocketAddr,
    reader: Mutex<OwnedReadHalf>,
    writer: Mutex<OwnedWriteHalf>,
    bytes_sent: AtomicU64,
    bytes_received: AtomicU64,
    frames_sent: AtomicU64,
    frames_received: AtomicU64,
}

impl TcpEngine {
    /// Conecta al par indicado.
    ///
    /// # Errors
    ///
    /// Devuelve el error de E/S de la conexión si el par no acepta.
    pub async fn connect(address: impl tokio::net::ToSocketAddrs) -> Result<Self, TransportError> {
        let stream = TcpStream::connect(address).await?;
        Self::from_stream(stream)
    }

    /// Acepta la siguiente conexión de un listener.
    ///
    /// # Errors
    ///
    /// Devuelve el error de E/S del `accept`.
    pub async fn accept(listener: &TcpListener) -> Result<Self, TransportError> {
        let (stream, _) = listener.accept().await?;
        Self::from_stream(stream)
    }

    fn from_stream(stream: TcpStream) -> Result<Self, TransportError> {
        stream.set_nodelay(true)?;
        let peer = stream.peer_addr()?;
        let (reader, writer) = stream.into_split();
        Ok(Self {
            peer,
            reader: Mutex::new(reader),
            writer: Mutex::new(writer),
            bytes_sent: AtomicU64::new(0),
            bytes_received: AtomicU64::new(0),
            frames_sent: AtomicU64::new(0),
            frames_received: AtomicU64::new(0),
        })
    }

    /// Dirección del par remoto.
    #[must_use]
    pub const fn peer(&self) -> SocketAddr {
        self.peer
    }
}

#[async_trait::async_trait]
impl TransportEngine for TcpEngine {
    fn backend(&self) -> TransportBackend {
        TransportBackend::Tcp
    }

    fn expected_rtt(&self) -> Duration {
        Duration::from_micros(u64::from(TransportBackend::Tcp.reference_rtt_us()))
    }

    fn stats(&self) -> TransportStats {
        TransportStats {
            bytes_sent: self.bytes_sent.load(Ordering::Relaxed),
            bytes_received: self.bytes_received.load(Ordering::Relaxed),
            frames_sent: self.frames_sent.load(Ordering::Relaxed),
            frames_received: self.frames_received.load(Ordering::Relaxed),
        }
    }

    async fn send(&self, payload: &[u8]) -> Result<(), TransportError> {
        if payload.len() > MAX_PAYLOAD_BYTES {
            return Err(TransportError::PayloadTooLarge {
                size: payload.len(),
                max: MAX_PAYLOAD_BYTES,
            });
        }
        let mut writer = self.writer.lock().await;
        let header = u32::try_from(payload.len())
            .map_err(|_| TransportError::PayloadTooLarge {
                size: payload.len(),
                max: MAX_PAYLOAD_BYTES,
            })?
            .to_be_bytes();
        writer.write_all(&header).await?;
        writer.write_all(payload).await?;
        writer.flush().await?;
        drop(writer);
        self.bytes_sent
            .fetch_add(payload.len() as u64, Ordering::Relaxed);
        self.frames_sent.fetch_add(1, Ordering::Relaxed);
        Ok(())
    }

    async fn recv(&self) -> Result<Vec<u8>, TransportError> {
        let mut reader = self.reader.lock().await;
        let mut header = [0_u8; FRAME_HEADER_BYTES];
        read_exact_or_closed(&mut *reader, &mut header).await?;
        let length = u32::from_be_bytes(header) as usize;
        if length > MAX_PAYLOAD_BYTES {
            return Err(TransportError::Protocol(format!(
                "longitud anunciada de {length} bytes excede el máximo de {MAX_PAYLOAD_BYTES}"
            )));
        }
        let mut buffer = vec![0_u8; length];
        read_exact_or_closed(&mut *reader, &mut buffer).await?;
        drop(reader);
        self.bytes_received
            .fetch_add(length as u64, Ordering::Relaxed);
        self.frames_received.fetch_add(1, Ordering::Relaxed);
        Ok(buffer)
    }
}

async fn read_exact_or_closed<R>(reader: &mut R, buffer: &mut [u8]) -> Result<(), TransportError>
where
    R: tokio::io::AsyncRead + Unpin,
{
    match reader.read_exact(buffer).await {
        Ok(_) => Ok(()),
        Err(error) if error.kind() == std::io::ErrorKind::UnexpectedEof => {
            Err(TransportError::Closed)
        }
        Err(error) => Err(TransportError::Io(error)),
    }
}

/// Resultado de sondear la pila RDMA de la plataforma.
#[derive(Debug, Clone, PartialEq, Eq, serde::Serialize)]
pub struct RdmaProbe {
    /// `true` sólo si hay dispositivos RDMA utilizables.
    pub available: bool,
    /// Dispositivos detectados (rutas o nombres), vacío si no hay.
    pub devices: Vec<String>,
    /// Explicación legible del resultado; nunca vacía.
    pub reason: String,
}

/// Sondea la disponibilidad real de RDMA en la plataforma.
///
/// La comprobación es deliberadamente honesta y barata:
///
/// * **Linux**: existe `/dev/infiniband/uverbs0` y hay al menos una entrada en
///   `/sys/class/infiniband`. Esas son las condiciones que `rdma-core` (y por
///   tanto `libibverbs`) necesita para abrir un *protection domain*.
/// * **Windows**: esta implementación devuelve `available = false`. Windows no
///   expone `libibverbs`; su equivalente es NetworkDirect, que requiere enlazar
///   otra API y otra NIC. Fingir lo contrario llevaría a un motor que compila y
///   falla en tiempo de ejecución, que es peor que no tenerlo.
/// * **Otras plataformas**: no disponible, con el motivo.
#[must_use]
pub fn probe_rdma() -> RdmaProbe {
    #[cfg(target_os = "linux")]
    {
        let mut devices = Vec::new();
        if let Ok(entries) = std::fs::read_dir("/sys/class/infiniband") {
            for entry in entries.flatten() {
                devices.push(entry.path().display().to_string());
            }
        }
        let uverbs = std::path::Path::new("/dev/infiniband/uverbs0").exists();
        match (uverbs, devices.is_empty()) {
            (true, false) => RdmaProbe {
                available: true,
                reason: format!(
                    "{} dispositivo(s) RDMA con /dev/infiniband/uverbs0 presente",
                    devices.len()
                ),
                devices,
            },
            (false, _) => RdmaProbe {
                available: false,
                devices,
                reason:
                    "no existe /dev/infiniband/uverbs0: rdma-core no está cargado o no hay NIC RoCE"
                        .to_owned(),
            },
            (true, true) => RdmaProbe {
                available: false,
                devices,
                reason: "uverbs presente pero /sys/class/infiniband está vacío".to_owned(),
            },
        }
    }
    #[cfg(target_os = "windows")]
    {
        RdmaProbe {
            available: false,
            devices: Vec::new(),
            reason:
                "Windows no expone libibverbs; el equivalente (NetworkDirect) exige otra API y \
                     una NIC con RoCE habilitado. Usa TCP en esta plataforma."
                    .to_owned(),
        }
    }
    #[cfg(not(any(target_os = "linux", target_os = "windows")))]
    {
        RdmaProbe {
            available: false,
            devices: Vec::new(),
            reason: format!("sin sonda RDMA para {}", std::env::consts::OS),
        }
    }
}

/// Selecciona el mejor backend disponible.
///
/// Devuelve el backend elegido y, si se pidió uno mejor del que hay, el motivo
/// del descenso. El motivo se propaga a los logs para que la degradación sea
/// visible en lugar de silenciosa.
#[must_use]
pub fn select_backend(preferred: TransportBackend) -> (TransportBackend, Option<String>) {
    match preferred {
        TransportBackend::Tcp => (TransportBackend::Tcp, None),
        TransportBackend::Ble | TransportBackend::LoRa => (
            TransportBackend::Tcp,
            Some(format!(
                "{} no está implementado en este binario: se usa TCP",
                preferred.as_str()
            )),
        ),
        TransportBackend::RoceV2 => {
            let probe = probe_rdma();
            if probe.available {
                (TransportBackend::RoceV2, None)
            } else {
                (
                    TransportBackend::Tcp,
                    Some(format!("RDMA no disponible: {}", probe.reason)),
                )
            }
        }
    }
}

/// Motor abierto junto con la nota de degradación, si la hubo.
pub struct OpenedTransport {
    /// Motor listo para enviar y recibir.
    pub engine: std::sync::Arc<dyn TransportEngine>,
    /// Motivo por el que no se usó el backend preferido.
    pub degraded: Option<String>,
}

/// Abre una conexión con el backend pedido, degradando a TCP si hace falta.
///
/// # Errors
///
/// * [`TransportError::Unsupported`] si se pide RoCEv2 y no hay RDMA (no se
///   degrada en silencio: la nota viaja en [`OpenedTransport::degraded`] cuando
///   la política lo permite, y este error cuando se exige el backend).
/// * Errores de E/S de la conexión TCP.
pub async fn open_strict(
    backend: TransportBackend,
    address: impl tokio::net::ToSocketAddrs,
) -> Result<std::sync::Arc<dyn TransportEngine>, TransportError> {
    match backend {
        TransportBackend::Tcp => {
            let engine = TcpEngine::connect(address).await?;
            Ok(std::sync::Arc::new(engine))
        }
        TransportBackend::RoceV2 => {
            let probe = probe_rdma();
            Err(TransportError::Unsupported {
                backend,
                reason: probe.reason,
            })
        }
        TransportBackend::Ble | TransportBackend::LoRa => Err(TransportError::Unsupported {
            backend,
            reason: format!(
                "el motor {} no está implementado: falta el ADR de la pila y el adaptador",
                backend.as_str()
            ),
        }),
    }
}

/// Abre una conexión degradando a TCP si el backend preferido no está.
///
/// Es la ruta que usa el orquestador: prefiere RDMA, acepta TCP, y deja
/// constancia del descenso en [`OpenedTransport::degraded`].
///
/// # Errors
///
/// Devuelve el error de E/S de la conexión TCP.
pub async fn open(
    preferred: TransportBackend,
    address: impl tokio::net::ToSocketAddrs,
) -> Result<OpenedTransport, TransportError> {
    let (backend, degraded) = select_backend(preferred);
    let engine = open_strict(backend, address).await?;
    Ok(OpenedTransport { engine, degraded })
}

#[cfg(test)]
mod tests {
    #![allow(
        clippy::unwrap_used,
        clippy::expect_used,
        clippy::panic,
        clippy::indexing_slicing
    )]

    use super::*;

    async fn pair() -> (TcpEngine, TcpEngine) {
        let listener = TcpListener::bind("127.0.0.1:0").await.expect("bind");
        let address = listener.local_addr().expect("addr");
        let client = tokio::spawn(async move { TcpEngine::connect(address).await });
        let server = TcpEngine::accept(&listener).await.expect("accept");
        let client = client.await.expect("join").expect("connect");
        (client, server)
    }

    #[tokio::test]
    async fn round_trip_preserves_bytes() {
        let (client, server) = pair().await;
        let payload = vec![7_u8; 1024];
        client.send(&payload).await.expect("envío");
        assert_eq!(server.recv().await.expect("recepción"), payload);
        assert_eq!(client.stats().bytes_sent, 1024);
        assert_eq!(client.stats().frames_sent, 1);
        assert_eq!(server.stats().bytes_received, 1024);
        assert_eq!(server.stats().frames_received, 1);
    }

    #[tokio::test]
    async fn bidirectional_and_sequenced() {
        let (client, server) = pair().await;
        client.send(b"uno").await.expect("envío 1");
        client.send(b"dos").await.expect("envío 2");
        assert_eq!(server.recv().await.expect("recv 1"), b"uno");
        assert_eq!(server.recv().await.expect("recv 2"), b"dos");
        server.send(b"ack").await.expect("ack");
        assert_eq!(client.recv().await.expect("recv ack"), b"ack");
        assert_eq!(client.stats().frames_sent, 2);
        assert_eq!(client.stats().frames_received, 1);
        assert_eq!(client.stats().total_bytes(), 3 + 3 + 3);
    }

    #[tokio::test]
    async fn empty_payload_is_a_valid_frame() {
        let (client, server) = pair().await;
        client.send(b"").await.expect("envío vacío");
        assert_eq!(server.recv().await.expect("recv"), Vec::<u8>::new());
        assert_eq!(server.stats().frames_received, 1);
    }

    #[tokio::test]
    async fn rejects_payload_over_the_limit() {
        let (client, _server) = pair().await;
        let oversized = vec![0_u8; MAX_PAYLOAD_BYTES + 1];
        match client.send(&oversized).await {
            Err(TransportError::PayloadTooLarge { size, max }) => {
                assert_eq!(size, MAX_PAYLOAD_BYTES + 1);
                assert_eq!(max, MAX_PAYLOAD_BYTES);
            }
            other => panic!("se esperaba PayloadTooLarge, llegó {other:?}"),
        }
        assert_eq!(client.stats().frames_sent, 0);
    }

    #[tokio::test]
    async fn rejects_absurd_length_header() {
        let listener = TcpListener::bind("127.0.0.1:0").await.expect("bind");
        let address = listener.local_addr().expect("addr");
        let raw = tokio::spawn(async move {
            let mut socket = TcpStream::connect(address).await.expect("connect");
            let announced = u32::try_from(MAX_PAYLOAD_BYTES + 1).expect("cabe en u32");
            socket
                .write_all(&announced.to_be_bytes())
                .await
                .expect("cabecera");
            socket
        });
        let engine = TcpEngine::accept(&listener).await.expect("accept");
        match engine.recv().await {
            Err(TransportError::Protocol(message)) => {
                assert!(message.contains("excede el máximo"), "{message}");
            }
            other => panic!("se esperaba Protocol, llegó {other:?}"),
        }
        raw.await.expect("join");
    }

    #[tokio::test]
    async fn closing_peer_reports_closed() {
        let (client, server) = pair().await;
        drop(server);
        // Cerrar sin escribir deja el `read_exact` en EOF.
        let outcome = tokio::time::timeout(Duration::from_secs(2), client.recv())
            .await
            .expect("no debe colgarse");
        assert!(
            matches!(outcome, Err(TransportError::Closed)),
            "{outcome:?}"
        );
    }

    #[test]
    fn rdma_probe_is_honest_about_the_platform() {
        let probe = probe_rdma();
        assert!(!probe.reason.is_empty(), "el motivo nunca debe estar vacío");
        if cfg!(target_os = "windows") {
            assert!(!probe.available);
            assert!(probe.reason.contains("NetworkDirect"));
            assert_eq!(probe.devices.len(), 0);
        }
    }

    #[test]
    fn selecting_rocev2_without_hardware_degrades_with_reason() {
        let (backend, degraded) = select_backend(TransportBackend::RoceV2);
        if probe_rdma().available {
            assert_eq!(backend, TransportBackend::RoceV2);
            assert!(degraded.is_none());
        } else {
            assert_eq!(backend, TransportBackend::Tcp);
            assert!(degraded.as_deref().unwrap_or_default().contains("RDMA"));
        }
    }

    #[test]
    fn tcp_is_selected_without_ceremony() {
        let (backend, degraded) = select_backend(TransportBackend::Tcp);
        assert_eq!(backend, TransportBackend::Tcp);
        assert!(degraded.is_none());
    }

    #[test]
    fn rocev2_reference_is_far_faster_than_tcp() {
        assert!(
            TransportBackend::RoceV2.reference_rtt_us() < TransportBackend::Tcp.reference_rtt_us()
        );
        let speedup = TransportBackend::RoceV2.speedup_over_tcp();
        assert!(
            speedup > 10.0,
            "el orden de magnitud esperado es ≥10×, fue {speedup}"
        );
    }

    #[tokio::test]
    async fn strict_rocev2_fails_loudly_instead_of_pretending() {
        let listener = TcpListener::bind("127.0.0.1:0").await.expect("bind");
        let address = listener.local_addr().expect("addr");
        let outcome = open_strict(TransportBackend::RoceV2, address).await;
        match outcome {
            Err(TransportError::Unsupported { backend, reason }) => {
                assert_eq!(backend, TransportBackend::RoceV2);
                assert_ne!(reason.len(), 0);
            }
            Err(other) => panic!("se esperaba Unsupported, llegó {other:?}"),
            Ok(_) => assert!(
                probe_rdma().available,
                "si no hay RDMA, open_strict debe fallar"
            ),
        }
    }

    #[tokio::test]
    async fn open_degrades_from_rocev2_to_tcp() {
        let listener = TcpListener::bind("127.0.0.1:0").await.expect("bind");
        let address = listener.local_addr().expect("addr");
        let server = tokio::spawn(async move { TcpEngine::accept(&listener).await });
        let opened = open(TransportBackend::RoceV2, address).await.expect("abre");
        let server = server.await.expect("join").expect("accept");
        opened.engine.send(b"hola").await.expect("envío");
        assert_eq!(server.recv().await.expect("recv"), b"hola");
        if !probe_rdma().available {
            assert_eq!(opened.engine.backend(), TransportBackend::Tcp);
            assert!(opened.degraded.is_some());
        }
    }

    #[tokio::test]
    async fn concurrent_senders_do_not_interleave_frames() {
        let listener = TcpListener::bind("127.0.0.1:0").await.expect("bind");
        let address = listener.local_addr().expect("addr");
        let accept = tokio::spawn(async move { TcpEngine::accept(&listener).await });
        let client = std::sync::Arc::new(TcpEngine::connect(address).await.expect("connect"));
        let server = accept.await.expect("join").expect("accept");

        let mut handles = Vec::new();
        for index in 0..8_u8 {
            let peer = std::sync::Arc::clone(&client);
            handles.push(tokio::spawn(async move {
                peer.send(&[index; 64]).await.expect("envío");
            }));
        }
        for handle in handles {
            handle.await.expect("join");
        }

        let mut seen = Vec::new();
        for _ in 0..8 {
            let frame = server.recv().await.expect("recv");
            assert_eq!(frame.len(), 64);
            assert!(
                frame.iter().all(|byte| *byte == frame[0]),
                "una trama mezclada indicaría escritura concurrente sin exclusión"
            );
            seen.push(frame[0]);
        }
        seen.sort_unstable();
        assert_eq!(seen, (0..8_u8).collect::<Vec<u8>>());
        assert_eq!(client.stats().frames_sent, 8);
    }

    #[tokio::test]
    async fn shared_engine_is_usable_across_tasks() {
        let listener = TcpListener::bind("127.0.0.1:0").await.expect("bind");
        let address = listener.local_addr().expect("addr");
        let server_task = tokio::spawn(async move { TcpEngine::accept(&listener).await });
        let client = TcpEngine::connect(address).await.expect("connect");
        let shared: std::sync::Arc<dyn TransportEngine> = std::sync::Arc::new(client);
        let server = server_task.await.expect("join").expect("accept");
        let sender = std::sync::Arc::clone(&shared);
        tokio::spawn(async move { sender.send(b"desde otra tarea").await.expect("envío") })
            .await
            .expect("join");
        assert_eq!(server.recv().await.expect("recv"), b"desde otra tarea");
        assert_eq!(shared.stats().frames_sent, 1);
        assert_eq!(shared.expected_rtt(), Duration::from_micros(250));
    }
}

#[cfg(test)]
mod heterogeneous_transport_tests {
    #![allow(clippy::unwrap_used, clippy::expect_used, clippy::panic)]

    use super::*;

    #[test]
    fn los_backends_no_implementados_se_declaran() {
        // No se finge hablar BLE ni LoRa: se declaran, se nombran y se rechazan con motivo.
        for backend in [TransportBackend::Ble, TransportBackend::LoRa] {
            let (chosen, note) = select_backend(backend);
            assert_eq!(chosen, TransportBackend::Tcp, "debe degradar a TCP");
            let note = note.expect("la degradación debe explicarse");
            assert!(note.contains(backend.as_str()), "{note}");
            assert!(note.contains("no está implementado"), "{note}");
        }
    }

    #[test]
    fn tcp_no_se_degrada() {
        let (chosen, note) = select_backend(TransportBackend::Tcp);
        assert_eq!(chosen, TransportBackend::Tcp);
        assert!(note.is_none());
    }

    #[tokio::test]
    async fn abrir_ble_o_lora_falla_con_unsupported() {
        // `open_strict` es la puerta que exige el backend exacto: devuelve error explícito en
        // vez de abrir TCP y que el llamante crea que habla LoRa.
        for backend in [TransportBackend::Ble, TransportBackend::LoRa] {
            let result = open_strict(backend, "127.0.0.1:1").await;
            assert!(
                matches!(result, Err(TransportError::Unsupported { .. })),
                "{backend:?} debería devolver Unsupported"
            );
        }
    }

    #[test]
    fn los_nombres_son_estables() {
        assert_eq!(TransportBackend::Ble.as_str(), "ble");
        assert_eq!(TransportBackend::LoRa.as_str(), "lora");
        assert_eq!(TransportBackend::Ble.to_string(), "ble");
    }

    #[test]
    fn el_rtt_de_referencia_ordena_los_backends() {
        // Orden físico: RoCEv2 < TCP < BLE < LoRa. Si alguien cambia una cifra, esto lo dice.
        let roce = TransportBackend::RoceV2.reference_rtt_us();
        let tcp = TransportBackend::Tcp.reference_rtt_us();
        let ble = TransportBackend::Ble.reference_rtt_us();
        let lora = TransportBackend::LoRa.reference_rtt_us();
        assert!(roce < tcp, "{roce} < {tcp}");
        assert!(tcp < ble, "{tcp} < {ble}");
        assert!(ble < lora, "{ble} < {lora}");
    }

    #[test]
    fn lora_es_peor_que_tcp_por_cuatro_ordenes() {
        // Honestidad sobre el medio: LoRa sirve para latidos y membresía, no para reenviar
        // activaciones. El número lo deja claro sin necesidad de prosa.
        let speedup = TransportBackend::LoRa.speedup_over_tcp();
        assert!(speedup < 0.001, "LoRa es {speedup}x TCP");
    }
}
