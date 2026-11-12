//! Adaptador de `llama.cpp` (servidor HTTP, ruta `/completion`).

use std::time::Duration;

use async_trait::async_trait;
use serde::Deserialize;

use super::http::{Endpoint, get, post_json};
use super::{BackendError, BackendKind, CompletionRequest, CompletionResponse, InferenceBackend};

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
        let sistema = request.system.as_deref().unwrap_or_default();
        let mut body = serde_json::json!({
            "messages": [
                { "role": "system", "content": sistema },
                { "role": "user", "content": request.prompt },
            ],
            "max_tokens": request.max_tokens,
            "temperature": request.temperature,
            "stream": false,
        });
        if let Some(seed) = request.seed {
            body["seed"] = serde_json::json!(seed);
        }
        let response = post_json(&self.endpoint_de_chat(), &body.to_string(), self.timeout).await?;
        if !response.is_success() {
            return Err(BackendError::Engine {
                status: response.status,
                body: response.body,
            });
        }
        let parsed: ChatResponse = serde_json::from_str(&response.body).map_err(|error| {
            BackendError::Protocol(format!("respuesta de chat de llama.cpp: {error}"))
        })?;
        let text = parsed
            .choices
            .first()
            .map(|eleccion| eleccion.message.content.clone())
            .unwrap_or_default();
        let tokens = parsed.usage.as_ref().and_then(|uso| uso.completion_tokens);
        // `llama-server` no publica `timings` en el dialecto de chat; el reloj lo pone quien llama.
        Ok(CompletionResponse {
            text,
            tokens,
            latency_ms: None,
            backend: BackendKind::LlamaCpp,
        })
    }
}

#[derive(Debug, Deserialize)]
struct LlamaResponse {
    #[serde(default)]
    content: String,
    #[serde(default)]
    timings: Option<LlamaTimings>,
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
        if let Some(seed) = request.seed {
            body["seed"] = serde_json::json!(seed);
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
        let timings = parsed.timings;
        Ok(CompletionResponse {
            text: parsed.content,
            tokens: timings.as_ref().and_then(|value| value.predicted_n),
            latency_ms: timings.as_ref().and_then(|value| value.predicted_ms),
            backend: BackendKind::LlamaCpp,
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
