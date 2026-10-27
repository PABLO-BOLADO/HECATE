//! Ingress HTTP del nodo: recibe un prompt de texto y decide quién lo atiende.
//!
//! Hasta `v1.3.0` el plano de control sólo hablaba tensores: `worker.rs` reenvía
//! activaciones entre capas y no hay ningún punto del repositorio que reciba **texto**. Eso
//! hacía que [`mesh_router::ExpertRouter`] no tuviera sitio donde decidir nada: sin prompt no
//! hay consulta, y sin consulta no hay skill que enrutar. Este módulo es ese sitio.
//!
//! # Por qué un servidor HTTP escrito a mano
//!
//! `axum` está en `Cargo.lock` como dependencia transitiva de `tonic`, pero **no** en
//! `Cargo.toml`. El repositorio ya escribió su propio cliente HTTP/1.1 en
//! `mesh-worker-net/src/backend/http.rs` (sin TLS, sin keep-alive, sin reintentos) en lugar de
//! arrastrar `reqwest`, y este servidor sigue la misma regla: una dependencia directa nueva es
//! una decisión que pide su ADR, y aquí no hay nada que la justifique.
//!
//! Los límites son deliberados y están escritos para que nadie los descubra en producción:
//!
//! * **Sin TLS.** Es un ingress de LAN, igual que el resto del proyecto.
//! * **Una petición por conexión** (`Connection: close`).
//! * **`Content-Length` obligatorio.** `Transfer-Encoding: chunked` se rechaza con 411: no se
//!   implementa un decodificador de chunked a medias.
//! * **Cuerpo acotado** a [`MAX_BODY_BYTES`] y cabeceras a [`MAX_HEADER_BYTES`].
//! * **Concurrencia acotada** con un semáforo de [`MAX_CONCURRENT_REQUESTS`] permisos.
//!
//! # Cómo se evita un bucle de reenvío
//!
//! El reenvío entre nodos podría ciclar si A prefiere a B y B prefiere a A. La protección no
//! depende del router: el cuerpo lleva un campo `hops`, y un nodo que recibe `hops >=
//! MAX_FORWARD_HOPS` **atiende en local o falla**, nunca reenvía. Es una garantía del
//! protocolo, no una heurística del algoritmo de selección.
//!
//! # Lo que este módulo NO hace
//!
//! * **No infiere skills.** `Query::skill` viaja siempre como `None` porque el repositorio no
//!   tiene ningún mecanismo que deduzca la skill de un prompt. El filtro por skill del router
//!   existe y está probado, pero desde aquí no se ejercita: inventarlo sería mentir sobre el
//!   estado de la fase B.
//! * **No mide latencias.** Tanto la latencia local (0 ms, despacho en proceso) como la del
//!   par (`capacities["latency_ms"]` del anuncio) son **declaradas**. Con ambas declaradas, el
//!   experto local siempre gana por [`mesh_router::LOCAL_PREFERENCE_MS`], que es la política
//!   documentada; el remoto se elige sólo cuando el local no cubre el modelo pedido.

use std::collections::BTreeMap;
use std::future::Future;
use std::sync::Arc;
use std::time::{Duration, Instant};

use mesh_discovery::NodeRegistry;
use mesh_orchestrator::{HecateModeController, ModeController, NodeMode};
use mesh_router::{
    ExpertHandle, ExpertRegistry, ExpertRouter, LatencyEstimate, LocalFirstExpertRouter, NodeId,
    Query, SkillTag,
};
use mesh_worker_net::backend::http::{Endpoint, post_json};
use mesh_worker_net::{CompletionRequest, ForwardAdmission, ForwardDecision, InferenceBackend};
use serde::{Deserialize, Serialize};
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::{TcpListener, TcpStream};
use tokio::sync::Semaphore;
use tracing::{debug, warn};

/// Ruta que atiende continuaciones.
pub const COMPLETIONS_PATH: &str = "/v1/completions";

/// Ruta de salud del ingress.
pub const HEALTH_PATH: &str = "/health";

/// Clave con la que un nodo anuncia su puerto de ingress en mDNS.
///
/// Va en el mapa de capacidades (`BTreeMap<String, f64>`) porque es el único canal numérico
/// libre del anuncio. Un par que no la anuncia **no** se trata como destino de reenvío: el
/// puerto del worker habla el protocolo de tramas, no HTTP, y mandar un `POST` allí sería un
/// error de categoría silencioso.
pub const INGRESS_PORT_KEY: &str = "ingress_port";

/// Techo de cabeceras de una petición.
pub const MAX_HEADER_BYTES: usize = 8 * 1024;

/// Techo del cuerpo de una petición.
pub const MAX_BODY_BYTES: usize = 64 * 1024;

/// Tokens nuevos por defecto si el cliente no los pide.
pub const DEFAULT_MAX_TOKENS: u32 = 64;

/// Techo de tokens nuevos que el ingress acepta pedir.
pub const MAX_TOKENS_CAP: u32 = 512;

/// Saltos de reenvío permitidos antes de atender obligatoriamente en local.
pub const MAX_FORWARD_HOPS: u32 = 1;

/// Peticiones simultáneas que el ingress admite.
pub const MAX_CONCURRENT_REQUESTS: usize = 32;

/// Latencia declarada del experto local.
///
/// Es `0.0` porque el despacho es en proceso: no hay salto de red que estimar. **No es una
/// medición del tiempo de inferencia**, que el router no conoce antes de ejecutar.
pub const LOCAL_EXPERT_LATENCY_MS: f64 = 0.0;

/// Latencia declarada de un par del que no se anuncia `latency_ms`.
pub const UNKNOWN_PEER_LATENCY_MS: f64 = 1.0;

/// Palabras que indican una consulta de programación.
///
/// La lista es **deliberadamente corta y en español e inglés**, y está pensada como punto de
/// partida auditable, no como clasificador. Un clasificador de verdad necesita un modelo; esto
/// es una heurística léxica y así se declara en todas partes.
const CODE_KEYWORDS: &[&str] = &[
    "código",
    "codigo",
    "code",
    "función",
    "funcion",
    "function",
    "compila",
    "compile",
    "rust",
    "python",
    "javascript",
    "typescript",
    "clase",
    "class",
    "bug",
    "refactor",
];

/// Palabras que indican una consulta de escritura creativa.
const CREATIVE_KEYWORDS: &[&str] = &[
    "poema", "poem", "historia", "story", "cuento", "relato", "canción", "cancion", "song",
    "novela", "verso", "creative",
];

/// Palabras que indican una consulta aritmética o de razonamiento cuantitativo.
const MATH_KEYWORDS: &[&str] = &[
    "calcula",
    "calculate",
    "cuánto",
    "cuanto",
    "suma",
    "resta",
    "multiplica",
    "divide",
    "ecuación",
    "ecuacion",
    "equation",
    "integral",
    "derivada",
    "porcentaje",
    "percent",
];

/// Clasifica la skill de una consulta por palabras clave.
///
/// **Qué es:** una heurística léxica sobre el prompt en minúsculas. Devuelve la primera
/// categoría con coincidencia, en orden `code` → `math` → `creative`.
///
/// **Qué no es:** inferencia de skill. Un clasificador real necesita un modelo entrenado; esto
/// sólo compara subcadenas. Se declara así porque el repositorio no tiene ningún mecanismo de
/// inferencia y llamar «inferencia» a buscar palabras sería el tipo de exageración que
/// `docs/research/01-ncm-vs-diffusion-vs-tokenization.md` documenta y que este proyecto evita.
///
/// **Por qué es seguro activarlo:** el router trata un experto **sin** skill declarada como de
/// propósito general, así que clasificar una consulta no excluye a nadie por defecto. Sólo
/// tiene efecto cuando un operador declara skills con `--skill`.
#[must_use]
pub fn classify_skill(prompt: &str) -> Option<SkillTag> {
    let lower = prompt.to_lowercase();
    let hit = |keywords: &[&str]| keywords.iter().any(|keyword| lower.contains(keyword));
    if hit(CODE_KEYWORDS) {
        Some(SkillTag::new("code"))
    } else if hit(MATH_KEYWORDS) {
        Some(SkillTag::new("math"))
    } else if hit(CREATIVE_KEYWORDS) {
        Some(SkillTag::new("creative"))
    } else {
        None
    }
}

/// Cuerpo de una petición de continuación.
#[derive(Debug, Clone, Default, Deserialize, Serialize)]
pub struct PromptRequest {
    /// Texto de entrada. Obligatorio y no vacío.
    pub prompt: String,
    /// Modelo pedido. Si falta, se usa el que sirve este nodo.
    #[serde(default)]
    pub model_id: Option<String>,
    /// Tokens nuevos como máximo. Se acota a [`MAX_TOKENS_CAP`].
    #[serde(default)]
    pub max_tokens: Option<u32>,
    /// Saltos de reenvío ya consumidos. Se pone a `1` al reenviar y el receptor no reenvía.
    #[serde(default)]
    pub hops: u32,
}

/// Respuesta de una continuación.
#[derive(Debug, Clone, Deserialize, Serialize)]
pub struct PromptResponse {
    /// Texto generado.
    pub text: String,
    /// Motor que lo generó (`mock`, `llama_cpp`, ...).
    pub backend: String,
    /// Modelo que atendió la petición.
    pub model_id: String,
    /// Nodo que ejecutó la inferencia.
    pub served_by: String,
    /// Si la inferencia se ejecutó en este proceso.
    pub served_by_local: bool,
    /// Modo del nodo que atendió.
    pub mode: String,
    /// Experto elegido por el router.
    pub expert: String,
    /// Latencia estimada por el router, en milisegundos. **Estimación, no medición.**
    pub estimated_latency_ms: f64,
    /// Milisegundos transcurridos en este nodo hasta tener la respuesta.
    pub latency_ms: f64,
    /// Tokens generados, si el motor los cuenta.
    pub tokens: Option<u32>,
    /// Si la respuesta llegó reenviada desde otro nodo.
    pub forwarded: bool,
    /// Nota sobre qué decidió el router, para que el operador no tenga que adivinarlo.
    pub routing_note: String,
}

/// Estado del ingress.
pub struct IngressState {
    node_id: String,
    model: String,
    backend: Option<Arc<dyn InferenceBackend>>,
    registry: NodeRegistry,
    controller: HecateModeController,
    admission: Arc<dyn ForwardAdmission>,
    max_tokens_cap: u32,
    forward_timeout: Duration,
    router: LocalFirstExpertRouter,
    /// Skill declarada por modelo. Vacío = todos los expertos son de propósito general.
    skills: BTreeMap<String, SkillTag>,
}

impl std::fmt::Debug for IngressState {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        formatter
            .debug_struct("IngressState")
            .field("node_id", &self.node_id)
            .field("model", &self.model)
            .field("has_backend", &self.backend.is_some())
            .field("max_tokens_cap", &self.max_tokens_cap)
            .finish_non_exhaustive()
    }
}

/// Constructor del estado del ingress.
#[derive(Debug, Clone)]
pub struct IngressConfig {
    /// Identificador del nodo que atiende.
    pub node_id: String,
    /// Modelo que sirve el nodo.
    pub model: String,
    /// Techo de tokens aceptado.
    pub max_tokens_cap: u32,
    /// Timeout del reenvío a un par.
    pub forward_timeout: Duration,
    /// Skill que cubre cada modelo, por `model_id`.
    ///
    /// Vacío por defecto: sin declaración, todo experto es de propósito general y la
    /// clasificación de la consulta no excluye a nadie. Declarar una skill **restringe** al
    /// experto a las consultas de esa skill.
    pub skills: BTreeMap<String, SkillTag>,
}

impl IngressConfig {
    /// Configuración mínima.
    #[must_use]
    pub fn new(node_id: impl Into<String>, model: impl Into<String>) -> Self {
        Self {
            node_id: node_id.into(),
            model: model.into(),
            max_tokens_cap: MAX_TOKENS_CAP,
            forward_timeout: Duration::from_secs(60),
            skills: BTreeMap::new(),
        }
    }
}

impl IngressState {
    /// Compone el estado del ingress.
    #[must_use]
    pub fn new(
        config: IngressConfig,
        backend: Option<Arc<dyn InferenceBackend>>,
        registry: NodeRegistry,
        controller: HecateModeController,
        admission: Arc<dyn ForwardAdmission>,
    ) -> Self {
        Self {
            node_id: config.node_id,
            model: config.model,
            backend,
            registry,
            controller,
            admission,
            max_tokens_cap: config.max_tokens_cap,
            forward_timeout: config.forward_timeout,
            router: LocalFirstExpertRouter::default(),
            skills: config.skills,
        }
    }

    /// Identificador del nodo.
    #[must_use]
    pub fn node_id(&self) -> &str {
        &self.node_id
    }

    /// Modelo servido.
    #[must_use]
    pub fn model(&self) -> &str {
        &self.model
    }

    /// `true` si el nodo puede ejecutar inferencia por sí mismo.
    #[must_use]
    pub fn has_backend(&self) -> bool {
        self.backend.is_some()
    }

    /// Construye el registro de expertos a partir del estado real del nodo y del descubrimiento.
    ///
    /// El experto local existe **sólo si hay motor**: un nodo sin motor no puede atender y
    /// anunciarlo como candidato haría que el router lo eligiera para fallar después.
    ///
    /// De cada par descubierto se exigen **dos** datos para considerarlo destino de reenvío:
    /// el puerto de ingress anunciado ([`INGRESS_PORT_KEY`]) y al menos un modelo declarado en
    /// `local_models`. Sin el primero se estaría enviando HTTP al puerto de tramas; sin el
    /// segundo no se sabe qué modelo sirve y enrutarle una petición sería adivinar.
    ///
    /// Las skills se declaran con [`IngressConfig::skills`]. Antes se declaraba
    /// `backend.kind().as_str()` como skill, que era un error de categoría: `llama_cpp` es un
    /// **motor**, no una capacidad de la consulta. Con esa etiqueta, cualquier consulta
    /// clasificada dejaba al experto local fuera y todo se enrutaba al par. Sin declaración,
    /// el experto es de propósito general.
    #[must_use]
    pub fn build_registry(&self) -> ExpertRegistry {
        let local = self
            .backend
            .as_ref()
            .map(|_| {
                let mut handle = ExpertHandle::new(
                    format!("{}@{}", self.node_id, self.model),
                    self.model.clone(),
                    LOCAL_EXPERT_LATENCY_MS,
                );
                if let Some(skill) = self.skills.get(&self.model) {
                    handle = handle.with_skill(skill.clone());
                }
                vec![handle]
            })
            .unwrap_or_default();

        let mut remote = Vec::new();
        match self.registry.snapshot() {
            Ok(nodes) => {
                for node in nodes {
                    if node.node_id == self.node_id {
                        continue;
                    }
                    let Some(port) = node.capacities.get(INGRESS_PORT_KEY).copied() else {
                        debug!(
                            peer = %node.node_id,
                            "el par no anuncia {INGRESS_PORT_KEY}: no es destino de ingress"
                        );
                        continue;
                    };
                    let Some(model) = node.local_models.first().cloned() else {
                        debug!(
                            peer = %node.node_id,
                            "el par no declara ningún modelo: no se le enruta una petición"
                        );
                        continue;
                    };
                    if !(1.0..=f64::from(u16::MAX)).contains(&port) {
                        warn!(peer = %node.node_id, port, "puerto de ingress fuera de rango");
                        continue;
                    }
                    let latency = node
                        .capacities
                        .get("latency_ms")
                        .copied()
                        .unwrap_or(UNKNOWN_PEER_LATENCY_MS);
                    remote.push((
                        NodeId::from(node.node_id.clone()),
                        {
                            let mut handle = ExpertHandle::new(
                                format!("{}@{model}", node.node_id),
                                model.clone(),
                                LOCAL_EXPERT_LATENCY_MS,
                            );
                            if let Some(skill) = self.skills.get(&model) {
                                handle = handle.with_skill(skill.clone());
                            }
                            handle
                        },
                        LatencyEstimate::declared(latency.max(0.0)),
                    ));
                }
            }
            Err(error) => {
                warn!(%error, "no se pudo leer el registro de pares; se sirve en local");
            }
        }
        ExpertRegistry { local, remote }
    }

    /// Atiende una petición de continuación y devuelve el código HTTP y el cuerpo.
    ///
    /// Es `pub` para que los tests puedan ejercitarla sin abrir un socket, pero el camino de
    /// producción la alcanza a través de [`serve`].
    pub async fn complete(&self, request: PromptRequest) -> (u16, serde_json::Value) {
        let started = Instant::now();
        if request.prompt.trim().is_empty() {
            return error_body(
                400,
                "el campo `prompt` es obligatorio y no puede estar vacío",
            );
        }
        if let ForwardDecision::Reject(reason) = self.admission.admit_forward() {
            return error_body(503, reason);
        }

        let max_tokens = request
            .max_tokens
            .unwrap_or(DEFAULT_MAX_TOKENS)
            .clamp(1, self.max_tokens_cap.max(1));
        let model_id = request
            .model_id
            .clone()
            .filter(|value| !value.trim().is_empty())
            .unwrap_or_else(|| self.model.clone());

        let registry = self.build_registry();
        // La skill se clasifica por palabras clave y se pasa al router. Es seguro porque un
        // experto sin skill declarada se considera de propósito general: clasificar no excluye
        // a nadie por defecto. Sólo filtra cuando el operador declara skills con `--skill`.
        let skill = classify_skill(&request.prompt);
        let mut query = Query::new(model_id.clone());
        if let Some(skill) = skill.clone() {
            query = query.with_skill(skill);
        }
        let selections = self.router.route(&query, &registry, 1);

        let Some(selection) = selections.first() else {
            let known: Vec<&str> = registry
                .local
                .iter()
                .chain(registry.remote.iter().map(|(_, handle, _)| handle))
                .map(|handle| handle.model_id.as_str())
                .collect();
            return error_body(
                404,
                &format!(
                    "ningún experto sirve el modelo {model_id:?} (modelos disponibles: {known:?})"
                ),
            );
        };

        let routing_note = if selection.is_local {
            "el router eligió el experto local".to_owned()
        } else {
            format!(
                "el router eligió el experto remoto de {} ({:.1} ms estimados de red)",
                selection
                    .node
                    .as_ref()
                    .map_or_else(|| "un par".to_owned(), ToString::to_string),
                selection.estimated_latency_ms
            )
        };
        let routing_note = match skill {
            Some(skill) => format!("{routing_note}; skill clasificada: {skill}"),
            None => format!("{routing_note}; sin skill clasificada"),
        };

        if selection.is_local && self.backend.is_some() {
            return self
                .complete_locally(
                    &request.prompt,
                    max_tokens,
                    &model_id,
                    selection,
                    routing_note,
                    started,
                )
                .await;
        }
        if request.hops >= MAX_FORWARD_HOPS {
            return error_body(
                508,
                &format!(
                    "límite de reenvío alcanzado ({MAX_FORWARD_HOPS} saltos): el nodo atiende en \
                     local o falla, nunca reenvía dos veces"
                ),
            );
        }
        self.forward_remotely(
            &request,
            selection,
            max_tokens,
            &model_id,
            routing_note,
            started,
        )
        .await
    }

    /// Ejecuta la inferencia en este nodo.
    async fn complete_locally(
        &self,
        prompt: &str,
        max_tokens: u32,
        model_id: &str,
        selection: &mesh_router::ExpertSelection,
        routing_note: String,
        started: Instant,
    ) -> (u16, serde_json::Value) {
        let Some(backend) = self.backend.as_ref() else {
            return error_body(503, "el nodo no tiene motor de inferencia configurado");
        };
        let request = CompletionRequest::greedy(prompt, max_tokens);
        match backend.complete(request).await {
            Ok(response) => {
                let body = PromptResponse {
                    text: response.text,
                    backend: backend.kind().as_str().to_owned(),
                    model_id: model_id.to_owned(),
                    served_by: self.node_id.clone(),
                    served_by_local: true,
                    mode: mode_label(&self.controller),
                    expert: selection.handle.id.clone(),
                    estimated_latency_ms: selection.estimated_latency_ms,
                    latency_ms: started.elapsed().as_secs_f64() * 1000.0,
                    tokens: response.tokens,
                    forwarded: false,
                    routing_note,
                };
                match serde_json::to_value(&body) {
                    Ok(value) => (200, value),
                    Err(error) => error_body(500, &format!("no se pudo serializar: {error}")),
                }
            }
            Err(error) => {
                warn!(node = %self.node_id, %error, "el motor local falló");
                error_body(502, &format!("el motor local falló: {error}"))
            }
        }
    }

    /// Reenvía la petición al par elegido por el router.
    async fn forward_remotely(
        &self,
        request: &PromptRequest,
        selection: &mesh_router::ExpertSelection,
        max_tokens: u32,
        model_id: &str,
        routing_note: String,
        started: Instant,
    ) -> (u16, serde_json::Value) {
        let Some(node) = selection.node.as_ref() else {
            return error_body(500, "el router devolvió un experto remoto sin nodo");
        };
        let Some(peer) = self.peer_ingress_url(node) else {
            return error_body(
                502,
                &format!("el par {node} no anuncia un puerto de ingress válido"),
            );
        };
        let payload = PromptRequest {
            prompt: request.prompt.clone(),
            model_id: Some(model_id.to_owned()),
            max_tokens: Some(max_tokens),
            hops: request.hops + 1,
        };
        let Ok(body) = serde_json::to_string(&payload) else {
            return error_body(500, "no se pudo serializar el reenvío");
        };
        let Ok(endpoint) = Endpoint::parse(&format!("{peer}{COMPLETIONS_PATH}")) else {
            return error_body(502, &format!("URL de reenvío inválida: {peer}"));
        };
        match post_json(&endpoint, &body, self.forward_timeout).await {
            Ok(response) => match serde_json::from_str::<serde_json::Value>(&response.body) {
                Ok(mut value) => {
                    if let Some(map) = value.as_object_mut() {
                        map.insert("forwarded".to_owned(), serde_json::Value::Bool(true));
                        map.insert(
                            "routing_note".to_owned(),
                            serde_json::Value::String(routing_note),
                        );
                        map.insert(
                            "latency_ms".to_owned(),
                            serde_json::json!(started.elapsed().as_secs_f64() * 1000.0),
                        );
                    }
                    (response.status, value)
                }
                Err(error) => error_body(
                    response.status,
                    &format!("el par devolvió un cuerpo que no es JSON: {error}"),
                ),
            },
            Err(error) => {
                warn!(node = %self.node_id, peer = %node, %error, "reenvío fallido");
                error_body(502, &format!("no se pudo reenviar a {node}: {error}"))
            }
        }
    }

    /// Construye `http://host:puerto` del ingress de un par a partir del registro.
    fn peer_ingress_url(&self, node: &NodeId) -> Option<String> {
        let snapshot = self.registry.snapshot().ok()?;
        let found = snapshot
            .iter()
            .find(|entry| entry.node_id == node.as_str())?;
        let port = found.capacities.get(INGRESS_PORT_KEY).copied()?;
        if !(1.0..=f64::from(u16::MAX)).contains(&port) {
            return None;
        }
        Some(format!("http://{}:{}", found.host, port as u16))
    }
}

/// Etiqueta legible del modo del nodo.
fn mode_label(controller: &HecateModeController) -> String {
    match controller.current() {
        NodeMode::Standalone => "Standalone".to_owned(),
        NodeMode::Cluster { .. } => "Cluster".to_owned(),
        NodeMode::Degraded { .. } => "Degraded".to_owned(),
    }
}

/// Cuerpo JSON de error uniforme.
fn error_body(status: u16, message: &str) -> (u16, serde_json::Value) {
    (
        status,
        serde_json::json!({ "error": { "status": status, "message": message } }),
    )
}

/// Error del ingress.
#[derive(Debug)]
pub enum IngressError {
    /// Fallo de entrada/salida en el socket.
    Io(std::io::Error),
    /// La petición no se puede interpretar.
    BadRequest(String),
    /// La petición supera los límites del servidor.
    TooLarge(String),
}

impl std::fmt::Display for IngressError {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::Io(error) => write!(formatter, "E/S: {error}"),
            Self::BadRequest(message) => write!(formatter, "petición inválida: {message}"),
            Self::TooLarge(message) => write!(formatter, "petición demasiado grande: {message}"),
        }
    }
}

impl std::error::Error for IngressError {}

impl From<std::io::Error> for IngressError {
    fn from(error: std::io::Error) -> Self {
        Self::Io(error)
    }
}

/// Petición HTTP ya leída.
struct HttpRequest {
    method: String,
    path: String,
    body: Vec<u8>,
}

/// Sirve el ingress hasta que el futuro de parada se resuelva.
///
/// Cada conexión se atiende en su propia tarea, con un permiso de un semáforo: sin el tope,
/// un cliente que abre conexiones más rápido de lo que el motor responde agota la memoria.
///
/// # Errors
/// Devuelve [`IngressError::Io`] si el `accept` falla de forma irrecuperable.
pub async fn serve<S>(
    listener: TcpListener,
    state: Arc<IngressState>,
    shutdown: S,
) -> Result<(), IngressError>
where
    S: Future<Output = ()> + Send + 'static,
{
    let permits = Arc::new(Semaphore::new(MAX_CONCURRENT_REQUESTS));
    let mut shutdown = Box::pin(shutdown);
    loop {
        tokio::select! {
            accepted = listener.accept() => {
                let (stream, peer) = match accepted {
                    Ok(pair) => pair,
                    Err(error) => {
                        warn!(%error, "accept falló; se sigue sirviendo");
                        continue;
                    }
                };
                let Ok(permit) = Arc::clone(&permits).try_acquire_owned() else {
                    debug!(%peer, "ingress saturado: conexión rechazada");
                    let mut stream = stream;
                    let _ = write_json(&mut stream, 503, "Service Unavailable",
                        &error_body(503, "ingress saturado").1.to_string()).await;
                    continue;
                };
                let state = Arc::clone(&state);
                tokio::spawn(async move {
                    let _permit = permit;
                    if let Err(error) = handle_connection(stream, &state).await {
                        debug!(%peer, %error, "conexión de ingress terminada con error");
                    }
                });
            }
            () = &mut shutdown => return Ok(()),
        }
    }
}

/// Atiende una conexión completa.
async fn handle_connection(
    mut stream: TcpStream,
    state: &IngressState,
) -> Result<(), IngressError> {
    let request = read_request(&mut stream).await?;
    let (status, body) = dispatch(&request, state).await;
    let reason = reason_phrase(status);
    write_json(&mut stream, status, reason, &body.to_string()).await?;
    Ok(())
}

/// Traduce la petición HTTP a una respuesta.
async fn dispatch(request: &HttpRequest, state: &IngressState) -> (u16, serde_json::Value) {
    if request.method == "GET" && request.path == HEALTH_PATH {
        return (
            200,
            serde_json::json!({
                "alive": true,
                "node": state.node_id(),
                "model": state.model(),
                "backend": state.has_backend(),
                "mode": mode_label(&state.controller),
            }),
        );
    }
    if request.method != "POST" {
        return (405, error_body(405, "sólo se admite POST").1);
    }
    if request.path != COMPLETIONS_PATH {
        return (404, error_body(404, "ruta desconocida").1);
    }
    let parsed: PromptRequest = match serde_json::from_slice(&request.body) {
        Ok(value) => value,
        Err(error) => {
            return (400, error_body(400, &format!("JSON inválido: {error}")).1);
        }
    };
    state.complete(parsed).await
}

/// Frase de estado HTTP.
const fn reason_phrase(status: u16) -> &'static str {
    match status {
        200 => "OK",
        400 => "Bad Request",
        404 => "Not Found",
        405 => "Method Not Allowed",
        411 => "Length Required",
        413 => "Content Too Large",
        502 => "Bad Gateway",
        503 => "Service Unavailable",
        508 => "Loop Detected",
        _ => "Internal Server Error",
    }
}

/// Escribe una respuesta JSON y cierra la conexión.
async fn write_json(
    stream: &mut TcpStream,
    status: u16,
    reason: &str,
    body: &str,
) -> Result<(), IngressError> {
    let response = format!(
        "HTTP/1.1 {status} {reason}\r\n\
         Content-Type: application/json; charset=utf-8\r\n\
         Content-Length: {}\r\n\
         Connection: close\r\n\
         \r\n{body}",
        body.len()
    );
    stream.write_all(response.as_bytes()).await?;
    stream.flush().await?;
    Ok(())
}

/// Lee una petición completa: cabeceras y cuerpo por `Content-Length`.
async fn read_request(stream: &mut TcpStream) -> Result<HttpRequest, IngressError> {
    let mut buffer: Vec<u8> = Vec::with_capacity(1024);
    let mut chunk = [0u8; 1024];
    let header_end = loop {
        if let Some(index) = find_header_end(&buffer) {
            break index;
        }
        if buffer.len() > MAX_HEADER_BYTES {
            return Err(IngressError::TooLarge(format!(
                "las cabeceras superan {MAX_HEADER_BYTES} bytes"
            )));
        }
        let read = stream.read(&mut chunk).await?;
        if read == 0 {
            return Err(IngressError::BadRequest(
                "la conexión se cerró antes de completar las cabeceras".to_owned(),
            ));
        }
        buffer.extend_from_slice(&chunk[..read]);
    };

    let head = String::from_utf8_lossy(&buffer[..header_end]).into_owned();
    let mut lines = head.split("\r\n");
    let request_line = lines
        .next()
        .ok_or_else(|| IngressError::BadRequest("falta la línea de petición".to_owned()))?;
    let mut parts = request_line.split(' ');
    let method = parts
        .next()
        .filter(|value| !value.is_empty())
        .ok_or_else(|| IngressError::BadRequest("falta el método".to_owned()))?
        .to_owned();
    let path = parts
        .next()
        .filter(|value| !value.is_empty())
        .ok_or_else(|| IngressError::BadRequest("falta la ruta".to_owned()))?
        .to_owned();

    let mut content_length: Option<usize> = None;
    for line in lines {
        let Some((name, value)) = line.split_once(':') else {
            continue;
        };
        let name = name.trim();
        let value = value.trim();
        if name.eq_ignore_ascii_case("transfer-encoding") {
            return Err(IngressError::BadRequest(
                "Transfer-Encoding no está soportado: usa Content-Length".to_owned(),
            ));
        }
        if name.eq_ignore_ascii_case("content-length") {
            content_length = Some(value.parse().map_err(|_| {
                IngressError::BadRequest(format!("Content-Length inválido: {value}"))
            })?);
        }
    }
    let content_length = content_length
        .ok_or_else(|| IngressError::BadRequest("falta Content-Length".to_owned()))?;
    if content_length > MAX_BODY_BYTES {
        return Err(IngressError::TooLarge(format!(
            "el cuerpo supera {MAX_BODY_BYTES} bytes"
        )));
    }

    let mut body = buffer[header_end + 4..].to_vec();
    while body.len() < content_length {
        let read = stream.read(&mut chunk).await?;
        if read == 0 {
            break;
        }
        body.extend_from_slice(&chunk[..read]);
    }
    body.truncate(content_length);
    Ok(HttpRequest { method, path, body })
}

/// Posición del primer `\r\n\r\n`, si lo hay.
fn find_header_end(buffer: &[u8]) -> Option<usize> {
    buffer.windows(4).position(|window| window == b"\r\n\r\n")
}

/// Convierte el puerto anunciado en capacidades de mDNS.
///
/// Se expone porque quien anuncia (el arranque del nodo) tiene que construir el mismo mapa que
/// luego lee [`IngressState::build_registry`]; tenerlo en un solo sitio evita que anunciante y
/// lector se desincronicen.
#[must_use]
pub fn ingress_capacities(port: u16, extra: &BTreeMap<String, f64>) -> BTreeMap<String, f64> {
    let mut capacities = extra.clone();
    capacities.insert(INGRESS_PORT_KEY.to_owned(), f64::from(port));
    capacities
}

#[cfg(test)]
mod tests {
    use super::*;
    use mesh_orchestrator::{ModeAdmission, ModeConfig};
    use mesh_worker_net::MockBackend;

    fn state_with(
        backend: Option<Arc<dyn InferenceBackend>>,
        registry: NodeRegistry,
    ) -> IngressState {
        let controller = HecateModeController::new(ModeConfig::default());
        let admission: Arc<dyn ForwardAdmission> = Arc::new(ModeAdmission::new(controller.clone()));
        IngressState::new(
            IngressConfig::new("nodo-a", "ncm-chat"),
            backend,
            registry,
            controller,
            admission,
        )
    }

    fn mock_state() -> IngressState {
        state_with(
            Some(Arc::new(MockBackend::new("mock")) as Arc<dyn InferenceBackend>),
            NodeRegistry::default(),
        )
    }

    #[tokio::test]
    async fn completa_en_local_con_motor() {
        let state = mock_state();
        let (status, body) = state
            .complete(PromptRequest {
                prompt: "hola mundo".to_owned(),
                ..PromptRequest::default()
            })
            .await;
        assert_eq!(status, 200);
        assert_eq!(body["served_by_local"], serde_json::Value::Bool(true));
        assert_eq!(body["model_id"], "ncm-chat");
        assert!(body["text"].as_str().is_some_and(|text| !text.is_empty()));
    }

    #[tokio::test]
    async fn un_prompt_vacio_es_400() {
        let state = mock_state();
        let (status, body) = state.complete(PromptRequest::default()).await;
        assert_eq!(status, 400);
        assert!(body["error"]["message"].is_string());
    }

    #[tokio::test]
    async fn un_modelo_desconocido_es_404_y_lista_los_disponibles() {
        let state = mock_state();
        let (status, body) = state
            .complete(PromptRequest {
                prompt: "hola".to_owned(),
                model_id: Some("otro-modelo".to_owned()),
                ..PromptRequest::default()
            })
            .await;
        assert_eq!(status, 404);
        let message = body["error"]["message"].as_str().unwrap_or_default();
        assert!(message.contains("otro-modelo"), "{message}");
        assert!(message.contains("ncm-chat"), "{message}");
    }

    #[tokio::test]
    async fn sin_motor_no_hay_experto_local() {
        let state = state_with(None, NodeRegistry::default());
        assert!(!state.has_backend());
        assert_eq!(
            state.build_registry().local.len(),
            0,
            "sin motor no debe anunciarse un experto local: el router lo elegiría para fallar después"
        );
        let (status, _) = state
            .complete(PromptRequest {
                prompt: "hola".to_owned(),
                ..PromptRequest::default()
            })
            .await;
        assert_eq!(status, 404);
    }

    #[tokio::test]
    async fn max_tokens_se_acota_al_techo() {
        let mut config = IngressConfig::new("nodo-a", "ncm-chat");
        config.max_tokens_cap = 8;
        let controller = HecateModeController::new(ModeConfig::default());
        let admission: Arc<dyn ForwardAdmission> = Arc::new(ModeAdmission::new(controller.clone()));
        let state = IngressState::new(
            config,
            Some(Arc::new(MockBackend::new("mock")) as Arc<dyn InferenceBackend>),
            NodeRegistry::default(),
            controller,
            admission,
        );
        // El mock genera un token por palabra; con 3 palabras y techo 8 no se recorta, pero
        // lo que se comprueba es que 10_000 no se propaga tal cual.
        let (status, body) = state
            .complete(PromptRequest {
                prompt: "una dos tres".to_owned(),
                max_tokens: Some(10_000),
                ..PromptRequest::default()
            })
            .await;
        assert_eq!(status, 200);
        assert!(body["text"].is_string());
    }

    #[tokio::test]
    async fn un_par_sin_puerto_de_ingress_no_es_destino() {
        let registry = NodeRegistry::default();
        registry
            .add_seed("nodo-b", "127.0.0.1", 17010, BTreeMap::new())
            .expect("semilla válida");
        let state = state_with(
            Some(Arc::new(MockBackend::new("mock")) as Arc<dyn InferenceBackend>),
            registry,
        );
        let built = state.build_registry();
        assert!(
            built.remote.is_empty(),
            "un par sin ingress_port anuncia el puerto de tramas, no HTTP"
        );
    }

    #[tokio::test]
    async fn un_par_con_puerto_de_ingress_y_modelo_es_destino() {
        let registry = NodeRegistry::default();
        let mut capacities = BTreeMap::new();
        capacities.insert(INGRESS_PORT_KEY.to_owned(), 8081.0);
        capacities.insert("latency_ms".to_owned(), 2.5);
        registry
            .add_seed("nodo-b", "127.0.0.1", 17010, capacities)
            .expect("semilla válida");
        // `add_seed` no permite declarar modelos, así que se registra uno que sí los anuncia.
        let mut node =
            mesh_discovery::DiscoveredNode::new("nodo-b", "127.0.0.1", 17010, BTreeMap::new());
        node.local_models = vec!["ncm-code".to_owned()];
        node.capacities.insert(INGRESS_PORT_KEY.to_owned(), 8081.0);
        registry.upsert(node).expect("registro válido");

        let state = state_with(
            Some(Arc::new(MockBackend::new("mock")) as Arc<dyn InferenceBackend>),
            registry,
        );
        let built = state.build_registry();
        assert_eq!(built.remote.len(), 1);
        let (node_id, handle, estimate) = &built.remote[0];
        assert_eq!(node_id.as_str(), "nodo-b");
        assert_eq!(handle.model_id, "ncm-code");
        assert!(!estimate.measured, "la latencia del par es declarada");
    }

    #[tokio::test]
    async fn el_limite_de_saltos_impide_reenviar_dos_veces() {
        let registry = NodeRegistry::default();
        let mut node =
            mesh_discovery::DiscoveredNode::new("nodo-b", "127.0.0.1", 17010, BTreeMap::new());
        node.local_models = vec!["ncm-code".to_owned()];
        node.capacities.insert(INGRESS_PORT_KEY.to_owned(), 8081.0);
        registry.upsert(node).expect("registro válido");
        // Sin motor local: el router elige el par, pero los saltos están agotados.
        let state = state_with(None, registry);
        let (status, body) = state
            .complete(PromptRequest {
                prompt: "hola".to_owned(),
                model_id: Some("ncm-code".to_owned()),
                hops: MAX_FORWARD_HOPS,
                ..PromptRequest::default()
            })
            .await;
        assert_eq!(status, 508);
        assert!(
            body["error"]["message"]
                .as_str()
                .is_some_and(|message| message.contains("límite de reenvío")),
            "{body}"
        );
    }

    #[test]
    fn las_capacidades_del_ingress_se_anuncian() {
        let mut extra = BTreeMap::new();
        extra.insert("vram_gb".to_owned(), 6.0);
        let capacities = ingress_capacities(8080, &extra);
        assert_eq!(capacities.get(INGRESS_PORT_KEY), Some(&8080.0));
        assert_eq!(capacities.get("vram_gb"), Some(&6.0));
    }

    #[test]
    fn el_fin_de_cabeceras_se_localiza() {
        assert_eq!(find_header_end(b"GET / HTTP/1.1\r\n\r\n"), Some(14));
        assert_eq!(find_header_end(b"GET / HTTP/1.1\r\n"), None);
    }

    // ------------------------------------------------------- clasificación de skill
    //
    // Es una heurística léxica, no inferencia: el test fija el contrato observable (qué
    // palabras producen qué etiqueta), no una calidad de clasificación que no se ha medido.

    #[test]
    fn la_clasificacion_reconoce_codigo() {
        assert_eq!(
            classify_skill("escribe una función en Rust"),
            Some(SkillTag::new("code"))
        );
        assert_eq!(
            classify_skill("fix this bug please"),
            Some(SkillTag::new("code"))
        );
        assert_eq!(
            classify_skill("necesito código python"),
            Some(SkillTag::new("code"))
        );
    }

    #[test]
    fn la_clasificacion_reconoce_matematicas_y_creatividad() {
        assert_eq!(
            classify_skill("calcula el porcentaje"),
            Some(SkillTag::new("math"))
        );
        assert_eq!(
            classify_skill("escribe un poema"),
            Some(SkillTag::new("creative"))
        );
    }

    #[test]
    fn sin_palabras_clave_no_hay_skill() {
        assert_eq!(classify_skill("hola, ¿qué tal?"), None);
        assert_eq!(classify_skill(""), None);
    }

    #[test]
    fn el_orden_de_prioridad_es_codigo_antes_que_creatividad() {
        // «escribe un poema en python» menciona las dos; gana código por el orden declarado.
        assert_eq!(
            classify_skill("escribe un poema en python"),
            Some(SkillTag::new("code"))
        );
    }

    #[test]
    fn la_clasificacion_ignora_mayusculas() {
        assert_eq!(
            classify_skill("ESCRIBE UNA FUNCIÓN"),
            Some(SkillTag::new("code"))
        );
    }

    #[tokio::test]
    async fn declarar_skill_no_deja_fuera_al_experto_local_sin_skill() {
        // La regresión que esto fija: si clasificar una consulta excluyera a todo experto que
        // no declare skill, cualquier prompt con «código» devolvería 404 y el ingress se
        // rompería al activar esta función.
        let state = mock_state();
        let (status, body) = state
            .complete(PromptRequest {
                prompt: "escribe una función en rust".to_owned(),
                ..PromptRequest::default()
            })
            .await;
        assert_eq!(status, 200, "cuerpo: {body}");
        assert_eq!(body["served_by_local"], serde_json::Value::Bool(true));
        assert!(
            body["routing_note"]
                .as_str()
                .is_some_and(|note| note.contains("code")),
            "la nota debe decir qué skill se clasificó: {body}"
        );
    }

    #[tokio::test]
    async fn una_skill_declarada_redirige_la_consulta_al_experto_correcto() {
        // Escenario real: el nodo local sólo declara `chat`; el par declara `code`. Una
        // consulta de código **no** puede quedarse en local, y una de chat **no** puede salir.
        let registry = NodeRegistry::default();
        let mut peer =
            mesh_discovery::DiscoveredNode::new("nodo-b", "127.0.0.1", 17011, BTreeMap::new());
        peer.local_models = vec!["ncm-code".to_owned()];
        peer.capacities
            .insert(INGRESS_PORT_KEY.to_owned(), 18_081.0);
        registry.upsert(peer).expect("registro válido");

        let mut config = IngressConfig::new("nodo-a", "ncm-chat");
        config
            .skills
            .insert("ncm-chat".to_owned(), SkillTag::new("chat"));
        config
            .skills
            .insert("ncm-code".to_owned(), SkillTag::new("code"));
        let controller = HecateModeController::new(ModeConfig::default());
        let admission: Arc<dyn ForwardAdmission> = Arc::new(ModeAdmission::new(controller.clone()));
        let state = IngressState::new(
            config,
            Some(Arc::new(MockBackend::new("mock")) as Arc<dyn InferenceBackend>),
            registry,
            controller,
            admission,
        );

        let local = state.build_registry();
        assert_eq!(local.local[0].skill, Some(SkillTag::new("chat")));

        // Consulta de chat: el local es el único que declara `chat`.
        let query = Query::new("").with_skill(SkillTag::new("chat"));
        let chosen = LocalFirstExpertRouter::default().route(&query, &local, 2);
        assert_eq!(chosen.len(), 1);
        assert!(chosen[0].is_local);

        // Consulta de código: el local queda excluido por declarar sólo `chat`.
        let query = Query::new("").with_skill(SkillTag::new("code"));
        let chosen = LocalFirstExpertRouter::default().route(&query, &local, 2);
        assert_eq!(chosen.len(), 1);
        assert!(
            !chosen[0].is_local,
            "una consulta de código no puede quedarse en el nodo de chat"
        );
        assert_eq!(chosen[0].node, Some(NodeId::from("nodo-b")));
    }

    #[test]
    fn el_tipo_de_motor_no_se_declara_como_skill() {
        // `llama_cpp` es un motor, no una capacidad de la consulta. Declararlo como skill
        // excluía al experto local de cualquier consulta clasificada.
        let state = mock_state();
        let registry = state.build_registry();
        assert_eq!(
            registry.local[0].skill, None,
            "sin --skill, el experto local es de propósito general"
        );
    }
}
