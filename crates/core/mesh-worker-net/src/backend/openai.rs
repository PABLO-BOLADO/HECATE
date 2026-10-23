//! Dialecto compatible con OpenAI, compartido por `vLLM` y `MLC-LLM`.

use std::time::Duration;

use async_trait::async_trait;
use serde::Deserialize;

use super::http::{Endpoint, post_json};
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
        })
    }

    fn payload(&self, request: &CompletionRequest) -> serde_json::Value {
        let mut body = if self.chat {
            serde_json::json!({
                "model": self.model,
                "messages": [{ "role": "user", "content": request.prompt }],
                "max_tokens": request.max_tokens,
                "temperature": request.temperature,
            })
        } else {
            serde_json::json!({
                "model": self.model,
                "prompt": request.prompt,
                "max_tokens": request.max_tokens,
                "temperature": request.temperature,
            })
        };
        if let Some(seed) = request.seed {
            body["seed"] = serde_json::json!(seed);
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
        let body = self.payload(&request);
        let response = post_json(&self.endpoint, &body.to_string(), self.timeout).await?;
        if !response.is_success() {
            return Err(BackendError::Engine {
                status: response.status,
                body: response.body,
            });
        }
        let parsed: OpenAiResponse = serde_json::from_str(&response.body).map_err(|error| {
            BackendError::Protocol(format!("respuesta de {}: {error}", self.kind.as_str()))
        })?;
        let choice = parsed.choices.into_iter().next().ok_or_else(|| {
            BackendError::Protocol(format!("{} no devolvió ninguna opción", self.kind.as_str()))
        })?;
        let text = choice
            .message
            .map(|message| message.content)
            .or(choice.text)
            .unwrap_or_default();
        Ok(CompletionResponse {
            text,
            tokens: parsed.usage.and_then(|usage| usage.completion_tokens),
            // El dialecto OpenAI no informa de la latencia de generación; medirla aquí sería
            // medir también la red y el encolado del motor, que no es lo que dice el campo.
            latency_ms: None,
            backend: self.kind,
        })
    }

    async fn health(&self) -> Result<(), BackendError> {
        let mut endpoint = self.endpoint.clone();
        endpoint.path = String::from("/v1/models");
        let response = post_json(&endpoint, "{}", self.timeout).await?;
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
}
