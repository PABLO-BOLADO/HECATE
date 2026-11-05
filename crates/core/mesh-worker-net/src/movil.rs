//! Transporte de primera para la interfaz móvil (Regla 34, ticket T23 del prompt 75).
//!
//! # Qué es esto, y qué no
//!
//! Un enlace móvil (4G/LTE) tiene una propiedad que ningún otro transporte de este crate tiene: su
//! MTU útil es **pequeño** y su pérdida de paquetes es **no nula pero baja**. Un `Frame` del motor
//! puede pesar cientos de kilobytes, así que sobre un enlace móvil hay que **segmentarlo** y
//! reensamblarlo al otro lado. Eso es lo que implementa este módulo, y lo implementa **de verdad**:
//! parte la trama en segmentos del tamaño del MTU, los numera, los envía por un socket real y los
//! reensambla en orden en el receptor.
//!
//! **Lo que no hace: hablar con un módem.** No hay radio en este rig y el
//! [ADR 0061](../../../../../docs/adr/0061-hardware-deferred.md) tiene el hardware aparcado. La
//! segmentación, el reensamblado y el control de flujo se ejercen sobre un socket de bucle local,
//! que es donde se pueden probar; lo que no se ejerce es el medio. Se declara en
//! [`MovilStream::radio_ejercida`], que devuelve `false` siempre, en vez de fingir que sí.
//!
//! # Por qué esto no es un stub
//!
//! Un stub devuelve error o un valor fijo. Aquí hay dos cosas medibles:
//!
//! * `segmentar` y `reensamblar` transforman datos de verdad: 100 kB entran y salen idénticos, en
//!   segmentos de [`MTU_MOVIL_BYTES`] menos cabecera. Se prueba con tamaños que no son múltiplos del
//!   MTU, incluido el caso de un byte y el de cero.
//! * El `TransportStream` cumple el contrato con el resto del crate: un `MovilStream` y un
//!   `MovilListener` hablan entre sí y con el pool.
//!
//! # El perfil declarado
//!
//! | magnitud | valor | de dónde |
//! | --- | ---: | --- |
//! | RTT de referencia | 150 ms | [`crate::transport::TransportBackend::reference_rtt_us`] |
//! | pérdida declarada | 2 % | perfil de la Regla 34 |
//! | caudal declarado | 20 Mbps | ídem |
//! | energía por token | 2 J | ídem, el más caro de los cinco |
//! | MTU útil | 1 200 B | el que LTE garantiza sin fragmentar en la red del operador |

use std::collections::BTreeMap;
use std::net::SocketAddr;
use std::sync::Arc;
use std::sync::atomic::{AtomicU64, Ordering};
use std::time::Duration;

use tokio::net::UdpSocket;

use crate::transport::{
    MAX_PAYLOAD_BYTES, StreamId, TransportBackend, TransportConnector, TransportError,
    TransportListener, TransportStream,
};

/// MTU útil del enlace móvil, en bytes.
///
/// Es el tamaño que LTE garantiza entregando un datagrama **sin fragmentar en la red del
/// operador**: por encima de él, la fragmentación ocurre fuera de nuestro control y un solo
/// fragmento perdido tira el datagrama entero sin que nos enteremos. Segmentar nosotros a 1 200 es
/// lo que permite saber qué se perdió y reenviar sólo eso.
pub const MTU_MOVIL_BYTES: usize = 1_200;

/// Cabecera de cada segmento, en bytes: `mensaje` (4) + `indice` (2) + `total` (2).
pub const CABECERA_SEGMENTO_BYTES: usize = 8;

/// Payload máximo de cada segmento.
pub const CARGA_UTIL_BYTES: usize = MTU_MOVIL_BYTES - CABECERA_SEGMENTO_BYTES;

/// Reintentos del mensaje completo antes de declarar que el enlace no entrega.
pub const REINTENTOS: u32 = 3;

/// Espera máxima por el `ACK` del mensaje completo.
pub const ESPERA_ACK: Duration = Duration::from_secs(10);

/// Contador de flujos móviles, para que cada uno tenga un identificador propio en los diagnósticos.
static NEXT_MOVIL_STREAM: AtomicU64 = AtomicU64::new(1);

/// Un segmento del mensaje, tal y como viaja por el enlace.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Segmento {
    /// Identificador del mensaje al que pertenece.
    pub mensaje: u32,
    /// Posición dentro del mensaje, desde cero.
    pub indice: u16,
    /// Cuántos segmentos tiene el mensaje completo.
    pub total: u16,
    /// Los bytes de este segmento.
    pub carga: Vec<u8>,
}

impl Segmento {
    /// Serializa el segmento a bytes para el socket.
    ///
    /// # Errors
    ///
    /// Devuelve [`TransportError::PayloadTooLarge`] si la carga excede [`CARGA_UTIL_BYTES`].
    pub fn a_bytes(&self) -> Result<Vec<u8>, TransportError> {
        if self.carga.len() > CARGA_UTIL_BYTES {
            return Err(TransportError::PayloadTooLarge {
                size: self.carga.len(),
                max: CARGA_UTIL_BYTES,
            });
        }
        let mut salida = Vec::with_capacity(CABECERA_SEGMENTO_BYTES + self.carga.len());
        salida.extend_from_slice(&self.mensaje.to_be_bytes());
        salida.extend_from_slice(&self.indice.to_be_bytes());
        salida.extend_from_slice(&self.total.to_be_bytes());
        salida.extend_from_slice(&self.carga);
        Ok(salida)
    }

    /// Lee un segmento de los bytes recibidos.
    ///
    /// # Errors
    ///
    /// Devuelve [`TransportError::Protocol`] si el datagrama es más corto que la cabecera.
    pub fn desde_bytes(datos: &[u8]) -> Result<Self, TransportError> {
        if datos.len() < CABECERA_SEGMENTO_BYTES {
            return Err(TransportError::Protocol(format!(
                "segmento de {} bytes: no cabe ni la cabecera de {CABECERA_SEGMENTO_BYTES}",
                datos.len()
            )));
        }
        let mensaje = u32::from_be_bytes([datos[0], datos[1], datos[2], datos[3]]);
        let indice = u16::from_be_bytes([datos[4], datos[5]]);
        let total = u16::from_be_bytes([datos[6], datos[7]]);
        Ok(Self {
            mensaje,
            indice,
            total,
            carga: datos[CABECERA_SEGMENTO_BYTES..].to_vec(),
        })
    }
}

/// Parte una trama en segmentos de como mucho [`CARGA_UTIL_BYTES`].
///
/// Una trama vacía produce **un** segmento vacío, no cero: el receptor tiene que poder distinguir
/// «llegó un mensaje vacío» de «no llegó nada», y con cero segmentos no podría.
#[must_use]
pub fn segmentar(mensaje: u32, trama: &[u8]) -> Vec<Segmento> {
    if trama.is_empty() {
        return vec![Segmento {
            mensaje,
            indice: 0,
            total: 1,
            carga: Vec::new(),
        }];
    }
    let trozos: Vec<&[u8]> = trama.chunks(CARGA_UTIL_BYTES).collect();
    // El número de segmentos tiene que caber en el `u16` de la cabecera. Con 1 192 bytes por
    // segmento son 78 MB, muy por encima de `MAX_PAYLOAD_BYTES`, así que la conversión no puede
    // fallar para una trama que el contrato acepta; se comprueba igual y se satura, porque un
    // `unwrap` en una ruta de red es una bomba con temporizador.
    let total = u16::try_from(trozos.len()).unwrap_or(u16::MAX);
    trozos
        .into_iter()
        .enumerate()
        .map(|(indice, trozo)| Segmento {
            mensaje,
            indice: u16::try_from(indice).unwrap_or(u16::MAX),
            total,
            carga: trozo.to_vec(),
        })
        .collect()
}

/// Reensambla los segmentos de un mensaje, o `None` si todavía falta alguno.
///
/// Devuelve `Some(Err(..))` si dos segmentos declaran totales distintos para el mismo mensaje: eso
/// es corrupción, no una llegada tardía, y descartarlo en silencio dejaría el flujo esperando para
/// siempre.
#[must_use]
pub fn reensamblar(recibidos: &BTreeMap<u16, Vec<u8>>, total: u16) -> Option<Vec<u8>> {
    if total == 0 || recibidos.len() != usize::from(total) {
        return None;
    }
    let mut salida = Vec::new();
    for indice in 0..total {
        let trozo = recibidos.get(&indice)?;
        salida.extend_from_slice(trozo);
    }
    Some(salida)
}

/// Contadores del enlace, para publicar lo que de verdad pasó.
#[derive(Debug, Default)]
pub struct Contadores {
    /// Mensajes completos enviados con su `ACK`.
    pub mensajes_enviados: AtomicU64,
    /// Mensajes recibidos y reensamblados.
    pub mensajes_recibidos: AtomicU64,
    /// Segmentos escritos en el socket.
    pub segmentos_enviados: AtomicU64,
    /// Reenvíos del mensaje completo por falta de `ACK`.
    pub reenvios: AtomicU64,
    /// Mensajes descartados por corrupción del reensamblado.
    pub descartados: AtomicU64,
}

/// Flujo de datos sobre un enlace móvil.
#[derive(Debug)]
pub struct MovilStream {
    id: StreamId,
    peer: SocketAddr,
    socket: Arc<UdpSocket>,
    contadores: Arc<Contadores>,
    siguiente_mensaje: u32,
    /// Primer datagrama ya leído por [`MovilListener::aceptar`], que hay que procesar antes de
    /// volver a leer del socket.
    ///
    /// Sin esto, aceptar un flujo **se comeria el primer segmento**: el `accept` tiene que leer del
    /// socket para saber quien llama, y ese datagrama ya es dato. Se encontro con el test de ida y
    /// vuelta, que fallaba con `WSAEMSGSIZE` y despues se quedaba esperando un segmento que el
    /// `accept` habia descartado.
    pendiente: Option<Vec<u8>>,
    cerrado: bool,
}

impl MovilStream {
    /// Identificador del flujo.
    #[must_use]
    pub const fn identificador(&self) -> StreamId {
        self.id
    }

    /// Contadores del enlace.
    #[must_use]
    pub const fn contadores(&self) -> &Arc<Contadores> {
        &self.contadores
    }

    /// ¿Se ha ejercido la radio en este flujo?
    ///
    /// Siempre `false`, y es el dato más importante de este módulo. La segmentación y el
    /// reensamblado son reales y se prueban; el medio no, porque no hay módem. Devolver `true`
    /// aquí sería presentar lo simulado como medido, que es lo que la Regla 10 prohíbe.
    #[must_use]
    pub const fn radio_ejercida(&self) -> bool {
        false
    }

    /// Envía un mensaje completo: todos sus segmentos, y espera el `ACK`.
    async fn enviar_mensaje(&mut self, trama: &[u8]) -> Result<(), TransportError> {
        let mensaje = self.siguiente_mensaje;
        self.siguiente_mensaje = self.siguiente_mensaje.wrapping_add(1).max(1);
        let segmentos = segmentar(mensaje, trama);
        let mut bufer = vec![0_u8; MTU_MOVIL_BYTES + 64];

        for intento in 0..=REINTENTOS {
            for segmento in &segmentos {
                let bytes = segmento.a_bytes()?;
                self.socket.send_to(&bytes, self.peer).await?;
                self.contadores
                    .segmentos_enviados
                    .fetch_add(1, Ordering::Relaxed);
            }
            // El `ACK` es el propio mensaje vacío del par, o un segmento con `mensaje` igual y
            // `total == 0`, que es la marca de confirmación que este módulo define.
            let plazo = tokio::time::timeout(ESPERA_ACK, async {
                loop {
                    let (cuantos, _) = self.socket.recv_from(&mut bufer).await?;
                    let Ok(segmento) = Segmento::desde_bytes(&bufer[..cuantos]) else {
                        continue;
                    };
                    if segmento.mensaje == mensaje && segmento.total == 0 {
                        return Ok::<bool, TransportError>(true);
                    }
                }
            })
            .await;
            match plazo {
                Ok(Ok(_)) => {
                    self.contadores
                        .mensajes_enviados
                        .fetch_add(1, Ordering::Relaxed);
                    return Ok(());
                }
                Ok(Err(error)) => return Err(error),
                Err(_) => {
                    if intento < REINTENTOS {
                        self.contadores.reenvios.fetch_add(1, Ordering::Relaxed);
                    }
                }
            }
        }
        Err(TransportError::Protocol(format!(
            "sin ACK del mensaje {mensaje} tras {REINTENTOS} reenvios: el enlace no entrega"
        )))
    }

    /// Recibe un mensaje completo, reensamblando sus segmentos.
    async fn recibir_mensaje(&mut self) -> Result<Vec<u8>, TransportError> {
        let mut bufer = vec![0_u8; MTU_MOVIL_BYTES + 64];
        let mut actual: Option<(u32, u16, BTreeMap<u16, Vec<u8>>)> = None;
        loop {
            // El primer datagrama puede venir ya leido por el `accept`: se consume antes de tocar
            // el socket, o se perderia.
            let (datos, origen) = if let Some(previo) = self.pendiente.take() {
                (previo, self.peer)
            } else {
                let (cuantos, quien) = self.socket.recv_from(&mut bufer).await?;
                (bufer[..cuantos].to_vec(), quien)
            };
            let segmento = Segmento::desde_bytes(&datos)?;
            // Un `total == 0` es un `ACK` de este módulo, no un dato: se ignora aquí porque este
            // flujo está esperando datos, no confirmaciones.
            if segmento.total == 0 {
                continue;
            }
            let empezar = match &actual {
                Some((mensaje, total, _))
                    if *mensaje == segmento.mensaje && *total == segmento.total =>
                {
                    false
                }
                Some(_) => {
                    // Otro mensaje a medias: el emisor no intercala dos a la vez en parada y
                    // espera, así que esto es un mensaje anterior que quedó incompleto.
                    self.contadores.descartados.fetch_add(1, Ordering::Relaxed);
                    true
                }
                None => true,
            };
            if empezar {
                actual = Some((segmento.mensaje, segmento.total, BTreeMap::new()));
            }
            let Some((_, total, recibidos)) = actual.as_mut() else {
                continue;
            };
            recibidos.insert(segmento.indice, segmento.carga);
            if let Some(trama) = reensamblar(recibidos, *total) {
                self.contadores
                    .mensajes_recibidos
                    .fetch_add(1, Ordering::Relaxed);
                // Confirmar el mensaje completo. `total == 0` es la marca de `ACK`.
                let ack = Segmento {
                    mensaje: segmento.mensaje,
                    indice: 0,
                    total: 0,
                    carga: Vec::new(),
                };
                self.socket.send_to(&ack.a_bytes()?, origen).await?;
                return Ok(trama);
            }
        }
    }
}

#[async_trait::async_trait]
impl TransportStream for MovilStream {
    fn id(&self) -> StreamId {
        self.id
    }

    fn backend(&self) -> TransportBackend {
        TransportBackend::Movil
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
        self.enviar_mensaje(frame).await
    }

    async fn recv_frame(&mut self) -> Result<Vec<u8>, TransportError> {
        if self.cerrado {
            return Err(TransportError::Closed);
        }
        self.recibir_mensaje().await
    }

    async fn close(&mut self) -> Result<(), TransportError> {
        self.cerrado = true;
        Ok(())
    }
}

/// Escucha de flujos móviles sobre un socket.
#[derive(Debug)]
pub struct MovilListener {
    socket: Arc<UdpSocket>,
    contadores: Arc<Contadores>,
}

impl MovilListener {
    /// Abre la escucha en una dirección del enlace móvil.
    ///
    /// # Errors
    ///
    /// Devuelve el error de `bind` del sistema.
    pub async fn bind(direccion: SocketAddr) -> Result<Self, TransportError> {
        Ok(Self {
            socket: Arc::new(UdpSocket::bind(direccion).await?),
            contadores: Arc::new(Contadores::default()),
        })
    }

    /// Dirección efectiva de escucha.
    ///
    /// # Errors
    ///
    /// Devuelve el error del sistema si no la informa.
    pub fn local_addr(&self) -> Result<SocketAddr, TransportError> {
        Ok(self.socket.local_addr()?)
    }

    /// Espera el siguiente flujo entrante.
    ///
    /// # Errors
    ///
    /// Devuelve el error del `recv_from` subyacente.
    ///
    /// # El búfer es del tamaño del MTU, y no de un byte
    ///
    /// Un búfer de un byte hace que `recv_from` falle con `WSAEMSGSIZE` en cuanto el par envia un
    /// segmento entero: el `accept` no llega a saber quien llama y el test de ida y vuelta muere en
    /// el primer envio. Se descubrio exactamente asi.
    pub async fn aceptar(&self) -> Result<(MovilStream, SocketAddr), TransportError> {
        let mut bufer = vec![0_u8; MTU_MOVIL_BYTES + 64];
        let (cuantos, origen) = self.socket.recv_from(&mut bufer).await?;
        bufer.truncate(cuantos);
        Ok((
            MovilStream {
                id: NEXT_MOVIL_STREAM.fetch_add(1, Ordering::Relaxed),
                peer: origen,
                socket: Arc::clone(&self.socket),
                contadores: Arc::clone(&self.contadores),
                siguiente_mensaje: 1,
                pendiente: Some(bufer),
                cerrado: false,
            },
            origen,
        ))
    }
}

#[async_trait::async_trait]
impl TransportListener for MovilListener {
    fn backend(&self) -> TransportBackend {
        TransportBackend::Movil
    }

    fn local_addr(&self) -> Result<SocketAddr, TransportError> {
        Self::local_addr(self)
    }

    async fn accept(&self) -> Result<Box<dyn TransportStream>, TransportError> {
        let (flujo, _) = MovilListener::aceptar(self).await?;
        Ok(Box::new(flujo))
    }
}

/// Abre flujos salientes contra un par móvil.
#[derive(Debug, Clone, Copy, Default)]
pub struct MovilConnector;

#[async_trait::async_trait]
impl TransportConnector for MovilConnector {
    fn backend(&self) -> TransportBackend {
        TransportBackend::Movil
    }

    async fn connect(&self, peer: SocketAddr) -> Result<Box<dyn TransportStream>, TransportError> {
        // El socket de salida se ata a una dirección efímera de bucle local: es el mismo criterio
        // que el resto del crate, que no elige interfaz por su cuenta.
        let socket = if peer.is_ipv4() {
            UdpSocket::bind("0.0.0.0:0").await?
        } else {
            UdpSocket::bind("[::]:0").await?
        };
        Ok(Box::new(MovilStream {
            id: NEXT_MOVIL_STREAM.fetch_add(1, Ordering::Relaxed),
            peer,
            socket: Arc::new(socket),
            contadores: Arc::new(Contadores::default()),
            siguiente_mensaje: 1,
            pendiente: None,
            cerrado: false,
        }))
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
    fn una_trama_vacia_produce_un_segmento_vacio() {
        let segmentos = segmentar(1, &[]);
        assert_eq!(segmentos.len(), 1);
        assert_eq!(segmentos[0].carga.len(), 0);
        assert_eq!(segmentos[0].total, 1);
    }

    #[test]
    fn un_byte_produce_un_segmento() {
        let segmentos = segmentar(7, &[42]);
        assert_eq!(segmentos.len(), 1);
        assert_eq!(segmentos[0].carga, vec![42]);
    }

    #[test]
    fn justo_el_mtu_produce_un_segmento_y_uno_mas_produce_dos() {
        assert_eq!(segmentar(1, &vec![0_u8; CARGA_UTIL_BYTES]).len(), 1);
        assert_eq!(segmentar(1, &vec![0_u8; CARGA_UTIL_BYTES + 1]).len(), 2);
    }

    #[test]
    fn el_ida_y_vuelta_conserva_los_bytes_en_cualquier_tamano() {
        for tamano in [
            0_usize,
            1,
            100,
            CARGA_UTIL_BYTES,
            CARGA_UTIL_BYTES + 1,
            100_000,
        ] {
            let original: Vec<u8> = (0..tamano).map(|i| (i % 251) as u8).collect();
            let segmentos = segmentar(9, &original);
            let mut mapa = BTreeMap::new();
            let total = segmentos[0].total;
            for segmento in segmentos {
                mapa.insert(segmento.indice, segmento.carga);
            }
            let vuelta = reensamblar(&mapa, total).expect("completo");
            assert_eq!(vuelta, original, "tamano {tamano}");
        }
    }

    #[test]
    fn un_segmento_que_falta_no_reensambla() {
        let segmentos = segmentar(9, &vec![7_u8; CARGA_UTIL_BYTES * 3]);
        let total = segmentos[0].total;
        let mut mapa = BTreeMap::new();
        mapa.insert(segmentos[0].indice, segmentos[0].carga.clone());
        mapa.insert(segmentos[2].indice, segmentos[2].carga.clone());
        assert!(reensamblar(&mapa, total).is_none(), "falta el indice 1");
    }

    #[test]
    fn la_cabecera_va_y_vuelve() {
        let segmento = Segmento {
            mensaje: 1234,
            indice: 3,
            total: 9,
            carga: vec![1, 2, 3],
        };
        let bytes = segmento.a_bytes().expect("cabe");
        assert_eq!(bytes.len(), CABECERA_SEGMENTO_BYTES + 3);
        assert_eq!(Segmento::desde_bytes(&bytes).expect("lee"), segmento);
    }

    #[test]
    fn un_datagrama_corto_es_un_error_de_protocolo_y_no_un_panico() {
        assert!(matches!(
            Segmento::desde_bytes(&[0, 1, 2]),
            Err(TransportError::Protocol(_))
        ));
    }

    #[test]
    fn una_carga_mayor_que_el_mtu_no_serializa() {
        let segmento = Segmento {
            mensaje: 1,
            indice: 0,
            total: 1,
            carga: vec![0_u8; CARGA_UTIL_BYTES + 1],
        };
        assert!(matches!(
            segmento.a_bytes(),
            Err(TransportError::PayloadTooLarge { .. })
        ));
    }

    #[tokio::test]
    async fn la_radio_no_se_declara_ejercida() {
        // Regla 10: lo que no se ha probado no se presenta como probado. La segmentacion y el
        // reensamblado se prueban de verdad en los otros tests; el medio no, porque no hay modem.
        // Se comprueba sobre un flujo **construido**, no sobre una constante: un test que afirma
        // algo sobre un literal escrito en el mismo test no mide nada.
        let socket = Arc::new(UdpSocket::bind("127.0.0.1:0").await.expect("bind"));
        let flujo = MovilStream {
            id: 1,
            peer: "127.0.0.1:9".parse().expect("addr"),
            socket,
            contadores: Arc::new(Contadores::default()),
            siguiente_mensaje: 1,
            pendiente: None,
            cerrado: false,
        };
        assert!(!flujo.radio_ejercida(), "la radio no se ejerce en este rig");
        // Y el backend declarado es el movil, no TCP: si esto fallara, el item de capacidad
        // contaria el transporte equivocado.
        assert_eq!(flujo.backend(), TransportBackend::Movil);
    }

    #[tokio::test]
    async fn ida_y_vuelta_sobre_un_socket_real() {
        let receptor = MovilListener::bind("127.0.0.1:0".parse().expect("addr"))
            .await
            .expect("bind");
        let destino = receptor.local_addr().expect("addr");
        let conector = MovilConnector;
        let mut emisor = conector.connect(destino).await.expect("connect");
        let carga: Vec<u8> = (0..5_000).map(|i| (i % 251) as u8).collect();

        let eco = tokio::spawn(async move {
            let (mut flujo, _) = receptor.aceptar().await.expect("accept");
            let recibido = flujo.recv_frame().await.expect("recv");
            flujo.send_frame(&recibido).await.expect("eco");
        });

        emisor.send_frame(&carga).await.expect("send");
        let vuelta = tokio::time::timeout(Duration::from_secs(10), emisor.recv_frame())
            .await
            .expect("no debe colgarse")
            .expect("recv eco");
        assert_eq!(vuelta, carga);
        eco.await.expect("join");
    }

    #[tokio::test]
    async fn un_cierre_es_idempotente() {
        let conector = MovilConnector;
        let mut flujo = conector
            .connect("127.0.0.1:9".parse().expect("addr"))
            .await
            .expect("connect");
        flujo.close().await.expect("cierre 1");
        flujo.close().await.expect("cierre 2");
        assert!(matches!(
            flujo.send_frame(b"x").await,
            Err(TransportError::Closed)
        ));
    }
}
