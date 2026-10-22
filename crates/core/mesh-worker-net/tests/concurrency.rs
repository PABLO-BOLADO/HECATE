//! Auditoría de concurrencia: cancelación, cierre de sockets y ausencia de deadlocks.
//!
//! Estos tests no comprueban funcionalidad: comprueban que los recursos se liberan. El
//! fallo que motivó el primero es real y estaba en producción —`serve_with_shutdown`
//! lanzaba cada conexión con `tokio::spawn` y descartaba el `JoinHandle`, de modo que al
//! detener el worker las conexiones seguían vivas, con su socket abierto y sin forma de
//! pararlas desde fuera—.

#![allow(clippy::unwrap_used, clippy::expect_used, clippy::panic)]

use std::net::SocketAddr;
use std::sync::Arc;
use std::time::Duration;

use mesh_scheduler::LayerRange;
use mesh_worker_net::frame::{Frame, HopHeader, Op};
use mesh_worker_net::testing::free_addr;
use mesh_worker_net::{DataPlane, Worker, WorkerConfig};
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::TcpStream;
use tokio::sync::Notify;

fn config(listen: SocketAddr) -> WorkerConfig {
    // Canal gRPC perezoso: estos tests ejercitan el ciclo de vida de las conexiones TCP, no
    // la inferencia, así que no hace falta un plano de datos vivo.
    let plane =
        DataPlane::new("http://127.0.0.1:1", Duration::from_millis(200)).expect("endpoint válido");
    WorkerConfig::new(
        "auditoria",
        listen,
        vec![LayerRange::new(0, 5).expect("rango válido")],
        plane,
    )
    .expect("configuración válida")
}

/// Abre una conexión, hace un `Health` y la deja abierta.
async fn open_and_keep(address: SocketAddr) -> TcpStream {
    let mut stream = TcpStream::connect(address).await.expect("conecta");
    Frame::new(HopHeader::query(Op::Health), Vec::new())
        .write_to(&mut stream)
        .await
        .expect("escribe health");
    let response = Frame::read_from(&mut stream).await.expect("lee health");
    assert_eq!(response.header.op, Op::Health);
    stream
}

#[tokio::test]
async fn shutdown_cancels_open_connections() {
    let listener_address = "127.0.0.1:0".parse().expect("dirección");
    let worker = Worker::bind(config(listener_address)).await.expect("bind");
    let address = worker.local_addr().expect("dirección local");

    let stop = Arc::new(Notify::new());
    let signal = Arc::clone(&stop);
    let handle = tokio::spawn(async move {
        let shutdown = async move { signal.notified().await };
        worker.serve_with_shutdown(shutdown).await
    });

    // Ocho conexiones vivas, todas ociosas esperando respuesta del worker.
    let mut streams = Vec::new();
    for _ in 0..8 {
        streams.push(open_and_keep(address).await);
    }

    // Detener el worker.
    stop.notify_one();
    let outcome = tokio::time::timeout(Duration::from_secs(5), handle)
        .await
        .expect("el worker debe terminar en plazo")
        .expect("la tarea no debe entrar en pánico");
    outcome.expect("serve_with_shutdown devuelve Ok");

    // Cada conexión debe haber recibido EOF: si el worker las hubiera dejado detachadas,
    // el socket seguiría abierto y esta lectura se quedaría colgada hasta el timeout.
    for (index, mut stream) in streams.into_iter().enumerate() {
        let mut buffer = [0_u8; 16];
        let read = tokio::time::timeout(Duration::from_secs(2), stream.read(&mut buffer))
            .await
            .unwrap_or_else(|_| panic!("la conexión {index} siguió abierta tras el shutdown"))
            .expect("lectura sin error");
        assert_eq!(read, 0, "la conexión {index} debía estar cerrada (EOF)");
    }
}

#[tokio::test]
async fn shutdown_without_connections_is_immediate() {
    let worker = Worker::bind(config("127.0.0.1:0".parse().expect("dirección")))
        .await
        .expect("bind");
    let stop = Arc::new(Notify::new());
    let signal = Arc::clone(&stop);
    let handle = tokio::spawn(async move {
        worker
            .serve_with_shutdown(async move { signal.notified().await })
            .await
    });
    stop.notify_one();
    tokio::time::timeout(Duration::from_secs(2), handle)
        .await
        .expect("debe terminar de inmediato")
        .expect("sin pánico")
        .expect("Ok");
}

#[tokio::test]
async fn completed_connections_do_not_accumulate_handles() {
    // Sin recoger los `join_next` de las tareas terminadas, el `JoinSet` crecería sin
    // límite durante una sesión larga. Aquí se abren y cierran 64 conexiones y el worker
    // debe seguir aceptando y cerrando sin agotar nada.
    let worker = Worker::bind(config("127.0.0.1:0".parse().expect("dirección")))
        .await
        .expect("bind");
    let address = worker.local_addr().expect("dirección local");
    let stop = Arc::new(Notify::new());
    let signal = Arc::clone(&stop);
    let handle = tokio::spawn(async move {
        worker
            .serve_with_shutdown(async move { signal.notified().await })
            .await
    });

    for _ in 0..64 {
        let mut stream = open_and_keep(address).await;
        // Cerrar desde el cliente: la tarea del servidor termina sola.
        let _ = stream.shutdown().await;
        drop(stream);
    }

    // El worker sigue vivo y atendiendo después del trasiego.
    let mut probe = open_and_keep(address).await;
    let _ = probe.shutdown().await;
    drop(probe);

    stop.notify_one();
    tokio::time::timeout(Duration::from_secs(5), handle)
        .await
        .expect("termina en plazo")
        .expect("sin pánico")
        .expect("Ok");
}

#[tokio::test]
async fn peer_pool_releases_every_socket_on_clear() {
    // El pool conserva hasta 32 conexiones ociosas por vecino. Si nadie llama a `clear`,
    // esos sockets viven lo que viva el proceso. `clear` debe soltarlos todos.
    use mesh_worker_net::PeerPool;

    let listener = tokio::net::TcpListener::bind("127.0.0.1:0")
        .await
        .expect("bind");
    let address = listener.local_addr().expect("dirección");
    // Eco: devuelve la misma trama que recibe.
    let echo = tokio::spawn(async move {
        loop {
            let Ok((mut socket, _)) = listener.accept().await else {
                return;
            };
            tokio::spawn(async move {
                while let Ok(frame) = Frame::read_from(&mut socket).await {
                    if frame.write_to(&mut socket).await.is_err() {
                        return;
                    }
                }
            });
        }
    });

    let pool = PeerPool::new();
    let request = Frame::new(HopHeader::query(Op::Health), Vec::new());
    for _ in 0..3 {
        let response = pool.send(address, &request).await.expect("eco responde");
        assert_eq!(response.header.op, Op::Health);
    }
    assert_eq!(
        pool.idle(address).await,
        1,
        "una conexión reutilizada, no tres"
    );
    assert_eq!(pool.peers().await, 1);
    pool.clear().await;
    assert_eq!(pool.idle(address).await, 0, "clear debe soltar los sockets");
    assert_eq!(pool.peers().await, 0);
    echo.abort();
}

#[tokio::test]
async fn concurrent_forwards_do_not_deadlock() {
    // 32 peticiones simultáneas contra un worker: si hubiera un lock tomado en el camino
    // de respuesta, esto se colgaría y el timeout lo detectaría.
    let worker = Worker::bind(config("127.0.0.1:0".parse().expect("dirección")))
        .await
        .expect("bind");
    let address = worker.local_addr().expect("dirección");
    let stop = Arc::new(Notify::new());
    let signal = Arc::clone(&stop);
    let handle = tokio::spawn(async move {
        worker
            .serve_with_shutdown(async move { signal.notified().await })
            .await
    });

    let mut tasks = Vec::new();
    for _ in 0..32 {
        tasks.push(tokio::spawn(async move {
            let mut stream = TcpStream::connect(address).await.expect("conecta");
            Frame::new(HopHeader::query(Op::Describe), Vec::new())
                .write_to(&mut stream)
                .await
                .expect("escribe");
            let response = Frame::read_from(&mut stream).await.expect("lee");
            assert_eq!(response.header.op, Op::Describe);
        }));
    }
    for task in tasks {
        tokio::time::timeout(Duration::from_secs(10), task)
            .await
            .expect("ninguna petición debe colgarse")
            .expect("sin pánico");
    }

    stop.notify_one();
    tokio::time::timeout(Duration::from_secs(5), handle)
        .await
        .expect("termina")
        .expect("sin pánico")
        .expect("Ok");
}

#[tokio::test]
async fn free_addr_is_actually_free() {
    // Guarda contra un helper roto: dos llamadas seguidas no deben devolver el mismo
    // puerto en uso.
    for _ in 0..16 {
        let address = free_addr();
        let listener = std::net::TcpListener::bind(address).expect("el puerto debe estar libre");
        drop(listener);
    }
}
