//! Motor en memoria: determinista, sin red y sin motor instalado.
//!
//! # Para qué sirve
//!
//! Para que el pipeline heterogéneo se pueda probar **de punta a punta** sin instalar `vLLM`
//! ni descargar pesos. No es un *stub* que finge: genera texto por una regla explícita y
//! reproducible, cuenta tokens y responde a `health` como los demás. Lo que no hace es
//! inferencia de verdad, y por eso [`BackendKind::needs_external_engine`] devuelve `false`
//! para él: un informe que lo cuente como motor real mentiría.

use std::time::Duration;

use async_trait::async_trait;

use super::{BackendError, BackendKind, CompletionRequest, CompletionResponse, InferenceBackend};

/// Motor determinista en memoria.
#[derive(Debug, Clone)]
pub struct MockBackend {
    name: String,
    latency: Duration,
    fail: bool,
}

impl MockBackend {
    /// Motor que responde siempre bien y sin latencia.
    #[must_use]
    pub fn new(name: impl Into<String>) -> Self {
        Self {
            name: name.into(),
            latency: Duration::ZERO,
            fail: false,
        }
    }

    /// Añade una latencia simulada por token.
    #[must_use]
    pub const fn with_latency(mut self, latency: Duration) -> Self {
        self.latency = latency;
        self
    }

    /// Hace que el motor falle, para probar los caminos de error de quien lo llama.
    #[must_use]
    pub const fn failing(mut self) -> Self {
        self.fail = true;
        self
    }
}

#[async_trait]
impl InferenceBackend for MockBackend {
    fn kind(&self) -> BackendKind {
        BackendKind::Mock
    }

    fn endpoint(&self) -> &str {
        &self.name
    }

    async fn complete(
        &self,
        request: CompletionRequest,
    ) -> Result<CompletionResponse, BackendError> {
        if self.fail {
            return Err(BackendError::Transport(format!(
                "el motor {} está configurado para fallar",
                self.name
            )));
        }
        // Regla determinista: tantos tokens como `min(max_tokens, palabras del prompt)`, cada
        // uno derivado del índice. Repetible y sin estado, que es lo que un test necesita.
        let words = request.prompt.split_whitespace().count().max(1);
        let tokens = u32::try_from(words)
            .unwrap_or(u32::MAX)
            .min(request.max_tokens);
        let text = (0..tokens)
            .map(|index| format!("t{index}"))
            .collect::<Vec<_>>()
            .join(" ");
        if !self.latency.is_zero() {
            tokio::time::sleep(self.latency * tokens).await;
        }
        Ok(CompletionResponse {
            text,
            tokens: Some(tokens),
            latency_ms: Some(self.latency.as_secs_f64() * 1000.0 * f64::from(tokens)),
            backend: BackendKind::Mock,
            // The mock computes no probability, and says so instead of inventing one.
            confianza: None,
            output: None,
        })
    }

    async fn health(&self) -> Result<(), BackendError> {
        if self.fail {
            Err(BackendError::Transport(format!(
                "el motor {} no responde",
                self.name
            )))
        } else {
            Ok(())
        }
    }
}

#[cfg(test)]
mod tests {
    #![allow(clippy::unwrap_used, clippy::expect_used)]

    use super::*;

    #[tokio::test]
    async fn the_mock_is_deterministic() {
        let backend = MockBackend::new("memoria");
        let first = backend
            .complete(CompletionRequest::greedy("uno dos tres", 8))
            .await
            .expect("respuesta");
        let second = backend
            .complete(CompletionRequest::greedy("uno dos tres", 8))
            .await
            .expect("respuesta");
        assert_eq!(first, second);
        assert_eq!(first.tokens, Some(3));
    }

    #[tokio::test]
    async fn the_token_limit_is_respected() {
        let backend = MockBackend::new("memoria");
        let response = backend
            .complete(CompletionRequest::greedy("a b c d e f g", 2))
            .await
            .expect("respuesta");
        assert_eq!(response.tokens, Some(2));
    }

    #[tokio::test]
    async fn a_failing_mock_fails_on_both_paths() {
        let backend = MockBackend::new("roto").failing();
        assert!(backend.health().await.is_err());
        assert!(
            backend
                .complete(CompletionRequest::greedy("x", 1))
                .await
                .is_err()
        );
    }

    #[test]
    fn the_mock_does_not_claim_to_be_a_real_engine() {
        assert!(!BackendKind::Mock.needs_external_engine());
        assert!(BackendKind::LlamaCpp.needs_external_engine());
    }
}
