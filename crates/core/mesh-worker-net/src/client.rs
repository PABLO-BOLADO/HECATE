//! Cliente del plano de control: habla con un worker por TCP.
//!
//! Lo usa el orquestador para sondear salud y para enviar peticiones a la cabeza del
//! pipeline. Mantiene una conexión abierta con `TCP_NODELAY` para que un sondeo de
//! salud cueste un RTT y no un *handshake* completo.

use std::net::SocketAddr;
use std::sync::Arc;
use std::time::{Duration, Instant};

use tokio::net::TcpStream;
use tokio::sync::Mutex;

use crate::{
    error::WorkerError,
    frame::{Frame, HopHeader, Op},
    pool::connect,
};

/// Resumen de salud devuelto por un worker.
#[derive(Debug, Clone, PartialEq)]
pub struct HealthSnapshot {
    /// `true` si el worker está sirviendo.
    pub alive: bool,
    /// Carga normalizada en `[0, 1]`.
    pub load: f64,
    /// Latencia EWMA del plano de datos, en milisegundos.
    pub latency_ms: f64,
    /// Peticiones servidas.
    pub served_requests: u64,
    /// Peticiones fallidas.
    pub failed_requests: u64,
    /// Fragmentos del nodo.
    pub layers: Vec<(u32, u32)>,
    /// Tiempo de ida y vuelta del sondeo, en milisegundos.
    pub rtt_ms: f64,
}

/// Resultado de una petición de inferencia a través del pipeline.
#[derive(Debug, Clone)]
pub struct PipelineResponse {
    /// Cabecera final devuelta por la cola del pipeline.
    pub header: HopHeader,
    /// Activaciones de salida.
    pub payload: bytes::Bytes,
    /// Tiempo extremo a extremo medido por el cliente, en milisegundos.
    pub wall_ms: f64,
}

/// Cliente persistente contra un worker.
#[derive(Debug, Clone)]
pub struct WorkerClient {
    address: SocketAddr,
    stream: Arc<Mutex<Option<TcpStream>>>,
    timeout: Duration,
    token: Option<String>,
}

impl WorkerClient {
    /// Crea el cliente. No abre conexión hasta la primera llamada.
    #[must_use]
    pub fn new(address: SocketAddr, timeout: Duration) -> Self {
        Self {
            address,
            stream: Arc::new(Mutex::new(None)),
            timeout,
            token: None,
        }
    }

    /// Autentica las peticiones con el token del enjambre.
    #[must_use]
    pub fn with_token(mut self, token: Option<String>) -> Self {
        self.token = token;
        self
    }

    /// Dirección del worker.
    #[must_use]
    pub const fn address(&self) -> SocketAddr {
        self.address
    }

    /// Cierra la conexión actual; la siguiente llamada reconecta.
    pub async fn disconnect(&self) {
        *self.stream.lock().await = None;
    }

    async fn call(&self, request: &Frame) -> Result<(Frame, f64), WorkerError> {
        // El token se inyecta aquí y no en cada constructor de cabecera: así no hay forma de
        // olvidarlo al añadir una operación nueva al protocolo.
        let authenticated = match (&self.token, &request.header.auth) {
            (Some(token), None) => Frame {
                header: request.header.clone().with_auth(Some(token.clone())),
                payload: request.payload.clone(),
            },
            _ => request.clone(),
        };
        let request = &authenticated;
        let mut guard = self.stream.lock().await;
        if guard.is_none() {
            let stream = connect(self.address).await?;
            *guard = Some(stream);
        }
        let started = Instant::now();
        let first = match guard.as_mut() {
            Some(stream) => self.exchange(stream, request).await,
            None => unreachable!("la conexión se acaba de crear"),
        };
        if let Ok(response) = first {
            return Ok((response, elapsed_ms(started)));
        }
        // Reconexión en frío: el worker pudo reiniciar entre peticiones.
        *guard = None;
        let mut stream = connect(self.address).await?;
        let response = self.exchange(&mut stream, request).await?;
        *guard = Some(stream);
        Ok((response, elapsed_ms(started)))
    }
    async fn exchange(
        &self,
        stream: &mut TcpStream,
        request: &Frame,
    ) -> Result<Frame, WorkerError> {
        tokio::time::timeout(self.timeout, async {
            request.write_to(stream).await?;
            Frame::read_from(stream).await
        })
        .await
        .map_err(|_| WorkerError::Peer {
            peer: self.address.to_string(),
            detail: format!("timeout de {} ms", self.timeout.as_millis()),
        })?
    }

    /// Sondea la salud del worker.
    ///
    /// # Errors
    /// Devuelve [`WorkerError::Peer`] si el worker no responde.
    pub async fn health(&self) -> Result<HealthSnapshot, WorkerError> {
        let request = Frame::new(HopHeader::query(Op::Health), Vec::new());
        let (response, rtt_ms) = self.call(&request).await?;
        if response.header.op == Op::Error {
            return Err(WorkerError::Peer {
                peer: self.address.to_string(),
                detail: response.header.error.unwrap_or_default(),
            });
        }
        Ok(HealthSnapshot {
            alive: true,
            load: response.header.load.unwrap_or(0.0),
            latency_ms: response.header.latency_ms.unwrap_or(0.0),
            served_requests: response.header.served_requests.unwrap_or(0),
            failed_requests: response.header.failed_requests.unwrap_or(0),
            layers: response.header.layers,
            rtt_ms,
        })
    }

    /// Envía activaciones al pipeline que empieza en este worker.
    ///
    /// # Errors
    /// Devuelve [`WorkerError::Peer`] si el pipeline devuelve un error o no responde.
    pub async fn forward(
        &self,
        request_id: Option<String>,
        next_layer: u32,
        payload: Vec<u8>,
        rows: u32,
        cols: u32,
    ) -> Result<PipelineResponse, WorkerError> {
        let request = Frame::new(
            HopHeader::forward(request_id.clone(), next_layer, rows, cols),
            payload,
        );
        let (response, wall_ms) = self.call(&request).await?;
        if response.header.op == Op::Error {
            return Err(WorkerError::Peer {
                peer: self.address.to_string(),
                detail: response.header.error.unwrap_or_default(),
            });
        }
        Ok(PipelineResponse {
            header: response.header,
            payload: response.payload,
            wall_ms,
        })
    }

    /// Timeout configurado.
    #[must_use]
    pub const fn timeout(&self) -> Duration {
        self.timeout
    }
}

fn elapsed_ms(started: Instant) -> f64 {
    #[allow(clippy::cast_precision_loss)]
    let micros = started.elapsed().as_micros() as f64;
    micros / 1000.0
}

/// Timeout por defecto de una petición del plano de control.
pub const DEFAULT_TIMEOUT: Duration = Duration::from_millis(5000);
