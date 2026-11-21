//! Dialecto compatible con OpenAI, compartido por `vLLM` y `MLC-LLM`.

use std::time::Duration;

use async_trait::async_trait;
use serde::Deserialize;

use super::http::{Endpoint, get_with_headers, post_json_with_headers};
use super::{BackendError, BackendKind, CompletionRequest, CompletionResponse, InferenceBackend};

/// Ruta de completions del dialecto OpenAI.
pub const COMPLETIONS_PATH: &str = "/v1/completions";

/// Ruta de chat del dialecto OpenAI.
pub const CHAT_PATH: &str = "/v1/chat/completions";

#[derive(Debug, Deserialize)]
struct ChatMessage {
    #[serde(default)]
    content: String,
}

#[derive(Debug, Deserialize)]
struct ChatChoice {
    #[serde(default)]
    message: Option<ChatMessage>,
    #[serde(default)]
    text: Option<String>,
}

#[derive(Debug, Deserialize)]
struct OpenAiUsage {
    #[serde(default)]
    completion_tokens: Option<u32>,
}

#[derive(Debug, Deserialize)]
struct OpenAiResponse {
    #[serde(default)]
    choices: Vec<ChatChoice>,
    #[serde(default)]
    usage: Option<OpenAiUsage>,
}

/// Cliente del dialecto OpenAI, parametrizado por motor y por ruta.
///
/// `vLLM` y `MLC-LLM` hablan el mismo dialecto con una diferencia: `vLLM` expone
/// `/v1/completions` con `prompt` y `MLC-LLM` expone `/v1/chat/completions` con `messages`. Se
/// comparte la traducción y se deja la ruta y el campo de entrada como parámetro, en lugar de
/// duplicar dos veces el mismo `serde`.
#[derive(Debug, Clone)]
pub struct OpenAiCompatible {
    endpoint: Endpoint,
    url: String,
    timeout: Duration,
    kind: BackendKind,
    chat: bool,
    model: String,
    credencial: Credencial,
    /// The service refused the temperature it was sent: it is not sent again. Shared by the
    /// clones of the client, so that what one request learnt the next one knows.
    temperature_refused: std::sync::Arc<std::sync::atomic::AtomicBool>,
    /// How many times the room a request asks for this model is given: one, until the model
    /// spent a whole answer thinking and said nothing ([`ROOM_FOR_A_MODEL_THAT_THINKS`] from
    /// then on). Zero stands for one. Shared by the clones of the client.
    room: std::sync::Arc<std::sync::atomic::AtomicU32>,
}

/// The room a model that thinks before it answers is given, in times what was asked for.
///
/// A model that reasons spends tokens nobody reads before the first one of its answer. Asked
/// for 512 tokens, `kimi-k2.6` used all of them thinking on one question in three and returned
/// nothing. The cell that asks does not know which models think; the client learns it the first
/// time it happens and gives the room from then on.
pub const ROOM_FOR_A_MODEL_THAT_THINKS: u32 = 4;

/// Label a cell publishes when its engine asks for a key and the node has none.
pub const SIN_CREDENCIAL: &str = "sin_credencial";

/// What this client knows about the key of its engine.
///
/// A local engine asks for none. A remote one does, and the key never lives in a file of the
/// repository: the pool declares the **name** of an environment variable and the node reads it
/// when it builds the client. A variable that is not set is not an empty key: it is
/// [`Credencial::Ausente`], and a client in that state **sends nothing**.
#[derive(Clone, PartialEq, Eq)]
pub enum Credencial {
    /// The engine asks for no key.
    NoRequerida,
    /// The key, sent as `Authorization: Bearer <key>`.
    Presente(String),
    /// The engine asks for a key and the variable that should hold it is not set.
    Ausente {
        /// Name of the environment variable that was read.
        variable: String,
    },
}

impl Credencial {
    /// Reads the key from an environment variable. Unset or blank is [`Credencial::Ausente`].
    #[must_use]
    pub fn del_entorno(variable: &str) -> Self {
        match std::env::var(variable) {
            Ok(clave) if !clave.trim().is_empty() => Self::Presente(clave.trim().to_owned()),
            _ => Self::Ausente {
                variable: variable.to_owned(),
            },
        }
    }

    /// Stable label of the state: `no_requerida`, `presente` or [`SIN_CREDENCIAL`].
    #[must_use]
    pub fn etiqueta(&self) -> &'static str {
        match self {
            Self::NoRequerida => "no_requerida",
            Self::Presente(_) => "presente",
            Self::Ausente { .. } => SIN_CREDENCIAL,
        }
    }
}

/// The key is never printed: a `Debug` of the client ends up in logs.
impl std::fmt::Debug for Credencial {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::NoRequerida => formatter.write_str("NoRequerida"),
            Self::Presente(_) => formatter.write_str("Presente(<redacted>)"),
            Self::Ausente { variable } => write!(formatter, "Ausente({variable})"),
        }
    }
}

impl OpenAiCompatible {
    /// Construye el cliente para un motor, su ruta y el nombre del modelo servido.
    ///
    /// # Errors
    /// Devuelve [`BackendError::Config`] si la URL no es válida.
    pub fn new(
        kind: BackendKind,
        url: &str,
        path: &str,
        chat: bool,
        model: impl Into<String>,
        timeout: Duration,
    ) -> Result<Self, BackendError> {
        let mut endpoint = Endpoint::parse(url)?;
        if endpoint.path == "/" {
            endpoint.path = String::from(path);
        }
        Ok(Self {
            endpoint,
            url: url.to_owned(),
            timeout,
            kind,
            chat,
            model: model.into(),
            credencial: Credencial::NoRequerida,
            temperature_refused: std::sync::Arc::default(),
            room: std::sync::Arc::default(),
        })
    }

    /// The same client with the key of its engine.
    #[must_use]
    pub fn con_credencial(mut self, credencial: Credencial) -> Self {
        self.credencial = credencial;
        self
    }

    /// What this client knows about its key, as a label a cell can publish.
    #[must_use]
    pub fn estado_de_credencial(&self) -> &'static str {
        self.credencial.etiqueta()
    }

    /// The `Authorization` value to send, nothing when the engine asks for no key, or the
    /// refusal when it asks for one and there is none.
    ///
    /// The refusal is a [`BackendError::Config`]: the engine was not reached and is not at
    /// fault, and nothing is sent that could be answered with a made-up reply.
    fn autorizacion(&self) -> Result<Option<String>, BackendError> {
        match &self.credencial {
            Credencial::NoRequerida => Ok(None),
            Credencial::Presente(clave) => Ok(Some(format!("Bearer {clave}"))),
            Credencial::Ausente { variable } => Err(BackendError::Config(format!(
                "{SIN_CREDENCIAL}: {} asks for a key and the variable {variable} is not set; \
                 the request was not sent",
                self.kind.as_str()
            ))),
        }
    }

    /// Sends one request and reads the answer: the text, the thinking that came with it and
    /// the tokens generated. `None` when the model spent its room and said nothing.
    async fn exchange(
        &self,
        request: &CompletionRequest,
        cabeceras: &[(&str, &str)],
    ) -> Result<Option<(String, Option<String>, Option<u32>)>, BackendError> {
        let body = self.payload(request);
        let mut response =
            post_json_with_headers(&self.endpoint, &body.to_string(), cabeceras, self.timeout)
                .await?;
        // Some services fix the temperature of a model and refuse any other. The tissue is
        // agnostic to the model: the refusal is learnt, and the request is sent once more
        // without it.
        if response.status == 400
            && response.body.to_ascii_lowercase().contains("temperature")
            && !self
                .temperature_refused
                .swap(true, std::sync::atomic::Ordering::Relaxed)
        {
            let body = self.payload(request);
            response =
                post_json_with_headers(&self.endpoint, &body.to_string(), cabeceras, self.timeout)
                    .await?;
        }
        if !response.is_success() {
            return Err(BackendError::Engine {
                status: response.status,
                body: response.body,
            });
        }
        let parsed: OpenAiResponse = serde_json::from_str(&response.body).map_err(|error| {
            BackendError::Protocol(format!("respuesta de {}: {error}", self.kind.as_str()))
        })?;
        let tokens = parsed.usage.and_then(|usage| usage.completion_tokens);
        let choice = parsed.choices.into_iter().next().ok_or_else(|| {
            BackendError::Protocol(format!("{} no devolvió ninguna opción", self.kind.as_str()))
        })?;
        let written = choice
            .message
            .map(|message| message.content)
            .or(choice.text)
            .unwrap_or_default();
        // A model that reasons inside its answer is read by its answer, and one that ran out
        // of room while reasoning did not answer. The same when nothing at all came back: some
        // services keep the thinking in a field of its own and return an empty answer when the
        // room ran out inside it. An empty answer handed on as a success is a cell that seems
        // to have spoken.
        Ok(super::without_thinking(&written)
            .filter(|(text, _)| !text.trim().is_empty())
            .map(|(text, thinking)| (text, thinking, tokens)))
    }

    fn payload(&self, request: &CompletionRequest) -> serde_json::Value {
        let room = self.room.load(std::sync::atomic::Ordering::Relaxed).max(1);
        let max_tokens = request.max_tokens.saturating_mul(room);
        let mut body = if self.chat {
            // El mensaje de sistema viaja **delante** del de usuario cuando lo hay (R149). Sin él
            // el modelo recibe una frase suelta y la continúa; con él recibe una conversación y
            // contesta. Es el mismo texto que publica `/health` y el que mide el arnés: uno solo.
            let mut mensajes = Vec::with_capacity(2);
            if let Some(sistema) = request.system.as_deref() {
                mensajes.push(serde_json::json!({ "role": "system", "content": sistema }));
            }
            mensajes.push(serde_json::json!({
                "role": "user",
                "content": super::user_content(&request.prompt, &request.images),
            }));
            serde_json::json!({
                "model": self.model,
                "messages": mensajes,
                "max_tokens": max_tokens,
            })
        } else {
            serde_json::json!({
                "model": self.model,
                "prompt": request.prompt,
                "max_tokens": max_tokens,
            })
        };
        // A service that refused the temperature once is not sent it again: it samples as it
        // was built to, and the cell is still a cell.
        if !self
            .temperature_refused
            .load(std::sync::atomic::Ordering::Relaxed)
        {
            body["temperature"] = serde_json::json!(request.temperature);
        }
        if let Some(seed) = request.seed {
            body["seed"] = serde_json::json!(seed);
        }
        if !request.stop.is_empty() {
            body["stop"] = serde_json::json!(request.stop);
        }
        body
    }
}

#[async_trait]
impl InferenceBackend for OpenAiCompatible {
    fn kind(&self) -> BackendKind {
        self.kind
    }

    fn endpoint(&self) -> &str {
        &self.url
    }

    async fn complete(
        &self,
        request: CompletionRequest,
    ) -> Result<CompletionResponse, BackendError> {
        // Before anything is serialized: without its key, the request does not leave.
        let autorizacion = self.autorizacion()?;
        let cabeceras: Vec<(&str, &str)> = autorizacion
            .as_deref()
            .map(|valor| ("Authorization", valor))
            .into_iter()
            .collect();
        let mut answered = self.exchange(&request, &cabeceras).await?;
        // A model that thinks before it answers and ran out of room is asked once more with
        // the room such a model needs, and is given it from then on.
        if answered.is_none()
            && self.room.swap(
                ROOM_FOR_A_MODEL_THAT_THINKS,
                std::sync::atomic::Ordering::Relaxed,
            ) < ROOM_FOR_A_MODEL_THAT_THINKS
        {
            answered = self.exchange(&request, &cabeceras).await?;
        }
        let Some((text, thinking, tokens)) = answered else {
            return Err(BackendError::Engine {
                status: 502,
                body: format!(
                    "the model used its {} tokens and did not answer: ask with more \
                     room (max_tokens)",
                    request
                        .max_tokens
                        .saturating_mul(ROOM_FOR_A_MODEL_THAT_THINKS)
                ),
            });
        };
        Ok(CompletionResponse {
            // The thinking travels beside the answer, for whoever wants to read why.
            output: thinking
                .map(|thinking| serde_json::json!({ "kind": "thinking", "thinking": thinking })),
            text,
            tokens,
            // El dialecto OpenAI no informa de la latencia de generación; medirla aquí sería
            // medir también la red y el encolado del motor, que no es lo que dice el campo.
            latency_ms: None,
            backend: self.kind,
            // Not asked for on this dialect yet: only the `llama.cpp` adapter requests the
            // token probabilities. `None`, not a stand-in.
            confianza: None,
        })
    }

    async fn health(&self) -> Result<(), BackendError> {
        // El listado de modelos del estándar OpenAI se sirve como **GET**. Con `POST` los
        // servidores compatibles contestan 404 o 405, que el nodo interpretaría como «motor
        // caído» estando sano. Es el mismo defecto que tenía `llama.cpp::health` y que el
        // binario real puso de manifiesto; aquí se corrige por especificación, no por medición,
        // porque `vLLM` y `MLC` no están instalados en esta máquina.
        let mut endpoint = self.endpoint.clone();
        endpoint.path = String::from("/v1/models");
        let autorizacion = self.autorizacion()?;
        let cabeceras: Vec<(&str, &str)> = autorizacion
            .as_deref()
            .map(|valor| ("Authorization", valor))
            .into_iter()
            .collect();
        let response = get_with_headers(&endpoint, &cabeceras, self.timeout).await?;
        if response.is_success() {
            Ok(())
        } else {
            Err(BackendError::Engine {
                status: response.status,
                body: response.body,
            })
        }
    }
}

#[cfg(test)]
mod tests {
    #![allow(clippy::unwrap_used, clippy::expect_used, clippy::panic)]

    use super::*;
    use tokio::io::{AsyncReadExt, AsyncWriteExt};
    use tokio::net::TcpListener;

    async fn serve(body: &'static str) -> String {
        let listener = TcpListener::bind("127.0.0.1:0").await.expect("bind");
        let address = listener.local_addr().expect("addr");
        tokio::spawn(async move {
            let (mut socket, _) = listener.accept().await.expect("accept");
            let mut buffer = vec![0_u8; 8192];
            let _ = socket.read(&mut buffer).await;
            let response = format!(
                "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n\
                 Content-Length: {}\r\nConnection: close\r\n\r\n{body}",
                body.len()
            );
            let _ = socket.write_all(response.as_bytes()).await;
            let _ = socket.shutdown().await;
        });
        address.to_string()
    }

    /// A service that fixes the temperature of its model: refuses a request that carries one
    /// other than its own, answers one that carries none. Returns what the last request was.
    async fn serve_fixed_temperature() -> (String, tokio::task::JoinHandle<Vec<String>>) {
        let listener = TcpListener::bind("127.0.0.1:0").await.expect("bind");
        let address = listener.local_addr().expect("addr");
        let handle = tokio::spawn(async move {
            let mut seen = Vec::new();
            for _ in 0..3 {
                let (mut socket, _) = listener.accept().await.expect("accept");
                let mut buffer = vec![0_u8; 8192];
                let read = socket.read(&mut buffer).await.expect("read");
                let received = String::from_utf8_lossy(&buffer[..read]).into_owned();
                let (status, payload) = if received.contains("\"temperature\"") {
                    (
                        "400 Bad Request",
                        r#"{"error":{"message":"invalid temperature: only 1 is allowed for this model"}}"#,
                    )
                } else {
                    (
                        "200 OK",
                        r#"{"choices":[{"message":{"role":"assistant","content":"155"}}]}"#,
                    )
                };
                let response = format!(
                    "HTTP/1.1 {status}\r\nContent-Type: application/json\r\n\
                     Content-Length: {}\r\nConnection: close\r\n\r\n{payload}",
                    payload.len()
                );
                let _ = socket.write_all(response.as_bytes()).await;
                let _ = socket.shutdown().await;
                seen.push(received);
            }
            seen
        });
        (address.to_string(), handle)
    }

    /// A model that thinks before it answers: with the room it was asked for it spends all of
    /// it thinking and returns nothing; with four times that it answers. Returns the requests.
    async fn serve_a_model_that_thinks() -> (String, tokio::task::JoinHandle<Vec<String>>) {
        let listener = TcpListener::bind("127.0.0.1:0").await.expect("bind");
        let address = listener.local_addr().expect("addr");
        let handle = tokio::spawn(async move {
            let mut seen = Vec::new();
            for _ in 0..3 {
                let (mut socket, _) = listener.accept().await.expect("accept");
                let mut buffer = vec![0_u8; 8192];
                let read = socket.read(&mut buffer).await.expect("read");
                let received = String::from_utf8_lossy(&buffer[..read]).into_owned();
                let payload = if received.contains("\"max_tokens\":64,") {
                    r#"{"choices":[{"message":{"role":"assistant","content":""}}]}"#
                } else {
                    r#"{"choices":[{"message":{"role":"assistant","content":"155"}}]}"#
                };
                let response = format!(
                    "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n\
                     Content-Length: {}\r\nConnection: close\r\n\r\n{payload}",
                    payload.len()
                );
                let _ = socket.write_all(response.as_bytes()).await;
                let _ = socket.shutdown().await;
                seen.push(received);
            }
            seen
        });
        (address.to_string(), handle)
    }

    #[tokio::test]
    async fn a_model_that_spent_its_room_thinking_is_asked_again_with_more() {
        let (address, served) = serve_a_model_that_thinks().await;
        let backend = OpenAiCompatible::new(
            BackendKind::Remote,
            &format!("http://{address}"),
            CHAT_PATH,
            true,
            "thinker",
            Duration::from_secs(5),
        )
        .expect("client");
        let first = backend
            .complete(CompletionRequest::greedy("How long?", 64))
            .await
            .expect("SILENT CELL: a model that thinks first was asked once and given up on");
        assert_eq!(first.text, "155");
        let second = backend
            .clone()
            .complete(CompletionRequest::greedy("And now?", 64))
            .await
            .expect("answered");
        assert_eq!(second.text, "155");
        let seen = served.await.expect("server");
        assert!(seen[0].contains("\"max_tokens\":64,"), "{}", seen[0]);
        let more = format!("\"max_tokens\":{},", 64 * ROOM_FOR_A_MODEL_THAT_THINKS);
        assert!(
            seen[1].contains(&more),
            "asked again with more room: {}",
            seen[1]
        );
        assert!(seen[2].contains(&more), "and it is remembered: {}", seen[2]);
    }

    #[tokio::test]
    async fn a_service_that_refuses_the_temperature_is_asked_again_without_it() {
        let (address, served) = serve_fixed_temperature().await;
        let backend = OpenAiCompatible::new(
            BackendKind::Remote,
            &format!("http://{address}"),
            CHAT_PATH,
            true,
            "fixed",
            Duration::from_secs(5),
        )
        .expect("client");
        let first = backend
            .complete(CompletionRequest::greedy("How long?", 64))
            .await
            .expect("NOT A CELL: a model whose service fixes its temperature could not be asked");
        assert_eq!(first.text, "155");
        // And the refusal was learnt: the next request goes once, without the temperature.
        let second = backend
            .clone()
            .complete(CompletionRequest::greedy("And now?", 64))
            .await
            .expect("answered");
        assert_eq!(second.text, "155");
        let seen = served.await.expect("server");
        assert_eq!(
            seen.len(),
            3,
            "one refused, one repeated, one that already knew"
        );
        assert!(seen[0].contains("\"temperature\""));
        assert!(!seen[1].contains("\"temperature\""));
        assert!(!seen[2].contains("\"temperature\""));
    }

    #[tokio::test]
    async fn the_completions_dialect_reads_text_and_usage() {
        let body = r#"{"choices":[{"text":"cuatro"}],"usage":{"completion_tokens":1}}"#;
        let address = serve(body).await;
        let backend = OpenAiCompatible::new(
            BackendKind::Vllm,
            &format!("http://{address}"),
            COMPLETIONS_PATH,
            false,
            "ncm-base",
            Duration::from_secs(5),
        )
        .expect("endpoint");
        let response = backend
            .complete(CompletionRequest::greedy("2+2", 8))
            .await
            .expect("respuesta");
        assert_eq!(response.text, "cuatro");
        assert_eq!(response.tokens, Some(1));
        assert_eq!(response.backend, BackendKind::Vllm);
    }

    #[tokio::test]
    async fn the_chat_dialect_reads_the_message() {
        let body = r#"{"choices":[{"message":{"role":"assistant","content":"hola"}}],"usage":{"completion_tokens":2}}"#;
        let address = serve(body).await;
        let backend = OpenAiCompatible::new(
            BackendKind::Mlc,
            &format!("http://{address}"),
            CHAT_PATH,
            true,
            "ncm-chat",
            Duration::from_secs(5),
        )
        .expect("endpoint");
        let response = backend
            .complete(CompletionRequest::greedy("saluda", 8))
            .await
            .expect("respuesta");
        assert_eq!(response.text, "hola");
        assert_eq!(response.tokens, Some(2));
        assert_eq!(response.backend, BackendKind::Mlc);
    }

    #[tokio::test]
    async fn an_empty_choice_list_is_a_protocol_error() {
        let address = serve(r#"{"choices":[]}"#).await;
        let backend = OpenAiCompatible::new(
            BackendKind::Vllm,
            &format!("http://{address}"),
            COMPLETIONS_PATH,
            false,
            "m",
            Duration::from_secs(5),
        )
        .expect("endpoint");
        let error = backend
            .complete(CompletionRequest::greedy("x", 1))
            .await
            .unwrap_err();
        assert!(matches!(error, BackendError::Protocol(_)));
    }

    /// Servidor que registra el método recibido y sólo contesta bien a `GET`.
    async fn serve_get_only(body: &'static str) -> (String, tokio::task::JoinHandle<String>) {
        let listener = TcpListener::bind("127.0.0.1:0").await.expect("bind");
        let address = listener.local_addr().expect("addr");
        let handle = tokio::spawn(async move {
            let (mut socket, _) = listener.accept().await.expect("accept");
            let mut buffer = vec![0_u8; 8192];
            let read = socket.read(&mut buffer).await.expect("leer");
            let received = String::from_utf8_lossy(&buffer[..read]).into_owned();
            let (status, payload) = if received.starts_with("GET ") {
                ("200 OK", body)
            } else {
                ("404 Not Found", "{\"error\":\"método no permitido\"}")
            };
            let response = format!(
                "HTTP/1.1 {status}\r\nContent-Type: application/json\r\n\
                 Content-Length: {}\r\nConnection: close\r\n\r\n{payload}",
                payload.len()
            );
            let _ = socket.write_all(response.as_bytes()).await;
            let _ = socket.shutdown().await;
            received
        });
        (address.to_string(), handle)
    }

    #[tokio::test]
    async fn health_asks_for_the_model_list_with_get() {
        // El estándar OpenAI sirve el listado de modelos como GET. Con POST, un `vLLM` real
        // contestaría 404 o 405 y el nodo se declararía caído estando sano.
        let (address, handle) = serve_get_only(r#"{"data":[{"id":"m"}]}"#).await;
        let backend = OpenAiCompatible::new(
            BackendKind::Vllm,
            &format!("http://{address}"),
            COMPLETIONS_PATH,
            false,
            "m",
            Duration::from_secs(5),
        )
        .expect("endpoint");
        backend.health().await.expect("el listado debe ser 2xx");
        let received = handle.await.expect("el servidor termina");
        assert!(
            received.starts_with("GET /v1/models "),
            "la petición debía ser GET /v1/models: {received}"
        );
    }
}
