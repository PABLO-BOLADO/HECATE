//! Adaptador de `llama.cpp` (servidor HTTP, ruta `/completion`).

use std::time::Duration;

use async_trait::async_trait;
use serde::Deserialize;

use super::http::{Endpoint, get, post_json, post_json_events};
use super::{
    BackendError, BackendKind, CompletionRequest, CompletionResponse, InferenceBackend,
    confianza_de_logprobs,
};

/// Cliente del servidor de `llama.cpp`.
///
/// `llama.cpp` no habla el dialecto de OpenAI: su ruta es `/completion`, el campo de entrada
/// se llama `prompt` y el de salida `content`, y los tiempos vienen en un objeto `timings` con
/// milisegundos ya calculados. Traducir eso es todo lo que hace este adaptador.
#[derive(Debug, Clone)]
pub struct LlamaCpp {
    endpoint: Endpoint,
    url: String,
    timeout: Duration,
}

impl LlamaCpp {
    /// Construye el adaptador contra un endpoint `http://host:puerto`.
    ///
    /// # Errors
    /// Devuelve [`BackendError::Config`] si la URL no es válida o apunta a otra ruta.
    pub fn new(url: &str, timeout: Duration) -> Result<Self, BackendError> {
        let mut endpoint = Endpoint::parse(url)?;
        if endpoint.path == "/" {
            endpoint.path = String::from("/completion");
        }
        Ok(Self {
            endpoint,
            url: url.to_owned(),
            timeout,
        })
    }

    /// Ruta HTTP resuelta, para diagnóstico.
    #[must_use]
    pub fn route(&self) -> &str {
        &self.endpoint.path
    }

    /// La ruta de chat del mismo servidor, derivada de la de continuación.
    ///
    /// `llama-server` sirve las dos cosas en el mismo puerto: `/completion` continúa texto y
    /// `/v1/chat/completions` aplica la **plantilla de chat del modelo**. El endpoint del adaptador
    /// apunta a la primera, así que aquí se cambia sólo el camino y se conserva host y puerto.
    fn endpoint_de_chat(&self) -> Endpoint {
        let mut endpoint = self.endpoint.clone();
        endpoint.path = String::from("/v1/chat/completions");
        endpoint
    }

    /// Pide la respuesta con la plantilla de chat del modelo (R149).
    ///
    /// # Por qué esto no es «prepender la instrucción al `prompt`»
    ///
    /// Medido en la ronda 92: anteponer el texto al `prompt` y mandarlo a `/completion` **empeora**
    /// el resultado — el modelo gasta el tope de tokens repitiendo la última frase de la
    /// instrucción. Lo que hace que conteste es que la petición llegue como una **conversación**: la
    /// plantilla del modelo inserta los turnos y el modelo sabe que le toca responder. La medición
    /// manda sobre el enunciado del ticket, que sugería lo otro.
    async fn complete_con_plantilla(
        &self,
        request: &CompletionRequest,
    ) -> Result<CompletionResponse, BackendError> {
        // A request about an image may come without a system instruction; an empty system turn
        // is not sent, because some templates of vision models reject one.
        let mut mensajes = Vec::with_capacity(2);
        if let Some(sistema) = request.system.as_deref() {
            mensajes.push(serde_json::json!({ "role": "system", "content": sistema }));
        }
        mensajes.push(serde_json::json!({
            "role": "user",
            "content": super::user_content(&request.prompt, &request.images),
        }));
        let mut body = serde_json::json!({
            "messages": mensajes,
            "max_tokens": request.max_tokens,
            "temperature": request.temperature,
            "stream": false,
        });
        // The probability of what the engine writes (prompt 102-bis). `logprobs` makes the
        // server attach, to each generated token, its log-probability; `top_logprobs: 1` is
        // the smallest list it accepts, and only the chosen token is read. This changes the
        // **request**, not the messages: the system instruction is untouched (R149). Asked
        // unless the caller said nobody reads it: `top_logprobs: 0` returns none at all.
        if !request.without_confidence {
            body["logprobs"] = serde_json::json!(true);
            body["top_logprobs"] = serde_json::json!(1);
        }
        if let Some(seed) = request.seed {
            body["seed"] = serde_json::json!(seed);
        }
        if !request.stop.is_empty() {
            body["stop"] = serde_json::json!(request.stop);
        }
        let response = post_json(&self.endpoint_de_chat(), &body.to_string(), self.timeout).await?;
        if !response.is_success() {
            return Err(BackendError::Engine {
                status: response.status,
                body: response.body,
            });
        }
        whole_chat_answer(&response.body)
    }
}

/// A whole answer in the chat dialect, as the engine wrote its body.
fn whole_chat_answer(body: &str) -> Result<CompletionResponse, BackendError> {
    let parsed: ChatResponse = serde_json::from_str(body).map_err(|error| {
        BackendError::Protocol(format!("respuesta de chat de llama.cpp: {error}"))
    })?;
    let eleccion = parsed.choices.first();
    let text = eleccion
        .map(|eleccion| eleccion.message.content.clone())
        .unwrap_or_default();
    let confianza = eleccion
        .and_then(|eleccion| eleccion.logprobs.as_ref())
        .and_then(|logprobs| {
            let valores: Vec<f64> = logprobs.content.iter().map(|token| token.logprob).collect();
            confianza_de_logprobs(&valores)
        });
    let tokens = parsed.usage.as_ref().and_then(|uso| uso.completion_tokens);
    // `llama-server` no publica `timings` en el dialecto de chat; el reloj lo pone quien llama.
    Ok(CompletionResponse {
        text,
        tokens,
        latency_ms: None,
        backend: BackendKind::LlamaCpp,
        confianza,
        output: None,
    })
}

#[derive(Debug, Deserialize)]
struct LlamaResponse {
    #[serde(default)]
    content: String,
    #[serde(default)]
    timings: Option<LlamaTimings>,
    /// One entry per generated token, present when the request carried `n_probs`.
    #[serde(default)]
    completion_probabilities: Vec<ProbabilidadDeToken>,
}

/// The probability of one generated token on `/completion`.
///
/// `llama-server` has published this in two shapes. The current one gives the chosen token's
/// `logprob` directly. The older one gives the token as `content` and a list `probs` of the most
/// likely candidates, each with its `tok_str` and its linear `prob`. Both are read; nothing else
/// is assumed.
#[derive(Debug, Deserialize)]
struct ProbabilidadDeToken {
    #[serde(default)]
    logprob: Option<f64>,
    #[serde(default)]
    content: Option<String>,
    #[serde(default)]
    probs: Vec<Candidato>,
}

#[derive(Debug, Deserialize)]
struct Candidato {
    #[serde(default)]
    tok_str: Option<String>,
    #[serde(default)]
    prob: Option<f64>,
}

impl ProbabilidadDeToken {
    /// The log-probability of the token the engine **chose**, if the reply lets it be known.
    ///
    /// In the older shape the chosen token is looked up among the candidates by its text. If it
    /// is not there —with sampling the engine may pick a token outside the list it was asked
    /// for— the answer is `None`: the probability of another token is not this token's.
    fn logprob_del_elegido(&self) -> Option<f64> {
        if let Some(valor) = self.logprob {
            return Some(valor);
        }
        let elegido = self.content.as_deref()?;
        self.probs
            .iter()
            .find(|candidato| candidato.tok_str.as_deref() == Some(elegido))
            .and_then(|candidato| candidato.prob)
            .filter(|prob| *prob > 0.0)
            .map(f64::ln)
    }
}

/// The confidence of a `/completion` reply: `None` unless **every** token's probability is known.
fn confianza_de_continuacion(tokens: &[ProbabilidadDeToken]) -> Option<f32> {
    let valores: Option<Vec<f64>> = tokens
        .iter()
        .map(ProbabilidadDeToken::logprob_del_elegido)
        .collect();
    confianza_de_logprobs(&valores?)
}

#[derive(Debug, Deserialize)]
struct LlamaTimings {
    #[serde(default)]
    predicted_n: Option<u32>,
    #[serde(default)]
    predicted_ms: Option<f64>,
}

/// Respuesta del dialecto de chat de `llama-server` (`/v1/chat/completions`).
///
/// Los campos son opcionales todos: el servidor devuelve `usage` sólo si se le pide, y una
/// respuesta sin `usage` no es un error — es una respuesta sin recuento de tokens, que es distinto.
/// Tratar la falta de `usage` como fallo obligaría a pedir siempre lo que a veces no hace falta.
#[derive(Debug, Deserialize)]
struct ChatResponse {
    #[serde(default)]
    choices: Vec<ChatChoice>,
    #[serde(default)]
    usage: Option<ChatUsage>,
}

#[derive(Debug, Deserialize)]
struct ChatChoice {
    message: ChatMessage,
    /// Present when the request carried `logprobs: true`.
    #[serde(default)]
    logprobs: Option<ChatLogprobs>,
}

/// `choices[].logprobs` of the chat dialect: one entry per generated token.
#[derive(Debug, Deserialize)]
struct ChatLogprobs {
    #[serde(default)]
    content: Vec<ChatLogprob>,
}

#[derive(Debug, Deserialize)]
struct ChatLogprob {
    logprob: f64,
}

#[derive(Debug, Deserialize)]
struct ChatMessage {
    #[serde(default)]
    content: String,
}

#[derive(Debug, Deserialize)]
struct ChatUsage {
    #[serde(default)]
    completion_tokens: Option<u32>,
}

#[async_trait]
impl InferenceBackend for LlamaCpp {
    fn kind(&self) -> BackendKind {
        BackendKind::LlamaCpp
    }

    fn endpoint(&self) -> &str {
        &self.url
    }

    /// The chat request with `stream: true`: every piece the engine writes goes through
    /// `pieces` when it is written. A request that does not go by the chat template, or an
    /// engine behind TLS, is answered whole.
    async fn complete_streaming(
        &self,
        request: CompletionRequest,
        pieces: tokio::sync::mpsc::UnboundedSender<String>,
    ) -> Result<CompletionResponse, BackendError> {
        if !request.pide_plantilla_de_chat() || self.endpoint.tls {
            let response = self.complete(request).await?;
            if !response.text.is_empty() {
                let _ = pieces.send(response.text.clone());
            }
            return Ok(response);
        }
        let mut mensajes = Vec::with_capacity(2);
        if let Some(sistema) = request.system.as_deref() {
            mensajes.push(serde_json::json!({ "role": "system", "content": sistema }));
        }
        mensajes.push(serde_json::json!({
            "role": "user",
            "content": super::user_content(&request.prompt, &request.images),
        }));
        let mut body = serde_json::json!({
            "messages": mensajes,
            "max_tokens": request.max_tokens,
            "temperature": request.temperature,
            "stream": true,
        });
        if request.without_confidence {
            // Without probabilities there is nothing to count the tokens by, and an event of
            // text is not a token. The engine is asked to say how many it wrote, by the
            // standard name of that request; one that does not say leaves the count unknown.
            body["stream_options"] = serde_json::json!({ "include_usage": true });
        } else {
            body["logprobs"] = serde_json::json!(true);
            body["top_logprobs"] = serde_json::json!(1);
        }
        if let Some(seed) = request.seed {
            body["seed"] = serde_json::json!(seed);
        }
        if !request.stop.is_empty() {
            body["stop"] = serde_json::json!(request.stop);
        }
        let mut text = String::new();
        let mut logprobs: Vec<f64> = Vec::new();
        let mut counted: Option<u32> = None;
        let mut on_event =
            |event: &str| {
                let Ok(chunk) = serde_json::from_str::<serde_json::Value>(event) else {
                    return;
                };
                if let Some(piece) = chunk
                    .pointer("/choices/0/delta/content")
                    .and_then(serde_json::Value::as_str)
                    .filter(|piece| !piece.is_empty())
                {
                    text.push_str(piece);
                    let _ = pieces.send(piece.to_owned());
                }
                if let Some(tokens) = chunk
                    .pointer("/choices/0/logprobs/content")
                    .and_then(serde_json::Value::as_array)
                {
                    logprobs.extend(tokens.iter().filter_map(|token| {
                        token.get("logprob").and_then(serde_json::Value::as_f64)
                    }));
                }
                if let Some(tokens) = chunk
                    .pointer("/usage/completion_tokens")
                    .and_then(serde_json::Value::as_u64)
                {
                    counted = u32::try_from(tokens).ok();
                }
            };
        let response = post_json_events(
            &self.endpoint_de_chat(),
            &body.to_string(),
            self.timeout,
            &mut on_event,
        )
        .await?;
        if !response.is_success() {
            return Err(BackendError::Engine {
                status: response.status,
                body: response.body,
            });
        }
        if !response.body.is_empty() {
            // Asked for a stream, the engine answered whole (the transport returns such a
            // reply with its body and calls nothing): it is the answer, in one piece.
            let whole = whole_chat_answer(&response.body)?;
            if !whole.text.is_empty() {
                let _ = pieces.send(whole.text.clone());
            }
            return Ok(whole);
        }
        let tokens = counted.or_else(|| u32::try_from(logprobs.len()).ok().filter(|n| *n > 0));
        Ok(CompletionResponse {
            text,
            tokens,
            latency_ms: None,
            backend: BackendKind::LlamaCpp,
            confianza: confianza_de_logprobs(&logprobs),
            output: None,
        })
    }

    async fn complete(
        &self,
        request: CompletionRequest,
    ) -> Result<CompletionResponse, BackendError> {
        if request.pide_plantilla_de_chat() {
            return self.complete_con_plantilla(&request).await;
        }
        let mut body = serde_json::json!({
            "prompt": request.prompt,
            "n_predict": request.max_tokens,
            "temperature": request.temperature,
            "stream": false,
        });
        // The `/completion` name of the same request: the probability of each generated
        // token. One candidate is enough, only the chosen token is read.
        if !request.without_confidence {
            body["n_probs"] = serde_json::json!(1);
        }
        if let Some(seed) = request.seed {
            body["seed"] = serde_json::json!(seed);
        }
        if !request.stop.is_empty() {
            body["stop"] = serde_json::json!(request.stop);
        }
        let response = post_json(&self.endpoint, &body.to_string(), self.timeout).await?;
        if !response.is_success() {
            return Err(BackendError::Engine {
                status: response.status,
                body: response.body,
            });
        }
        let parsed: LlamaResponse = serde_json::from_str(&response.body)
            .map_err(|error| BackendError::Protocol(format!("respuesta de llama.cpp: {error}")))?;
        let confianza = confianza_de_continuacion(&parsed.completion_probabilities);
        let timings = parsed.timings;
        Ok(CompletionResponse {
            text: parsed.content,
            tokens: timings.as_ref().and_then(|value| value.predicted_n),
            latency_ms: timings.as_ref().and_then(|value| value.predicted_ms),
            backend: BackendKind::LlamaCpp,
            confianza,
            output: None,
        })
    }

    async fn health(&self) -> Result<(), BackendError> {
        // `/health` es la ruta que expone el servidor de `llama.cpp` desde 2024; devuelve
        // `{"status":"ok"}`. Se acepta cualquier 2xx sin mirar el cuerpo: lo que importa es
        // que haya alguien escuchando y hablando HTTP.
        //
        // **Se pide con GET, no con POST.** El servidor real contesta 404 a un POST en esta
        // ruta, y ese 404 es indistinguible de «motor ausente»: el nodo se declararía caído
        // estando sano. Lo detectó el test de integración contra el binario; el `mock` en
        // proceso aceptaba cualquier método y lo ocultaba.
        let mut endpoint = self.endpoint.clone();
        endpoint.path = String::from("/health");
        let response = get(&endpoint, self.timeout).await?;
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
    #![allow(clippy::unwrap_used, clippy::expect_used)]

    use super::*;
    use tokio::io::{AsyncReadExt, AsyncWriteExt};
    use tokio::net::TcpListener;

    async fn serve(body: &'static str, status: &'static str) -> String {
        let listener = TcpListener::bind("127.0.0.1:0").await.expect("bind");
        let address = listener.local_addr().expect("addr");
        tokio::spawn(async move {
            let (mut socket, _) = listener.accept().await.expect("accept");
            let mut buffer = vec![0_u8; 8192];
            let _ = socket.read(&mut buffer).await;
            let response = format!(
                "HTTP/1.1 {status}\r\nContent-Type: application/json\r\n\
                 Content-Length: {}\r\nConnection: close\r\n\r\n{body}",
                body.len()
            );
            let _ = socket.write_all(response.as_bytes()).await;
            let _ = socket.shutdown().await;
        });
        address.to_string()
    }

    #[tokio::test]
    async fn a_completion_is_translated() {
        let body = r#"{"content":"dos mas dos son cuatro","timings":{"predicted_n":6,"predicted_ms":42.5}}"#;
        let address = serve(body, "200 OK").await;
        let backend =
            LlamaCpp::new(&format!("http://{address}"), Duration::from_secs(5)).expect("endpoint");
        let response = backend
            .complete(CompletionRequest::greedy("dos mas dos", 16))
            .await
            .expect("respuesta");
        assert_eq!(response.text, "dos mas dos son cuatro");
        assert_eq!(response.tokens, Some(6));
        assert_eq!(response.latency_ms, Some(42.5));
        assert_eq!(response.backend, BackendKind::LlamaCpp);
    }

    #[tokio::test]
    async fn an_engine_error_is_not_swallowed() {
        let address = serve(r#"{"error":"modelo no cargado"}"#, "400 Bad Request").await;
        let backend =
            LlamaCpp::new(&format!("http://{address}"), Duration::from_secs(5)).expect("endpoint");
        let error = backend
            .complete(CompletionRequest::greedy("hola", 4))
            .await
            .unwrap_err();
        match error {
            BackendError::Engine { status, body } => {
                assert_eq!(status, 400);
                assert!(body.contains("modelo no cargado"));
            }
            other => panic!("se esperaba Engine, llegó {other:?}"),
        }
    }

    #[test]
    fn the_default_route_is_completion() {
        let backend =
            LlamaCpp::new("http://127.0.0.1:8080", Duration::from_secs(1)).expect("endpoint");
        assert_eq!(backend.route(), "/completion");
        let explicit = LlamaCpp::new("http://127.0.0.1:8080/completion", Duration::from_secs(1))
            .expect("endpoint");
        assert_eq!(explicit.route(), "/completion");
    }
}
