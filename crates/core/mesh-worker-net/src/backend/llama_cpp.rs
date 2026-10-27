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
