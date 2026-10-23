//! Guardián de recursos del host: la IA local cede el nodo en lugar de competir por él.
//!
//! # El principio
//!
//! Un nodo no es un servidor dedicado: es el portátil de alguien que además quiere usarlo.
//! Si la IA local ocupa la CPU y la memoria sin límite, el usuario percibe el equipo como
//! roto aunque el modelo funcione. Este módulo implementa la **plasticidad** en el sentido
//! literal: el sistema se adapta al estado del nodo, no al revés.
//!
//! ```text
//!   HostMetrics ──► HostResourceGuard ──► ThrottleAction
//!     cpu 0.85            │                    ├── Continue
//!     mem 0.55            │                    ├── Downgrade { variante más ligera }
//!                         │                    └── Pause { IA local detenida }
//!                         ▼
//!                  NodeWorker::apply(...)
//! ```
//!
//! # Tres acciones, dos umbrales y una histéresis
//!
//! * **Continue** — el host tiene margen.
//! * **Downgrade** — carga por encima del umbral: se cambia a una variante más ligera, que
//!   pide menos memoria y menos CPU, pero sigue sirviendo.
//! * **Pause** — carga crítica o sin variante más ligera: la IA local se detiene del todo.
//!
//! La histéresis evita el parpadeo. Sin ella, un host en el 70 % exacto alternaría entre
//! `Continue` y `Downgrade` en cada muestra, y el nodo pasaría el día cargando y descargando
//! modelos. Se recupera sólo cuando la carga baja del umbral **menos un margen**.
//!
//! # Lo que este módulo no hace
//!
//! No impone límites al sistema operativo (`cgroups`, `Job Objects`, `nice`). Cambia qué
//! variante se sirve y, si hace falta, para la IA local desde dentro del proceso. Un
//! `cgroup` sería más robusto frente a un proceso desbocado, y no está implementado: requiere
//! privilegios y código específico por plataforma.

use std::sync::Mutex;

use mesh_scheduler::{ModelVariant, ModelZoo, TaskSpec, lighter_variants};
use serde::{Deserialize, Serialize};

pub use mesh_profiler::HostMetrics;

/// Carga de CPU **del sistema** a partir de la cual se degrada la IA local.
pub const DEFAULT_CPU_THRESHOLD: f64 = 0.70;

/// Uso de memoria **del sistema** a partir del cual se degrada la IA local.
pub const DEFAULT_MEMORY_THRESHOLD: f64 = 0.80;

/// Carga de CPU del sistema a partir de la cual se pausa la IA local en lugar de degradarla.
///
/// Bajó de `0.92` a `0.85` con el ADR 0002. No es un ajuste para que el test de la garantía
/// pase —eso endurece la garantía, no la relaja—: `0.92` dejaba al usuario con el equipo al
/// 90 % antes de que la IA cediera, que es precisamente la experiencia que el guardián existe
/// para evitar.
pub const DEFAULT_PAUSE_THRESHOLD: f64 = 0.85;

/// Uso de memoria **del sistema** a partir del cual se pausa la IA local.
///
/// La memoria tiene su propio techo de pausa además del de CPU porque llenar la RAM y llenar
/// un núcleo no son el mismo fallo: la primera provoca *swap* y congelaciones del escritorio;
/// la segunda sólo ralentiza.
pub const DEFAULT_MEMORY_PAUSE_THRESHOLD: f64 = 0.90;

/// CPU consumida por **este proceso** (normalizada por núcleos) a partir de la cual se degrada.
///
/// Éste es el umbral que faltaba: la IA local podía acaparar un núcleo entero mientras el
/// sistema entero parecía ocioso. Ver `docs/adr/0002-host-guarantee.md`.
pub const DEFAULT_PROCESS_CPU_THRESHOLD: f64 = 0.60;

/// Margen de histéresis: para volver a `Continue`, la carga debe bajar del umbral menos esto.
pub const DEFAULT_HYSTERESIS: f64 = 0.10;

/// Acción que el guardián decide aplicar.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(tag = "action", rename_all = "snake_case")]
pub enum ThrottleAction {
    /// El host tiene margen: la IA local sigue como está.
    Continue,
    /// Se cambia a una variante más ligera.
    Downgrade {
        /// Identificador de la variante que se abandona.
        from: String,
        /// Identificador de la variante que se adopta.
        to: String,
        /// Motivo legible.
        reason: String,
    },
    /// La IA local se detiene hasta que el host se recupere.
    Pause {
        /// Motivo legible.
        reason: String,
    },
}

impl ThrottleAction {
    /// Nombre estable para logs y JSON.
    #[must_use]
    pub const fn kind(&self) -> &'static str {
        match self {
            Self::Continue => "continue",
            Self::Downgrade { .. } => "downgrade",
            Self::Pause { .. } => "pause",
        }
    }

    /// `true` si la IA local deja de servir peticiones.
    #[must_use]
    pub const fn stops_service(&self) -> bool {
        matches!(self, Self::Pause { .. })
    }

    /// Explicación legible de la acción.
    #[must_use]
    pub fn reason(&self) -> &str {
        match self {
            Self::Continue => "el host tiene margen",
            Self::Downgrade { reason, .. } | Self::Pause { reason } => reason,
        }
    }
}

/// Estado interno del guardián (sólo para la histéresis).
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
struct GuardState {
    /// `true` si la última decisión fue degradar o pausar.
    throttled: bool,
    /// `true` si la última decisión fue pausar.
    ///
    /// Se distingue de `throttled` porque la pausa tiene su propio escalón de recuperación:
    /// con un único umbral, un host que se estabiliza entre `cpu_threshold - hysteresis` y
    /// `cpu_threshold` dejaba la IA detenida indefinidamente aunque la carga ya no fuera
    /// crítica. Eso es justo el estado `Paused` permanente que el guardián no debe permitir.
    paused: bool,
}

/// Política de cesión de recursos al host.
///
/// No deriva `Clone` ni `PartialEq`: guarda el estado de histéresis tras un `Mutex`, y dos
/// políticas con la misma configuración pueden estar en fases distintas. Para comparar
/// configuraciones se comparan los umbrales a mano.
#[derive(Debug)]
pub struct HostResourceGuard {
    /// Carga de CPU del sistema a partir de la cual se degrada.
    pub cpu_threshold: f64,
    /// Uso de memoria del sistema a partir del cual se degrada.
    pub memory_threshold: f64,
    /// Carga de CPU del sistema a partir de la cual se pausa.
    pub pause_threshold: f64,
    /// Uso de memoria del sistema a partir del cual se pausa.
    pub memory_pause_threshold: f64,
    /// CPU del propio proceso a partir de la cual se degrada.
    pub process_cpu_threshold: f64,
    /// Margen de histéresis para volver a `Continue`.
    pub hysteresis: f64,
    state: Mutex<GuardState>,
}

impl Default for HostResourceGuard {
    fn default() -> Self {
        Self::new(
            DEFAULT_CPU_THRESHOLD,
            DEFAULT_MEMORY_THRESHOLD,
            DEFAULT_PAUSE_THRESHOLD,
            DEFAULT_HYSTERESIS,
        )
    }
}

impl HostResourceGuard {
    /// Construye la política con los umbrales de sistema; los del proceso van por defecto.
    ///
    /// No valida aquí: [`HostResourceGuard::validate`] existe para poder construir la
    /// política desde configuración y comprobarla una vez.
    #[must_use]
    pub fn new(
        cpu_threshold: f64,
        memory_threshold: f64,
        pause_threshold: f64,
        hysteresis: f64,
    ) -> Self {
        Self {
            cpu_threshold,
            memory_threshold,
            pause_threshold,
            memory_pause_threshold: DEFAULT_MEMORY_PAUSE_THRESHOLD,
            process_cpu_threshold: DEFAULT_PROCESS_CPU_THRESHOLD,
            hysteresis,
            state: Mutex::new(GuardState::default()),
        }
    }

    /// Fija el techo de memoria que provoca pausa.
    #[must_use]
    pub const fn with_memory_pause_threshold(mut self, threshold: f64) -> Self {
        self.memory_pause_threshold = threshold;
        self
    }

    /// Fija el umbral de CPU del propio proceso.
    ///
    /// Un valor de `1.0` (o más) lo desactiva, porque `process_cpu` está acotado a `[0, 1]`:
    /// así se puede volver a la política de sólo-sistema sin tocar el código.
    #[must_use]
    pub const fn with_process_cpu_threshold(mut self, threshold: f64) -> Self {
        self.process_cpu_threshold = threshold;
        self
    }

    /// Valida los umbrales.
    ///
    /// # Errors
    ///
    /// Devuelve una descripción del problema si algún umbral está fuera de `[0, 1]` o si un
    /// techo de pausa no es mayor que su umbral de degradación.
    pub fn validate(&self) -> Result<(), String> {
        for (name, value) in [
            ("cpu_threshold", self.cpu_threshold),
            ("memory_threshold", self.memory_threshold),
            ("pause_threshold", self.pause_threshold),
            ("memory_pause_threshold", self.memory_pause_threshold),
            ("process_cpu_threshold", self.process_cpu_threshold),
            ("hysteresis", self.hysteresis),
        ] {
            if !(0.0..=1.0).contains(&value) || !value.is_finite() {
                return Err(format!("{name} debe estar en [0,1], vale {value}"));
            }
        }
        if self.pause_threshold <= self.cpu_threshold {
            return Err(format!(
                "pause_threshold ({}) debe superar cpu_threshold ({})",
                self.pause_threshold, self.cpu_threshold
            ));
        }
        if self.memory_pause_threshold <= self.memory_threshold {
            return Err(format!(
                "memory_pause_threshold ({}) debe superar memory_threshold ({})",
                self.memory_pause_threshold, self.memory_threshold
            ));
        }
        Ok(())
    }

    /// Decide la acción **sin** tener en cuenta la histéresis.
    ///
    /// Es la política pura: útil para tests deterministas y para auditar por qué se tomó una
    /// decisión. [`HostResourceGuard::should_throttle`] envuelve esta función añadiendo
    /// memoria del estado anterior.
    ///
    /// # El orden importa y es el de la severidad
    ///
    /// Primero la pausa —CPU del sistema, memoria del sistema, contención—, después la
    /// degradación —CPU del sistema, memoria, CPU del proceso, contención—. Se comprueba en
    /// ese orden para que un nodo que cumple varias condiciones a la vez reciba el motivo más
    /// grave, que es el que el operador necesita leer.
    #[must_use]
    pub fn evaluate(&self, metrics: &HostMetrics) -> ThrottleAction {
        let system_cpu = metrics.system_cpu();
        let system_ram = metrics.system_ram();
        let process_cpu = metrics.process_cpu;
        let contention = metrics.contention;

        if system_cpu > self.pause_threshold {
            return ThrottleAction::Pause {
                reason: format!(
                    "CPU del sistema {system_cpu:.2} > {:.2}: la IA local se detiene para no competir",
                    self.pause_threshold
                ),
            };
        }
        if system_ram > self.memory_pause_threshold {
            return ThrottleAction::Pause {
                reason: format!(
                    "memoria del sistema {system_ram:.2} > {:.2}: la IA local se detiene antes de provocar swap",
                    self.memory_pause_threshold
                ),
            };
        }
        if contention > self.pause_threshold {
            return ThrottleAction::Pause {
                reason: format!(
                    "contención medida {contention:.2} > {:.2}: la IA local se detiene",
                    self.pause_threshold
                ),
            };
        }
        if system_cpu > self.cpu_threshold {
            return ThrottleAction::Downgrade {
                from: String::new(),
                to: String::new(),
                reason: format!(
                    "CPU del sistema {system_cpu:.2} > {:.2}: se degrada a una variante más ligera",
                    self.cpu_threshold
                ),
            };
        }
        if system_ram > self.memory_threshold {
            return ThrottleAction::Downgrade {
                from: String::new(),
                to: String::new(),
                reason: format!(
                    "memoria del sistema {system_ram:.2} > {:.2}: se degrada a una variante más ligera",
                    self.memory_threshold
                ),
            };
        }
        if process_cpu > self.process_cpu_threshold {
            return ThrottleAction::Downgrade {
                from: String::new(),
                to: String::new(),
                reason: format!(
                    "este proceso consume {process_cpu:.2} de CPU > {:.2}: la IA local se degrada a sí misma",
                    self.process_cpu_threshold
                ),
            };
        }
        if contention > self.cpu_threshold {
            return ThrottleAction::Downgrade {
                from: String::new(),
                to: String::new(),
                reason: format!(
                    "contención medida {contention:.2} > {:.2}: se degrada a una variante más ligera",
                    self.cpu_threshold
                ),
            };
        }
        ThrottleAction::Continue
    }

    /// Carga de referencia para la histéresis: el máximo de las señales de **sistema**.
    ///
    /// `process_cpu` queda fuera a propósito. La histéresis existe para que un host que
    /// oscila alrededor de un umbral no haga cargar y descargar modelos en cada muestra; la
    /// CPU de este proceso responde a lo que la propia IA está haciendo y no oscila por el
    /// entorno, así que suavizarla sólo retrasaría una decisión que ya es nuestra.
    fn hysteresis_load(metrics: &HostMetrics) -> f64 {
        metrics
            .system_cpu()
            .max(metrics.system_ram())
            .max(metrics.contention)
            .clamp(0.0, 1.0)
    }

    /// Decide la acción aplicando histéresis.
    ///
    /// La firma es `&self` porque el estado se guarda con exclusión mutua interna: el
    /// guardián se comparte entre la tarea de servicio y la de telemetría.
    pub fn should_throttle(&self, metrics: &HostMetrics) -> ThrottleAction {
        let load = Self::hysteresis_load(metrics);
        let mut state = self
            .state
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);

        // Para salir del estado degradado hay que bajar del umbral menos el margen. La pausa
        // tiene un escalón propio, más alto: sin él, salir de `Paused` exigía bajar del
        // umbral de *degradación* menos el margen (0,60 con la política por defecto), de modo
        // que un host estable entre el 60 % y el 70 % mantenía la IA detenida sin ser
        // crítico.
        let resume_below = if state.paused {
            (self.pause_threshold - self.hysteresis).max(self.cpu_threshold)
        } else {
            (self.cpu_threshold - self.hysteresis).max(0.0)
        };

        let action = if state.throttled && load > resume_below {
            // Sigue por encima del margen de recuperación: se mantiene la decisión dura, con
            // el motivo recalculado para que el log diga la verdad del momento actual.
            if metrics.system_cpu() > self.pause_threshold
                || metrics.system_ram() > self.memory_pause_threshold
                || metrics.contention > self.pause_threshold
            {
                ThrottleAction::Pause {
                    reason: format!(
                        "carga del host {load:.2} sigue por encima de {resume_below:.2}: la IA local continúa detenida"
                    ),
                }
            } else {
                ThrottleAction::Downgrade {
                    from: String::new(),
                    to: String::new(),
                    reason: format!(
                        "carga del host {load:.2} sigue por encima de {resume_below:.2}: se mantiene la degradación"
                    ),
                }
            }
        } else {
            self.evaluate(metrics)
        };

        // El estado se actualiza **siempre**, también en la rama de histéresis. Antes sólo se
        // actualizaba cuando la decisión venía de `evaluate`, así que `paused` podía quedar
        // en `false` con la IA detenida y la siguiente recuperación usaba el escalón de
        // degradación en vez del de pausa. Era un estado incoherente que hacía la política
        // dependiente de por dónde había pasado, no de dónde está.
        state.throttled = !matches!(action, ThrottleAction::Continue);
        state.paused = matches!(action, ThrottleAction::Pause { .. });
        action
    }

    /// Aplica la acción a un worker, eligiendo la variante de destino si hace falta.
    ///
    /// Este es el punto donde la decisión se convierte en cambio real de modelo: se pide al
    /// selector una variante que no sea la activa y, si la hay, se carga; si no la hay, se
    /// pausa. Nunca se deja el nodo con una variante descargada sin decir por qué.
    ///
    /// # Errors
    ///
    /// Devuelve [`GuardError::InvalidPolicy`] si los umbrales no validan y
    /// [`GuardError::Worker`] si el worker rechaza el cambio.
    pub fn enforce<W: AdaptiveWorker>(
        &self,
        worker: &mut W,
        metrics: &HostMetrics,
    ) -> Result<EnforcementReport, GuardError> {
        self.validate().map_err(GuardError::InvalidPolicy)?;
        let decided = self.should_throttle(metrics);
        match decided {
            ThrottleAction::Continue => {
                let resumed = worker.resume()?;
                Ok(EnforcementReport {
                    action: ThrottleAction::Continue,
                    changed: resumed,
                    active_variant: worker
                        .active_variant()
                        .map(|variant| variant.variant_id.clone()),
                })
            }
            ThrottleAction::Downgrade {
                reason: decided_reason,
                ..
            } => {
                // Un worker pausado no expone variante activa, pero puede tener una cargada
                // esperando. Reanudar antes de decidir evita el bucle "pausado → no hay nada
                // que degradar → pausado", que dejaba la IA detenida para siempre aunque la
                // carga ya no fuese crítica.
                if worker.active_variant().is_none() {
                    worker.resume()?;
                }
                let Some(active) = worker.active_variant().cloned() else {
                    // Sin variante activa ni recuperable no hay nada que degradar: se pausa.
                    worker.pause("no hay variante activa que degradar")?;
                    return Ok(EnforcementReport {
                        action: ThrottleAction::Pause {
                            reason: "no hay variante activa que degradar".to_owned(),
                        },
                        changed: true,
                        active_variant: None,
                    });
                };
                // Degradación **escalonada**: se baja un nivel por evaluación, no de golpe a
                // la variante más pequeña. Con la histéresis, mientras la carga siga alta se
                // seguirá bajando en las siguientes evaluaciones, y el nodo no pierde
                // precisión de golpe por un pico momentáneo.
                //
                // Se filtra por memoria antes de elegir: bajar a una variante que no cabe no
                // es degradar, es fallar.
                let candidates: Vec<ModelVariant> =
                    lighter_variants(&active, &active.task, worker.zoo())
                        .into_iter()
                        .filter(|variant| variant.fits_measured(worker.profile()))
                        .collect();
                let Some(next) = candidates.last().cloned() else {
                    // La variante activa ya es la más ligera que cabe. Pausar sólo está
                    // justificado si la carga es realmente crítica; si la decisión viene del
                    // margen de histéresis (carga por debajo del umbral de degradación), el
                    // nodo ya está cediendo todo lo que puede y detenerlo no protege a nadie:
                    // lo dejaría en `Paused` sin haber dejado de estar por debajo del umbral.
                    let load = metrics.effective_load();
                    if load < self.cpu_threshold {
                        return Ok(EnforcementReport {
                            action: ThrottleAction::Downgrade {
                                from: active.variant_id.clone(),
                                to: active.variant_id.clone(),
                                reason: format!(
                                    "carga del host {load:.2} por debajo de {:.2}: {} ya es la variante más ligera que cabe, se mantiene",
                                    self.cpu_threshold, active.variant_id
                                ),
                            },
                            changed: false,
                            active_variant: Some(active.variant_id.clone()),
                        });
                    }
                    let detail = format!(
                        "no queda variante más ligera que {} que quepa en el nodo",
                        active.variant_id
                    );
                    worker.pause(&detail)?;
                    return Ok(EnforcementReport {
                        action: ThrottleAction::Pause { reason: detail },
                        changed: true,
                        active_variant: None,
                    });
                };
                worker.load_variant(&next)?;
                Ok(EnforcementReport {
                    action: ThrottleAction::Downgrade {
                        from: active.variant_id.clone(),
                        to: next.variant_id.clone(),
                        // El motivo de la decisión se conserva tal cual: es el que dice qué
                        // señal disparó el cambio (CPU del sistema, memoria o CPU de este
                        // proceso). Reconstruirlo aquí perdía esa información y hacía que
                        // toda degradación pareciera causada por la CPU del sistema.
                        reason: format!(
                            "{decided_reason}; {} → {} ({:.2} GB → {:.2} GB)",
                            active.variant_id,
                            next.variant_id,
                            active.resident_gb(),
                            next.resident_gb()
                        ),
                    },
                    changed: true,
                    active_variant: Some(next.variant_id),
                })
            }
            ThrottleAction::Pause { reason } => {
                worker.pause(&reason)?;
                Ok(EnforcementReport {
                    action: ThrottleAction::Pause { reason },
                    changed: true,
                    active_variant: None,
                })
            }
        }
    }

    /// Olvida el estado de histéresis (útil al reiniciar el nodo).
    pub fn reset(&self) {
        let mut state = self
            .state
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        *state = GuardState::default();
    }
}

/// Resultado de aplicar la política a un worker.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct EnforcementReport {
    /// Acción aplicada.
    pub action: ThrottleAction,
    /// `true` si el worker cambió de estado (variante o pausa).
    pub changed: bool,
    /// Variante activa después de aplicar.
    pub active_variant: Option<String>,
}

/// Error del guardián.
#[derive(Debug, Clone, PartialEq, Eq, thiserror::Error)]
pub enum GuardError {
    /// La política tiene umbrales incoherentes.
    #[error("política de recursos inválida: {0}")]
    InvalidPolicy(String),
    /// El worker rechazó el cambio.
    #[error("el worker no pudo aplicar la decisión: {0}")]
    Worker(String),
}

impl From<String> for GuardError {
    fn from(message: String) -> Self {
        Self::Worker(message)
    }
}

/// Nodo gestionable por el guardián.
///
/// Se abstrae para poder probar la política sin cargar un modelo de verdad: el test usa un
/// worker en memoria que registra lo que se le pide. La implementación real
/// ([`NodeWorker`]) delega en el plano de datos.
pub trait AdaptiveWorker {
    /// Perfil medido del nodo.
    fn profile(&self) -> &mesh_profiler::NodeCapabilityProfile;
    /// Catálogo disponible.
    fn zoo(&self) -> &ModelZoo;
    /// Variante activa, si el nodo está sirviendo.
    fn active_variant(&self) -> Option<&ModelVariant>;
    /// Carga una variante nueva.
    ///
    /// # Errors
    ///
    /// Devuelve una descripción si la carga falla.
    fn load_variant(&mut self, variant: &ModelVariant) -> Result<(), String>;
    /// Pausa la IA local para ceder el nodo.
    ///
    /// # Errors
    ///
    /// Devuelve una descripción si la pausa falla.
    fn pause(&mut self, reason: &str) -> Result<(), String>;
    /// Reanuda el servicio con la variante que corresponda.
    ///
    /// Devuelve `true` si hubo que reactivar algo.
    ///
    /// # Errors
    ///
    /// Devuelve una descripción si la reanudación falla.
    fn resume(&mut self) -> Result<bool, String>;
}

/// Worker del orquestador: guarda la variante activa y el estado de pausa.
///
/// No carga pesos en memoria: eso es responsabilidad del plano de datos. Lo que hace es
/// mantener el estado que el guardián necesita y delegar la carga en `loader` cuando se le
/// proporciona uno.
pub struct NodeWorker {
    profile: mesh_profiler::NodeCapabilityProfile,
    zoo: ModelZoo,
    task: String,
    active: Option<ModelVariant>,
    paused: bool,
    paused_reason: Option<String>,
    transitions: Vec<String>,
}

impl NodeWorker {
    /// Construye el worker para una tarea y una variante inicial.
    ///
    /// # Errors
    ///
    /// Devuelve [`GuardError::Worker`] si la variante no pertenece al catálogo.
    pub fn new(
        profile: mesh_profiler::NodeCapabilityProfile,
        zoo: ModelZoo,
        task: impl Into<String>,
        initial: &str,
    ) -> Result<Self, GuardError> {
        let task = task.into();
        let active = zoo.by_id(initial).cloned().ok_or_else(|| {
            GuardError::Worker(format!("la variante {initial} no está en el catálogo"))
        })?;
        Ok(Self {
            profile,
            zoo,
            task,
            active: Some(active),
            paused: false,
            paused_reason: None,
            transitions: Vec::new(),
        })
    }

    /// Historial de transiciones, para auditar la plasticidad.
    #[must_use]
    pub fn transitions(&self) -> &[String] {
        &self.transitions
    }

    /// `true` si la IA local está pausada.
    #[must_use]
    pub const fn is_paused(&self) -> bool {
        self.paused
    }

    /// Motivo de la pausa, si la hay.
    #[must_use]
    pub fn paused_reason(&self) -> Option<&str> {
        self.paused_reason.as_deref()
    }

    /// Tarea servida por el worker.
    #[must_use]
    pub fn task(&self) -> &str {
        &self.task
    }
}

impl AdaptiveWorker for NodeWorker {
    fn profile(&self) -> &mesh_profiler::NodeCapabilityProfile {
        &self.profile
    }

    fn zoo(&self) -> &ModelZoo {
        &self.zoo
    }

    fn active_variant(&self) -> Option<&ModelVariant> {
        if self.paused {
            None
        } else {
            self.active.as_ref()
        }
    }

    fn load_variant(&mut self, variant: &ModelVariant) -> Result<(), String> {
        self.active = Some(variant.clone());
        self.paused = false;
        self.paused_reason = None;
        self.transitions
            .push(format!("load:{}", variant.variant_id));
        Ok(())
    }

    fn pause(&mut self, reason: &str) -> Result<(), String> {
        self.paused = true;
        self.paused_reason = Some(reason.to_owned());
        self.transitions.push(format!("pause:{reason}"));
        Ok(())
    }

    fn resume(&mut self) -> Result<bool, String> {
        if !self.paused {
            return Ok(false);
        }
        self.paused = false;
        self.paused_reason = None;
        self.transitions.push("resume".to_owned());
        Ok(true)
    }
}

/// Crea un worker de referencia para tests y para el CLI, eligiendo la variante inicial con
/// el selector.
///
/// # Errors
///
/// Devuelve [`GuardError::Worker`] si ninguna variante sirve la tarea en ese nodo, o si la
/// variante elegida no está en el catálogo.
pub fn worker_for(
    profile: mesh_profiler::NodeCapabilityProfile,
    zoo: &ModelZoo,
    task: &str,
) -> Result<NodeWorker, GuardError> {
    let selection = mesh_scheduler::select_variant(&profile, &TaskSpec::new(task), zoo)
        .map_err(|error| GuardError::Worker(error.to_string()))?;
    let initial = selection.variant.variant_id;
    NodeWorker::new(profile, zoo.clone(), task, &initial)
}

/// Cadena de degradación disponible para una variante activa.
#[must_use]
pub fn downgrade_chain(active: &ModelVariant, task: &str, zoo: &ModelZoo) -> Vec<ModelVariant> {
    lighter_variants(active, task, zoo)
}

#[cfg(test)]
mod tests {
    #![allow(
        clippy::unwrap_used,
        clippy::expect_used,
        clippy::panic,
        clippy::float_cmp
    )]

    use super::*;
    use mesh_profiler::{NodeCapabilityProfile, StorageKind};
    use std::collections::BTreeMap;

    fn profile(node_id: &str, vram: f64) -> NodeCapabilityProfile {
        NodeCapabilityProfile {
            node_id: node_id.to_owned(),
            cpu_cores: 8,
            cpu_ghz: 3.0,
            cpu_gflops: 60.0,
            ram_gb: 32.0,
            ram_available_gb: 24.0,
            memory_bandwidth_gbps: 25.0,
            gpu_vram_gb: vram,
            gpu_name: None,
            npu_tops: 0.0,
            disk_type: StorageKind::Ssd,
            disk_read_mbps: 2000.0,
            network_latency_ms: 0.4,
            current_load: 0.0,
            sources: BTreeMap::new(),
            profiled_unix_ms: 1,
        }
    }

    fn metrics(cpu: f64, memory: f64) -> HostMetrics {
        HostMetrics::new(cpu, memory)
    }

    fn worker() -> NodeWorker {
        worker_for(
            profile("geekom", 24.0),
            &ModelZoo::hecate_reference(),
            "chat",
        )
        .expect("worker")
    }

    #[test]
    fn idle_host_continues() {
        let guard = HostResourceGuard::default();
        assert_eq!(
            guard.should_throttle(&metrics(0.1, 0.1)),
            ThrottleAction::Continue
        );
        assert!(!ThrottleAction::Continue.stops_service());
    }

    #[test]
    fn busy_host_downgrades() {
        let guard = HostResourceGuard::default();
        let action = guard.should_throttle(&metrics(0.75, 0.2));
        assert_eq!(action.kind(), "downgrade");
        assert!(!action.stops_service());
        assert!(action.reason().contains("0.75"));
    }

    #[test]
    fn critical_host_pauses() {
        let guard = HostResourceGuard::default();
        let action = guard.should_throttle(&metrics(0.95, 0.5));
        assert_eq!(action.kind(), "pause");
        assert!(action.stops_service());
    }

    #[test]
    fn memory_pressure_also_triggers_the_guard() {
        let guard = HostResourceGuard::default();
        let action = guard.should_throttle(&metrics(0.10, 0.85));
        assert_eq!(action.kind(), "downgrade");
    }

    #[test]
    fn measured_contention_counts_as_load() {
        let guard = HostResourceGuard::default();
        let contended = metrics(0.1, 0.1).with_contention(0.8, 4.0);
        assert_eq!(guard.should_throttle(&contended).kind(), "downgrade");
    }

    #[test]
    fn hysteresis_prevents_flapping() {
        let guard = HostResourceGuard::default();
        // Entra en degradación.
        assert_eq!(
            guard.should_throttle(&metrics(0.75, 0.2)).kind(),
            "downgrade"
        );
        // Bajar sólo un poco NO devuelve a Continue: hace falta bajar del margen.
        assert_eq!(
            guard.should_throttle(&metrics(0.68, 0.2)).kind(),
            "downgrade"
        );
        // Por debajo de 0.60 sí se recupera.
        assert_eq!(
            guard.should_throttle(&metrics(0.55, 0.2)),
            ThrottleAction::Continue
        );
    }

    #[test]
    fn hysteresis_state_can_be_reset() {
        let guard = HostResourceGuard::default();
        assert_eq!(
            guard.should_throttle(&metrics(0.75, 0.2)).kind(),
            "downgrade"
        );
        guard.reset();
        // Tras el reinicio, 0.68 ya no arrastra la degradación anterior.
        assert_eq!(
            guard.should_throttle(&metrics(0.68, 0.2)),
            ThrottleAction::Continue
        );
    }

    #[test]
    fn evaluate_is_pure_and_matches_the_stateful_policy_at_rest() {
        let guard = HostResourceGuard::default();
        assert_eq!(guard.evaluate(&metrics(0.1, 0.1)), ThrottleAction::Continue);
        assert_eq!(guard.evaluate(&metrics(0.8, 0.1)).kind(), "downgrade");
        assert_eq!(guard.evaluate(&metrics(0.99, 0.1)).kind(), "pause");
        // Llamar a `evaluate` no deja estado.
        assert_eq!(
            guard.should_throttle(&metrics(0.1, 0.1)),
            ThrottleAction::Continue
        );
    }

    #[test]
    fn policy_validation_rejects_incoherent_thresholds() {
        assert!(HostResourceGuard::default().validate().is_ok());
        let bad = HostResourceGuard::new(0.9, 0.8, 0.7, 0.1);
        assert!(
            bad.validate().is_err(),
            "la pausa no puede ser menor que la degradación"
        );
        let out_of_range = HostResourceGuard::new(1.5, 0.8, 1.9, 0.1);
        assert!(out_of_range.validate().is_err());
    }

    #[test]
    fn enforce_downgrades_to_a_lighter_variant() {
        let mut worker = worker();
        let before = worker.active_variant().expect("activa").clone();
        let guard = HostResourceGuard::default();
        let report = guard
            .enforce(&mut worker, &metrics(0.75, 0.2))
            .expect("aplica");

        assert_eq!(report.action.kind(), "downgrade");
        assert!(report.changed);
        let after = report.active_variant.expect("variante");
        let after_variant = worker.zoo().by_id(&after).expect("existe").clone();
        assert!(
            after_variant.resident_gb() < before.resident_gb(),
            "la variante degradada debe ocupar menos: {} vs {}",
            after_variant.resident_gb(),
            before.resident_gb()
        );
        assert!(!worker.is_paused());
    }

    #[test]
    fn enforce_pauses_on_a_critical_host() {
        let mut worker = worker();
        let guard = HostResourceGuard::default();
        let report = guard
            .enforce(&mut worker, &metrics(0.97, 0.5))
            .expect("aplica");
        assert_eq!(report.action.kind(), "pause");
        assert!(worker.is_paused());
        assert!(worker.active_variant().is_none());
        assert!(worker.paused_reason().is_some());
        assert!(
            worker
                .transitions()
                .iter()
                .any(|step| step.starts_with("pause:"))
        );
    }

    #[test]
    fn enforce_resumes_when_the_host_recovers() {
        let mut worker = worker();
        let guard = HostResourceGuard::default();
        guard
            .enforce(&mut worker, &metrics(0.97, 0.5))
            .expect("pausa");
        assert!(worker.is_paused());
        let report = guard
            .enforce(&mut worker, &metrics(0.2, 0.2))
            .expect("reanuda");
        assert_eq!(report.action, ThrottleAction::Continue);
        assert!(report.changed, "la primera reanudación cambia el estado");
        assert!(!worker.is_paused());
        assert!(worker.active_variant().is_some());
        assert!(worker.transitions().contains(&"resume".to_owned()));
    }

    #[test]
    fn enforce_keeps_the_node_serving_while_it_can() {
        // Criterio de la semana 3: con el host al 80 % el nodo NO se bloquea.
        let mut worker = worker();
        let guard = HostResourceGuard::default();
        let report = guard
            .enforce(&mut worker, &metrics(0.80, 0.5))
            .expect("aplica");
        assert_eq!(report.action.kind(), "downgrade");
        assert!(!worker.is_paused(), "el nodo debe seguir sirviendo");
        assert!(worker.active_variant().is_some());
    }

    #[test]
    fn a_load_ramp_only_moves_downhill() {
        // Regresión: una degradación no puede *subir* de variante. Con el selector genérico
        // (excluir la activa) el segundo paso volvía a int8 desde int4, que es lo contrario
        // de ceder recursos.
        let mut worker = worker();
        let guard = HostResourceGuard::default();
        let mut footprints: Vec<f64> = Vec::new();
        for cpu in [0.20, 0.75, 0.85] {
            guard
                .enforce(&mut worker, &metrics(cpu, 0.5))
                .expect("aplica");
            let active = worker.active_variant().expect("sigue sirviendo");
            footprints.push(active.resident_gb());
        }
        for window in footprints.windows(2) {
            assert!(
                window[1] <= window[0] + 1e-9,
                "la huella subió durante la rampa: {footprints:?}"
            );
        }
        // Un paso más y ya no queda nada más ligero: se pausa en lugar de subir.
        guard
            .enforce(&mut worker, &metrics(0.86, 0.5))
            .expect("aplica");
        assert!(worker.is_paused());
    }

    #[test]
    fn a_full_ramp_reaches_pause_and_recovers() {
        let mut worker = worker();
        let guard = HostResourceGuard::default();
        // Sube la carga hasta pausar.
        for cpu in [0.20, 0.75, 0.85, 0.95] {
            guard
                .enforce(&mut worker, &metrics(cpu, 0.5))
                .expect("aplica");
        }
        assert!(
            worker.is_paused(),
            "la carga crítica debe pausar la IA local"
        );
        assert!(worker.active_variant().is_none());
        // Y se recupera al bajar la carga.
        let report = guard
            .enforce(&mut worker, &metrics(0.25, 0.3))
            .expect("aplica");
        assert_eq!(report.action, ThrottleAction::Continue);
        assert!(!worker.is_paused());
        assert!(report.active_variant.is_some());
    }

    #[test]
    fn a_paused_worker_recovers_on_a_host_that_is_merely_busy() {
        // Regresión: la salida de `Paused` usaba el umbral de degradación menos el margen
        // (0,60), no el de pausa menos el margen (0,75 con el ADR 0002). Un host estabilizado
        // en la franja degradable —carga que la propia política considera normal— dejaba la
        // IA detenida indefinidamente: el worker no expone variante activa al estar pausado,
        // así que la rama de degradación lo volvía a pausar. Es el `Paused` permanente que el
        // guardián no puede permitirse.
        let mut worker = worker();
        let guard = HostResourceGuard::default();
        // Una sola degradación antes de la pausa: si el nodo llegara ya a la variante más
        // ligera, salir de `Paused` dentro de la banda degradable volvería a pausarlo por
        // falta de margen, que es otra regla y tiene su propio test.
        for cpu in [0.20, 0.75, 0.95] {
            guard
                .enforce(&mut worker, &metrics(cpu, 0.5))
                .expect("aplica");
        }
        assert!(worker.is_paused(), "la carga crítica debe pausar");

        // La carga baja a la franja degradable: 0,72 está por encima del umbral de
        // degradación (0,70) y por debajo del escalón de recuperación de la pausa (0,75).
        let report = guard
            .enforce(&mut worker, &metrics(0.72, 0.5))
            .expect("aplica");
        assert!(
            !worker.is_paused(),
            "un host al 72 % no es crítico: la IA debe volver a servir degradada"
        );
        assert_eq!(report.action.kind(), "downgrade");
        assert!(worker.active_variant().is_some());
    }

    #[test]
    fn pause_never_outlives_a_non_critical_host() {
        // Remate de la regresión anterior: si el host se queda clavado en un valor no crítico,
        // el guardián debe sacar al worker de `Paused` en la primera evaluación, no "algún
        // día". Se comprueba que al cabo del tiempo simulado sigue sirviendo.
        let mut worker = worker();
        let guard = HostResourceGuard::default();
        guard
            .enforce(&mut worker, &metrics(0.99, 0.9))
            .expect("pausa");
        assert!(worker.is_paused());

        let mut served = 0_u32;
        for _ in 0..200 {
            guard
                .enforce(&mut worker, &metrics(0.65, 0.5))
                .expect("aplica");
            if !worker.is_paused() && worker.active_variant().is_some() {
                served += 1;
            }
        }
        assert_eq!(
            served, 200,
            "el nodo siguió pausado con el host al 65 %: {served}/200 evaluaciones sirviendo"
        );
    }

    #[test]
    fn enforce_pauses_when_no_lighter_variant_exists() {
        // La variante más ligera ya está activa: degradar otra vez no es posible.
        let profile = profile("viejo", 0.0);
        let zoo = ModelZoo::hecate_reference();
        let mut worker = NodeWorker::new(profile, zoo, "chat", "ncm-chat-ternary").expect("worker");
        let guard = HostResourceGuard::default();
        let report = guard
            .enforce(&mut worker, &metrics(0.75, 0.2))
            .expect("aplica");
        assert_eq!(report.action.kind(), "pause");
        assert!(worker.is_paused());
        assert!(
            report.action.reason().contains("no queda variante"),
            "{}",
            report.action.reason()
        );
    }

    #[test]
    fn enforce_rejects_an_invalid_policy() {
        let mut worker = worker();
        let guard = HostResourceGuard::new(0.9, 0.8, 0.7, 0.1);
        assert!(matches!(
            guard.enforce(&mut worker, &metrics(0.1, 0.1)),
            Err(GuardError::InvalidPolicy(_))
        ));
    }

    #[test]
    fn worker_rejects_unknown_variants() {
        let zoo = ModelZoo::hecate_reference();
        assert!(NodeWorker::new(profile("x", 6.0), zoo, "chat", "no-existe").is_err());
    }

    #[test]
    fn worker_without_active_variant_pauses() {
        struct Empty(mesh_profiler::NodeCapabilityProfile, ModelZoo);
        impl AdaptiveWorker for Empty {
            fn profile(&self) -> &mesh_profiler::NodeCapabilityProfile {
                &self.0
            }
            fn zoo(&self) -> &ModelZoo {
                &self.1
            }
            fn active_variant(&self) -> Option<&ModelVariant> {
                None
            }
            fn load_variant(&mut self, _variant: &ModelVariant) -> Result<(), String> {
                Ok(())
            }
            fn pause(&mut self, _reason: &str) -> Result<(), String> {
                Ok(())
            }
            fn resume(&mut self) -> Result<bool, String> {
                Ok(false)
            }
        }
        let mut empty = Empty(profile("vacio", 0.0), ModelZoo::hecate_reference());
        let guard = HostResourceGuard::default();
        let report = guard
            .enforce(&mut empty, &metrics(0.75, 0.2))
            .expect("aplica");
        assert_eq!(report.action.kind(), "pause");
        assert!(report.active_variant.is_none());
    }

    #[test]
    fn downgrade_chain_is_exposed() {
        let zoo = ModelZoo::hecate_reference();
        let active = zoo.by_id("ncm-chat-fp16").expect("existe").clone();
        let chain = downgrade_chain(&active, "chat", &zoo);
        assert_eq!(chain.len(), 3);
        assert_eq!(chain[0].variant_id, "ncm-chat-ternary");
    }

    #[test]
    fn report_is_serializable() {
        let mut worker = worker();
        let guard = HostResourceGuard::default();
        let report = guard
            .enforce(&mut worker, &metrics(0.75, 0.2))
            .expect("aplica");
        let json = serde_json::to_string(&report).expect("serializa");
        assert!(json.contains("\"action\":\"downgrade\""));
        assert!(json.contains("\"changed\":true"));
    }
}
