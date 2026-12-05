//! Dialecto compatible con OpenAI, compartido por `vLLM` y `MLC-LLM`.

use std::time::Duration;

use async_trait::async_trait;
use serde::Deserialize;

use super::http::{Endpoint, HttpResponse, get_with_headers, post_json_with_headers};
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
    /// The moment before which the service is not asked: it answered that it is asked too
    /// fast, or that it is overloaded. Shared by the clones of the client, so that the
    /// requests that go at once wait together instead of each finding it out for itself.
    not_before: std::sync::Arc<std::sync::Mutex<Option<tokio::time::Instant>>>,
}

/// What a service answers when it is asked too fast (429) or cannot serve for a moment (503,
/// and 529 where a service says "overloaded" with it). None of them says anything of the
/// request or of the model: the same request, a moment later, is answered.
pub const ASKED_AGAIN_ON: [u16; 3] = [429, 503, 529];

/// How many times a request that met one of [`ASKED_AGAIN_ON`] is sent again before the cell
/// is said to have failed.
pub const TIMES_ASKED_AGAIN: u32 = 3;

/// The wait before the first time a request is sent again when the service did not say how
/// long (`Retry-After`); doubled each time after.
pub const FIRST_WAIT: Duration = Duration::from_secs(1);

/// The longest a service is left alone on its own word by the requests that come after the
/// one it told: a `Retry-After` of hours leaves the cell failing at once for a minute, after
/// which one request finds out again.
pub const LONGEST_HOLD: Duration = Duration::from_secs(60);

/// The words by which a cell says its model spent the room it was given and wrote nothing
/// (after the count of tokens). Words for whoever reads the failure; what tells such a
/// failure from another is [`is_an_answer_of_nothing`], here beside what writes it.
pub const WROTE_NOTHING: &str = " tokens and did not answer";

/// How the failure of a model that wrote nothing begins.
const USED_ITS: &str = "the model used its ";

/// The failure of a model that spent `tokens` of room and wrote nothing.
fn an_answer_of_nothing(tokens: u32) -> BackendError {
    BackendError::Engine {
        status: 502,
        body: format!("{USED_ITS}{tokens}{WROTE_NOTHING}: ask with more room (max_tokens)"),
    }
}

/// Whether `error` is the failure this client gives for a model that spent its room and
/// wrote nothing: that status, and a body that is that sentence from its first word, with
/// a count of tokens in it. A service that was reached and answered nothing to one request
/// is up; whoever counts the failures of a cell asks here, and not the words of a reply.
#[must_use]
pub fn is_an_answer_of_nothing(error: &BackendError) -> bool {
    let BackendError::Engine { status: 502, body } = error else {
        return false;
    };
    body.strip_prefix(USED_ITS).is_some_and(|rest| {
        let figures = rest.chars().take_while(char::is_ascii_digit).count();
        figures > 0 && rest[figures..].starts_with(WROTE_NOTHING)
    })
}

/// Whether `error` is a service saying it is asked too fast or cannot serve for a moment
/// (one of [`ASKED_AGAIN_ON`]), left after the tries of this client or not sent because the
/// service had asked to be left alone. Such a service is there and says so: whoever counts
/// the failures of a cell asks here, and tells it from a cell that broke.
#[must_use]
pub fn is_a_busy_answer(error: &BackendError) -> bool {
    matches!(error, BackendError::Engine { status, .. } if ASKED_AGAIN_ON.contains(status))
}

/// How long to wait before a request is sent again, or `None` when it is not to be.
///
/// `again` is how many times it was already sent again, `said` what the service asked for,
/// `spent` the time gone since the request was first to be sent and `deadline` the whole
/// time the cell is given for an answer.
///
/// It is not sent again when the status is not one of [`ASKED_AGAIN_ON`], when it was sent
/// again [`TIMES_ASKED_AGAIN`] times, or when the wait would end at or after the deadline: a
/// cell that cannot answer in its time has failed, and the tissue asks another.
#[must_use]
pub fn wait_before_asking_again(
    status: u16,
    again: u32,
    said: Option<Duration>,
    spent: Duration,
    deadline: Duration,
) -> Option<Duration> {
    if !ASKED_AGAIN_ON.contains(&status) || again >= TIMES_ASKED_AGAIN {
        return None;
    }
    let wait = said.unwrap_or_else(|| FIRST_WAIT.saturating_mul(2_u32.saturating_pow(again)));
    (spent.saturating_add(wait) < deadline).then_some(wait)
}

/// The wait of one request among those that wait for the same moment: what is `left` to
/// that moment and up to a quarter more, by `apart` in `[0, 1)`. The requests that were told
/// to wait together are not sent together again.
#[must_use]
pub fn set_apart(left: Duration, apart: f64) -> Duration {
    // The quarter is of a wait no longer than a service is believed for: nothing overflows.
    let more = left.min(LONGEST_HOLD).mul_f64(0.25 * apart.clamp(0.0, 1.0));
    left.saturating_add(more)
}

/// A number in `[0, 1)` that differs from one call to the next, without a generator of its
/// own: the keys of a hasher of the standard library are drawn anew for each.
fn spread() -> f64 {
    use std::hash::{BuildHasher, Hasher};
    let drawn = std::collections::hash_map::RandomState::new()
        .build_hasher()
        .finish();
    #[allow(clippy::cast_precision_loss)]
    let fraction = (drawn >> 11) as f64 / (1_u64 << 53) as f64;
    fraction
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
            not_before: std::sync::Arc::default(),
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

    /// Leaves the service alone for `wait` from now: sets the moment before which it is not
    /// asked, never earlier than it already was and never further than [`LONGEST_HOLD`]. A
    /// service is believed, not obeyed for hours, and a wait no clock can hold is that
    /// longest one.
    fn hold_for(&self, wait: Duration) {
        let until = tokio::time::Instant::now() + wait.min(LONGEST_HOLD);
        let mut held = self
            .not_before
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        *held = Some(held.map_or(until, |already| already.max(until)));
    }

    /// Waits until the service may be asked, when this request or another was told to leave
    /// it alone, and looks again after each wait: another request may have been told longer
    /// meanwhile. Each request that waits is sent a little after the moment, by a share of
    /// its own ([`set_apart`]). A wait that does not end before the time the cell is given
    /// does (counted from `began`) is a failure said at once, with the status of a service
    /// asked too fast: nothing is sent.
    async fn wait_for_the_service(&self, began: tokio::time::Instant) -> Result<(), BackendError> {
        // A time no clock can hold has no end to be past.
        let ends = began.checked_add(self.timeout);
        let apart = spread();
        loop {
            let held = *self
                .not_before
                .lock()
                .unwrap_or_else(std::sync::PoisonError::into_inner);
            let now = tokio::time::Instant::now();
            let Some(until) = held.filter(|until| *until > now) else {
                return Ok(());
            };
            let mine = now + set_apart(until.duration_since(now), apart);
            if ends.is_some_and(|ends| mine >= ends) {
                return Err(BackendError::Engine {
                    status: 429,
                    body: format!(
                        "the service asked to be left alone for {} ms more, which is past the time this cell is given: the request was not sent",
                        until.duration_since(now).as_millis()
                    ),
                });
            }
            tokio::time::sleep_until(mine).await;
        }
    }

    /// Sends the request once, with what is left of the time the cell is given since `began`.
    ///
    /// Some services fix the temperature of a model and refuse any other. The tissue is
    /// agnostic to the model: the refusal is learnt, and the request is sent once more
    /// without it.
    async fn send(
        &self,
        request: &CompletionRequest,
        cabeceras: &[(&str, &str)],
        began: tokio::time::Instant,
    ) -> Result<HttpResponse, BackendError> {
        let left = || self.timeout.saturating_sub(began.elapsed());
        let body = self.payload(request);
        let mut response =
            post_json_with_headers(&self.endpoint, &body.to_string(), cabeceras, left()).await?;
        if response.status == 400
            && response.body.to_ascii_lowercase().contains("temperature")
            && !self
                .temperature_refused
                .swap(true, std::sync::atomic::Ordering::Relaxed)
        {
            let body = self.payload(request);
            response = post_json_with_headers(&self.endpoint, &body.to_string(), cabeceras, left())
                .await?;
        }
        Ok(response)
    }

    /// Sends one request and reads the answer: the text, the thinking that came with it and
    /// the tokens generated. `None` when the model spent its room and said nothing.
    async fn exchange(
        &self,
        request: &CompletionRequest,
        cabeceras: &[(&str, &str)],
    ) -> Result<Option<(String, Option<String>, Option<u32>)>, BackendError> {
        let began = tokio::time::Instant::now();
        self.wait_for_the_service(began).await?;
        let mut response = self.send(request, cabeceras, began).await?;
        // A service asked too fast, or overloaded for a moment, is not a cell that failed: the
        // request is sent again after the wait the service asked for, or a short one that
        // doubles, a few times and never past the time the cell is given. Whatever is left
        // after that is a failure like any other.
        let mut again = 0;
        while let Some(wait) = wait_before_asking_again(
            response.status,
            again,
            response.retry_after,
            began.elapsed(),
            self.timeout,
        ) {
            self.hold_for(wait);
            tracing::warn!(
                service = %self.url,
                status = response.status,
                again = again + 1,
                wait_ms = u64::try_from(wait.as_millis()).unwrap_or(u64::MAX),
                said_s = ?response.retry_after.map(|said| said.as_secs()),
                "the service asked to be left alone: the request is sent again after the wait"
            );
            // The wait of this request, or a longer one another request was told meanwhile;
            // and if that one does not fit the time of the cell, the failure is said here.
            self.wait_for_the_service(began).await?;
            again += 1;
            response = self.send(request, cabeceras, began).await?;
        }
        if !response.is_success() {
            if ASKED_AGAIN_ON.contains(&response.status) {
                // Whether the service named a time, and which: what tells, from the runs,
                // if the node that asked should leave this cell alone for that long too.
                tracing::warn!(
                    service = %self.url,
                    status = response.status,
                    again,
                    said_s = ?response.retry_after.map(|said| said.as_secs()),
                    "the service is still busy after the tries of this client"
                );
            }
            // Left as it is after the last try, and told how long: the requests that come
            // next wait for the service, or are said at once not to fit their time, instead
            // of each being sent to find the same thing out.
            if let Some(said) = response
                .retry_after
                .filter(|_| ASKED_AGAIN_ON.contains(&response.status))
            {
                self.hold_for(said);
            }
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
            return Err(an_answer_of_nothing(
                request
                    .max_tokens
                    .saturating_mul(ROOM_FOR_A_MODEL_THAT_THINKS),
            ));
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

    /// A service that answers each request with the next line of a script: status line, a
    /// header of its own (or none), body. Counts the requests it was sent.
    async fn serve_script(
        script: Vec<(&'static str, &'static str, &'static str)>,
    ) -> (String, std::sync::Arc<std::sync::atomic::AtomicUsize>) {
        let listener = TcpListener::bind("127.0.0.1:0").await.expect("bind");
        let address = listener.local_addr().expect("addr");
        let sent = std::sync::Arc::new(std::sync::atomic::AtomicUsize::new(0));
        let counted = std::sync::Arc::clone(&sent);
        tokio::spawn(async move {
            for (status, header, payload) in script {
                let (mut socket, _) = listener.accept().await.expect("accept");
                let mut buffer = vec![0_u8; 8192];
                let _ = socket.read(&mut buffer).await;
                counted.fetch_add(1, std::sync::atomic::Ordering::SeqCst);
                let response = format!(
                    "HTTP/1.1 {status}\r\nContent-Type: application/json\r\n{header}\
                     Content-Length: {}\r\nConnection: close\r\n\r\n{payload}",
                    payload.len()
                );
                let _ = socket.write_all(response.as_bytes()).await;
                let _ = socket.shutdown().await;
            }
        });
        (address.to_string(), sent)
    }

    const THROTTLED: &str = r#"{"error":{"message":"rate limit of the plan reached"}}"#;
    const ANSWERED: &str = r#"{"choices":[{"message":{"role":"assistant","content":"155"}}]}"#;
    const AT_ONCE: &str = "Retry-After: 0\r\n";
    /// As many seconds as a number of 64 bits can say.
    const NO_CLOCK: &str = "Retry-After: 18446744073709551615\r\n";

    fn remote(address: &str, timeout: Duration) -> OpenAiCompatible {
        OpenAiCompatible::new(
            BackendKind::Remote,
            &format!("http://{address}"),
            CHAT_PATH,
            true,
            "far",
            timeout,
        )
        .expect("client")
    }

    #[test]
    fn the_wait_before_asking_again_is_what_the_service_said_or_one_second_doubled() {
        let none = Duration::ZERO;
        let long = Duration::from_secs(60);
        for status in ASKED_AGAIN_ON {
            assert_eq!(
                wait_before_asking_again(status, 0, None, none, long),
                Some(Duration::from_secs(1)),
                "{status}"
            );
        }
        assert_eq!(
            wait_before_asking_again(429, 1, None, none, long),
            Some(Duration::from_secs(2))
        );
        assert_eq!(
            wait_before_asking_again(429, 2, None, none, long),
            Some(Duration::from_secs(4))
        );
        // What the service said is what is waited, whichever try it is.
        assert_eq!(
            wait_before_asking_again(429, 2, Some(Duration::from_secs(7)), none, long),
            Some(Duration::from_secs(7))
        );
    }

    #[test]
    fn requests_that_wait_for_one_moment_are_set_apart_by_up_to_a_quarter_more() {
        let second = Duration::from_secs(1);
        assert_eq!(
            set_apart(second, 0.0),
            second,
            "never less than what is left"
        );
        assert_eq!(set_apart(second, 0.5), Duration::from_millis(1125));
        let most = set_apart(second, 0.999_999);
        assert!(
            most > Duration::from_millis(1249) && most < Duration::from_millis(1250),
            "{most:?}"
        );
        assert_eq!(
            set_apart(second, 7.0),
            Duration::from_millis(1250),
            "a share out of its range is held to it"
        );
        assert_eq!(set_apart(second, -1.0), second);
        assert_eq!(set_apart(Duration::ZERO, 0.9), Duration::ZERO);
        // A wait no clock can hold is not multiplied into a panic.
        assert!(set_apart(Duration::MAX, 0.9) >= Duration::MAX.saturating_sub(second));
        // Two requests are not given the same share, and a share is a share.
        assert!((0..8).any(|_| (spread() - spread()).abs() > f64::EPSILON));
        assert!(
            (0..64)
                .map(|_| spread())
                .all(|share| (0.0..1.0).contains(&share))
        );
    }

    #[test]
    fn a_request_is_not_sent_again_for_another_status_a_fourth_time_or_past_the_deadline() {
        let none = Duration::ZERO;
        let long = Duration::from_secs(60);
        for status in [200, 400, 401, 404, 422, 500, 502, 504] {
            assert_eq!(
                wait_before_asking_again(status, 0, Some(none), none, long),
                None,
                "ASKED AGAIN: {status} says nothing of a service that is busy"
            );
        }
        assert!(wait_before_asking_again(429, TIMES_ASKED_AGAIN - 1, None, none, long).is_some());
        assert_eq!(
            wait_before_asking_again(429, TIMES_ASKED_AGAIN, Some(none), none, long),
            None,
            "ASKED WITHOUT END"
        );
        // The wait ends before the deadline, or the request is not sent again.
        let deadline = Duration::from_secs(10);
        assert!(
            wait_before_asking_again(429, 0, None, Duration::from_millis(8999), deadline).is_some()
        );
        assert_eq!(
            wait_before_asking_again(429, 0, None, Duration::from_secs(9), deadline),
            None,
            "PAST ITS TIME: a wait that ends at the deadline leaves no time to answer"
        );
        assert_eq!(
            wait_before_asking_again(429, 0, Some(Duration::from_secs(30)), none, deadline),
            None,
            "PAST ITS TIME: the service asked for longer than the cell is given"
        );
    }

    #[tokio::test]
    async fn a_service_asked_too_fast_is_asked_again_and_answers() {
        for busy in [
            "429 Too Many Requests",
            "503 Service Unavailable",
            "529 Overloaded",
        ] {
            let (address, sent) = serve_script(vec![
                (busy, AT_ONCE, THROTTLED),
                (busy, AT_ONCE, THROTTLED),
                ("200 OK", "", ANSWERED),
            ])
            .await;
            let answer = remote(&address, Duration::from_secs(5))
                .complete(CompletionRequest::greedy("How long?", 64))
                .await
                .unwrap_or_else(|error| {
                    panic!("LOST CELL: {busy} was taken for a cell that failed: {error}")
                });
            assert_eq!(answer.text, "155");
            assert_eq!(sent.load(std::sync::atomic::Ordering::SeqCst), 3, "{busy}");
        }
    }

    #[tokio::test]
    async fn a_service_that_stays_busy_is_a_failure_after_three_more_tries() {
        let (address, sent) =
            serve_script(vec![("429 Too Many Requests", AT_ONCE, THROTTLED); 6]).await;
        let error = remote(&address, Duration::from_secs(5))
            .complete(CompletionRequest::greedy("How long?", 64))
            .await
            .expect_err("a service that never answers is a failure");
        assert!(
            matches!(&error, BackendError::Engine { status: 429, body } if body.contains("rate limit")),
            "{error}"
        );
        assert_eq!(
            sent.load(std::sync::atomic::Ordering::SeqCst),
            1 + TIMES_ASKED_AGAIN as usize,
            "ASKED WITHOUT END, or given up on too soon"
        );
    }

    #[tokio::test]
    async fn a_refusal_that_is_not_of_a_busy_service_is_not_asked_again() {
        let refused = r#"{"error":{"message":"the model does not exist"}}"#;
        let (address, sent) = serve_script(vec![("404 Not Found", AT_ONCE, refused); 3]).await;
        let error = remote(&address, Duration::from_secs(5))
            .complete(CompletionRequest::greedy("How long?", 64))
            .await
            .expect_err("refused");
        assert!(
            matches!(error, BackendError::Engine { status: 404, .. }),
            "{error}"
        );
        assert_eq!(sent.load(std::sync::atomic::Ordering::SeqCst), 1);
    }

    #[tokio::test]
    async fn a_service_that_asks_for_longer_than_the_cell_is_given_is_left_alone_by_the_next_request()
     {
        let (address, sent) = serve_script(vec![
            ("429 Too Many Requests", "Retry-After: 30\r\n", THROTTLED),
            ("200 OK", "", ANSWERED),
        ])
        .await;
        let backend = remote(&address, Duration::from_secs(2));
        let began = std::time::Instant::now();
        let first = backend
            .complete(CompletionRequest::greedy("How long?", 64))
            .await
            .expect_err("the wait does not fit the time of the cell");
        assert!(
            matches!(first, BackendError::Engine { status: 429, .. }),
            "{first}"
        );
        // The clone shares what the first was told: its request does not leave.
        let second = backend
            .clone()
            .complete(CompletionRequest::greedy("And now?", 64))
            .await
            .expect_err("the service asked to be left alone");
        assert!(
            matches!(&second, BackendError::Engine { status: 429, body } if body.contains("was not sent")),
            "{second}"
        );
        assert_eq!(
            sent.load(std::sync::atomic::Ordering::SeqCst),
            1,
            "HAMMERED: a service that said thirty seconds was asked again within them"
        );
        assert!(
            began.elapsed() < Duration::from_secs(2),
            "WAITED: neither request had the time to wait thirty seconds"
        );
    }

    #[tokio::test]
    async fn requests_that_go_at_once_wait_together_for_a_busy_service() {
        // The first is told one second; the second, sent meanwhile, waits for the same moment
        // instead of being sent into the same refusal.
        let (address, sent) = serve_script(vec![
            ("429 Too Many Requests", "Retry-After: 1\r\n", THROTTLED),
            ("200 OK", "", ANSWERED),
            ("200 OK", "", ANSWERED),
        ])
        .await;
        let backend = remote(&address, Duration::from_secs(10));
        let other = backend.clone();
        let began = std::time::Instant::now();
        let first = tokio::spawn(async move {
            backend
                .complete(CompletionRequest::greedy("How long?", 64))
                .await
        });
        tokio::time::sleep(Duration::from_millis(300)).await;
        assert_eq!(sent.load(std::sync::atomic::Ordering::SeqCst), 1);
        let second = other
            .complete(CompletionRequest::greedy("And now?", 64))
            .await
            .expect("answered after the wait");
        assert_eq!(second.text, "155");
        assert!(
            began.elapsed() >= Duration::from_secs(1),
            "HAMMERED: the second request did not wait for the moment the first was told"
        );
        assert_eq!(first.await.expect("task").expect("answered").text, "155");
        assert_eq!(sent.load(std::sync::atomic::Ordering::SeqCst), 3);
    }

    /// A service that tells the first request it receives to wait `first` seconds, at once,
    /// and the second to wait `second` seconds, a little later; every request after those is
    /// answered after `slow`. Returns when each request after the two arrived.
    async fn serve_two_refusals(
        first: u64,
        second: u64,
        slow: Duration,
    ) -> (
        String,
        std::sync::Arc<std::sync::Mutex<Vec<std::time::Instant>>>,
    ) {
        let listener = TcpListener::bind("127.0.0.1:0").await.expect("bind");
        let address = listener.local_addr().expect("addr");
        let arrived = std::sync::Arc::new(std::sync::Mutex::new(Vec::new()));
        let noted = std::sync::Arc::clone(&arrived);
        tokio::spawn(async move {
            let mut index = 0_usize;
            while let Ok((mut socket, _)) = listener.accept().await {
                let noted = std::sync::Arc::clone(&noted);
                let turn = index;
                index += 1;
                tokio::spawn(async move {
                    let mut buffer = vec![0_u8; 8192];
                    let _ = socket.read(&mut buffer).await;
                    let (status, header, payload) = match turn {
                        0 => (
                            "429 Too Many Requests",
                            format!("Retry-After: {first}\r\n"),
                            THROTTLED,
                        ),
                        1 => {
                            tokio::time::sleep(Duration::from_millis(300)).await;
                            (
                                "429 Too Many Requests",
                                format!("Retry-After: {second}\r\n"),
                                THROTTLED,
                            )
                        }
                        _ => {
                            noted.lock().expect("lock").push(std::time::Instant::now());
                            tokio::time::sleep(slow).await;
                            ("200 OK", String::new(), ANSWERED)
                        }
                    };
                    let response = format!(
                        "HTTP/1.1 {status}\r\nContent-Type: application/json\r\n{header}\
                         Content-Length: {}\r\nConnection: close\r\n\r\n{payload}",
                        payload.len()
                    );
                    let _ = socket.write_all(response.as_bytes()).await;
                    let _ = socket.shutdown().await;
                });
            }
        });
        (address.to_string(), arrived)
    }

    #[tokio::test]
    async fn a_request_that_waits_looks_again_when_another_was_told_longer_meanwhile() {
        // Two requests leave together. One is told one second at once; the other, 300 ms
        // later, two. The first wakes after its second and finds the service is not to be
        // asked yet: neither is sent again before the later moment.
        let (address, arrived) = serve_two_refusals(1, 2, Duration::ZERO).await;
        let backend = remote(&address, Duration::from_secs(10));
        let other = backend.clone();
        let began = std::time::Instant::now();
        let (one, two) = tokio::join!(
            backend.complete(CompletionRequest::greedy("How long?", 64)),
            other.complete(CompletionRequest::greedy("And now?", 64)),
        );
        assert_eq!(one.expect("answered").text, "155");
        assert_eq!(two.expect("answered").text, "155");
        let arrived = arrived.lock().expect("lock").clone();
        assert_eq!(arrived.len(), 2, "each was sent again once");
        let soonest = arrived.iter().min().expect("two").duration_since(began);
        assert!(
            soonest >= Duration::from_millis(2200),
            "HAMMERED: a request was sent {soonest:?} after the start, while the service had \
             asked, 300 ms in, to be left alone for two seconds"
        );
    }

    #[tokio::test]
    async fn a_wait_another_request_made_longer_than_the_cell_has_is_a_failure_and_nothing_is_sent()
    {
        let (address, arrived) = serve_two_refusals(1, 30, Duration::ZERO).await;
        let backend = remote(&address, Duration::from_secs(3));
        let other = backend.clone();
        let began = std::time::Instant::now();
        let (one, two) = tokio::join!(
            backend.complete(CompletionRequest::greedy("How long?", 64)),
            other.complete(CompletionRequest::greedy("And now?", 64)),
        );
        for outcome in [one, two] {
            let error = outcome.expect_err("the service asked for longer than the cell has");
            assert!(
                matches!(error, BackendError::Engine { status: 429, .. }),
                "{error}"
            );
        }
        assert!(
            arrived.lock().expect("lock").is_empty(),
            "SENT PAST ITS TIME: a request slept to a moment its cell does not reach and was \
             sent all the same"
        );
        assert!(
            began.elapsed() < Duration::from_secs(3),
            "WAITED: {:?} for a wait that was known not to fit",
            began.elapsed()
        );
    }

    #[tokio::test]
    async fn the_wait_for_the_service_is_taken_from_the_time_the_cell_is_given() {
        // The service tells the first request to wait one second, and answers every request
        // after it in a second and a half. A cell of two seconds that waited one has one
        // left: both requests fail, the one that was refused and the one that only waited at
        // the door, where a request given its whole time again would have been answered.
        let listener = TcpListener::bind("127.0.0.1:0").await.expect("bind");
        let address = listener.local_addr().expect("addr").to_string();
        tokio::spawn(async move {
            let mut first = true;
            while let Ok((mut socket, _)) = listener.accept().await {
                let refused = std::mem::take(&mut first);
                tokio::spawn(async move {
                    let mut buffer = vec![0_u8; 8192];
                    let _ = socket.read(&mut buffer).await;
                    let (status, header, payload) = if refused {
                        ("429 Too Many Requests", "Retry-After: 1\r\n", THROTTLED)
                    } else {
                        tokio::time::sleep(Duration::from_millis(1500)).await;
                        ("200 OK", "", ANSWERED)
                    };
                    let response = format!(
                        "HTTP/1.1 {status}\r\nContent-Type: application/json\r\n{header}\
                         Content-Length: {}\r\nConnection: close\r\n\r\n{payload}",
                        payload.len()
                    );
                    let _ = socket.write_all(response.as_bytes()).await;
                    let _ = socket.shutdown().await;
                });
            }
        });
        let backend = remote(&address, Duration::from_secs(2));
        let at_the_door = backend.clone();
        let began = std::time::Instant::now();
        let refused = tokio::spawn(async move {
            backend
                .complete(CompletionRequest::greedy("How long?", 64))
                .await
        });
        tokio::time::sleep(Duration::from_millis(100)).await;
        let waited = at_the_door
            .complete(CompletionRequest::greedy("And now?", 64))
            .await;
        assert!(
            refused.await.expect("task").is_err(),
            "PAST ITS TIME: the request sent again was given the whole time of the cell anew"
        );
        assert!(
            waited.is_err(),
            "PAST ITS TIME: the wait at the door was not taken from the time of the cell"
        );
        assert!(
            began.elapsed() < Duration::from_millis(2450),
            "{:?}: neither had more than its two seconds",
            began.elapsed()
        );
    }

    #[tokio::test(flavor = "multi_thread", worker_threads = 4)]
    async fn requests_that_waited_together_are_not_sent_together() {
        // One request is told one second; eight more arrive meanwhile and wait at the door.
        // When the second is over they are sent each at a moment of its own, within a
        // quarter more: not nine requests in the same instant to a service that had just
        // said it was asked too fast.
        let listener = TcpListener::bind("127.0.0.1:0").await.expect("bind");
        let address = listener.local_addr().expect("addr").to_string();
        let arrived = std::sync::Arc::new(std::sync::Mutex::new(Vec::new()));
        let noted = std::sync::Arc::clone(&arrived);
        tokio::spawn(async move {
            let mut first = true;
            while let Ok((mut socket, _)) = listener.accept().await {
                let refused = std::mem::take(&mut first);
                let noted = std::sync::Arc::clone(&noted);
                tokio::spawn(async move {
                    let mut buffer = vec![0_u8; 8192];
                    let _ = socket.read(&mut buffer).await;
                    let (status, header, payload) = if refused {
                        ("429 Too Many Requests", "Retry-After: 1\r\n", THROTTLED)
                    } else {
                        noted.lock().expect("lock").push(std::time::Instant::now());
                        ("200 OK", "", ANSWERED)
                    };
                    let response = format!(
                        "HTTP/1.1 {status}\r\nContent-Type: application/json\r\n{header}\
                         Content-Length: {}\r\nConnection: close\r\n\r\n{payload}",
                        payload.len()
                    );
                    let _ = socket.write_all(response.as_bytes()).await;
                    let _ = socket.shutdown().await;
                });
            }
        });
        let backend = remote(&address, Duration::from_secs(10));
        let began = std::time::Instant::now();
        let mut asked = vec![tokio::spawn({
            let backend = backend.clone();
            async move {
                backend
                    .complete(CompletionRequest::greedy("How long?", 64))
                    .await
            }
        })];
        tokio::time::sleep(Duration::from_millis(200)).await;
        for _ in 0..8 {
            let backend = backend.clone();
            asked.push(tokio::spawn(async move {
                backend
                    .complete(CompletionRequest::greedy("And now?", 64))
                    .await
            }));
        }
        for one in asked {
            assert_eq!(one.await.expect("task").expect("answered").text, "155");
        }
        let arrived = arrived.lock().expect("lock").clone();
        assert_eq!(arrived.len(), 9);
        let soonest = *arrived.iter().min().expect("nine");
        let latest = *arrived.iter().max().expect("nine");
        assert!(
            soonest.duration_since(began) >= Duration::from_millis(990),
            "HAMMERED: sent before the second the service asked for was over"
        );
        assert!(
            latest.duration_since(began) <= Duration::from_millis(1250 + 400),
            "more than a quarter more: {:?}",
            latest.duration_since(began)
        );
        assert!(
            latest.duration_since(soonest) >= Duration::from_millis(25),
            "A HERD: nine requests that waited together were sent within {:?} of each other",
            latest.duration_since(soonest)
        );
    }

    #[tokio::test]
    async fn a_wait_no_clock_can_hold_is_a_failure_like_any_other() {
        // As many seconds as a number can say: the request fails as one that cannot wait, the
        // task that sent it goes on, and the next request is not sent for a while.
        let (address, sent) = serve_script(vec![
            ("429 Too Many Requests", NO_CLOCK, THROTTLED),
            ("200 OK", "", ANSWERED),
        ])
        .await;
        let backend = remote(&address, Duration::from_secs(5));
        let first = backend
            .complete(CompletionRequest::greedy("How long?", 64))
            .await
            .expect_err("PANICKED OR WAITED: the wait does not fit any time");
        assert!(
            matches!(first, BackendError::Engine { status: 429, .. }),
            "{first}"
        );
        let second = backend
            .complete(CompletionRequest::greedy("And now?", 64))
            .await
            .expect_err("the service is left alone");
        assert!(
            matches!(&second, BackendError::Engine { status: 429, body } if body.contains("was not sent")),
            "{second}"
        );
        assert_eq!(sent.load(std::sync::atomic::Ordering::SeqCst), 1);
    }

    #[tokio::test]
    async fn a_service_is_not_left_alone_on_its_word_for_longer_than_a_minute() {
        let backend = remote("127.0.0.1:9", Duration::from_secs(5));
        let now = tokio::time::Instant::now();
        backend.hold_for(Duration::from_secs(86_400));
        let held = backend.not_before.lock().expect("lock").expect("held");
        assert!(
            held <= tokio::time::Instant::now() + LONGEST_HOLD,
            "OBEYED FOR HOURS: {:?}",
            held.duration_since(now)
        );
        assert!(held >= now + LONGEST_HOLD.saturating_sub(Duration::from_secs(1)));
        // And a shorter word after a longer one does not bring the moment nearer.
        backend.hold_for(Duration::from_secs(1));
        assert_eq!(
            backend.not_before.lock().expect("lock").expect("held"),
            held
        );
        // Nor does a wait no clock can hold end the task that was told it.
        backend.hold_for(Duration::MAX);
        let held = backend.not_before.lock().expect("lock").expect("held");
        assert!(held <= tokio::time::Instant::now() + LONGEST_HOLD);
    }

    #[test]
    fn an_answer_of_nothing_is_told_by_what_this_client_writes_and_by_nothing_like_it() {
        let own = an_answer_of_nothing(256);
        assert!(is_an_answer_of_nothing(&own));
        let BackendError::Engine { status, body } = own else {
            panic!("an engine failure");
        };
        assert_eq!(status, 502);
        assert_eq!(
            body,
            "the model used its 256 tokens and did not answer: ask with more room (max_tokens)",
            "the words a judge of an exam reads"
        );
        let engine = |status: u16, body: &str| BackendError::Engine {
            status,
            body: body.to_owned(),
        };
        // Another status, the words inside something else, no count, or another failure.
        assert!(!is_an_answer_of_nothing(&engine(500, &body)));
        assert!(!is_an_answer_of_nothing(&engine(429, &body)));
        assert!(!is_an_answer_of_nothing(&engine(
            502,
            &format!("upstream said: {body}")
        )));
        assert!(!is_an_answer_of_nothing(&engine(
            502,
            "the model used its tokens and did not answer"
        )));
        assert!(!is_an_answer_of_nothing(&engine(
            502,
            "the model used its 256 tokens"
        )));
        assert!(!is_an_answer_of_nothing(&BackendError::Transport(
            body.clone()
        )));
        assert!(!is_an_answer_of_nothing(&BackendError::Protocol(body)));
    }

    #[test]
    fn a_busy_answer_is_one_of_those_a_request_is_sent_again_for_and_nothing_else() {
        let engine = |status: u16| BackendError::Engine {
            status,
            body: "rate limit reached".to_owned(),
        };
        for status in ASKED_AGAIN_ON {
            assert!(is_a_busy_answer(&engine(status)), "{status}");
        }
        for status in [400, 401, 404, 408, 500, 502, 504] {
            assert!(!is_a_busy_answer(&engine(status)), "SAID BUSY: {status}");
        }
        // The number in the words of another failure is not the status of a service.
        assert!(!is_a_busy_answer(&BackendError::Transport(
            "429".to_owned()
        )));
        assert!(!is_a_busy_answer(&BackendError::Protocol("503".to_owned())));
        assert!(!is_a_busy_answer(&an_answer_of_nothing(429)));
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
