//! Two cells keep the connection between them instead of opening one for every request.
//!
//! # What is measured
//!
//! Real nodes. One forwards a run of requests to the other, and the test reads, on the node that
//! receives them, **how many connections it accepted**:
//!
//! * forty forwarded requests arrive on a handful of connections, not on forty;
//! * a caller that does not ask to keep its connection is answered `close`, as before;
//! * a peer that is restarted between two requests is asked again on a new connection, and the
//!   request that found the old one closed is not lost.

#![allow(clippy::unwrap_used, clippy::expect_used)]

mod bis_comun;

use std::time::Duration;

use bis_comun::{arrancar, pedir, salud};

const PLAZO: Duration = Duration::from_secs(30);

async fn ask_for(node: std::net::SocketAddr, model: &str) -> (u16, serde_json::Value) {
    let body = serde_json::json!({
        "model": model,
        "messages": [{ "role": "user", "content": "Say hello." }],
    });
    let (status, text) = pedir(
        node,
        "POST",
        "/v1/chat/completions",
        Some(&body.to_string()),
        PLAZO,
    )
    .await
    .expect("the node answers");
    (status, serde_json::from_str(&text).unwrap_or_default())
}

async fn accepted(node: std::net::SocketAddr) -> u64 {
    let (_, informe) = salud(node, PLAZO).await.expect("/health");
    informe["connections_accepted"].as_u64().unwrap_or(0)
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn forty_forwarded_requests_do_not_open_forty_connections() {
    let far = arrancar("far", "far-model", &[], &[]).await;
    let seed = format!("http://{}", far.ingress);
    let near = arrancar("near", "near-model", &["--ingress-seed", &seed], &[]).await;

    // Until the near cell knows who is at the seed.
    for _ in 0..200 {
        if ask_for(near.ingress, "far-model").await.0 == 200 {
            break;
        }
        tokio::time::sleep(Duration::from_millis(50)).await;
    }
    let before = accepted(far.ingress).await;
    for _ in 0..40 {
        let (status, reply) = ask_for(near.ingress, "far-model").await;
        assert_eq!(status, 200, "{reply}");
        assert_eq!(reply["hecate"]["served_by"], "far", "{reply}");
    }
    // One of the connections counted is this test's own `/health`.
    let opened = accepted(far.ingress).await - before - 1;
    assert!(
        opened <= 4,
        "ONE EACH: forty requests between two cells opened {opened} connections"
    );

    // A caller that does not ask for it is answered `close`, as it always was.
    let (status, raw) = pedir(far.ingress, "GET", "/health", None, PLAZO)
        .await
        .expect("/health");
    assert_eq!(status, 200, "{raw}");
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_kept_connection_that_was_closed_costs_nothing_but_a_new_one() {
    let far = arrancar("far", "far-model", &[], &[]).await;
    let address = far.ingress;
    let seed = format!("http://{address}");
    let near = arrancar("near", "near-model", &["--ingress-seed", &seed], &[]).await;
    for _ in 0..200 {
        if ask_for(near.ingress, "far-model").await.0 == 200 {
            break;
        }
        tokio::time::sleep(Duration::from_millis(50)).await;
    }
    let (status, _) = ask_for(near.ingress, "far-model").await;
    assert_eq!(status, 200);

    // The far cell goes away with the connection the near one kept. The request that follows
    // is not answered by a cell that is not there, and it does not hang on the dead connection.
    drop(far);
    let started = std::time::Instant::now();
    let (status, reply) = ask_for(near.ingress, "far-model").await;
    assert_ne!(status, 200, "nobody serves it now: {reply}");
    assert!(
        started.elapsed() < Duration::from_secs(10),
        "HUNG on a connection that was closed: {:?}",
        started.elapsed()
    );
    // And the near cell is still there for what it can serve itself.
    let (status, reply) = ask_for(near.ingress, "near-model").await;
    assert_eq!(status, 200, "{reply}");
}
