//! Orquestador del clúster: despliegue, monitorización y failover.
//!
//! El orquestador es el pegamento del plano de control: pide el plan al planificador,
//! levanta un worker por nodo, escribe la tabla de reenvío de cada worker, sondea la
//! salud y, cuando un nodo deja de responder, invoca al router y reescribe la
//! topología.
//!
//! Los workers se despliegan **en el mismo proceso** (tareas de Tokio con sockets
//! propios), que es lo que permite levantar y matar nodos reales en los tests sin
//! contenedores ni máquinas virtuales. `hecate-node serve` arranca un nodo por equipo y
//! `hecate-node orchestrate` coordina un clúster de nodos remotos.

#![deny(missing_docs)]

pub mod backend_selector;
pub mod cell_failover;
pub mod cell_health;
pub mod host_guard;
pub mod jev;
pub mod mode_controller;
pub mod speculative;
pub mod supervisor;
pub mod swarm;
pub mod telomerase;
pub mod tissue_topology;

pub use backend_selector::{
    BackendChoice, VLLM_VRAM_THRESHOLD_GB, is_heterogeneous, plan_backends, select_backend,
};
pub use cell_failover::{CellFailover, FALLOS_PARA_CAIDA, SinAlternativa};
pub use cell_health::{
    CellHealth, SUELO_DEL_FACTOR, TEMPERATURA_CRITICA_C, TEMPERATURA_DEGRADACION_C,
};
pub use host_guard::{
    AdaptiveWorker, DEFAULT_CPU_THRESHOLD, DEFAULT_HYSTERESIS, DEFAULT_MEMORY_PAUSE_THRESHOLD,
    DEFAULT_MEMORY_THRESHOLD, DEFAULT_PAUSE_THRESHOLD, DEFAULT_PROCESS_CPU_THRESHOLD,
    EnforcementReport, GuardError, HostMetrics, HostResourceGuard, NodeWorker, ThrottleAction,
    downgrade_chain, worker_for,
};
pub use jev::{
    DEFAULT_ENDPOINT, DEFAULT_TIMEOUT, DecisionSource, DecisionState, JevClient, JevConfig,
    JevDecision, JevError, RouteDecision, build_request, candidates_for, parse_decision,
};
pub use mode_controller::{
    ClusterRole, DEGRADED_REJECTION, DegradationReason, HecateModeController, MIN_CLUSTER_PEERS,
    ModeAdmission, ModeAdmissionPolicy, ModeConfig, ModeController, ModeError, NodeMode,
    PeerHealth, TransitionReceipt,
};
pub use speculative::{
    SeededRng, SpeculativeConfig, SpeculativeReport, SpeculativeRound, expected_acceptance,
    simulate, speculative_round, total_variation,
};
pub use supervisor::{GatedWorker, GuardSupervisor, NO_HOT_SWAP, PauseOnlyWorker};
pub use swarm::{GrowthRecord, Swarm, SwarmConfig, SwarmStatus, cold_node_states};
pub use telomerase::{
    DEFAULT_MERGE_INTERVAL, GrpcTelomeraseLink, MergeReport, TelomeraseLink, TelomeraseRoundError,
    telomerase_round,
};
pub use tissue_topology::{
    AnuncioDeCelula, CellId, CelulaDelTejido, PoliticaDeCascada, ResumenDelTejido, TissueTopology,
};

use std::collections::BTreeMap;
use std::net::SocketAddr;
use std::sync::Arc;
use std::sync::atomic::{AtomicBool, AtomicU64, Ordering};
use std::time::{Duration, SystemTime, UNIX_EPOCH};

use mesh_router::{
    FailoverOptions, NodeState, NodeStates, Route, RouteWeights, RoutingRequest, failover,
    score_route,
};
use mesh_scheduler::{
    AssignOptions, LayerRange, NodeCapacity, ShardingPlan, assign_layers, rebalance,
};
use mesh_worker_net::{DataPlane, RoutingTable, Worker, WorkerClient, WorkerConfig, WorkerState};
use serde::{Deserialize, Serialize};
use thiserror::Error;
use tokio::task::JoinHandle;
use tracing::{info, warn};

/// Puerto base por defecto de los nodos que no declaran uno.
///
/// `0` significa **puerto efímero**: el sistema operativo asigna uno libre y el worker
/// informa de su dirección efectiva. Es el valor correcto por defecto porque permite
/// convivir con otros procesos (y con otros clústeres de prueba) sin colisiones; un
/// despliegue real fija `--base-port` para tener direcciones estables.
pub const DEFAULT_BASE_PORT: u16 = 0;

/// Estado del clúster.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum ClusterState {
    /// Construyendo el plan y desplegando workers.
    Initializing,
    /// Todos los nodos sanos.
    Healthy,
    /// Sirviendo con un modelo reducido por falta de réplicas.
    Degraded,
    /// Sin ruta posible.
    Failed,
    /// Detenido de forma ordenada.
    Stopped,
}

/// Error del clúster.
#[derive(Debug, Error)]
pub enum ClusterError {
    /// La topología es inválida.
    #[error("topología inválida: {0}")]
    Topology(String),
    /// No se pudo desplegar o contactar un worker.
    #[error("worker {node}: {detail}")]
    Worker {
        /// Nodo afectado.
        node: String,
        /// Detalle del fallo.
        detail: String,
    },
    /// El plan de reparto no se pudo calcular.
    #[error("planificador: {0}")]
    Scheduler(#[from] mesh_scheduler::ShardingError),
    /// El router no encontró ruta.
    #[error("router: {0}")]
    Router(#[from] mesh_router::RoutingError),
}

/// Evento del clúster, útil para logs y para la API de estado.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ClusterEvent {
    /// Momento del evento (segundos desde epoch).
    pub timestamp: u64,
    /// Tipo: `start`, `failover`, `degrade`, `failure`, `stop`.
    pub kind: String,
    /// Nodo implicado, si lo hay.
    pub node_id: Option<String>,
    /// Descripción legible.
    pub detail: String,
}

/// Resuelve el endpoint gRPC del plano de datos de un nodo.
pub type DataPlaneLocator = Arc<dyn Fn(&str) -> Option<String> + Send + Sync>;

/// Configuración del clúster.
#[derive(Clone)]
pub struct ClusterConfig {
    /// Capacidades declaradas de los nodos.
    pub nodes: Vec<NodeCapacity>,
    /// Capas del modelo NCM.
    pub total_layers: u32,
    /// Opciones del reparto.
    pub assign: AssignOptions,
    /// Pesos del coste de enrutamiento.
    pub route_weights: RouteWeights,
    /// Modelo reducido para el modo degradado (`None` prohíbe degradar).
    pub fallback_model: Option<String>,
    /// Intervalo de sondeo de salud.
    pub health_interval: Duration,
    /// Sondeos fallidos consecutivos antes de declarar la caída.
    pub failure_threshold: u32,
    /// Nombre del modelo completo.
    pub model: String,
    /// Puerto base para nodos que no declaran uno.
    pub base_port: u16,
    /// Resolución del endpoint gRPC por nodo.
    pub data_plane_locator: DataPlaneLocator,
    /// Timeout de las llamadas al plano de datos.
    pub request_timeout: Duration,
    /// Token compartido del enjambre que los nodos del clúster deben exigir.
    ///
    /// `None` deja los nodos abiertos, que es lo razonable en un único equipo de desarrollo.
    /// En cuanto el clúster cruza una red, el token debe estar puesto: sin él cualquier
    /// proceso de la LAN puede pedir `health`, leer la topología o consumir cómputo.
    pub token: Option<String>,
}

impl std::fmt::Debug for ClusterConfig {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        formatter
            .debug_struct("ClusterConfig")
            .field("nodes", &self.nodes)
            .field("total_layers", &self.total_layers)
            .field("assign", &self.assign)
            .field("route_weights", &self.route_weights)
            .field("fallback_model", &self.fallback_model)
            .field("health_interval", &self.health_interval)
            .field("failure_threshold", &self.failure_threshold)
            .field("model", &self.model)
            .field("base_port", &self.base_port)
            .field("request_timeout", &self.request_timeout)
            .finish_non_exhaustive()
    }
}

impl ClusterConfig {
    /// Configuración mínima sin plano de datos (solo útil para probar la topología).
    ///
    /// # Errors
    /// Devuelve [`ClusterError::Topology`] si la lista de nodos o de capas es vacía.
    pub fn new(nodes: Vec<NodeCapacity>, total_layers: u32) -> Result<Self, ClusterError> {
        if nodes.is_empty() {
            return Err(ClusterError::Topology(
                "se necesita al menos un nodo".to_owned(),
            ));
        }
        if total_layers == 0 {
            return Err(ClusterError::Topology(
                "total_layers debe ser positivo".to_owned(),
            ));
        }
        Ok(Self {
            nodes,
            total_layers,
            assign: AssignOptions::default(),
            route_weights: RouteWeights::default(),
            fallback_model: Some(mesh_router::DEFAULT_FALLBACK_MODEL.to_owned()),
            health_interval: Duration::from_millis(250),
            failure_threshold: 2,
            model: "ncm-full".to_owned(),
            base_port: DEFAULT_BASE_PORT,
            data_plane_locator: Arc::new(|_| None),
            request_timeout: Duration::from_secs(5),
            token: None,
        })
    }

    /// Exige el token del enjambre en todos los nodos del clúster.
    #[must_use]
    pub fn with_token(mut self, token: impl Into<String>) -> Self {
        self.token = Some(token.into());
        self
    }

    /// Resuelve el endpoint de cada nodo con la misma URL.
    #[must_use]
    pub fn with_shared_data_plane(mut self, endpoint: impl Into<String>) -> Self {
        let endpoint = endpoint.into();
        self.data_plane_locator = Arc::new(move |_| Some(endpoint.clone()));
        self
    }

    /// Resuelve el endpoint de cada nodo con un mapa `node_id -> url`.
    #[must_use]
    pub fn with_data_plane_map(mut self, map: BTreeMap<String, String>) -> Self {
        let map = Arc::new(map);
        self.data_plane_locator = Arc::new(move |node_id| map.get(node_id).cloned());
        self
    }

    /// Resuelve el endpoint de cada nodo con una función.
    #[must_use]
    pub fn with_data_plane_locator(mut self, locator: DataPlaneLocator) -> Self {
        self.data_plane_locator = locator;
        self
    }

    /// Ajusta la fracción de cabeza replicada.
    #[must_use]
    pub const fn with_head_ratio(mut self, ratio: f64) -> Self {
        self.assign.replicate_head_ratio = ratio;
        self
    }

    /// Ajusta el intervalo de sondeo.
    #[must_use]
    pub const fn with_health_interval(mut self, interval: Duration) -> Self {
        self.health_interval = interval;
        self
    }

    /// Ajusta el umbral de fallos consecutivos.
    #[must_use]
    pub const fn with_failure_threshold(mut self, threshold: u32) -> Self {
        self.failure_threshold = threshold;
        self
    }

    /// Ajusta el número mínimo de capas por nodo.
    #[must_use]
    pub const fn with_min_layers(mut self, min_layers: u32) -> Self {
        self.assign.min_layers_per_node = min_layers;
        self
    }

    /// Ajusta el puerto base de los nodos que no declaran uno.
    #[must_use]
    pub const fn with_base_port(mut self, base_port: u16) -> Self {
        self.base_port = base_port;
        self
    }
}

/// Resumen del estado del clúster.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ClusterStatus {
    /// Estado actual.
    pub state: ClusterState,
    /// Modelo servido.
    pub model: String,
    /// Nodos desplegados.
    pub nodes: Vec<String>,
    /// Nodos declarados caídos.
    pub failed_nodes: Vec<String>,
    /// Ruta activa.
    pub route: Option<Route>,
    /// Plan vigente.
    pub plan: mesh_scheduler::PlanSummary,
    /// Eventos recientes.
    pub events: Vec<ClusterEvent>,
}

struct NodeEntry {
    capacity: NodeCapacity,
    address: SocketAddr,
    state: Arc<WorkerState>,
    client: WorkerClient,
    task: Option<JoinHandle<()>>,
    failures: u32,
    failed: bool,
}

impl NodeEntry {
    fn stop(&mut self) {
        if let Some(task) = self.task.take() {
            task.abort();
        }
    }
}

/// Clúster desplegado y operativo.
pub struct Cluster {
    config: ClusterConfig,
    plan: ShardingPlan,
    entries: BTreeMap<String, NodeEntry>,
    route: Option<Route>,
    state: ClusterState,
    model: String,
    events: Vec<ClusterEvent>,
    shutdown_flag: Arc<AtomicBool>,
    request_counter: AtomicU64,
}

impl Cluster {
    /// Construye el plan, despliega los workers y elige la ruta inicial.
    ///
    /// # Errors
    /// Devuelve [`ClusterError`] si la topología, el plan o el despliegue fallan.
    pub async fn start(config: ClusterConfig) -> Result<Self, ClusterError> {
        let plan = assign_layers(&config.nodes, config.total_layers, config.assign)?;
        let mut cluster = Self {
            plan,
            entries: BTreeMap::new(),
            route: None,
            state: ClusterState::Initializing,
            model: config.model.clone(),
            events: Vec::new(),
            shutdown_flag: Arc::new(AtomicBool::new(false)),
            request_counter: AtomicU64::new(0),
            config,
        };
        cluster.deploy().await?;
        cluster.route = Some(cluster.choose_route()?);
        cluster.rewire().await?;
        cluster.state = ClusterState::Healthy;
        cluster.log("start", None, "clúster desplegado");
        Ok(cluster)
    }

    async fn deploy(&mut self) -> Result<(), ClusterError> {
        for node_id in self.plan.pipeline() {
            if self.entries.contains_key(&node_id) {
                continue;
            }
            let capacity = self
                .config
                .nodes
                .iter()
                .find(|node| node.node_id == node_id)
                .cloned()
                .ok_or_else(|| {
                    ClusterError::Topology(format!("falta la capacidad de {node_id}"))
                })?;
            let port = if capacity.port == 0 {
                self.next_port()
            } else {
                capacity.port
            };
            let listen: SocketAddr = format!("{}:{port}", capacity.host)
                .parse()
                .map_err(|error| ClusterError::Topology(format!("dirección inválida: {error}")))?;
            let layers = self.plan.ranges_of(&node_id).to_vec();
            if layers.is_empty() {
                return Err(ClusterError::Topology(format!("{node_id} sin capas")));
            }
            let data_plane = match (self.config.data_plane_locator)(&node_id) {
                Some(endpoint) => Some(
                    DataPlane::new(endpoint, self.config.request_timeout).map_err(|error| {
                        ClusterError::Worker {
                            node: node_id.clone(),
                            detail: error.to_string(),
                        }
                    })?,
                ),
                None => None,
            };
            let config = WorkerConfig {
                node_id: node_id.clone(),
                listen,
                layers,
                routing: BTreeMap::new(),
                data_plane,
                model: self.config.model.clone(),
                d_model: Some(24),
                request_timeout: self.config.request_timeout,
                max_concurrent: 4,
                token: self.config.token.clone(),
                // El `Cluster` en proceso no aplica admisión por modo: es el banco de pruebas
                // de red y de failover, no un nodo con un `ModeController` propio.
                admission: None,
                // Sin listener inyectado el worker abre TCP, que es el mismo cable que usa
                // producción: si aquí se usara otro, los ensayos de failover no dirían nada del
                // transporte real.
                listener: None,
                connector: None,
                // El banco de pruebas en proceso habla JSON, que es el códec por omisión: si
                // aquí se usara otro, los ensayos de failover medirían un cable que producción
                // no tiene.
                codec: mesh_worker_net::frame::Codec::Json,
                // El banco de pruebas no lanza motores de inferencia, así que no hay caché KV que
                // declarar. `Auto` es exactamente eso: el motor decide, y aquí no hay motor.
                kv_cache_type: mesh_worker_net::KvCacheType::Auto,
            };
            let worker = Worker::bind(config)
                .await
                .map_err(|error| ClusterError::Worker {
                    node: node_id.clone(),
                    detail: error.to_string(),
                })?;
            let address = worker.local_addr().map_err(|error| ClusterError::Worker {
                node: node_id.clone(),
                detail: error.to_string(),
            })?;
            let state = Arc::clone(worker.state());
            let flag = Arc::clone(&self.shutdown_flag);
            let task = tokio::spawn(async move {
                let stop = async move {
                    while !flag.load(Ordering::Relaxed) {
                        tokio::time::sleep(Duration::from_millis(25)).await;
                    }
                };
                let _ = worker.serve_with_shutdown(stop).await;
            });
            info!(node = %node_id, %address, "worker desplegado");
            self.entries.insert(
                node_id.clone(),
                NodeEntry {
                    capacity,
                    address,
                    state,
                    client: WorkerClient::new(address, self.config.request_timeout),
                    task: Some(task),
                    failures: 0,
                    failed: false,
                },
            );
        }
        Ok(())
    }

    fn next_port(&self) -> u16 {
        if self.config.base_port == 0 {
            return 0;
        }
        let used: Vec<u16> = self
            .entries
            .values()
            .map(|entry| entry.address.port())
            .collect();
        let mut port = self.config.base_port;
        while used.contains(&port) {
            port = port.wrapping_add(1);
        }
        port
    }

    /// Escribe la tabla de reenvío de cada worker según la ruta activa.
    ///
    /// La tabla se indexa por **capa siguiente**: tras ejecutar el fragmento que acaba
    /// en `L`, el worker consulta `tabla[L + 1]`. Así un nodo que aparece dos veces en
    /// la cadena (cabeza replicada + cola) reenvía correctamente en cada tramo.
    async fn rewire(&self) -> Result<(), ClusterError> {
        let Some(route) = self.route.as_ref() else {
            return Err(ClusterError::Topology("sin ruta activa".to_owned()));
        };
        let mut tables: BTreeMap<String, RoutingTable> = BTreeMap::new();
        let mut cursor: Option<u32> = None;
        for (index, node_id) in route.nodes.iter().enumerate() {
            let Some(entry) = self.entries.get(node_id) else {
                continue;
            };
            let start = cursor.unwrap_or_else(|| {
                entry
                    .state
                    .layers()
                    .iter()
                    .map(|range| range.first)
                    .min()
                    .unwrap_or(0)
            });
            let Some(segment) = entry
                .state
                .layers()
                .iter()
                .find(|range| range.first == start)
            else {
                return Err(ClusterError::Topology(format!(
                    "{node_id} no puede empezar en la capa {start}"
                )));
            };
            let next_layer = segment.last + 1;
            if let Some(next_node) = route.nodes.get(index + 1)
                && let Some(next_entry) = self.entries.get(next_node)
            {
                // La cabeza de la lista es el siguiente tramo de la ruta, como siempre. Detrás van
                // las **alternativas** que el plan declara para esa misma capa: es la opción B2 del
                // ADR 0022, y es lo que convierte un salto en algo que se puede reintentar sin
                // meter el plan dentro del worker.
                let mut destinos = vec![next_entry.address];
                destinos.extend(self.alternativas(next_layer, next_node));
                destinos.dedup();
                tables
                    .entry(node_id.clone())
                    .or_default()
                    .insert(next_layer, destinos);
            }
            cursor = Some(next_layer);
        }
        for (node_id, entry) in &self.entries {
            let table = tables.get(node_id).cloned().unwrap_or_default();
            entry.state.set_routing(table).await;
            entry.client.disconnect().await;
        }
        Ok(())
    }

    /// Alternativas declaradas para una capa, **ordenadas por latencia declarada**.
    ///
    /// # Por qué latencia declarada y no calidad medida
    ///
    /// Porque la calidad mide respuestas de texto, y un salto no produce texto: transporta
    /// activaciones. Ordenar los saltos por la nota del juez sería aplicar el criterio de un eje a
    /// otro, y el ADR 0022 lo descarta con esas palabras. La latencia de la capacidad es la
    /// propiedad del enlace, que es lo que este salto va a pagar.
    ///
    /// Se excluyen los nodos marcados como caídos y se desempata por identificador para que el
    /// orden sea determinista: dos nodos con la misma latencia declarada producirían si no una
    /// lista distinta en cada `rewire`, y un test que compara trazas se volvería intermitente.
    fn alternativas(&self, capa: u32, primario: &str) -> Vec<SocketAddr> {
        let Some(nodos) = self.plan.redundancy_map.get(&capa) else {
            return Vec::new();
        };
        let mut candidatos: Vec<(&String, &NodeEntry)> = nodos
            .iter()
            .filter(|node_id| node_id.as_str() != primario)
            .filter_map(|node_id| self.entries.get(node_id).map(|entry| (node_id, entry)))
            .filter(|(_, entry)| !entry.failed)
            .collect();
        candidatos.sort_by(|(izquierda_id, izquierda), (derecha_id, derecha)| {
            izquierda
                .capacity
                .latency_ms
                .total_cmp(&derecha.capacity.latency_ms)
                .then_with(|| izquierda_id.cmp(derecha_id))
        });
        candidatos
            .into_iter()
            .map(|(_, entry)| entry.address)
            .collect()
    }

    fn choose_route(&self) -> Result<Route, ClusterError> {
        let states = self.node_states();
        Ok(score_route(
            RoutingRequest::default(),
            &states,
            self.config.route_weights,
            &self.model,
        )?)
    }

    /// Estado de cada nodo tal y como lo ve el router.
    #[must_use]
    pub fn node_states(&self) -> NodeStates {
        let mut states = NodeStates::new();
        for (node_id, entry) in &self.entries {
            let ranges: Vec<LayerRange> = entry.state.layers().to_vec();
            states.insert(
                node_id.clone(),
                NodeState::new(node_id.clone(), ranges)
                    .with_latency_ms(entry.capacity.latency_ms)
                    .with_load(entry.capacity.current_load.max(entry.state.load()))
                    .with_capacity_score(
                        self.plan
                            .scores
                            .get(node_id)
                            .copied()
                            .unwrap_or(mesh_router::DEFAULT_CAPACITY_SCORE),
                    )
                    .with_alive(!entry.failed),
            );
        }
        states
    }

    /// Dirección de escucha de un nodo.
    #[must_use]
    pub fn address_of(&self, node_id: &str) -> Option<SocketAddr> {
        self.entries.get(node_id).map(|entry| entry.address)
    }

    /// Estado interno del worker de un nodo.
    #[must_use]
    pub fn worker_state(&self, node_id: &str) -> Option<&Arc<WorkerState>> {
        self.entries.get(node_id).map(|entry| &entry.state)
    }

    /// Plan vigente.
    #[must_use]
    pub const fn plan(&self) -> &ShardingPlan {
        &self.plan
    }

    /// Ruta activa.
    #[must_use]
    pub const fn route(&self) -> Option<&Route> {
        self.route.as_ref()
    }

    /// Estado actual.
    #[must_use]
    pub const fn state(&self) -> ClusterState {
        self.state
    }

    /// Modelo servido.
    #[must_use]
    pub fn model(&self) -> &str {
        &self.model
    }

    /// Intervalo de sondeo configurado.
    #[must_use]
    pub const fn health_interval(&self) -> Duration {
        self.config.health_interval
    }

    /// Estado completo del clúster.
    #[must_use]
    pub fn status(&self) -> ClusterStatus {
        ClusterStatus {
            state: self.state,
            model: self.model.clone(),
            nodes: self.entries.keys().cloned().collect(),
            failed_nodes: self
                .entries
                .iter()
                .filter(|(_, entry)| entry.failed)
                .map(|(node_id, _)| node_id.clone())
                .collect(),
            route: self.route.clone(),
            plan: self.plan.summary(),
            events: self.events.clone(),
        }
    }

    /// Sondea todos los nodos una vez y aplica failover si alguno supera el umbral.
    ///
    /// # Errors
    /// Devuelve [`ClusterError`] si el failover no se puede aplicar.
    pub async fn monitor_once(&mut self) -> Result<(), ClusterError> {
        if matches!(self.state, ClusterState::Failed | ClusterState::Stopped) {
            return Ok(());
        }
        let mut newly_failed: Vec<String> = Vec::new();
        for (node_id, entry) in &mut self.entries {
            match entry.client.health().await {
                Ok(_) => entry.failures = 0,
                Err(error) => {
                    entry.failures += 1;
                    warn!(node = %node_id, %error, "sondeo de salud fallido");
                    if entry.failures >= self.config.failure_threshold && !entry.failed {
                        entry.failed = true;
                        newly_failed.push(node_id.clone());
                    }
                }
            }
        }
        for node_id in newly_failed {
            self.handle_failure(&node_id).await?;
        }
        Ok(())
    }

    /// Bucle de monitorización hasta que `shutdown` se resuelva.
    ///
    /// # Errors
    /// Propaga los errores de [`Cluster::monitor_once`].
    pub async fn monitor_loop<S>(&mut self, shutdown: S) -> Result<(), ClusterError>
    where
        S: std::future::Future<Output = ()> + Send,
    {
        tokio::pin!(shutdown);
        loop {
            tokio::select! {
                () = &mut shutdown => return Ok(()),
                () = tokio::time::sleep(self.config.health_interval) => {
                    self.monitor_once().await?;
                }
            }
        }
    }

    async fn handle_failure(&mut self, node_id: &str) -> Result<(), ClusterError> {
        let Some(route) = self.route.clone() else {
            return Ok(());
        };
        let states = self.node_states();
        let options = FailoverOptions {
            fallback_model: self.config.fallback_model.as_deref(),
            weights: self.config.route_weights,
        };
        let repaired = failover(&route, &self.plan, node_id, &states, options)?;

        if repaired.degraded {
            let survivors: Vec<NodeCapacity> = self
                .config
                .nodes
                .iter()
                .filter(|node| {
                    self.entries
                        .get(&node.node_id)
                        .is_some_and(|entry| !entry.failed)
                })
                .cloned()
                .collect();
            let live: Vec<String> = repaired
                .nodes
                .iter()
                .filter(|node| self.entries.get(*node).is_some_and(|entry| !entry.failed))
                .cloned()
                .collect();
            if survivors.is_empty() || live.is_empty() {
                self.state = ClusterState::Failed;
                self.route = Some(repaired);
                self.log("failure", Some(node_id.to_owned()), "sin supervivientes");
                return Ok(());
            }
            self.plan = rebalance(&self.plan, &survivors, self.config.assign)?;
            for entry in self.entries.values_mut() {
                if let Some(capacity) = survivors
                    .iter()
                    .find(|node| node.node_id == entry.capacity.node_id)
                {
                    entry.capacity = capacity.clone();
                }
            }
            let mut degraded = repaired;
            degraded.nodes = live;
            self.route = Some(degraded);
            self.rewire().await?;
            self.model = self
                .route
                .as_ref()
                .map_or_else(|| self.config.model.clone(), |route| route.model.clone());
            self.state = ClusterState::Degraded;
            self.log(
                "degrade",
                Some(node_id.to_owned()),
                self.route
                    .as_ref()
                    .map_or_else(String::new, |route| route.reason.clone()),
            );
            return Ok(());
        }

        self.route = Some(repaired.clone());
        self.rewire().await?;
        if self.state != ClusterState::Degraded {
            self.state = ClusterState::Healthy;
        }
        self.log("failover", Some(node_id.to_owned()), repaired.reason);
        Ok(())
    }

    /// Envía activaciones a la cabeza del pipeline activo.
    ///
    /// # Errors
    /// Devuelve [`ClusterError::Worker`] si el pipeline falla.
    pub async fn forward(
        &mut self,
        payload: Vec<u8>,
        rows: u32,
        cols: u32,
    ) -> Result<mesh_worker_net::PipelineResponse, ClusterError> {
        let route = self
            .route
            .clone()
            .ok_or_else(|| ClusterError::Topology("sin ruta activa".to_owned()))?;
        let head = route
            .head()
            .ok_or_else(|| ClusterError::Topology("ruta vacía".to_owned()))?
            .to_owned();
        let entry = self
            .entries
            .get(&head)
            .ok_or_else(|| ClusterError::Worker {
                node: head.clone(),
                detail: "no desplegado".to_owned(),
            })?;
        let first_layer = entry
            .state
            .layers()
            .iter()
            .map(|range| range.first)
            .min()
            .unwrap_or(0);
        let request_id = format!(
            "req-{}",
            self.request_counter.fetch_add(1, Ordering::Relaxed)
        );
        entry
            .client
            .forward(Some(request_id), first_layer, payload, rows, cols)
            .await
            .map_err(|error| ClusterError::Worker {
                node: head,
                detail: error.to_string(),
            })
    }

    /// Detiene un nodo de forma ordenada (útil para probar el failover).
    pub fn stop_node(&mut self, node_id: &str) -> bool {
        match self.entries.get_mut(node_id) {
            Some(entry) => {
                entry.stop();
                true
            }
            None => false,
        }
    }

    /// Detiene todos los workers.
    pub fn shutdown(&mut self) {
        self.shutdown_flag.store(true, Ordering::Relaxed);
        for entry in self.entries.values_mut() {
            entry.stop();
        }
        self.state = ClusterState::Stopped;
        self.log("stop", None, "clúster detenido");
    }

    fn log(&mut self, kind: &str, node_id: Option<String>, detail: impl Into<String>) {
        let detail = detail.into();
        info!(kind, ?node_id, %detail, "evento de clúster");
        self.events.push(ClusterEvent {
            timestamp: SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .map_or(0, |elapsed| elapsed.as_secs()),
            kind: kind.to_owned(),
            node_id,
            detail,
        });
        if self.events.len() > 200 {
            self.events.remove(0);
        }
    }
}

impl Drop for Cluster {
    fn drop(&mut self) {
        self.shutdown_flag.store(true, Ordering::Relaxed);
        for entry in self.entries.values_mut() {
            entry.stop();
        }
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
    use mesh_proto::{
        DataPlaneServer, LayerRange as ProtoRange, deterministic_activations, encode_activations,
    };
    use mesh_worker_net::MockDataPlane;
    use tonic::transport::Server;

    async fn spawn_mock(node_id: &str, layers: &[LayerRange]) -> String {
        let port = mesh_worker_net::testing::free_port();
        let service = MockDataPlane::new(
            node_id,
            "ncm",
            layers
                .iter()
                .map(|range| ProtoRange {
                    first: range.first,
                    last: range.last,
                })
                .collect(),
        );
        let address: SocketAddr = format!("127.0.0.1:{port}").parse().expect("addr");
        tokio::spawn(async move {
            let _ = Server::builder()
                .add_service(DataPlaneServer::new(service))
                .serve(address)
                .await;
        });
        for _ in 0..100 {
            if tokio::net::TcpStream::connect(address).await.is_ok() {
                break;
            }
            tokio::time::sleep(Duration::from_millis(10)).await;
        }
        format!("http://127.0.0.1:{port}")
    }

    async fn cluster_with(
        nodes: Vec<NodeCapacity>,
        total: u32,
        head_ratio: f64,
    ) -> (Cluster, Vec<String>) {
        let probe = assign_layers(&nodes, total, AssignOptions::default()).expect("plan");
        let mut endpoints = BTreeMap::new();
        let mut tasks = Vec::new();
        for node in &nodes {
            let ranges = probe.ranges_of(&node.node_id).to_vec();
            let endpoint = spawn_mock(&node.node_id, &ranges).await;
            endpoints.insert(node.node_id.clone(), endpoint.clone());
            tasks.push(endpoint);
        }
        let config = ClusterConfig::new(nodes, total)
            .expect("config")
            .with_head_ratio(head_ratio)
            .with_health_interval(Duration::from_millis(20))
            .with_failure_threshold(2)
            .with_data_plane_map(endpoints);
        let cluster = Cluster::start(config).await.expect("arranca");
        (cluster, tasks)
    }

    #[tokio::test(flavor = "multi_thread", worker_threads = 4)]
    async fn cluster_serves_a_full_pipeline() {
        let nodes = vec![
            NodeCapacity::new("a", 6.0, 32.0),
            NodeCapacity::new("b", 1.0, 8.0).with_npu(4.0),
        ];
        let (mut cluster, _mocks) = cluster_with(nodes, 12, 0.0).await;
        assert_eq!(cluster.state(), ClusterState::Healthy);
        assert_eq!(cluster.plan().total_layers, 12);
        assert_eq!(
            cluster.route().expect("ruta").nodes,
            vec!["a".to_owned(), "b".to_owned()]
        );

        let (bytes, rows, cols) =
            encode_activations(&deterministic_activations(2, 24)).expect("codifica");
        let response = cluster.forward(bytes, rows, cols).await.expect("forward");
        assert_eq!(response.header.op, mesh_worker_net::Op::ForwardResult);
        assert_eq!(response.payload.len(), 2 * 24 * 4);
        assert_eq!(response.header.last_layer, Some(11));
        assert_eq!(response.header.trace, vec!["a".to_owned(), "b".to_owned()]);
        cluster.shutdown();
        assert_eq!(cluster.state(), ClusterState::Stopped);
        assert_ne!(cluster.status().events.len(), 0);
    }

    #[tokio::test(flavor = "multi_thread", worker_threads = 4)]
    async fn failover_uses_the_head_replica() {
        let nodes = vec![
            NodeCapacity::new("head", 6.0, 32.0),
            NodeCapacity::new("tail", 6.0, 32.0),
        ];
        let (mut cluster, _mocks) = cluster_with(nodes, 12, 0.5).await;
        assert_eq!(cluster.plan().head_layers.map(|head| head.last), Some(5));
        assert!(cluster.stop_node("head"));
        cluster.monitor_once().await.expect("sondeo");
        cluster.monitor_once().await.expect("sondeo");
        let status = cluster.status();
        assert_eq!(status.failed_nodes, vec!["head".to_owned()]);
        assert_eq!(status.state, ClusterState::Healthy);
        let route = cluster.route().expect("ruta");
        assert!(!route.nodes.contains(&"head".to_owned()));
        assert_eq!(route.nodes, vec!["tail".to_owned()]);

        let (bytes, rows, cols) =
            encode_activations(&deterministic_activations(1, 24)).expect("codifica");
        let response = cluster.forward(bytes, rows, cols).await.expect("forward");
        assert_eq!(response.header.trace, vec!["tail".to_owned()]);
    }

    #[tokio::test(flavor = "multi_thread", worker_threads = 4)]
    async fn failover_degrades_when_no_replica_exists() {
        let nodes = vec![
            NodeCapacity::new("a", 8.0, 32.0),
            NodeCapacity::new("b", 2.0, 16.0),
            NodeCapacity::new("c", 1.0, 8.0),
        ];
        let (mut cluster, _mocks) = cluster_with(nodes, 12, 0.1).await;
        assert!(cluster.stop_node("a"));
        cluster.monitor_once().await.expect("sondeo");
        cluster.monitor_once().await.expect("sondeo");
        let status = cluster.status();
        assert_eq!(status.failed_nodes, vec!["a".to_owned()]);
        assert_eq!(status.model, mesh_router::DEFAULT_FALLBACK_MODEL);
        assert_eq!(status.state, ClusterState::Degraded);
        assert_eq!(cluster.plan().total_layers, 12);
        assert_eq!(cluster.plan().primary_owner.len(), 12);
    }

    #[test]
    fn config_validation() {
        assert!(ClusterConfig::new(Vec::new(), 12).is_err());
        let nodes = vec![NodeCapacity::new("a", 1.0, 1.0)];
        assert!(ClusterConfig::new(nodes, 0).is_err());
    }

    #[test]
    fn state_serialises_to_snake_case() {
        let json = serde_json::to_string(&ClusterState::Degraded).expect("serializa");
        assert_eq!(json, "\"degraded\"");
    }
}
