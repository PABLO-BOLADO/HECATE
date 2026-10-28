//! Motor QUIC: flujos independientes sobre una conexión ya establecida.
//!
//! # Qué aporta de verdad, medido y sin adornos
//!
//! QUIC **no** reduce el RTT en una LAN: una vez establecida la conexión, el viaje de ida y vuelta
//! es el del enlace. Lo que aporta es no repetir el *handshake* de TLS 1.3 al abrir un flujo nuevo:
//! esta implementación mantiene **una conexión por par** y abre un flujo bidireccional por cada
//! [`TransportConnector::connect`]. Cada flujo es independiente, así que la pérdida de un paquete de
//! uno no detiene a los demás.
//!
//! Y hay que decir en qué queda eso para HECATE: [`crate::PeerPool`] ya usa **una conexión TCP por
//! petición** (hasta [`crate::IDLE_PER_PEER`] en caché por par), así que el bloqueo de cabeza de cola
//! no ocurre hoy en el camino de datos. La ventaja incremental de este motor aparece **por encima de
//! `IDLE_PER_PEER` conexiones concurrentes contra el mismo par**: por debajo, el pool reutiliza
//! sockets y no hay *handshake* que ahorrar. Es una condición concreta, y ningún test de este
//! repositorio la ha ejercitado nunca. Está anotada en el ADR 0014 y en el `CHANGELOG` en lugar de
//! presentar el motor como una mejora general.
//!
//! # El cable
//!
//! Byte a byte el mismo que TCP: la trama que entrega [`crate::Frame::encode`] se escribe tal cual en
//! el flujo (ya lleva su prefijo de longitud) y se lee igual. Por eso un [`crate::TransportStream`]
//! de QUIC y uno de TCP son intercambiables para el worker.
//!
//! # Certificados: QUIC no es opcional con TLS
//!
//! A diferencia de TCP, QUIC **exige** TLS 1.3; no hay modo sin cifrar. Por eso el servidor necesita
//! certificado y clave, y el cliente, una raíz en la que confiar. Este módulo no genera certificados
//! ni acepta cualquiera por omisión: quien construye el listener aporta la cadena, y quien construye
//! el conector, el almacén de raíces. En los tests se usan certificados efímeros de `rcgen` con SAN
//! `localhost`, que es lo mínimo honesto para probar sin abrir un agujero de verificación.

use std::collections::HashMap;
use std::net::SocketAddr;
use std::sync::Arc;
use std::sync::atomic::{AtomicU64, Ordering};

use quinn::{
    ClientConfig, Connection, Endpoint, RecvStream, SendStream, ServerConfig, TransportConfig,
    VarInt,
};
use tokio::sync::Mutex;

use crate::transport::{
    FRAME_LEN_BYTES, MAX_PAYLOAD_BYTES, StreamId, TransportBackend, TransportConnector,
    TransportError, TransportListener, TransportStream,
};

/// Nombre de protocolo anunciado por ALPN.
///
/// Sirve para que un cliente QUIC que no habla este protocolo no llegue a hablar con el worker, y
/// para que dos versiones futuras del protocolo de tramas puedan convivir.
pub const ALPN: &[u8] = b"hecate/1";

/// Flujos bidireccionales simultáneos que se permiten por conexión.
///
/// Es el techo de peticiones concurrentes que una sola conexión QUIC puede atender. Se pone por
/// encima de [`crate::IDLE_PER_PEER`] para que una sola conexión pueda cubrir lo que el pool cubre
/// con su caché de sockets.
pub const MAX_CONCURRENT_STREAMS: u32 = 128;

/// Contador de flujos QUIC, para identificarlos en los diagnósticos.
static NEXT_QUIC_STREAM: AtomicU64 = AtomicU64::new(1);

/// Configuración de transporte de QUIC con los flujos simultáneos ya fijados.
fn transport_config() -> TransportConfig {
    let mut config = TransportConfig::default();
    config.max_concurrent_bidi_streams(VarInt::from_u32(MAX_CONCURRENT_STREAMS));
    // Sin keep-alive: un pipeline de peticiones cortas no se beneficia de mantener viva una
    // conexión ociosa, y sí paga el tráfico de sondeo.
    config.keep_alive_interval(None);
    config
}

/// Tipos de `rustls` que viajan en la superficie pública de este módulo.
///
/// Se reexportan para que quien construya un servidor QUIC no tenga que añadir `rustls` como
/// dependencia propia sólo para nombrar el tipo de un certificado o de una clave.
pub use rustls::pki_types::{CertificateDer, PrivateKeyDer, PrivatePkcs8KeyDer};

/// Construye la configuración de servidor a partir de la cadena de certificados y la clave.
///
/// # Errors
///
/// Devuelve [`TransportError::Protocol`] si el certificado o la clave no son válidos para `rustls`.
pub fn server_config(
    cert_chain: Vec<rustls::pki_types::CertificateDer<'static>>,
    key: rustls::pki_types::PrivateKeyDer<'static>,
) -> Result<ServerConfig, TransportError> {
    let mut crypto = rustls::ServerConfig::builder()
        .with_no_client_auth()
        .with_single_cert(cert_chain, key)
        .map_err(|error| TransportError::Protocol(format!("certificado de servidor: {error}")))?;
    crypto.alpn_protocols = vec![ALPN.to_vec()];
    let mut config = ServerConfig::with_crypto(Arc::new(
        quinn::crypto::rustls::QuicServerConfig::try_from(crypto)
            .map_err(|error| TransportError::Protocol(format!("config QUIC: {error}")))?,
    ));
    config.transport_config(Arc::new(transport_config()));
    Ok(config)
}

/// Construye la configuración de cliente que confía en las raíces dadas.
///
/// # Errors
///
/// Devuelve [`TransportError::Protocol`] si ninguna raíz es válida.
pub fn client_config(
    roots: &[rustls::pki_types::CertificateDer<'static>],
) -> Result<ClientConfig, TransportError> {
    let mut store = rustls::RootCertStore::empty();
    for cert in roots {
        store
            .add(cert.clone())
            .map_err(|error| TransportError::Protocol(format!("raíz no válida: {error}")))?;
    }
    let mut crypto = rustls::ClientConfig::builder()
        .with_root_certificates(store)
        .with_no_client_auth();
    crypto.alpn_protocols = vec![ALPN.to_vec()];
    let mut config = ClientConfig::new(Arc::new(
        quinn::crypto::rustls::QuicClientConfig::try_from(crypto)
            .map_err(|error| TransportError::Protocol(format!("config QUIC: {error}")))?,
    ));
    config.transport_config(Arc::new(transport_config()));
    Ok(config)
}

/// Un flujo bidireccional de QUIC.
///
/// `&mut self` y no `&self` a propósito: el dueño del flujo es único, y así el compilador impide
/// que dos tareas escriban por el mismo flujo creyendo que van en paralelo.
pub struct QuicStream {
    id: StreamId,
    peer: SocketAddr,
    send: SendStream,
    recv: RecvStream,
    bytes_sent: u64,
    bytes_received: u64,
    closed: bool,
}

impl QuicStream {
    fn new(peer: SocketAddr, send: SendStream, recv: RecvStream) -> Self {
        Self {
            id: NEXT_QUIC_STREAM.fetch_add(1, Ordering::Relaxed),
            peer,
            send,
            recv,
            bytes_sent: 0,
            bytes_received: 0,
            closed: false,
        }
    }
}

#[async_trait::async_trait]
impl TransportStream for QuicStream {
    fn id(&self) -> StreamId {
        self.id
    }

    fn backend(&self) -> TransportBackend {
        TransportBackend::Quic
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
        // El flujo QUIC transporta bytes, no mensajes: la longitud viaja delante, como en TCP, y
        // por el mismo motivo (ver [`crate::transport::FRAME_LEN_BYTES`]): así el transporte no
        // necesita saber si lo que lleva dentro es JSON o compacto.
        self.send
            .write_all(&longitud.to_be_bytes())
            .await
            .map_err(|error| map_write(&error))?;
        self.send
            .write_all(frame)
            .await
            .map_err(|error| map_write(&error))?;
        self.bytes_sent += (FRAME_LEN_BYTES + frame.len()) as u64;
        Ok(())
    }

    async fn recv_frame(&mut self) -> Result<Vec<u8>, TransportError> {
        let mut cabecera = [0_u8; FRAME_LEN_BYTES];
        match self.recv.read_exact(&mut cabecera).await {
            Ok(()) => {}
            Err(quinn::ReadExactError::FinishedEarly(_)) => return Err(TransportError::Closed),
            Err(quinn::ReadExactError::ReadError(error)) => return Err(map_read(&error)),
        }
        let total = u32::from_be_bytes(cabecera) as usize;
        if total > MAX_PAYLOAD_BYTES {
            return Err(TransportError::Protocol(format!(
                "la trama declara {total} bytes, más del máximo de {MAX_PAYLOAD_BYTES}"
            )));
        }
        let mut frame = vec![0_u8; total];
        match self.recv.read_exact(&mut frame).await {
            Ok(()) => {}
            Err(quinn::ReadExactError::FinishedEarly(_)) => return Err(TransportError::Closed),
            Err(quinn::ReadExactError::ReadError(error)) => return Err(map_read(&error)),
        }
        self.bytes_received += (FRAME_LEN_BYTES + total) as u64;
        Ok(frame)
    }

    async fn close(&mut self) -> Result<(), TransportError> {
        if self.closed {
            return Ok(());
        }
        self.closed = true;
        // `finish` marca el final del flujo; el par ve EOF ordenado. No se espera confirmación:
        // bloquear el cierre en el ACK del otro extremo convertiría un cierre en una espera.
        // Falla con `ClosedStream` si el flujo ya se cerró, y eso no es un error del protocolo:
        // el cierre es idempotente por contrato.
        match self.send.finish() {
            Ok(()) | Err(quinn::ClosedStream { .. }) => Ok(()),
        }
    }
}

/// Traduce un error de escritura de QUIC al vocabulario del transporte.
fn map_write(error: &quinn::WriteError) -> TransportError {
    match error {
        quinn::WriteError::ConnectionLost(_) => TransportError::Closed,
        quinn::WriteError::Stopped(code) => {
            TransportError::Protocol(format!("el par detuvo el flujo con el código {code}"))
        }
        other => TransportError::Protocol(format!("escritura QUIC: {other}")),
    }
}

/// Traduce un error de lectura de QUIC al vocabulario del transporte.
fn map_read(error: &quinn::ReadError) -> TransportError {
    match error {
        quinn::ReadError::ConnectionLost(_) => TransportError::Closed,
        other => TransportError::Protocol(format!("lectura QUIC: {other}")),
    }
}

/// Lee una cadena de certificados en PEM.
///
/// # Errors
///
/// Devuelve [`TransportError::Protocol`] si el PEM no tiene ningún certificado legible.
pub fn certificados_desde_pem(
    pem: &[u8],
) -> Result<Vec<rustls::pki_types::CertificateDer<'static>>, TransportError> {
    let mut lector = std::io::BufReader::new(pem);
    let certs: Result<Vec<_>, _> = rustls_pemfile::certs(&mut lector).collect();
    let certs =
        certs.map_err(|error| TransportError::Protocol(format!("certificado PEM: {error}")))?;
    if certs.is_empty() {
        return Err(TransportError::Protocol(
            "el PEM no contiene ningún certificado".to_owned(),
        ));
    }
    Ok(certs)
}

/// Lee una clave privada en PEM (PKCS#8, PKCS#1 o SEC1).
///
/// # Errors
///
/// Devuelve [`TransportError::Protocol`] si el PEM no contiene una clave reconocible.
pub fn clave_desde_pem(
    pem: &[u8],
) -> Result<rustls::pki_types::PrivateKeyDer<'static>, TransportError> {
    let mut lector = std::io::BufReader::new(pem);
    rustls_pemfile::private_key(&mut lector)
        .map_err(|error| TransportError::Protocol(format!("clave PEM: {error}")))?
        .ok_or_else(|| TransportError::Protocol("el PEM no contiene una clave privada".to_owned()))
}

/// Escucha QUIC que reparte flujos de las conexiones que acepta.
///
/// Mantiene las conexiones abiertas y **una tarea por conexión** que va depositando los flujos
/// entrantes en una cola. Sin esa tarea habría que recorrer las conexiones en serie esperando en
/// cada una, y un par ocioso detendría a todos los demás: el mismo bloqueo de cabeza de cola que
/// el motor viene a quitar, sólo que en el `accept`.
#[derive(Debug)]
pub struct QuicListener {
    endpoint: Endpoint,
    local: SocketAddr,
    incoming: Mutex<tokio::sync::mpsc::UnboundedReceiver<Aceptado>>,
}

/// Flujo recién aceptado, con la dirección del par de la que llegó.
type Aceptado = (SocketAddr, SendStream, RecvStream);

impl QuicListener {
    /// Abre la escucha en `address` con la configuración de servidor dada.
    ///
    /// # Errors
    ///
    /// Devuelve el error de `bind` del endpoint UDP.
    pub fn bind(address: SocketAddr, config: ServerConfig) -> Result<Self, TransportError> {
        let endpoint = Endpoint::server(config, address)?;
        let local = endpoint.local_addr()?;
        let (sender, receiver) = tokio::sync::mpsc::unbounded_channel();
        let accepting = endpoint.clone();
        tokio::spawn(async move {
            while let Some(incoming) = accepting.accept().await {
                let sender = sender.clone();
                tokio::spawn(async move {
                    let Ok(connection) = incoming.await else {
                        return;
                    };
                    let peer = connection.remote_address();
                    // Un flujo por iteración, sin candados compartidos: cada conexión avanza por su
                    // cuenta y una que no envíe nada no retrasa a las demás.
                    while let Ok((send, recv)) = connection.accept_bi().await {
                        if sender.send((peer, send, recv)).is_err() {
                            return;
                        }
                    }
                });
            }
        });
        Ok(Self {
            endpoint,
            local,
            incoming: Mutex::new(receiver),
        })
    }

    /// Cierra el endpoint y todas sus conexiones.
    pub fn close(&self) {
        self.endpoint.close(VarInt::from_u32(0), b"cierre ordenado");
    }
}

#[async_trait::async_trait]
impl TransportListener for QuicListener {
    fn backend(&self) -> TransportBackend {
        TransportBackend::Quic
    }

    fn local_addr(&self) -> Result<SocketAddr, TransportError> {
        Ok(self.local)
    }

    async fn accept(&self) -> Result<Box<dyn TransportStream>, TransportError> {
        let mut incoming = self.incoming.lock().await;
        match incoming.recv().await {
            Some((peer, send, recv)) => Ok(Box::new(QuicStream::new(peer, send, recv))),
            None => Err(TransportError::Protocol(
                "el endpoint QUIC se cerró".to_owned(),
            )),
        }
    }
}

/// Abre flujos contra pares, reutilizando una conexión por par.
///
/// # Por qué una conexión por par y no una por flujo
///
/// Porque el coste que QUIC ahorra es justamente el *handshake*. Abrir una conexión por flujo
/// reproduciría lo que hace TCP y pagaría TLS 1.3 en cada petición: sería peor que TCP, que al menos
/// no cifra.
#[derive(Debug)]
pub struct QuicConnector {
    endpoint: Endpoint,
    server_name: String,
    connections: Mutex<HashMap<SocketAddr, Connection>>,
    /// *Handshakes* completados desde que se creó el conector.
    ///
    /// Se cuenta aparte del mapa porque el mapa **no sirve para medir**: si dos tareas llegan a la
    /// vez con el mapa vacío, las dos abren conexión y la segunda sobrescribe la entrada de la
    /// primera. La conexión vieja sigue viva mientras sus flujos existan, pero ya no aparece en el
    /// mapa. Un contador de handshakes no tiene ese punto ciego: dice cuántas veces se pagó TLS
    /// 1.3, que es justo el coste que la multiplexación evita.
    handshakes: AtomicU64,
}

impl QuicConnector {
    /// Crea el conector. `server_name` es el nombre que se valida contra el certificado del par.
    ///
    /// # Errors
    ///
    /// Devuelve el error del endpoint UDP del cliente.
    pub fn new(
        bind: SocketAddr,
        config: ClientConfig,
        server_name: impl Into<String>,
    ) -> Result<Self, TransportError> {
        let mut endpoint = Endpoint::client(bind)?;
        endpoint.set_default_client_config(config);
        Ok(Self {
            endpoint,
            server_name: server_name.into(),
            connections: Mutex::new(HashMap::new()),
            handshakes: AtomicU64::new(0),
        })
    }

    /// Nombre que se valida contra el certificado.
    #[must_use]
    pub fn server_name(&self) -> &str {
        &self.server_name
    }

    /// *Handshakes* TLS 1.3 completados por este conector.
    ///
    /// Es la cifra que distingue «multiplexar» de «reutilizar el mapa»: con una conexión por par, se
    /// queda en 1 por más flujos que se abran. Un test que quiera afirmar multiplexación debe mirar
    /// esto y no el número de entradas del mapa, que se puede sobrescribir.
    #[must_use]
    pub fn handshakes(&self) -> u64 {
        self.handshakes.load(Ordering::Relaxed)
    }

    /// Conexiones vivas que el conector mantiene ahora mismo.
    ///
    /// Existe para que un test pueda **afirmar** que N flujos viajaron por una sola conexión en
    /// lugar de deducirlo. Sin esta cifra, «multiplexa» sería una intención del código y no un
    /// hecho comprobable desde fuera.
    pub async fn open_connections(&self) -> usize {
        let connections = self.connections.lock().await;
        connections
            .values()
            .filter(|connection| connection.close_reason().is_none())
            .count()
    }

    /// Pares con los que hay una conexión viva.
    pub async fn peers(&self) -> Vec<SocketAddr> {
        let connections = self.connections.lock().await;
        connections
            .iter()
            .filter(|(_, connection)| connection.close_reason().is_none())
            .map(|(peer, _)| *peer)
            .collect()
    }

    /// Cierra el endpoint y todas sus conexiones.
    pub fn close(&self) {
        self.endpoint.close(VarInt::from_u32(0), b"cierre ordenado");
    }

    /// Devuelve la conexión viva con `peer`, abriendo una si no hay.
    async fn connection(&self, peer: SocketAddr) -> Result<Connection, TransportError> {
        // El candado se mantiene **durante** el handshake, a propósito.
        //
        // Soltarlo antes del `await` dejaba pasar a las tareas que llegaban en ese hueco: cada una
        // veía el mapa vacío y abría su propia conexión TLS 1.3. El pool multiplexaba sólo en
        // apariencia —un flujo por conexión— y pagaba N handshakes creyendo pagar uno. El precio
        // de cerrarlo es que el primer acceso concurrente a un par se serializa; se paga una vez
        // por par y proceso, y la alternativa es N handshakes completos.
        let mut connections = self.connections.lock().await;
        if let Some(connection) = connections.get(&peer)
            && connection.close_reason().is_none()
        {
            return Ok(connection.clone());
        }
        let connecting = self
            .endpoint
            .connect(peer, &self.server_name)
            .map_err(|error| TransportError::Protocol(format!("conexión QUIC: {error}")))?;
        let connection = connecting
            .await
            .map_err(|error| TransportError::Protocol(format!("handshake QUIC: {error}")))?;
        self.handshakes.fetch_add(1, Ordering::Relaxed);
        connections.insert(peer, connection.clone());
        Ok(connection)
    }
}

#[async_trait::async_trait]
impl TransportConnector for QuicConnector {
    fn backend(&self) -> TransportBackend {
        TransportBackend::Quic
    }

    async fn connect(&self, peer: SocketAddr) -> Result<Box<dyn TransportStream>, TransportError> {
        let connection = self.connection(peer).await?;
        let (send, recv) = connection
            .open_bi()
            .await
            .map_err(|error| TransportError::Protocol(format!("flujo QUIC: {error}")))?;
        Ok(Box::new(QuicStream::new(peer, send, recv)))
    }
}
