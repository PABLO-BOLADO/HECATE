//! Pool de conexiones hacia los nodos vecinos, sobre la abstracción de flujos.
//!
//! Sin pool, cada salto del pipeline paga un *handshake* completo: en loopback ~0.1 ms, en una LAN
//! 1 GbE entre 0.3 y 0.6 ms. Con cuatro nodos son tres handshakes por petición; sobre un pipeline
//! de 6 ms eso es un 10-20 % del tiempo total. El pool reutiliza flujos ya establecidos y, en TCP,
//! activa `TCP_NODELAY` para que Nagle no retenga la trama esperando a más datos.
//!
//! Cada flujo sirve **una** petición a la vez y vuelve al pool solo después de leer la respuesta
//! completa, de modo que no puede haber respuestas cruzadas.
//!
//! # Qué cambia con QUIC, y qué no
//!
//! El pool guarda [`TransportStream`] en caché, no sockets. Con TCP eso es un socket por flujo, que
//! es lo que había. Con QUIC, [`crate::quic::QuicConnector::connect`] **no abre una conexión**: abre
//! un flujo nuevo sobre la conexión que ya existe con ese par, de modo que el *handshake* de TLS se
//! paga una vez por par y no una vez por petición.
//!
//! Eso **no** quiere decir que el pool gane algo con QUIC en el caso normal. Con TCP y una conexión
//! por petición tampoco hay bloqueo de cabeza de cola, porque cada petición tiene su propio socket.
//! La diferencia aparece a partir de [`IDLE_PER_PEER`] peticiones concurrentes contra el mismo par,
//! que es donde el pool deja de tener flujos en caché y empieza a abrir. Está medido en
//! `tests/quic_engine.rs` y en `docs/benchmarks/quic-stress.md`.

use std::collections::HashMap;
use std::net::SocketAddr;
use std::sync::Arc;

use tokio::sync::Mutex;

use crate::{
    error::WorkerError,
    frame::{Codec, Frame},
    transport::{TcpStreamConnector, TransportConnector, TransportStream},
};

/// Conexiones ociosas que se conservan por vecino.
pub const IDLE_PER_PEER: usize = 32;

/// Flujos ociosos por vecino.
///
/// Se nombra el tipo en vez de escribirlo dentro del `HashMap` porque el anidamiento —mapa de
/// vectores de objetos de trait— es elocuente para quien lo lee y ruidoso para `clippy`.
type IdleStreams = HashMap<SocketAddr, Vec<Box<dyn TransportStream>>>;

/// Pool de flujos por dirección de vecino.
///
/// El conector decide **cómo** se abre un flujo cuando no hay ninguno en caché; el pool decide
/// **cuándo**. Esa separación es lo que permite cambiar de transporte sin tocar el reenvío.
#[derive(Clone)]
pub struct PeerPool {
    inner: Arc<Mutex<IdleStreams>>,
    connector: Arc<dyn TransportConnector>,
    codec: Codec,
}

impl std::fmt::Debug for PeerPool {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        // `Box<dyn TransportStream>` no es `Debug`, y no debe serlo: el estado interno de un flujo
        // cifrado en un log es una fuga, no un diagnóstico. Se muestra lo que sirve para depurar.
        formatter
            .debug_struct("PeerPool")
            .field("backend", &self.connector.backend())
            .finish_non_exhaustive()
    }
}

impl Default for PeerPool {
    fn default() -> Self {
        Self::new()
    }
}

impl PeerPool {
    /// Crea un pool vacío sobre TCP, que es el transporte por omisión.
    #[must_use]
    pub fn new() -> Self {
        Self::with_connector(Arc::new(TcpStreamConnector))
    }

    /// Crea un pool vacío que abrirá sus flujos con `connector`.
    #[must_use]
    pub fn with_connector(connector: Arc<dyn TransportConnector>) -> Self {
        Self {
            inner: Arc::new(Mutex::new(HashMap::new())),
            connector,
            codec: Codec::Json,
        }
    }

    /// Escribe las tramas de reenvío con el códec dado.
    ///
    /// Sin esto, `--frame-codec` sólo afectaba al cliente de `bench` y el reenvío del enjambre
    /// seguía yendo en JSON: el códec existía y no se usaba donde hace falta. El códec de lectura
    /// es siempre automático ([`Frame::decode_auto`]), así que un par adelantado no rompe el
    /// mensaje.
    #[must_use]
    pub fn with_codec(mut self, codec: Codec) -> Self {
        self.codec = codec;
        self
    }

    /// Códec con el que el pool escribe los reenvíos.
    #[must_use]
    pub const fn codec(&self) -> Codec {
        self.codec
    }

    /// Backend con el que se abren los flujos nuevos.
    #[must_use]
    pub fn backend(&self) -> crate::TransportBackend {
        self.connector.backend()
    }

    /// Envía una trama a `peer` y devuelve la respuesta.
    ///
    /// Reutiliza un flujo del pool si existe. Si ese flujo está muerto (el vecino reinició el
    /// proceso), se descarta y se reintenta una vez con uno nuevo. El reenvío es idempotente: el
    /// mismo payload produce la misma salida, así que un reintento tras perder la respuesta no
    /// corrompe el resultado.
    ///
    /// # Errors
    /// Devuelve [`WorkerError::Peer`] si el vecino no responde o responde con error.
    pub async fn send(&self, peer: SocketAddr, request: &Frame) -> Result<Frame, WorkerError> {
        if let Some(mut stream) = self.checkout(peer).await
            && let Ok(response) = Self::exchange(&mut *stream, request, self.codec).await
        {
            self.checkin(peer, stream).await;
            return Ok(response);
        }
        // Sin flujo en el pool (o flujo muerto): se abre uno nuevo con el conector.
        let mut stream = self.connect(peer).await?;
        let response = Self::exchange(&mut *stream, request, self.codec).await?;
        self.checkin(peer, stream).await;
        Ok(response)
    }

    async fn exchange(
        stream: &mut dyn TransportStream,
        request: &Frame,
        codec: Codec,
    ) -> Result<Frame, WorkerError> {
        let bytes = request.encode_with(codec)?;
        stream
            .send_frame(&bytes)
            .await
            .map_err(|error| WorkerError::Peer {
                peer: stream
                    .peer()
                    .map_or_else(|| "flujo sin dirección".to_owned(), |peer| peer.to_string()),
                detail: format!("envío de trama: {error}"),
            })?;
        let response = stream
            .recv_frame()
            .await
            .map_err(|error| WorkerError::Peer {
                peer: stream
                    .peer()
                    .map_or_else(|| "flujo sin dirección".to_owned(), |peer| peer.to_string()),
                detail: format!("lectura de respuesta: {error}"),
            })?;
        Frame::decode_auto(&response)
    }

    async fn connect(&self, peer: SocketAddr) -> Result<Box<dyn TransportStream>, WorkerError> {
        self.connector
            .connect(peer)
            .await
            .map_err(|error| WorkerError::Peer {
                peer: peer.to_string(),
                detail: format!("no se pudo abrir un flujo: {error}"),
            })
    }

    async fn checkout(&self, peer: SocketAddr) -> Option<Box<dyn TransportStream>> {
        let mut guard = self.inner.lock().await;
        guard.get_mut(&peer)?.pop()
    }

    async fn checkin(&self, peer: SocketAddr, stream: Box<dyn TransportStream>) {
        let mut guard = self.inner.lock().await;
        let pool = guard.entry(peer).or_default();
        if pool.len() < IDLE_PER_PEER {
            pool.push(stream);
        }
    }

    /// Conexiones ociosas actuales hacia `peer` (telemetría y tests).
    pub async fn idle(&self, peer: SocketAddr) -> usize {
        let guard = self.inner.lock().await;
        guard.get(&peer).map_or(0, Vec::len)
    }

    /// Número de vecinos con conexiones ociosas.
    pub async fn peers(&self) -> usize {
        let guard = self.inner.lock().await;
        guard.values().filter(|pool| !pool.is_empty()).count()
    }

    /// Vacía el pool (al reconfigurar la topología).
    pub async fn clear(&self) {
        self.inner.lock().await.clear();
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
    use crate::frame::{HopHeader, Op};

    #[tokio::test]
    async fn idle_starts_empty() {
        let pool = PeerPool::new();
        let peer: SocketAddr = "127.0.0.1:1".parse().expect("addr");
        assert_eq!(pool.idle(peer).await, 0);
        assert_eq!(pool.peers().await, 0);
        pool.clear().await;
    }

    #[test]
    fn el_pool_escribe_json_si_nadie_dice_lo_contrario() {
        // El valor por omisión importa: encender el códec compacto sin querer cambiaría el cable
        // de todo el que use el pool, y un receptor que no lo entienda lo notaría como corrupción.
        assert_eq!(PeerPool::new().codec(), Codec::Json);
        assert_eq!(
            PeerPool::new().with_codec(Codec::Compact).codec(),
            Codec::Compact
        );
    }

    /// El pool **usa** el códec configurado, ida y vuelta, por un transporte de verdad.
    ///
    /// Se comprueba así y no mirando bytes sueltos porque lo que hay que demostrar es la cadena
    /// completa: el pool escribe compacto, el transporte lo entrega, el receptor lo detecta sin que
    /// nadie le diga qué formato llega y el pool lo vuelve a leer.
    ///
    /// Va sobre **UDP** y no sobre TCP por una razón que costó encontrar (ver ADR 0017): el framing
    /// del transporte TCP lee los 8 bytes del prefijo **del formato JSON** y toma los cuatro
    /// primeros como longitud. Con una trama compacta eso da `total ≈ 50 MB` y el `recv` espera
    /// medio centenar de megabytes que no van a llegar: cuelgue silencioso, no error. UDP lleva su
    /// propia cabecera de fragmentación y entrega la trama entera sin interpretarla.
    #[tokio::test(flavor = "multi_thread", worker_threads = 2)]
    async fn el_pool_compacto_habla_por_udp() {
        use crate::transport::TransportListener;
        use crate::udp::{Mtu, UdpConnector, UdpListener};

        let destino = UdpListener::bind("127.0.0.1:0".parse().expect("dirección"), Mtu::Red)
            .expect("bind UDP");
        let address = destino.local_addr().expect("dirección del listener");

        // Eco que hace lo mismo que el worker de producción: lee con `decode_auto` y contesta en el
        // códec de la petición. Un eco que sólo entienda un formato tarda una eternidad en decir
        // «no te entiendo» en vez de fallar.
        tokio::spawn(async move {
            while let Ok(mut stream) = destino.accept().await {
                tokio::spawn(async move {
                    while let Ok(bytes) = stream.recv_frame().await {
                        let codec = Frame::detect_codec(&bytes);
                        let Ok(peticion) = Frame::decode_auto(&bytes) else {
                            return;
                        };
                        let respuesta =
                            Frame::new(HopHeader::query(peticion.header.op), Vec::new());
                        let Ok(encoded) = respuesta.encode_with(codec) else {
                            return;
                        };
                        if stream.send_frame(&encoded).await.is_err() {
                            return;
                        }
                    }
                });
            }
        });

        let pool = PeerPool::with_connector(std::sync::Arc::new(UdpConnector::red()))
            .with_codec(Codec::Compact);
        let peticion = Frame::new(HopHeader::query(Op::Health), Vec::new());
        let respuesta = tokio::time::timeout(
            std::time::Duration::from_secs(10),
            pool.send(address, &peticion),
        )
        .await
        .expect("el reenvío no puede colgarse")
        .expect("health compacto");

        assert_eq!(respuesta.header.op, Op::Health);
    }

    #[tokio::test]
    async fn send_to_closed_port_fails_with_peer_error() {
        // El puerto "libre" no lo es tanto: `free_port` lo reserva y lo cierra, y entre ese cierre
        // y el `connect` el núcleo puede dárselo a otro test que también pide `127.0.0.1:0`. Con
        // la suite completa en paralelo eso ocurrió de verdad: la conexión se aceptó y el
        // `expect_err` se cayó con la trama como mensaje. Se reintenta con otro puerto en vez de
        // aflojar la comprobación, porque lo que se demuestra —un puerto sin nadie escuchando da
        // `WorkerError::Peer`— sigue siendo exactamente lo mismo.
        let pool = PeerPool::new();
        let frame = Frame::new(HopHeader::query(Op::Health), Vec::new());
        let mut ultimo = None;
        for _ in 0..8 {
            let peer: SocketAddr = format!("127.0.0.1:{}", crate::testing::free_port())
                .parse()
                .expect("addr");
            match pool.send(peer, &frame).await {
                Err(WorkerError::Peer { .. }) => return,
                otro => ultimo = Some(otro),
            }
        }
        panic!("ocho puertos sin servidor aceptaron la conexión; el último dio {ultimo:?}");
    }
}
