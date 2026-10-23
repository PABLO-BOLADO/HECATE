//! La compuerta de servicio se obedece: un nodo pausado no acepta trabajo.
//!
//! Estos tests fijan el arreglo del hallazgo **R1** del audit del 2026-10-23. El guardián del
//! host sabía decidir que la IA local debía ceder el equipo, pero el bucle de servicio nunca
//! le preguntaba: la política existía y no se aplicaba. La diferencia entre «la política es
//! correcta» y «la política se cumple» es exactamente lo que se comprueba aquí.
//!
//! La prueba es deliberadamente de extremo a extremo —socket real, trama real— porque el fallo
//! original también lo era: `HostResourceGuard::enforce` tenía tests y todos pasaban con el
//! nodo aceptando peticiones al 100 % de carga.

#![allow(clippy::unwrap_used, clippy::expect_used, clippy::panic)]

use std::net::SocketAddr;
use std::time::Duration;

use mesh_scheduler::LayerRange;
use mesh_worker_net::frame::{Frame, HopHeader, Op};
use mesh_worker_net::testing::free_addr;
use mesh_worker_net::{DataPlane, PAUSED_REJECTION, ServiceGate, Worker, WorkerConfig};
use tokio::net::TcpStream;

/// Levanta un nodo y devuelve su dirección **y su compuerta**.
///
/// Devolver la compuerta es el punto del test: es el asa que el guardián del host usa en
/// producción, así que probar por ella es probar el mismo camino, no uno paralelo.
async fn spawn_worker() -> (SocketAddr, std::sync::Arc<ServiceGate>) {
    let address = free_addr();
    let plane = DataPlane::new("http://127.0.0.1:1", Duration::from_millis(200)).expect("endpoint");
    let config = WorkerConfig::new(
        "cedido",
        address,
        vec![LayerRange::new(0, 5).expect("rango válido")],
        plane,
    )
    .expect("configuración válida");
    let worker = Worker::bind(config).await.expect("bind");
    let bound = worker.local_addr().expect("dirección local");
    let gate = worker.gate();
    tokio::spawn(async move {
        let _ = worker
            .serve_with_shutdown(tokio::time::sleep(Duration::from_secs(30)))
            .await;
    });
    (bound, gate)
}

/// Envía una trama y devuelve la respuesta.
async fn roundtrip(address: SocketAddr, request: Frame) -> Frame {
    let mut stream = TcpStream::connect(address).await.expect("conecta");
    request.write_to(&mut stream).await.expect("escribe");
    Frame::read_from(&mut stream).await.expect("lee")
}

/// Trama `Forward` mínima: el nodo la rechazará por el plano de datos ausente, pero lo que
/// importa es *con qué motivo* la rechaza.
fn forward_frame() -> Frame {
    Frame::new(HopHeader::forward(None, 0, 2, 24), vec![0_u8; 2 * 24 * 4])
}

#[tokio::test]
async fn a_paused_node_rejects_forward_but_keeps_answering_health() {
    let (address, gate) = spawn_worker().await;
    assert!(
        gate.pause("cpu del sistema 0.91"),
        "la pausa debía cambiar el estado"
    );

    let response = roundtrip(address, forward_frame()).await;
    assert_eq!(response.header.op, Op::Error, "un nodo pausado no sirve");
    let message = response.header.error.expect("el rechazo lleva motivo");
    assert!(
        message.starts_with(PAUSED_REJECTION),
        "el rechazo debe anunciarse como pausa, no como fallo interno: {message}"
    );
    assert!(
        message.contains("0.91"),
        "el motivo del guardián debe llegar al cliente: {message}"
    );

    // `Health` sigue respondiendo: si el nodo se callara, el orquestador lo tomaría por
    // caído y lo sacaría del enrutado en vez de esperar a que el usuario suelte el equipo.
    let health = roundtrip(
        address,
        Frame::new(HopHeader::query(Op::Health), Vec::new()),
    )
    .await;
    assert_eq!(health.header.op, Op::Health);
    assert_eq!(health.header.node_id.as_deref(), Some("cedido"));
}

#[tokio::test]
async fn resuming_the_node_restores_service() {
    let (address, gate) = spawn_worker().await;
    assert!(gate.pause("ram del sistema 0.93"));
    let paused = roundtrip(address, forward_frame()).await;
    assert_eq!(paused.header.op, Op::Error);

    assert!(gate.resume(), "reanudar debía cambiar el estado");

    // El nodo vuelve a intentar el trabajo. Falla igualmente porque el plano de datos es un
    // endpoint muerto a propósito, pero el motivo ya no es la pausa: eso es lo que distingue
    // «obedece la compuerta» de «rechaza todo siempre».
    let resumed = roundtrip(address, forward_frame()).await;
    let message = resumed.header.error.unwrap_or_default();
    assert!(
        !message.starts_with(PAUSED_REJECTION),
        "tras reanudar, el nodo no debe seguir diciendo que está pausado: {message}"
    );
}

#[tokio::test]
async fn the_gate_is_per_node_and_starts_open() {
    let (first, first_gate) = spawn_worker().await;
    let (second, second_gate) = spawn_worker().await;

    assert!(!first_gate.is_paused(), "un nodo arranca en servicio");
    assert_eq!(first_gate.pauses(), 0);

    assert!(first_gate.pause("carga sintética"));
    assert!(
        !second_gate.is_paused(),
        "pausar un nodo no pausa el vecino"
    );

    let paused = roundtrip(first, forward_frame()).await;
    assert_eq!(paused.header.op, Op::Error);
    assert!(
        paused
            .header
            .error
            .unwrap_or_default()
            .starts_with(PAUSED_REJECTION)
    );

    let other = roundtrip(second, forward_frame()).await;
    assert!(
        !other
            .header
            .error
            .unwrap_or_default()
            .starts_with(PAUSED_REJECTION),
        "el nodo sin pausar no debe rechazar por pausa"
    );
}
