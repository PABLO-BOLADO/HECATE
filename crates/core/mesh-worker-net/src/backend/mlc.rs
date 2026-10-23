//! `MLC-LLM`: API compatible con OpenAI, ruta `/v1/chat/completions`.
//!
//! MLC compila el modelo para el backend nativo de cada plataforma —Vulkan, Metal, WebGPU,
//! NPU— y expone un servidor compatible con OpenAI. Es el motor que interesa en los nodos con
//! NPU, donde `vLLM` no entra.

use std::time::Duration;

use async_trait::async_trait;

use super::openai::{CHAT_PATH, OpenAiCompatible};
use super::{BackendError, BackendKind, CompletionRequest, CompletionResponse, InferenceBackend};

/// Cliente de un servidor `MLC-LLM`.
#[derive(Debug, Clone)]
pub struct Mlc {
    inner: OpenAiCompatible,
}

impl Mlc {
    /// Construye el cliente contra un endpoint `http://host:puerto`.
    ///
    /// # Errors
    /// Devuelve [`BackendError::Config`] si la URL no es válida.
    pub fn new(url: &str, timeout: Duration) -> Result<Self, BackendError> {
        Self::with_model(url, "ncm-chat", timeout)
    }

    /// Construye el cliente declarando qué modelo sirve el motor.
    ///
    /// # Errors
    /// Devuelve [`BackendError::Config`] si la URL no es válida.
    pub fn with_model(
        url: &str,
        model: impl Into<String>,
        timeout: Duration,
    ) -> Result<Self, BackendError> {
        Ok(Self {
            inner: OpenAiCompatible::new(BackendKind::Mlc, url, CHAT_PATH, true, model, timeout)?,
        })
    }
}

#[async_trait]
impl InferenceBackend for Mlc {
    fn kind(&self) -> BackendKind {
        BackendKind::Mlc
    }

    fn endpoint(&self) -> &str {
        self.inner.endpoint()
    }

    async fn complete(
        &self,
        request: CompletionRequest,
    ) -> Result<CompletionResponse, BackendError> {
        self.inner.complete(request).await
    }

    async fn health(&self) -> Result<(), BackendError> {
        self.inner.health().await
    }
}

#[cfg(test)]
mod tests {
    #![allow(clippy::unwrap_used, clippy::expect_used)]

    use super::*;

    #[test]
    fn mlc_declares_itself_as_external() {
        let backend = Mlc::new("http://127.0.0.1:8001", Duration::from_secs(1)).expect("url");
        assert_eq!(backend.kind(), BackendKind::Mlc);
        assert!(backend.kind().needs_external_engine());
    }
}
