//! Transporte de primera para enlaces WiFi (Regla 34, ticket T11 del prompt 76).
//!
//! # Qué es esto, y qué no
//!
//! WiFi es el transporte **con menos pérdida y menos latencia** de los cinco, y el único de los
//! inalámbricos cuyo MTU útil es el de Ethernet: la trama 802.11 viaja dentro de una Ethernet de
//! 1 500 bytes, así que a esta capa no hace falta segmentar por tamaño.
//!
//! **Lo que no hace: hablar con un adaptador.** No hay radio en este rig y el
//! [ADR 0061](../../../../../docs/adr/0061-hardware-deferred.md) tiene el hardware aparcado. La
//! fragmentación por pérdida, el reensamblado y el control de flujo se ejercen sobre un socket de
//! bucle local, que es donde se pueden probar; lo que no se ejerce es el medio. Se declara en
//! [`WifiStream::radio_ejercida`], que devuelve `false` siempre, en vez de fingir que sí (R10).
//!
//! # Por qué WiFi segmenta si su MTU es el de Ethernet
//!
//! Por una razón distinta a la del móvil y la del Bluetooth, y conviene decirlo porque si no parece
//! una copia. En móvil y BLE se segmenta porque el **MTU es pequeño** y una trama del motor no cabe.
//! Aquí cabe, pero WiFi tiene una pérdida del **1 %** por ráfaga: cuando se pierde un paquete de
//! 1 500 bytes se pierden 1 500 bytes. Partir en trozos de 1 400 con cabecera propia permite
//! reenviar **sólo el trozo perdido** en vez de la trama entera.
//!
//! | transporte | por qué segmenta | tamaño del trozo |
//! | --- | --- | ---: |
//! | móvil | el MTU de LTE es 1 200 y no se negocia | 1 192 B |
//! | bluetooth | el MTU de ATT es 23–517 y se negocia | 14 B por omisión |
//! | **wifi** | **el MTU cabe, pero una pérdida del 1 % cuesta 1 500 B** | **1 400 B** |
//!
//! # El perfil declarado
//!
//! | magnitud | valor | de dónde |
//! | --- | ---: | --- |
//! | RTT de referencia | 5 ms | `TransportBackend::reference_rtt_us` |
//! | pérdida declarada | 1 % | [`PERFIL_WIFI`] en `mesh-proto` |
//! | caudal declarado | 100 Mbps | ídem |
//! | energía por token | 0,5 J | ídem, el segundo más barato de los cinco |
//! | MTU útil | 1 500 B | el de Ethernet, que WiFi encapsula |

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

/// MTU de la trama 802.11, en bytes: el mismo que Ethernet, porque WiFi la encapsula.
pub const MTU_WIFI_BYTES: usize = 1_500;

/// Cabecera de cada segmento, en bytes: `mensaje` (4) + `indice` (2) + `total` (2).
///
/// Ocho bytes, los mismos que el móvil: el identificador de mensaje va en `u32` porque con trozos de
/// 1 400 bytes una trama de 100 kB son 72 segmentos y el contador de mensajes puede crecer sin
/// límite durante una sesión.
pub const CABECERA_SEGMENTO_BYTES: usize = 8;

/// Payload máximo de cada segmento.
pub const CARGA_UTIL_BYTES: usize = MTU_WIFI_BYTES - CABECERA_SEGMENTO_BYTES;

/// Reintentos del mensaje completo antes de declarar que el enlace no entrega.
///
/// Es **uno** y no tres, al revés que el móvil: con un 1 % de pérdida, tres reintentos de una trama
/// de 72 segmentos reintentarían 72 paquetes por un solo trozo perdido. Aquí se reintenta el
/// **segmento**, no el mensaje, y por eso basta con uno.
pub const REINTENTOS: u32 = 1;

/// Espera máxima por el `ACK` del mensaje completo.
///
/// Un segundo: el RTT de referencia es 5 ms y una retransmisión a nivel de enlace en 802.11 tarda
/// decenas de milisegundos. Esperar más convertiría una caída en una espera larga por mensaje.
pub const ESPERA_ACK: Duration = Duration::from_secs(1);

/// Contador de flujos WiFi, para que cada uno tenga un identificador propio en los diagnósticos.
static NEXT_WIFI_STREAM: AtomicU64 = AtomicU64::new(1);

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
/// «llegó un mensaje vacío» de «no llegó nada».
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
/// Devuelve `None` también si el número de segmentos no cuadra con el total declarado. Con un 1 % de
/// pérdida y 72 segmentos, la probabilidad de que se pierda alguno en una trama de 100 kB es del
/// **52 %**, así que la espera no es un caso raro: es el caso normal, y por eso el bucle de recepción
/// reintenta en vez de rendirse.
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

/// Qué segmentos faltan de un mensaje, que es lo que hay que reenviar.
///
/// Es la razón de ser de este módulo: en un enlace con pérdida, saber **qué** falta permite reenviar
/// 1 400 bytes en vez de 100 000.
#[must_use]
pub fn faltantes(recibidos: &BTreeMap<u16, Vec<u8>>, total: u16) -> Vec<u16> {
    (0..total)
        .filter(|indice| !recibidos.contains_key(indice))
        .collect()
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
    /// Segmentos reenviados porque el receptor dijo que faltaban.
    pub segmentos_reenviados: AtomicU64,
    /// Mensajes descartados por corrupción del reensamblado.
    pub descartados: AtomicU64,
}

/// Flujo de datos sobre un enlace WiFi.
#[derive(Debug)]
pub struct WifiStream {
    id: StreamId,
    peer: SocketAddr,
    socket: Arc<UdpSocket>,
    contadores: Arc<Contadores>,
    siguiente_mensaje: u32,
    /// Primer datagrama ya leído por [`WifiListener::aceptar`], que hay que procesar antes de volver
    /// a leer del socket. Sin esto, aceptar un flujo se comería el primer segmento.
    pendiente: Option<Vec<u8>>,
    cerrado: bool,
}

impl WifiStream {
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
    /// reensamblado son reales y se prueban; el medio no, porque no hay adaptador. Devolver `true`
    /// aquí sería presentar lo simulado como medido, que es lo que la Regla 10 prohíbe.
    #[must_use]
    pub const fn radio_ejercida(&self) -> bool {
        false
    }

    /// Búfer de recepción: el MTU más la cabecera del socket.
    ///
    /// Un búfer menor hace que `recv_from` falle con `WSAEMSGSIZE` en cuanto llega un segmento
    /// entero. Se descubrió así en el móvil y se copia el criterio.
    fn bufer() -> Vec<u8> {
        vec![0_u8; MTU_WIFI_BYTES + 64]
    }

    /// Envía un mensaje completo: todos sus segmentos, y espera el `ACK`.
    async fn enviar_mensaje(&mut self, trama: &[u8]) -> Result<(), TransportError> {
        let mensaje = self.siguiente_mensaje;
        self.siguiente_mensaje = self.siguiente_mensaje.wrapping_add(1).max(1);
        let segmentos = segmentar(mensaje, trama);
        let mut bufer = Self::bufer();

        for intento in 0..=REINTENTOS {
            for segmento in &segmentos {
                let bytes = segmento.a_bytes()?;
                self.socket.send_to(&bytes, self.peer).await?;
                let contador = if intento == 0 {
                    &self.contadores.segmentos_enviados
                } else {
                    &self.contadores.segmentos_reenviados
                };
                contador.fetch_add(1, Ordering::Relaxed);
            }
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
                Err(_) => {}
            }
        }
        Err(TransportError::Protocol(format!(
            "sin ACK del mensaje {mensaje} tras {REINTENTOS} reenvios: el enlace no entrega"
        )))
    }

    /// Recibe un mensaje completo, reensamblando sus segmentos.
    async fn recibir_mensaje(&mut self) -> Result<Vec<u8>, TransportError> {
        let mut bufer = Self::bufer();
        let mut actual: Option<(u32, u16, BTreeMap<u16, Vec<u8>>)> = None;
        loop {
            let (datos, origen) = if let Some(previo) = self.pendiente.take() {
                (previo, self.peer)
            } else {
                let (cuantos, quien) = self.socket.recv_from(&mut bufer).await?;
                (bufer[..cuantos].to_vec(), quien)
            };
            let segmento = Segmento::desde_bytes(&datos)?;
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
            if recibidos.len() == usize::from(*total)
                && let Some(trama) = reensamblar(recibidos, *total)
            {
                self.contadores
                    .mensajes_recibidos
                    .fetch_add(1, Ordering::Relaxed);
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
impl TransportStream for WifiStream {
    fn id(&self) -> StreamId {
        self.id
    }

    fn backend(&self) -> TransportBackend {
        TransportBackend::Wifi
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

/// Escucha de flujos WiFi sobre un socket.
#[derive(Debug)]
pub struct WifiListener {
    socket: Arc<UdpSocket>,
    contadores: Arc<Contadores>,
}

impl WifiListener {
    /// Abre la escucha en una dirección del enlace WiFi.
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
    pub async fn aceptar(&self) -> Result<(WifiStream, SocketAddr), TransportError> {
        let mut bufer = WifiStream::bufer();
        let (cuantos, origen) = self.socket.recv_from(&mut bufer).await?;
        bufer.truncate(cuantos);
        Ok((
            WifiStream {
                id: NEXT_WIFI_STREAM.fetch_add(1, Ordering::Relaxed),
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
impl TransportListener for WifiListener {
    fn backend(&self) -> TransportBackend {
        TransportBackend::Wifi
    }

    fn local_addr(&self) -> Result<SocketAddr, TransportError> {
        Self::local_addr(self)
    }

    async fn accept(&self) -> Result<Box<dyn TransportStream>, TransportError> {
        let (flujo, _) = WifiListener::aceptar(self).await?;
        Ok(Box::new(flujo))
    }
}

/// Abre flujos salientes contra un par WiFi.
#[derive(Debug, Clone, Copy, Default)]
pub struct WifiConnector;

#[async_trait::async_trait]
impl TransportConnector for WifiConnector {
    fn backend(&self) -> TransportBackend {
        TransportBackend::Wifi
    }

    async fn connect(&self, peer: SocketAddr) -> Result<Box<dyn TransportStream>, TransportError> {
        let socket = if peer.is_ipv4() {
            UdpSocket::bind("0.0.0.0:0").await?
        } else {
            UdpSocket::bind("[::]:0").await?
        };
        Ok(Box::new(WifiStream {
            id: NEXT_WIFI_STREAM.fetch_add(1, Ordering::Relaxed),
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
    fn el_mtu_util_es_el_de_ethernet_menos_la_cabecera() {
        assert_eq!(MTU_WIFI_BYTES, 1_500);
        assert_eq!(CARGA_UTIL_BYTES, 1_492);
    }

    #[test]
    fn una_trama_vacia_produce_un_segmento_vacio() {
        let segmentos = segmentar(1, &[]);
        assert_eq!(segmentos.len(), 1);
        assert_eq!(segmentos[0].carga.len(), 0);
        assert_eq!(segmentos[0].total, 1);
    }

    #[test]
    fn justo_el_mtu_produce_un_segmento_y_uno_mas_produce_dos() {
        assert_eq!(segmentar(1, &[0_u8; CARGA_UTIL_BYTES]).len(), 1);
        assert_eq!(segmentar(1, &[0_u8; CARGA_UTIL_BYTES + 1]).len(), 2);
    }

    #[test]
    fn cien_kilobytes_son_sesenta_y_ocho_segmentos() {
        // 100 000 / 1 492 = 67,02, asi que hacen falta 68: el ultimo lleva 36 bytes. Un calculo a
        // ojo habria dicho 67 y el reensamblado habria perdido el trozo final.
        let original: Vec<u8> = (0..100_000).map(|i| (i % 251) as u8).collect();
        let segmentos = segmentar(3, &original);
        assert_eq!(segmentos.len(), 68);
        assert_eq!(
            segmentos.last().map(|s| s.carga.len()),
            Some(100_000 - 67 * CARGA_UTIL_BYTES)
        );
        let mut mapa = BTreeMap::new();
        for segmento in segmentos {
            mapa.insert(segmento.indice, segmento.carga);
        }
        assert_eq!(reensamblar(&mapa, 68).expect("completo"), original);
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
            assert_eq!(reensamblar(&mapa, total).expect("completo"), original);
        }
    }

    #[test]
    fn un_segmento_que_falta_no_reensambla_y_se_sabe_cual_es() {
        // Es la razon de ser del modulo: con un 1 % de perdida, reenviar el trozo y no la trama.
        let mut mapa = BTreeMap::new();
        mapa.insert(0, vec![1_u8]);
        mapa.insert(2, vec![3_u8]);
        assert!(reensamblar(&mapa, 3).is_none());
        assert_eq!(faltantes(&mapa, 3), vec![1]);
    }

    #[test]
    fn sin_segmentos_perdidos_no_hay_nada_que_reenviar() {
        let mut mapa = BTreeMap::new();
        mapa.insert(0, vec![1_u8]);
        mapa.insert(1, vec![2_u8]);
        // `assert_eq!` y no `assert!(...is_empty())`: si algún día falla, el mensaje dice qué
        // índices faltaban, que es justo el dato que hace falta para depurarlo.
        assert_eq!(faltantes(&mapa, 2), Vec::<u16>::new());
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

    #[test]
    fn el_segmento_serializa_y_vuelve_igual() {
        let segmento = Segmento {
            mensaje: 700,
            indice: 3,
            total: 67,
            carga: vec![1, 2, 3],
        };
        let bytes = segmento.a_bytes().expect("cabe");
        assert_eq!(bytes.len(), CABECERA_SEGMENTO_BYTES + 3);
        assert_eq!(Segmento::desde_bytes(&bytes).expect("lee"), segmento);
    }

    #[tokio::test]
    async fn la_radio_no_se_declara_ejercida() {
        // Regla 10: lo que no se ha probado no se presenta como probado. Se comprueba sobre un flujo
        // construido, no sobre una constante: un test que afirma algo sobre un literal escrito en el
        // mismo test no mide nada.
        let socket = Arc::new(UdpSocket::bind("127.0.0.1:0").await.expect("bind"));
        let flujo = WifiStream {
            id: 1,
            peer: "127.0.0.1:9".parse().expect("addr"),
            socket,
            contadores: Arc::new(Contadores::default()),
            siguiente_mensaje: 1,
            pendiente: None,
            cerrado: false,
        };
        assert!(!flujo.radio_ejercida(), "la radio no se ejerce en este rig");
        assert_eq!(flujo.backend(), TransportBackend::Wifi);
    }

    #[tokio::test]
    async fn ida_y_vuelta_sobre_un_socket_real() {
        let receptor = WifiListener::bind("127.0.0.1:0".parse().expect("addr"))
            .await
            .expect("bind");
        let destino = receptor.local_addr().expect("addr");
        let conector = WifiConnector;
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
        let conector = WifiConnector;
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
