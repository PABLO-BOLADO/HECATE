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
pub mod bluetooth;
pub mod cellbus;
pub mod client;
pub mod dataplane;
pub mod error;
pub mod frame;
pub mod gate;
pub mod interfaces_detect;
pub mod kv_cache;
pub mod kv_cache_type;
pub mod mock;
pub mod movil;
pub mod ncm_federated;
pub mod pool;
pub mod quic;
pub mod telomerase;
pub mod transport;
pub mod transport_quic;
pub mod udp;
pub mod wifi;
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
pub use kv_cache_type::KvCacheType;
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
    use std::net::TcpListener;
    use std::sync::{Mutex, OnceLock};

    /// Puerto base del rango que este proceso reclama para sus tests.
    ///
    /// The whole space, `12000..32000`, stays under the ports a system hands out by itself
    /// on **both** systems the tests run on: from 49152 on Windows and from 32768 on Linux.
    /// It was `20000..40000`, which is under the first and not under the second: on Linux a
    /// process whose range fell above 32768 had its ports taken, between the moment a test
    /// was given one and the moment its node bound it, by any connection going out or any
    /// listener asked for "whatever port" in the same run. A node then died at start with
    /// "address already in use", or a test was told its node listened when it was talking
    /// to something else (4 runs of 100 of one file, on a board, 2026-12-02).
    pub const PUERTO_BASE: u16 = 12_000;
    /// Puertos por proceso.
    ///
    /// They were 200, and the file of the node's tests that starts real nodes
    /// (`tissue_composes`, sixty-one tests of several nodes each) spent them: its last
    /// test was refused a port (2026-12-06). Twice as many, in half as many ranges: the
    /// whole space is what it was.
    pub const PUERTOS_POR_PROCESO: u16 = 400;
    /// Huecos de proceso. El reparto vive en `[PUERTO_BASE, PUERTO_BASE + HUECOS * PUERTOS_POR_PROCESO)`, es
    /// decir `12000..32000`: por debajo del rango efímero de Windows (`49152` en adelante) y del
    /// de Linux (`32768` en adelante) para no competir con los sockets que abre el propio sistema.
    pub const HUECOS: u16 = 50;

    /// Centinela del rango y cursor de reparto.
    ///
    /// El centinela es un `TcpListener` **que no se cierra nunca**: mantiene ocupado el primer
    /// puerto del rango mientras viva el proceso, de modo que ningún otro proceso puede reclamar
    /// el mismo hueco. Es lo que convierte el reparto en una reserva de verdad y no en una
    /// promesa.
    struct Reparto {
        centinela: TcpListener,
        base: u16,
        siguiente: u16,
    }

    fn reparto() -> &'static Mutex<Reparto> {
        static REPARTO: OnceLock<Mutex<Reparto>> = OnceLock::new();
        REPARTO.get_or_init(|| {
            Mutex::new(reclamar_rango().expect("hay un rango de puertos libre para este proceso"))
        })
    }

    /// Reclama un rango exclusivo probando huecos a partir del que sugiere el pid.
    ///
    /// # Por qué no basta con `bind("127.0.0.1:0")`
    ///
    /// La implementación anterior pedía un puerto efímero al núcleo, lo leía y **cerraba el
    /// socket** antes de devolverlo. Entre ese cierre y el `bind` del proceso hijo hay una
    /// ventana en la que otro binario de test puede quedarse con el mismo número: cuando pasa,
    /// el hijo muere al enlazar y el test se conecta, sin saberlo, al nodo del vecino. Se midió
    /// en la `v3.4.0`: uno de cada cuatro `cargo test --workspace` completos, con el síntoma
    /// `handshake TLS: UnexpectedEof`. Está en `docs/audit/divergences.md`, fila 30.
    ///
    /// El núcleo no reutiliza un efímero dentro del mismo proceso (medido: 2000 llamadas
    /// seguidas dan 2000 puertos distintos), así que el fallo es siempre **entre procesos
    /// concurrentes**. Por eso el reparto es por proceso y no por llamada.
    fn reclamar_rango() -> Option<Reparto> {
        let sugerido = u16::try_from(std::process::id() % u32::from(HUECOS)).ok()?;
        for salto in 0..HUECOS {
            let hueco = (sugerido + salto) % HUECOS;
            let base = PUERTO_BASE + hueco * PUERTOS_POR_PROCESO;
            if let Ok(centinela) = TcpListener::bind(("127.0.0.1", base)) {
                return Some(Reparto {
                    centinela,
                    base,
                    siguiente: base + 1,
                });
            }
        }
        None
    }

    /// Puerto TCP libre **reservado para este proceso**, en su propio rango.
    ///
    /// No hay ventana de carrera con otros binarios de test porque cada proceso tiene un rango
    /// distinto, garantizado por el centinela. Dentro del proceso el reparto es monótono, así
    /// que dos llamadas nunca devuelven el mismo número.
    ///
    /// # Panics
    ///
    /// Si el rango del proceso se agota o el sistema no deja enlazar ningún puerto. Ambas cosas
    /// son fallos de entorno, no del test que llama.
    #[must_use]
    pub fn free_port() -> u16 {
        let mut reparto = reparto().lock().expect("el reparto no se envenena");
        let tope = reparto.base + PUERTOS_POR_PROCESO;
        while reparto.siguiente < tope {
            let candidato = reparto.siguiente;
            reparto.siguiente += 1;
            // La sonda no es la garantía (esa la da el rango), pero evita gastar un puerto que
            // otro programa del sistema tenga tomado.
            if nobody_holds(candidato) {
                return candidato;
            }
        }
        panic!("el proceso ha agotado los {PUERTOS_POR_PROCESO} puertos de su rango de test")
    }

    /// Whether nobody listens on a port of this machine, looked at without taking it.
    ///
    /// # Why it does not bind the port
    ///
    /// It did: it opened a listener there and closed it. On a system that makes a child by
    /// copying the process, a test beside this one that starts a program at that instant
    /// leaves the child holding a copy of that listener until the child runs its own
    /// program. For that moment the port is taken by nobody's server: the server the test
    /// then starts cannot open it and says so to nobody, the test's look at the door is
    /// answered by the copy, and the first real request finds nothing there ("transport
    /// error", or a node that never listens: 4 runs of 25 of one file on a board,
    /// 2026-12-02). Knocking leaves no listener behind for a child to copy.
    #[cfg(unix)]
    fn nobody_holds(port: u16) -> bool {
        let address = std::net::SocketAddr::from(([127, 0, 0, 1], port));
        std::net::TcpStream::connect_timeout(&address, std::time::Duration::from_millis(200))
            .is_err()
    }

    /// Whether a port of this machine can be opened. Where a child is not made by copying
    /// the process nothing is left behind by opening it, and a knock at a closed door
    /// there is answered only after seconds.
    #[cfg(not(unix))]
    fn nobody_holds(port: u16) -> bool {
        TcpListener::bind(("127.0.0.1", port)).is_ok()
    }

    /// Dirección de loopback con puerto libre.
    #[must_use]
    pub fn free_addr() -> std::net::SocketAddr {
        format!("127.0.0.1:{}", free_port())
            .parse()
            .expect("dirección válida")
    }

    /// Puerto que el centinela mantiene ocupado: el primero del rango de este proceso.
    ///
    /// Sirve para los tests de la propia utilidad, que necesitan saber qué puerto **no** debe
    /// repartirse nunca.
    #[must_use]
    pub fn puerto_centinela() -> u16 {
        let reparto = reparto().lock().expect("el reparto no se envenena");
        reparto
            .centinela
            .local_addr()
            .expect("el centinela tiene dirección")
            .port()
    }
}
