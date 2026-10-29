//! Worker del pipeline: bucle de red asíncrono en Tokio + cliente del plano de datos.
//!
//! # Por qué Rust aquí
//!
//! El bucle de red de un nodo hace tres cosas por petición: leer una trama, esperar al
//! plano de datos y reenviar el resultado. Es **E/S pura**: no hay cómputo que
//! paralelizar, sino miles de esperas concurrentes que hay que gestionar con el mínimo
//! coste por tarea. Tokio da tareas de ~2 KiB en lugar de hilos de ~8 MiB de pila, y el
//! `GIL` de Python no existe: N peticiones simultáneas no se serializan en el bucle de
//! eventos.
//!
//! # Ejemplo
//!
//! ```no_run
//! use std::net::SocketAddr;
//! use std::time::Duration;
//! use mesh_worker_net::{DataPlane, Worker, WorkerConfig};
//!
//! # async fn run() -> Result<(), Box<dyn std::error::Error>> {
//! let plane = DataPlane::new("http://127.0.0.1:50051", Duration::from_secs(5))?;
//! let config = WorkerConfig::new(
//!     "nodo-a",
//!     "127.0.0.1:0".parse::<SocketAddr>()?,
//!     vec![mesh_scheduler::LayerRange { first: 0, last: 5 }],
//!     plane,
//! )?;
//! let worker = Worker::bind(config).await?;
//! println!("escuchando en {}", worker.local_addr()?);
//! # Ok(())
//! # }
//! ```

#![deny(missing_docs)]

pub mod backend;
pub mod client;
pub mod dataplane;
pub mod error;
pub mod frame;
pub mod gate;
pub mod kv_cache;
pub mod mock;
pub mod pool;
pub mod quic;
pub mod telomerase;
pub mod transport;
pub mod transport_quic;
pub mod udp;
pub mod worker;

pub use backend::{
    BackendError, BackendKind, CompletionRequest, CompletionResponse, InferenceBackend, LlamaCpp,
    Mlc, MockBackend, Vllm, from_kind,
};
pub use client::{DEFAULT_TIMEOUT, HealthSnapshot, PipelineResponse, WorkerClient};
pub use dataplane::{DataPlane, DataPlaneDescriptor};
pub use error::WorkerError;
pub use frame::{Frame, HopHeader, Op};
pub use gate::{MAX_TRANSITIONS, PAUSED_REJECTION, ServiceGate};
pub use kv_cache::{
    DEFAULT_BLOCK, QuantizedKv, ReconstructionError, dequantize, quantize, reconstruction_error,
};
pub use mock::MockDataPlane;
pub use pool::PeerPool;
pub use quic::{
    ALPN, MAX_CONCURRENT_STREAMS, QuicConnector, QuicListener, QuicStream, certificados_desde_pem,
    clave_desde_pem, client_config, server_config,
};
pub use telomerase::Telomerase;
pub use transport::{
    OpenedTransport, RdmaProbe, TcpEngine, TcpStreamChannel, TcpStreamConnector, TcpStreamListener,
    TcpTransportFactory, TransportBackend, TransportConnector, TransportEngine, TransportError,
    TransportFactory, TransportListener, TransportPair, TransportStats, TransportStream, open,
    open_strict, probe_rdma, select_backend,
};
pub use worker::{
    EWMA_ALPHA, ForwardAdmission, ForwardDecision, RoutingTable, TOKEN_REJECTION, Worker,
    WorkerConfig, WorkerState,
};

/// Utilidades compartidas por los tests del crate.
#[doc(hidden)]
pub mod testing {
    /// Reserva un puerto TCP libre en loopback y lo cierra acto seguido.
    #[must_use]
    pub fn free_port() -> u16 {
        let listener = std::net::TcpListener::bind("127.0.0.1:0").expect("loopback disponible");
        let port = listener.local_addr().expect("dirección local").port();
        drop(listener);
        port
    }

    /// Dirección de loopback con puerto libre.
    #[must_use]
    pub fn free_addr() -> std::net::SocketAddr {
        format!("127.0.0.1:{}", free_port())
            .parse()
            .expect("dirección válida")
    }
}
