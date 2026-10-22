//! Cliente de JEV como **plano de decisión** (System One).
//!
//! # Por qué JEV y no un router numérico
//!
//! Un router determinista sólo sabe comparar números que ya le han dado. JEV
//! recibe un estado y devuelve una **decisión estructurada** —`choice`, `score`,
//! `noul`— en el orden de 70–500 ms, con una mediana de ~92 ms en despliegues
//! optimizados. Ese coste es despreciable frente a la inferencia que selecciona,
//! que es exactamente la ventaja que se busca: decidir rápido y barato para
//! gastar el presupuesto donde importa.
//!
//! JEV **no genera texto**. No se le pide prosa ni razonamiento largo: se le pide
//! una elección entre opciones enumeradas, con una puntuación de confianza. Por
//! eso encaja como *System One* y el pipeline NCM queda como *System Two*: el
//! sistema rápido decide cuándo merece la pena despertar al caro.
//!
//! # Contrato implementado
//!
//! ```text
//! POST /v1/systemone
//! {"questions": {"route": {"options": [...]}, "severity": {...}, "needs_human": {...}},
//!  "state": {...}}
//!
//! 200 {"choice": "ncm-base#1", "score": 0.87, "noul": "..."}
//! ```
//!
//! Este contrato es el que se documenta en `docs/deep-research/jev.md`. Si el
//! servicio real difiere, sólo hay que tocar dos funciones —[`build_request`] y
//! [`parse_decision`]— porque todo lo demás es transporte, tiempo de espera y
//! degradación.
//!
//! # Degradación
//!
//! Si JEV no responde en `timeout`, responde con error, o devuelve una opción que
//! no estaba entre las candidatas, el cliente **no falla**: usa el router
//! determinista y marca la decisión como [`DecisionSource::Fallback`]. Un plano
//! de decisión que puede tumbar el clúster cuando se cae no es un plano de
//! decisión, es un punto único de fallo.

use std::collections::BTreeSet;
use std::time::{Duration, Instant};

use mesh_scheduler::growth::GrowthAction;
use mesh_scheduler::{LayerRange, NodeProfile, SwarmPlan, growth_decision};
use serde::{Deserialize, Serialize};
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::TcpStream;

/// Endpoint por defecto del servicio de decisión.
pub const DEFAULT_ENDPOINT: &str = "http://127.0.0.1:8710/v1/systemone";

/// Tiempo máximo de espera por decisión.
///
/// Se alinea con el extremo alto de la ventana publicada (70–500 ms). Pasado ese
/// punto, esperar a JEV cuesta más que decidir con el router determinista.
pub const DEFAULT_TIMEOUT: Duration = Duration::from_millis(500);

/// Bytes máximos que se aceptan de respuesta.
pub const MAX_RESPONSE_BYTES: usize = 1024 * 1024;

/// Quién tomó la decisión.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum DecisionSource {
    /// La decidió JEV.
    Jev,
    /// La decidió el router determinista por falta de respuesta válida.
    Fallback,
}

/// Errores del cliente de decisión.
#[derive(Debug, thiserror::Error)]
pub enum JevError {
    /// El endpoint no es un `http://host[:puerto]/ruta` válido.
    #[error("endpoint de JEV inválido: {0}")]
    InvalidEndpoint(String),
    /// No hay candidatos entre los que elegir.
    #[error("no hay pipelines candidatos para decidir")]
    NoCandidates,
    /// Fallo de red.
    #[error("fallo de red hablando con JEV: {0}")]
    Io(#[from] std::io::Error),
    /// El servicio no contestó en plazo.
    #[error("JEV no respondió en {0:?}")]
    Timeout(Duration),
    /// El servicio contestó con un código distinto de 200.
    #[error("JEV respondió con estado {0}")]
    Status(u16),
    /// La respuesta no se pudo interpretar.
    #[error("respuesta de JEV ilegible: {0}")]
    Malformed(String),
}

/// Decisión devuelta por JEV, tal cual la define el contrato.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct JevDecision {
    /// Opción elegida.
    pub choice: String,
    /// Confianza declarada, en `[0, 1]`.
    pub score: f64,
    /// Justificación corta y estructurada.
    #[serde(default)]
    pub noul: String,
}

/// Resultado de una decisión de enrutamiento.
#[derive(Debug, Clone, PartialEq, Serialize)]
pub struct RouteDecision {
    /// Pipeline elegido.
    pub pipeline_id: String,
    /// Quién decidió.
    pub source: DecisionSource,
    /// Confianza declarada (`0.0` para el *fallback* determinista).
    pub score: f64,
    /// Justificación.
    pub noul: String,
    /// Tiempo que costó decidir.
    pub elapsed_ms: f64,
    /// Motivo del descenso, si lo hubo.
    pub degraded: Option<String>,
}

impl RouteDecision {
    /// `true` si la decisión no vino de JEV.
    #[must_use]
    pub const fn is_fallback(&self) -> bool {
        matches!(self.source, DecisionSource::Fallback)
    }
}

/// Estado del clúster que se envía a JEV.
///
/// Se llama `DecisionState` y no `ClusterState` porque el orquestador ya expone
/// un `ClusterState` con el despliegue de workers; éste es la proyección mínima
/// que necesita el plano de decisión.
#[derive(Debug, Clone, PartialEq, Serialize)]
pub struct DecisionState {
    /// Plan vigente; de él salen las candidatas y la referencia de crecimiento.
    pub plan: SwarmPlan,
    /// Perfiles conocidos de los nodos.
    pub nodes: Vec<NodeProfile>,
    /// Nodos marcados como caídos.
    pub down: BTreeSet<String>,
}

impl DecisionState {
    /// Construye el estado a partir del plan.
    #[must_use]
    pub fn new(plan: SwarmPlan, nodes: Vec<NodeProfile>) -> Self {
        Self {
            plan,
            nodes,
            down: BTreeSet::new(),
        }
    }

    /// Marca un nodo como caído.
    #[must_use]
    pub fn with_down(mut self, node_id: impl Into<String>) -> Self {
        self.down.insert(node_id.into());
        self
    }

    /// Nodos vivos.
    #[must_use]
    pub fn alive_nodes(&self) -> Vec<&NodeProfile> {
        self.nodes
            .iter()
            .filter(|node| !self.down.contains(&node.node_id))
            .collect()
    }

    /// Perfil de un nodo.
    #[must_use]
    pub fn profile(&self, node_id: &str) -> Option<&NodeProfile> {
        self.nodes.iter().find(|node| node.node_id == node_id)
    }

    /// Latencia estimada de un pipeline: suma de la latencia declarada de sus
    /// etapas vivas más un salto por tramo.
    ///
    /// Es una estimación de coste, no una medición: sirve para ordenar
    /// candidatas, que es justo lo que necesita el *fallback*.
    #[must_use]
    pub fn pipeline_latency_ms(&self, pipeline_id: &str) -> f64 {
        let Some(pipeline) = self.plan.pipeline(pipeline_id) else {
            return f64::INFINITY;
        };
        let mut total = 0.0;
        for stage in &pipeline.stages {
            if self.down.contains(&stage.node_id) {
                return f64::INFINITY;
            }
            total += self
                .profile(&stage.node_id)
                .map_or(1.0, |node| node.latency_ms.max(0.1));
        }
        total + 0.15 * f64::from(u32::try_from(pipeline.hops().max(1)).unwrap_or(1))
    }

    /// Pipelines con todas sus etapas vivas.
    #[must_use]
    pub fn live_pipelines(&self) -> Vec<String> {
        let mut identifiers: Vec<String> = self
            .plan
            .pipelines
            .iter()
            .filter(|pipeline| {
                pipeline
                    .stages
                    .iter()
                    .all(|stage| !self.down.contains(&stage.node_id))
            })
            .map(|pipeline| pipeline.pipeline_id.clone())
            .collect();
        identifiers.sort();
        identifiers
    }
}

/// Configuración del cliente.
#[derive(Debug, Clone, PartialEq)]
pub struct JevConfig {
    /// Endpoint completo; `None` desactiva JEV y usa siempre el *fallback*.
    pub endpoint: Option<String>,
    /// Tiempo máximo de espera.
    pub timeout: Duration,
}

impl Default for JevConfig {
    fn default() -> Self {
        Self {
            endpoint: Some(DEFAULT_ENDPOINT.to_owned()),
            timeout: DEFAULT_TIMEOUT,
        }
    }
}

impl JevConfig {
    /// Cliente desactivado: siempre decide el router determinista.
    #[must_use]
    pub const fn disabled() -> Self {
        Self {
            endpoint: None,
            timeout: DEFAULT_TIMEOUT,
        }
    }

    /// Fija el endpoint.
    #[must_use]
    pub fn with_endpoint(mut self, endpoint: impl Into<String>) -> Self {
        self.endpoint = Some(endpoint.into());
        self
    }

    /// Fija el tiempo máximo de espera.
    #[must_use]
    pub const fn with_timeout(mut self, timeout: Duration) -> Self {
        self.timeout = timeout;
        self
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
struct HttpTarget {
    host: String,
    port: u16,
    path: String,
}

fn parse_endpoint(endpoint: &str) -> Result<HttpTarget, JevError> {
    let rest = endpoint.strip_prefix("http://").ok_or_else(|| {
        JevError::InvalidEndpoint(format!(
            "{endpoint}: sólo se admite http:// (https exigiría TLS y no está enlazado)"
        ))
    })?;
    let (authority, path) = rest
        .split_once('/')
        .map_or((rest, ""), |(host, tail)| (host, tail));
    if authority.is_empty() {
        return Err(JevError::InvalidEndpoint(format!(
            "{endpoint}: falta el host"
        )));
    }
    let (host, port) = match authority.rsplit_once(':') {
        Some((host, port)) => {
            let port = port
                .parse::<u16>()
                .map_err(|_| JevError::InvalidEndpoint(format!("{endpoint}: puerto inválido")))?;
            (host.to_owned(), port)
        }
        None => (authority.to_owned(), 80),
    };
    if host.is_empty() {
        return Err(JevError::InvalidEndpoint(format!(
            "{endpoint}: falta el host"
        )));
    }
    Ok(HttpTarget {
        host,
        port,
        path: format!("/{path}"),
    })
}

/// Construye el cuerpo de la petición a partir del estado y las candidatas.
///
/// Se expone porque el contrato puede cambiar sin tocar el transporte: si el
/// servicio real espera otro esquema, esta es la única función que se reescribe.
#[must_use]
pub fn build_request(state: &DecisionState, candidates: &[String]) -> serde_json::Value {
    let context: Vec<serde_json::Value> = candidates
        .iter()
        .map(|pipeline_id| {
            serde_json::json!({
                "pipeline": pipeline_id,
                "latency_ms": state.pipeline_latency_ms(pipeline_id),
            })
        })
        .collect();
    serde_json::json!({
        "questions": {
            "route": {"options": candidates},
            "severity": {"options": ["low", "high"]},
            "needs_human": {"options": ["no", "yes"]},
        },
        "state": {
            "model_id": state.plan.model_id,
            "down_nodes": state.down.iter().collect::<Vec<_>>(),
            "alive_nodes": state.alive_nodes().len(),
            "pipelines": context,
        }
    })
}

/// Interpreta la respuesta del servicio.
///
/// # Errors
///
/// Devuelve [`JevError::Malformed`] si el JSON no tiene la forma esperada.
pub fn parse_decision(body: &str) -> Result<JevDecision, JevError> {
    let decision: JevDecision = serde_json::from_str(body.trim())
        .map_err(|error| JevError::Malformed(format!("{error}: {body}")))?;
    if decision.choice.trim().is_empty() {
        return Err(JevError::Malformed("`choice` vacío".to_owned()));
    }
    if !(0.0..=1.0).contains(&decision.score) {
        return Err(JevError::Malformed(format!(
            "`score` fuera de [0,1]: {}",
            decision.score
        )));
    }
    Ok(decision)
}

fn http_response_body(raw: &[u8]) -> Result<(u16, String), JevError> {
    let split = raw
        .windows(4)
        .position(|window| window == b"\r\n\r\n")
        .ok_or_else(|| JevError::Malformed("respuesta sin cabeceras completas".to_owned()))?;
    let headers = String::from_utf8_lossy(&raw[..split]);
    let mut lines = headers.split("\r\n");
    let status_line = lines
        .next()
        .ok_or_else(|| JevError::Malformed("respuesta vacía".to_owned()))?;
    let mut parts = status_line.split_whitespace();
    let _version = parts.next();
    let status = parts
        .next()
        .and_then(|code| code.parse::<u16>().ok())
        .ok_or_else(|| JevError::Malformed(format!("línea de estado ilegible: {status_line}")))?;
    let content_length = lines
        .filter_map(|line| line.split_once(':'))
        .find(|(name, _)| name.eq_ignore_ascii_case("content-length"))
        .and_then(|(_, value)| value.trim().parse::<usize>().ok());
    let body = &raw[split + 4..];
    let body = match content_length {
        Some(length) if length <= body.len() => &body[..length],
        _ => body,
    };
    Ok((status, String::from_utf8_lossy(body).into_owned()))
}

/// Cliente del plano de decisión.
#[derive(Debug, Clone)]
pub struct JevClient {
    config: JevConfig,
}

impl Default for JevClient {
    fn default() -> Self {
        Self::new(JevConfig::default())
    }
}

impl JevClient {
    /// Construye el cliente.
    #[must_use]
    pub const fn new(config: JevConfig) -> Self {
        Self { config }
    }

    /// Cliente desactivado (todo va por el router determinista).
    #[must_use]
    pub const fn disabled() -> Self {
        Self::new(JevConfig::disabled())
    }

    /// `true` si hay endpoint configurado.
    #[must_use]
    pub const fn is_enabled(&self) -> bool {
        self.config.endpoint.is_some()
    }

    /// Tiempo máximo de espera configurado.
    #[must_use]
    pub const fn timeout(&self) -> Duration {
        self.config.timeout
    }

    /// Envía una petición y devuelve el cuerpo de la respuesta.
    ///
    /// # Errors
    ///
    /// Devuelve [`JevError::Timeout`] si se agota el plazo, [`JevError::Status`]
    /// si el código no es 200, y errores de red o de formato en su caso.
    pub async fn post_json(&self, body: &str) -> Result<String, JevError> {
        let endpoint = self
            .config
            .endpoint
            .as_deref()
            .ok_or_else(|| JevError::InvalidEndpoint("cliente desactivado".to_owned()))?;
        let target = parse_endpoint(endpoint)?;
        let request = format!(
            "POST {path} HTTP/1.1\r\nHost: {host}:{port}\r\nContent-Type: application/json\r\n\
             Content-Length: {length}\r\nConnection: close\r\n\r\n{body}",
            path = target.path,
            host = target.host,
            port = target.port,
            length = body.len(),
        );
        let exchange = async {
            let mut stream = TcpStream::connect((target.host.as_str(), target.port)).await?;
            stream.set_nodelay(true)?;
            stream.write_all(request.as_bytes()).await?;
            stream.flush().await?;
            let mut raw = Vec::new();
            let mut chunk = [0_u8; 4096];
            loop {
                let read = stream.read(&mut chunk).await?;
                if read == 0 {
                    break;
                }
                raw.extend_from_slice(&chunk[..read]);
                if raw.len() > MAX_RESPONSE_BYTES {
                    return Err(JevError::Malformed(format!(
                        "respuesta mayor de {MAX_RESPONSE_BYTES} bytes"
                    )));
                }
            }
            Ok::<Vec<u8>, JevError>(raw)
        };
        let raw = match tokio::time::timeout(self.config.timeout, exchange).await {
            Err(_) => return Err(JevError::Timeout(self.config.timeout)),
            Ok(Err(error)) => return Err(error),
            Ok(Ok(raw)) => raw,
        };
        let (status, body) = http_response_body(&raw)?;
        if status != 200 {
            return Err(JevError::Status(status));
        }
        Ok(body)
    }

    /// Decide qué pipeline atiende una petición.
    ///
    /// Nunca falla por culpa de JEV: si no hay respuesta válida, degrada al
    /// router determinista y lo deja anotado en
    /// [`RouteDecision::degraded`].
    ///
    /// # Errors
    ///
    /// Sólo devuelve error si no hay candidatas vivas.
    pub async fn decide_route(
        &self,
        state: &DecisionState,
        candidates: &[String],
    ) -> Result<RouteDecision, JevError> {
        let live: Vec<String> = candidates
            .iter()
            .filter(|pipeline| {
                state.plan.pipeline(pipeline).is_some_and(|plan| {
                    plan.stages
                        .iter()
                        .all(|stage| !state.down.contains(&stage.node_id))
                })
            })
            .cloned()
            .collect();
        if live.is_empty() {
            return Err(JevError::NoCandidates);
        }
        let fallback = || deterministic_route(state, &live);

        if !self.is_enabled() {
            return Ok(RouteDecision {
                degraded: Some("JEV desactivado; se usa el router determinista".to_owned()),
                ..fallback()
            });
        }

        let started = Instant::now();
        let payload = build_request(state, &live);
        let body = serde_json::to_string(&payload)
            .map_err(|error| JevError::Malformed(error.to_string()))?;

        match self.post_json(&body).await {
            Ok(response) => match parse_decision(&response) {
                Ok(decision) if live.contains(&decision.choice) => Ok(RouteDecision {
                    pipeline_id: decision.choice,
                    source: DecisionSource::Jev,
                    score: decision.score,
                    noul: decision.noul,
                    elapsed_ms: started.elapsed().as_secs_f64() * 1000.0,
                    degraded: None,
                }),
                Ok(decision) => Ok(RouteDecision {
                    degraded: Some(format!(
                        "JEV eligió `{}`, que no está entre las candidatas; se descarta",
                        decision.choice
                    )),
                    ..fallback()
                }),
                Err(error) => Ok(RouteDecision {
                    degraded: Some(error.to_string()),
                    ..fallback()
                }),
            },
            Err(error) => Ok(RouteDecision {
                degraded: Some(error.to_string()),
                ..fallback()
            }),
        }
    }

    /// Decide cómo integrar un nodo nuevo en el enjambre.
    ///
    /// A diferencia del enrutamiento, aquí el *fallback* es la cascada FSENNL de
    /// [`growth_decision`]: si JEV calla, se aplica la regla documentada en
    /// `docs/growth-protocol.md`, no una invención.
    ///
    /// # Errors
    ///
    /// Devuelve error si el plan no permite construir ninguna acción.
    pub async fn decide_growth(
        &self,
        state: &DecisionState,
        new_node: &NodeProfile,
    ) -> Result<GrowthAction, JevError> {
        let fallback = || {
            growth_decision(new_node, &state.plan)
                .map_err(|error| JevError::Malformed(error.to_string()))
        };

        if !self.is_enabled() {
            return fallback();
        }

        let options = ["replicate", "extend_depth", "add_expert"];
        let payload = serde_json::json!({
            "questions": {
                "route": {
                    "options": options,
                    "prompt": "¿cómo debe integrarse el nodo nuevo en el enjambre?",
                },
                "severity": {"options": ["low", "high"]},
                "needs_human": {"options": ["no", "yes"]},
            },
            "state": {
                "model_id": state.plan.model_id,
                "model_layers": state.plan.model_layers,
                "pipelines": state.plan.pipeline_count(),
                "requested_pipelines": state.plan.requested_pipelines,
                "down_nodes": state.down.iter().collect::<Vec<_>>(),
                "new_node": {
                    "node_id": new_node.node_id,
                    "vram_gb": new_node.vram_gb,
                    "ram_gb": new_node.ram_gb,
                    "npu_tops": new_node.npu_tops,
                    "latency_ms": new_node.latency_ms,
                    "has_telomerase": new_node.has_telomerase,
                    "local_models": new_node.local_models,
                    "extension_score": new_node
                        .extension_score(mesh_scheduler::ExtensionWeights::default())
                        .ok(),
                },
            }
        });
        let Ok(body) = serde_json::to_string(&payload) else {
            return fallback();
        };
        let Ok(response) = self.post_json(&body).await else {
            return fallback();
        };
        let Ok(decision) = parse_decision(&response) else {
            return fallback();
        };
        let reason = if decision.noul.is_empty() {
            format!(
                "JEV eligió `{}` con confianza {:.2}",
                decision.choice, decision.score
            )
        } else {
            format!(
                "JEV eligió `{}` con confianza {:.2}: {}",
                decision.choice, decision.score, decision.noul
            )
        };
        let reference = state.plan.pipelines.first();
        match decision.choice.as_str() {
            "replicate" => reference.map_or_else(fallback, |pipeline| {
                Ok(GrowthAction::Replicate {
                    pipeline_id: pipeline.pipeline_id.clone(),
                    layers: pipeline
                        .stages
                        .iter()
                        .map(|stage| stage.layers)
                        .collect::<Vec<LayerRange>>(),
                    reason,
                })
            }),
            "extend_depth" => reference.map_or_else(fallback, |pipeline| {
                Ok(GrowthAction::ExtendDepth {
                    pipeline_id: pipeline.pipeline_id.clone(),
                    new_layers: (state.plan.model_layers / 4).max(1),
                    reason,
                })
            }),
            "add_expert" => {
                let model_id = new_node
                    .local_models
                    .first()
                    .cloned()
                    .unwrap_or_else(|| state.plan.model_id.clone());
                Ok(GrowthAction::AddExpert {
                    expert_id: format!("{model_id}@{}", new_node.node_id),
                    model_id,
                    reason,
                })
            }
            _ => fallback(),
        }
    }
}

/// Router determinista: mínimo coste, desempate por identificador.
fn deterministic_route(state: &DecisionState, candidates: &[String]) -> RouteDecision {
    let mut ordered = candidates.to_vec();
    ordered.sort_by(|left, right| {
        state
            .pipeline_latency_ms(left)
            .total_cmp(&state.pipeline_latency_ms(right))
            .then_with(|| left.cmp(right))
    });
    let chosen = ordered.first().cloned().unwrap_or_default();
    let latency = state.pipeline_latency_ms(&chosen);
    RouteDecision {
        pipeline_id: chosen,
        source: DecisionSource::Fallback,
        score: 0.0,
        noul: format!("router determinista: menor latencia estimada ({latency:.2} ms)"),
        elapsed_ms: 0.0,
        degraded: None,
    }
}

/// Elige candidatas a partir del estado (todas las vivas del modelo).
#[must_use]
pub fn candidates_for(state: &DecisionState, model_id: &str) -> Vec<String> {
    let mut identifiers: Vec<String> = state
        .plan
        .pipelines
        .iter()
        .filter(|pipeline| pipeline.model_id == model_id)
        .filter(|pipeline| {
            pipeline
                .stages
                .iter()
                .all(|stage| !state.down.contains(&stage.node_id))
        })
        .map(|pipeline| pipeline.pipeline_id.clone())
        .collect();
    identifiers.sort();
    identifiers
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
    use mesh_scheduler::plan_swarm_named;

    fn nodes() -> Vec<NodeProfile> {
        vec![
            NodeProfile::new("gpu", 6.0, 32.0).with_latency_ms(2.0),
            NodeProfile::new("mini", 0.0, 16.0)
                .with_npu(8.0)
                .with_latency_ms(4.0),
            NodeProfile::new("laptop", 2.0, 16.0).with_latency_ms(8.0),
        ]
    }

    fn state() -> DecisionState {
        let plan = plan_swarm_named(&nodes(), 12, 2, "ncm-base").expect("plan");
        DecisionState::new(plan, nodes())
    }

    async fn mock_server(
        body: &'static str,
        delay: Duration,
    ) -> (String, tokio::task::JoinHandle<()>) {
        let listener = tokio::net::TcpListener::bind("127.0.0.1:0")
            .await
            .expect("bind");
        let address = listener.local_addr().expect("addr");
        let handle = tokio::spawn(async move {
            loop {
                let Ok((mut socket, _)) = listener.accept().await else {
                    return;
                };
                tokio::spawn(async move {
                    let mut buffer = vec![0_u8; 8192];
                    let _ = socket.read(&mut buffer).await;
                    if !delay.is_zero() {
                        tokio::time::sleep(delay).await;
                    }
                    let response = format!(
                        "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{}",
                        body.len(),
                        body
                    );
                    let _ = socket.write_all(response.as_bytes()).await;
                    let _ = socket.flush().await;
                });
            }
        });
        (format!("http://{address}/v1/systemone"), handle)
    }

    #[test]
    fn parses_a_decision() {
        let decision =
            parse_decision(r#"{"choice":"p#1","score":0.9,"noul":"menos carga"}"#).expect("parse");
        assert_eq!(decision.choice, "p#1");
        assert_eq!(decision.score, 0.9);
        assert_eq!(decision.noul, "menos carga");
    }

    #[test]
    fn rejects_malformed_decisions() {
        assert!(parse_decision(r#"{"score":0.5}"#).is_err());
        assert!(parse_decision(r#"{"choice":"","score":0.5}"#).is_err());
        assert!(parse_decision(r#"{"choice":"a","score":1.7}"#).is_err());
        assert!(parse_decision("no es json").is_err());
    }

    #[test]
    fn parses_endpoints() {
        let target = parse_endpoint("http://127.0.0.1:8710/v1/systemone").expect("endpoint");
        assert_eq!(target.host, "127.0.0.1");
        assert_eq!(target.port, 8710);
        assert_eq!(target.path, "/v1/systemone");

        let plain = parse_endpoint("http://localhost/decide").expect("endpoint");
        assert_eq!(plain.port, 80);
        assert_eq!(plain.path, "/decide");

        let root = parse_endpoint("http://localhost").expect("endpoint");
        assert_eq!(root.path, "/");
        assert_eq!(root.port, 80);
    }

    #[test]
    fn rejects_unsupported_endpoints() {
        assert!(matches!(
            parse_endpoint("https://jev.local/v1"),
            Err(JevError::InvalidEndpoint(_))
        ));
        assert!(matches!(
            parse_endpoint("http://host:notaport/x"),
            Err(JevError::InvalidEndpoint(_))
        ));
        assert!(matches!(
            parse_endpoint("http://"),
            Err(JevError::InvalidEndpoint(_))
        ));
    }

    #[test]
    fn parses_http_response_with_content_length() {
        let raw = b"HTTP/1.1 200 OK\r\nContent-Length: 5\r\n\r\nhelloEXTRA";
        let (status, body) = http_response_body(raw).expect("respuesta");
        assert_eq!(status, 200);
        assert_eq!(body, "hello");
    }

    #[test]
    fn parses_http_response_purely_by_eof() {
        let raw = b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n\r\n{}";
        let (status, body) = http_response_body(raw).expect("respuesta");
        assert_eq!(status, 200);
        assert_eq!(body, "{}");
    }

    #[tokio::test]
    async fn disabled_client_uses_the_deterministic_router() {
        let state = state();
        let candidates = candidates_for(&state, "ncm-base");
        assert_eq!(candidates.len(), 2);
        let decision = JevClient::disabled()
            .decide_route(&state, &candidates)
            .await
            .expect("decisión");
        assert!(decision.is_fallback());
        assert_eq!(decision.source, DecisionSource::Fallback);
        assert!(candidates.contains(&decision.pipeline_id));
        assert!(decision.degraded.is_some());
    }

    #[tokio::test]
    async fn jev_choice_is_honoured_when_valid() {
        let state = state();
        let candidates = candidates_for(&state, "ncm-base");
        let chosen = candidates[1].clone();
        let body: &'static str = Box::leak(
            format!(r#"{{"choice":"{chosen}","score":0.93,"noul":"balance de carga"}}"#)
                .into_boxed_str(),
        );
        let (endpoint, handle) = mock_server(body, Duration::ZERO).await;
        let client = JevClient::new(JevConfig::default().with_endpoint(endpoint));
        let decision = client
            .decide_route(&state, &candidates)
            .await
            .expect("decisión");
        handle.abort();
        assert_eq!(decision.source, DecisionSource::Jev);
        assert_eq!(decision.pipeline_id, chosen);
        assert_eq!(decision.score, 0.93);
        assert!(decision.degraded.is_none());
    }

    #[tokio::test]
    async fn an_unknown_choice_falls_back() {
        let state = state();
        let candidates = candidates_for(&state, "ncm-base");
        let (endpoint, handle) = mock_server(
            r#"{"choice":"pipeline-inexistente","score":0.5,"noul":""}"#,
            Duration::ZERO,
        )
        .await;
        let client = JevClient::new(JevConfig::default().with_endpoint(endpoint));
        let decision = client
            .decide_route(&state, &candidates)
            .await
            .expect("decisión");
        handle.abort();
        assert!(decision.is_fallback());
        assert!(candidates.contains(&decision.pipeline_id));
        assert!(
            decision
                .degraded
                .as_deref()
                .unwrap_or_default()
                .contains("no está entre las candidatas")
        );
    }

    #[tokio::test]
    async fn a_slow_jev_times_out_and_falls_back() {
        let state = state();
        let candidates = candidates_for(&state, "ncm-base");
        let (endpoint, handle) = mock_server(
            r#"{"choice":"tarde","score":0.9,"noul":""}"#,
            Duration::from_millis(400),
        )
        .await;
        let client = JevClient::new(
            JevConfig::default()
                .with_endpoint(endpoint)
                .with_timeout(Duration::from_millis(50)),
        );
        let started = Instant::now();
        let decision = client
            .decide_route(&state, &candidates)
            .await
            .expect("decisión");
        let elapsed = started.elapsed();
        handle.abort();
        assert!(
            decision.is_fallback(),
            "un timeout debe degradar, no fallar"
        );
        assert!(
            elapsed < Duration::from_millis(350),
            "el timeout no se respetó: {elapsed:?}"
        );
        assert!(
            decision
                .degraded
                .as_deref()
                .unwrap_or_default()
                .contains("no respondió"),
            "{:?}",
            decision.degraded
        );
    }

    #[tokio::test]
    async fn an_unreachable_endpoint_falls_back() {
        let state = state();
        let candidates = candidates_for(&state, "ncm-base");
        let client = JevClient::new(
            JevConfig::default()
                .with_endpoint("http://127.0.0.1:1/v1/systemone")
                .with_timeout(Duration::from_millis(200)),
        );
        let decision = client
            .decide_route(&state, &candidates)
            .await
            .expect("decisión");
        assert!(decision.is_fallback());
        assert!(decision.degraded.is_some());
    }

    #[tokio::test]
    async fn no_candidates_is_the_only_hard_error() {
        let state = state();
        let outcome = JevClient::disabled().decide_route(&state, &[]).await;
        assert!(matches!(outcome, Err(JevError::NoCandidates)));
    }

    #[test]
    fn dead_pipelines_are_excluded_from_candidates() {
        let state = state().with_down("gpu");
        let candidates = candidates_for(&state, "ncm-base");
        assert!(candidates.len() < 2);
        for candidate in &candidates {
            let pipeline = state.plan.pipeline(candidate).expect("pipeline");
            assert!(
                pipeline.stages.iter().all(|stage| stage.node_id != "gpu"),
                "{candidate} sigue usando un nodo caído"
            );
        }
    }

    #[test]
    fn dead_pipeline_has_infinite_cost() {
        let state = state().with_down("gpu");
        let pipeline = state
            .plan
            .pipelines
            .iter()
            .find(|pipeline| pipeline.stages.iter().any(|stage| stage.node_id == "gpu"));
        if let Some(pipeline) = pipeline {
            assert!(
                state
                    .pipeline_latency_ms(&pipeline.pipeline_id)
                    .is_infinite()
            );
        }
    }

    #[test]
    fn request_body_carries_the_contract() {
        let state = state();
        let candidates = candidates_for(&state, "ncm-base");
        let payload = build_request(&state, &candidates);
        let questions = payload.get("questions").expect("questions");
        assert!(questions.get("route").is_some());
        assert!(questions.get("severity").is_some());
        assert!(questions.get("needs_human").is_some());
        assert_eq!(
            questions["route"]["options"]
                .as_array()
                .expect("options")
                .len(),
            candidates.len()
        );
        assert_eq!(payload["state"]["alive_nodes"], 3);
    }

    #[tokio::test]
    async fn growth_decision_comes_from_jev_when_available() {
        let state = state();
        let newcomer = NodeProfile::new("seer", 16.0, 64.0)
            .with_npu(12.0)
            .with_telomerase(true)
            .with_local_model("ncm-vision");
        let (endpoint, handle) = mock_server(
            r#"{"choice":"add_expert","score":0.88,"noul":"aporta IA local"}"#,
            Duration::ZERO,
        )
        .await;
        let client = JevClient::new(JevConfig::default().with_endpoint(endpoint));
        let action = client
            .decide_growth(&state, &newcomer)
            .await
            .expect("decisión");
        handle.abort();
        match action {
            GrowthAction::AddExpert {
                expert_id,
                model_id,
                reason,
            } => {
                assert_eq!(model_id, "ncm-vision");
                assert_eq!(expert_id, "ncm-vision@seer");
                assert!(reason.contains("JEV"), "{reason}");
            }
            other => panic!("se esperaba AddExpert, llegó {other:?}"),
        }
    }

    #[tokio::test]
    async fn growth_decision_falls_back_to_the_fsennl_cascade() {
        let state = state();
        let newcomer = NodeProfile::new("old-tablet", 0.5, 2.0).with_latency_ms(30.0);
        let client = JevClient::disabled();
        let action = client
            .decide_growth(&state, &newcomer)
            .await
            .expect("decisión");
        let expected = growth_decision(&newcomer, &state.plan).expect("cascada");
        assert_eq!(action.kind(), expected.kind());
        assert_eq!(action.reason(), expected.reason());
    }

    #[tokio::test]
    async fn growth_with_an_invalid_choice_uses_the_cascade() {
        let state = state();
        let newcomer = NodeProfile::new("beast", 24.0, 128.0).with_npu(40.0);
        let (endpoint, handle) = mock_server(
            r#"{"choice":"hacer_cafe","score":0.4,"noul":""}"#,
            Duration::ZERO,
        )
        .await;
        let client = JevClient::new(JevConfig::default().with_endpoint(endpoint));
        let action = client
            .decide_growth(&state, &newcomer)
            .await
            .expect("decisión");
        handle.abort();
        let expected = growth_decision(&newcomer, &state.plan).expect("cascada");
        assert_eq!(action.kind(), expected.kind());
    }
}
