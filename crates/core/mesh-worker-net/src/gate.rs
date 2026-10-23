//! Compuerta de servicio: el punto donde la decisión del guardián se convierte en hechos.
//!
//! # El fallo que corrige
//!
//! [`HostResourceGuard`] sabe decidir que la IA local debe ceder el nodo, pero una decisión
//! que nadie ejecuta no es una política: es un log. Hasta la corrección del hallazgo **R1**
//! del audit del 2026-10-23, `enforce` sólo se invocaba desde el subcomando `hecate-node
//! guard`, que simula la carga y no sirve peticiones. El bucle real de
//! [`Worker::serve`](crate::Worker::serve) no consultaba nada, así que un nodo podía estar al
//! 100 % de CPU del usuario y seguir aceptando trabajo.
//!
//! Esta compuerta es deliberadamente tonta. El worker no conoce umbrales ni histéresis: sólo
//! pregunta «¿estoy en servicio?». Quien decide es
//! [`mesh_orchestrator::HostResourceGuard`], que vive en el plano de control. La dirección de
//! la dependencia importa: `mesh-worker-net` no depende de `mesh-orchestrator`, así que la
//! política no puede filtrarse al bucle de red.
//!
//! ```text
//!   HostSampler ──► HostResourceGuard ──► ServiceGate ──► handle_connection
//!    (medición)        (política)         (estado)         (obediencia)
//! ```
//!
//! # Por qué una compuerta y no un flag suelto
//!
//! Porque hace falta el **motivo**. Rechazar una petición sin decir por qué convierte una
//! decisión de diseño en un fallo opaco para quien la recibe. Con la compuerta, el cliente
//! recibe `nodo pausado: cede el host a su usuario (cpu del sistema 0.91)`, que es
//! accionable: sabe que el nodo está vivo y que debe reintentar en otro sitio.
//!
//! # Lo que la compuerta no hace
//!
//! No interrumpe peticiones ya en vuelo. Un `Forward` que ya empezó termina: abortarlo a
//! mitad dejaría al siguiente nodo con activaciones huérfanas y sin forma de saberlo. La
//! pausa es para lo que aún no ha entrado.

use std::sync::Mutex;
use std::sync::atomic::{AtomicBool, AtomicU64, Ordering};

/// Motivo genérico con el que se rechaza una petición cuando el nodo está pausado.
pub const PAUSED_REJECTION: &str = "nodo pausado: cede el host a su usuario";

/// Número máximo de transiciones que se conservan para auditar la plasticidad.
///
/// El historial existe para el operador y para los tests, no para crecer sin límite en un
/// nodo que lleva semanas en marcha: sin tope, cada pausa y cada reanudación añadirían una
/// cadena que ya nadie va a leer. Se descarta la más antigua.
pub const MAX_TRANSITIONS: usize = 32;

/// Interruptor que el guardián del host acciona y que el bucle de servicio consulta.
///
/// Es un tipo compartido (`Arc`) por diseño: el worker lo lee en cada petición y el guardián
/// lo escribe desde otra tarea. Toda la sincronización interna es atómica o con cerrojo de
/// alcance corto, así que consultarlo en el camino caliente cuesta una carga atómica cuando
/// el nodo está en servicio.
///
/// # Ejemplo
///
/// ```
/// use mesh_worker_net::ServiceGate;
///
/// let gate = ServiceGate::new();
/// assert!(gate.rejection().is_none());
///
/// assert!(gate.pause("cpu del sistema 0.91"));
/// assert!(gate.is_paused());
/// assert!(gate.rejection().unwrap().contains("0.91"));
///
/// assert!(gate.resume());
/// assert!(!gate.is_paused());
/// ```
#[derive(Debug, Default)]
pub struct ServiceGate {
    paused: AtomicBool,
    reason: Mutex<Option<String>>,
    transitions: Mutex<Vec<String>>,
    pauses: AtomicU64,
}

impl ServiceGate {
    /// Crea una compuerta abierta: el nodo sirve con normalidad.
    #[must_use]
    pub fn new() -> Self {
        Self::default()
    }

    /// Pausa el servicio. Devuelve `true` si el estado cambió.
    ///
    /// Pausar dos veces no es un error —el guardián evalúa cada segundo y el host puede
    /// seguir cargado—, pero sólo la primera transición cuenta en [`Self::pauses`]: el
    /// contador mide cuántas veces se cedió el nodo, no cuántas muestras salieron cargadas.
    #[must_use]
    pub fn pause(&self, reason: &str) -> bool {
        let was_paused = self.paused.swap(true, Ordering::SeqCst);
        self.set_reason(Some(reason.to_owned()));
        if was_paused {
            return false;
        }
        self.pauses.fetch_add(1, Ordering::Relaxed);
        self.record(format!("pause:{reason}"));
        true
    }

    /// Reanuda el servicio. Devuelve `true` si el estado cambió.
    #[must_use]
    pub fn resume(&self) -> bool {
        let was_paused = self.paused.swap(false, Ordering::SeqCst);
        self.set_reason(None);
        if !was_paused {
            return false;
        }
        self.record("resume".to_owned());
        true
    }

    /// `true` si el nodo ha cedido el host y no debe aceptar trabajo nuevo.
    #[must_use]
    pub fn is_paused(&self) -> bool {
        self.paused.load(Ordering::SeqCst)
    }

    /// Motivo de la pausa, si la hay.
    ///
    /// Clona la cadena: el llamador puede quedarse con ella sin retener el cerrojo.
    #[must_use]
    pub fn reason(&self) -> Option<String> {
        self.reason
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .clone()
    }

    /// Respuesta de rechazo lista para enviar, o `None` si el nodo está en servicio.
    ///
    /// Es el método que usa el camino caliente: sin pausa no toca ningún cerrojo.
    #[must_use]
    pub fn rejection(&self) -> Option<String> {
        if !self.is_paused() {
            return None;
        }
        Some(match self.reason() {
            Some(reason) => format!("{PAUSED_REJECTION} ({reason})"),
            None => PAUSED_REJECTION.to_owned(),
        })
    }

    /// Veces que el nodo ha cedido el host desde que arrancó.
    #[must_use]
    pub fn pauses(&self) -> u64 {
        self.pauses.load(Ordering::Relaxed)
    }

    /// Historial acotado de transiciones, de la más antigua a la más reciente.
    #[must_use]
    pub fn transitions(&self) -> Vec<String> {
        self.transitions
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .clone()
    }

    fn set_reason(&self, value: Option<String>) {
        *self
            .reason
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner) = value;
    }

    fn record(&self, entry: String) {
        let mut log = self
            .transitions
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        if log.len() == MAX_TRANSITIONS {
            log.remove(0);
        }
        log.push(entry);
    }
}

#[cfg(test)]
mod tests {
    #![allow(clippy::unwrap_used, clippy::expect_used, clippy::panic)]

    use super::*;

    #[test]
    fn a_new_gate_serves() {
        let gate = ServiceGate::new();
        assert!(!gate.is_paused());
        assert!(gate.rejection().is_none());
        assert_eq!(gate.pauses(), 0);
    }

    #[test]
    fn pausing_twice_counts_one_cession() {
        let gate = ServiceGate::new();
        assert!(gate.pause("cpu 0.91"));
        assert!(!gate.pause("cpu 0.93"));
        assert_eq!(gate.pauses(), 1);
        assert_eq!(gate.transitions(), vec!["pause:cpu 0.91".to_owned()]);
    }

    #[test]
    fn the_rejection_carries_the_reason() {
        let gate = ServiceGate::new();
        assert!(gate.pause("ram del sistema 0.93"));
        let rejection = gate.rejection().unwrap();
        assert!(rejection.starts_with(PAUSED_REJECTION));
        assert!(rejection.contains("ram del sistema 0.93"));
    }

    #[test]
    fn resuming_clears_the_reason() {
        let gate = ServiceGate::new();
        assert!(gate.pause("cpu 0.91"));
        assert!(gate.resume());
        assert!(!gate.resume());
        assert!(gate.reason().is_none());
        assert!(gate.rejection().is_none());
        assert_eq!(
            gate.transitions(),
            vec!["pause:cpu 0.91".to_owned(), "resume".to_owned()]
        );
    }

    #[test]
    fn the_history_is_bounded() {
        let gate = ServiceGate::new();
        for round in 0..(MAX_TRANSITIONS) {
            assert!(gate.pause(&format!("ronda {round}")));
            assert!(gate.resume());
        }
        let log = gate.transitions();
        assert_eq!(log.len(), MAX_TRANSITIONS);
        assert_eq!(log.last().unwrap(), "resume");
        assert_eq!(gate.pauses(), 32);
    }
}
