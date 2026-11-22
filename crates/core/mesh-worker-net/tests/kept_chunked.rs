//! A reply in chunks on a connection that is kept.
//!
//! # The defect
//!
//! Version 4.7.0 began to keep the connections to engines under TLS. A reply with a declared
//! length was read to that length; a reply in chunks was read "until the peer closes", and on a
//! kept connection the peer does not close: the reply was complete on the wire and the client
//! waited for its deadline. Every remote service that answers in chunks did, so every cell that
//! is such a service stopped answering. The tests of that release used a service that declares
//! a length. It was seen the first time the thirteen cells were asked together.

#![allow(clippy::unwrap_used, clippy::expect_used)]

use std::time::{Duration, Instant};

use mesh_worker_net::backend::http::{Endpoint, intercambiar_persistente};
use tokio::io::{AsyncReadExt, AsyncWriteExt};

/// A service that answers every request on one connection in chunks, and never closes it.
async fn service() -> (std::net::SocketAddr, tokio::task::JoinHandle<usize>) {
    let listener = tokio::net::TcpListener::bind("127.0.0.1:0")
        .await
        .expect("bind");
    let address = listener.local_addr().expect("address");
    let served = tokio::spawn(async move {
        let (mut socket, _) = listener.accept().await.expect("accept");
        let mut served = 0;
        let mut buffer = vec![0_u8; 8192];
        loop {
            let Ok(read) = socket.read(&mut buffer).await else {
                return served;
            };
            if read == 0 {
                return served;
            }
            served += 1;
            // The body in three chunks, the last line break of the reply in a write of its own.
            let reply = "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n\
                         Transfer-Encoding: chunked\r\nConnection: keep-alive\r\n\r\n\
                         8\r\n{\"text\":\r\n5\r\n\"155\"\r\n1\r\n}\r\n0\r\n";
            socket.write_all(reply.as_bytes()).await.expect("write");
            socket.flush().await.expect("flush");
            tokio::time::sleep(Duration::from_millis(20)).await;
            socket.write_all(b"\r\n").await.expect("write");
            socket.flush().await.expect("flush");
        }
    });
    (address, served)
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn a_reply_in_chunks_ends_at_its_last_chunk_and_the_connection_is_used_again() {
    let (address, served) = service().await;
    let endpoint = Endpoint::parse(&format!("http://{address}/v1/chat/completions")).expect("url");
    let request = format!(
        "POST /v1/chat/completions HTTP/1.1\r\nHost: {address}\r\nContent-Length: 2\r\n\
         Connection: keep-alive\r\n\r\n{{}}"
    );
    for _ in 0..3 {
        let started = Instant::now();
        let reply = intercambiar_persistente(&endpoint, &request, Duration::from_secs(5))
            .await
            .expect(
                "HELD: the reply was whole on the wire and the client waited for the service \
                 to close a connection it keeps",
            );
        assert_eq!(reply.status, 200);
        assert_eq!(reply.body, "{\"text\":\"155\"}");
        assert!(
            started.elapsed() < Duration::from_secs(2),
            "{:?}",
            started.elapsed()
        );
    }
    drop(endpoint);
    // The three requests went out on one connection: the service accepted one and saw three.
    served.abort();
}
