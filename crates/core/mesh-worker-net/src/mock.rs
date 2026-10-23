//! Plano de datos simulado en Rust para tests y benchmarks.
//!
//! Ejecuta un "fragmento" determinista por capa, con la misma interfaz que el plano de
//! datos real: `y = x * a + b`, donde `a` y `b` dependen de la capa. Sirve para tres
//! cosas:
//!
//! * Probar el plano de control sin arrastrar PyTorch a los tests de integración.
//! * Medir el coste del plano de control aislado (§ benchmarks del README).
//! * Servir de referencia de comportamiento para el servicio gRPC de Python.

use std::sync::Arc;
use std::sync::atomic::{AtomicU64, Ordering};
use std::time::{Duration, Instant};

use mesh_proto::{
    DataPlane, DescribeRequest, DescribeResponse, ForwardRequest, ForwardResponse, HealthRequest,
    HealthResponse, LayerRange, NodeProfile, ProfileRequest,
};
use tokio::sync::Mutex;
use tonic::{Request, Response, Status};

/// Fragmento determinista por capa.
#[derive(Debug)]
pub struct MockDataPlane {
    node_id: String,
    model: String,
    layers: Vec<LayerRange>,
    served: AtomicU64,
    failed: AtomicU64,
    last_latency_us: AtomicU64,
    concurrency: Arc<Mutex<u32>>,
    /// Latencia de cómputo artificial por fragmento.
    ///
    /// Un mock instantáneo no permite medir contensión de cerrojos: el tiempo de una
    /// petición se va en TCP y en el framing, así que cualquier punto de serialización del
    /// camino caliente queda invisible. Inyectando un cómputo realista (milisegundos, no
    /// nanosegundos) el cerrojo se solapa entre peticiones y su coste se vuelve medible.
    compute_latency: Duration,
}

impl MockDataPlane {
    /// Crea un plano de datos simulado.
    #[must_use]
    pub fn new(
        node_id: impl Into<String>,
        model: impl Into<String>,
        layers: Vec<LayerRange>,
    ) -> Self {
        Self {
            node_id: node_id.into(),
            model: model.into(),
            layers,
            served: AtomicU64::new(0),
            failed: AtomicU64::new(0),
            last_latency_us: AtomicU64::new(0),
            concurrency: Arc::new(Mutex::new(0)),
            compute_latency: Duration::ZERO,
        }
    }

    /// Inyecta una latencia de cómputo por fragmento.
    ///
    /// Sirve para medir el camino caliente con una carga realista: sin ella el mock
    /// responde en microsegundos y ninguna optimización de cerrojos puede notarse.
    #[must_use]
    pub const fn with_compute_latency(mut self, latency: Duration) -> Self {
        self.compute_latency = latency;
        self
    }

    /// Latencia de cómputo configurada.
    #[must_use]
    pub const fn compute_latency(&self) -> Duration {
        self.compute_latency
    }

    /// Capas servidas.
    #[must_use]
    pub fn layers(&self) -> &[LayerRange] {
        &self.layers
    }

    /// Transformación determinista de una capa: `y = x * a + b`.
    fn transform(values: &mut [f32], layer: u32) {
        #[allow(clippy::cast_precision_loss)]
        let scale = 1.0 + f32::from(u16::try_from(layer % 7).unwrap_or(0)) / 100.0;
        #[allow(clippy::cast_precision_loss)]
        let bias = f32::from(u16::try_from(layer % 3).unwrap_or(0)) / 1000.0;
        for value in values.iter_mut() {
            *value = value.mul_add(scale, bias);
        }
    }
}

#[tonic::async_trait]
impl DataPlane for MockDataPlane {
    async fn describe(
        &self,
        _request: Request<DescribeRequest>,
    ) -> Result<Response<DescribeResponse>, Status> {
        Ok(Response::new(DescribeResponse {
            node_id: self.node_id.clone(),
            model: self.model.clone(),
            d_model: 24,
            layers: self.layers.clone(),
            tokenizer_frame_dim: 16,
            tokenizer_vocab_size: 96,
            device: "mock".to_owned(),
            dtype_bytes: 4,
            expert_id: String::new(),
            adapter_id: String::new(),
        }))
    }

    async fn profile(
        &self,
        _request: Request<ProfileRequest>,
    ) -> Result<Response<NodeProfile>, Status> {
        Ok(Response::new(NodeProfile {
            node_id: self.node_id.clone(),
            vram_gb: 0.0,
            ram_gb: 16.0,
            npu_tops: 0.0,
            latency_ms: 1.0,
            has_telomerase: false,
            local_models: Vec::new(),
            extension_score: 0.0,
        }))
    }

    async fn health(
        &self,
        _request: Request<HealthRequest>,
    ) -> Result<Response<HealthResponse>, Status> {
        let in_flight = *self.concurrency.lock().await;
        #[allow(clippy::cast_precision_loss)]
        let load = (f64::from(in_flight) / 4.0).min(1.0);
        #[allow(clippy::cast_precision_loss)]
        let latency_ms = self.last_latency_us.load(Ordering::Relaxed) as f64 / 1000.0;
        Ok(Response::new(HealthResponse {
            alive: true,
            load,
            latency_ms,
            served_requests: self.served.load(Ordering::Relaxed),
            failed_requests: self.failed.load(Ordering::Relaxed),
        }))
    }

    async fn forward(
        &self,
        request: Request<ForwardRequest>,
    ) -> Result<Response<ForwardResponse>, Status> {
        let start = Instant::now();
        {
            let mut in_flight = self.concurrency.lock().await;
            *in_flight += 1;
        }
        let request = request.into_inner();
        // El cómputo simulado va aquí, dentro del fragmento y fuera de cualquier cerrojo:
        // es lo que hace un plano de datos real, y es lo que permite que la contención del
        // camino caliente se manifieste.
        if !self.compute_latency.is_zero() {
            tokio::time::sleep(self.compute_latency).await;
        }
        let result = self.run_fragment(&request);
        {
            let mut in_flight = self.concurrency.lock().await;
            *in_flight = in_flight.saturating_sub(1);
        }
        match result {
            Ok(response) => {
                self.served.fetch_add(1, Ordering::Relaxed);
                self.last_latency_us.store(
                    u64::try_from(start.elapsed().as_micros()).unwrap_or(u64::MAX),
                    Ordering::Relaxed,
                );
                Ok(Response::new(response))
            }
            Err(status) => {
                self.failed.fetch_add(1, Ordering::Relaxed);
                Err(status)
            }
        }
    }
}

impl MockDataPlane {
    fn run_fragment(&self, request: &ForwardRequest) -> Result<ForwardResponse, Status> {
        let range = self
            .layers
            .iter()
            .find(|range| range.first == request.layer_start)
            .ok_or_else(|| {
                Status::failed_precondition(format!(
                    "{} no ejecuta un fragmento que empiece en {}",
                    self.node_id, request.layer_start
                ))
            })?;
        let expected = (request.token_count as usize) * (request.d_model as usize) * 4;
        if request.activations.len() != expected {
            return Err(Status::invalid_argument(format!(
                "payload de {} bytes incompatible con {}x{} f32",
                request.activations.len(),
                request.token_count,
                request.d_model
            )));
        }
        let mut values: Vec<f32> = request
            .activations
            .as_chunks::<4>()
            .0
            .iter()
            .map(|chunk| f32::from_le_bytes(*chunk))
            .collect();
        for layer in range.first..=range.last {
            Self::transform(&mut values, layer);
        }
        let mut bytes = Vec::with_capacity(values.len() * 4);
        for value in &values {
            bytes.extend_from_slice(&value.to_le_bytes());
        }
        let mut trace: Vec<String> = Vec::new();
        if request.want_trace {
            trace.push(self.node_id.clone());
        }
        Ok(ForwardResponse {
            request_id: request.request_id.clone(),
            token_count: request.token_count,
            d_model: request.d_model,
            activations: bytes,
            layer_end: range.last,
            compute_ms: self.compute_latency.as_secs_f64() * 1000.0,
            trace,
        })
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
    use mesh_proto::DataPlaneServer;
    use tonic::transport::Server;

    async fn spawn_mock(layers: Vec<LayerRange>) -> (String, tokio::task::JoinHandle<()>) {
        let port = crate::testing::free_port();
        let endpoint = format!("http://127.0.0.1:{port}");
        let service = MockDataPlane::new("mock", "ncm", layers);
        let address = format!("127.0.0.1:{port}").parse().expect("addr");
        let handle = tokio::spawn(async move {
            let _ = Server::builder()
                .add_service(DataPlaneServer::new(service))
                .serve(address)
                .await;
        });
        // Espera activa breve a que el servidor acepte conexiones.
        for _ in 0..100 {
            if tokio::net::TcpStream::connect(("127.0.0.1", port))
                .await
                .is_ok()
            {
                break;
            }
            tokio::time::sleep(std::time::Duration::from_millis(10)).await;
        }
        (endpoint, handle)
    }

    #[tokio::test]
    async fn mock_serves_describe_health_and_forward() {
        let (endpoint, handle) = spawn_mock(vec![LayerRange { first: 0, last: 1 }]).await;
        let plane = crate::dataplane::DataPlane::new(endpoint, std::time::Duration::from_secs(2))
            .expect("válido");
        let descriptor = plane.describe().await.expect("describe");
        assert_eq!(descriptor.node_id, "mock");
        assert_eq!(descriptor.layers.len(), 1);

        let health = plane.health().await.expect("health");
        assert!(health.alive);
        assert_eq!(health.served_requests, 0);

        let (bytes, rows, cols) =
            mesh_proto::encode_activations(&mesh_proto::deterministic_activations(2, 24))
                .expect("codifica");
        let response = plane
            .forward(ForwardRequest {
                request_id: "r1".to_owned(),
                layer_start: 0,
                token_count: rows,
                d_model: cols,
                activations: bytes,
                want_trace: true,
            })
            .await
            .expect("forward");
        assert_eq!(response.layer_end, 1);
        assert_eq!(response.trace, vec!["mock".to_owned()]);
        assert_eq!(response.activations.len(), 2 * 24 * 4);
        assert_eq!(plane.health().await.expect("health").served_requests, 1);
        handle.abort();
    }

    #[tokio::test]
    async fn mock_rejects_unknown_layer_and_bad_payload() {
        let (endpoint, handle) = spawn_mock(vec![LayerRange { first: 0, last: 1 }]).await;
        let plane = crate::dataplane::DataPlane::new(endpoint, std::time::Duration::from_secs(2))
            .expect("válido");
        let bad_layer = plane
            .forward(ForwardRequest {
                request_id: String::new(),
                layer_start: 5,
                token_count: 1,
                d_model: 24,
                activations: vec![0; 96],
                want_trace: false,
            })
            .await;
        assert!(bad_layer.is_err());

        let bad_payload = plane
            .forward(ForwardRequest {
                request_id: String::new(),
                layer_start: 0,
                token_count: 2,
                d_model: 24,
                activations: vec![0; 4],
                want_trace: false,
            })
            .await;
        assert!(bad_payload.is_err());
        handle.abort();
    }

    #[tokio::test]
    async fn mock_transform_is_deterministic_and_layer_dependent() {
        let mut left = vec![1.0_f32; 4];
        let mut right = vec![1.0_f32; 4];
        MockDataPlane::transform(&mut left, 3);
        MockDataPlane::transform(&mut right, 3);
        assert_eq!(left, right);
        let mut other = vec![1.0_f32; 4];
        MockDataPlane::transform(&mut other, 4);
        assert_ne!(left, other);
        assert!(left[0] > 1.0);
    }
}
