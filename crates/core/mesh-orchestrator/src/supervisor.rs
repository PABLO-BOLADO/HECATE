//! Supervisor del guardián: lleva la política del host al bucle de servicio real.
//!
//! # El fallo que corrige
//!
//! [`HostResourceGuard`](crate::HostResourceGuard) tenía tests, umbrales documentados en el
//! ADR 0002 e implementación en `mesh-profiler`, y aun así no cambiaba nada en producción:
//! `enforce` sólo se invocaba desde el subcomando `hecate-node guard`, que **simula** la
//! carga. El nodo real servía peticiones sin consultar la política. Ese es el hallazgo **R1**
//! del audit del 2026-10-23 y la razón de que exista este módulo.
//!
//! ```text
//!   MetricSource ──► GuardSupervisor::tick ──► HostResourceGuard::enforce ──► ServiceGate
//!     (medición)          (una ronda)                (política)              (obediencia)
//! ```
//!
//! # Por qué la fuente de métricas es un parámetro
//!
//! Porque el fallo consistía en no ejecutar nunca el camino real. Un supervisor que leyera
//! el sistema operativo por su cuenta sólo se podría probar saturando la máquina, que es
//! justo lo que no se puede hacer en un test y lo que hacía invisible el fallo. Con la
//! fuente inyectada, el test recorre **el mismo** `tick` que producción y decide cuándo hay
//! carga.
//!
//! # Lo que el supervisor no decide
//!
//! No tiene umbrales propios ni conoce la histéresis: eso vive en el guardián. Aquí sólo hay
//! el bucle, el contador de rondas y el registro de la última decisión, que es lo que un
//! operador necesita para responder «¿por qué el nodo dejó de servir?».

use std::sync::Arc;
use std::time::Duration;

use mesh_profiler::HostMetrics;
use mesh_worker_net::ServiceGate;

use crate::host_guard::{
    AdaptiveWorker, EnforcementReport, GuardError, HostResourceGuard, ThrottleAction,
};

/// Envuelve un worker y convierte sus decisiones de pausa en estado observable por la red.
///
/// El worker interno sabe qué variante sirve; la compuerta sabe si se sirve. Sin esta clase,
/// `pause` se quedaba en un campo del plano de control y el socket seguía aceptando trabajo.
///
/// # Ejemplo
///
/// ```
/// use std::sync::Arc;
/// use mesh_worker_net::ServiceGate;
///
/// let gate = Arc::new(ServiceGate::new());
/// assert!(!gate.is_paused());
/// # let _ = gate;
/// ```
pub struct GatedWorker<W: AdaptiveWorker> {
    inner: W,
    gate: Arc<ServiceGate>,
}

impl<W: AdaptiveWorker> GatedWorker<W> {
    /// Asocia un worker con la compuerta que su nodo consulta.
    #[must_use]
    pub const fn new(inner: W, gate: Arc<ServiceGate>) -> Self {
        Self { inner, gate }
    }

    /// Compuerta compartida con el bucle de servicio.
    #[must_use]
    pub const fn gate(&self) -> &Arc<ServiceGate> {
        &self.gate
    }

    /// Worker subyacente.
    #[must_use]
    pub const fn inner(&self) -> &W {
        &self.inner
    }

    /// Worker subyacente, mutable.
    pub const fn inner_mut(&mut self) -> &mut W {
        &mut self.inner
    }
}

impl<W: AdaptiveWorker> AdaptiveWorker for GatedWorker<W> {
    fn profile(&self) -> &mesh_profiler::NodeCapabilityProfile {
        self.inner.profile()
    }

    fn zoo(&self) -> &mesh_scheduler::ModelZoo {
        self.inner.zoo()
    }

    fn active_variant(&self) -> Option<&mesh_scheduler::ModelVariant> {
        self.inner.active_variant()
    }

    fn load_variant(&mut self, variant: &mesh_scheduler::ModelVariant) -> Result<(), String> {
        self.inner.load_variant(variant)?;
        // Cargar una variante es, por definición, volver a servir.
        let _ = self.gate.resume();
        Ok(())
    }

    fn pause(&mut self, reason: &str) -> Result<(), String> {
        self.inner.pause(reason)?;
        let _ = self.gate.pause(reason);
        Ok(())
    }

    fn resume(&mut self) -> Result<bool, String> {
        let changed = self.inner.resume()?;
        let _ = self.gate.resume();
        Ok(changed)
    }
}

/// Ejecuta el guardián contra un worker real y deja constancia de cada decisión.
///
/// # Ejemplo
///
/// ```no_run
/// # use std::sync::Arc;
/// # use std::time::Duration;
/// # use mesh_orchestrator::{GuardSupervisor, HostResourceGuard};
/// # use mesh_profiler::HostSampler;
/// # use mesh_worker_net::ServiceGate;
/// # fn demo(worker: impl mesh_orchestrator::AdaptiveWorker) {
/// let gate = Arc::new(ServiceGate::new());
/// let guard = HostResourceGuard::default();
/// let mut supervisor = GuardSupervisor::new(guard, worker, gate);
/// let mut sampler = HostSampler::new();
/// let _ = supervisor.tick(&sampler.sample());
/// # let _ = Duration::from_secs(1);
/// # }
/// ```
pub struct GuardSupervisor<W: AdaptiveWorker> {
    guard: HostResourceGuard,
    worker: GatedWorker<W>,
    ticks: u64,
    last: Option<EnforcementReport>,
}

impl<W: AdaptiveWorker> GuardSupervisor<W> {
    /// Construye el supervisor para un worker y la compuerta de su nodo.
    #[must_use]
    pub const fn new(guard: HostResourceGuard, worker: W, gate: Arc<ServiceGate>) -> Self {
        Self {
            guard,
            worker: GatedWorker::new(worker, gate),
            ticks: 0,
            last: None,
        }
    }

    /// Una ronda: mide, decide y aplica.
    ///
    /// Es el único punto de entrada, para que el camino probado y el de producción sean el
    /// mismo. Devolver el informe en lugar de tragárselo permite al llamador registrar la
    /// transición sin volver a consultar el estado.
    ///
    /// # Errors
    ///
    /// Devuelve [`GuardError::InvalidPolicy`] si los umbrales del guardián no validan y
    /// [`GuardError::Worker`] si el worker rechaza el cambio de variante.
    pub fn tick(&mut self, metrics: &HostMetrics) -> Result<EnforcementReport, GuardError> {
        let report = self.guard.enforce(&mut self.worker, metrics)?;
        self.ticks += 1;
        self.last = Some(report.clone());
        Ok(report)
    }

    /// Compuerta del nodo, para observarla desde fuera.
    #[must_use]
    pub const fn gate(&self) -> &Arc<ServiceGate> {
        self.worker.gate()
    }

    /// Worker envuelto.
    #[must_use]
    pub const fn worker(&self) -> &GatedWorker<W> {
        &self.worker
    }

    /// Worker envuelto, mutable (para inspeccionar sus transiciones).
    pub const fn worker_mut(&mut self) -> &mut GatedWorker<W> {
        &mut self.worker
    }

    /// Rondas ejecutadas.
    #[must_use]
    pub const fn ticks(&self) -> u64 {
        self.ticks
    }

    /// Última decisión adoptada, si ya hubo alguna ronda.
    #[must_use]
    pub const fn last(&self) -> Option<&EnforcementReport> {
        self.last.as_ref()
    }

    /// Bucle de supervisión: muestrea, decide y aplica hasta que `shutdown` se resuelva.
    ///
    /// Un fallo de una ronda no detiene la supervisión. Parar aquí dejaría el nodo con la
    /// última decisión congelada —posiblemente pausado para siempre— porque nadie volvería a
    /// evaluarlo; el error se registra y se reintenta en la ronda siguiente.
    ///
    /// # Errors
    ///
    /// Sólo devuelve error si la política es inválida de forma persistente: en ese caso
    /// ninguna ronda puede tener éxito y reintentar sería un bucle inútil.
    pub async fn run<S, F>(
        &mut self,
        mut source: F,
        interval: Duration,
        shutdown: S,
    ) -> Result<(), GuardError>
    where
        S: std::future::Future<Output = ()> + Send,
        F: FnMut() -> HostMetrics,
    {
        let mut shutdown = std::pin::pin!(shutdown);
        let mut ticker = tokio::time::interval(interval);
        ticker.set_missed_tick_behavior(tokio::time::MissedTickBehavior::Delay);
        let mut consecutive_invalid = 0_u32;
        loop {
            tokio::select! {
                () = &mut shutdown => return Ok(()),
                _ = ticker.tick() => {
                    match self.tick(&source()) {
                        Ok(report) => {
                            consecutive_invalid = 0;
                            if !matches!(report.action, ThrottleAction::Continue) {
                                tracing::info!(
                                    action = report.action.kind(),
                                    changed = report.changed,
                                    reason = report.action.reason(),
                                    "guardián del host"
                                );
                            }
                        }
                        Err(GuardError::InvalidPolicy(message)) => {
                            consecutive_invalid += 1;
                            tracing::error!(%message, "política del guardián inválida");
                            if consecutive_invalid >= 3 {
                                return Err(GuardError::InvalidPolicy(message));
                            }
                        }
                        Err(error) => {
                            consecutive_invalid = 0;
                            tracing::warn!(%error, "ronda del guardián fallida; se reintenta");
                        }
                    }
                }
            }
        }
    }
}

/// Worker de un nodo que sabe **ceder el host** pero todavía no cambiar de modelo.
///
/// # Por qué existe
///
/// Cablear el guardián al nodo (hallazgo R1) obliga a responder una pregunta incómoda: ¿qué
/// significa «degradar» en un nodo cuyo plano de datos ya tiene los pesos cargados? Cambiar
/// de variante en caliente exige que el plano de datos recargue el modelo, y ese trabajo
/// pertenece a la federación de motores (fase 2), no a esta corrección.
///
/// Inventar la capacidad habría sido peor que no tenerla: `load_variant` devolvería `Ok`
/// mientras el plano de datos sigue sirviendo el modelo anterior, y el guardián registraría
/// una degradación que nadie ejecutó. Ese es exactamente el fallo que R1 describe, repetido
/// un nivel más abajo.
///
/// Así que este worker implementa lo que **sí** está implementado: la pausa. Ante una
/// decisión de degradación, [`HostResourceGuard::enforce`](crate::HostResourceGuard::enforce)
/// no encuentra variante activa que bajar y pausa, con el motivo explícito en el rechazo. El
/// ADR 0002 ya contemplaba ese caso: «Pause — carga crítica **o sin variante más ligera**: la
/// IA local se detiene del todo».
pub struct PauseOnlyWorker {
    profile: mesh_profiler::NodeCapabilityProfile,
    zoo: mesh_scheduler::ModelZoo,
}

/// Motivo con el que se rechaza un cambio de variante en un nodo sin recarga en caliente.
pub const NO_HOT_SWAP: &str =
    "este nodo no puede cambiar de variante en caliente: el plano de datos aún no recarga modelos";

impl PauseOnlyWorker {
    /// Construye el worker a partir del perfil medido del nodo.
    #[must_use]
    pub fn new(profile: mesh_profiler::NodeCapabilityProfile) -> Self {
        let name = profile.node_id.clone();
        Self {
            profile,
            zoo: mesh_scheduler::ModelZoo::empty(name),
        }
    }
}

impl AdaptiveWorker for PauseOnlyWorker {
    fn profile(&self) -> &mesh_profiler::NodeCapabilityProfile {
        &self.profile
    }

    fn zoo(&self) -> &mesh_scheduler::ModelZoo {
        &self.zoo
    }

    fn active_variant(&self) -> Option<&mesh_scheduler::ModelVariant> {
        None
    }

    fn load_variant(&mut self, _variant: &mesh_scheduler::ModelVariant) -> Result<(), String> {
        Err(NO_HOT_SWAP.to_owned())
    }

    fn pause(&mut self, _reason: &str) -> Result<(), String> {
        Ok(())
    }

    fn resume(&mut self) -> Result<bool, String> {
        Ok(false)
    }
}

#[cfg(test)]
mod tests {
    #![allow(clippy::unwrap_used, clippy::expect_used, clippy::panic)]

    use super::*;
    use crate::host_guard::NodeWorker;
    use mesh_profiler::{NodeCapabilityProfile, StorageKind};
    use mesh_scheduler::ModelZoo;

    fn profile() -> NodeCapabilityProfile {
        NodeCapabilityProfile {
            node_id: "cedido".to_owned(),
            cpu_cores: 8,
            cpu_ghz: 3.0,
            cpu_gflops: 60.0,
            ram_gb: 32.0,
            ram_available_gb: 24.0,
            memory_bandwidth_gbps: 25.0,
            gpu_vram_gb: 0.0,
            gpu_name: None,
            npu_tops: 0.0,
            disk_type: StorageKind::Ssd,
            disk_read_mbps: 2000.0,
            ..NodeCapabilityProfile::default()
        }
    }

    fn worker() -> (NodeWorker, Arc<ServiceGate>) {
        let zoo = ModelZoo::hecate_reference();
        // `worker_for` elige la variante inicial con el selector: así el test usa la misma
        // decisión que `serve`, no una variante escrita a mano que podría no existir.
        let node = crate::worker_for(profile(), &zoo, "chat").expect("hay variante viable");
        (node, Arc::new(ServiceGate::new()))
    }

    #[test]
    fn a_node_without_hot_swap_pauses_instead_of_faking_a_downgrade() {
        // Un nodo que no puede recargar el modelo no debe decir «he degradado»: debe decir
        // «me detengo». Fabricar la degradación sería el mismo fallo que R1, un nivel más
        // abajo: una decisión registrada que nadie ejecuta.
        let gate = Arc::new(ServiceGate::new());
        let supervisor_worker = PauseOnlyWorker::new(profile());
        let mut supervisor = GuardSupervisor::new(
            HostResourceGuard::default(),
            supervisor_worker,
            Arc::clone(&gate),
        );

        let report = supervisor
            .tick(&HostMetrics::new(0.80, 0.30))
            .expect("ronda válida");
        assert!(
            matches!(report.action, ThrottleAction::Pause { .. }),
            "sin recarga en caliente la degradación es una pausa: {:?}",
            report.action
        );
        assert!(gate.is_paused());
        assert!(
            report.action.reason().contains("no hay variante activa"),
            "el motivo debe decir por qué no se degradó: {}",
            report.action.reason()
        );
        assert!(
            PauseOnlyWorker::new(profile())
                .load_variant(
                    &ModelZoo::hecate_reference()
                        .by_id("ncm-chat-int8")
                        .unwrap()
                        .clone()
                )
                .is_err()
        );
    }

    /// La cadena completa de R1, de la medición al socket.
    ///
    /// Las otras pruebas cubren eslabones: una enseña que una métrica saturada cierra la
    /// compuerta, otra que una compuerta cerrada rechaza por el socket. Ésta las une sobre un
    /// nodo de verdad, que es lo que el audit pedía: medir carga, aplicar la política y ver al
    /// cliente recibir el rechazo con el motivo. No satura la máquina —la métrica es
    /// sintética— pero todo lo demás es real: socket, trama, worker y guardián.
    #[tokio::test]
    async fn the_whole_chain_closes_over_a_real_socket() {
        use mesh_scheduler::LayerRange;
        use mesh_worker_net::frame::Op;
        use mesh_worker_net::{DataPlane, PAUSED_REJECTION, Worker, WorkerConfig};
        use tokio::net::TcpStream;

        let address = mesh_worker_net::testing::free_addr();
        let plane =
            DataPlane::new("http://127.0.0.1:1", Duration::from_millis(200)).expect("endpoint");
        let config = WorkerConfig::new(
            "cedido",
            address,
            vec![LayerRange::new(0, 5).expect("rango")],
            plane,
        )
        .expect("config");
        let worker = Worker::bind(config).await.expect("bind");
        let bound = worker.local_addr().expect("dirección");
        let gate = worker.gate();
        tokio::spawn(async move {
            let _ = worker
                .serve_with_shutdown(tokio::time::sleep(Duration::from_secs(20)))
                .await;
        });

        let mut supervisor = GuardSupervisor::new(
            HostResourceGuard::default(),
            PauseOnlyWorker::new(profile()),
            Arc::clone(&gate),
        );
        // Antes de la saturación el nodo sirve: se comprueba con `Health` para no depender de
        // un plano de datos vivo.
        assert!(!gate.is_paused());

        let report = supervisor
            .tick(&HostMetrics::new(0.97, 0.40))
            .expect("ronda");
        assert!(report.action.stops_service());

        let forward = mesh_worker_net::frame::Frame::new(
            mesh_worker_net::frame::HopHeader::forward(None, 0, 2, 24),
            vec![0_u8; 2 * 24 * 4],
        );
        let mut stream = TcpStream::connect(bound).await.expect("conecta");
        forward.write_to(&mut stream).await.expect("escribe");
        let response = mesh_worker_net::frame::Frame::read_from(&mut stream)
            .await
            .expect("lee");
        assert_eq!(response.header.op, Op::Error);
        assert!(
            response
                .header
                .error
                .unwrap_or_default()
                .starts_with(PAUSED_REJECTION),
            "el cliente debe recibir la pausa con su motivo"
        );
    }

    #[test]
    fn a_calmed_host_keeps_the_node_serving() {
        let (node, gate) = worker();
        let mut supervisor =
            GuardSupervisor::new(HostResourceGuard::default(), node, Arc::clone(&gate));
        let report = supervisor
            .tick(&HostMetrics::new(0.10, 0.20))
            .expect("ronda válida");
        assert!(
            !report.action.stops_service(),
            "sin carga no se cede el nodo"
        );
        assert!(!gate.is_paused());
        assert_eq!(supervisor.ticks(), 1);
    }

    #[test]
    fn a_saturated_host_pauses_the_node_for_real() {
        // Ésta es la prueba de R1: la decisión del guardián tiene que llegar a la compuerta
        // que el bucle de servicio consulta. Antes, este `tick` no existía y la política
        // sólo se aplicaba en un subcomando que no servía peticiones.
        let (node, gate) = worker();
        let mut supervisor =
            GuardSupervisor::new(HostResourceGuard::default(), node, Arc::clone(&gate));
        let report = supervisor
            .tick(&HostMetrics::new(0.95, 0.30))
            .expect("ronda válida");
        assert!(report.action.stops_service(), "al 95 % de CPU se pausa");
        assert!(gate.is_paused(), "la compuerta debe quedar cerrada");
        assert!(
            gate.rejection()
                .is_some_and(|message| message.contains("0.95")),
            "el motivo medido debe viajar al rechazo"
        );
    }

    #[test]
    fn a_partially_loaded_host_downgrades_instead_of_pausing() {
        // La escala tiene tres peldaños y el test recorre los tres, porque el error clásico
        // del guardián es tratar «cargado» y «saturado» igual: pausar al 80 % deja al usuario
        // sin IA cuando el nodo aún podía servir en una variante más ligera.
        let (node, gate) = worker();
        let mut supervisor =
            GuardSupervisor::new(HostResourceGuard::default(), node, Arc::clone(&gate));

        supervisor
            .tick(&HostMetrics::new(0.95, 0.30))
            .expect("pausa");
        assert!(gate.is_paused(), "al 95 % se cede el nodo");

        let downgrade = supervisor
            .tick(&HostMetrics::new(0.80, 0.30))
            .expect("degrada");
        assert!(
            matches!(downgrade.action, ThrottleAction::Downgrade { .. }),
            "al 80 % se sirve una variante más ligera, no se abandona: {:?}",
            downgrade.action
        );
        assert!(!gate.is_paused(), "degradar es seguir sirviendo");
        assert!(
            supervisor
                .worker()
                .inner()
                .transitions()
                .iter()
                .any(|entry| entry.starts_with("load:")),
            "la degradación debe cargar otra variante de verdad"
        );

        supervisor
            .tick(&HostMetrics::new(0.20, 0.30))
            .expect("continúa");
        assert!(!gate.is_paused());
        assert_eq!(gate.pauses(), 1, "una sola cesión, no una por muestra");
    }
}
