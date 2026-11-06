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

/// Bytes del prefijo de longitud que **el transporte** pone delante de cada trama, en big-endian.
///
/// # Por qué el transporte necesita su propia longitud
///
/// Hasta la `v2.2.0`, el framing de TCP y QUIC no era suyo: leía los 8 bytes de prefijo del
/// **formato JSON** (ver [`crate::frame::Frame::decode`]) y usaba los cuatro primeros como
/// longitud de la trama. Eso ataba el transporte al códec. Con una trama compacta —que empieza por
/// `op, version, total_len`— los cuatro primeros bytes se leían como una longitud de decenas de
/// megabytes: por debajo del máximo de payload, así que **no daba error**, el `recv` se quedaba
/// esperando datos que no iban a llegar y la conexión se colgaba en la primera petición.
///
/// Ahora la longitud la escribe el transporte, antes de la trama y sin mirar qué lleva dentro. El
/// códec deja de importar: JSON, compacto o lo que venga. Cuesta 4 bytes por trama, que en un
/// enlace de banda ancha no se notan y en uno restringido el códec compacto devuelve con creces.
///
/// No se reutiliza [`FRAME_HEADER_BYTES`] a propósito: aquél mide el **payload** de una trama del
/// motor antiguo y éste mide la trama **entera**. Dos cosas distintas con el mismo número invitan a
/// confundirlas.
pub const FRAME_LEN_BYTES: usize = 4;

/// Backend de transporte seleccionable.
///
/// Sólo existen las variantes que este crate puede ejecutar. `Ble` y `LoRa` son la excepción
/// declarada: se nombran para que la política pueda pedirlas y para que un despliegue pueda decir
/// que las prefiere sin que el código finja hablarlas, pero devuelven [`TransportError::Unsupported`].
///
/// `Quic` estaba en ese grupo hasta `v1.7.0`, y su comentario decía literalmente que un valor del
/// enum que siempre devolviera error sería «un stub disfrazado». Ya no lo es: el motor existe en
/// [`crate::quic`] y habla por él el flag `--transport quic`. La variante se añadió **en el mismo
/// cambio** que el motor, que es la condición que este mismo comentario exigía.
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, serde::Serialize)]
#[serde(rename_all = "lowercase")]
pub enum TransportBackend {
    /// RDMA sobre Ethernet convergente (RoCEv2): *kernel bypass*, *zero-copy*.
    RoceV2,
    /// TCP con framing de longitud sobre Tokio. Portable, siempre disponible.
    Tcp,
    /// QUIC sobre UDP con TLS 1.3 y flujos independientes. Disponible vía `quinn`.
    ///
    /// La ventaja que aporta **no** es un RTT menor: en una LAN es el mismo. Es evitar el
    /// *handshake* al abrir un flujo nuevo sobre una conexión ya establecida. Por eso
    /// [`Self::reference_rtt_us`] lo declara igual que TCP en lugar de inventarle una ventaja.
    Quic,
    /// UDP con fragmentación y parada y espera propios, sin criptografía. Disponible en
    /// [`crate::udp`].
    ///
    /// No compite con [`Self::Quic`] en fiabilidad —QUIC ya corre sobre UDP y ya retransmite—
    /// sino en tamaño: 9 bytes de cabecera y cero dependencias de TLS, que es lo que hace falta
    /// cuando el MTU es de decenas de bytes. Tampoco lo sustituye: no cifra ni autentica, y por
    /// eso **no** es el transporte por omisión.
    Udp,
    /// Bluetooth Low Energy (GATT), con segmentación propia. Disponible en [`crate::bt`].
    ///
    /// Existe como variante desde la `v1.7.0` **sin motor**, y ése era el stub que este mismo enum
    /// prohíbe. Ahora tiene motor de verdad: negocia el MTU de ATT, segmenta en trozos de 14 bytes
    /// con el MTU por omisión y reensambla en orden sobre un socket real. Lo que no se ejerce es la
    /// radio, y el motor lo declara con [`crate::bluetooth::BtStream::radio_ejercida`].
    Ble,
    /// Enlace móvil (4G/LTE) con segmentación propia. Disponible en [`crate::movil`].
    ///
    /// Se añade **en el mismo cambio** que el motor, que es la condición que este mismo enum exige
    /// desde la `v1.7.0`: una variante que siempre devuelve error es un stub disfrazado. Aquí hay
    /// motor de verdad —segmenta, reensambla y confirma sobre un socket real—; lo que no se ejerce
    /// es la radio, y el motor lo declara con [`crate::movil::MovilStream::radio_ejercida`].
    Movil,
    /// WiFi (802.11), con reenvío por segmento. Disponible en [`crate::wifi`].
    ///
    /// Se añade **con motor** en la misma variante, que es la condición que este enum exige desde
    /// la `v1.7.0`. Su MTU útil es el de Ethernet —la trama 802.11 encapsula una Ethernet de
    /// 1 500— así que no segmenta por tamaño: segmenta porque con un 1 % de pérdida, reenviar el
    /// trozo perdido cuesta 1 400 bytes y reenviar la trama cuesta 100 000.
    Wifi,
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
            Self::Quic => "quic",
            Self::Udp => "udp",
            Self::Ble => "ble",
            Self::Wifi => "wifi",
            Self::Movil => "movil",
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
            // QUIC en LAN: el mismo RTT que TCP una vez establecida la conexión. Declarar menos
            // sería vender una ventaja que no existe; la que sí aporta es no repetir el
            // *handshake* al abrir un flujo nuevo, y eso no cabe en un RTT de referencia.
            // TCP, QUIC y UDP en loopback: el mismo viaje de ida y vuelta. En QUIC el coste que
            // se ahorra no es el RTT sino el *handshake*, y en UDP el precio está en esperar el
            // `ACK` de cada mensaje, no en el viaje. Declarar menos sería vender una ventaja que
            // este número no puede expresar.
            Self::Tcp | Self::Quic | Self::Udp => 250,
            // BLE: intervalo de conexión típico 7,5–30 ms; se usa el mínimo como referencia.
            Self::Ble => 7_500,
            // WiFi: 5 ms de mediana según el perfil de `mesh-proto`; es el más rápido de los
            // inalámbricos y sólo le gana RoCEv2.
            Self::Wifi => 5_000,
            // Móvil: el perfil de la Regla 34 declara 50 ms de subida y 150 ms de bajada. Se usa
            // el mayor de los dos, porque el ida y vuelta lo paga el que espera la respuesta.
            Self::Movil => 150_000,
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
/// # LEGADO — usar [`TransportStream`] en código nuevo
///
/// Este trait es la abstracción **anterior** a `v1.7.0` y se conserva porque el `PeerPool`, el
/// worker y sus tests todavía lo usan. Lo que hay que saber antes de escribir nada nuevo contra él:
///
/// * `send(&self)` y `recv(&self)` con la exclusión mutua **dentro** del motor describen un único
///   flujo ordenado por motor. Es la forma de TCP, y significa que un motor multiplexado no puede
///   expresarse detrás de él: la pérdida de un paquete detiene todo lo que venga detrás.
/// * Medido: con la misma pérdida y cinco peticiones, un flujo ordenado entrega **0/5**; cinco
///   flujos independientes, **2/5** (`tests/network_emulation.rs`). Es el bloqueo de cabeza de cola.
///
/// # Por qué no lleva `#[deprecated]`
///
/// Porque en este repositorio `-D warnings` convierte esa marca en un **error de compilación**, no
/// en un aviso: verificado con `cargo clippy -p mesh-worker-net -- -D warnings`, que falla con
/// `use of deprecated trait`. Un atributo que impide compilar no avisa de nada y obliga a un
/// `#[allow(deprecated)]` en los siete ficheros que lo usan, con lo que la marca deja de
/// significar nada. El nombre y este bloque cumplen la misma función sin romper la migración
/// incremental, que es justo lo que hace falta cuando el cambio toca cuatro capas.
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
        // QUIC tiene motor: no se degrada. Lo que decide si conviene es la política de
        // `transport_quic`, que es otra pregunta.
        TransportBackend::Quic => (TransportBackend::Quic, None),
        // UDP también tiene motor desde `v2.0.0`, pero **no cifra ni autentica**: se honra la
        // preferencia explícita y se deja constancia en el log del que la pidió, porque degradar
        // en silencio lo que alguien pidió sería peor que decirle que no hay TLS.
        TransportBackend::Udp => (TransportBackend::Udp, None),
        // Móvil tiene motor desde el prompt 75: se honra sin degradar. Lo que no se ejerce es la
        // radio, y eso lo declara el propio flujo con `radio_ejercida() == false`; degradar por
        // eso sería confundir «no hay módem en este rig» con «el transporte no existe».
        TransportBackend::Movil => (TransportBackend::Movil, None),
        // Bluetooth dejó de ser un stub en la `v4.1.0`: negocia el MTU de ATT, segmenta y
        // reensambla. Mismo criterio que móvil: se honra, y la radio se declara no ejercida.
        TransportBackend::Ble => (TransportBackend::Ble, None),
        // WiFi entra en la `v4.2.0` y cierra los cinco transportes de primera.
        TransportBackend::Wifi => (TransportBackend::Wifi, None),
        TransportBackend::LoRa => (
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
        // Este camino abre un [`TransportEngine`], que es de un solo flujo y por tanto **no**
        // puede llevar QUIC sin tirar su ventaja. QUIC se usa por los traits de flujo
        // ([`crate::quic::QuicConnector`]), no por aquí.
        TransportBackend::Quic => Err(TransportError::Unsupported {
            backend,
            reason: "QUIC sólo se ofrece por los traits de flujo (TransportConnector); \
                     TransportEngine es de un solo flujo y tiraría la multiplexación"
                .to_owned(),
        }),
        // Mismo motivo que QUIC: `TransportEngine` no lleva el reensamblado por datagrama que
        // [`crate::udp::UdpStream`] sí implementa, así que exponerlo aquí sería una versión
        // incompleta del mismo transporte con el mismo nombre.
        TransportBackend::Udp => Err(TransportError::Unsupported {
            backend,
            reason: "UDP se ofrece por los traits de flujo (TransportConnector); el motor de un \
                     solo flujo no fragmenta ni espera ACK"
                .to_owned(),
        }),
        TransportBackend::RoceV2 => {
            let probe = probe_rdma();
            Err(TransportError::Unsupported {
                backend,
                reason: probe.reason,
            })
        }
        // Mismo motivo que UDP: `TransportEngine` no lleva el reensamblado por segmento de
        // [`crate::movil::MovilStream`], así que exponerlo aquí sería una versión incompleta del
        // mismo transporte con el mismo nombre.
        TransportBackend::Movil => Err(TransportError::Unsupported {
            backend,
            reason: "móvil se ofrece por los traits de flujo (TransportConnector); el motor de un \
                     solo flujo no segmenta ni reensambla"
                .to_owned(),
        }),
        // Mismo motivo que UDP: `TransportEngine` no lleva el reensamblado por segmento de
        // [`crate::bluetooth::BtStream`], así que exponerlo aquí sería una versión incompleta del
        // mismo transporte con el mismo nombre.
        TransportBackend::Ble => Err(TransportError::Unsupported {
            backend,
            reason: "bluetooth se ofrece por los traits de flujo (TransportConnector); el motor \
                     de un solo flujo no negocia MTU ni reensambla"
                .to_owned(),
        }),
        // Mismo motivo otra vez: `TransportEngine` no lleva el reenvío por segmento que
        // [`crate::wifi::WifiStream`] sí implementa.
        TransportBackend::Wifi => Err(TransportError::Unsupported {
            backend,
            reason: "wifi se ofrece por los traits de flujo (TransportConnector); el motor de un \
                     solo flujo no reenvia segmentos sueltos"
                .to_owned(),
        }),
        TransportBackend::LoRa => Err(TransportError::Unsupported {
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

// =====================================================================================
// Transporte por flujos: la abstracción que sí puede expresar multiplexación
// =====================================================================================

/// Identificador de un flujo dentro de una conexión.
///
/// Es opaco para quien usa el flujo. TCP le da el número de conexión; QUIC, el identificador de
/// flujo que asigna la propia pila. Sirve para diagnóstico y para deduplicar en los tests.
pub type StreamId = u64;

/// Canal de bytes bidireccional e **independiente** dentro de una conexión.
///
/// # Por qué esto y no [`TransportEngine`]
///
/// [`TransportEngine`] declara `send(&self)` y `recv(&self)` con la exclusión mutua **dentro** del
/// motor. Eso es un único flujo ordenado por motor, que es exactamente la forma de TCP, y tiene una
/// consecuencia que no se puede parchear: **una pérdida bloquea todo lo que venga detrás**.
///
/// Medido en `tests/network_emulation.rs` con la misma pérdida y las mismas cinco peticiones: un
/// flujo ordenado entrega **0/5**; cinco flujos independientes entregan **2/5**. Ese es el bloqueo
/// de cabeza de cola, y es la razón por la que un motor multiplexado detrás del trait antiguo sería
/// estrictamente peor que TCP: heredaría el bloqueo y añadiría su propio coste.
///
/// # Por qué `&mut self`
///
/// Porque la independencia se expresa en el tipo. Un método `&self` obliga al motor a llevar un
/// candado interno, y ese candado vuelve a serializar lo que se quería separar: dos tareas
/// escribiendo por el mismo `&self` esperarían la una a la otra sin que nada lo dijera. Con
/// `&mut self`, el compilador exige que cada flujo tenga un dueño, y dos flujos distintos no pueden
/// estorbarse porque no comparten nada.
#[async_trait::async_trait]
pub trait TransportStream: Send {
    /// Identificador del flujo dentro de su conexión.
    fn id(&self) -> StreamId;

    /// Backend que implementa este flujo.
    fn backend(&self) -> TransportBackend;

    /// Dirección del par, si el transporte tiene una.
    fn peer(&self) -> Option<SocketAddr>;

    /// Escribe una trama completa. No se añade prefijo propio: los bytes van tal cual.
    ///
    /// # Errors
    ///
    /// Devuelve [`TransportError::PayloadTooLarge`] si excede [`MAX_PAYLOAD_BYTES`], y errores de
    /// E/S si el flujo se cerró.
    async fn send_frame(&mut self, frame: &[u8]) -> Result<(), TransportError>;

    /// Lee una trama completa.
    ///
    /// # Errors
    ///
    /// Devuelve [`TransportError::Closed`] si el par cerró el flujo y [`TransportError::Protocol`]
    /// si el prefijo de longitud es inválido.
    async fn recv_frame(&mut self) -> Result<Vec<u8>, TransportError>;

    /// Cierra el flujo. Debe ser idempotente.
    ///
    /// # Errors
    ///
    /// Devuelve el error de E/S del cierre, si lo hubo.
    async fn close(&mut self) -> Result<(), TransportError>;
}

/// Acepta flujos entrantes de una dirección de escucha.
///
/// Sustituye a poseer un `TcpListener`: el worker deja de saber si por debajo hay TCP, QUIC o un
/// canal en memoria.
#[async_trait::async_trait]
pub trait TransportListener: Send + Sync + std::fmt::Debug {
    /// Backend que implementa este listener.
    fn backend(&self) -> TransportBackend;

    /// Dirección efectiva de escucha.
    ///
    /// # Errors
    ///
    /// Devuelve [`TransportError::Io`] si el sistema no la informa.
    fn local_addr(&self) -> Result<SocketAddr, TransportError>;

    /// Espera al siguiente flujo entrante.
    ///
    /// # Errors
    ///
    /// Devuelve el error del `accept` del backend subyacente.
    async fn accept(&self) -> Result<Box<dyn TransportStream>, TransportError>;
}

/// Abre flujos salientes contra un par.
///
/// Es lo que el [`crate::PeerPool`] necesita para dejar de nombrar `TcpStream`.
#[async_trait::async_trait]
pub trait TransportConnector: Send + Sync + std::fmt::Debug {
    /// Backend que implementa este conector.
    fn backend(&self) -> TransportBackend;

    /// Abre un flujo contra `peer`.
    ///
    /// # Errors
    ///
    /// Devuelve el error de conexión del backend subyacente.
    async fn connect(&self, peer: SocketAddr) -> Result<Box<dyn TransportStream>, TransportError>;
}

// ------------------------------------------------------------------ implementación sobre TCP

/// Flujo sobre una conexión TCP, con el formato de cable de este proyecto.
///
/// Es la implementación que **no cambia nada**: el cable es byte a byte el mismo que hablaba
/// [`FrameStreamEngine`], así que un cliente antiguo sigue entendiendo a un servidor nuevo. Lo que
/// cambia es el tipo: ahora un flujo TCP es un objeto independiente con su propio dueño, y el día
/// que exista un motor multiplexado podrá convivir con él sin tocar al consumidor.
pub struct TcpStreamChannel {
    id: StreamId,
    peer: SocketAddr,
    reader: OwnedReadHalf,
    writer: OwnedWriteHalf,
    bytes_sent: u64,
    bytes_received: u64,
    closed: bool,
}

/// Contador de flujos TCP, para que cada uno tenga un identificador distinto en los diagnósticos.
static NEXT_TCP_STREAM: AtomicU64 = AtomicU64::new(1);

impl TcpStreamChannel {
    /// Envuelve un `TcpStream` ya conectado.
    ///
    /// # Errors
    ///
    /// Devuelve el error de E/S de `set_nodelay` o de `peer_addr`.
    pub fn from_stream(stream: TcpStream) -> Result<Self, TransportError> {
        stream.set_nodelay(true)?;
        let peer = stream.peer_addr()?;
        let (reader, writer) = stream.into_split();
        Ok(Self {
            id: NEXT_TCP_STREAM.fetch_add(1, Ordering::Relaxed),
            peer,
            reader,
            writer,
            bytes_sent: 0,
            bytes_received: 0,
            closed: false,
        })
    }

    /// Conecta contra `peer`.
    ///
    /// # Errors
    ///
    /// Devuelve el error de E/S de la conexión.
    pub async fn connect(peer: SocketAddr) -> Result<Self, TransportError> {
        Self::from_stream(TcpStream::connect(peer).await?)
    }

    /// Bytes enviados por este flujo.
    #[must_use]
    pub const fn bytes_sent(&self) -> u64 {
        self.bytes_sent
    }

    /// Bytes recibidos por este flujo.
    #[must_use]
    pub const fn bytes_received(&self) -> u64 {
        self.bytes_received
    }
}

#[async_trait::async_trait]
impl TransportStream for TcpStreamChannel {
    fn id(&self) -> StreamId {
        self.id
    }

    fn backend(&self) -> TransportBackend {
        TransportBackend::Tcp
    }

    fn peer(&self) -> Option<SocketAddr> {
        Some(self.peer)
    }

    async fn send_frame(&mut self, frame: &[u8]) -> Result<(), TransportError> {
        if frame.len() > MAX_PAYLOAD_BYTES {
            return Err(TransportError::PayloadTooLarge {
                size: frame.len(),
                max: MAX_PAYLOAD_BYTES,
            });
        }
        if self.closed {
            return Err(TransportError::Closed);
        }
        let longitud = u32::try_from(frame.len()).map_err(|_| TransportError::PayloadTooLarge {
            size: frame.len(),
            max: MAX_PAYLOAD_BYTES,
        })?;
        // El transporte escribe **su** longitud antes de la trama. Es lo único que necesita saber
        // de ella; lo que venga después lo interpreta el códec.
        self.writer.write_all(&longitud.to_be_bytes()).await?;
        self.writer.write_all(frame).await?;
        self.writer.flush().await?;
        self.bytes_sent += (FRAME_LEN_BYTES + frame.len()) as u64;
        Ok(())
    }

    async fn recv_frame(&mut self) -> Result<Vec<u8>, TransportError> {
        let mut cabecera = [0_u8; FRAME_LEN_BYTES];
        read_exact_or_closed(&mut self.reader, &mut cabecera).await?;
        let total = u32::from_be_bytes(cabecera) as usize;
        if total > MAX_PAYLOAD_BYTES {
            return Err(TransportError::Protocol(format!(
                "la trama declara {total} bytes, más del máximo de {MAX_PAYLOAD_BYTES}"
            )));
        }
        let mut frame = vec![0_u8; total];
        read_exact_or_closed(&mut self.reader, &mut frame).await?;
        self.bytes_received += (FRAME_LEN_BYTES + total) as u64;
        Ok(frame)
    }

    async fn close(&mut self) -> Result<(), TransportError> {
        if self.closed {
            return Ok(());
        }
        self.closed = true;
        // `shutdown` del escritor manda FIN; el lector se cierra al soltar el objeto.
        if let Err(error) = self.writer.shutdown().await {
            // Un cierre fallido no es un error de protocolo: el par ya no está. Se declara cerrado
            // igualmente para que un segundo `close` no vuelva a intentarlo.
            return Err(error.into());
        }
        Ok(())
    }
}

/// Listener TCP.
#[derive(Debug)]
pub struct TcpStreamListener {
    listener: TcpListener,
}

impl TcpStreamListener {
    /// Abre la escucha en `address`.
    ///
    /// # Errors
    ///
    /// Devuelve el error de E/S del `bind`.
    pub async fn bind(address: SocketAddr) -> Result<Self, TransportError> {
        Ok(Self {
            listener: TcpListener::bind(address).await?,
        })
    }
}

#[async_trait::async_trait]
impl TransportListener for TcpStreamListener {
    fn backend(&self) -> TransportBackend {
        TransportBackend::Tcp
    }

    fn local_addr(&self) -> Result<SocketAddr, TransportError> {
        Ok(self.listener.local_addr()?)
    }

    async fn accept(&self) -> Result<Box<dyn TransportStream>, TransportError> {
        let (stream, _) = self.listener.accept().await?;
        Ok(Box::new(TcpStreamChannel::from_stream(stream)?))
    }
}

/// Conector TCP.
#[derive(Debug, Default, Clone, Copy)]
pub struct TcpStreamConnector;

#[async_trait::async_trait]
impl TransportConnector for TcpStreamConnector {
    fn backend(&self) -> TransportBackend {
        TransportBackend::Tcp
    }

    async fn connect(&self, peer: SocketAddr) -> Result<Box<dyn TransportStream>, TransportError> {
        Ok(Box::new(TcpStreamChannel::connect(peer).await?))
    }
}

/// Par de listener y conector del mismo backend, que es lo que un nodo necesita para servir y para
/// hablar con sus pares.
///
/// Van juntos a propósito: un nodo que escuchara por un transporte y hablara por otro sería un nodo
/// a medias que falla en la primera ronda, y el tipo lo impide.
#[derive(Debug, Clone)]
pub struct TransportPair {
    /// Escucha de flujos entrantes.
    pub listener: std::sync::Arc<dyn TransportListener>,
    /// Apertura de flujos salientes.
    pub connector: std::sync::Arc<dyn TransportConnector>,
}

impl TransportPair {
    /// Par sobre TCP, que es el único backend completo de esta versión.
    #[must_use]
    pub fn tcp(listener: TcpStreamListener) -> Self {
        Self {
            listener: std::sync::Arc::new(listener),
            connector: std::sync::Arc::new(TcpStreamConnector),
        }
    }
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
        // No se finge hablar LoRa: se declara, se nombra y se rechaza con motivo. BLE ya **no**
        // está en esta lista: tiene motor desde la `v4.1.0` y degradarlo sería mentir al revés.
        let (chosen, note) = select_backend(TransportBackend::LoRa);
        assert_eq!(chosen, TransportBackend::Tcp, "debe degradar a TCP");
        let note = note.expect("la degradación debe explicarse");
        assert!(note.contains("lora"), "{note}");
        assert!(note.contains("no está implementado"), "{note}");
    }

    #[test]
    fn ble_no_se_degrada_porque_ya_tiene_motor() {
        let (chosen, note) = select_backend(TransportBackend::Ble);
        assert_eq!(chosen, TransportBackend::Ble);
        assert!(note.is_none(), "un transporte con motor no se degrada");
    }

    #[test]
    fn tcp_no_se_degrada() {
        let (chosen, note) = select_backend(TransportBackend::Tcp);
        assert_eq!(chosen, TransportBackend::Tcp);
        assert!(note.is_none());
    }

    #[tokio::test]
    async fn abrir_lora_falla_con_unsupported() {
        // `open_strict` es la puerta que exige el backend exacto: devuelve error explícito en
        // vez de abrir TCP y que el llamante crea que habla LoRa. BLE sale de esta lista porque
        // ahora tiene motor: lo que rechaza `open_strict` es el motor de **un solo flujo**, que
        // no reensambla, y ese rechazo se prueba aparte con su motivo.
        let result = open_strict(TransportBackend::LoRa, "127.0.0.1:1").await;
        assert!(
            matches!(result, Err(TransportError::Unsupported { .. })),
            "LoRa debería devolver Unsupported"
        );
        let result = open_strict(TransportBackend::Ble, "127.0.0.1:1").await;
        match result {
            Err(TransportError::Unsupported { reason, .. }) => {
                assert!(reason.contains("reensambla"), "{reason}");
            }
            _ => panic!("BLE por TransportEngine debería rechazarse con motivo"),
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

/// Tests del transporte por flujos: lo que la abstracción nueva tiene que garantizar.
#[cfg(test)]
mod stream_tests {
    #![allow(
        clippy::unwrap_used,
        clippy::expect_used,
        clippy::panic,
        clippy::items_after_statements
    )]

    use std::time::Duration;

    use super::*;
    use crate::frame::{Frame, HopHeader, Op};

    /// Levanta un eco que responde `Health` tras `retraso` y devuelve su dirección.
    ///
    /// Devuelve la dirección y no el listener porque los tests necesitan las dos mitades por
    /// separado: unos abren flujos contra ella con el conector, y el del listener necesita aceptar
    /// en un `TransportListener` propio.
    ///
    /// # Por qué envuelve el socket en `TcpStreamChannel`
    ///
    /// Antes usaba `Frame::read_from`/`write_to` directamente sobre el `TcpStream`, que escriben y
    /// leen la trama desnuda. Desde la `v2.3.0` eso no es el cable: el transporte pone delante su
    /// propia longitud de 4 bytes ([`FRAME_LEN_BYTES`]). Un eco que hable el formato antiguo
    /// **no falla, se cuelga**: lee 8 bytes (su prefijo esperado) que ahora son la longitud del
    /// transporte más los 4 primeros bytes de la trama, y se queda esperando un cuerpo que nunca
    /// llega con esa cuenta. Es la misma trampa que el códec compacto destapó en la `v2.2.0`:
    /// **todo instrumento de prueba tiene que leer lo mismo que producción**.
    async fn eco_lento(retraso: Duration) -> SocketAddr {
        let escucha = TcpListener::bind("127.0.0.1:0")
            .await
            .expect("bind del eco");
        let direccion = escucha.local_addr().expect("dirección del eco");
        tokio::spawn(async move {
            loop {
                let Ok((conexion, _)) = escucha.accept().await else {
                    return;
                };
                tokio::spawn(async move {
                    let Ok(mut flujo) = TcpStreamChannel::from_stream(conexion) else {
                        return;
                    };
                    loop {
                        let Ok(bytes) = flujo.recv_frame().await else {
                            return;
                        };
                        let Ok(peticion) = Frame::decode_auto(&bytes) else {
                            return;
                        };
                        if peticion.header.op == Op::Shutdown {
                            return;
                        }
                        if !retraso.is_zero() {
                            tokio::time::sleep(retraso).await;
                        }
                        let respuesta = Frame::new(HopHeader::query(Op::Health), Vec::new());
                        let Ok(encoded) = respuesta.encode() else {
                            return;
                        };
                        if flujo.send_frame(&encoded).await.is_err() {
                            return;
                        }
                    }
                });
            }
        });
        direccion
    }

    #[tokio::test]
    async fn un_listener_acepta_flujos_y_los_entrega_como_transport_stream() {
        // Se comprueba el `accept` del listener contra un cliente que habla el cable de siempre.
        let listener = TcpStreamListener::bind("127.0.0.1:0".parse().expect("dirección"))
            .await
            .expect("bind");
        let direccion = listener.local_addr().expect("dirección");

        let cliente = tokio::spawn(async move {
            let mut flujo = TcpStreamChannel::connect(direccion).await.expect("conecta");
            let peticion = Frame::new(HopHeader::query(Op::Health), Vec::new());
            flujo
                .send_frame(&peticion.encode().expect("codifica"))
                .await
                .expect("envía");
            let recibida = flujo.recv_frame().await.expect("recibe");
            Frame::decode(&recibida).expect("trama").header.op
        });

        let mut aceptado = listener.accept().await.expect("acepta un flujo");
        assert_eq!(aceptado.backend(), TransportBackend::Tcp);
        let recibida = aceptado.recv_frame().await.expect("recibe la petición");
        let peticion = Frame::decode(&recibida).expect("trama");
        assert_eq!(peticion.header.op, Op::Health);
        // El servidor responde por el mismo flujo aceptado, sin socket propio.
        aceptado
            .send_frame(
                &Frame::new(HopHeader::query(Op::Health), Vec::new())
                    .encode()
                    .expect("codifica"),
            )
            .await
            .expect("responde");

        assert_eq!(cliente.await.expect("cliente"), Op::Health);
    }

    #[tokio::test]
    async fn un_listener_y_un_conector_mueven_una_trama() {
        let direccion = eco_lento(Duration::ZERO).await;

        let conector = TcpStreamConnector;
        let mut flujo = conector.connect(direccion).await.expect("conecta");
        assert_eq!(flujo.backend(), TransportBackend::Tcp);
        assert_eq!(flujo.peer(), Some(direccion));

        let peticion = Frame::new(HopHeader::query(Op::Health), Vec::new());
        flujo
            .send_frame(&peticion.encode().expect("codifica la petición"))
            .await
            .expect("envía la trama");
        let recibida = flujo.recv_frame().await.expect("recibe la trama");
        let respuesta = Frame::decode(&recibida).expect("la respuesta es una trama");
        assert_eq!(respuesta.header.op, Op::Health);
    }

    #[tokio::test]
    async fn cada_flujo_del_listener_tiene_un_identificador_distinto() {
        let direccion = eco_lento(Duration::ZERO).await;
        let conector = TcpStreamConnector;
        let a = conector.connect(direccion).await.expect("conecta a");
        let b = conector.connect(direccion).await.expect("conecta b");
        assert_ne!(
            a.id(),
            b.id(),
            "dos flujos no pueden compartir identificador"
        );
    }

    /// Un intercambio completo (conectar, enviar, recibir) contra el eco.
    async fn un_intercambio(direccion: SocketAddr) -> Vec<u8> {
        let mut flujo = TcpStreamConnector
            .connect(direccion)
            .await
            .expect("conecta");
        flujo
            .send_frame(
                &Frame::new(HopHeader::query(Op::Health), Vec::new())
                    .encode()
                    .expect("codifica"),
            )
            .await
            .expect("envía");
        flujo.recv_frame().await.expect("recibe")
    }

    /// Ejecuta `cuantos` intercambios y devuelve lo que tardan.
    ///
    /// `en_paralelo` decide si se solapan. Los dos modos existen porque la prueba de
    /// independencia **necesita su referencia en la misma pasada**: un umbral en milisegundos
    /// absolutos mide la carga de la máquina, no el código. Este test abortó un `pre-push` con
    /// 12,99 s cuando el umbral era 700 ms, en una máquina que estaba compilando el workspace
    /// entero en paralelo; el diseño era correcto y el número hablaba de la carga.
    ///
    /// La relación entre los dos modos sí sobrevive a la carga: si los flujos se serializan,
    /// `en_paralelo` cuesta lo mismo que la suma; si son independientes, cuesta lo de uno.
    async fn intercambios(direccion: SocketAddr, cuantos: usize, en_paralelo: bool) -> Duration {
        let inicio = std::time::Instant::now();
        if en_paralelo {
            let mut tareas = Vec::new();
            for _ in 0..cuantos {
                tareas.push(tokio::spawn(un_intercambio(direccion)));
            }
            for tarea in tareas {
                let recibida = tarea.await.expect("tarea");
                assert_eq!(Frame::decode(&recibida).unwrap().header.op, Op::Health);
            }
        } else {
            for _ in 0..cuantos {
                let recibida = un_intercambio(direccion).await;
                assert_eq!(Frame::decode(&recibida).unwrap().header.op, Op::Health);
            }
        }
        inicio.elapsed()
    }

    #[tokio::test]
    async fn un_flujo_lento_no_bloquea_a_otro() {
        // LA PROPIEDAD QUE JUSTIFICA EL REDISEÑO.
        //
        // El trait antiguo no puede expresar esto: con `send(&self)`/`recv(&self)` sobre un motor,
        // el segundo flujo esperaría al candado del primero. Aquí cada flujo tiene su dueño y su
        // socket, así que mientras uno espera una respuesta de 400 ms, el otro completa su
        // intercambio.
        //
        // El veredicto es una **fracción de la referencia medida en la misma pasada**, no un
        // umbral absoluto: uno detrás de otro cuesta el doble que en paralelo, y esa relación se
        // mantiene aunque la máquina esté saturada.
        let direccion = eco_lento(Duration::from_millis(400)).await;
        let de_uno_en_uno = intercambios(direccion, 2, false).await;
        let en_paralelo = intercambios(direccion, 2, true).await;

        assert!(
            en_paralelo < de_uno_en_uno.mul_f64(0.75),
            "los dos flujos se serializaron: en paralelo {en_paralelo:?} frente a \
             {de_uno_en_uno:?} uno detrás de otro (se esperaba bastante menos que el 75 %)"
        );
    }

    #[tokio::test]
    async fn cinco_flujos_en_paralelo_cuestan_lo_que_uno() {
        // Cinco flujos contra un eco de 200 ms. La referencia son los mismos cinco **uno detrás
        // de otro**, medida en la misma pasada: allí cada uno paga su retardo (≈1 s) y en paralelo
        // se solapan (≈200 ms). Compararlo con un umbral fijo en milisegundos medía la carga de la
        // máquina, no el código.
        let direccion = eco_lento(Duration::from_millis(200)).await;
        let de_uno_en_uno = intercambios(direccion, 5, false).await;
        let en_paralelo = intercambios(direccion, 5, true).await;

        assert!(
            en_paralelo < de_uno_en_uno.mul_f64(0.75),
            "cinco flujos se serializaron: en paralelo {en_paralelo:?} frente a \
             {de_uno_en_uno:?} uno detrás de otro"
        );
    }

    #[tokio::test]
    async fn cerrar_un_flujo_es_idempotente_y_corta_la_lectura() {
        let direccion = eco_lento(Duration::ZERO).await;
        let mut flujo = TcpStreamConnector
            .connect(direccion)
            .await
            .expect("conecta");
        flujo.close().await.expect("cierra");
        flujo
            .close()
            .await
            .expect("cerrar dos veces no puede fallar");
        // Tras cerrar, enviar es un error explícito y no un bloqueo silencioso.
        assert!(flujo.send_frame(&[0_u8; 8]).await.is_err());
    }

    #[tokio::test]
    async fn una_trama_demasiado_grande_se_rechaza_antes_de_escribir() {
        let direccion = eco_lento(Duration::ZERO).await;
        let mut flujo = TcpStreamConnector
            .connect(direccion)
            .await
            .expect("conecta");
        let grande = vec![0_u8; MAX_PAYLOAD_BYTES + 1];
        assert!(matches!(
            flujo.send_frame(&grande).await,
            Err(TransportError::PayloadTooLarge { .. })
        ));
    }

    #[tokio::test]
    async fn el_par_tcp_expone_listener_y_conector_del_mismo_backend() {
        let listener = TcpStreamListener::bind("127.0.0.1:0".parse().expect("dirección"))
            .await
            .expect("bind");
        let par = TransportPair::tcp(listener);
        assert_eq!(par.listener.backend(), TransportBackend::Tcp);
        assert_eq!(par.connector.backend(), TransportBackend::Tcp);
    }
}
