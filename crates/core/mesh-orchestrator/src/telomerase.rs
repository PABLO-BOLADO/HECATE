//! Ronda de telomerasa: recolectar, fusionar y repartir adaptadores.
//!
//! Este módulo es la parte **de red** del Pilar C. La política del enjambre
//! ([`Swarm`](crate::swarm::Swarm)) es pura; aquí se le da acceso a los nodos mediante
//! el trait [`TelomeraseLink`], de modo que la ronda se puede probar con enlaces falsos
//! (sin gRPC) y en producción con clientes reales.
//!
//! Por qué un trait y no un cliente concreto: la orquestación de la fusión —qué nodos
//! participan, cómo se tratan los fallos, quién fusiona— es lógica de negocio y merece
//! tests deterministas. El transporte es un detalle sustituible.

use std::collections::BTreeMap;
use std::time::{Duration, SystemTime, UNIX_EPOCH};

use mesh_proto::{AdapterPayload, ApplyResponse};
use mesh_worker_net::Telomerase;
use serde::{Deserialize, Serialize};
use tracing::{info, warn};

/// Error de una ronda de telomerasa.
#[derive(Debug, thiserror::Error)]
pub enum TelomeraseRoundError {
    /// Ningún nodo participante respondió: no hay nada que fusionar.
    #[error("ningún nodo pudo ceder su adaptador: {0}")]
    NoPayloads(String),
    /// La fusión falló en el nodo designado.
    #[error("fusión fallida: {0}")]
    Merge(String),
    /// Un nodo rechazó el adaptador fusionado.
    #[error("aplicación fallida en {node}: {detail}")]
    Apply {
        /// Nodo que rechazó el adaptador.
        node: String,
        /// Detalle del rechazo.
        detail: String,
    },
}

/// Acceso a la telomerasa de un nodo.
///
/// Permite sustituir el transporte en los tests sin levantar servidores.
#[tonic::async_trait]
pub trait TelomeraseLink: Send + Sync {
    /// Pide el adaptador local del nodo.
    ///
    /// # Errors
    /// Devuelve un mensaje de error si el nodo no tiene telomerasa o no responde.
    async fn extract(&self, node_id: &str) -> Result<AdapterPayload, String>;

    /// Fusiona payloads (solo el nodo designado como fusionador lo implementa de verdad).
    ///
    /// # Errors
    /// Devuelve un mensaje de error si la fusión no es posible.
    async fn merge(
        &self,
        node_id: &str,
        payloads: Vec<AdapterPayload>,
    ) -> Result<AdapterPayload, String>;

    /// Aplica un adaptador fusionado a un nodo.
    ///
    /// # Errors
    /// Devuelve un mensaje de error si el nodo lo rechaza.
    async fn apply(&self, node_id: &str, payload: AdapterPayload) -> Result<ApplyResponse, String>;
}

/// Enlace basado en clientes gRPC reales, uno por nodo.
#[derive(Debug, Clone, Default)]
pub struct GrpcTelomeraseLink {
    clients: BTreeMap<String, Telomerase>,
    /// Nodo que ejerce de fusionador. Si es `None` se usa el primero que responda.
    merger: Option<String>,
}

impl GrpcTelomeraseLink {
    /// Crea el enlace con los clientes ya construidos.
    #[must_use]
    pub fn new(clients: BTreeMap<String, Telomerase>, merger: Option<String>) -> Self {
        Self { clients, merger }
    }

    /// Registra un cliente para un nodo.
    pub fn insert(&mut self, node_id: impl Into<String>, client: Telomerase) {
        self.clients.insert(node_id.into(), client);
    }

    /// Nodo fusionador designado.
    #[must_use]
    pub fn merger(&self) -> Option<&str> {
        self.merger.as_deref()
    }

    fn client(&self, node_id: &str) -> Result<&Telomerase, String> {
        self.clients
            .get(node_id)
            .ok_or_else(|| format!("sin cliente de telomerasa para {node_id}"))
    }
}

#[tonic::async_trait]
impl TelomeraseLink for GrpcTelomeraseLink {
    async fn extract(&self, node_id: &str) -> Result<AdapterPayload, String> {
        self.client(node_id)?
            .extract("")
            .await
            .map_err(|error| error.to_string())
    }

    async fn merge(
        &self,
        node_id: &str,
        payloads: Vec<AdapterPayload>,
    ) -> Result<AdapterPayload, String> {
        self.client(node_id)?
            .merge(payloads, "merged")
            .await
            .map_err(|error| error.to_string())
    }

    async fn apply(&self, node_id: &str, payload: AdapterPayload) -> Result<ApplyResponse, String> {
        self.client(node_id)?
            .apply(payload, "*")
            .await
            .map_err(|error| error.to_string())
    }
}

/// Informe de una ronda de integración.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct MergeReport {
    /// Momento de la ronda (segundos desde epoch).
    pub timestamp: u64,
    /// Nodos que cedieron su adaptador.
    pub contributed: Vec<String>,
    /// Nodos que fallaron al ceder (y siguen sirviendo inferencia).
    pub failed: BTreeMap<String, String>,
    /// Muestras locales totales de la fusión.
    pub samples: u64,
    /// Nodos que adoptaron el adaptador fusionado.
    pub applied: Vec<String>,
    /// Identificador del adaptador resultante.
    pub adapter_id: String,
    /// Duración total de la ronda.
    pub elapsed_ms: f64,
}

impl MergeReport {
    /// `true` si la ronda completó recolección, fusión y al menos una aplicación.
    #[must_use]
    pub fn is_success(&self) -> bool {
        !self.contributed.is_empty() && !self.applied.is_empty()
    }
}

fn now_secs() -> u64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_or(0, |elapsed| elapsed.as_secs())
}

/// Ejecuta una ronda completa: recolectar, fusionar y repartir.
///
/// Reglas de tolerancia a fallos, en orden:
///
/// 1. **Un nodo que no responde no detiene la ronda**: se registra en `failed` y se sigue
///    con los demás. La telomerasa es una mejora, no un requisito del servicio.
/// 2. **Con un solo payload no se fusiona en otro nodo**: se usa tal cual como adaptador
///    colectivo. Fusionar un elemento es una identidad, y viajar al fusionador solo añade
///    latencia.
/// 3. **Si nadie responde**, la ronda devuelve [`TelomeraseRoundError::NoPayloads`]: el
///    orquestador lo registra y espera al siguiente intervalo.
/// 4. **Si un nodo rechaza el fusionado**, se anota y se sigue con los demás: el
///    conocimiento colectivo se aplica donde se puede.
///
/// # Errors
/// Devuelve error si no hay payloads o si la fusión falla.
pub async fn telomerase_round<L>(
    link: &L,
    participants: &[String],
    merge_node: &str,
) -> Result<MergeReport, TelomeraseRoundError>
where
    L: TelomeraseLink + ?Sized,
{
    let started = std::time::Instant::now();
    let mut contributed: Vec<String> = Vec::new();
    let mut failed: BTreeMap<String, String> = BTreeMap::new();
    let mut payloads: Vec<AdapterPayload> = Vec::new();

    for node_id in participants {
        match link.extract(node_id).await {
            Ok(payload) => {
                contributed.push(node_id.clone());
                payloads.push(payload);
            }
            Err(error) => {
                warn!(node = %node_id, %error, "el nodo no pudo ceder su adaptador");
                failed.insert(node_id.clone(), error);
            }
        }
    }

    if payloads.is_empty() {
        return Err(TelomeraseRoundError::NoPayloads(format!(
            "{}/{} nodos fallaron",
            failed.len(),
            participants.len()
        )));
    }

    let samples: u64 = payloads.iter().map(|payload| payload.samples).sum();
    let merged = if payloads.len() == 1 {
        let mut only = payloads.remove(0);
        "merged".clone_into(&mut only.adapter_id);
        "swarm".clone_into(&mut only.node_id);
        only
    } else {
        link.merge(merge_node, payloads)
            .await
            .map_err(TelomeraseRoundError::Merge)?
    };
    let adapter_id = merged.adapter_id.clone();

    let mut applied: Vec<String> = Vec::new();
    for node_id in participants {
        if !contributed.contains(node_id) {
            // Un nodo que no cedió no adopta: no ha demostrado tener telomerasa viva.
            continue;
        }
        match link.apply(node_id, merged.clone()).await {
            Ok(response) if response.applied => applied.push(node_id.clone()),
            Ok(_) => {
                failed.insert(node_id.clone(), "el nodo no aplicó el adaptador".to_owned());
            }
            Err(error) => {
                failed.insert(node_id.clone(), error);
            }
        }
    }

    let elapsed_ms = started.elapsed().as_secs_f64() * 1000.0;
    info!(
        contributed = contributed.len(),
        applied = applied.len(),
        samples,
        elapsed_ms,
        "ronda de telomerasa completada"
    );
    Ok(MergeReport {
        timestamp: now_secs(),
        contributed,
        failed,
        samples,
        applied,
        adapter_id,
        elapsed_ms,
    })
}

/// Intervalo de fusión por defecto de la telomerasa.
pub const DEFAULT_MERGE_INTERVAL: Duration = Duration::from_secs(300);

#[cfg(test)]
mod tests {
    #![allow(clippy::unwrap_used, clippy::expect_used)]

    use std::sync::Mutex;

    use mesh_proto::AdapterTensor;

    use super::*;

    /// Enlace falso: registra las llamadas y permite inyectar fallos.
    #[derive(Default)]
    struct FakeLink {
        payloads: BTreeMap<String, AdapterPayload>,
        dead: Vec<String>,
        reject_apply: Vec<String>,
        extracted: Mutex<Vec<String>>,
        merged: Mutex<Vec<usize>>,
        applied: Mutex<Vec<String>>,
    }

    fn payload(node_id: &str, samples: u64) -> AdapterPayload {
        AdapterPayload {
            adapter_id: format!("{node_id}-local"),
            base_model: "ncm-base".to_owned(),
            node_id: node_id.to_owned(),
            samples,
            loss: 0.5,
            rank: 2,
            alpha: 4.0,
            tensors: vec![AdapterTensor {
                name: "blocks.0.qkv.lora_a".to_owned(),
                shape: vec![2, 4],
                data: vec![0_u8; 32],
            }],
            created_unix_ms: 0,
        }
    }

    #[tonic::async_trait]
    impl TelomeraseLink for FakeLink {
        async fn extract(&self, node_id: &str) -> Result<AdapterPayload, String> {
            self.extracted
                .lock()
                .expect("lock")
                .push(node_id.to_owned());
            if self.dead.iter().any(|dead| dead == node_id) {
                return Err("nodo caído".to_owned());
            }
            self.payloads
                .get(node_id)
                .cloned()
                .ok_or_else(|| "sin adaptador".to_owned())
        }

        async fn merge(
            &self,
            _node_id: &str,
            payloads: Vec<AdapterPayload>,
        ) -> Result<AdapterPayload, String> {
            self.merged.lock().expect("lock").push(payloads.len());
            let samples: u64 = payloads.iter().map(|payload| payload.samples).sum();
            Ok(AdapterPayload {
                adapter_id: "merged".to_owned(),
                node_id: "swarm".to_owned(),
                samples,
                ..payload("swarm", samples)
            })
        }

        async fn apply(
            &self,
            node_id: &str,
            _payload: AdapterPayload,
        ) -> Result<ApplyResponse, String> {
            self.applied.lock().expect("lock").push(node_id.to_owned());
            if self.reject_apply.iter().any(|reject| reject == node_id) {
                return Err("adaptador rechazado".to_owned());
            }
            Ok(ApplyResponse {
                applied: true,
                adapter_id: "merged".to_owned(),
                tensors_touched: 1,
                parameter_count: 8,
            })
        }
    }

    #[tokio::test]
    async fn round_collects_merges_and_applies_everywhere() {
        let link = FakeLink {
            payloads: BTreeMap::from([
                ("a".to_owned(), payload("a", 300)),
                ("b".to_owned(), payload("b", 100)),
            ]),
            ..FakeLink::default()
        };
        let report = telomerase_round(&link, &["a".to_owned(), "b".to_owned()], "a")
            .await
            .expect("ronda");

        assert_eq!(report.contributed, vec!["a", "b"]);
        assert_eq!(report.applied, vec!["a", "b"]);
        assert_eq!(report.samples, 400);
        assert_eq!(report.adapter_id, "merged");
        assert!(report.failed.is_empty());
        assert!(report.is_success());
        assert_eq!(*link.merged.lock().unwrap(), vec![2]);
    }

    #[tokio::test]
    async fn a_dead_node_does_not_stop_the_round() {
        let link = FakeLink {
            payloads: BTreeMap::from([
                ("a".to_owned(), payload("a", 10)),
                ("b".to_owned(), payload("b", 20)),
            ]),
            dead: vec!["b".to_owned()],
            ..FakeLink::default()
        };
        let report = telomerase_round(&link, &["a".to_owned(), "b".to_owned()], "a")
            .await
            .expect("ronda");

        assert_eq!(report.contributed, vec!["a"]);
        assert_eq!(report.applied, vec!["a"]);
        assert!(report.failed.contains_key("b"));
        assert_eq!(report.samples, 10);
    }

    #[tokio::test]
    async fn single_payload_is_not_sent_to_the_merger() {
        let link = FakeLink {
            payloads: BTreeMap::from([("a".to_owned(), payload("a", 5))]),
            ..FakeLink::default()
        };
        let report = telomerase_round(&link, &["a".to_owned()], "a")
            .await
            .expect("ronda");
        assert_eq!(report.adapter_id, "merged");
        assert_eq!(report.samples, 5);
        // No hubo fusión remota: con un solo payload sería una identidad.
        assert!(link.merged.lock().unwrap().is_empty());
    }

    #[tokio::test]
    async fn no_payloads_is_an_error_but_not_a_panic() {
        let link = FakeLink {
            dead: vec!["a".to_owned(), "b".to_owned()],
            ..FakeLink::default()
        };
        let result = telomerase_round(&link, &["a".to_owned(), "b".to_owned()], "a").await;
        assert!(matches!(result, Err(TelomeraseRoundError::NoPayloads(_))));
    }

    #[tokio::test]
    async fn a_node_that_rejects_the_adapter_is_reported() {
        let link = FakeLink {
            payloads: BTreeMap::from([
                ("a".to_owned(), payload("a", 1)),
                ("b".to_owned(), payload("b", 1)),
            ]),
            reject_apply: vec!["b".to_owned()],
            ..FakeLink::default()
        };
        let report = telomerase_round(&link, &["a".to_owned(), "b".to_owned()], "a")
            .await
            .expect("ronda");
        assert_eq!(report.applied, vec!["a"]);
        assert!(report.failed.contains_key("b"));
        assert!(report.is_success());
    }

    #[tokio::test]
    async fn a_node_that_never_contributed_does_not_adopt() {
        let link = FakeLink {
            payloads: BTreeMap::from([("a".to_owned(), payload("a", 1))]),
            dead: vec!["c".to_owned()],
            ..FakeLink::default()
        };
        let report = telomerase_round(&link, &["a".to_owned(), "c".to_owned()], "a")
            .await
            .expect("ronda");
        assert_eq!(report.applied, vec!["a"]);
        assert!(!link.applied.lock().unwrap().contains(&"c".to_owned()));
    }

    #[test]
    fn grpc_link_validates_and_records_endpoints() {
        let client =
            Telomerase::new("http://127.0.0.1:50051", Duration::from_secs(1)).expect("válido");
        let link = GrpcTelomeraseLink::new(
            BTreeMap::from([("a".to_owned(), client)]),
            Some("a".to_owned()),
        );
        assert_eq!(link.merger(), Some("a"));
        assert!(link.client("b").is_err());
    }
}
