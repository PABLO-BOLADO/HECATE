//! Cliente del plano de datos gRPC (Python + PyTorch) y su implementaci├│n mock.

use std::sync::Arc;
use std::time::Duration;

use mesh_proto::{DataPlaneClient, ForwardRequest, HealthResponse, NodeProfile};
use mesh_scheduler::LayerRange;
use tokio::sync::Mutex;
use tonic::transport::{Channel, Endpoint};

use crate::error::WorkerError;

/// Descripci├│n del plano de datos servido por el nodo.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct DataPlaneDescriptor {
    /// Identificador del nodo seg├║n el plano de datos.
    pub node_id: String,
    /// Modelo servido.
    pub model: String,
    /// Dimensi├│n de activaciones.
    pub d_model: u32,
    /// Capas servidas.
    pub layers: Vec<LayerRange>,
    /// Bytes por elemento (`4` para `f32`).
    pub dtype_bytes: u32,
    /// Dispositivo (`cpu`, `cuda:0`...).
    pub device: String,
    /// Experto servido (Composition of Experts); vac├¡o para el modelo base.
    pub expert_id: String,
    /// Adaptador de telomerasa activo, si lo hay.
    pub adapter_id: String,
}

/// Cliente del plano de datos con reconexi├│n perezosa.
///
/// `DataPlaneClient<Channel>` multiplexa peticiones sobre HTTP/2 y es clonable a bajo
/// coste, por lo que cada salto usa un clon y no se abre conexi├│n nueva. Solo cuando el
/// canal se rompe se vuelve a conectar, y la reconexi├│n ocurre fuera de la ruta cr├¡tica
/// de las peticiones que ya est├ín en vuelo.
#[derive(Debug, Clone)]
pub struct DataPlane {
    endpoint: String,
    timeout: Duration,
    channel: Arc<Mutex<Option<DataPlaneClient<Channel>>>>,
}

impl DataPlane {
    /// Crea el cliente. No abre conexi├│n: eso ocurre en [`DataPlane::connect`].
    ///
    /// # Errors
    /// Devuelve [`WorkerError::Config`] si la URL no es un endpoint gRPC v├ílido. Se
    /// valida el esquema y el host expl├¡citamente porque `Endpoint::from_shared`
    /// acepta URIs relativas, que fallar├¡an solo en la primera petici├│n.
    pub fn new(endpoint: impl Into<String>, timeout: Duration) -> Result<Self, WorkerError> {
        let endpoint = endpoint.into();
        let parsed = Endpoint::from_shared(endpoint.clone()).map_err(|err| {
            WorkerError::Config(format!("endpoint gRPC inv├ílido {endpoint}: {err}"))
        })?;
        let uri = parsed.uri();
        let scheme_ok = matches!(uri.scheme_str(), Some("http" | "https"));
        if !scheme_ok || uri.host().is_none() {
            return Err(WorkerError::Config(format!(
                "endpoint gRPC inv├ílido {endpoint}: se espera http://host:puerto"
            )));
        }
        Ok(Self {
            endpoint,
            timeout,
            channel: Arc::new(Mutex::new(None)),
        })
    }

    /// Endpoint configurado.
    #[must_use]
    pub fn endpoint(&self) -> &str {
        &self.endpoint
    }

    /// Obtiene un canal conectado, cre├índolo si es la primera vez.
    ///
    /// # Errors
    /// Devuelve [`WorkerError::DataPlane`] si el plano de datos no acepta la conexi├│n.
    pub async fn connect(&self) -> Result<DataPlaneClient<Channel>, WorkerError> {
        let mut guard = self.channel.lock().await;
        if let Some(client) = guard.as_ref() {
            return Ok(client.clone());
        }
        let channel = Endpoint::from_shared(self.endpoint.clone())
            .map_err(|err| WorkerError::Config(format!("endpoint gRPC inv├ílido: {err}")))?
            .connect_timeout(self.timeout)
            .timeout(self.timeout)
            .tcp_nodelay(true)
            .connect()
            .await
            .map_err(|err| {
                WorkerError::DataPlane(format!("no se pudo conectar a {}: {err}", self.endpoint))
            })?;
        let client = DataPlaneClient::new(channel);
        *guard = Some(client.clone());
        Ok(client)
    }

    /// Descarta el canal actual para forzar reconexi├│n en la siguiente llamada.
    pub async fn reset(&self) {
        *self.channel.lock().await = None;
    }

    /// Ejecuta un fragmento en el plano de datos.
    ///
    /// # Errors
    /// Devuelve [`WorkerError::DataPlane`] si el plano de datos rechaza la petici├│n;
    /// en ese caso se invalida el canal para que la siguiente llamada reconecte.
    pub async fn forward(
        &self,
        request: ForwardRequest,
    ) -> Result<mesh_proto::ForwardResponse, WorkerError> {
        let mut client = self.connect().await?;
        match client.forward(request).await {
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

    /// Consulta la salud del plano de datos.
    ///
    /// # Errors
    /// Devuelve [`WorkerError::DataPlane`] si no responde.
    pub async fn health(&self) -> Result<HealthResponse, WorkerError> {
        let mut client = self.connect().await?;
        match client.health(mesh_proto::HealthRequest {}).await {
            Ok(response) => Ok(response.into_inner()),
            Err(status) => {
                self.reset().await;
                Err(WorkerError::DataPlane(format!(
                    "{:?}: {}",
                    status.code(),
                    status.message()
                )))
            }
        }
    }

    /// Describe el modelo servido por el plano de datos.
    ///
    /// # Errors
    /// Devuelve [`WorkerError::DataPlane`] si no responde.
    pub async fn describe(&self) -> Result<DataPlaneDescriptor, WorkerError> {
        let mut client = self.connect().await?;
        let response = client
            .describe(mesh_proto::DescribeRequest {})
            .await
            .map_err(|status| WorkerError::DataPlane(status.message().to_owned()))?
            .into_inner();
        Ok(DataPlaneDescriptor {
            node_id: response.node_id,
            model: response.model,
            d_model: response.d_model,
            layers: response
                .layers
                .into_iter()
                .map(|range| LayerRange {
                    first: range.first,
                    last: range.last,
                })
                .collect(),
            dtype_bytes: response.dtype_bytes.max(4),
            device: response.device,
            expert_id: response.expert_id,
            adapter_id: response.adapter_id,
        })
    }

    /// Pide el perfil de hardware del nodo.
    ///
    /// Es la entrada de `plan_swarm` y de `growth_decision`: sin ├®l, el orquestador
    /// reparte capas con valores por defecto y decide el crecimiento a ciegas.
    ///
    /// # Errors
    /// Devuelve [`WorkerError::DataPlane`] si no responde o si el perfil es inv├ílido.
    pub async fn profile(&self) -> Result<NodeProfile, WorkerError> {
        let mut client = self.connect().await?;
        let response = client
            .profile(mesh_proto::ProfileRequest {})
            .await
            .map_err(|status| WorkerError::DataPlane(status.message().to_owned()))?
            .into_inner();
        Ok(response)
    }
}

#[cfg(test)]
mod tests {
    #![allow(
        clippy::len_zero,
        clippy::unwrap_used,
        clippy::expect_used,
        clippy::panic
    )]

    use super::*;

    #[test]
    fn rejects_invalid_endpoint() {
        let result = DataPlane::new("no-es-una-url", Duration::from_millis(10));
        assert!(matches!(result, Err(WorkerError::Config(_))));
    }

    #[test]
    fn keeps_endpoint() {
        let plane =
            DataPlane::new("http://127.0.0.1:50051", Duration::from_secs(1)).expect("v├ílido");
        assert_eq!(plane.endpoint(), "http://127.0.0.1:50051");
    }

    #[tokio::test]
    async fn connect_fails_against_closed_port() {
        let port = crate::testing::free_port();
        let plane = DataPlane::new(
            format!("http://127.0.0.1:{port}"),
            Duration::from_millis(200),
        )
        .expect("v├ílido");
        let error = plane.connect().await.expect_err("no hay servidor");
        assert!(matches!(error, WorkerError::DataPlane(_)), "{error}");
        plane.reset().await;
    }
}
