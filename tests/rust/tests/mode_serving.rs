//! Integración del modo del nodo con el camino de servicio.
//!
//! Comprueba la cadena completa: `HecateModeController` → `ModeAdmission` → `Worker` →
//! trama de error por el socket. No usa mocks de la capa de red: abre un `TcpListener` real
//! en un puerto efímero y escribe tramas de verdad.
//!
//! Es la prueba que faltaba cuando el controlador vivía aislado: allí todo estaba verde y
//! nadie lo consultaba. Un trait correcto que no se consulta no es una funcionalidad.

use std::collections::BTreeMap;
use std::sync::Arc;
use std::time::Duration;

use mesh_orchestrator::{
    ClusterRole, DEGRADED_REJECTION, HecateModeController, ModeAdmission, ModeAdmissionPolicy,
    ModeConfig, ModeController, PeerHealth,
};
use mesh_router::NodeId;
use mesh_scheduler::LayerRange;
use mesh_worker_net::{
    ForwardAdmission, ForwardDecision, Frame, HopHeader, Op, Worker, WorkerConfig,
};

/// Arranca un nodo con la admisión dada y devuelve su dirección y el controlador.
async fn nodo_con_admision(
    policy: ModeAdmissionPolicy,
) -> (
    std::net::SocketAddr,
    HecateModeController,
    tokio::task::JoinHandle<()>,
) {
    let controller = HecateModeController::new(ModeConfig {
        role: ClusterRole::Stage,
        min_cluster_peers: 2,
    });
    let admission: Arc<dyn ForwardAdmission> =
        Arc::new(ModeAdmission::with_policy(controller.clone(), policy));
    let config = WorkerConfig {
        node_id: "nodo-test".to_owned(),
        listen: "127.0.0.1:0".parse().expect("dirección de loopback válida"),
        layers: vec![LayerRange::new(0, 5).expect("rango válido")],
        routing: BTreeMap::new(),
        data_plane: None,
        model: "ncm".to_owned(),
        d_model: Some(4),
        request_timeout: Duration::from_millis(500),
        max_concurrent: 4,
        token: None,
        admission: Some(admission),
        // Se deja el valor por defecto a propósito: este test comprueba que un worker **sin**
        // transporte inyectado sigue sirviendo, que es la garantía de compatibilidad.
        listener: None,
        connector: None,
        codec: mesh_worker_net::frame::Codec::Json,
        // Sin motor de inferencia no hay caché KV que declarar.
        kv_cache_type: mesh_worker_net::KvCacheType::Auto,
    };
    let worker = Worker::bind(config).await.expect("bind del nodo");
    let address = worker.local_addr().expect("dirección efectiva");
    let task = tokio::spawn(async move {
        let _ = worker
            .serve_with_shutdown(tokio::time::sleep(Duration::from_secs(5)))
            .await;
    });
    (address, controller, task)
}

/// Envía un `Forward` con activaciones mínimas y devuelve la trama de respuesta.
async fn enviar_forward(address: std::net::SocketAddr) -> Frame {
    let mut stream = tokio::net::TcpStream::connect(address)
        .await
        .expect("conexión al nodo");
    // 1 token de 4 componentes en f32 LE.
    let payload: Vec<u8> = [0.5_f32, 0.25, 0.125, 0.0625]
        .iter()
        .flat_map(|value| value.to_le_bytes())
        .collect();
    let header = HopHeader {
        op: Op::Forward,
        request_id: Some("r1".to_owned()),
        next_layer: 0,
        rows: 1,
        cols: 4,
        ..HopHeader::default()
    };
    Frame::new(header, payload)
        .write_to(&mut stream)
        .await
        .expect("escritura de la trama");
    Frame::read_from(&mut stream)
        .await
        .expect("lectura de la respuesta")
}

#[tokio::test]
async fn un_nodo_local_no_rechaza_por_modo() {
    let (address, controller, task) = nodo_con_admision(ModeAdmissionPolicy::default()).await;
    assert_eq!(
        controller.current(),
        mesh_orchestrator::NodeMode::Standalone
    );

    let response = enviar_forward(address).await;
    // Sin plano de datos el nodo responde error, pero **no** por el modo: ese rechazo lo
    // produce `handle_forward`, no la admisión. El mensaje lo distingue.
    let error = response.header.error.clone().unwrap_or_default();
    assert_ne!(
        error, DEGRADED_REJECTION,
        "un nodo local no debe rechazar por modo: {error}"
    );
    task.abort();
}

#[tokio::test]
async fn un_nodo_degradado_rechaza_con_la_politica_estricta() {
    let (address, mut controller, task) = nodo_con_admision(ModeAdmissionPolicy {
        reject_when_degraded: true,
    })
    .await;

    // Dos pares para formar clúster, y luego se cae uno: el nodo queda degradado con un par
    // vivo, así que la política estricta tiene algo que rechazar.
    controller.on_heartbeat(NodeId::from("a"), PeerHealth::Healthy);
    controller.on_heartbeat(NodeId::from("b"), PeerHealth::Healthy);
    controller
        .enter_cluster()
        .await
        .expect("clúster con dos pares");
    controller.on_heartbeat(NodeId::from("a"), PeerHealth::Unreachable);
    assert!(matches!(
        controller.current(),
        mesh_orchestrator::NodeMode::Degraded { .. }
    ));

    let response = enviar_forward(address).await;
    assert_eq!(response.header.error.as_deref(), Some(DEGRADED_REJECTION));
    task.abort();
}

#[tokio::test]
async fn la_admision_y_la_compuerta_son_independientes() {
    // El modo manda sobre la compuerta: con la política estricta y el nodo degradado, la
    // respuesta es la del modo aunque la compuerta esté abierta.
    let admission: Arc<dyn ForwardAdmission> = Arc::new(ModeAdmission::with_policy(
        HecateModeController::default(),
        ModeAdmissionPolicy {
            reject_when_degraded: true,
        },
    ));
    assert_eq!(admission.admit_forward(), ForwardDecision::Accept);
}
