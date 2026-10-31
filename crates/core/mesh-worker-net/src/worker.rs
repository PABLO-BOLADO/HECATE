//! Nodo del pipeline: bucle de red asíncrono sobre Tokio.
//!
//! El worker **no ejecuta matemáticas de tensor**. Su trabajo es:
//!
//! 1. Aceptar una trama con activaciones.
//! 2. Pedir al plano de datos (gRPC, Python + PyTorch) que ejecute su fragmento.
//! 3. Reenviar el resultado al siguiente nodo o devolverlo al cliente.
//!
//! Todo el bucle es asíncrono sobre Tokio con un `TcpStream` por conexión y
//! `TCP_NODELAY` activado. El reenvío al siguiente salto usa un pool de conexiones
//! ([`PeerPool`]) para no pagar un *handshake* por petición, y el cliente gRPC se
//! multiplexa sobre HTTP/2, así que una petición solo cuesta un `Forward` por nodo.

use std::collections::BTreeMap;
use std::net::SocketAddr;
use std::sync::Arc;
use std::sync::atomic::{AtomicU32, AtomicU64, Ordering};
use std::time::{Duration, Instant};

use mesh_proto::{ActivationBuffer, ForwardRequest};
use mesh_scheduler::LayerRange;
use tokio::sync::RwLock;
use tracing::{debug, info, warn};

use crate::{
    dataplane::DataPlane,
    error::WorkerError,
    frame::{Frame, HopHeader, Op, io_error},
    gate::ServiceGate,
    pool::PeerPool,
};

/// Factor de suavizado del EWMA de latencia del plano de datos.
pub const EWMA_ALPHA: f64 = 0.3;

/// Mensaje con el que se rechaza una trama sin el token del enjambre.
pub const TOKEN_REJECTION: &str = "token de enjambre inválido: el nodo exige autenticación";

/// Compara dos secretos sin filtrar por tiempo cuántos bytes iniciales coinciden.
///
/// Un `==` sobre cadenas termina en el primer byte distinto; medir la respuesta permitiría
/// adivinar el token byte a byte. Aquí siempre se recorre la misma longitud.
#[must_use]
fn constant_time_eq(left: &[u8], right: &[u8]) -> bool {
    if left.len() != right.len() {
        return false;
    }
    let mut difference = 0_u8;
    for (a, b) in left.iter().zip(right) {
        difference |= a ^ b;
    }
    difference == 0
}

/// Decisión de admisión de un `Forward`.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ForwardDecision {
    /// El nodo atiende la petición.
    Accept,
    /// El nodo la rechaza con este motivo, que viaja al llamante en la trama de error.
    Reject(&'static str),
}

/// Consulta el modo del nodo antes de atender un `Forward`.
///
/// El trait vive en este crate, y no en el orquestador, por una razón de dirección de
/// dependencias: `mesh_orchestrator` **depende** de `mesh-worker-net`, así que el worker no
/// puede nombrar `HecateModeController` sin crear un ciclo. La política se implementa donde
/// vive el estado (el orquestador) y el worker solo pregunta.
///
/// Es el mismo patrón que [`crate::ServiceGate`]: la política en el plano de control, el
/// worker obedece.
pub trait ForwardAdmission: Send + Sync + std::fmt::Debug {
    /// Decide si un `Forward` debe atenderse en este instante.
    fn admit_forward(&self) -> ForwardDecision;
}

/// Tabla de reenvío: por capa de destino, **todas** las direcciones que pueden servirla.
///
/// # Por qué una lista y no una dirección
///
/// Era `BTreeMap<u32, SocketAddr>` y eso convertía cada salto en un punto único de fallo: la
/// cadena se rompía al morir el nodo del medio y la petición en curso no tenía a dónde ir
/// (ADR 0022, `benchmarks/pipeline-failover.md`). Con una lista, el worker prueba la primera y
/// sigue con las siguientes cuando falla.
///
/// El orden lo fija **quien rellena la tabla**, no el worker: es la política, y la política vive
/// en el plano de control. El worker sólo obedece y no sabe qué es un `ShardingPlan`, un mapa de
/// redundancia ni una latencia declarada. Ésa es la diferencia entre la opción B2 del ADR —la
/// elegida— y la B1, que metía el plan en el bucle de red.
pub type RoutingTable = BTreeMap<u32, Vec<SocketAddr>>;

/// Configuración de un nodo.
#[derive(Debug, Clone)]
pub struct WorkerConfig {
    /// Identificador único del nodo.
    pub node_id: String,
    /// Dirección de escucha (`127.0.0.1:0` = puerto efímero).
    pub listen: SocketAddr,
    /// Fragmentos que el nodo puede ejecutar.
    pub layers: Vec<LayerRange>,
    /// Destinos por capa de salida: `capa_siguiente -> [direcciones]`, en orden de intento.
    pub routing: RoutingTable,
    /// Plano de datos gRPC. `None` = nodo sin plano de datos (solo relay).
    pub data_plane: Option<DataPlane>,
    /// Modelo servido (telemetría).
    pub model: String,
    /// Dimensión de activaciones esperada. `None` = se descubre con `Describe`.
    pub d_model: Option<u32>,
    /// Timeout de las llamadas al plano de datos y a los vecinos.
    pub request_timeout: Duration,
    /// Peticiones simultáneas que representan carga 1.0.
    pub max_concurrent: u32,
    /// Token compartido del enjambre. `None` = nodo abierto (sólo para desarrollo local).
    ///
    /// Con token, toda trama que no lo traiga se rechaza antes de tocar el estado del nodo.
    pub token: Option<String>,
    /// Admisión por modo del nodo. `None` = el nodo atiende siempre (comportamiento previo
    /// a `v1.4.0`).
    pub admission: Option<Arc<dyn ForwardAdmission>>,
    /// Listener de transporte inyectado. `None` = el propio worker abre TCP.
    ///
    /// Existe para que el worker no nombre `TcpListener` ni `TcpStream` en su camino de entrada:
    /// sirve por el transporte que le den, sea TCP, QUIC o memoria. Sin inyectar nada, el
    /// comportamiento es exactamente el de antes de `v1.7.0`.
    pub listener: Option<Arc<dyn crate::TransportListener>>,
    /// Conector de transporte para la **salida** hacia pares. `None` = TCP.
    ///
    /// es el otro extremo de [`Self::listener`]: aquél dice cómo llegan las peticiones y éste
    /// cómo salen los reenvíos. Se inyectan por separado porque un nodo puede escuchar y hablar
    /// por el mismo transporte, pero nada obliga a que la topología sea simétrica.
    pub connector: Option<Arc<dyn crate::TransportConnector>>,
    /// Códec con el que el pool escribe los **reenvíos** hacia pares.
    ///
    /// La entrada no lo necesita: el worker detecta el códec de cada trama recibida y contesta en
    /// el mismo. Esto sólo decide cómo sale un reenvío hacia el siguiente salto. Por omisión,
    /// [`Codec::Json`].
    pub codec: crate::frame::Codec,
    /// Tipo de caché KV con el que se arrancó el motor de esta célula.
    ///
    /// **El nodo no lo pasa al motor**: quien arranca `llama-server` elige
    /// `--cache-type-k`/`--cache-type-v`, y aquí se **declara** lo que eligió. Sirve para que el
    /// plano de control sepa cuánto contexto cabe en la misma VRAM y para que el compresor de
    /// contexto del prompt 47 ajuste su presupuesto. Ver [`crate::kv_cache_type`], donde está la
    /// demostración de que `--mla` y `--fp8` no existen como opciones de este motor.
    pub kv_cache_type: crate::kv_cache_type::KvCacheType,
}

impl WorkerConfig {
    /// Configuración mínima de un nodo con plano de datos.
    ///
    /// # Errors
    /// Devuelve [`WorkerError::Config`] si la lista de fragmentos está vacía.
    pub fn new(
        node_id: impl Into<String>,
        listen: SocketAddr,
        layers: Vec<LayerRange>,
        data_plane: DataPlane,
    ) -> Result<Self, WorkerError> {
        if layers.is_empty() {
            return Err(WorkerError::Config(
                "el nodo necesita al menos un fragmento".to_owned(),
            ));
        }
        Ok(Self {
            node_id: node_id.into(),
            listen,
            layers,
            routing: BTreeMap::new(),
            data_plane: Some(data_plane),
            model: "ncm".to_owned(),
            d_model: None,
            request_timeout: Duration::from_secs(5),
            max_concurrent: 4,
            token: None,
            admission: None,
            listener: None,
            connector: None,
            codec: crate::frame::Codec::Json,
            kv_cache_type: crate::kv_cache_type::KvCacheType::Auto,
        })
    }

    /// Exige un token compartido para atender peticiones.
    #[must_use]
    pub fn with_token(mut self, token: impl Into<String>) -> Self {
        self.token = Some(token.into());
        self
    }

    /// Añade la tabla de reenvío por capa.
    #[must_use]
    pub fn with_routing(mut self, routing: RoutingTable) -> Self {
        self.routing = routing;
        self
    }

    /// Añade el modelo servido.
    #[must_use]
    pub fn with_model(mut self, model: impl Into<String>) -> Self {
        self.model = model.into();
        self
    }

    /// Declara el tipo de caché KV con el que se arrancó el motor.
    ///
    /// Se declara y no se pasa: el nodo no lanza el motor. Ver [`crate::kv_cache_type`].
    #[must_use]
    pub const fn with_kv_cache_type(
        mut self,
        kv_cache_type: crate::kv_cache_type::KvCacheType,
    ) -> Self {
        self.kv_cache_type = kv_cache_type;
        self
    }

    /// Fija el timeout de peticiones.
    #[must_use]
    pub const fn with_timeout(mut self, timeout: Duration) -> Self {
        self.request_timeout = timeout;
        self
    }

    /// Fija la dimensión de activaciones.
    #[must_use]
    pub const fn with_d_model(mut self, d_model: u32) -> Self {
        self.d_model = Some(d_model);
        self
    }
}

/// Estado compartido por todas las conexiones del nodo.
#[derive(Debug)]
pub struct WorkerState {
    node_id: String,
    model: String,
    layers: Vec<LayerRange>,
    routing: RwLock<RoutingTable>,
    /// Dirección por la que los pares alcanzan a este nodo, si se pudo averiguar.
    ///
    /// Se guarda para poder escribirla en `tried` antes de reenviar y cerrar el bucle
    /// A->B->A: sin ella, un nodo no sabe que la dirección a la que va a llamar es la suya.
    own_addr: Option<SocketAddr>,
    data_plane: Option<DataPlane>,
    d_model: RwLock<u32>,
    request_timeout: Duration,
    max_concurrent: u32,
    served: AtomicU64,
    failed: AtomicU64,
    in_flight: AtomicU32,
    ewma_us: AtomicU64,
    pool: PeerPool,
    token: Option<String>,
    gate: Arc<ServiceGate>,
    admission: Option<Arc<dyn ForwardAdmission>>,
}

impl WorkerState {
    /// Identificador del nodo.
    #[must_use]
    pub fn node_id(&self) -> &str {
        &self.node_id
    }

    /// Compuerta de servicio que el guardián del host acciona.
    ///
    /// Se expone para que el plano de control pueda pausar el nodo sin necesitar una
    /// referencia al [`Worker`]: basta con el `Arc<WorkerState>` que ya comparten las
    /// conexiones.
    #[must_use]
    pub fn gate(&self) -> &Arc<ServiceGate> {
        &self.gate
    }

    /// Admisión por modo del nodo, si el plano de control la ha configurado.
    #[must_use]
    pub fn admission(&self) -> Option<&Arc<dyn ForwardAdmission>> {
        self.admission.as_ref()
    }

    /// Modelo servido.
    #[must_use]
    pub fn model(&self) -> &str {
        &self.model
    }

    /// Fragmentos del nodo.
    #[must_use]
    pub fn layers(&self) -> &[LayerRange] {
        &self.layers
    }

    /// Dimensión de activaciones.
    pub async fn d_model(&self) -> u32 {
        *self.d_model.read().await
    }

    /// Sustituye la tabla de reenvío (rewire tras un failover).
    pub async fn set_routing(&self, routing: RoutingTable) {
        *self.routing.write().await = routing;
        self.pool.clear().await;
    }

    /// Tabla de reenvío actual.
    pub async fn routing(&self) -> RoutingTable {
        self.routing.read().await.clone()
    }

    /// Alternativas configuradas para una capa, en orden y sin las ya intentadas.
    ///
    /// El filtro es la regla anti-bucle del ADR 0022: no se llama dos veces a la misma dirección
    /// en el mismo salto, ni se llama a la propia. Sin eso, dos nodos que se tienen el uno al
    /// otro como alternativa se reenvían la petición hasta agotar los saltos, y cada vuelta
    /// cuesta un cómputo entero del fragmento.
    async fn alternativas(&self, capa: u32, intentadas: &[String]) -> Vec<SocketAddr> {
        let tabla = self.routing.read().await;
        let Some(destinos) = tabla.get(&capa) else {
            return Vec::new();
        };
        destinos
            .iter()
            .copied()
            .filter(|destino| Some(*destino) != self.own_addr)
            .filter(|destino| {
                !intentadas
                    .iter()
                    .any(|previa| previa == &destino.to_string())
            })
            .collect()
    }

    /// Peticiones servidas.
    #[must_use]
    pub fn served(&self) -> u64 {
        self.served.load(Ordering::Relaxed)
    }

    /// Peticiones fallidas.
    #[must_use]
    pub fn failed(&self) -> u64 {
        self.failed.load(Ordering::Relaxed)
    }

    /// Latencia EWMA del plano de datos, en milisegundos.
    #[must_use]
    pub fn latency_ms(&self) -> f64 {
        let micros = self.ewma_us.load(Ordering::Relaxed) as f64;
        micros / 1000.0
    }

    /// Carga normalizada: mitad por concurrencia, mitad por latencia relativa.
    #[must_use]
    pub fn load(&self) -> f64 {
        let in_flight = f64::from(self.in_flight.load(Ordering::Relaxed));
        let max_concurrent = f64::from(self.max_concurrent.max(1));
        let concurrency = in_flight / max_concurrent;
        let latency_ratio = if self.ewma_us.load(Ordering::Relaxed) == 0 {
            0.0
        } else {
            let target_us = 25_000.0;
            let ewma = self.ewma_us.load(Ordering::Relaxed) as f64;
            ewma / target_us
        };
        (0.5 * concurrency + 0.5 * latency_ratio).clamp(0.0, 1.0)
    }

    fn record_latency(&self, elapsed: Duration) {
        let micros = elapsed.as_micros() as f64;
        let previous = self.ewma_us.load(Ordering::Relaxed);
        let next = if previous == 0 {
            micros as u64
        } else {
            let smoothed = EWMA_ALPHA * micros + (1.0 - EWMA_ALPHA) * previous as f64;
            smoothed as u64
        };
        self.ewma_us.store(next, Ordering::Relaxed);
    }

    /// Fragmento que **empieza** en `layer`.
    fn fragment_starting_at(&self, layer: u32) -> Option<LayerRange> {
        self.layers
            .iter()
            .copied()
            .find(|range| range.first == layer)
    }

    async fn describe(&self) -> HopHeader {
        HopHeader {
            op: Op::Describe,
            node_id: Some(self.node_id.clone()),
            layers: self
                .layers
                .iter()
                .map(|range| (range.first, range.last))
                .collect(),
            d_model: Some(self.d_model().await),
            served_requests: Some(self.served()),
            failed_requests: Some(self.failed()),
            ..HopHeader::default()
        }
    }

    async fn health(&self) -> HopHeader {
        HopHeader {
            op: Op::Health,
            node_id: Some(self.node_id.clone()),
            served_requests: Some(self.served()),
            failed_requests: Some(self.failed()),
            load: Some(self.load()),
            latency_ms: Some(self.latency_ms()),
            layers: self
                .layers
                .iter()
                .map(|range| (range.first, range.last))
                .collect(),
            d_model: Some(self.d_model().await),
            ..HopHeader::default()
        }
    }
}

/// Nodo listo para servir.
#[derive(Debug)]
pub struct Worker {
    state: Arc<WorkerState>,
    listener: Arc<dyn crate::TransportListener>,
}

impl Worker {
    /// Adecúa el estado, descubre `d_model` y abre el socket de escucha.
    ///
    /// # Errors
    /// Devuelve [`WorkerError::DataPlane`] si el plano de datos no responde a
    /// `Describe` y [`WorkerError::Io`] si el puerto no se puede abrir.
    pub async fn bind(config: WorkerConfig) -> Result<Self, WorkerError> {
        if config.layers.is_empty() {
            return Err(WorkerError::Config(
                "el nodo necesita al menos un fragmento".to_owned(),
            ));
        }
        let mut d_model = config.d_model.unwrap_or(24);
        if config.d_model.is_none()
            && let Some(plane) = config.data_plane.as_ref()
        {
            match plane.describe().await {
                Ok(descriptor) => {
                    d_model = descriptor.d_model.max(1);
                    info!(
                        node = %config.node_id,
                        d_model,
                        model = %descriptor.model,
                        device = %descriptor.device,
                        "plano de datos descrito"
                    );
                }
                Err(error) => {
                    warn!(
                        node = %config.node_id,
                        %error,
                        "no se pudo describir el plano de datos; se usa d_model por defecto"
                    );
                }
            }
        }
        // El listener se inyecta o se abre TCP. Con esto el worker deja de nombrar `TcpListener`
        // y de nombrar `TcpStream`: sirve por el transporte que le den, sea TCP, QUIC o memoria.
        let listener: Arc<dyn crate::TransportListener> = match config.listener {
            Some(listener) => listener,
            None => Arc::new(
                crate::TcpStreamListener::bind(config.listen)
                    .await
                    .map_err(|error| {
                        io_error("bind del worker", std::io::Error::other(error.to_string()))
                    })?,
            ),
        };
        let state = Arc::new(WorkerState {
            node_id: config.node_id,
            model: config.model,
            layers: config.layers,
            routing: RwLock::new(config.routing),
            own_addr: listener.local_addr().ok(),
            data_plane: config.data_plane,
            d_model: RwLock::new(d_model),
            request_timeout: config.request_timeout,
            max_concurrent: config.max_concurrent.max(1),
            served: AtomicU64::new(0),
            failed: AtomicU64::new(0),
            in_flight: AtomicU32::new(0),
            ewma_us: AtomicU64::new(0),
            pool: config
                .connector
                .map_or_else(PeerPool::new, PeerPool::with_connector)
                .with_codec(config.codec),
            token: config.token,
            gate: Arc::new(ServiceGate::new()),
            admission: config.admission,
        });
        Ok(Self { state, listener })
    }

    /// Dirección efectiva de escucha.
    ///
    /// # Errors
    /// Devuelve [`WorkerError::Io`] si el sistema no informa de la dirección local.
    pub fn local_addr(&self) -> Result<SocketAddr, WorkerError> {
        self.listener
            .local_addr()
            .map_err(|source| io_error("local_addr", std::io::Error::other(source.to_string())))
    }

    /// Compuerta de servicio del nodo.
    ///
    /// Es el asa que el guardián del host necesita: la política vive en el plano de control
    /// (que sí puede depender de este crate), y el worker sólo obedece.
    #[must_use]
    pub fn gate(&self) -> Arc<ServiceGate> {
        Arc::clone(&self.state.gate)
    }

    /// Estado compartido (para el orquestador y los tests).
    #[must_use]
    pub fn state(&self) -> &Arc<WorkerState> {
        &self.state
    }

    /// Sirve peticiones hasta que se cierre el socket.
    ///
    /// # Errors
    /// Devuelve [`WorkerError::Io`] si el bucle de aceptación falla de forma irrecuperable.
    pub async fn serve(self) -> Result<(), WorkerError> {
        self.serve_with_shutdown(std::future::pending::<()>()).await
    }

    /// Sirve peticiones hasta que el futuro `shutdown` se resuelva.
    ///
    /// # Errors
    /// Devuelve [`WorkerError::Io`] si el bucle de aceptación falla de forma irrecuperable.
    ///
    /// # Cierre ordenado
    ///
    /// Las conexiones vivas se rastrean en un [`JoinSet`](tokio::task::JoinSet) en lugar de
    /// lanzarse detachadas. Con `tokio::spawn` suelto, el `JoinHandle` se descarta y la tarea
    /// sigue ejecutándose después de que el worker se declare detenido: el socket permanece
    /// abierto, el `Arc<WorkerState>` no se libera y no hay forma de pararla desde fuera. Al
    /// terminar, aquí se abortan todas y se espera a que suelten el socket.
    pub async fn serve_with_shutdown<S>(self, shutdown: S) -> Result<(), WorkerError>
    where
        S: std::future::Future<Output = ()> + Send,
    {
        let address = self.local_addr()?;
        let node_id = self.state.node_id.clone();
        info!(
            node = %node_id,
            %address,
            layers = ?self.state.layers,
            "worker escuchando"
        );
        tokio::pin!(shutdown);
        let mut connections: tokio::task::JoinSet<()> = tokio::task::JoinSet::new();
        loop {
            tokio::select! {
                () = &mut shutdown => {
                    break;
                }
                accepted = self.listener.accept() => {
                    let stream = accepted
                        .map_err(|source| io_error("accept", std::io::Error::other(source.to_string())))?;
                    let peer = stream
                        .peer()
                        .unwrap_or_else(|| SocketAddr::from(([0, 0, 0, 0], 0)));
                    let state = Arc::clone(&self.state);
                    connections.spawn(async move {
                        if let Err(error) = handle_connection(stream, peer, state).await {
                            debug!(%peer, %error, "conexión terminada");
                        }
                    });
                }
                // Recoge las conexiones que terminan solas para no acumular handles de
                // tareas ya finalizadas durante una sesión larga.
                Some(_) = connections.join_next(), if !connections.is_empty() => {}
            }
        }
        // Corta lo que siga en vuelo y espera: cada `handle_connection` suelta su `TcpStream`
        // al salir, así que aquí se cierran los sockets de verdad.
        let abandoned = connections.len();
        connections.shutdown().await;
        if abandoned > 0 {
            warn!(node = %node_id, abandoned, "conexiones cortadas al detener el worker");
        }
        info!(node = %node_id, "worker detenido");
        Ok(())
    }
}

async fn handle_connection(
    mut stream: Box<dyn crate::TransportStream>,
    peer: SocketAddr,
    state: Arc<WorkerState>,
) -> Result<(), WorkerError> {
    loop {
        let bytes = match stream.recv_frame().await {
            Ok(bytes) => bytes,
            // El par cerró: es el final normal de una conexión, no un error del nodo.
            Err(crate::TransportError::Closed) => return Ok(()),
            Err(error) => {
                warn!(%peer, %error, "trama ilegible");
                return Err(WorkerError::Peer {
                    peer: peer.to_string(),
                    detail: format!("lectura de trama: {error}"),
                });
            }
        };
        // Se acepta cualquiera de los dos códec: el extremo que escribe decide, y rechazar el
        // formato que uno mismo no usa convertiría un despliegue por fases en una caída.
        let codec = Frame::detect_codec(&bytes);
        let frame = match Frame::decode_auto(&bytes) {
            Ok(frame) => frame,
            Err(error) => {
                warn!(%peer, %error, "trama ilegible");
                return Err(error);
            }
        };
        let request_id = frame.header.request_id.clone();
        // El token se comprueba antes de tocar el estado y antes de responder cualquier otra
        // cosa: una trama sin token no debe poder sondear qué capas sirve un nodo ni cuánta
        // carga lleva. La respuesta de error no revela nada más que el rechazo.
        if let Some(expected) = state.token.as_deref() {
            let presented = frame.header.auth.as_deref().unwrap_or("");
            if !constant_time_eq(presented.as_bytes(), expected.as_bytes()) {
                state.failed.fetch_add(1, Ordering::Relaxed);
                warn!(%peer, node = %state.node_id, "trama rechazada: token de enjambre inválido");
                let rejection =
                    Frame::new(HopHeader::error(request_id, TOKEN_REJECTION), Vec::new());
                send_frame(&mut *stream, &rejection, codec).await?;
                return Ok(());
            }
        }
        let response = match frame.header.op {
            // La compuerta se consulta **antes** de tocar el plano de datos: si el nodo ha
            // cedido el host, no se debe ni empezar el trabajo. `Health` y `Describe` siguen
            // respondiendo para que el orquestador vea que el nodo está vivo y pausado, no
            // caído; sólo `Forward` se rechaza.
            Op::Forward => {
                // El modo del nodo se consulta **antes** que la compuerta. El modo es la
                // decisión más externa (¿este nodo participa?, ¿con qué capacidad?) y la
                // compuerta es una cesión temporal del host; un nodo que además está
                // pausado debe contestar lo que diga su modo, no "pausado" por defecto.
                let by_mode =
                    state
                        .admission()
                        .and_then(|admission| match admission.admit_forward() {
                            ForwardDecision::Accept => None,
                            ForwardDecision::Reject(reason) => Some(reason),
                        });
                if let Some(reason) = by_mode {
                    state.failed.fetch_add(1, Ordering::Relaxed);
                    debug!(%peer, node = %state.node_id, reason, "petición rechazada por el modo del nodo");
                    Frame::new(HopHeader::error(request_id, reason), Vec::new())
                } else if let Some(rejection) = state.gate.rejection() {
                    state.failed.fetch_add(1, Ordering::Relaxed);
                    debug!(%peer, node = %state.node_id, "petición rechazada: nodo pausado");
                    Frame::new(HopHeader::error(request_id, rejection), Vec::new())
                } else {
                    match handle_forward(&state, frame).await {
                        Ok(response) => response,
                        Err(error) => {
                            state.failed.fetch_add(1, Ordering::Relaxed);
                            warn!(node = %state.node_id, %error, "forward fallido");
                            Frame::new(HopHeader::error(request_id, error.to_string()), Vec::new())
                        }
                    }
                }
            }
            Op::Health => Frame::new(state.health().await, Vec::new()),
            Op::Describe => Frame::new(state.describe().await, Vec::new()),
            Op::Shutdown => {
                let response = Frame::new(HopHeader::query(Op::Shutdown), Vec::new());
                send_frame(&mut *stream, &response, codec).await?;
                info!(node = %state.node_id, "shutdown solicitado");
                return Ok(());
            }
            Op::Error | Op::ForwardResult | Op::Unknown => Frame::new(
                HopHeader::error(request_id, "operación no soportada por el servidor"),
                Vec::new(),
            ),
        };
        send_frame(&mut *stream, &response, codec).await?;
    }
}

/// Envía una trama por un flujo de transporte, con el códec indicado.
///
/// La trama se serializa primero porque el flujo transporta **bytes**. A diferencia del motor
/// antiguo, aquí no hay cabecera extra que aсadir: el flujo de TCP ya usa el mismo prefijo de la
/// trama y el de QUIC también, así que el cable es idéntico en los dos.
///
/// El códec de la respuesta es el de la petición: quien escribe compacto está en un enlace
/// restringido y contestarle en JSON le costaría los bytes que acaba de ahorrar.
async fn send_frame(
    stream: &mut dyn crate::TransportStream,
    frame: &Frame,
    codec: crate::frame::Codec,
) -> Result<(), WorkerError> {
    let bytes = frame.encode_with(codec)?;
    stream
        .send_frame(&bytes)
        .await
        .map_err(|error| WorkerError::Peer {
            peer: stream.peer().map_or_else(
                || "transporte sin dirección".to_owned(),
                |peer| peer.to_string(),
            ),
            detail: format!("envío de trama: {error}"),
        })
}

async fn handle_forward(state: &Arc<WorkerState>, frame: Frame) -> Result<Frame, WorkerError> {
    let start = Instant::now();
    let Frame { header, payload } = frame;
    let next_layer = header.next_layer;
    // `d_model` se inicializa perezosamente la primera vez y a partir de ahí solo se lee.
    //
    // Antes se pedía `write()` en **cada** petición: como `tokio::sync::RwLock` serializa
    // a los escritores, todos los `forward` concurrentes del nodo hacían cola en un
    // cerrojo exclusivo para leer un `u32` que ya no cambiaba. Ahora el camino caliente
    // es una lectura compartida y la escritura solo ocurre en la primera petición.
    let mut d_model = *state.d_model.read().await;
    if d_model == 0 {
        let mut guard = state.d_model.write().await;
        if *guard == 0 {
            *guard = header.cols.max(1);
        }
        d_model = *guard;
    }
    let buffer = ActivationBuffer::new(&payload, header.rows, header.cols)
        .map_err(|error| WorkerError::Activations(error.to_string()))?;
    if buffer.cols() != d_model {
        return Err(WorkerError::Activations(format!(
            "{} espera d_model={d_model}, recibió {}",
            state.node_id,
            buffer.cols()
        )));
    }
    let Some(fragment) = state.fragment_starting_at(next_layer) else {
        return Err(WorkerError::UnservableLayer {
            node: state.node_id.clone(),
            layer: next_layer,
            layers: format!(
                "{:?}",
                state
                    .layers
                    .iter()
                    .map(|range| (range.first, range.last))
                    .collect::<Vec<_>>()
            ),
        });
    };
    let Some(plane) = state.data_plane.as_ref() else {
        return Err(WorkerError::Config(
            "el nodo no tiene plano de datos configurado".to_owned(),
        ));
    };

    state.in_flight.fetch_add(1, Ordering::Relaxed);
    let request = ForwardRequest {
        request_id: header.request_id.clone().unwrap_or_default(),
        layer_start: next_layer,
        token_count: header.rows,
        d_model,
        activations: payload.to_vec(),
        want_trace: true,
    };
    let response = plane.forward(request).await;
    let elapsed = start.elapsed();
    state.in_flight.fetch_sub(1, Ordering::Relaxed);
    state.record_latency(elapsed);
    let response = response?;
    state.served.fetch_add(1, Ordering::Relaxed);

    // La traza se **mueve** del encabezado en vez de clonarse: `header` deja de hacer falta en
    // este punto, así que la copia era un `Vec<String>` (con una `String` por nodo visitado)
    // asignado por salto en el camino caliente. Se desestructura entero para que el movimiento de
    // cada campo sea explícito y no quede un `header` a medias.
    let HopHeader {
        request_id,
        trace,
        tried,
        ..
    } = header;
    let mut trace = trace;
    trace.extend(response.trace.iter().cloned());
    if !trace.iter().any(|node| node == &state.node_id) {
        trace.push(state.node_id.clone());
    }
    let layer_end = response.layer_end.min(fragment.last);
    let capa_siguiente = layer_end + 1;

    // Las alternativas se prueban **en el orden que fijó el plano de control**. Si no hay ninguna
    // configurada para esta capa, el nodo es el final de la cadena y devuelve el resultado: eso no
    // es un fallo, es que nadie más tiene capas que ejecutar.
    let mut intentadas = tried;
    if let Some(propia) = state.own_addr {
        let texto = propia.to_string();
        if !intentadas.contains(&texto) {
            intentadas.push(texto);
        }
    }
    let destinos = state.alternativas(capa_siguiente, &intentadas).await;
    if destinos.is_empty() {
        return Ok(fin_de_cadena(
            state, request_id, response, trace, layer_end, d_model, elapsed,
        ));
    }

    let mut fallos: Vec<String> = Vec::new();
    for peer in destinos {
        let mut traza_salida = intentadas.clone();
        traza_salida.push(peer.to_string());
        let upstream = Frame::new(
            HopHeader {
                op: Op::Forward,
                request_id: request_id.clone(),
                next_layer: capa_siguiente,
                rows: response.token_count,
                cols: response.d_model,
                trace: trace.clone(),
                tried: traza_salida,
                ..HopHeader::default()
            },
            response.activations.clone(),
        );
        match tokio::time::timeout(state.request_timeout, state.pool.send(peer, &upstream)).await {
            // La alternativa contestó: se devuelve su respuesta tal cual, sin reenviar de nuevo.
            Ok(Ok(respuesta)) => return Ok(respuesta),
            Ok(Err(error)) => fallos.push(format!("{peer}: {error}")),
            Err(_) => fallos.push(format!(
                "{peer}: timeout de {} ms",
                state.request_timeout.as_millis()
            )),
        }
    }

    // Se agotaron todas. El error nombra la capa y **cada** dirección probada: un mensaje que sólo
    // dijera «el par falló» con la última ocultaría que la primera también cayó.
    Err(WorkerError::NoRoute {
        layer: capa_siguiente,
        tried: fallos,
    })
}

/// Respuesta de un nodo que no tiene a quién reenviar: es el final de la cadena.
fn fin_de_cadena(
    state: &WorkerState,
    request_id: Option<String>,
    response: mesh_proto::ForwardResponse,
    trace: Vec<String>,
    layer_end: u32,
    d_model: u32,
    elapsed: std::time::Duration,
) -> Frame {
    let compute_us = (response.compute_ms * 1000.0) as u64;
    Frame::new(
        HopHeader {
            op: Op::ForwardResult,
            request_id,
            rows: response.token_count,
            cols: response.d_model,
            trace,
            node_id: Some(state.node_id.clone()),
            last_layer: Some(layer_end),
            compute_us: Some(compute_us.max(u64::try_from(elapsed.as_micros()).unwrap_or(0))),
            load: Some(state.load()),
            latency_ms: Some(state.latency_ms()),
            served_requests: Some(state.served()),
            failed_requests: Some(state.failed()),
            layers: vec![(state.layers.first().map_or(0, |r| r.first), layer_end)],
            d_model: Some(d_model),
            ..HopHeader::default()
        },
        response.activations,
    )
}

#[cfg(test)]
mod tests {
    //! Verifica que el worker habla por la abstracción de transporte y no por el socket directo.

    #![allow(clippy::unwrap_used, clippy::expect_used, clippy::too_many_lines)]

    use std::sync::atomic::AtomicUsize;

    use super::*;

    use crate::TransportBackend;
    use crate::frame::{Frame, HopHeader, Op};
    use crate::transport::TransportError;

    /// Listener que envuelve al real y cuenta cuántos flujos acepta.
    ///
    /// El contador es la prueba: si el worker siguiera usando `TcpStream` directamente, valdría
    /// cero por más peticiones que se hicieran. Con la abstracción de flujos lo que se cuenta es
    /// el `accept`, que es el punto exacto donde el worker deja de saber qué hay debajo.
    #[derive(Debug)]
    struct ContadorListener {
        aceptados: AtomicUsize,
        dentro: crate::TcpStreamListener,
    }

    impl ContadorListener {
        async fn nuevo(address: SocketAddr) -> Self {
            Self {
                aceptados: AtomicUsize::new(0),
                dentro: crate::TcpStreamListener::bind(address)
                    .await
                    .expect("bind del listener"),
            }
        }
    }

    #[async_trait::async_trait]
    impl crate::TransportListener for ContadorListener {
        fn backend(&self) -> TransportBackend {
            TransportBackend::Tcp
        }

        fn local_addr(&self) -> Result<SocketAddr, TransportError> {
            self.dentro.local_addr()
        }

        async fn accept(&self) -> Result<Box<dyn crate::TransportStream>, TransportError> {
            self.aceptados
                .fetch_add(1, std::sync::atomic::Ordering::Relaxed);
            self.dentro.accept().await
        }
    }

    fn config(listen: SocketAddr) -> WorkerConfig {
        let plane = DataPlane::new("http://127.0.0.1:1", Duration::from_millis(200))
            .expect("endpoint válido");
        WorkerConfig::new(
            "transporte",
            listen,
            vec![LayerRange::new(0, 3).expect("rango válido")],
            plane,
        )
        .expect("configuración válida")
    }

    /// Abre una conexión **por el transporte** y manda un `health`.
    ///
    /// No se usa `Frame::write_to` sobre un socket crudo porque desde la `v2.3.0` el cable no es la
    /// trama: el transporte escribe su propia longitud delante
    /// ([`crate::transport::FRAME_LEN_BYTES`]). Un test que escriba la trama desnuda en el socket
    /// mide un formato que ya no existe.
    async fn saludar_por_el_transporte(address: SocketAddr) -> Frame {
        use crate::transport::TransportConnector;

        let mut stream = crate::TcpStreamConnector
            .connect(address)
            .await
            .expect("conecta por el transporte");
        let peticion = Frame::new(HopHeader::query(Op::Health), Vec::new());
        stream
            .send_frame(&peticion.encode().expect("codifica health"))
            .await
            .expect("envía health");
        let bytes = stream.recv_frame().await.expect("lee health");
        Frame::decode_auto(&bytes).expect("decodifica health")
    }

    #[tokio::test]
    async fn el_worker_pide_flujos_al_listener_inyectado() {
        let listener =
            Arc::new(ContadorListener::nuevo("127.0.0.1:0".parse().expect("dirección")).await);
        let mut cfg = config("127.0.0.1:0".parse().expect("dirección"));
        cfg.listener = Some(Arc::clone(&listener) as Arc<dyn crate::TransportListener>);

        let worker = Worker::bind(cfg).await.expect("bind");
        let address = worker.local_addr().expect("dirección local");
        let handle = tokio::spawn(async move { worker.serve().await });

        let response = saludar_por_el_transporte(address).await;
        assert_eq!(response.header.op, Op::Health);

        // Una conexión aceptada => el listener inyectado se usó. El valor exacto depende de
        // cuántas conexiones abra el runtime, pero cero sería un fallo del cableado.
        let aceptados = listener
            .aceptados
            .load(std::sync::atomic::Ordering::Relaxed);
        assert!(
            aceptados >= 1,
            "el worker no pidió ningún flujo al listener: sigue hablando con el socket directo"
        );

        // Una segunda conexión debe volver a pasar por el listener.
        let segunda = saludar_por_el_transporte(address).await;
        assert_eq!(segunda.header.op, Op::Health);
        assert!(
            listener
                .aceptados
                .load(std::sync::atomic::Ordering::Relaxed)
                > aceptados,
            "la segunda conexión no pasó por el listener inyectado"
        );

        handle.abort();
    }

    #[tokio::test]
    async fn el_listener_por_defecto_habla_el_mismo_cable() {
        // Sin inyectar nada, el worker abre TCP; un cliente que use el transporte debe
        // entenderse. Esto fija la compatibilidad del formato de cable.
        let worker = Worker::bind(config("127.0.0.1:0".parse().expect("dirección")))
            .await
            .expect("bind");
        let address = worker.local_addr().expect("dirección local");
        let handle = tokio::spawn(async move { worker.serve().await });

        let raw = saludar_por_el_transporte(address).await;
        assert_eq!(raw.header.op, Op::Health);

        handle.abort();
    }
}
