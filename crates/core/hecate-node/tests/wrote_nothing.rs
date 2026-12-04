//! A cell whose model wrote nothing is not set aside as a cell that broke.
//!
//! # The defect
//!
//! A model that thinks before it answers can spend the whole room it is given and write
//! nothing. Its cell says so with a 502. The node that had asked counted that as one more
//! failure in a row of the peer, and at three set the peer aside for half a minute: in a run of
//! 978 tasks through real cells, 49 such answers and 16 of a service asked too fast left a cell
//! that was up out of 113 of the tasks of its kinds (report 23.115).
//!
//! # The instrument
//!
//! A real node with its tissue on and stand-in cells that answer its probe and fail every
//! question with a 502: one as a node says its model wrote nothing (`error.kind`), one as a
//! cell that broke, one with the words of an answer of nothing and no kind (a reply some other
//! node rewrote), one that breaks twice, writes nothing twice and breaks again, and one that
//! only ever writes nothing. After the same questions, the node says in `/health` which it has
//! set aside, and the stand-ins say how many questions they were asked.

#![allow(clippy::unwrap_used, clippy::expect_used)]

mod bis_comun;

use std::sync::Arc;
use std::sync::atomic::{AtomicUsize, Ordering};
use std::time::Duration;

use bis_comun::{arrancar, completar, salud};
use tokio::io::{AsyncReadExt, AsyncWriteExt};

/// The kind a node gives to an answer of nothing of its own cell (`WROTE_NOTHING_KIND`).
const KIND: &str = "wrote_nothing";
const IN_WORDS: &str = "the local engine failed: el motor respondió 502: the model used its 256 \
                        tokens and did not answer: ask with more room (max_tokens)";
const BROKE: &str = "the local engine failed: el motor respondió 500: out of memory";

/// What a stand-in cell answers to its `n`-th question: the message of its 502 and whether it
/// carries the kind of an answer of nothing.
type Script = fn(usize) -> (&'static str, bool);

/// A peer that answers `GET` with 200 and each question with the 502 its script says.
/// Returns its address and how many questions it was asked.
async fn peer(script: Script) -> (std::net::SocketAddr, Arc<AtomicUsize>) {
    let listener = tokio::net::TcpListener::bind("127.0.0.1:0")
        .await
        .expect("bind");
    let address = listener.local_addr().expect("address");
    let asked = Arc::new(AtomicUsize::new(0));
    let counted = Arc::clone(&asked);
    tokio::spawn(async move {
        while let Ok((mut stream, _)) = listener.accept().await {
            let counted = Arc::clone(&counted);
            tokio::spawn(async move {
                let mut raw = Vec::new();
                let mut chunk = [0_u8; 4096];
                // Head, then as much body as the head says.
                let wanted = loop {
                    let Ok(read) = stream.read(&mut chunk).await else {
                        return;
                    };
                    if read == 0 {
                        return;
                    }
                    raw.extend_from_slice(&chunk[..read]);
                    if let Some(end) = raw.windows(4).position(|window| window == b"\r\n\r\n") {
                        let head = String::from_utf8_lossy(&raw[..end]).to_lowercase();
                        let length = head
                            .lines()
                            .find_map(|line| line.strip_prefix("content-length:"))
                            .and_then(|value| value.trim().parse::<usize>().ok())
                            .unwrap_or(0);
                        break end + 4 + length;
                    }
                };
                while raw.len() < wanted {
                    let Ok(read) = stream.read(&mut chunk).await else {
                        return;
                    };
                    if read == 0 {
                        break;
                    }
                    raw.extend_from_slice(&chunk[..read]);
                }
                let (status, body) = if raw.starts_with(b"GET ") {
                    ("200 OK", serde_json::json!({ "status": "ok" }))
                } else {
                    let (message, of_nothing) = script(counted.fetch_add(1, Ordering::SeqCst));
                    let mut failure =
                        serde_json::json!({ "error": { "status": 502, "message": message } });
                    if of_nothing {
                        failure["error"]["kind"] = serde_json::json!(KIND);
                    }
                    ("502 Bad Gateway", failure)
                };
                let body = body.to_string();
                let reply = format!(
                    "HTTP/1.1 {status}\r\nContent-Type: application/json\r\n\
                     Content-Length: {}\r\nConnection: close\r\n\r\n{body}",
                    body.len()
                );
                let _ = stream.write_all(reply.as_bytes()).await;
                let _ = stream.shutdown().await;
            });
        }
    });
    (address, asked)
}

/// Asks the tissue `times` questions; it answers each with the cell that is left.
async fn ask(ingress: std::net::SocketAddr, from: usize, times: usize) {
    for asked in from..from + times {
        let (status, reply) = completar(
            ingress,
            &serde_json::json!({ "prompt": format!("Question {asked}?") }),
            Duration::from_secs(30),
        )
        .await
        .expect("the tissue answers");
        assert_eq!(status, 200, "{reply}");
        // Another cell was asked and the caller has its answer.
        assert!(
            reply["text"].as_str().is_some_and(|text| !text.is_empty()),
            "NO ANSWER: a cell failed and no other answered in its place: {reply}"
        );
    }
}

/// The peers and the cells of the tissue the node says it has set aside, as one text.
async fn set_aside(ingress: std::net::SocketAddr) -> String {
    let (_, report) = salud(ingress, Duration::from_secs(5))
        .await
        .expect("/health");
    format!(
        "peers {} cells {}",
        report["peers_degraded"], report["tissue"]["composition"]["down"]
    )
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_cell_whose_model_wrote_nothing_is_not_set_aside_and_one_that_broke_is() {
    let (empty, empty_asked) = peer(|_| (IN_WORDS, true)).await;
    let (broken, _) = peer(|_| (BROKE, false)).await;
    let (worded, _) = peer(|_| (IN_WORDS, false)).await;
    let seeds = [
        format!("empty=http://{empty},model-empty"),
        format!("broken=http://{broken},model-broken"),
        format!("worded=http://{worded},model-worded"),
    ];
    let nodo = arrancar(
        "cell-a",
        "model-a",
        &[
            "--tissue-activate",
            "all",
            "--tissue",
            "choose",
            "--ingress-seed",
            &seeds[0],
            "--ingress-seed",
            &seeds[1],
            "--ingress-seed",
            &seeds[2],
        ],
        &[],
    )
    .await;

    // One more than the three failures in a row a cell is set aside for.
    ask(nodo.ingress, 0, 4).await;
    let aside = set_aside(nodo.ingress).await;
    assert_eq!(
        aside.matches("broken").count(),
        2,
        "the instrument: a cell that breaks four times in a row is set aside, as a peer and as \
         a cell of the tissue: {aside}"
    );
    assert!(
        !aside.contains("empty"),
        "DEFECT REPRODUCED: a cell that was reached and whose model wrote nothing was set aside \
         as one that broke: {aside}"
    );
    assert_eq!(
        aside.matches("worded").count(),
        2,
        "NOT COUNTED: the words of an answer of nothing, without the kind a node gives it, \
         kept a failing cell from being set aside: {aside}"
    );
    assert_eq!(
        empty_asked.load(Ordering::SeqCst),
        4,
        "a cell that is not set aside is asked every question"
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn an_answer_of_nothing_neither_adds_to_the_failures_a_cell_had_nor_forgets_them() {
    // Breaks twice, writes nothing twice, breaks from then on.
    let (mixed, asked) = peer(|n| {
        if (2..4).contains(&n) {
            (IN_WORDS, true)
        } else {
            (BROKE, false)
        }
    })
    .await;
    let seed = format!("mixed=http://{mixed},model-mixed");
    let nodo = arrancar(
        "cell-a",
        "model-a",
        &[
            "--tissue-activate",
            "all",
            "--tissue",
            "choose",
            "--ingress-seed",
            &seed,
        ],
        &[],
    )
    .await;

    ask(nodo.ingress, 0, 4).await;
    assert_eq!(asked.load(Ordering::SeqCst), 4, "asked each question once");
    let aside = set_aside(nodo.ingress).await;
    assert!(
        !aside.contains("mixed"),
        "COUNTED: two failures and two answers of nothing made the three in a row a cell is \
         set aside for: {aside}"
    );
    ask(nodo.ingress, 4, 1).await;
    let aside = set_aside(nodo.ingress).await;
    assert_eq!(
        aside.matches("mixed").count(),
        2,
        "FORGOTTEN: the answers of nothing wiped the two failures the cell had, and its third \
         did not set it aside: {aside}"
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_cell_that_only_ever_writes_nothing_is_not_asked_first_for_ever() {
    let (empty, asked) = peer(|_| (IN_WORDS, true)).await;
    let seed = format!("empty=http://{empty},model-empty");
    let nodo = arrancar(
        "cell-a",
        "model-a",
        &[
            "--tissue-activate",
            "all",
            "--tissue",
            "choose",
            "--ingress-seed",
            &seed,
        ],
        &[],
    )
    .await;

    // Twice the three failures in a row a cell that broke is set aside for.
    ask(nodo.ingress, 0, 5).await;
    assert!(!set_aside(nodo.ingress).await.contains("empty"));
    ask(nodo.ingress, 5, 1).await;
    let aside = set_aside(nodo.ingress).await;
    assert!(
        aside.contains("peers {\"empty\":6}"),
        "FIRST FOR EVER: six answers of nothing in a row and the cell is still asked: {aside}"
    );
    assert!(
        aside.ends_with("cells []"),
        "a cell that was reached is not one that fell: {aside}"
    );
    // Left alone: the questions that follow do not pay its room.
    ask(nodo.ingress, 6, 3).await;
    assert_eq!(
        asked.load(Ordering::SeqCst),
        6,
        "ASKED: a cell left alone for writing nothing was asked all the same"
    );
}
