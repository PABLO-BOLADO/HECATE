//! Controlador del modo dual: nodo local (`standalone`) frente a nodo de clúster.
//!
//! Este módulo es el **punto único de decisión** que faltaba. Hasta `v1.3.0` el modo se
//! decidía con un `match` sobre el primer argumento de la CLI, de modo que un nodo
//! arrancado en `serve` no tenía ninguna ruta de código capaz de enterarse de que existía un
//! clúster. Aquí el modo es un valor con transiciones validadas y observables.
//!
//! # Decisiones que conviene conocer antes de tocar esto
//!
//! - **Concurrencia con [`std::sync::RwLock`], no con `tokio::sync::RwLock`.** El trait exige
//!   que [`ModeController::current`] y [`ModeController::on_heartbeat`] sean **sincrónicos**,
//!   y un `tokio::sync::RwLock` no se puede leer sin `await` (`blocking_read` entra en pánico
//!   dentro de un runtime). Los cerrojos de este módulo sólo protegen un enum y un mapa de
//!   salud: no hay E/S dentro, así que un cerrojo bloqueante es lo correcto aquí y no puede
//!   bloquear el executor.
//! - **[`ModeController::transition`] es `async` aunque hoy no haga E/S.** La firma deja sitio
//!   a un sondeo de salud real o a pedir un plan al planificador sin romper el contrato.
//! - **`kv_cache_invalidated` vale siempre `true`.** Es una marca de seguridad, no una
//!   medición: hoy **no existe un almacén de KV en ejecución** —`mesh_worker_net::kv_cache`
//!   es un cuantizador sin estado de sesión—, así que no hay nada que invalidar. El campo
//!   existe para que, cuando haya almacén, quien lo implemente tenga que decidir.
//! - **Cambiar de variante de modelo sigue siendo imposible.** Este módulo no toca el modelo
//!   cargado: `mesh_orchestrator::NO_HOT_SWAP` documenta que el plano de datos todavía no
//!   recarga modelos. Por eso [`NodeMode::Degraded`] no implica servir una variante distinta.

use std::collections::BTreeMap;
use std::sync::{Arc, PoisonError, RwLock};

use mesh_router::NodeId;
use thiserror::Error;
use tracing::warn;

/// Pares sanos mínimos para considerar que hay clúster.
///
/// Dos es el mínimo que hace que el reparto tenga sentido: con un solo par, «clúster» es el
/// modo local con otro nombre y una ruta de red de más.
pub const MIN_CLUSTER_PEERS: usize = 2;

/// Rol del nodo cuando participa en un clúster.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ClusterRole {
    /// Sirve un tramo del modelo base.
    Stage,
    /// Sirve expertos de un modelo particionado.
    Expert,
    /// Sirve el plano de datos completo y delega el resto a los pares.
    Ingress,
}

/// Salud observada de un par.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum PeerHealth {
    /// Responde y sirve.
    Healthy,
    /// Responde, pero con menos capacidad de la declarada.
    Degraded,
    /// No responde.
    Unreachable,
}

impl PeerHealth {
    /// Indica si el par cuenta como sano para formar clúster.
    ///
    /// [`PeerHealth::Degraded`] **no** cuenta: un par degradado puede ser el que provoca la
    /// degradación, no el que la evita.
    #[must_use]
    pub fn is_healthy(self) -> bool {
        matches!(self, Self::Healthy)
    }
}

/// Motivo por el que el nodo está degradado.
///
/// El motivo es un dato, no una cadena libre: quien lo lea puede decidir qué hacer sin
/// interpretar texto.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum DegradationReason {
    /// Un par dejó de estar sano.
    PeerLost {
        /// Par que cayó.
        peer: NodeId,
        /// Pares sanos que quedan.
        remaining: usize,
    },
    /// No hay pares sanos suficientes para el mínimo configurado.
    NotEnoughPeers {
        /// Pares sanos observados.
        healthy: usize,
    },
    /// El host está por encima de umbral y el guardián ha pedido ceder recursos.
    HostPressure {
        /// Métrica que disparó la cesión.
        metric: String,
    },
}

/// Estado del nodo en el mesh.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum NodeMode {
    /// Un nodo sirve su variante local, sin pares.
    Standalone,
    /// N nodos con reparto.
    Cluster {
        /// Rol que asume este nodo dentro del clúster.
        role: ClusterRole,
        /// Pares que forman el clúster, en orden estable.
        peers: Vec<NodeId>,
    },
    /// El pipeline sigue, con menos capacidad y con el motivo escrito.
    Degraded {
        /// Por qué se degradó.
        reason: DegradationReason,
        /// Pares que siguen sanos.
        active_peers: Vec<NodeId>,
    },
}

/// Clase de modo, sin datos. Sirve para comparar estados sin mirar los campos.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum ModeKind {
    /// Modo local.
    Standalone,
    /// Modo clúster.
    Cluster,
    /// Modo degradado.
    Degraded,
}

impl NodeMode {
    /// Devuelve la clase de modo, descartando los datos.
    fn kind(&self) -> ModeKind {
        match self {
            Self::Standalone => ModeKind::Standalone,
            Self::Cluster { .. } => ModeKind::Cluster,
            Self::Degraded { .. } => ModeKind::Degraded,
        }
    }
}

/// Recibo de una transición.
///
/// Existe para que una transición sea **observable**: sin recibo, cambiar de modo es un
/// efecto secundario que nadie puede auditar ni registrar.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct TransitionReceipt {
    /// Estado anterior.
    pub from: NodeMode,
    /// Estado resultante.
    pub to: NodeMode,
    /// Si hay que invalidar la caché de KV.
    ///
    /// Hoy vale siempre `true`, y es deliberado: no existe almacén de KV en ejecución, así
    /// que no se puede saber qué se invalidaría. Cuando exista, este campo podrá ser `false`
    /// en las transiciones que no lo toquen.
    pub kv_cache_invalidated: bool,
}

/// Error del controlador de modo.
#[derive(Debug, Clone, PartialEq, Eq, Error)]
pub enum ModeError {
    /// La transición pedida no es legal desde el estado actual.
    #[error("transición inválida: {0}")]
    InvalidTransition(String),
    /// No hay pares sanos suficientes para formar clúster.
    #[error("no hay suficientes pares sanos para formar clúster (mínimo {MIN_CLUSTER_PEERS})")]
    NotEnoughPeers,
}

/// Controlador del modo de un nodo.
///
/// `transition` recibe `&mut self` a propósito: una transición es un cambio de estado del
/// nodo, no una lectura concurrente. Para compartir el controlador entre tareas se clona
/// ([`HecateModeController`] es barato de clonar) o se envuelve en el cerrojo del llamador.
#[tonic::async_trait]
pub trait ModeController: Send + Sync {
    /// Estado actual del nodo.
    fn current(&self) -> NodeMode;

    /// Aplica la transición o la rechaza.
    ///
    /// Es atómica: si devuelve [`Err`], el estado **no** ha cambiado.
    async fn transition(&mut self, target: NodeMode) -> Result<TransitionReceipt, ModeError>;

    /// Registra un latido de un par.
    ///
    /// Puede disparar una transición por sí solo: esa es la diferencia entre tener un
    /// controlador y tener un enum que alguien consulta de vez en cuando.
    fn on_heartbeat(&mut self, peer: NodeId, health: PeerHealth);
}

/// Configuración del controlador.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct ModeConfig {
    /// Rol que asumirá el nodo al entrar en clúster.
    pub role: ClusterRole,
    /// Pares sanos mínimos para formar clúster.
    ///
    /// Valores por debajo de [`MIN_CLUSTER_PEERS`] se elevan al mínimo al construir el
    /// controlador: un «clúster» de un solo nodo es el modo local con otro nombre.
    pub min_cluster_peers: usize,
}

impl Default for ModeConfig {
    fn default() -> Self {
        Self {
            role: ClusterRole::Stage,
            min_cluster_peers: MIN_CLUSTER_PEERS,
        }
    }
}

/// Estado compartido del controlador.
#[derive(Debug)]
struct Inner {
    /// Modo actual.
    mode: RwLock<NodeMode>,
    /// Última salud conocida de cada par.
    peers: RwLock<BTreeMap<NodeId, PeerHealth>>,
    /// Configuración, ya validada.
    config: ModeConfig,
}

/// Controlador de modo con estado en memoria.
///
/// No hace E/S: la salud de los pares entra por [`ModeController::on_heartbeat`], que es
/// quien tiene la información. Eso lo hace determinista y testeable sin sockets.
#[derive(Clone, Debug)]
pub struct HecateModeController {
    /// Estado compartido entre clones.
    inner: Arc<Inner>,
}

impl Default for HecateModeController {
    fn default() -> Self {
        Self::new(ModeConfig::default())
    }
}

impl HecateModeController {
    /// Crea un controlador en modo [`NodeMode::Standalone`].
    ///
    /// El mínimo de pares se eleva a [`MIN_CLUSTER_PEERS`] si la configuración pide menos.
    #[must_use]
    pub fn new(config: ModeConfig) -> Self {
        let config = ModeConfig {
            role: config.role,
            min_cluster_peers: config.min_cluster_peers.max(MIN_CLUSTER_PEERS),
        };
        Self {
            inner: Arc::new(Inner {
                mode: RwLock::new(NodeMode::Standalone),
                peers: RwLock::new(BTreeMap::new()),
                config,
            }),
        }
    }

    /// Configuración efectiva, con el mínimo ya normalizado.
    #[must_use]
    pub fn config(&self) -> ModeConfig {
        self.inner.config
    }

    /// Última salud conocida de un par.
    #[must_use]
    pub fn observe(&self, peer: &NodeId) -> Option<PeerHealth> {
        self.inner
            .peers
            .read()
            .unwrap_or_else(PoisonError::into_inner)
            .get(peer)
            .copied()
    }

    /// Pares sanos, en orden estable.
    ///
    /// El orden lo fija el [`BTreeMap`], así que dos ejecuciones con la misma entrada
    /// producen la misma lista. Es lo que hace deterministas los tests y los recibos.
    #[must_use]
    pub fn healthy_peers(&self) -> Vec<NodeId> {
        self.inner
            .peers
            .read()
            .unwrap_or_else(PoisonError::into_inner)
            .iter()
            .filter(|(_, health)| health.is_healthy())
            .map(|(peer, _)| peer.clone())
            .collect()
    }

    /// Entra en clúster con los pares sanos observados y el rol configurado.
    ///
    /// Es el atajo que usará la CLI: construye el objetivo a partir de la salud registrada
    /// en lugar de obligar a quien llama a componer la lista a mano.
    ///
    /// # Errors
    ///
    /// Devuelve [`ModeError::NotEnoughPeers`] si no hay pares sanos suficientes, y
    /// [`ModeError::InvalidTransition`] si ya se está en clúster.
    pub async fn enter_cluster(&mut self) -> Result<TransitionReceipt, ModeError> {
        let peers = self.healthy_peers();
        let role = self.inner.config.role;
        self.transition(NodeMode::Cluster { role, peers }).await
    }

    /// Escribe el modo nuevo y devuelve el recibo.
    ///
    /// No valida: la validación vive en [`ModeController::transition`], y este método es el
    /// que usan también las transiciones automáticas que ya han decidido su objetivo.
    fn apply(&self, target: NodeMode) -> TransitionReceipt {
        let mut guard = self
            .inner
            .mode
            .write()
            .unwrap_or_else(PoisonError::into_inner);
        let from = std::mem::replace(&mut *guard, target.clone());
        drop(guard);
        TransitionReceipt {
            from,
            to: target,
            kv_cache_invalidated: true,
        }
    }

    /// Comprueba que un objetivo de clúster tiene pares sanos suficientes.
    fn check_cluster_target(&self, peers: &[NodeId]) -> Result<(), ModeError> {
        let healthy = peers
            .iter()
            .filter(|peer| self.observe(peer).is_some_and(PeerHealth::is_healthy))
            .count();
        if healthy < self.inner.config.min_cluster_peers {
            return Err(ModeError::NotEnoughPeers);
        }
        Ok(())
    }
}

#[tonic::async_trait]
impl ModeController for HecateModeController {
    fn current(&self) -> NodeMode {
        self.inner
            .mode
            .read()
            .unwrap_or_else(PoisonError::into_inner)
            .clone()
    }

    async fn transition(&mut self, target: NodeMode) -> Result<TransitionReceipt, ModeError> {
        let current = self.current();
        if current.kind() == target.kind() {
            return Err(ModeError::InvalidTransition(format!(
                "el nodo ya está en {:?}",
                target.kind()
            )));
        }
        if let NodeMode::Cluster { peers, .. } = &target {
            self.check_cluster_target(peers)?;
        }
        Ok(self.apply(target))
    }

    fn on_heartbeat(&mut self, peer: NodeId, health: PeerHealth) {
        {
            let mut peers = self
                .inner
                .peers
                .write()
                .unwrap_or_else(PoisonError::into_inner);
            peers.insert(peer.clone(), health);
        }

        let healthy = self.healthy_peers();
        let enough = healthy.len() >= self.inner.config.min_cluster_peers;

        match self.current() {
            // En local no se entra en clúster por un latido: subir de modo exige una
            // decisión explícita, para que el arranque no dependa de quién respondió antes.
            NodeMode::Standalone => {}
            NodeMode::Cluster { .. } => {
                if enough {
                    return;
                }
                let target = if healthy.is_empty() {
                    NodeMode::Standalone
                } else {
                    NodeMode::Degraded {
                        reason: DegradationReason::PeerLost {
                            peer,
                            remaining: healthy.len(),
                        },
                        active_peers: healthy,
                    }
                };
                let receipt = self.apply(target);
                warn!(
                    from = ?receipt.from,
                    to = ?receipt.to,
                    "transición automática por pérdida de pares"
                );
            }
            NodeMode::Degraded { .. } => {
                if healthy.is_empty() {
                    let receipt = self.apply(NodeMode::Standalone);
                    warn!(
                        from = ?receipt.from,
                        to = ?receipt.to,
                        "sin pares sanos: se vuelve al modo local"
                    );
                } else {
                    // Refresca la lista de pares activos: si cae otro, el modo no cambia pero
                    // el recibo sí, y el motivo se actualiza con el par que acaba de caer.
                    let receipt = self.apply(NodeMode::Degraded {
                        reason: DegradationReason::PeerLost {
                            peer,
                            remaining: healthy.len(),
                        },
                        active_peers: healthy,
                    });
                    warn!(
                        active = ?receipt.to,
                        "se actualiza el modo degradado"
                    );
                }
            }
        }
    }
}

/// Motivo con el que el nodo rechaza un `Forward` estando degradado.
pub const DEGRADED_REJECTION: &str = "nodo degradado";

/// Política de admisión derivada del modo.
///
/// El valor por defecto es `reject_when_degraded = false` **a propósito**, y conviene saber
/// por qué: el diseño aprobado (`docs/research/03-dual-mode-local-cluster.md`) define
/// [`NodeMode::Degraded`] como «el pipeline sigue, con menos capacidad». Rechazar todo
/// `Forward` en degradado convertiría ese estado en una caída total y contradiría el
/// documento. La regla de «atender solo si hay capacidad local» ya existe y vive en
/// `host_guard` + `ServiceGate`: duplicarla aquí sería una segunda política de capacidad que
/// puede contradecir a la primera.
///
/// Se deja conmutador para quien decida que un nodo degradado no debe atender nada: es una
/// decisión de producto, no de implementación, y por eso no se toma por defecto.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
pub struct ModeAdmissionPolicy {
    /// Rechazar `Forward` cuando el nodo está en [`NodeMode::Degraded`].
    pub reject_when_degraded: bool,
}

/// Puente entre [`HecateModeController`] y el bucle de servicio del worker.
///
/// Implementa `mesh_worker_net::ForwardAdmission`, que es el trait que el worker consulta
/// antes de atender un `Forward`. La implementación vive aquí y no en el worker porque
/// `mesh_orchestrator` depende de `mesh-worker-net` y no al revés: ponerla en el worker
/// crearía un ciclo de dependencias.
#[derive(Debug, Clone)]
pub struct ModeAdmission {
    /// Controlador consultado en cada petición.
    controller: HecateModeController,
    /// Política aplicada al modo actual.
    policy: ModeAdmissionPolicy,
}

impl ModeAdmission {
    /// Crea la admisión con la política por defecto.
    #[must_use]
    pub fn new(controller: HecateModeController) -> Self {
        Self {
            controller,
            policy: ModeAdmissionPolicy::default(),
        }
    }

    /// Crea la admisión con una política explícita.
    #[must_use]
    pub fn with_policy(controller: HecateModeController, policy: ModeAdmissionPolicy) -> Self {
        Self { controller, policy }
    }

    /// Controlador subyacente, para registrar latidos o transicionar.
    #[must_use]
    pub fn controller(&self) -> &HecateModeController {
        &self.controller
    }

    /// Política efectiva.
    #[must_use]
    pub fn policy(&self) -> ModeAdmissionPolicy {
        self.policy
    }
}

impl mesh_worker_net::ForwardAdmission for ModeAdmission {
    fn admit_forward(&self) -> mesh_worker_net::ForwardDecision {
        match self.controller.current() {
            // Un nodo local atiende: no tiene a quién delegar.
            NodeMode::Standalone | NodeMode::Cluster { .. } => {
                mesh_worker_net::ForwardDecision::Accept
            }
            NodeMode::Degraded { .. } => {
                if self.policy.reject_when_degraded {
                    mesh_worker_net::ForwardDecision::Reject(DEGRADED_REJECTION)
                } else {
                    mesh_worker_net::ForwardDecision::Accept
                }
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn peer(id: &str) -> NodeId {
        NodeId::from(id)
    }

    async fn cluster_con_dos_pares() -> HecateModeController {
        let mut controller = HecateModeController::default();
        controller.on_heartbeat(peer("a"), PeerHealth::Healthy);
        controller.on_heartbeat(peer("b"), PeerHealth::Healthy);
        controller
            .enter_cluster()
            .await
            .expect("dos pares sanos forman clúster");
        controller
    }

    #[tokio::test]
    async fn standalone_a_cluster_con_dos_pares_sanos() {
        let controller = cluster_con_dos_pares().await;
        let mode = controller.current();
        let NodeMode::Cluster { role, peers } = &mode else {
            panic!("se esperaba clúster, hay {mode:?}");
        };
        assert_eq!(*role, ClusterRole::Stage);
        assert_eq!(peers, &vec![peer("a"), peer("b")]);
    }

    #[tokio::test]
    async fn el_recibo_documenta_la_transicion() {
        let mut controller = HecateModeController::default();
        controller.on_heartbeat(peer("a"), PeerHealth::Healthy);
        controller.on_heartbeat(peer("b"), PeerHealth::Healthy);
        let receipt = controller.enter_cluster().await.expect("clúster válido");
        assert_eq!(receipt.from, NodeMode::Standalone);
        assert!(matches!(receipt.to, NodeMode::Cluster { .. }));
        assert!(receipt.kv_cache_invalidated);
    }

    #[tokio::test]
    async fn cluster_sin_pares_falla_y_no_cambia_el_estado() {
        let mut controller = HecateModeController::default();
        let error = controller.enter_cluster().await;
        assert_eq!(error, Err(ModeError::NotEnoughPeers));
        assert_eq!(controller.current(), NodeMode::Standalone);
    }

    #[tokio::test]
    async fn un_par_degradado_no_cuenta_como_sano() {
        let mut controller = HecateModeController::default();
        controller.on_heartbeat(peer("a"), PeerHealth::Healthy);
        controller.on_heartbeat(peer("b"), PeerHealth::Degraded);
        assert_eq!(
            controller.enter_cluster().await,
            Err(ModeError::NotEnoughPeers)
        );
        assert_eq!(controller.current(), NodeMode::Standalone);
    }

    #[tokio::test]
    async fn caida_de_un_par_dispara_degradado() {
        let mut controller = cluster_con_dos_pares().await;
        controller.on_heartbeat(peer("a"), PeerHealth::Unreachable);
        let mode = controller.current();
        let NodeMode::Degraded {
            reason,
            active_peers,
        } = &mode
        else {
            panic!("se esperaba degradado, hay {mode:?}");
        };
        assert_eq!(
            reason,
            &DegradationReason::PeerLost {
                peer: peer("a"),
                remaining: 1,
            }
        );
        assert_eq!(active_peers, &vec![peer("b")]);
    }

    #[tokio::test]
    async fn caida_de_todos_los_pares_vuelve_a_local() {
        let mut controller = cluster_con_dos_pares().await;
        controller.on_heartbeat(peer("a"), PeerHealth::Unreachable);
        controller.on_heartbeat(peer("b"), PeerHealth::Unreachable);
        assert_eq!(controller.current(), NodeMode::Standalone);
    }

    #[tokio::test]
    async fn un_tercer_par_caido_actualiza_el_motivo() {
        let mut controller = HecateModeController::default();
        controller.on_heartbeat(peer("a"), PeerHealth::Healthy);
        controller.on_heartbeat(peer("b"), PeerHealth::Healthy);
        controller.on_heartbeat(peer("c"), PeerHealth::Healthy);
        controller.enter_cluster().await.expect("clúster válido");

        controller.on_heartbeat(peer("a"), PeerHealth::Unreachable);
        controller.on_heartbeat(peer("b"), PeerHealth::Unreachable);

        let mode = controller.current();
        let NodeMode::Degraded {
            reason,
            active_peers,
        } = &mode
        else {
            panic!("se esperaba degradado, hay {mode:?}");
        };
        assert_eq!(
            reason,
            &DegradationReason::PeerLost {
                peer: peer("b"),
                remaining: 1,
            }
        );
        assert_eq!(active_peers, &vec![peer("c")]);
    }

    #[tokio::test]
    async fn transicion_al_mismo_modo_es_invalida() {
        let mut controller = HecateModeController::default();
        let error = controller.transition(NodeMode::Standalone).await;
        assert!(matches!(error, Err(ModeError::InvalidTransition(_))));
        assert_eq!(controller.current(), NodeMode::Standalone);
    }

    #[tokio::test]
    async fn un_par_desconocido_en_el_objetivo_no_cuenta() {
        let mut controller = HecateModeController::default();
        controller.on_heartbeat(peer("a"), PeerHealth::Healthy);
        controller.on_heartbeat(peer("b"), PeerHealth::Healthy);
        let target = NodeMode::Cluster {
            role: ClusterRole::Ingress,
            peers: vec![peer("a"), peer("z")],
        };
        assert_eq!(
            controller.transition(target).await,
            Err(ModeError::NotEnoughPeers)
        );
    }

    #[tokio::test]
    async fn el_minimo_de_pares_se_normaliza() {
        let config = ModeConfig {
            role: ClusterRole::Expert,
            min_cluster_peers: 1,
        };
        let controller = HecateModeController::new(config);
        assert_eq!(controller.config().min_cluster_peers, MIN_CLUSTER_PEERS);
    }

    // ------------------------------------------------- admisión del camino de servicio
    //
    // El worker pregunta por el modo antes de atender un `Forward`. Estas pruebas fijan la
    // correspondencia entre modo y decisión, que es lo único que el worker necesita saber.

    #[tokio::test]
    async fn en_local_se_atiende() {
        let controller = HecateModeController::default();
        let bridge = ModeAdmission::new(controller);
        assert_eq!(
            mesh_worker_net::ForwardAdmission::admit_forward(&bridge),
            mesh_worker_net::ForwardDecision::Accept
        );
    }

    #[tokio::test]
    async fn en_cluster_se_atiende() {
        let controller = cluster_con_dos_pares().await;
        let bridge = ModeAdmission::new(controller);
        assert_eq!(
            mesh_worker_net::ForwardAdmission::admit_forward(&bridge),
            mesh_worker_net::ForwardDecision::Accept
        );
    }

    #[tokio::test]
    async fn en_degradado_se_atiende_por_defecto() {
        // El diseño aprobado define `Degraded` como «el pipeline sigue con menos capacidad».
        // Rechazar aquí convertiría el estado en una caída total y contradiría
        // `docs/research/03-dual-mode-local-cluster.md`.
        let mut controller = cluster_con_dos_pares().await;
        controller.on_heartbeat(peer("a"), PeerHealth::Unreachable);
        assert!(matches!(controller.current(), NodeMode::Degraded { .. }));
        let bridge = ModeAdmission::new(controller);
        assert_eq!(
            mesh_worker_net::ForwardAdmission::admit_forward(&bridge),
            mesh_worker_net::ForwardDecision::Accept
        );
    }

    #[tokio::test]
    async fn en_degradado_se_rechaza_con_la_politica_estricta() {
        let mut controller = cluster_con_dos_pares().await;
        controller.on_heartbeat(peer("a"), PeerHealth::Unreachable);
        let bridge = ModeAdmission::with_policy(
            controller,
            ModeAdmissionPolicy {
                reject_when_degraded: true,
            },
        );
        assert_eq!(
            mesh_worker_net::ForwardAdmission::admit_forward(&bridge),
            mesh_worker_net::ForwardDecision::Reject(DEGRADED_REJECTION)
        );
    }

    #[tokio::test]
    async fn la_admision_ve_las_transiciones_posteriores() {
        // El puente comparte el `Arc<Inner>` con el controlador, así que una transición
        // posterior se observa sin reconstruir la admisión. Es lo que permite que el worker
        // tenga un `Arc<dyn ForwardAdmission>` fijo durante toda su vida.
        let mut controller = cluster_con_dos_pares().await;
        let bridge = ModeAdmission::with_policy(
            controller.clone(),
            ModeAdmissionPolicy {
                reject_when_degraded: true,
            },
        );
        assert_eq!(
            mesh_worker_net::ForwardAdmission::admit_forward(&bridge),
            mesh_worker_net::ForwardDecision::Accept
        );
        controller.on_heartbeat(peer("a"), PeerHealth::Unreachable);
        assert_eq!(
            mesh_worker_net::ForwardAdmission::admit_forward(&bridge),
            mesh_worker_net::ForwardDecision::Reject(DEGRADED_REJECTION)
        );
    }
}
