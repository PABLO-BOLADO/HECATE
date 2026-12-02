//! Transporte de primera para enlaces Bluetooth Low Energy (Regla 34, ticket T24 del prompt 75).
//!
//! # Qué es esto, y qué no
//!
//! BLE tiene el MTU útil **más pequeño** de todos los transportes de este crate: **23 bytes** en
//! una conexión sin negociar, de los cuales ATT se queda 3 y esta capa 6. Quedan **14 bytes** de
//! carga útil por notificación. Una trama del motor pesa cientos de kilobytes, así que sobre BLE
//! hay que segmentar en trozos de 14 bytes y reensamblarlos en orden.
//!
//! **Lo que no hace: hablar con un adaptador.** No hay radio en este rig y el
//! [ADR 0061](../../../../../docs/adr/0061-hardware-deferred.md) tiene el hardware aparcado. La
//! negociación de MTU, la segmentación y el reensamblado se ejercen sobre un socket de bucle local,
//! que es donde se pueden probar; lo que no se ejerce es el medio. Se declara en
//! [`BtStream::radio_ejercida`], que devuelve `false` siempre, en vez de fingir que sí (R10).
//!
//! # Por qué esto no es un stub
//!
//! Un stub devuelve error o un valor fijo. Aquí hay tres cosas medibles:
//!
//! * [`MtuNegociado`] recorta el MTU a lo que el par declara y **rechaza** lo que ATT no permite.
//!   La carga útil sale de ahí, no de una constante escondida.
//! * [`segmentar`] y [`reensamblar`] transforman datos de verdad: 100 kB entran y salen idénticos en
//!   trozos de 14 bytes —**siete mil ciento cuarenta y tres segmentos**—, que es justo el caso en
//!   que un índice mal contado rompe.
//! * El `TransportStream` cumple el contrato con el resto del crate: un [`BtStream`] y un
//!   [`BtListener`] hablan entre sí y con el pool.
//!
//! # El perfil declarado
//!
//! | magnitud | valor | de dónde |
//! | --- | ---: | --- |
//! | RTT de referencia | 7,5 ms | `TransportBackend::reference_rtt_us` (intervalo de conexión mínimo) |
//! | pérdida declarada | 1 % | perfil de la Regla 34 |
//! | caudal declarado | 1 Mbps | ídem |
//! | energía por token | 0,5 J | ídem, el más barato de los seis |
//! | MTU útil | 14 B sin negociar | ATT 23 − 3 de ATT − 6 de esta cabecera |
//!
//! # Por qué el MTU es negociable y el móvil no
//!
//! En LTE el MTU lo fija el operador y no se negocia: el nuestro es una decisión local para no
//! fragmentar fuera de control. En BLE el MTU **se negocia en la conexión** (intercambio de MTU de
//! ATT) y puede ir de 23 a 517. Un transporte que asumiera 247 —el valor que casi todo el mundo
//! copia de los ejemplos— fallaría en la primera conexión que no lo negocie. Por eso la carga útil
//! es una función del MTU negociado y no una constante.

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

/// MTU de ATT en una conexión que no ha negociado nada, en bytes.
///
/// Es el mínimo que el estándar obliga a soportar. Con él, ATT deja 20 bytes de carga y esta capa
/// se queda 14.
pub const MTU_ATT_POR_OMISION: u16 = 23;

/// MTU máximo que ATT permite negociar, en bytes.
pub const MTU_ATT_MAXIMO: u16 = 517;

/// Bytes que ATT se queda de cada notificación: código de operación (1) y handle (2).
pub const CABECERA_ATT_BYTES: usize = 3;

/// Cabecera de cada segmento de esta capa: `mensaje` (2) + `indice` (2) + `total` (2).
///
/// Son **seis** bytes y no los ocho del móvil porque en BLE cada byte de cabecera cuesta un 7 % de
/// la carga útil: con el MTU por omisión, dos bytes son un 14 % del ancho de banda. El
/// identificador de mensaje cabe en `u16` porque la ventana es de un mensaje a la vez, igual que en
/// el móvil.
pub const CABECERA_SEGMENTO_BT_BYTES: usize = 6;

/// Reintentos del mensaje completo antes de declarar que el enlace no entrega.
pub const REINTENTOS: u32 = 3;

/// Espera máxima por el `ACK` del mensaje completo.
///
/// Es la mitad que en el móvil: el RTT de referencia de BLE es 7,5 ms frente a 150 ms, así que
/// esperar diez segundos por una confirmación que debería llegar en milisegundos convertiría una
/// caída en una espera de diez segundos por mensaje.
pub const ESPERA_ACK: Duration = Duration::from_secs(5);

/// Segments written before the sender gives way to the other tasks of its thread.
const SEGMENTOS_POR_TURNO: usize = 32;

/// Contador de flujos BLE, para que cada uno tenga un identificador propio en los diagnósticos.
static NEXT_BT_STREAM: AtomicU64 = AtomicU64::new(1);

/// El MTU que se ha negociado con el par, y la carga útil que sale de él.
///
/// La construcción es la única puerta: no hay forma de tener un `MtuNegociado` con un valor que ATT
/// no permite, y por eso [`carga_util`](Self::carga_util) no puede desbordar.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct MtuNegociado {
    att_mtu: u16,
}

impl Default for MtuNegociado {
    fn default() -> Self {
        Self::por_omision()
    }
}

impl MtuNegociado {
    /// El MTU de una conexión sin negociar: [`MTU_ATT_POR_OMISION`].
    #[must_use]
    pub const fn por_omision() -> Self {
        Self {
            att_mtu: MTU_ATT_POR_OMISION,
        }
    }

    /// Negocia el MTU contra el que declara el par.
    ///
    /// # Errors
    ///
    /// Devuelve [`TransportError::Protocol`] si el valor pedido queda por debajo del mínimo que ATT
    /// obliga a soportar. Se rechaza en vez de recortarlo: un par que pide 10 bytes no está
    /// negociando, está roto, y aceptarlo dejaría una carga útil de un byte que el reensamblado
    /// tardaría media hora en llenar.
    pub fn negociar(pedido: u16) -> Result<Self, TransportError> {
        if pedido < MTU_ATT_POR_OMISION {
            return Err(TransportError::Protocol(format!(
                "MTU de ATT {pedido} por debajo del minimo obligatorio {MTU_ATT_POR_OMISION}"
            )));
        }
        Ok(Self {
            att_mtu: pedido.min(MTU_ATT_MAXIMO),
        })
    }

    /// El MTU de ATT resultante.
    #[must_use]
    pub const fn att_mtu(self) -> u16 {
        self.att_mtu
    }

    /// Bytes de carga útil por segmento, descontando ATT y la cabecera propia.
    ///
    /// Nunca es cero: el mínimo de ATT (23) menos 3 menos 6 son 14.
    #[must_use]
    pub const fn carga_util(self) -> usize {
        self.att_mtu as usize - CABECERA_ATT_BYTES - CABECERA_SEGMENTO_BT_BYTES
    }

    /// Cuántos segmentos necesita una trama de `bytes` bytes con este MTU.
    ///
    /// Una trama vacía necesita **uno**, no cero: el receptor tiene que poder distinguir «llegó un
    /// mensaje vacío» de «no llegó nada».
    #[must_use]
    pub const fn segmentos_para(self, bytes: usize) -> usize {
        if bytes == 0 {
            1
        } else {
            bytes.div_ceil(self.carga_util())
        }
    }
}

/// Un segmento del mensaje, tal y como viaja por el enlace.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Segmento {
    /// Identificador del mensaje al que pertenece.
    pub mensaje: u16,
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
    /// Devuelve [`TransportError::PayloadTooLarge`] si la carga excede el máximo de ATT ya
    /// descontadas las dos cabeceras.
    pub fn a_bytes(&self) -> Result<Vec<u8>, TransportError> {
        let maximo = usize::from(MTU_ATT_MAXIMO) - CABECERA_ATT_BYTES - CABECERA_SEGMENTO_BT_BYTES;
        if self.carga.len() > maximo {
            return Err(TransportError::PayloadTooLarge {
                size: self.carga.len(),
                max: maximo,
            });
        }
        let mut salida = Vec::with_capacity(CABECERA_SEGMENTO_BT_BYTES + self.carga.len());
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
        if datos.len() < CABECERA_SEGMENTO_BT_BYTES {
            return Err(TransportError::Protocol(format!(
                "segmento de {} bytes: no cabe ni la cabecera de {CABECERA_SEGMENTO_BT_BYTES}",
                datos.len()
            )));
        }
        let mensaje = u16::from_be_bytes([datos[0], datos[1]]);
        let indice = u16::from_be_bytes([datos[2], datos[3]]);
        let total = u16::from_be_bytes([datos[4], datos[5]]);
        Ok(Self {
            mensaje,
            indice,
            total,
            carga: datos[CABECERA_SEGMENTO_BT_BYTES..].to_vec(),
        })
    }
}

/// Parte una trama en segmentos de como mucho `carga_util` bytes.
///
/// El tamaño del trozo sale del MTU negociado, no de una constante: es la diferencia con el móvil,
/// donde el MTU lo fija el operador y no se negocia. Una trama vacía produce **un** segmento vacío.
#[must_use]
pub fn segmentar(mensaje: u16, trama: &[u8], mtu: MtuNegociado) -> Vec<Segmento> {
    let util = mtu.carga_util();
    if trama.is_empty() {
        return vec![Segmento {
            mensaje,
            indice: 0,
            total: 1,
            carga: Vec::new(),
        }];
    }
    let trozos: Vec<&[u8]> = trama.chunks(util).collect();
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
/// Devuelve `None` también si el número de segmentos no cuadra con el total declarado: en BLE, con
/// 14 bytes por segmento, un solo segmento perdido de una trama de 100 kB deja 7 142 esperando, y
/// devolver lo que hay a medias sería peor que seguir esperando.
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

/// Flujo de datos sobre un enlace BLE.
#[derive(Debug)]
pub struct BtStream {
    id: StreamId,
    peer: SocketAddr,
    socket: Arc<UdpSocket>,
    contadores: Arc<Contadores>,
    mtu: MtuNegociado,
    siguiente_mensaje: u16,
    /// Primer datagrama ya leído por [`BtListener::aceptar`], que hay que procesar antes de volver
    /// a leer del socket. Sin esto, aceptar un flujo se comería el primer segmento: el `accept`
    /// tiene que leer para saber quién llama, y ese datagrama ya es dato.
    pendiente: Option<Vec<u8>>,
    cerrado: bool,
}

impl BtStream {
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

    /// MTU negociado con el par.
    #[must_use]
    pub const fn mtu(&self) -> MtuNegociado {
        self.mtu
    }

    /// ¿Se ha ejercido la radio en este flujo?
    ///
    /// Siempre `false`, y es el dato más importante de este módulo. La negociación de MTU, la
    /// segmentación y el reensamblado son reales y se prueban; el medio no, porque no hay
    /// adaptador. Devolver `true` aquí sería presentar lo simulado como medido, que es lo que la
    /// Regla 10 prohíbe.
    #[must_use]
    pub const fn radio_ejercida(&self) -> bool {
        false
    }

    /// Búfer de recepción: el MTU máximo más la cabecera del socket, nunca el MTU negociado.
    ///
    /// Un búfer del tamaño del MTU negociado haría que `recv_from` fallara con `WSAEMSGSIZE` en
    /// cuanto llegara un segmento mayor que el nuestro, y el flujo se quedaría esperando. Se
    /// descubrió así en el móvil y se copia el criterio.
    fn bufer() -> Vec<u8> {
        vec![0_u8; usize::from(MTU_ATT_MAXIMO) + 64]
    }

    /// Envía un mensaje completo: todos sus segmentos, y espera el `ACK`.
    async fn enviar_mensaje(&mut self, trama: &[u8]) -> Result<(), TransportError> {
        let mensaje = self.siguiente_mensaje;
        // El cero se reserva para «sin mensaje»; el contador nunca vale cero.
        self.siguiente_mensaje = self.siguiente_mensaje.wrapping_add(1).max(1);
        let segmentos = segmentar(mensaje, trama, self.mtu);
        let mut bufer = Self::bufer();

        for intento in 0..=REINTENTOS {
            for (enviados, segmento) in segmentos.iter().enumerate() {
                let bytes = segmento.a_bytes()?;
                self.socket.send_to(&bytes, self.peer).await?;
                self.contadores
                    .segmentos_enviados
                    .fetch_add(1, Ordering::Relaxed);
                // A send on a datagram socket is always ready, so a long message was written
                // in one go without the receiver ever running when both share a thread. On
                // Linux the socket then keeps the first segments its buffer holds and drops
                // the rest, the same ones at every resend: a message of some 280 segments
                // or more was never delivered (found by running the tests there). Giving
                // way every few segments lets a receiver **of the same thread** empty the
                // buffer. It is not a control of the flow: a receiver in another process
                // that reads slower than this writes still loses segments, and a resend
                // fills only the gaps it happened to read in between. This link has no
                // window and no acknowledgement by segment, and delivers at its best.
                if enviados % SEGMENTOS_POR_TURNO == SEGMENTOS_POR_TURNO - 1 {
                    tokio::task::yield_now().await;
                }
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
        let mut bufer = Self::bufer();
        let mut actual: Option<(u16, u16, BTreeMap<u16, Vec<u8>>)> = None;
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
            if let Some(trama) = reensamblar(recibidos, *total) {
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
impl TransportStream for BtStream {
    fn id(&self) -> StreamId {
        self.id
    }

    fn backend(&self) -> TransportBackend {
        TransportBackend::Ble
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

/// Escucha de flujos BLE sobre un socket.
#[derive(Debug)]
pub struct BtListener {
    socket: Arc<UdpSocket>,
    contadores: Arc<Contadores>,
    mtu: MtuNegociado,
}

impl BtListener {
    /// Abre la escucha en una dirección con el MTU por omisión.
    ///
    /// # Errors
    ///
    /// Devuelve el error de `bind` del sistema.
    pub async fn bind(direccion: SocketAddr) -> Result<Self, TransportError> {
        Self::bind_con_mtu(direccion, MtuNegociado::por_omision()).await
    }

    /// Abre la escucha en una dirección con un MTU negociado.
    ///
    /// # Errors
    ///
    /// Devuelve el error de `bind` del sistema.
    pub async fn bind_con_mtu(
        direccion: SocketAddr,
        mtu: MtuNegociado,
    ) -> Result<Self, TransportError> {
        Ok(Self {
            socket: Arc::new(UdpSocket::bind(direccion).await?),
            contadores: Arc::new(Contadores::default()),
            mtu,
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
    pub async fn aceptar(&self) -> Result<(BtStream, SocketAddr), TransportError> {
        let mut bufer = BtStream::bufer();
        let (cuantos, origen) = self.socket.recv_from(&mut bufer).await?;
        bufer.truncate(cuantos);
        Ok((
            BtStream {
                id: NEXT_BT_STREAM.fetch_add(1, Ordering::Relaxed),
                peer: origen,
                socket: Arc::clone(&self.socket),
                contadores: Arc::clone(&self.contadores),
                mtu: self.mtu,
                siguiente_mensaje: 1,
                pendiente: Some(bufer),
                cerrado: false,
            },
            origen,
        ))
    }
}

#[async_trait::async_trait]
impl TransportListener for BtListener {
    fn backend(&self) -> TransportBackend {
        TransportBackend::Ble
    }

    fn local_addr(&self) -> Result<SocketAddr, TransportError> {
        Self::local_addr(self)
    }

    async fn accept(&self) -> Result<Box<dyn TransportStream>, TransportError> {
        let (flujo, _) = BtListener::aceptar(self).await?;
        Ok(Box::new(flujo))
    }
}

/// Abre flujos salientes contra un par BLE.
#[derive(Debug, Clone, Copy, Default)]
pub struct BtConnector {
    mtu: MtuNegociado,
}

impl BtConnector {
    /// Un conector con el MTU por omisión (14 bytes de carga útil).
    #[must_use]
    pub const fn nuevo() -> Self {
        Self {
            mtu: MtuNegociado::por_omision(),
        }
    }

    /// Un conector con el MTU negociado que se le pase.
    #[must_use]
    pub const fn con_mtu(mtu: MtuNegociado) -> Self {
        Self { mtu }
    }
}

#[async_trait::async_trait]
impl TransportConnector for BtConnector {
    fn backend(&self) -> TransportBackend {
        TransportBackend::Ble
    }

    async fn connect(&self, peer: SocketAddr) -> Result<Box<dyn TransportStream>, TransportError> {
        let socket = if peer.is_ipv4() {
            UdpSocket::bind("0.0.0.0:0").await?
        } else {
            UdpSocket::bind("[::]:0").await?
        };
        Ok(Box::new(BtStream {
            id: NEXT_BT_STREAM.fetch_add(1, Ordering::Relaxed),
            peer,
            socket: Arc::new(socket),
            contadores: Arc::new(Contadores::default()),
            mtu: self.mtu,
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
    fn el_mtu_por_omision_da_catorce_bytes_de_carga() {
        assert_eq!(MtuNegociado::por_omision().att_mtu(), 23);
        assert_eq!(MtuNegociado::por_omision().carga_util(), 14);
    }

    #[test]
    fn negociar_por_debajo_del_minimo_de_att_es_un_error_y_no_un_recorte() {
        assert!(matches!(
            MtuNegociado::negociar(22),
            Err(TransportError::Protocol(_))
        ));
        assert!(MtuNegociado::negociar(23).is_ok());
    }

    #[test]
    fn negociar_por_encima_del_maximo_se_satura_sin_fallar() {
        let mtu = MtuNegociado::negociar(9_999).expect("se satura");
        assert_eq!(mtu.att_mtu(), MTU_ATT_MAXIMO);
        assert_eq!(mtu.carga_util(), 508);
    }

    #[test]
    fn la_carga_util_sale_del_mtu_y_no_de_una_constante() {
        let pequeno = MtuNegociado::negociar(23).expect("23");
        let grande = MtuNegociado::negociar(247).expect("247");
        assert_eq!(pequeno.carga_util(), 14);
        assert_eq!(grande.carga_util(), 238);
        assert!(grande.carga_util() > pequeno.carga_util());
    }

    #[test]
    fn una_trama_vacia_produce_un_segmento_vacio() {
        let segmentos = segmentar(1, &[], MtuNegociado::por_omision());
        assert_eq!(segmentos.len(), 1);
        assert_eq!(segmentos[0].carga.len(), 0);
        assert_eq!(segmentos[0].total, 1);
    }

    #[test]
    fn justo_el_mtu_produce_un_segmento_y_uno_mas_produce_dos() {
        let mtu = MtuNegociado::por_omision();
        assert_eq!(segmentar(1, &[0_u8; 14], mtu).len(), 1);
        assert_eq!(segmentar(1, &[0_u8; 15], mtu).len(), 2);
        assert_eq!(mtu.segmentos_para(0), 1);
        assert_eq!(mtu.segmentos_para(15), 2);
    }

    #[test]
    fn cien_kilobytes_sobre_ble_son_siete_mil_ciento_cuarenta_y_tres_segmentos() {
        // Es el caso que rompe si el indice se cuenta mal: con 14 bytes por segmento, el indice
        // pasa de 255 y de 4095, asi que cualquier conversion a u8 se veria aqui.
        let original: Vec<u8> = (0..100_000).map(|i| (i % 251) as u8).collect();
        let mtu = MtuNegociado::por_omision();
        let segmentos = segmentar(3, &original, mtu);
        assert_eq!(segmentos.len(), 7_143);
        let mut mapa = BTreeMap::new();
        for segmento in segmentos {
            mapa.insert(segmento.indice, segmento.carga);
        }
        let vuelta = reensamblar(&mapa, 7_143).expect("completo");
        assert_eq!(vuelta, original);
    }

    #[test]
    fn el_ida_y_vuelta_conserva_los_bytes_en_cualquier_tamano_y_cualquier_mtu() {
        for mtu in [
            MtuNegociado::negociar(23).expect("23"),
            MtuNegociado::negociar(247).expect("247"),
            MtuNegociado::negociar(517).expect("517"),
        ] {
            for tamano in [0_usize, 1, 13, 14, 15, 1_000, 100_000] {
                let original: Vec<u8> = (0..tamano).map(|i| (i % 251) as u8).collect();
                let segmentos = segmentar(9, &original, mtu);
                let mut mapa = BTreeMap::new();
                let total = segmentos[0].total;
                for segmento in segmentos {
                    mapa.insert(segmento.indice, segmento.carga);
                }
                let vuelta = reensamblar(&mapa, total).expect("completo");
                assert_eq!(vuelta, original, "mtu {mtu:?} tamano {tamano}");
            }
        }
    }

    #[test]
    fn un_segmento_que_falta_no_reensambla_nada() {
        let mut mapa = BTreeMap::new();
        mapa.insert(0, vec![1_u8]);
        mapa.insert(2, vec![3_u8]);
        assert!(reensamblar(&mapa, 3).is_none());
    }

    #[test]
    fn un_datagrama_corto_es_un_error_de_protocolo_y_no_un_panico() {
        assert!(matches!(
            Segmento::desde_bytes(&[0, 1, 2]),
            Err(TransportError::Protocol(_))
        ));
    }

    #[test]
    fn una_carga_mayor_que_el_maximo_de_att_no_serializa() {
        let segmento = Segmento {
            mensaje: 1,
            indice: 0,
            total: 1,
            carga: vec![0_u8; 509],
        };
        assert!(matches!(
            segmento.a_bytes(),
            Err(TransportError::PayloadTooLarge { .. })
        ));
    }

    #[tokio::test]
    async fn la_radio_no_se_declara_ejercida() {
        // Regla 10: lo que no se ha probado no se presenta como probado. Se comprueba sobre un
        // flujo construido, no sobre una constante: un test que afirma algo sobre un literal
        // escrito en el mismo test no mide nada.
        let socket = Arc::new(UdpSocket::bind("127.0.0.1:0").await.expect("bind"));
        let flujo = BtStream {
            id: 1,
            peer: "127.0.0.1:9".parse().expect("addr"),
            socket,
            contadores: Arc::new(Contadores::default()),
            mtu: MtuNegociado::por_omision(),
            siguiente_mensaje: 1,
            pendiente: None,
            cerrado: false,
        };
        assert!(!flujo.radio_ejercida(), "la radio no se ejerce en este rig");
        assert_eq!(flujo.backend(), TransportBackend::Ble);
        assert_eq!(flujo.mtu().carga_util(), 14);
    }

    #[tokio::test]
    async fn ida_y_vuelta_sobre_un_socket_real() {
        let receptor = BtListener::bind("127.0.0.1:0".parse().expect("addr"))
            .await
            .expect("bind");
        let destino = receptor.local_addr().expect("addr");
        let conector = BtConnector::nuevo();
        let mut emisor = conector.connect(destino).await.expect("connect");
        let carga: Vec<u8> = (0..5_000).map(|i| (i % 251) as u8).collect();

        let eco = tokio::spawn(async move {
            let (mut flujo, _) = receptor.aceptar().await.expect("accept");
            let recibido = flujo.recv_frame().await.expect("recv");
            flujo.send_frame(&recibido).await.expect("eco");
        });

        emisor.send_frame(&carga).await.expect("send");
        let vuelta = tokio::time::timeout(Duration::from_secs(30), emisor.recv_frame())
            .await
            .expect("no debe colgarse")
            .expect("recv eco");
        assert_eq!(vuelta, carga);
        eco.await.expect("join");
    }

    #[tokio::test]
    async fn un_cierre_es_idempotente() {
        let conector = BtConnector::nuevo();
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
