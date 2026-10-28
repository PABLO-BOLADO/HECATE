//! Emulador de enlace: retardo y pérdida sobre sockets reales, sin Docker.
//!
//! # Lo que este crate es
//!
//! Un proxy TCP. Acepta una conexión, conecta al destino real y bombea bytes en los dos sentidos
//! aplicando un [`NetemProfile`]: un retardo por tramo y una probabilidad de que un tramo se vea
//! afectado. Se usa para medir cómo se comporta HECATE cuando el enlace no es loopback, en
//! cualquier máquina y sin `tc`, `netem`, Docker ni privilegios.
//!
//! # Lo que este crate **no** es, y por qué importa decirlo primero
//!
//! El [ADR 0009](../../../docs/adr/0009-transport-decision.md) pide «una medición de red real entre
//! dos nodos con pérdida ≥ 0,1 % o jitter ≥ 5 ms». **Este crate no cumple esa condición** y no
//! pretende cumplirla. La razón es la misma que se documentó al construir el primer relay dentro de
//! un test: un proceso de usuario está **por encima** de TCP, y el descarte de paquetes ocurre
//! **por debajo**.
//!
//! * `netem` tira el paquete antes de que el receptor lo confirme. El emisor no recibe el ACK,
//!   retransmite, reduce la ventana de congestión. La aplicación no se entera: sólo nota latencia.
//! * Un proceso de usuario que tira bytes ya los ha confirmado. **Nadie retransmite.** El flujo se
//!   queda corto y la aplicación cuelga hasta su plazo.
//!
//! Por eso este crate ofrece dos modos y nombra cada uno por lo que hace de verdad:
//!
//! | Modo | Qué hace | Qué modela |
//! | --- | --- | --- |
//! | [`Perdida::Retardo`] (por omisión) | retiene el tramo un RTT y lo entrega | **la pérdida tal como la ve la aplicación** sobre TCP |
//! | [`Perdida::Descarte`] | tira el tramo | corrupción de bytes; **no** es pérdida de red |
//!
//! El modo que sirve para medir HECATE es `Retardo`: responde a la pregunta que el plano de control
//! necesita —¿sobrevive el protocolo de tramas a una cola con latencia, y cuánto empeora el p95?—
//! sin inventar una fragilidad que el sistema no tiene. `Descarte` existe porque es honesto poder
//! reproducir el fallo, y porque el test que demuestra lo contrario ya estaba escrito.
//!
//! # La granularidad es un `read`, no un paquete
//!
//! La probabilidad se aplica a cada bloque que devuelve `read()`, que puede ir de un byte a 64 KiB.
//! Con mensajes pequeños en el cable (una trama por escritura) el bloque coincide con la trama y la
//! tasa se parece a la de paquetes; con transferencias grandes, no. Es otra razón por la que las
//! cifras de aquí describen **el modelo**, y decirlo es parte del resultado.
//!
//! # Determinismo
//!
//! El generador es un `xorshift64` sembrado. Dos ejecuciones con la misma semilla y el mismo patrón
//! de tramas afectan a los mismos tramos: un test que mide latencia no debe ser además una lotería.

use std::net::SocketAddr;
use std::sync::Arc;
use std::sync::atomic::{AtomicU64, Ordering};
use std::time::Duration;

use tokio::io::{AsyncRead, AsyncReadExt, AsyncWrite, AsyncWriteExt};
use tokio::net::{TcpListener, TcpStream};

/// Tamaño del búfer de bombeo.
///
/// 64 KiB es el máximo que suele devolver un `read` sobre TCP sin trocear en exceso. También fija
/// la granularidad a la que se aplica la probabilidad, así que no conviene bajarlo sin querer.
pub const TAMANO_BUFE: usize = 64 * 1024;

/// Qué se hace con un tramo que resulta afectado por la pérdida.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
pub enum Perdida {
    /// El tramo se retiene un RTT extra y luego se entrega intacto.
    ///
    /// Es lo que la pérdida de paquetes **parece** desde encima de TCP: el núcleo retransmite y la
    /// aplicación sólo nota el tiempo. Ningún byte se pierde, así que el protocolo no se corrompe y
    /// lo que se mide es latencia de cola, no un flujo roto.
    #[default]
    Retardo,
    /// El tramo se tira.
    ///
    /// Modela **corrupción**, no pérdida de red: los dos núcleos ya confirmaron esos bytes, nadie
    /// los va a retransmitir y el flujo queda corto hasta que el plazo de la aplicación expire. Es
    /// útil para probar robustez frente a un cable malo, y es el modo equivocado para simular
    /// `netem`.
    Descarte,
}

/// Parámetros del enlace emulado.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct NetemProfile {
    /// Retardo aplicado a **cada sentido** y a cada tramo.
    ///
    /// Va por sentido, así que un ida y vuelta paga el doble. Se elige así porque es lo que hace
    /// `tc qdisc netem delay`, que también es unidireccional.
    pub retardo: Duration,
    /// Partes por millón de tramos afectados, de 0 a 1 000 000.
    ///
    /// 1 000 ppm es el 0,1 % que pide el ADR 0009. Un valor por encima de 1 000 000 se recorta: una
    /// probabilidad mayor que uno no significa nada y aceptarla en silencio escondería un error de
    /// configuración.
    pub perdida_ppm: u32,
    /// Qué se hace con un tramo afectado.
    pub modo: Perdida,
    /// Semilla del generador. Misma semilla, mismos tramos afectados.
    pub semilla: u64,
}

impl Default for NetemProfile {
    fn default() -> Self {
        Self::SANO
    }
}

impl NetemProfile {
    /// Enlace sano: sin retardo y sin pérdida. El control del experimento.
    pub const SANO: Self = Self {
        retardo: Duration::ZERO,
        perdida_ppm: 0,
        modo: Perdida::Retardo,
        semilla: 1,
    };

    /// Umbrales exactos del ADR 0009: 5 ms de retardo y 0,1 % de pérdida.
    ///
    /// Se nombran para que la comparación sea contra el criterio del ADR y no contra uno elegido a
    /// conveniencia.
    pub const ADR: Self = Self {
        retardo: Duration::from_millis(5),
        perdida_ppm: 1_000,
        modo: Perdida::Retardo,
        semilla: 1,
    };

    /// Enlace con un retardo por sentido y sin pérdida.
    #[must_use]
    pub const fn con_retardo(retardo: Duration) -> Self {
        Self {
            retardo,
            perdida_ppm: 0,
            modo: Perdida::Retardo,
            semilla: 1,
        }
    }

    /// Enlace con pérdida y sin retardo.
    #[must_use]
    pub const fn con_perdida(perdida_ppm: u32, modo: Perdida) -> Self {
        Self {
            retardo: Duration::ZERO,
            perdida_ppm,
            modo,
            semilla: 1,
        }
    }

    /// Cambia el modo de pérdida.
    #[must_use]
    pub const fn con_modo(self, modo: Perdida) -> Self {
        Self { modo, ..self }
    }

    /// Cambia la semilla.
    #[must_use]
    pub const fn con_semilla(self, semilla: u64) -> Self {
        Self { semilla, ..self }
    }

    /// Tasa de pérdida como fracción, para imprimirla.
    #[must_use]
    pub fn perdida_fraccion(&self) -> f64 {
        f64::from(self.perdida_ppm) / 1_000_000.0
    }
}

/// Contadores del proxy.
///
/// Se leen con [`NetemProxy::stats`]. Tenerlos es lo que permite afirmar en un test que la pérdida
/// **ocurrió**: sin contador, un enlace mal configurado y un enlace sano dan el mismo verde.
#[derive(Debug, Default)]
pub struct NetemStats {
    tramos: AtomicU64,
    afectados: AtomicU64,
    descartados: AtomicU64,
    bytes: AtomicU64,
    conexiones: AtomicU64,
}

/// Foto consistente de los contadores.
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq)]
pub struct StatsSnapshot {
    /// Tramos leídos y procesados, en los dos sentidos.
    pub tramos: u64,
    /// Tramos que la probabilidad marcó como afectados.
    pub afectados: u64,
    /// Tramos tirados (sólo en [`Perdida::Descarte`]).
    pub descartados: u64,
    /// Bytes entregados al otro extremo. Los descartados no cuentan.
    pub bytes: u64,
    /// Conexiones aceptadas.
    pub conexiones: u64,
}

impl StatsSnapshot {
    /// Fracción de tramos afectados, o `0.0` si no hubo ninguno.
    #[must_use]
    pub fn fraccion_afectada(&self) -> f64 {
        if self.tramos == 0 {
            return 0.0;
        }
        self.afectados as f64 / self.tramos as f64
    }
}

/// Proxy en ejecución.
///
/// Al soltarlo se detiene el `accept` (la tarea se aborta), pero las conexiones ya establecidas
/// siguen hasta que uno de los dos extremos cierre. Para cortar un experimento de golpe lo normal es
/// cerrar el extremo cliente, que es lo que hacen los tests.
#[derive(Debug)]
pub struct NetemProxy {
    local_addr: SocketAddr,
    stats: Arc<NetemStats>,
    tarea: tokio::task::JoinHandle<()>,
}

impl Drop for NetemProxy {
    fn drop(&mut self) {
        // Sin esto, cada proxy de cada test deja una tarea viva hasta el final del proceso. En una
        // suite que levanta decenas, eso es un fallo intermitente esperando a ocurrir.
        self.tarea.abort();
    }
}

impl NetemProxy {
    /// Levanta un proxy delante de `destino` en un puerto libre de `127.0.0.1`.
    ///
    /// # Errors
    ///
    /// Devuelve el error de `bind` si no se puede abrir el socket de escucha.
    pub async fn start(destino: SocketAddr, perfil: NetemProfile) -> std::io::Result<Self> {
        Self::start_en(
            "127.0.0.1:0".parse().map_err(std::io::Error::other)?,
            destino,
            perfil,
        )
        .await
    }

    /// Levanta el proxy en una dirección concreta.
    ///
    /// # Errors
    ///
    /// Devuelve el error de `bind` si la dirección no se puede escuchar.
    pub async fn start_en(
        escucha: SocketAddr,
        destino: SocketAddr,
        perfil: NetemProfile,
    ) -> std::io::Result<Self> {
        let listener = TcpListener::bind(escucha).await?;
        let local_addr = listener.local_addr()?;
        let stats = Arc::new(NetemStats::default());
        let contadores = Arc::clone(&stats);

        let tarea = tokio::spawn(async move {
            let mut indice = 0_u64;
            loop {
                let Ok((cliente, _)) = listener.accept().await else {
                    return;
                };
                let Ok(servidor) = TcpStream::connect(destino).await else {
                    // Una conexión perdida no debe tumbar el proxy: cerrar el `accept` convertiría
                    // un fallo del destino en un fallo del instrumento.
                    continue;
                };
                indice += 1;
                contadores.conexiones.fetch_add(1, Ordering::Relaxed);
                let contadores = Arc::clone(&contadores);
                tokio::spawn(async move {
                    atender(cliente, servidor, perfil, indice, contadores).await;
                });
            }
        });

        Ok(Self {
            local_addr,
            stats,
            tarea,
        })
    }

    /// Dirección a la que hay que conectar para atravesar el proxy.
    #[must_use]
    pub fn local_addr(&self) -> SocketAddr {
        self.local_addr
    }

    /// Foto de los contadores en este instante.
    #[must_use]
    pub fn stats(&self) -> StatsSnapshot {
        StatsSnapshot {
            tramos: self.stats.tramos.load(Ordering::Relaxed),
            afectados: self.stats.afectados.load(Ordering::Relaxed),
            descartados: self.stats.descartados.load(Ordering::Relaxed),
            bytes: self.stats.bytes.load(Ordering::Relaxed),
            conexiones: self.stats.conexiones.load(Ordering::Relaxed),
        }
    }
}

/// Atiende una conexión: bombea en los dos sentidos a la vez.
async fn atender(
    cliente: TcpStream,
    servidor: TcpStream,
    perfil: NetemProfile,
    indice: u64,
    stats: Arc<NetemStats>,
) {
    // Sin `TCP_NODELAY` el proxy acumularía tramas pequeñas y falsearía la latencia que dice medir.
    let _ = cliente.set_nodelay(true);
    let _ = servidor.set_nodelay(true);

    let (lector_cliente, escritor_cliente) = cliente.into_split();
    let (lector_servidor, escritor_servidor) = servidor.into_split();

    // Semilla distinta por conexión y por sentido: dos conexiones no comparten la misma secuencia
    // de pérdidas, que es lo que hace honesta la comparación entre «una conexión» y «cincuenta».
    let ida = perfil.con_semilla(perfil.semilla.wrapping_mul(indice).wrapping_add(indice));
    let vuelta = ida.con_semilla(ida.semilla ^ 0xffff_ffff_ffff_ffff);

    let ida = tokio::spawn(bombear(
        lector_cliente,
        escritor_servidor,
        ida,
        Arc::clone(&stats),
    ));
    let vuelta = tokio::spawn(bombear(lector_servidor, escritor_cliente, vuelta, stats));
    let _ = tokio::join!(ida, vuelta);
}

/// Bombea bytes de un extremo al otro aplicando el perfil del enlace.
async fn bombear<L, E>(mut lector: L, mut escritor: E, perfil: NetemProfile, stats: Arc<NetemStats>)
where
    L: AsyncRead + Unpin,
    E: AsyncWrite + Unpin,
{
    let mut azar = Azar::new(perfil.semilla);
    let mut bufe = vec![0_u8; TAMANO_BUFE];
    loop {
        let Ok(leidos) = lector.read(&mut bufe).await else {
            return;
        };
        if leidos == 0 {
            return;
        }
        stats.tramos.fetch_add(1, Ordering::Relaxed);

        let mut espera = perfil.retardo;
        if azar.afectado(perfil.perdida_ppm) {
            stats.afectados.fetch_add(1, Ordering::Relaxed);
            match perfil.modo {
                Perdida::Descarte => {
                    stats.descartados.fetch_add(1, Ordering::Relaxed);
                    continue;
                }
                Perdida::Retardo => espera += perfil.retardo,
            }
        }
        if !espera.is_zero() {
            tokio::time::sleep(espera).await;
        }
        if escritor.write_all(&bufe[..leidos]).await.is_err() {
            return;
        }
        stats.bytes.fetch_add(leidos as u64, Ordering::Relaxed);
        let _ = escritor.flush().await;
    }
}

/// Generador determinista `xorshift64`.
struct Azar(u64);

impl Azar {
    /// Semilla cero es un punto fijo de `xorshift`: se evita con la constante áurea.
    const fn new(semilla: u64) -> Self {
        Self(if semilla == 0 {
            0x9e37_79b9_7f4a_7c15
        } else {
            semilla
        })
    }

    fn siguiente(&mut self) -> u64 {
        let mut x = self.0;
        x ^= x << 13;
        x ^= x >> 7;
        x ^= x << 17;
        self.0 = x;
        x
    }

    /// `true` con probabilidad `ppm / 1_000_000`. Con `ppm` a cero no consume número aleatorio.
    fn afectado(&mut self, ppm: u32) -> bool {
        if ppm == 0 {
            return false;
        }
        let ppm = u64::from(ppm.min(1_000_000));
        self.siguiente() % 1_000_000 < ppm
    }
}

/// Cuenta cuántos tramos de `total` resultarían afectados con una tasa y una semilla dadas.
///
/// Existe porque una cifra de pérdida no dice nada por sí sola: con el 0,1 % que pide el ADR 0009,
/// un lote de cinco peticiones ve una pérdida el 0,5 % de las veces, así que un test de integración
/// pequeño **no puede** distinguir un enlace sano de uno con pérdida. Poder calcularlo con el mismo
/// generador que usa el proxy evita que esa conclusión sea una cuenta a mano que nadie ejecuta.
#[must_use]
pub fn tramos_afectados(semilla: u64, perdida_ppm: u32, total: u64) -> u64 {
    let mut azar = Azar::new(semilla);
    (0..total).filter(|_| azar.afectado(perdida_ppm)).count() as u64
}

// ------------------------------------------------------------------- UDP

/// Proxy UDP: descarta datagramas enteros con la probabilidad dada.
///
/// # Por qué este modo **sí** es fiel, al contrario que el de TCP
///
/// La documentación de cabecera explica que un proxy de usuario no puede emular `netem` sobre TCP
/// porque está **encima** de la retransmisión del núcleo: cuando descarta bytes, el emisor ya
/// recibió su `ACK` y nadie reenvía.
///
/// Sobre **UDP** no existe esa capa. Un datagrama descartado aquí es exactamente lo que ve el
/// receptor cuando el paquete se pierde en el cable: no llega, no se confirma, y la
/// responsabilidad de reenviar es de la aplicación. Por eso este proxy es la primera pieza del
/// crate que emula pérdida **de red** de verdad, y no un modelo de ella.
///
/// Es también la razón por la que la comparación TCP frente a UDP que pedía el ticket tiene un
/// instrumento honesto en el lado UDP y no en el lado TCP.
#[derive(Debug)]
pub struct NetemUdpProxy {
    local_addr: SocketAddr,
    stats: Arc<NetemStats>,
    tarea: tokio::task::JoinHandle<()>,
}

impl Drop for NetemUdpProxy {
    fn drop(&mut self) {
        self.tarea.abort();
    }
}

impl NetemUdpProxy {
    /// Levanta el proxy delante de `destino` en un puerto libre de `127.0.0.1`.
    ///
    /// # Errors
    ///
    /// Devuelve el error de `bind` si no se puede abrir el socket.
    pub async fn start(destino: SocketAddr, perfil: NetemProfile) -> std::io::Result<Self> {
        let escucha: SocketAddr = "127.0.0.1:0".parse().map_err(std::io::Error::other)?;
        Self::start_en(escucha, destino, perfil).await
    }

    /// Levanta el proxy en una dirección concreta.
    ///
    /// # Errors
    ///
    /// Devuelve el error de `bind` si la dirección no se puede escuchar.
    pub async fn start_en(
        escucha: SocketAddr,
        destino: SocketAddr,
        perfil: NetemProfile,
    ) -> std::io::Result<Self> {
        let entrada = tokio::net::UdpSocket::bind(escucha).await?;
        let local_addr = entrada.local_addr()?;
        let salida = tokio::net::UdpSocket::bind(("127.0.0.1", 0)).await?;
        salida.connect(destino).await?;

        let stats = Arc::new(NetemStats::default());
        let contadores = Arc::clone(&stats);
        let entrada = Arc::new(entrada);
        let salida = Arc::new(salida);

        let tarea = tokio::spawn(async move {
            // El proxy tiene que recordar a qué cliente devolver cada respuesta. Como el socket de
            // salida está conectado al destino, las respuestas llegan por él y se reenvían al
            // último cliente que habló: con parada y espera hay uno solo en vuelo por flujo.
            let ultimo_cliente = Arc::new(std::sync::Mutex::new(None::<SocketAddr>));
            let mut ida = vec![0_u8; TAMANO_BUFE];
            let mut vuelta = vec![0_u8; TAMANO_BUFE];

            let cliente = Arc::clone(&ultimo_cliente);
            let c_ida = Arc::clone(&contadores);
            let entrada_lectura = Arc::clone(&entrada);
            let salida_escritura = Arc::clone(&salida);
            let ida_tarea = tokio::spawn(async move {
                // Semilla distinta por sentido: si las dos direcciones compartieran secuencia, una
                // pérdida en la ida predeciría la de la vuelta y el experimento mediría media red.
                let mut azar = Azar::new(perfil.semilla);
                loop {
                    let Ok((n, desde)) = entrada_lectura.recv_from(&mut ida).await else {
                        return;
                    };
                    if let Ok(mut guard) = cliente.lock() {
                        *guard = Some(desde);
                    }
                    c_ida.tramos.fetch_add(1, Ordering::Relaxed);
                    if azar.afectado(perfil.perdida_ppm) {
                        c_ida.afectados.fetch_add(1, Ordering::Relaxed);
                        c_ida.descartados.fetch_add(1, Ordering::Relaxed);
                        continue;
                    }
                    if !perfil.retardo.is_zero() {
                        tokio::time::sleep(perfil.retardo).await;
                    }
                    if salida_escritura.send(&ida[..n]).await.is_ok() {
                        c_ida.bytes.fetch_add(n as u64, Ordering::Relaxed);
                    }
                }
            });

            let c_vuelta = Arc::clone(&contadores);
            let vuelta_tarea = tokio::spawn(async move {
                let mut azar = Azar::new(perfil.semilla ^ 0xffff_ffff_ffff_ffff);
                loop {
                    let Ok(n) = salida.recv(&mut vuelta).await else {
                        return;
                    };
                    let destino = ultimo_cliente.lock().ok().and_then(|guard| *guard);
                    let Some(destino) = destino else {
                        continue;
                    };
                    c_vuelta.tramos.fetch_add(1, Ordering::Relaxed);
                    if azar.afectado(perfil.perdida_ppm) {
                        c_vuelta.afectados.fetch_add(1, Ordering::Relaxed);
                        c_vuelta.descartados.fetch_add(1, Ordering::Relaxed);
                        continue;
                    }
                    if !perfil.retardo.is_zero() {
                        tokio::time::sleep(perfil.retardo).await;
                    }
                    if entrada.send_to(&vuelta[..n], destino).await.is_ok() {
                        c_vuelta.bytes.fetch_add(n as u64, Ordering::Relaxed);
                    }
                }
            });

            let _ = tokio::join!(ida_tarea, vuelta_tarea);
        });

        Ok(Self {
            local_addr,
            stats,
            tarea,
        })
    }

    /// Dirección a la que hay que enviar para atravesar el proxy.
    #[must_use]
    pub fn local_addr(&self) -> SocketAddr {
        self.local_addr
    }

    /// Foto de los contadores.
    #[must_use]
    pub fn stats(&self) -> StatsSnapshot {
        StatsSnapshot {
            tramos: self.stats.tramos.load(Ordering::Relaxed),
            afectados: self.stats.afectados.load(Ordering::Relaxed),
            descartados: self.stats.descartados.load(Ordering::Relaxed),
            bytes: self.stats.bytes.load(Ordering::Relaxed),
            conexiones: self.stats.conexiones.load(Ordering::Relaxed),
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

    /// Servidor eco: devuelve exactamente lo que recibe, hasta que el cliente cierre.
    async fn eco() -> SocketAddr {
        let listener = TcpListener::bind("127.0.0.1:0")
            .await
            .expect("bind del eco");
        let address = listener.local_addr().expect("dirección del eco");
        tokio::spawn(async move {
            while let Ok((mut socket, _)) = listener.accept().await {
                tokio::spawn(async move {
                    let (mut lector, mut escritor) = socket.split();
                    let _ = tokio::io::copy(&mut lector, &mut escritor).await;
                });
            }
        });
        address
    }

    /// Envía `carga` a través de `destino` y devuelve lo que vuelve.
    async fn ida_y_vuelta(destino: SocketAddr, carga: &[u8]) -> std::io::Result<Vec<u8>> {
        let mut socket = TcpStream::connect(destino).await?;
        socket.set_nodelay(true)?;
        socket.write_all(carga).await?;
        let mut recibido = vec![0_u8; carga.len()];
        socket.read_exact(&mut recibido).await?;
        Ok(recibido)
    }

    #[tokio::test]
    async fn un_enlace_sano_entrega_los_bytes_intactos() {
        let eco = eco().await;
        let proxy = NetemProxy::start(eco, NetemProfile::SANO)
            .await
            .expect("proxy");

        let carga = b"hola, hecate".repeat(64);
        let vuelta = ida_y_vuelta(proxy.local_addr(), &carga)
            .await
            .expect("la ida y vuelta funciona");

        assert_eq!(
            vuelta, carga,
            "sin pérdida ni retardo, los bytes no cambian"
        );
        let stats = proxy.stats();
        assert_eq!(stats.conexiones, 1);
        assert_eq!(stats.afectados, 0);
        assert_eq!(stats.descartados, 0);
        assert!(stats.bytes >= carga.len() as u64 * 2, "{stats:?}");
    }

    #[tokio::test]
    async fn el_retardo_se_paga_por_sentido() {
        // 25 ms por sentido ⇒ una ida y vuelta no puede bajar de 50 ms. El listón es holgado a
        // propósito: la aserción correcta es de orden, no de reloj exacto.
        let eco = eco().await;
        let perfil = NetemProfile::con_retardo(Duration::from_millis(25));
        let proxy = NetemProxy::start(eco, perfil).await.expect("proxy");

        let inicio = std::time::Instant::now();
        let vuelta = ida_y_vuelta(proxy.local_addr(), b"x")
            .await
            .expect("la ida y vuelta funciona");
        let transcurrido = inicio.elapsed();

        assert_eq!(vuelta, b"x");
        assert!(
            transcurrido >= Duration::from_millis(49),
            "el ida y vuelta tardó {transcurrido:?}: no se aplicó retardo en los dos sentidos"
        );
    }

    #[tokio::test]
    async fn el_modo_descarte_rompe_el_flujo_y_el_contador_lo_dice() {
        // Con pérdida del 100 % no vuelve nada: el flujo queda corto, que es exactamente la
        // fragilidad artificial que este modo documenta.
        let eco = eco().await;
        let perfil = NetemProfile::con_perdida(1_000_000, Perdida::Descarte);
        let proxy = NetemProxy::start(eco, perfil).await.expect("proxy");

        let resultado = tokio::time::timeout(
            Duration::from_millis(300),
            ida_y_vuelta(proxy.local_addr(), b"x"),
        )
        .await;

        // Dos desenlaces válidos y uno inválido: el plazo expira (el flujo queda corto y nadie
        // retransmite, que es el punto) o el `read_exact` falla antes. Lo que no puede pasar es que
        // llegue un byte, porque se descartó el 100 % de los tramos. Se mira por referencia para
        // poder imprimir el resultado en el mensaje de fallo.
        let llego_algo = matches!(&resultado, Ok(Ok(_)));
        assert!(
            !llego_algo,
            "con el 100 % descartado no puede llegar respuesta: {resultado:?}"
        );
        let stats = proxy.stats();
        assert!(
            stats.descartados > 0,
            "el contador tiene que registrar los descartes: {stats:?}"
        );
    }

    #[tokio::test]
    async fn el_modo_retardo_no_pierde_bytes_aunque_afecte_a_todos() {
        // El 100 % de los tramos se retrasa un RTT extra, pero **nada se tira**: la carga llega
        // entera y el protocolo no se corrompe. Es la diferencia con `Descarte`, y la razón por la
        // que este es el modo que sirve para medir.
        let eco = eco().await;
        let perfil = NetemProfile {
            retardo: Duration::from_millis(2),
            perdida_ppm: 1_000_000,
            modo: Perdida::Retardo,
            semilla: 7,
        };
        let proxy = NetemProxy::start(eco, perfil).await.expect("proxy");

        let carga = b"0123456789".repeat(32);
        let vuelta = ida_y_vuelta(proxy.local_addr(), &carga)
            .await
            .expect("la carga llega entera");

        assert_eq!(vuelta, carga, "el modo retardo no pierde un solo byte");
        let stats = proxy.stats();
        assert_eq!(stats.descartados, 0, "{stats:?}");
        assert_eq!(
            stats.afectados, stats.tramos,
            "con el 100 % afectado todos los tramos se retrasan: {stats:?}"
        );
    }

    #[test]
    fn el_generador_es_determinista_y_reproducible() {
        let mut uno = Azar::new(12345);
        let mut otro = Azar::new(12345);
        let secuencia_uno: Vec<u64> = (0..8).map(|_| uno.siguiente()).collect();
        let secuencia_otro: Vec<u64> = (0..8).map(|_| otro.siguiente()).collect();
        assert_eq!(secuencia_uno, secuencia_otro);

        // La semilla cero es un punto fijo de `xorshift64` (produce ceros para siempre), así que se
        // sustituye por la constante áurea. Se compara contra esa constante, no contra otra semilla
        // cualquiera: con `1` el test fallaba y el que estaba mal era el test.
        assert_eq!(
            Azar::new(0).siguiente(),
            Azar::new(0x9e37_79b9_7f4a_7c15).siguiente(),
            "la semilla cero se sustituye, no se usa como punto fijo"
        );
        assert_ne!(
            Azar::new(0).siguiente(),
            0,
            "la serie no puede quedarse en cero"
        );
    }

    #[test]
    fn la_probabilidad_respeta_los_extremos() {
        let mut azar = Azar::new(5);
        assert!(
            !(0..1_000).any(|_| azar.afectado(0)),
            "el 0 % no puede afectar a nada"
        );
        assert!(
            (0..1_000).all(|_| azar.afectado(1_000_000)),
            "el 100 % tiene que afectar a todo"
        );
        // Una probabilidad por encima de uno se recorta en vez de envolverse.
        assert!(
            (0..100).all(|_| azar.afectado(u32::MAX)),
            "más del 100 % se recorta al 100 %"
        );
    }

    #[test]
    fn la_fraccion_afectada_no_divide_por_cero() {
        assert!((StatsSnapshot::default().fraccion_afectada() - 0.0).abs() < f64::EPSILON);
        let snapshot = StatsSnapshot {
            tramos: 200,
            afectados: 1,
            ..StatsSnapshot::default()
        };
        assert!((snapshot.fraccion_afectada() - 0.005).abs() < 1e-9);
    }

    #[test]
    fn el_perfil_del_adr_tiene_los_umbrales_que_nombra() {
        assert_eq!(NetemProfile::ADR.retardo, Duration::from_millis(5));
        assert!((NetemProfile::ADR.perdida_fraccion() - 0.001).abs() < 1e-9);
        assert_eq!(NetemProfile::ADR.modo, Perdida::Retardo);
        assert_eq!(NetemProfile::default(), NetemProfile::SANO);
    }
}
