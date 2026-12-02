//! Federación de motores de inferencia: un trait, varios motores, ninguna reescritura.
//!
//! # El problema
//!
//! HECATE no ejecuta tensores en Rust: pide capas al plano de datos. Pero «el plano de datos»
//! no es uno: `llama.cpp` corre bien en un portátil sin GPU, `vLLM` aprovecha el *batching*
//! continuo de una tarjeta grande, y `MLC-LLM` compila para NPU y móvil. Escribir un
//! planificador que asuma uno de los tres es escribir un planificador que sirve a un tercio
//! del hardware.
//!
//! # La decisión
//!
//! [`InferenceBackend`] es la única frontera. Cada motor la implementa con su propio protocolo
//! —`/completion` en `llama.cpp`, `/v1/completions` en `vLLM`— y el plano de control elige
//! **por nodo**, no por clúster. Lo que **no** se hace es reescribir un motor: se le habla.
//!
//! ```text
//!   mesh_orchestrator::backend_selector
//!              │  elige por perfil de nodo
//!              ▼
//!      Box<dyn InferenceBackend>
//!        ├── LlamaCpp  POST /completion
//!        ├── Vllm      POST /v1/completions
//!        ├── Mlc       POST /v1/chat/completions
//!        └── Mock      en memoria, determinista
//! ```
//!
//! # Qué está probado y qué no
//!
//! Los tres adaptadores se prueban contra un servidor HTTP en proceso que responde lo que
//! respondería cada motor: lo que se verifica es **el contrato de cableado** —ruta, cuerpo,
//! lectura de la respuesta, traducción de errores—, no la calidad del motor. Que `vLLM`
//! genere buenos tokens no lo puede demostrar este repositorio; que la petición llegue con la
//! forma correcta, sí.

pub mod http;
pub mod llama_cpp;
pub mod mlc;
pub mod mock;
pub mod openai;
pub mod pytorch;
pub mod vllm;

use std::time::Duration;

use serde::{Deserialize, Serialize};

pub use http::Endpoint;
pub use llama_cpp::LlamaCpp;
pub use mlc::Mlc;
pub use mock::MockBackend;
pub use vllm::Vllm;

/// Motor que puede ejecutar la inferencia de un nodo.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum BackendKind {
    /// `llama.cpp`, vía su servidor HTTP (`/completion`).
    LlamaCpp,
    /// `vLLM`, vía su API compatible con OpenAI (`/v1/completions`).
    Vllm,
    /// `MLC-LLM`, vía su API compatible con OpenAI (`/v1/chat/completions`).
    Mlc,
    /// The `py_torch` sidecar of the data plane: any model that has a handler
    /// (`/v1/handle`). See [`pytorch`].
    PyTorch,
    /// A remote engine that speaks the chat dialect of the OpenAI API over HTTPS, with a key.
    ///
    /// It is how a model that does not run on any machine of the tissue becomes a cell of it.
    Remote,
    /// Motor en memoria para tests y para el modo sin motor real.
    Mock,
}

impl BackendKind {
    /// Nombre estable para JSON y logs.
    #[must_use]
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::LlamaCpp => "llama_cpp",
            Self::Vllm => "vllm",
            Self::Mlc => "mlc",
            Self::PyTorch => "py_torch",
            Self::Remote => "remote",
            Self::Mock => "mock",
        }
    }

    /// `true` si el motor es un proceso externo que hay que tener instalado.
    #[must_use]
    pub const fn needs_external_engine(self) -> bool {
        !matches!(self, Self::Mock)
    }
}

/// Petición de continuación, independiente del motor.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct CompletionRequest {
    /// Texto de entrada.
    pub prompt: String,
    /// Mensaje de sistema con el que se le pide al modelo **que responda** (R149).
    ///
    /// `None` deja la petición en el camino antiguo: se manda el `prompt` a `/completion`, que es
    /// un endpoint de **continuación de texto**, y el modelo sigue escribiendo lo que parezca. Eso
    /// es lo que hacía el producto hasta la ronda 92 y por eso el modelo llenaba el tope de tokens
    /// sin contestar a nada.
    ///
    /// `Some` cambia el dialecto: el cuerpo se construye como una **plantilla de chat** con un
    /// mensaje de sistema y otro de usuario. La diferencia no es cosmética — está medida: la misma
    /// tarea, con el mismo modelo, devolvía una continuación en bucle por el primer camino y la
    /// respuesta correcta en 6 tokens por el segundo.
    ///
    /// Que sea opcional es lo que permite el A/B de R3 con **el mismo binario**: la bandera decide,
    /// no la compilación.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub system: Option<String>,
    /// Tokens nuevos que se piden como máximo.
    pub max_tokens: u32,
    /// Temperatura de muestreo; `0.0` = greedy.
    pub temperature: f64,
    /// Semilla, si el motor la admite.
    pub seed: Option<u64>,
    /// Images the question is about, each as a URL the engine can read: a `data:` URL with the
    /// image inside, or an address. Empty for a question that is only text.
    ///
    /// A request with images always goes by the chat template: the continuation endpoint takes
    /// text and nothing else.
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub images: Vec<String>,
    /// Texts at which the engine stops writing, when the caller gave any (`stop` of the chat
    /// door). Empty: the engine stops where its model ends its turn, or at the ceiling of
    /// tokens. Without it a caller that wanted one line had to pay for everything the model
    /// went on to write.
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub stop: Vec<String>,
    /// The caller said nobody will read how sure the engine was of what it wrote, and the
    /// engine is not asked for the probability of each token.
    ///
    /// Asking for them is not free: measured on one model with a vocabulary of 262 000 tokens,
    /// an engine wrote 18.3 tokens a second without them and 16.3 with them (report 23.89).
    /// `false`, the default, is what every request was before the field existed: the
    /// probabilities are asked for and [`CompletionResponse::confianza`] is filled. An engine
    /// that has no such thing to skip ignores the field.
    #[serde(default, skip_serializing_if = "std::ops::Not::not")]
    pub without_confidence: bool,
}

/// What a model answered once the thinking it wrote into its own answer is taken out.
///
/// # Why it exists
///
/// Some models write their reasoning inside the text they return, between `<think>` and
/// `</think>`, before the answer. Seen with the first remote cell that was really called: asked
/// for a number, it returned forty words of reasoning and then `205`. A tissue compares what its
/// cells answer; with the reasoning in front, no two answers are ever the same, and the caller
/// is handed a monologue.
///
/// Returns the answer —what follows the last `</think>`— and the thinking, apart. `None` when
/// the model opened its thinking and never closed it: it ran out of room before it answered,
/// and what it wrote is not an answer.
#[must_use]
pub fn without_thinking(text: &str) -> Option<(String, Option<String>)> {
    const OPEN: &str = "<think>";
    const CLOSE: &str = "</think>";
    let Some(close) = text.rfind(CLOSE) else {
        return if text.trim_start().starts_with(OPEN) {
            None
        } else {
            Some((text.to_owned(), None))
        };
    };
    let thinking = text[..close]
        .trim()
        .trim_start_matches(OPEN)
        .trim()
        .to_owned();
    let answer = text[close + CLOSE.len()..].trim().to_owned();
    Some((answer, (!thinking.is_empty()).then_some(thinking)))
}

/// The `content` of the user turn in the chat dialect: the text alone, or the text followed by
/// one part per image.
///
/// It is one function because two adapters write this turn —`llama.cpp` and the OpenAI-dialect
/// one a remote cell uses— and a vision cell has to be asked the same way whichever engine is
/// behind it.
#[must_use]
pub fn user_content(prompt: &str, images: &[String]) -> serde_json::Value {
    if images.is_empty() {
        return serde_json::json!(prompt);
    }
    let mut parts = vec![serde_json::json!({ "type": "text", "text": prompt })];
    parts.extend(
        images
            .iter()
            .map(|url| serde_json::json!({ "type": "image_url", "image_url": { "url": url } })),
    );
    serde_json::Value::Array(parts)
}

impl CompletionRequest {
    /// Petición greedily con un límite de tokens, **sin** mensaje de sistema.
    #[must_use]
    pub fn greedy(prompt: impl Into<String>, max_tokens: u32) -> Self {
        Self {
            prompt: prompt.into(),
            system: None,
            max_tokens,
            temperature: 0.0,
            seed: None,
            images: Vec::new(),
            stop: Vec::new(),
            without_confidence: false,
        }
    }

    /// The same request, the engine not asked how sure it is of what it writes when `skip`.
    #[must_use]
    pub const fn sin_confianza(mut self, skip: bool) -> Self {
        self.without_confidence = skip;
        self
    }

    /// The same request, to be cut where any of these texts would be written.
    #[must_use]
    pub fn con_stop(mut self, stop: &[String]) -> Self {
        self.stop = stop.to_vec();
        self
    }

    /// The same request, about these images.
    #[must_use]
    pub fn con_imagenes(mut self, images: &[String]) -> Self {
        self.images = images.to_vec();
        self
    }

    /// La misma petición pidiendo al modelo que responda, con este mensaje de sistema.
    #[must_use]
    pub fn con_sistema(mut self, sistema: Option<&str>) -> Self {
        self.system = sistema.map(str::to_owned);
        self
    }

    /// Si la petición va por plantilla de chat o por continuación de texto.
    #[must_use]
    pub fn pide_plantilla_de_chat(&self) -> bool {
        self.system.is_some() || !self.images.is_empty()
    }
}

/// Respuesta de un motor.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct CompletionResponse {
    /// Texto generado.
    pub text: String,
    /// Tokens generados, si el motor los cuenta.
    pub tokens: Option<u32>,
    /// Milisegundos de generación, si el motor los mide.
    pub latency_ms: Option<f64>,
    /// Motor que respondió.
    pub backend: BackendKind,
    /// Confidence of the engine in what it wrote, in `(0, 1]`, or `None` when the engine gave
    /// no token probabilities.
    ///
    /// See [`confianza_de_logprobs`] for the formula. `None` is **not** the same as a low
    /// confidence, and it is never filled with a constant: a field that always says `0.5` looks
    /// like a measurement and is not one.
    ///
    /// # Compatibility (R154)
    ///
    /// The field is optional and defaults to `None` when absent, so a reply serialized before it
    /// existed still deserializes; a reader that does not know the field ignores it.
    #[serde(default)]
    pub confianza: Option<f32>,
    /// What the cell produced that is not text: the mask of a segmentation, the numbers of an
    /// action, the vector of a concept. `None` for a cell that writes text.
    ///
    /// # Why it exists
    ///
    /// A reply had one place, `text`. A cell whose answer is a mask or a vector could only
    /// describe it in a sentence, and the answer itself was dropped in the adapter: asked
    /// through a node, a concept cell said "2 concepts of dimension 1024" and the vector was
    /// nowhere. The output travels beside the text, untouched, to whoever asked.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub output: Option<serde_json::Value>,
}

/// The confidence of an answer from the log-probabilities of its tokens.
///
/// ```text
/// confianza = exp( mean over the generated tokens of ln p(token) )
/// ```
///
/// It is the **geometric mean of the token probabilities**: dimensionless, in `(0, 1]`, and it
/// does not shrink just because the answer is longer, which the product of the probabilities
/// would. Measured on the 840 answers of `examples/emergence-raw-v2.json` with zero
/// generations: it separates the answers the judge calls resolved from the rest with an AUC of
/// 0.8021 (0.779 within one cell), where the length of the answer does not.
///
/// Returns `None` for an empty list or when any value is not a finite number that is at most
/// zero: with no signal, or with a signal that cannot be a log-probability, there is no
/// confidence to report.
#[must_use]
pub fn confianza_de_logprobs(logprobs: &[f64]) -> Option<f32> {
    if logprobs.is_empty()
        || logprobs
            .iter()
            .any(|valor| !valor.is_finite() || *valor > 0.0)
    {
        return None;
    }
    #[allow(clippy::cast_precision_loss)]
    let media = logprobs.iter().sum::<f64>() / logprobs.len() as f64;
    #[allow(clippy::cast_possible_truncation)]
    let confianza = media.exp() as f32;
    Some(confianza)
}

/// Fallo al hablar con un motor.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum BackendError {
    /// El endpoint o la configuración no son utilizables.
    Config(String),
    /// El motor no está accesible o no respondió a tiempo.
    Transport(String),
    /// El motor respondió algo que no es el contrato esperado.
    Protocol(String),
    /// El motor respondió con un error propio.
    Engine {
        /// Código HTTP.
        status: u16,
        /// Cuerpo del error, tal cual lo envió el motor.
        body: String,
    },
}

impl std::fmt::Display for BackendError {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::Config(message) => write!(formatter, "configuración del motor: {message}"),
            Self::Transport(message) => write!(formatter, "transporte: {message}"),
            Self::Protocol(message) => write!(formatter, "protocolo: {message}"),
            Self::Engine { status, body } => {
                write!(formatter, "el motor respondió {status}: {body}")
            }
        }
    }
}

impl std::error::Error for BackendError {}

/// Contrato que cumple todo motor integrado.
///
/// Es `async_trait` y no `impl Future` en el trait porque el orquestador guarda los motores en
/// `Box<dyn InferenceBackend>` y necesita el despacho dinámico: los rasgos con `async fn` en
/// posición de retorno no son seguros como objeto todavía.
#[async_trait::async_trait]
pub trait InferenceBackend: Send + Sync {
    /// Motor que implementa este contrato.
    fn kind(&self) -> BackendKind;

    /// Endpoint al que se habla, para logs y diagnóstico.
    fn endpoint(&self) -> &str;

    /// Genera una continuación.
    ///
    /// # Errors
    /// Devuelve [`BackendError`] si el motor no está accesible, responde fuera de contrato o
    /// informa de un error propio.
    async fn complete(
        &self,
        request: CompletionRequest,
    ) -> Result<CompletionResponse, BackendError>;

    /// Generates a continuation and sends each piece of it through `pieces` as the engine
    /// writes it. The result is the same as [`InferenceBackend::complete`]: the whole text, and
    /// what was measured of it.
    ///
    /// An engine that cannot stream answers as it always did and sends the whole text as one
    /// piece: the caller reads `pieces` the same way whichever engine is behind the cell. A
    /// receiver that was dropped is not an error; the generation goes on.
    ///
    /// # Errors
    /// The same as [`InferenceBackend::complete`].
    async fn complete_streaming(
        &self,
        request: CompletionRequest,
        pieces: tokio::sync::mpsc::UnboundedSender<String>,
    ) -> Result<CompletionResponse, BackendError> {
        let response = self.complete(request).await?;
        if !response.text.is_empty() {
            let _ = pieces.send(response.text.clone());
        }
        Ok(response)
    }

    /// Comprueba que el motor responde.
    ///
    /// # Errors
    /// Devuelve [`BackendError::Transport`] si no hay respuesta.
    async fn health(&self) -> Result<(), BackendError>;
}

/// Construye el motor que corresponde a un tipo y un endpoint.
///
/// # Errors
/// Devuelve [`BackendError::Config`] si el endpoint no es válido.
pub fn from_kind(
    kind: BackendKind,
    endpoint: &str,
    timeout: Duration,
) -> Result<Box<dyn InferenceBackend>, BackendError> {
    Ok(match kind {
        BackendKind::LlamaCpp => Box::new(LlamaCpp::new(endpoint, timeout)?),
        BackendKind::Vllm => Box::new(Vllm::new(endpoint, timeout)?),
        BackendKind::Mlc => Box::new(Mlc::new(endpoint, timeout)?),
        // The endpoint of a `py_torch` cell names its type in the last path segment.
        BackendKind::PyTorch => {
            Box::new(pytorch::PyTorchSidecar::from_endpoint(endpoint, timeout)?)
        }
        // Without a model and a key this is the bare dialect; the node builds a remote cell
        // with both (`--backend-model`, `--backend-key-env`).
        BackendKind::Remote => Box::new(openai::OpenAiCompatible::new(
            BackendKind::Remote,
            endpoint,
            openai::CHAT_PATH,
            true,
            "default",
            timeout,
        )?),
        BackendKind::Mock => Box::new(MockBackend::new("mock")),
    })
}
