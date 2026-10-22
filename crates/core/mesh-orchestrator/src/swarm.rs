//! Ciclo de vida del enjambre: plan, failover, crecimiento y telomerasa.
//!
//! [`Cluster`](crate::Cluster) despliega nodos reales y habla con ellos por gRPC.
//! [`Swarm`] es la **política**: mantiene el [`SwarmPlan`] vigente, la telemetría de los
//! nodos y decide qué hacer cuando algo cambia. Es código puro y síncrono (salvo la
//! recolección de telomerasa), de modo que se puede ejercitar el ciclo de vida completo
//! sin abrir un socket.
//!
//! El bucle del orquestador es:
//!
//! ```text
//! plan_swarm al arrancar
//!        │
//!        ├── monitor: ¿nodo caído?      → route_request + failover_in_swarm
//!        ├── monitor: ¿nodo nuevo?      → growth_decision + apply_growth
//!        └── cada merge_interval         → recolectar AdapterPayload + fusionar
//! ```

use std::collections::{BTreeMap, BTreeSet};
use std::time::{Duration, SystemTime, UNIX_EPOCH};

use mesh_router::{
    FailoverOptions, NodeStates, Route, RouteWeights, RoutingRequest, SwarmState,
    failover_in_swarm, route_request_with,
};
use mesh_scheduler::{
    ExtensionWeights, GrowthAction, NodeProfile, SwarmPlan, apply_growth, growth_decision_with,
    plan_swarm_named,
};
use serde::{Deserialize, Serialize};

use crate::ClusterError;

/// Configuración del enjambre.
#[derive(Debug, Clone, PartialEq)]
pub struct SwarmConfig {
    /// Modelo que se despliega.
    pub model_id: String,
    /// Capas del modelo.
    pub model_layers: u32,
    /// Copias completas que se quieren mantener.
    pub target_pipelines: usize,
    /// Pesos del coste de enrutamiento.
    pub route_weights: RouteWeights,
    /// Pesos de la puntuación de extensión.
    pub extension: ExtensionWeights,
    /// Réplicas por capa que se consideran sanas.
    pub target_replicas: f64,
    /// Modelo de reserva para el modo degradado (`None` prohíbe degradar).
    pub fallback_model: Option<String>,
    /// Periodo de fusión de telomerasa.
    pub merge_interval: Duration,
}

impl Default for SwarmConfig {
    fn default() -> Self {
        Self {
            model_id: mesh_scheduler::DEFAULT_MODEL_ID.to_owned(),
            model_layers: 12,
            target_pipelines: 1,
            route_weights: RouteWeights::default(),
            extension: ExtensionWeights::default(),
            target_replicas: mesh_scheduler::DEFAULT_TARGET_REPLICAS,
            fallback_model: Some(mesh_router::DEFAULT_FALLBACK_MODEL.to_owned()),
            merge_interval: Duration::from_secs(300),
        }
    }
}

impl SwarmConfig {
    /// Crea una configuración para un modelo y un número de pipelines.
    #[must_use]
    pub fn new(model_layers: u32, target_pipelines: usize) -> Self {
        Self {
            model_layers,
            target_pipelines,
            ..Self::default()
        }
    }

    /// Fija el identificador del modelo.
    #[must_use]
    pub fn with_model_id(mut self, model_id: impl Into<String>) -> Self {
        self.model_id = model_id.into();
        self
    }

    /// Fija el intervalo de fusión de telomerasa.
    #[must_use]
    pub const fn with_merge_interval(mut self, merge_interval: Duration) -> Self {
        self.merge_interval = merge_interval;
        self
    }
}

/// Registro de una decisión de crecimiento y de si se pudo aplicar.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct GrowthRecord {
    /// Momento de la decisión (segundos desde epoch).
    pub timestamp: u64,
    /// Nodo que llegó.
    pub node_id: String,
    /// Acción decidida.
    pub action: GrowthAction,
    /// `true` si el plan nuevo pasó la validación y se adoptó.
    pub applied: bool,
    /// Motivo del rechazo, si no se aplicó.
    pub detail: String,
}

/// Estado observable del enjambre.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct SwarmStatus {
    /// Modelo desplegado.
    pub model_id: String,
    /// Pipelines vivos.
    pub pipelines: usize,
    /// Pipelines pedidos.
    pub requested_pipelines: usize,
    /// Réplicas medias por capa.
    pub mean_replicas: f64,
    /// Nodos vivos.
    pub alive_nodes: usize,
    /// Nodos caídos.
    pub down_nodes: Vec<String>,
    /// Capas sin ningún nodo vivo.
    pub uncovered_layers: Vec<u32>,
    /// `healthy`, `degraded`, `failed` o `stopped`.
    pub state: String,
}

fn now_secs() -> u64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_or(0, |elapsed| elapsed.as_secs())
}

/// Política del enjambre: plan vigente, telemetría y decisiones.
#[derive(Debug, Clone)]
pub struct Swarm {
    config: SwarmConfig,
    plan: SwarmPlan,
    profiles: BTreeMap<String, NodeProfile>,
    state: SwarmState,
    down: BTreeSet<String>,
    events: Vec<GrowthRecord>,
    stopped: bool,
}

impl Swarm {
    /// Construye el enjambre: perfiles, plan inicial y telemetría en frío.
    ///
    /// # Errors
    /// Devuelve [`ClusterError::Scheduler`] si el plan no se puede construir y
    /// [`ClusterError::Router`] si el estado inicial es inconsistente.
    pub fn new(profiles: Vec<NodeProfile>, config: SwarmConfig) -> Result<Self, ClusterError> {
        if profiles.is_empty() {
            return Err(ClusterError::Topology(
                "el enjambre necesita al menos un nodo".to_owned(),
            ));
        }
        let plan = plan_swarm_named(
            &profiles,
            config.model_layers,
            config.target_pipelines,
            &config.model_id,
        )?;
        let state = SwarmState::from_profiles(plan.clone(), &profiles)?;
        let profiles = profiles
            .into_iter()
            .map(|profile| (profile.node_id.clone(), profile))
            .collect();
        Ok(Self {
            config,
            plan,
            profiles,
            state,
            down: BTreeSet::new(),
            events: Vec::new(),
            stopped: false,
        })
    }

    /// Configuración vigente.
    #[must_use]
    pub const fn config(&self) -> &SwarmConfig {
        &self.config
    }

    /// Plan vigente.
    #[must_use]
    pub const fn plan(&self) -> &SwarmPlan {
        &self.plan
    }

    /// Estado vivo de los nodos.
    #[must_use]
    pub const fn state(&self) -> &SwarmState {
        &self.state
    }

    /// Perfiles conocidos.
    #[must_use]
    pub const fn profiles(&self) -> &BTreeMap<String, NodeProfile> {
        &self.profiles
    }

    /// Decisiones de crecimiento registradas.
    #[must_use]
    pub fn growth_log(&self) -> &[GrowthRecord] {
        &self.events
    }

    /// Elige el pipeline más barato para el modelo configurado.
    ///
    /// # Errors
    /// Propaga los errores de [`route_request`].
    pub fn route(&self, request: RoutingRequest) -> Result<Route, ClusterError> {
        Ok(route_request_with(
            &self.config.model_id,
            request,
            &self.state,
            self.config.route_weights,
        )?)
    }

    /// Elige el pipeline de un modelo concreto (Pilar A).
    ///
    /// # Errors
    /// Propaga los errores de [`route_request`].
    pub fn route_model(
        &self,
        model_id: &str,
        request: RoutingRequest,
    ) -> Result<Route, ClusterError> {
        Ok(route_request_with(
            model_id,
            request,
            &self.state,
            self.config.route_weights,
        )?)
    }

    /// Marca un nodo como caído y recalcula la ruta.
    ///
    /// Devuelve la ruta de rescate: la réplica del mismo modelo si existe, el empalme
    /// por capa si no, o el modo degradado como último recurso. **No detiene el
    /// servicio**: la llamada siguiente ya usa la ruta nueva.
    ///
    /// # Errors
    /// Propaga los errores del router. Si no hay ninguna ruta posible, devuelve
    /// [`ClusterError::Router`] con `NoAliveNodes`.
    pub fn mark_down(&mut self, node_id: &str) -> Result<Route, ClusterError> {
        if !self.state.nodes.contains_key(node_id) {
            return Err(ClusterError::Topology(format!(
                "el nodo {node_id} no pertenece al enjambre"
            )));
        }
        // Se calcula la ruta **antes** de marcar la caída: en cuanto el nodo figura
        // como muerto, el pipeline que lo usaba deja de ser elegible y no habría nada
        // que reparar.
        let current = self.route(RoutingRequest::default()).or_else(|_| {
            self.plan
                .pipelines
                .iter()
                .find(|pipeline| pipeline.stages.iter().any(|stage| stage.node_id == node_id))
                .map(|pipeline| {
                    Route::new(
                        pipeline.nodes(),
                        pipeline.score,
                        self.config.model_id.clone(),
                    )
                    .with_pipeline(pipeline.pipeline_id.clone())
                })
                .ok_or(ClusterError::Router(
                    mesh_router::RoutingError::NoAliveNodes,
                ))
        })?;

        self.state.set_alive(node_id, false);
        self.down.insert(node_id.to_owned());

        let options = FailoverOptions {
            fallback_model: self.config.fallback_model.as_deref(),
            weights: self.config.route_weights,
        };
        let recovered = failover_in_swarm(&current, node_id, &self.state, options)?;
        Ok(recovered)
    }

    /// Revive un nodo caído (vuelve a estar disponible sin cambiar el plan).
    ///
    /// # Errors
    /// Devuelve [`ClusterError::Topology`] si el nodo no pertenece al enjambre.
    pub fn mark_alive(&mut self, node_id: &str) -> Result<(), ClusterError> {
        if !self.state.set_alive(node_id, true) {
            return Err(ClusterError::Topology(format!(
                "el nodo {node_id} no pertenece al enjambre"
            )));
        }
        self.down.remove(node_id);
        Ok(())
    }

    /// Integra un nodo nuevo sin reiniciar el enjambre.
    ///
    /// Sigue el protocolo de crecimiento: decide con [`growth_decision_with`], aplica
    /// con [`apply_growth`] y **solo adopta el plan si pasa la validación**. Un plan
    /// inválido se descarta y el enjambre sigue con el anterior: esa es la propiedad que
    /// hace que añadir hardware no pueda degradar el servicio.
    ///
    /// # Errors
    /// Devuelve [`ClusterError::Topology`] si el nodo ya existe y
    /// [`ClusterError::Scheduler`] si no hay plan vigente.
    pub fn add_node(&mut self, profile: &NodeProfile) -> Result<GrowthAction, ClusterError> {
        if self.profiles.contains_key(&profile.node_id) {
            return Err(ClusterError::Topology(format!(
                "el nodo {} ya pertenece al enjambre",
                profile.node_id
            )));
        }
        let action = growth_decision_with(
            profile,
            &self.plan,
            self.config.extension,
            self.config.target_replicas,
        )?;

        let mut profiles: Vec<NodeProfile> = self.profiles.values().cloned().collect();
        profiles.push(profile.clone());

        let record = |applied: bool, detail: String| GrowthRecord {
            timestamp: now_secs(),
            node_id: profile.node_id.clone(),
            action: action.clone(),
            applied,
            detail,
        };

        match apply_growth(
            &self.plan,
            &profiles[..profiles.len() - 1],
            profile,
            &action,
        ) {
            Ok(candidate) => match candidate.validate() {
                Ok(()) => {
                    self.plan = candidate;
                    self.profiles
                        .insert(profile.node_id.clone(), profile.clone());
                    self.rebuild_state();
                    self.events.push(record(
                        true,
                        format!(
                            "plan recolocado con {} pipelines",
                            self.plan.pipeline_count()
                        ),
                    ));
                    Ok(action)
                }
                Err(error) => {
                    self.events.push(record(
                        false,
                        format!("plan rechazado por validación: {error}"),
                    ));
                    Ok(action)
                }
            },
            Err(error) => {
                self.events.push(record(
                    false,
                    format!("no se pudo recalcular el plan: {error}"),
                ));
                Ok(action)
            }
        }
    }

    /// Retira un nodo del enjambre y recoloca el plan sobre los supervivientes.
    ///
    /// # Errors
    /// Devuelve [`ClusterError::Topology`] si el nodo no existe o si era el último.
    pub fn remove_node(&mut self, node_id: &str) -> Result<(), ClusterError> {
        if !self.profiles.contains_key(node_id) {
            return Err(ClusterError::Topology(format!(
                "el nodo {node_id} no pertenece al enjambre"
            )));
        }
        let remaining: Vec<NodeProfile> = self
            .profiles
            .values()
            .filter(|profile| profile.node_id != node_id)
            .cloned()
            .collect();
        if remaining.is_empty() {
            return Err(ClusterError::Topology(
                "no se puede retirar el último nodo del enjambre".to_owned(),
            ));
        }
        let plan = plan_swarm_named(
            &remaining,
            self.config.model_layers,
            self.config.target_pipelines,
            &self.config.model_id,
        )?;
        plan.validate()?;
        self.plan = plan;
        self.profiles.remove(node_id);
        self.down.remove(node_id);
        self.rebuild_state();
        Ok(())
    }

    /// Reconstruye la telemetría a partir del plan, conservando los nodos caídos.
    fn rebuild_state(&mut self) {
        let mut state = SwarmState::from_plan(self.plan.clone());
        for node_id in &self.down {
            state.set_alive(node_id, false);
        }
        for (node_id, profile) in &self.profiles {
            if let Some(node) = state.nodes.get_mut(node_id) {
                node.latency_ms = profile.latency_ms;
            }
        }
        self.state = state;
    }

    /// Marca el enjambre como detenido.
    pub const fn stop(&mut self) {
        self.stopped = true;
    }

    /// Resumen observable del enjambre.
    #[must_use]
    pub fn status(&self) -> SwarmStatus {
        let alive = self.state.nodes.values().filter(|node| node.alive).count();
        let uncovered: Vec<u32> = (0..self.plan.model_layers)
            .filter(|layer| {
                self.plan
                    .holders(*layer)
                    .iter()
                    .all(|node| self.state.nodes.get(node).is_some_and(|state| !state.alive))
            })
            .collect();
        let live_pipelines = self
            .plan
            .pipelines
            .iter()
            .filter(|pipeline| self.state.pipeline_is_alive(pipeline))
            .count();
        let state = if self.stopped {
            "stopped"
        } else if alive == 0 {
            "failed"
        } else if uncovered.is_empty() && live_pipelines == self.plan.pipeline_count() {
            "healthy"
        } else {
            // Quedan nodos vivos pero algún pipeline está incompleto o hay capas sin
            // cubrir: el enjambre sigue sirviendo en modo degradado, no ha muerto.
            "degraded"
        };
        SwarmStatus {
            model_id: self.plan.model_id.clone(),
            pipelines: live_pipelines,
            requested_pipelines: self.plan.requested_pipelines,
            mean_replicas: self.plan.mean_replicas(),
            alive_nodes: alive,
            down_nodes: self.down.iter().cloned().collect(),
            uncovered_layers: uncovered,
            state: state.to_owned(),
        }
    }
}

/// Estados de nodo de un plan, sin telemetría (útil para planificar en frío).
#[must_use]
pub fn cold_node_states(plan: &SwarmPlan) -> NodeStates {
    SwarmState::from_plan(plan.clone()).nodes
}

#[cfg(test)]
mod tests {
    #![allow(clippy::unwrap_used, clippy::expect_used, clippy::float_cmp)]

    use super::*;

    fn profiles() -> Vec<NodeProfile> {
        vec![
            NodeProfile::new("gpu", 6.0, 32.0).with_latency_ms(2.0),
            NodeProfile::new("mini", 0.0, 16.0)
                .with_npu(8.0)
                .with_latency_ms(4.0),
            NodeProfile::new("laptop", 2.0, 16.0)
                .with_npu(2.0)
                .with_latency_ms(8.0),
        ]
    }

    fn swarm(target: usize) -> Swarm {
        Swarm::new(profiles(), SwarmConfig::new(12, target)).expect("enjambre")
    }

    #[test]
    fn starts_healthy_with_the_requested_pipelines() {
        let swarm = swarm(2);
        let status = swarm.status();
        assert_eq!(status.state, "healthy");
        assert_eq!(status.pipelines, 2);
        assert_eq!(status.alive_nodes, 3);
        assert_eq!(status.mean_replicas, 2.0);
    }

    #[test]
    fn killing_a_node_keeps_the_service_alive() {
        let mut swarm = swarm(2);
        let route = swarm.route(RoutingRequest::default()).expect("ruta");
        let victim = route.nodes[0].clone();

        let recovered = swarm.mark_down(&victim).expect("failover");
        assert!(!recovered.nodes.contains(&victim));
        assert_eq!(swarm.status().alive_nodes, 2);
        // El servicio sigue: aún hay un pipeline sano con réplica del modelo.
        assert_ne!(swarm.status().state, "failed");
        let next = swarm.route(RoutingRequest::default()).expect("ruta sana");
        assert!(!next.nodes.contains(&victim));
    }

    #[test]
    fn losing_all_replicas_degrades_instead_of_failing() {
        let mut swarm = swarm(1);
        let route = swarm.route(RoutingRequest::default()).expect("ruta");
        let victim = route.nodes[0].clone();
        let recovered = swarm.mark_down(&victim).expect("degradación");
        assert!(recovered.degraded);
        assert_eq!(recovered.model, mesh_router::DEFAULT_FALLBACK_MODEL);
        assert_eq!(swarm.status().state, "degraded");
    }

    #[test]
    fn reviving_a_node_restores_health() {
        let mut swarm = swarm(2);
        let route = swarm.route(RoutingRequest::default()).expect("ruta");
        let victim = route.nodes[0].clone();
        swarm.mark_down(&victim).expect("fallover");
        swarm.mark_alive(&victim).expect("revive");
        assert_eq!(swarm.status().down_nodes.len(), 0);
        assert_eq!(swarm.status().state, "healthy");
    }

    #[test]
    fn unknown_node_is_rejected() {
        let mut swarm = swarm(1);
        assert!(swarm.mark_down("fantasma").is_err());
        assert!(swarm.mark_alive("fantasma").is_err());
        assert!(swarm.remove_node("fantasma").is_err());
    }

    #[test]
    fn adding_a_node_grows_the_swarm_without_restart() {
        let mut swarm = swarm(2);
        let before = swarm.plan().pipeline_count();
        let newcomer = NodeProfile::new("beast", 20.0, 64.0).with_npu(14.0);
        let action = swarm.add_node(&newcomer).expect("crecimiento");
        assert!(matches!(
            action,
            GrowthAction::Replicate { .. } | GrowthAction::ExtendDepth { .. }
        ));
        assert!(swarm.plan().node_ids().contains(&"beast"));
        assert!(swarm.plan().pipeline_count() >= before);
        assert_eq!(swarm.growth_log().len(), 1);
        assert!(swarm.growth_log()[0].applied);
        // El plan sigue siendo válido tras crecer.
        swarm.plan().validate().expect("válido");
    }

    #[test]
    fn duplicate_node_is_rejected() {
        let mut swarm = swarm(1);
        let duplicate = NodeProfile::new("gpu", 6.0, 32.0);
        assert!(swarm.add_node(&duplicate).is_err());
    }

    #[test]
    fn removing_a_node_replans_the_rest() {
        let mut swarm = swarm(2);
        swarm.remove_node("laptop").expect("retirada");
        assert!(!swarm.plan().node_ids().contains(&"laptop"));
        swarm.plan().validate().expect("válido");
        assert_eq!(swarm.status().alive_nodes, 2);
    }

    #[test]
    fn removing_the_last_node_is_refused() {
        let solo = vec![NodeProfile::new("only", 4.0, 16.0)];
        let mut swarm = Swarm::new(solo, SwarmConfig::new(8, 1)).expect("enjambre");
        assert!(swarm.remove_node("only").is_err());
    }

    #[test]
    fn routing_by_model_selects_the_right_swarm() {
        let swarm = swarm(2);
        let route = swarm
            .route_model("ncm-base", RoutingRequest::default())
            .expect("ruta");
        assert_eq!(route.model, "ncm-base");
        assert!(
            swarm
                .route_model("ncm-vision", RoutingRequest::default())
                .is_err()
        );
    }

    #[test]
    fn empty_swarm_is_rejected() {
        assert!(Swarm::new(Vec::new(), SwarmConfig::default()).is_err());
    }

    #[test]
    fn cold_states_cover_every_deployed_node() {
        let swarm = swarm(2);
        let states = cold_node_states(swarm.plan());
        for node_id in swarm.plan().node_ids() {
            assert!(states.contains_key(node_id));
        }
    }

    #[test]
    fn stop_marks_the_swarm_as_stopped() {
        let mut swarm = swarm(1);
        swarm.stop();
        assert_eq!(swarm.status().state, "stopped");
    }
}
