//! Cliente gRPC de la telomerasa: recolección, fusión y reparto de adaptadores.
//!
//! El orquestador usa este cliente en la **ruta fría** del Pilar C:
//!
//! 1. [`Telomerase::extract`] en cada nodo autónomo.
//! 2. [`Telomerase::merge`] una vez, en el nodo designado como fusionador.
//! 3. [`Telomerase::apply`] en cada nodo.
//!
//! Nada de esto ocurre dentro de una petición de inferencia: se ejecuta cada
//! `merge_interval`, y un fallo en la recolección no degrada el servicio, solo retrasa
//! una ronda de integración.

use std::sync::Arc;
use std::time::Duration;

use mesh_proto::{
    AdapterPayload, ApplyRequest, ApplyResponse, ExtractRequest, MergeRequest, StatsRequest,
    TelomeraseClient, TelomeraseStats,
};
use tokio::sync::RwLock;
use tonic::transport::{Channel, Endpoint};

use crate::error::WorkerError;

/// Cliente de telomerasa con reconexión perezosa.
///
/// Igual que el cliente del plano de datos: el canal HTTP/2 se reutiliza y solo se
/// reabre si se rompe, porque la telomerasa se llama en ráfagas (una por nodo y ronda).
#[derive(Debug, Clone)]
pub struct Telomerase {
    endpoint: String,
    timeout: Duration,
    channel: Arc<RwLock<Option<TelomeraseClient<Channel>>>>,
}

impl Telomerase {
    /// Crea el cliente. No abre conexión hasta la primera llamada.
    ///
    /// # Errors
    /// Devuelve [`WorkerError::Config`] si la URL no es un endpoint gRPC válido.
    pub fn new(endpoint: impl Into<String>, timeout: Duration) -> Result<Self, WorkerError> {
        let endpoint = endpoint.into();
        let parsed = Endpoint::from_shared(endpoint.clone()).map_err(|err| {
            WorkerError::Config(format!("endpoint gRPC inválido {endpoint}: {err}"))
        })?;
        let uri = parsed.uri();
        let scheme_ok = matches!(uri.scheme_str(), Some("http" | "https"));
        if !scheme_ok || uri.host().is_none() {
            return Err(WorkerError::Config(format!(
                "endpoint gRPC inválido {endpoint}: se espera http://host:puerto"
            )));
        }
        Ok(Self {
            endpoint,
            timeout,
            channel: Arc::new(RwLock::new(None)),
        })
    }

    /// Endpoint configurado.
    #[must_use]
    pub fn endpoint(&self) -> &str {
        &self.endpoint
    }

    /// Obtiene un canal conectado, creándolo si hace falta.
    ///
    /// Mismo patrón que [`crate::DataPlane::connect`]: `RwLock` porque casi todas las
    /// llamadas solo leen el canal ya creado, y el guard de lectura se suelta antes de
    /// pedir el de escritura (`RwLock` de tokio no es reentrante).
    ///
    /// # Errors
    /// Devuelve [`WorkerError::DataPlane`] si el nodo no acepta la conexión.
    pub async fn connect(&self) -> Result<TelomeraseClient<Channel>, WorkerError> {
        {
            let guard = self.channel.read().await;
            if let Some(client) = guard.as_ref() {
                return Ok(client.clone());
            }
        }
        let mut guard = self.channel.write().await;
        if let Some(client) = guard.as_ref() {
            return Ok(client.clone());
        }
        let channel = Endpoint::from_shared(self.endpoint.clone())
            .map_err(|err| WorkerError::Config(format!("endpoint gRPC inválido: {err}")))?
            .connect_timeout(self.timeout)
            .timeout(self.timeout)
            .tcp_nodelay(true)
            .connect()
            .await
            .map_err(|err| {
                WorkerError::DataPlane(format!("no se pudo conectar a {}: {err}", self.endpoint))
            })?;
        let client = TelomeraseClient::new(channel);
        *guard = Some(client.clone());
        Ok(client)
    }

    /// Descarta el canal para forzar reconexión.
    pub async fn reset(&self) {
        *self.channel.write().await = None;
    }

    /// Pide el adaptador local de un nodo.
    ///
    /// # Errors
    /// Devuelve [`WorkerError::DataPlane`] si el nodo no tiene telomerasa
    /// (`FAILED_PRECONDITION`) o no responde.
    pub async fn extract(&self, adapter_id: &str) -> Result<AdapterPayload, WorkerError> {
        let mut client = self.connect().await?;
        match client
            .extract(ExtractRequest {
                adapter_id: adapter_id.to_owned(),
            })
            .await
        {
            Ok(response) => Ok(response.into_inner()),
            Err(status) => {
                if status.code() == tonic::Code::Unavailable {
                    self.reset().await;
                }
                Err(WorkerError::DataPlane(format!(
                    "{:?}: {}",
                    status.code(),
                    status.message()
                )))
            }
        }
    }

    /// Fusiona los payloads y devuelve el adaptador colectivo.
    ///
    /// # Errors
    /// Devuelve [`WorkerError::DataPlane`] si no hay payloads o son incompatibles.
    pub async fn merge(
        &self,
        payloads: Vec<AdapterPayload>,
        adapter_id: &str,
    ) -> Result<AdapterPayload, WorkerError> {
        let mut client = self.connect().await?;
        client
            .merge(MergeRequest {
                payloads,
                adapter_id: adapter_id.to_owned(),
            })
            .await
            .map(tonic::Response::into_inner)
            .map_err(|status| {
                WorkerError::DataPlane(format!("{:?}: {}", status.code(), status.message()))
            })
    }

    /// Inyecta un adaptador fusionado en un nodo.
    ///
    /// # Errors
    /// Devuelve [`WorkerError::DataPlane`] si el nodo no lo acepta.
    pub async fn apply(
        &self,
        payload: AdapterPayload,
        scope: &str,
    ) -> Result<ApplyResponse, WorkerError> {
        let mut client = self.connect().await?;
        client
            .apply(ApplyRequest {
                payload: Some(payload),
                scope: scope.to_owned(),
            })
            .await
            .map(tonic::Response::into_inner)
            .map_err(|status| {
                WorkerError::DataPlane(format!("{:?}: {}", status.code(), status.message()))
            })
    }

    /// Consulta los contadores del subsistema.
    ///
    /// # Errors
    /// Devuelve [`WorkerError::DataPlane`] si no responde.
    pub async fn stats(&self) -> Result<TelomeraseStats, WorkerError> {
        let mut client = self.connect().await?;
        client
            .stats(StatsRequest {})
            .await
            .map(tonic::Response::into_inner)
            .map_err(|status| {
                WorkerError::DataPlane(format!("{:?}: {}", status.code(), status.message()))
            })
    }
}

#[cfg(test)]
mod tests {
    #![allow(clippy::unwrap_used, clippy::expect_used)]

    use super::*;

    #[test]
    fn rejects_invalid_endpoint() {
        let result = Telomerase::new("sin-esquema", Duration::from_millis(10));
        assert!(matches!(result, Err(WorkerError::Config(_))));
        let result = Telomerase::new("http://", Duration::from_millis(10));
        assert!(matches!(result, Err(WorkerError::Config(_))));
    }

    #[test]
    fn keeps_endpoint() {
        let client =
            Telomerase::new("http://127.0.0.1:50051", Duration::from_secs(1)).expect("válido");
        assert_eq!(client.endpoint(), "http://127.0.0.1:50051");
    }
}
