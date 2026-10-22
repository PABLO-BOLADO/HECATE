//! Seguridad de la red: un nodo con token rechaza a quien no lo presenta.
//!
//! El protocolo del pipeline escuchaba en TCP sin ninguna autenticación: cualquiera que
//! alcanzara el puerto podía pedir `health` y averiguar qué capas sirve el nodo, cuánta carga
//! lleva y, con `forward`, consumir su capacidad de cómputo. Estos tests fijan el contrato
//! del token compartido del enjambre: se precomparte fuera de banda y viaja en cada trama.

#![allow(clippy::unwrap_used, clippy::expect_used, clippy::panic)]

use std::net::SocketAddr;
use std::time::Duration;

use mesh_scheduler::LayerRange;
use mesh_worker_net::frame::{Frame, HopHeader, Op};
use mesh_worker_net::testing::free_addr;
use mesh_worker_net::{DataPlane, TOKEN_REJECTION, Worker, WorkerClient, WorkerConfig};
use tokio::net::TcpStream;

const TOKEN: &str = "enjambre-de-prueba-4f3a";

async fn spawn_worker(token: Option<&str>) -> SocketAddr {
    let address = free_addr();
    let plane = DataPlane::new("http://127.0.0.1:1", Duration::from_millis(200)).expect("endpoint");
    let mut config = WorkerConfig::new(
        "autenticado",
        address,
        vec![LayerRange::new(0, 5).expect("rango válido")],
        plane,
    )
    .expect("configuración válida");
    if let Some(token) = token {
        config = config.with_token(token);
    }
    let worker = Worker::bind(config).await.expect("bind");
    let bound = worker.local_addr().expect("dirección local");
    tokio::spawn(async move {
        let _ = worker
            .serve_with_shutdown(tokio::time::sleep(Duration::from_secs(30)))
            .await;
    });
    bound
}

/// Envía una trama y devuelve la respuesta.
async fn roundtrip(address: SocketAddr, request: Frame) -> Frame {
    let mut stream = TcpStream::connect(address).await.expect("conecta");
    request.write_to(&mut stream).await.expect("escribe");
    Frame::read_from(&mut stream).await.expect("lee")
}

#[tokio::test]
async fn a_worker_without_a_token_answers_as_before() {
    // El token es opcional: sin él, el nodo se comporta como hasta ahora. Esto protege a los
    // despliegues existentes (loopback, un único usuario) de una rotura gratuita.
    let address = spawn_worker(None).await;
    let response = roundtrip(
        address,
        Frame::new(HopHeader::query(Op::Health), Vec::new()),
    )
    .await;
    assert_eq!(response.header.op, Op::Health);
    assert_eq!(response.header.node_id.as_deref(), Some("autenticado"));
}

#[tokio::test]
async fn a_frame_without_the_token_is_rejected() {
    let address = spawn_worker(Some(TOKEN)).await;
    let response = roundtrip(
        address,
        Frame::new(HopHeader::query(Op::Health), Vec::new()),
    )
    .await;
    assert_eq!(response.header.op, Op::Error, "sin token no se atiende");
    assert_eq!(response.header.error.as_deref(), Some(TOKEN_REJECTION));
    // El rechazo no puede filtrar metadatos del nodo.
    assert!(response.header.node_id.is_none());
    assert_eq!(response.header.layers, [] as [(u32, u32); 0]);
    assert!(response.header.served_requests.is_none());
    assert!(response.header.d_model.is_none());
}
#[tokio::test]
async fn a_wrong_token_is_rejected_like_a_missing_one() {
    let address = spawn_worker(Some(TOKEN)).await;
    for candidate in [
        "",
        "enjambre-de-prueba-4f3b",
        "ENJAMBRE-DE-PRUEBA-4F3A",
        "x",
    ] {
        let request = Frame::new(
            HopHeader::query(Op::Health).with_auth(Some(candidate.to_owned())),
            Vec::new(),
        );
        let response = roundtrip(address, request).await;
        assert_eq!(
            response.header.op,
            Op::Error,
            "el token {candidate:?} no debía aceptarse"
        );
        assert_eq!(response.header.error.as_deref(), Some(TOKEN_REJECTION));
    }
}

#[tokio::test]
async fn the_right_token_opens_the_node() {
    let address = spawn_worker(Some(TOKEN)).await;
    let request = Frame::new(
        HopHeader::query(Op::Health).with_auth(Some(TOKEN.to_owned())),
        Vec::new(),
    );
    let response = roundtrip(address, request).await;
    assert_eq!(response.header.op, Op::Health);
    assert_eq!(response.header.node_id.as_deref(), Some("autenticado"));
}

#[tokio::test]
async fn every_operation_is_behind_the_token() {
    // La comprobación va antes del despacho, así que `describe` y `shutdown` también quedan
    // cerrados: si no, un vecino sin token podría averiguar la topología o apagar el nodo.
    let address = spawn_worker(Some(TOKEN)).await;
    for op in [Op::Health, Op::Describe, Op::Shutdown] {
        let response = roundtrip(address, Frame::new(HopHeader::query(op), Vec::new())).await;
        assert_eq!(response.header.op, Op::Error, "la operación {op:?} se coló");
    }
}

#[tokio::test]
async fn a_client_with_the_token_talks_to_a_protected_worker() {
    let address = spawn_worker(Some(TOKEN)).await;
    let client =
        WorkerClient::new(address, Duration::from_secs(2)).with_token(Some(TOKEN.to_owned()));
    let health = client
        .health()
        .await
        .expect("el cliente autenticado responde");
    assert!(health.alive);
    assert_eq!(health.layers.len(), 1);
}

#[tokio::test]
async fn a_client_without_the_token_is_told_why() {
    let address = spawn_worker(Some(TOKEN)).await;
    let client = WorkerClient::new(address, Duration::from_secs(2));
    let error = client.health().await.expect_err("debe fallar");
    let message = error.to_string();
    assert!(
        message.contains("token de enjambre inválido"),
        "el error debe decir por qué: {message}"
    );
}

#[tokio::test]
async fn the_rejection_closes_the_connection_after_answering() {
    // Una conexión rechazada no debe quedar abierta esperando: se responde y se cierra, para
    // que un sondeo masivo no agote descriptores del nodo.
    let address = spawn_worker(Some(TOKEN)).await;
    let mut stream = TcpStream::connect(address).await.expect("conecta");
    Frame::new(HopHeader::query(Op::Health), Vec::new())
        .write_to(&mut stream)
        .await
        .expect("escribe");
    let response = Frame::read_from(&mut stream).await.expect("lee el rechazo");
    assert_eq!(response.header.op, Op::Error);
    // La siguiente lectura devuelve EOF en plazo.
    use tokio::io::AsyncReadExt;
    let mut buffer = [0_u8; 8];
    let read = tokio::time::timeout(Duration::from_secs(2), stream.read(&mut buffer))
        .await
        .expect("el nodo debe cerrar la conexión rechazada")
        .expect("lectura sin error");
    assert_eq!(read, 0, "la conexión rechazada debía cerrarse");
}
