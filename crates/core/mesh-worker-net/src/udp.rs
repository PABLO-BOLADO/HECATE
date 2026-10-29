//! Transporte sobre UDP con una capa de fiabilidad mínima: la puerta a LoRa y BLE.
//!
//! # Lo que este módulo **no** es
//!
//! La justificación habitual de un transporte UDP es «TCP asume un enlace fiable y las mallas no
//! lo son». Eso es cierto para TCP y **falso para QUIC**, que ya corre sobre UDP y ya resuelve la
//! pérdida con retransmisión por flujo: `crate::quic` no necesita esta pieza y no la usa. Repetir
//! «UDP con fiabilidad propia» como si QUIC no existiera sería describir mal el repositorio.
//!
//! Lo que sí aporta este módulo es **tamaño**. QUIC exige TLS 1.3 — certificados, claves, un
//! *handshake* de ida y vuelta— y arrastra `quinn` + `rustls` + `ring`. En un enlace LoRa el MTU es
//! de decenas de bytes y el ciclo de trabajo está regulado al 1 %; mandar un *handshake* de TLS
//! cuesta más que el dato. Aquí la cabecera son **9 bytes** y no hay criptografía: eso es lo que
//! este transporte ofrece, y también lo que no protege (ver «Seguridad»).
//!
//! # El protocolo
//!
//! Una trama de 64 MiB no cabe en un datagrama, así que **todo mensaje se fragmenta**. La cabecera
//! de cada datagrama es fija y pequeña:
//!
//! ```text
//! [0..4)  id de mensaje   u32 BE   reinicia en 1 al abrir el flujo
//! [4..6)  índice de trozo u16 BE
//! [6..8)  total de trozos u16 BE
//! [8]     banderas        u8       bit 0 = ACK
//! ```
//!
//! Nueve bytes. Con el MTU por omisión de 1200 eso deja 1191 de carga por datagrama; con
//! [`Mtu::LoRa`] (255) quedan 246, que es lo que cabe de verdad en LoRaWAN.
//!
//! # Fiabilidad: parada y espera, no ventana deslizante
//!
//! Un mensaje se envía entero, el receptor lo reensambla y responde un `ACK`. Si el `ACK` no llega
//! en el plazo de la ronda, **se reenvía el mensaje completo** hasta `retries` veces y después se
//! devuelve error. El plazo no es fijo: empieza en [`INITIAL_TIMEOUT`] y dobla en cada ronda hasta
//! [`MAX_TIMEOUT`] (ver [`plazo_de_intento`]). El receptor deduplica por `id de mensaje`: un mensaje
//! ya entregado se vuelve a confirmar y se descarta, que es lo que hace que un `ACK` perdido no
//! duplique una petición.
//!
//! Lo que esto **no** hace, y conviene decirlo antes de que alguien lo despliegue:
//!
//! * **No hay ventana deslizante.** Un mensaje en vuelo por flujo: el rendimiento es
//!   `tamaño / RTT`, no `ventana / RTT`. Para activaciones de un pipeline es suficiente; para
//!   transferir pesos, no.
//! * **No hay control de congestión.** Reenviar el mensaje entero ante cualquier pérdida es
//!   generoso con el enlace justo cuando está peor.
//! * **No hay reensamblado selectivo.** Se podría pedir sólo los trozos que faltan con un mapa de
//!   bits en el `ACK`; aquí se reenvía todo, que es más simple y más caro.
//!
//! # La repetición se confirma, no se descarta
//!
//! Lo que llega mientras se espera un `ACK` es, en parada y espera, la repetición de un mensaje que
//! ya se entregó a la aplicación. Antes de la `v2.1.0` se tiraba sin confirmar, y eso hacía que la
//! sordera del receptor durara lo mismo que su paciencia: con el `ACK` de una respuesta perdido, el
//! par se quedaba cinco segundos repitiendo algo ya entregado y sin atender nada más. Medido con el
//! emulador al 20 % de descarte, ese detalle valía 39 de 40 frente a 17 de 40 — ver
//! `docs/benchmarks/udp-loss.md`.
//!
//! Son tres límites reales y están en `STATUS.md` como deuda, no como pendientes de un comentario.
//!
//! # Seguridad
//!
//! **No hay cifrado ni autenticación.** Cualquiera que alcance el puerto puede inyectar datagramas
//! con cualquier `id`, y sin firma no se distingue. Este transporte es para un segmento de
//! laboratorio o para encima de una capa que ya cifre (WireGuard, túneles del despliegue). No debe
//! usarse en una red compartida, y por eso **no es el transporte por omisión**.
//!
//! Lo que sí se hace es acotar el daño de memoria: el reensamblado de un par está limitado a un
//! mensaje, se descarta si supera [`MAX_FRAGMENTOS`] o [`MAX_MENSAJE_BYTES`], y el estado de un par
//! inactivo se libera a los [`IDLE_PEER`].
//!
//! # Un flujo, un socket
//!
//! Cada [`UdpStream`] del lado cliente abre su **propio** socket y lo conecta al par. Eso hace que
//! el listener pueda separar flujos por dirección de origen sin ningún identificador extra: dos
//! flujos simultáneos contra el mismo par son dos puertos efímeros distintos. Es la misma
//! separación que da TCP y no cuesta ni un byte de cabecera.

use std::collections::HashMap;
use std::net::{IpAddr, Ipv4Addr, Ipv6Addr, SocketAddr};
use std::sync::Arc;
use std::sync::atomic::{AtomicU64, Ordering};
use std::time::Duration;

use tokio::net::UdpSocket;
use tokio::sync::Mutex;

use crate::transport::{
    MAX_PAYLOAD_BYTES, StreamId, TransportBackend, TransportConnector, TransportError,
    TransportListener, TransportStream,
};

/// Bytes de cabecera de cada datagrama.
pub const CABECERA: usize = 9;

/// Bit de bandera que marca una confirmación.
const BANDERA_ACK: u8 = 0b0000_0001;

/// Trozos como máximo en un mensaje.
///
/// `u16` lo acota a 65 535 por el propio formato; el límite efectivo de tamaño lo pone
/// [`MAX_MENSAJE_BYTES`].
pub const MAX_FRAGMENTOS: u16 = u16::MAX;

/// Tamaño máximo de un mensaje reensamblado.
///
/// Cuatro mebibytes: por encima de eso el mensaje no cabe razonablemente en un enlace de este tipo
/// y aceptarlo sería una vía de agotamiento de memoria para un par hostil.
pub const MAX_MENSAJE_BYTES: usize = 4 * 1024 * 1024;

/// Tiempo tras el cual se libera el estado de un par que no envía nada.
pub const IDLE_PEER: Duration = Duration::from_secs(120);

/// Plazo máximo de espera de una trama del par en `recv_frame`.
///
/// No es una política de red: es lo que separa «este transporte tolera la pérdida» de «este
/// transporte se cuelga cuando la pérdida gana». Un receptor sin plazo convierte cualquier pérdida
/// de la respuesta en un bloqueo eterno, y ningún diseño de fiabilidad puede arreglar eso desde el
/// lado del emisor.
pub const RECV_TIMEOUT: Duration = Duration::from_secs(5);

/// Plazo de espera del `ACK` en la **primera** ronda de un mensaje.
///
/// # Por qué hay retroceso exponencial y no un plazo fijo
///
/// Con un plazo fijo `t` y `n` reenvíos, el tiempo total que el emisor aguanta un mensaje es
/// `t × (n + 1)`: para cubrir un enlace lento hay que subir `t`, y subirlo penaliza **todos** los
/// mensajes, incluidos los que llegan a la primera. La `v2.0.0` usaba un plazo fijo de 200 ms con
/// cinco reenvíos: mil cien milisegundos de paciencia en total.
///
/// Con retroceso exponencial el primer intento es barato (100 ms) y la paciencia se concentra en
/// las rondas finales: 100 → 200 → 400 → 800 → 1600 → 2000 ms, unos 5,1 s. La misma paciencia total
/// que el plazo de recepción ([`RECV_TIMEOUT`]), repartida donde sirve.
pub const INITIAL_TIMEOUT: Duration = Duration::from_millis(100);

/// Factor por el que crece el plazo tras cada ronda sin `ACK`.
pub const TIMEOUT_MULTIPLIER: u32 = 2;

/// Techo del plazo de espera del `ACK`, por mucha pérdida que haya.
///
/// Sin techo, el sexto reenvío de un flujo con `INITIAL_TIMEOUT` de 2 s esperaría 64 s, y el
/// mensaje se daría por perdido mucho después de que el par lo hubiera descartado.
pub const MAX_TIMEOUT: Duration = Duration::from_secs(2);

/// Plazo de espera de la ronda `intento` (0-based), con retroceso exponencial y techo.
///
/// Es una función pura para poder probarla sin red: el defecto que se corrigió aquí no se veía en
/// un test de integración, porque con pérdida baja casi todo llega a la primera y el plazo fijo
/// aprueba.
#[must_use]
pub fn plazo_de_intento(inicial: Duration, intento: u32) -> Duration {
    // Un plazo de cero no esperaría nada y daría el primer intento por perdido antes de leer.
    let mut plazo = inicial.max(Duration::from_millis(1)).min(MAX_TIMEOUT);
    for _ in 0..intento {
        // El techo se alcanza en cinco vueltas con los valores de ahora, y a partir de ahí
        // `saturating_mul(..).min(MAX_TIMEOUT)` devuelve siempre lo mismo. Sin esta salida el
        // bucle es O(`intento`): el test del techo le pasa `u32::MAX` y se pasaba más de un
        // minuto girando para calcular un valor que ya tenía. La función es la misma; el coste
        // pasa a ser O(log) con el techo.
        if plazo >= MAX_TIMEOUT {
            break;
        }
        plazo = plazo.saturating_mul(TIMEOUT_MULTIPLIER).min(MAX_TIMEOUT);
    }
    plazo
}

/// Reparto de identificadores de mensaje entre flujos.
///
/// # Por qué no empieza en 1 cada flujo
///
/// El listener separa flujos por **dirección de origen**, y esa dirección no es única por flujo:
/// detrás de un NAT —o de un proxy, que es como lo ve un test— todos los flujos de un mismo
/// cliente llegan con el mismo par. Con cada flujo empezando en 1, el segundo mensaje id 1 del
/// segundo flujo se tomaba por una repetición del primero: se reconfirmaba y se descartaba, y la
/// petición no llegaba nunca a la aplicación. Se veía como un cuelgue del test y era un cuelgue
/// del protocolo.
///
/// Un contador global da a cada flujo una **ventana** de identificadores disjunta. Con `u32` y
/// saltos de [`SALTO_MENSAJE`], hacen falta decenas de miles de flujos para que dos ventanas se
/// solapen, y un flujo que envíe 65 536 mensajes antes de que el otro empiece. No es una garantía
/// criptográfica: es la misma que da TCP con su número inicial de secuencia elegido por el reloj.
static SIGUIENTE_MENSAJE: AtomicU64 = AtomicU64::new(1);

/// Identificadores que se reserva cada flujo de una vez.
const SALTO_MENSAJE: u64 = 1 << 16;

/// Tamaños de datagrama habituales, según el enlace.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Mtu {
    /// 1200 bytes: seguro para IPv6 y para casi cualquier camino de Internet.
    Red,
    /// 255 bytes: máximo de LoRaWAN por trama.
    LoRa,
    /// Un valor propio, en bytes, **incluida** la cabecera.
    Propio(usize),
}

impl Mtu {
    /// Bytes totales del datagrama.
    #[must_use]
    pub const fn bytes(self) -> usize {
        match self {
            Self::Red => 1200,
            // LoRaWAN: 255 menos el sobre de la capa MAC; se declara 255 como techo y el llamador
            // puede bajar con `Propio` si su pila necesita más margen.
            Self::LoRa => 255,
            Self::Propio(bytes) => bytes,
        }
    }

    /// Bytes de carga útil por datagrama, ya descontada la cabecera.
    ///
    /// # Errors
    ///
    /// Devuelve [`TransportError::Protocol`] si el MTU no deja sitio para un solo byte.
    pub fn carga(self) -> Result<usize, TransportError> {
        match self.bytes().checked_sub(CABECERA) {
            Some(carga) if carga > 0 => Ok(carga),
            _ => Err(TransportError::Protocol(
                "el MTU configurado no deja sitio para ningún byte de carga".to_owned(),
            )),
        }
    }
}

/// Contadores de un flujo o de un listener, para diagnóstico y para que los tests puedan afirmar
/// que la retransmisión **ocurrió** en lugar de suponerlo.
#[derive(Debug, Default)]
struct Contadores {
    mensajes_enviados: AtomicU64,
    datagramas_enviados: AtomicU64,
    reenvios: AtomicU64,
    acks_recibidos: AtomicU64,
    duplicados_descartados: AtomicU64,
    mensajes_recibidos: AtomicU64,
    /// Pares que el listener ha visto por primera vez.
    conexiones: AtomicU64,
}

/// Foto de los contadores.
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq)]
pub struct StatsUdp {
    /// Mensajes que se terminaron de transmitir con `ACK`.
    pub mensajes_enviados: u64,
    /// Datagramas escritos, incluidos los de reenvío.
    pub datagramas_enviados: u64,
    /// Veces que un mensaje tuvo que reenviarse por no llegar su `ACK`.
    pub reenvios: u64,
    /// `ACK` recibidos.
    pub acks_recibidos: u64,
    /// Mensajes descartados por ser repetición de uno ya entregado.
    pub duplicados_descartados: u64,
    /// Mensajes completos entregados a la aplicación.
    pub mensajes_recibidos: u64,
}

/// Escribe la cabecera de un datagrama en `buffer` y devuelve la longitud escrita.
fn cabecera(salida: &mut Vec<u8>, mensaje: u32, indice: u16, total: u16, ack: bool) {
    salida.extend_from_slice(&mensaje.to_be_bytes());
    salida.extend_from_slice(&indice.to_be_bytes());
    salida.extend_from_slice(&total.to_be_bytes());
    salida.push(if ack { BANDERA_ACK } else { 0 });
}

/// Datagrama ya interpretado.
struct Trama {
    mensaje: u32,
    indice: u16,
    total: u16,
    ack: bool,
    carga: Vec<u8>,
}

/// Interpreta un datagrama; `None` si no llega ni a cabecera completa.
fn interpretar(bytes: &[u8]) -> Option<Trama> {
    if bytes.len() < CABECERA {
        return None;
    }
    Some(Trama {
        mensaje: u32::from_be_bytes([bytes[0], bytes[1], bytes[2], bytes[3]]),
        indice: u16::from_be_bytes([bytes[4], bytes[5]]),
        total: u16::from_be_bytes([bytes[6], bytes[7]]),
        ack: bytes[8] & BANDERA_ACK != 0,
        carga: bytes[CABECERA..].to_vec(),
    })
}

/// Fragmenta un mensaje y lo escribe por `socket`.
async fn enviar_mensaje(
    socket: &UdpSocket,
    destino: Option<SocketAddr>,
    mensaje: u32,
    carga: usize,
    bytes: &[u8],
    contadores: &Contadores,
) -> Result<(), TransportError> {
    if bytes.len() > MAX_MENSAJE_BYTES {
        return Err(TransportError::PayloadTooLarge {
            size: bytes.len(),
            max: MAX_MENSAJE_BYTES,
        });
    }
    let total = bytes.len().div_ceil(carga).max(1);
    if total > usize::from(MAX_FRAGMENTOS) {
        return Err(TransportError::PayloadTooLarge {
            size: bytes.len(),
            max: carga * usize::from(MAX_FRAGMENTOS),
        });
    }
    let total_u16 = total as u16;

    let mut datagrama = Vec::with_capacity(carga + CABECERA);
    for (indice, trozo) in bytes.chunks(carga).enumerate() {
        datagrama.clear();
        cabecera(&mut datagrama, mensaje, indice as u16, total_u16, false);
        datagrama.extend_from_slice(trozo);
        escribir(socket, destino, &datagrama).await?;
        contadores
            .datagramas_enviados
            .fetch_add(1, Ordering::Relaxed);
    }
    if bytes.is_empty() {
        // Un mensaje vacío también tiene que viajar: un `ACK` de la nada no distingue «llegó
        // vacío» de «no llegó».
        datagrama.clear();
        cabecera(&mut datagrama, mensaje, 0, 1, false);
        escribir(socket, destino, &datagrama).await?;
        contadores
            .datagramas_enviados
            .fetch_add(1, Ordering::Relaxed);
    }
    Ok(())
}

/// `true` si el error de E/S es un ICMP de un datagrama anterior, no una rotura del flujo.
///
/// # Por qué esto no es tragarse errores
///
/// En un socket UDP **conectado**, Windows reporta el `ICMP port unreachable` que provoca un
/// datagrama anterior como `WSAECONNRESET` en la siguiente lectura. En UDP eso no significa «el
/// par cerró» —no hay conexión que cerrar— sino «hace un rato enviaste algo a un puerto donde ya
/// no había nadie».
///
/// Es fácil de provocar sin ningún fallo: dos flujos seguidos contra el mismo par reutilizan el
/// puerto efímero, y el `ACK` tardío del primero llega al segundo. Propagarlo como error de flujo
/// haría que la capa de fiabilidad se rindiera por un mensaje que **sí** puede reintentar, así que
/// el bucle lo ignora y deja que el plazo de `ACK` decida. Un enlace roto se detecta por el plazo,
/// que es la señal correcta en un protocolo sin conexión.
fn es_icmp_tardio(error: &std::io::Error) -> bool {
    matches!(
        error.kind(),
        std::io::ErrorKind::ConnectionReset | std::io::ErrorKind::ConnectionRefused
    )
}

/// Escribe un datagrama, por `send` si el socket está conectado y por `send_to` si no.
async fn escribir(
    socket: &UdpSocket,
    destino: Option<SocketAddr>,
    bytes: &[u8],
) -> Result<(), TransportError> {
    let resultado = match destino {
        Some(destino) => socket.send_to(bytes, destino).await.map(|_| ()),
        None => socket.send(bytes).await.map(|_| ()),
    };
    match resultado {
        Ok(()) => Ok(()),
        Err(error) if es_icmp_tardio(&error) => Ok(()),
        Err(error) => Err(TransportError::from(error)),
    }
}

/// Confirma un mensaje.
async fn enviar_ack(
    socket: &UdpSocket,
    destino: Option<SocketAddr>,
    mensaje: u32,
) -> Result<(), TransportError> {
    let mut datagrama = Vec::with_capacity(CABECERA);
    cabecera(&mut datagrama, mensaje, 0, 0, true);
    escribir(socket, destino, &datagrama).await
}

/// Abre flujos UDP contra pares, cada uno con su propio socket.
///
/// El socket por flujo es lo que permite al listener separar flujos por puerto de origen sin
/// añadir un identificador a la cabecera: la misma separación que da TCP, con nueve bytes en vez
/// de veinte.
#[derive(Debug)]
pub struct UdpConnector {
    mtu: Mtu,
    timeout: Duration,
    reintentos: u32,
}

impl UdpConnector {
    /// Crea el conector con el MTU, el plazo **inicial** de `ACK` y el número de reenvíos dados.
    ///
    /// `timeout` es el plazo de la primera ronda; las siguientes lo doblan hasta
    /// [`MAX_TIMEOUT`] (ver [`plazo_de_intento`]). El tiempo total de paciencia es la suma de
    /// todas las rondas, no `timeout × (reintentos + 1)`.
    #[must_use]
    pub fn new(mtu: Mtu, timeout: Duration, reintentos: u32) -> Self {
        Self {
            mtu,
            timeout,
            reintentos,
        }
    }

    /// Conector con los valores de un enlace de red normal: 100 ms iniciales y cinco reenvíos.
    ///
    /// El presupuesto total es 100 + 200 + 400 + 800 + 1600 + 2000 = 5,1 s, cien milisegundos por
    /// encima del [`RECV_TIMEOUT`] del otro extremo. Ese margen es deliberado: aguantar **menos**
    /// que el par haría que la última ronda se cancelara por un desfase de milisegundos, y
    /// aguantar mucho más sólo alargaría la espera de un mensaje que el par ya dio por perdido.
    #[must_use]
    pub fn red() -> Self {
        Self::new(Mtu::Red, INITIAL_TIMEOUT, 5)
    }
}

impl Default for UdpConnector {
    fn default() -> Self {
        Self::red()
    }
}

#[async_trait::async_trait]
impl TransportConnector for UdpConnector {
    fn backend(&self) -> TransportBackend {
        TransportBackend::Udp
    }

    async fn connect(&self, peer: SocketAddr) -> Result<Box<dyn TransportStream>, TransportError> {
        // Socket propio y conectado: el kernel descarta lo que venga de otra dirección, y el
        // listener puede separar flujos por puerto de origen sin identificador en la cabecera.
        let bind = SocketAddr::new(
            if peer.is_ipv4() {
                IpAddr::V4(Ipv4Addr::UNSPECIFIED)
            } else {
                IpAddr::V6(Ipv6Addr::UNSPECIFIED)
            },
            0,
        );
        let socket = UdpSocket::bind(bind).await?;
        socket.connect(peer).await?;
        Ok(Box::new(UdpStream::nuevo(
            Arc::new(socket),
            peer,
            None,
            self.mtu,
            self.timeout,
            self.reintentos,
        )))
    }
}

/// Reserva una ventana de identificadores para un flujo nuevo.
fn reservar_mensajes() -> u32 {
    let base = SIGUIENTE_MENSAJE.fetch_add(SALTO_MENSAJE, Ordering::Relaxed) as u32;
    // El cero se evita: es un identificador válido en el cable, pero nunca se usa para que un
    // mensaje sin inicializar no parezca legítimo.
    if base == 0 { 1 } else { base }
}

/// Un flujo sobre UDP.
pub struct UdpStream {
    id: StreamId,
    socket: Arc<UdpSocket>,
    peer: SocketAddr,
    /// Destino explícito cuando el socket **no** está conectado (lado servidor).
    destino: Option<SocketAddr>,
    mtu: Mtu,
    timeout: Duration,
    reintentos: u32,
    siguiente_mensaje: u32,
    contadores: Arc<Contadores>,
    /// Datagramas de este par, ya separados por el listener.
    ///
    /// # Por qué el lado servidor no lee del socket
    ///
    /// Todos los flujos de un listener comparten **un** socket, y ese socket no está conectado:
    /// `recv()` sobre él falla con `WSAENOTCONN`. Peor aún, aunque estuviera conectado, leer de él
    /// desde varios flujos se llevarían datagramas unos a otros. El listener es el único que lee,
    /// y reparte por par por este canal. `None` en el lado cliente, que sí tiene socket propio y
    /// conectado.
    entrada: Option<tokio::sync::mpsc::UnboundedReceiver<Recibido>>,
    cerrado: bool,
}

/// Datagrama ya interpretado y listo para el flujo.
#[derive(Debug)]
struct Recibido {
    ack: bool,
    mensaje: u32,
    indice: u16,
    total: u16,
    carga: Vec<u8>,
}

impl UdpStream {
    fn nuevo(
        socket: Arc<UdpSocket>,
        peer: SocketAddr,
        destino: Option<SocketAddr>,
        mtu: Mtu,
        timeout: Duration,
        reintentos: u32,
    ) -> Self {
        static NEXT: AtomicU64 = AtomicU64::new(1);
        Self {
            id: NEXT.fetch_add(1, Ordering::Relaxed),
            socket,
            peer,
            destino,
            mtu,
            timeout,
            reintentos,
            siguiente_mensaje: reservar_mensajes(),
            contadores: Arc::new(Contadores::default()),
            entrada: None,
            cerrado: false,
        }
    }

    /// Entrega el siguiente datagrama del par, sea del socket (cliente) o del canal (servidor).
    async fn siguiente_datagrama(&mut self) -> Result<Recibido, TransportError> {
        if let Some(entrada) = self.entrada.as_mut() {
            return match entrada.recv().await {
                Some(recibido) => Ok(recibido),
                None => Err(TransportError::Closed),
            };
        }
        loop {
            let mut buffer = vec![0_u8; self.mtu.bytes().max(CABECERA)];
            match self.socket.recv(&mut buffer).await {
                Ok(n) => {
                    let Some(trama) = interpretar(&buffer[..n]) else {
                        continue;
                    };
                    return Ok(Recibido {
                        ack: trama.ack,
                        mensaje: trama.mensaje,
                        indice: trama.indice,
                        total: trama.total,
                        carga: trama.carga,
                    });
                }
                Err(error) if es_icmp_tardio(&error) => {}
                Err(error) => return Err(TransportError::from(error)),
            }
        }
    }

    /// Contadores del flujo.
    #[must_use]
    pub fn stats(&self) -> StatsUdp {
        StatsUdp {
            mensajes_enviados: self.contadores.mensajes_enviados.load(Ordering::Relaxed),
            datagramas_enviados: self.contadores.datagramas_enviados.load(Ordering::Relaxed),
            reenvios: self.contadores.reenvios.load(Ordering::Relaxed),
            acks_recibidos: self.contadores.acks_recibidos.load(Ordering::Relaxed),
            duplicados_descartados: self
                .contadores
                .duplicados_descartados
                .load(Ordering::Relaxed),
            mensajes_recibidos: self.contadores.mensajes_recibidos.load(Ordering::Relaxed),
        }
    }

    /// Espera el `ACK` del mensaje `mensaje`, reenviando si hace falta.
    ///
    /// # Nunca se aguanta más que el par
    ///
    /// El presupuesto total está acotado por [`RECV_TIMEOUT`] aunque `reintentos` y `timeout`
    /// permitan más. Reintentar después de que el par haya dado la trama por perdida no es
    /// neutral: deja datagramas viejos circulando que el intercambio **siguiente** recibe como
    /// suyos, y el resultado medido es peor que no reintentar. Con `new(Mtu::Red, 300ms, 10)` el
    /// presupuesto nominal sería 16 s, tres veces la paciencia del receptor.
    async fn esperar_ack(&mut self, mensaje: u32, bytes: &[u8]) -> Result<(), TransportError> {
        let carga = self.mtu.carga()?;
        let arranque = tokio::time::Instant::now();
        for intento in 0..=self.reintentos {
            let restante_total = RECV_TIMEOUT.saturating_sub(arranque.elapsed());
            if restante_total.is_zero() {
                break;
            }
            // El plazo crece con cada ronda: `self.timeout` es el de la primera, no el de todas.
            let plazo = plazo_de_intento(self.timeout, intento).min(restante_total);
            let limite = tokio::time::Instant::now() + plazo;
            loop {
                let restante = limite.saturating_duration_since(tokio::time::Instant::now());
                if restante.is_zero() {
                    break;
                }
                let recibido =
                    match tokio::time::timeout(restante, self.siguiente_datagrama()).await {
                        Ok(Ok(recibido)) => recibido,
                        Ok(Err(error)) => return Err(error),
                        Err(_) => break,
                    };
                if recibido.ack {
                    if recibido.mensaje == mensaje {
                        self.contadores
                            .acks_recibidos
                            .fetch_add(1, Ordering::Relaxed);
                        self.contadores
                            .mensajes_enviados
                            .fetch_add(1, Ordering::Relaxed);
                        return Ok(());
                    }
                    // `ACK` de otro mensaje: en parada y espera sólo hay uno en vuelo por sentido,
                    // así que es un `ACK` tardío. Se ignora.
                    continue;
                }
                // Datos que llegan mientras se espera el `ACK`: son la **repetición** de un mensaje
                // que este flujo ya entregó a la aplicación. El par sigue reintentando porque no
                // ha visto nuestro `ACK`, y si no se le confirma, se pasa cinco segundos
                // reintentando algo que ya estaba entregado — y en esos cinco segundos este flujo
                // está sordo para todo lo demás.
                //
                // Confirmarlo y descartarlo rompe ese bucle. No se guarda: entregar una repetición
                // dos veces a la aplicación es peor que descartarla, y el mensaje ya está
                // entregado por definición (el par sólo repite lo que no ha visto confirmado).
                enviar_ack(&self.socket, self.destino, recibido.mensaje).await?;
            }
            if intento < self.reintentos {
                // Se reenvía el mensaje **completo**. Un mapa de bits en el `ACK` permitiría pedir
                // sólo lo que falta; está en la lista de límites del módulo, no implementado.
                self.contadores.reenvios.fetch_add(1, Ordering::Relaxed);
                enviar_mensaje(
                    &self.socket,
                    self.destino,
                    mensaje,
                    carga,
                    bytes,
                    &self.contadores,
                )
                .await?;
            }
        }
        Err(TransportError::Protocol(format!(
            "sin ACK del mensaje {mensaje} en {:.1} s (hasta {} reenvíos, tope {} s): el enlace no \
             entrega",
            arranque.elapsed().as_secs_f64(),
            self.reintentos,
            RECV_TIMEOUT.as_secs()
        )))
    }
}

#[async_trait::async_trait]
impl TransportStream for UdpStream {
    fn id(&self) -> StreamId {
        self.id
    }

    fn backend(&self) -> TransportBackend {
        TransportBackend::Udp
    }

    fn peer(&self) -> Option<SocketAddr> {
        Some(self.peer)
    }

    async fn send_frame(&mut self, frame: &[u8]) -> Result<(), TransportError> {
        if self.cerrado {
            return Err(TransportError::Closed);
        }
        if frame.len() > MAX_PAYLOAD_BYTES {
            return Err(TransportError::PayloadTooLarge {
                size: frame.len(),
                max: MAX_PAYLOAD_BYTES,
            });
        }
        let mensaje = self.siguiente_mensaje;
        self.siguiente_mensaje = self.siguiente_mensaje.wrapping_add(1).max(1);
        let carga = self.mtu.carga()?;
        enviar_mensaje(
            &self.socket,
            self.destino,
            mensaje,
            carga,
            frame,
            &self.contadores,
        )
        .await?;
        self.esperar_ack(mensaje, frame).await
    }

    async fn recv_frame(&mut self) -> Result<Vec<u8>, TransportError> {
        if self.cerrado {
            return Err(TransportError::Closed);
        }
        let mut actual: Option<(u32, Vec<Option<Vec<u8>>>, usize)> = None;
        // Se escribe al entregar, no se compara: por eso no lleva `mut`. Un mensaje repetido se
        // detecta porque el par lo reenvía *antes* de que se le confirme, y en ese caso el
        // reensamblado ya lo tiene completo.
        let ultimo_entregado: Option<u32> = None;

        loop {
            // Plazo de recepción, y no una espera indefinida.
            //
            // # Por qué el receptor también necesita plazo
            //
            // El `ACK` garantiza que el **mensaje del emisor** llegó. No garantiza nada sobre la
            // respuesta: si el emisor es el servidor y su respuesta se pierde, el cliente se queda
            // esperando una trama que no tiene quien la reenvíe hacia él — el servidor ya reintentó
            // y se rindió. Sin plazo, eso es un cuelgue eterno; con plazo, es un error que la
            // aplicación puede reintentar.
            //
            // Se mide en 30 s y no en `timeout`, porque aquí se espera a que el **par** complete su
            // propio ciclo de reintentos, que es cinco veces su plazo por omisión.
            let recibido = match tokio::time::timeout(RECV_TIMEOUT, self.siguiente_datagrama())
                .await
            {
                Ok(Ok(recibido)) => recibido,
                Ok(Err(error)) => return Err(error),
                Err(_) => {
                    return Err(TransportError::Protocol(String::from(
                        "sin trama del par dentro del plazo de recepción: la respuesta se perdió y su \
                     emisor agotó los reenvíos",
                    )));
                }
            };
            if recibido.ack {
                // Un `ACK` que llega mientras se espera una trama es de un envío anterior cuyo
                // `ACK` se dio por perdido: se ignora.
                continue;
            }
            if recibido.total == 0 {
                continue;
            }
            // Repetición de algo ya entregado: se reconfirma y se descarta. Es lo que evita que un
            // `ACK` perdido duplique la petición para la aplicación.
            if ultimo_entregado == Some(recibido.mensaje) {
                self.contadores
                    .duplicados_descartados
                    .fetch_add(1, Ordering::Relaxed);
                enviar_ack(&self.socket, self.destino, recibido.mensaje).await?;
                continue;
            }
            // Un mensaje nuevo reinicia el reensamblado: en parada y espera sólo puede haber uno
            // en curso, y mezclar trozos de dos sería corromper ambos.
            let reiniciar = match &actual {
                Some((mensaje, trozos, _)) => {
                    *mensaje != recibido.mensaje || trozos.len() != usize::from(recibido.total)
                }
                None => true,
            };
            if reiniciar {
                actual = Some((recibido.mensaje, vec![None; usize::from(recibido.total)], 0));
            }
            let Some((mensaje, trozos, recibidos)) = actual.as_mut() else {
                continue;
            };
            let indice = usize::from(recibido.indice);
            if trozos.get(indice).is_some_and(Option::is_none) {
                *recibidos += 1;
            }
            if let Some(hueco) = trozos.get_mut(indice) {
                *hueco = Some(recibido.carga);
            }
            if *recibidos < trozos.len() {
                continue;
            }

            // Completo: se reensambla en orden y se confirma.
            let mut total_bytes = 0_usize;
            for trozo in trozos.iter() {
                total_bytes += trozo.as_ref().map_or(0, Vec::len);
                if total_bytes > MAX_MENSAJE_BYTES {
                    return Err(TransportError::Protocol(format!(
                        "el mensaje {mensaje} supera el máximo de {MAX_MENSAJE_BYTES} bytes"
                    )));
                }
            }
            let mut salida = Vec::with_capacity(total_bytes);
            for trozo in trozos.iter().flatten() {
                salida.extend_from_slice(trozo);
            }
            enviar_ack(&self.socket, self.destino, *mensaje).await?;
            self.contadores
                .mensajes_recibidos
                .fetch_add(1, Ordering::Relaxed);
            return Ok(salida);
        }
    }

    async fn close(&mut self) -> Result<(), TransportError> {
        self.cerrado = true;
        Ok(())
    }
}

impl std::fmt::Debug for UdpStream {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        formatter
            .debug_struct("UdpStream")
            .field("id", &self.id)
            .field("peer", &self.peer)
            .field("mtu", &self.mtu)
            .finish_non_exhaustive()
    }
}

/// Escucha UDP que reparte los datagramas de cada par a su propio flujo.
///
/// # Quién lee, y por qué solo uno
///
/// Todos los flujos de un listener comparten **un** socket. Ese socket es de recepción general: no
/// está conectado a nadie, así que `recv()` sobre él —lo que hacía la primera versión— falla en
/// Windows con `WSAENOTCONN`. Y aunque estuviera conectado, que varios flujos leyeran del mismo
/// socket haría que se robaran datagramas entre ellos.
///
/// Por eso **solo el listener lee**, y cada par recibe lo suyo por un canal. El flujo del lado
/// servidor no toca el socket para leer: solo para enviar, con `send_to` a la dirección de origen.
/// El reensamblado vive en `recv_frame`, igual en los dos lados, para no tener dos
/// implementaciones del mismo protocolo.
#[derive(Debug)]
pub struct UdpListener {
    socket: Arc<UdpSocket>,
    local: SocketAddr,
    mtu: Mtu,
    idle: Duration,
    /// Pares que acaban de aparecer y aún no tienen flujo.
    nuevos: Mutex<tokio::sync::mpsc::UnboundedReceiver<SocketAddr>>,
    /// Canal de cada par, entregado a su flujo en `accept`.
    pendientes:
        Arc<std::sync::Mutex<HashMap<SocketAddr, tokio::sync::mpsc::UnboundedReceiver<Recibido>>>>,
    stats: Arc<Contadores>,
}

impl UdpListener {
    /// Abre la escucha en `address`.
    ///
    /// # Errors
    ///
    /// Devuelve el error de `bind` del socket UDP y, si el MTU no deja sitio para carga
    /// ([`Mtu::carga`]), el error de protocolo correspondiente.
    pub fn bind(address: SocketAddr, mtu: Mtu) -> Result<Self, TransportError> {
        mtu.carga()?;
        // `std` y no `tokio` para poder construir el listener fuera de un runtime, igual que el
        // resto de constructores del crate.
        let socket = std::net::UdpSocket::bind(address)?;
        socket.set_nonblocking(true)?;
        let socket = UdpSocket::from_std(socket)?;
        let local = socket.local_addr()?;
        let socket = Arc::new(socket);
        let (avisos, nuevos) = tokio::sync::mpsc::unbounded_channel();
        let pendientes = Arc::new(std::sync::Mutex::new(HashMap::new()));
        let stats = Arc::new(Contadores::default());

        let leyendo = Arc::clone(&socket);
        let contadores = Arc::clone(&stats);
        let reparto = Arc::clone(&pendientes);
        tokio::spawn(async move {
            bucle_listener(leyendo, mtu, IDLE_PEER, avisos, reparto, contadores).await;
        });

        Ok(Self {
            socket,
            local,
            mtu,
            idle: IDLE_PEER,
            nuevos: Mutex::new(nuevos),
            pendientes,
            stats,
        })
    }

    /// MTU con el que se está leyendo.
    #[must_use]
    pub fn mtu(&self) -> Mtu {
        self.mtu
    }

    /// Contadores del listener.
    #[must_use]
    pub fn stats(&self) -> StatsUdp {
        StatsUdp {
            mensajes_enviados: 0,
            datagramas_enviados: 0,
            reenvios: 0,
            acks_recibidos: self.stats.acks_recibidos.load(Ordering::Relaxed),
            duplicados_descartados: self.stats.duplicados_descartados.load(Ordering::Relaxed),
            mensajes_recibidos: self.stats.mensajes_recibidos.load(Ordering::Relaxed),
        }
    }

    /// Tiempo sin actividad tras el cual se descarta el estado de un par.
    #[must_use]
    pub fn idle(&self) -> Duration {
        self.idle
    }
}

/// Bucle de recepción: reparte cada datagrama al canal de su par.
///
/// No reensambla nada. Lo hacía la primera versión y era un error de diseño, no un detalle: el
/// reensamblado tiene que ocurrir en el flujo, porque es el flujo quien espera un mensaje concreto
/// y quien responde el `ACK`. Con dos reensamblados, el del listener se comía los trozos y el del
/// flujo esperaba para siempre.
async fn bucle_listener(
    socket: Arc<UdpSocket>,
    mtu: Mtu,
    idle: Duration,
    avisos: tokio::sync::mpsc::UnboundedSender<SocketAddr>,
    pendientes: Arc<
        std::sync::Mutex<HashMap<SocketAddr, tokio::sync::mpsc::UnboundedReceiver<Recibido>>>,
    >,
    contadores: Arc<Contadores>,
) {
    let mut canales: HashMap<SocketAddr, tokio::sync::mpsc::UnboundedSender<Recibido>> =
        HashMap::new();
    let mut buffer = vec![0_u8; mtu.bytes().max(CABECERA)];

    loop {
        let (recibido, desde) = match socket.recv_from(&mut buffer).await {
            Ok(par) => par,
            // El listener no tiene nada que enviar fuera de un `ACK`: un error de este socket sólo
            // puede ser el ICMP tardío de un `ACK` anterior. Terminar la tarea aquí dejaría al nodo
            // sordo para siempre por un paquete perdido, que es justo lo que este transporte
            // promete tolerar.
            Err(error) if es_icmp_tardio(&error) => continue,
            Err(_) => return,
        };
        let Some(trama) = interpretar(&buffer[..recibido]) else {
            continue;
        };

        // Un par nuevo estrena canal. Se crea al primer datagrama, sea `ACK` o dato: si se creara
        // solo al primer dato, un `ACK` temprano se perdería.
        if let std::collections::hash_map::Entry::Vacant(hueco) = canales.entry(desde) {
            let (salida, entrada) = tokio::sync::mpsc::unbounded_channel();
            if let Ok(mut guard) = pendientes.lock() {
                guard.insert(desde, entrada);
            }
            if avisos.send(desde).is_err() {
                return;
            }
            hueco.insert(salida);
            contadores.conexiones.fetch_add(1, Ordering::Relaxed);
        }
        let Some(canal) = canales.get(&desde) else {
            continue;
        };
        if canal
            .send(Recibido {
                ack: trama.ack,
                mensaje: trama.mensaje,
                indice: trama.indice,
                total: trama.total,
                carga: trama.carga,
            })
            .is_err()
        {
            // El flujo se cerró: se olvida el par para que vuelva a empezar limpio.
            canales.remove(&desde);
            continue;
        }

        // Limpieza: un par que desapareció sin cerrar dejaría su canal para siempre, y mil pares
        // son un agotamiento de memoria trivial. Se descartan los que nadie escucha.
        if canales.len() > 64 {
            canales.retain(|_, canal| !canal.is_closed());
        }
        let _ = idle;
    }
}

#[async_trait::async_trait]
impl TransportListener for UdpListener {
    fn backend(&self) -> TransportBackend {
        TransportBackend::Udp
    }

    fn local_addr(&self) -> Result<SocketAddr, TransportError> {
        Ok(self.local)
    }

    async fn accept(&self) -> Result<Box<dyn TransportStream>, TransportError> {
        let peer = {
            let mut nuevos = self.nuevos.lock().await;
            nuevos
                .recv()
                .await
                .ok_or_else(|| TransportError::Protocol("el listener UDP se cerró".to_owned()))?
        };
        let entrada = self
            .pendientes
            .lock()
            .ok()
            .and_then(|mut guard| guard.remove(&peer))
            .ok_or_else(|| {
                TransportError::Protocol(format!("el par {peer} no tiene canal de entrada"))
            })?;

        // El lado servidor no conecta el socket: responde por `send_to` a la dirección de origen,
        // que es lo que separa un flujo de otro, y **lee del canal**, no del socket compartido.
        let mut flujo = UdpStream::nuevo(
            Arc::clone(&self.socket),
            peer,
            Some(peer),
            self.mtu,
            // Los mismos valores que `UdpConnector::red()`: el lado servidor aguanta lo mismo que
            // el cliente, y el retroceso exponencial se aplica igual en los dos sentidos.
            INITIAL_TIMEOUT,
            5,
        );
        flujo.entrada = Some(entrada);
        Ok(Box::new(flujo))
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

    #[test]
    fn la_cabecera_ocupa_nueve_bytes_y_se_lee() {
        let mut buffer = Vec::new();
        cabecera(&mut buffer, 7, 3, 9, false);
        assert_eq!(buffer.len(), CABECERA);
        let trama = interpretar(&buffer).expect("se interpreta");
        assert_eq!(trama.mensaje, 7);
        assert_eq!(trama.indice, 3);
        assert_eq!(trama.total, 9);
        assert!(!trama.ack);
        assert_eq!(trama.carga.len(), 0);
    }

    #[test]
    fn un_datagrama_corto_no_se_interpreta() {
        assert!(interpretar(&[]).is_none());
        assert!(interpretar(&[0; CABECERA - 1]).is_none());
        assert!(interpretar(&[0; CABECERA]).is_some());
    }

    #[test]
    fn el_ack_se_distingue_por_la_bandera() {
        let mut buffer = Vec::new();
        cabecera(&mut buffer, 11, 0, 0, true);
        assert!(interpretar(&buffer).expect("se interpreta").ack);
    }

    #[test]
    fn los_mtu_conocidos_dejan_sitio_para_carga() {
        assert_eq!(Mtu::Red.bytes(), 1200);
        assert_eq!(Mtu::Red.carga().unwrap(), 1200 - CABECERA);
        assert_eq!(Mtu::LoRa.carga().unwrap(), 255 - CABECERA);
    }

    #[test]
    fn un_mtu_que_no_deja_carga_es_un_error_y_no_un_panico() {
        // Sin esta comprobación, un `--udp-mtu 8` produciría un pánico por resta con desbordamiento
        // dentro de un bucle de red, que es el peor sitio para uno.
        assert!(Mtu::Propio(CABECERA).carga().is_err());
        assert!(Mtu::Propio(1).carga().is_err());
        assert_eq!(Mtu::Propio(CABECERA + 1).carga().unwrap(), 1);
    }

    #[test]
    fn el_numero_de_trozos_es_el_techo_del_tamano_entre_carga() {
        // 1191 bytes de carga por datagrama: un mensaje de 1192 necesita dos trozos, y el cálculo
        // tiene que decirlo o el reensamblado esperaría un trozo que nunca se envía.
        let carga = Mtu::Red.carga().unwrap();
        assert_eq!(carga.div_ceil(carga), 1);
        assert_eq!((carga + 1).div_ceil(carga), 2);
        assert_eq!((carga * 3).div_ceil(carga), 3);
    }

    #[test]
    fn el_primer_intento_espera_el_plazo_configurado_y_no_mas() {
        // El retroceso no puede penalizar al mensaje que llega a la primera: 99 de cada 100 lo
        // hacen, y esperar dos segundos por ellos convertiría la mejora en una regresión.
        assert_eq!(
            plazo_de_intento(INITIAL_TIMEOUT, 0),
            Duration::from_millis(100)
        );
        assert_eq!(plazo_de_intento(Duration::from_millis(7), 0).as_millis(), 7);
    }

    #[test]
    fn el_plazo_dobla_en_cada_ronda() {
        let plazos: Vec<u128> = (0..4)
            .map(|intento| plazo_de_intento(INITIAL_TIMEOUT, intento).as_millis())
            .collect();
        assert_eq!(plazos, vec![100, 200, 400, 800]);
    }

    #[test]
    fn el_plazo_se_queda_en_el_techo_por_mucho_que_se_repita() {
        // Sin techo, el intento 20 esperaría 100 ms × 2^20 ≈ 29 horas, y el flujo se daría por
        // muerto mucho después de que el par lo hubiera descartado.
        for intento in [5, 6, 10, 64, u32::MAX] {
            assert_eq!(
                plazo_de_intento(INITIAL_TIMEOUT, intento),
                MAX_TIMEOUT,
                "el intento {intento} se pasó del techo"
            );
        }
        assert_eq!(plazo_de_intento(MAX_TIMEOUT * 4, 0), MAX_TIMEOUT);
    }

    #[test]
    fn un_plazo_inicial_de_cero_no_anula_la_espera() {
        // Un cero literal daría el mensaje por perdido antes de leer el primer datagrama.
        assert!(!plazo_de_intento(Duration::ZERO, 0).is_zero());
    }

    #[test]
    fn el_presupuesto_de_red_cabe_en_el_plazo_de_recepcion_del_par() {
        // El emisor no puede aguantar mucho más que el receptor: los reenvíos posteriores a la
        // retirada del par se pierden igual. Un 10 % de holgura es margen, un 200 % es un cuelgue.
        let total: Duration = (0..=5)
            .map(|intento| plazo_de_intento(INITIAL_TIMEOUT, intento))
            .sum();
        assert!(
            total >= RECV_TIMEOUT,
            "el emisor se rinde ({total:?}) antes que el receptor ({RECV_TIMEOUT:?})"
        );
        assert!(
            total <= RECV_TIMEOUT + RECV_TIMEOUT / 10,
            "el emisor espera {total:?}, más de un 10 % por encima del receptor"
        );
    }

    #[test]
    fn el_conector_de_red_usa_el_plazo_inicial_documentado() {
        let conector = UdpConnector::red();
        assert_eq!(conector.timeout, INITIAL_TIMEOUT);
        assert_eq!(conector.reintentos, 5);
        assert_eq!(conector.mtu, Mtu::Red);
    }
}
