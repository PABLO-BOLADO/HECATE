//! `vLLM`: API compatible con OpenAI, ruta `/v1/completions`.
//!
//! `vLLM` es el motor que interesa cuando hay una tarjeta con VRAM de sobra: su *batching*
//! continuo mantiene la GPU ocupada con varias peticiones a la vez. Se integra por su API, no
//! reescribiendo su planificador.

use std::time::Duration;

use async_trait::async_trait;

use super::openai::{COMPLETIONS_PATH, OpenAiCompatible};
use super::{BackendError, BackendKind, CompletionRequest, CompletionResponse, InferenceBackend};

/// Cliente de un servidor `vLLM`.
#[derive(Debug, Clone)]
pub struct Vllm {
    inner: OpenAiCompatible,
}

impl Vllm {
    /// Construye el cliente contra un endpoint `http://host:puerto`.
    ///
    /// # Errors
    /// Devuelve [`BackendError::Config`] si la URL no es válida.
    pub fn new(url: &str, timeout: Duration) -> Result<Self, BackendError> {
        Self::with_model(url, "ncm-base", timeout)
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
            inner: OpenAiCompatible::new(
                BackendKind::Vllm,
                url,
                COMPLETIONS_PATH,
                false,
                model,
                timeout,
            )?,
        })
    }
}

#[async_trait]
impl InferenceBackend for Vllm {
    fn kind(&self) -> BackendKind {
        BackendKind::Vllm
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
    fn the_route_is_the_openai_one() {
        let backend = Vllm::new("http://127.0.0.1:8000", Duration::from_secs(1)).expect("url");
        assert_eq!(backend.kind(), BackendKind::Vllm);
        assert!(backend.kind().needs_external_engine());
    }
}
