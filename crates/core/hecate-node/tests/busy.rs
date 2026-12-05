//! A cell whose service says it is busy is left alone for a moment, and not set aside as a
//! cell that broke.
//!
//! # The defect
//!
//! A service asked too fast says so (429), and may go on saying so for longer than the tries
//! of the client of its cell. The node that had asked counted each of those as one more
//! failure in a row of the peer, and at three set it aside for half a minute as a cell that
//! broke: in four runs of 978 tasks through real cells, 1 to 8 such answers a run, three
//! in a row reached in three of the four (report 23.117). And until it was set aside every
//! question was sent to it first and paid the tries of its client before another cell was
//! asked.
//!
//! # The instrument
//!
//! A real node with its tissue on and stand-in cells that answer its probe and fail every
//! question with a 502: one as a node says the service of its cell is busy (`error.kind`),
//! one as a cell that broke, one with the words of a busy service and no kind. The node says
//! in `/health` which it has set aside, and the stand-ins say how many questions they were
//! asked and when.

#![allow(clippy::unwrap_used, clippy::expect_used)]

mod bis_comun;

use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};

use bis_comun::{arrancar, completar, salud};
use tokio::io::{AsyncReadExt, AsyncWriteExt};

/// The kind a node gives to a busy answer of the service of its own cell (`BUSY_KIND`).
const KIND: &str = "busy";
const IN_WORDS: &str = "the local engine failed: el motor respondió 429: rate limit reached";
const BROKE: &str = "the local engine failed: el motor respondió 500: out of memory";

/// When a stand-in cell was asked each of its questions.
type Asked = Arc<Mutex<Vec<Instant>>>;

/// A peer that answers `GET` with 200 and each question with a 502 of `message`, with the
/// kind of a busy service or without it. Returns its address, how many questions it was
/// asked and when.
async fn peer(
    message: &'static str,
    busy: bool,
) -> (std::net::SocketAddr, Arc<AtomicUsize>, Asked) {
    peer_that_waits(message, busy, |_| Duration::ZERO).await
}

/// [`peer`], which answers its `n`-th question after `waits(n)`.
async fn peer_that_waits(
    message: &'static str,
    busy: bool,
    waits: fn(usize) -> Duration,
) -> (std::net::SocketAddr, Arc<AtomicUsize>, Asked) {
    let listener = tokio::net::TcpListener::bind("127.0.0.1:0")
        .await
        .expect("bind");
    let address = listener.local_addr().expect("address");
    let asked = Arc::new(AtomicUsize::new(0));
    let when: Asked = Arc::default();
    let counted = Arc::clone(&asked);
    let noted = Arc::clone(&when);
    tokio::spawn(async move {
        while let Ok((mut stream, _)) = listener.accept().await {
            let counted = Arc::clone(&counted);
            let noted = Arc::clone(&noted);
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
                    let question = counted.fetch_add(1, Ordering::SeqCst);
                    noted.lock().expect("lock").push(Instant::now());
                    tokio::time::sleep(waits(question)).await;
                    let mut failure =
                        serde_json::json!({ "error": { "status": 502, "message": message } });
                    if busy {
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
    (address, asked, when)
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
            "NO ANSWER: a cell was busy and no other answered in its place: {reply}"
        );
    }
}

/// What the node says of its peers and of the cells of its tissue: those set aside now.
async fn set_aside(ingress: std::net::SocketAddr) -> (serde_json::Value, serde_json::Value) {
    let (_, report) = salud(ingress, Duration::from_secs(5))
        .await
        .expect("/health");
    (
        report["peers_degraded"].clone(),
        report["tissue"]["composition"]["down"].clone(),
    )
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_cell_whose_service_is_busy_is_left_alone_for_a_moment_and_one_that_broke_is_set_aside() {
    let (later, later_asked, _) = peer(IN_WORDS, true).await;
    let (broken, _, _) = peer(BROKE, false).await;
    let (worded, _, _) = peer(IN_WORDS, false).await;
    let seeds = [
        format!("later=http://{later},model-later"),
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
    let (peers, cells) = set_aside(nodo.ingress).await;
    assert!(
        peers["broken"].as_u64() >= Some(3) && peers["worded"].as_u64() >= Some(3),
        "the instrument: a cell that breaks is set aside as a peer at its third failure, and \
         the words of a busy service without the kind a node gives them are a failure: {peers}"
    );
    let down: Vec<&str> = cells
        .as_array()
        .expect("cells that are down")
        .iter()
        .filter_map(serde_json::Value::as_str)
        .collect();
    assert!(
        down.contains(&"broken") && down.contains(&"worded"),
        "the instrument: both are down as cells of the tissue: {cells}"
    );
    assert!(
        !down.contains(&"later"),
        "DEFECT REPRODUCED: a cell whose service said it is busy was taken for one that fell: \
         {cells}"
    );
    let asked = later_asked.load(Ordering::SeqCst);
    assert!(
        (1..4).contains(&asked),
        "ASKED EVERY TIME: a cell that said it is busy was asked {asked} of 4 questions that \
         followed at once"
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_busy_cell_is_asked_again_after_a_wait_that_grows_while_it_goes_on_saying_so() {
    let (later, asked, when) = peer(IN_WORDS, true).await;
    let seed = format!("later=http://{later},model-later");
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

    // Questions one after another for a little over seven seconds: the cell is asked at the
    // start, then after 1 s, then 2 s after that, then 4 s after that (1 + 2 + 4 = 7).
    let began = Instant::now();
    let mut question = 0;
    while began.elapsed() < Duration::from_millis(7600) {
        ask(nodo.ingress, question, 1).await;
        question += 1;
        tokio::time::sleep(Duration::from_millis(50)).await;
    }
    let times = when.lock().expect("lock").clone();
    assert_eq!(
        asked.load(Ordering::SeqCst),
        4,
        "of {question} questions in {:?}, asked at {:?}",
        began.elapsed(),
        times
            .iter()
            .map(|at| at.duration_since(began))
            .collect::<Vec<_>>()
    );
    let between: Vec<Duration> = times.windows(2).map(|pair| pair[1] - pair[0]).collect();
    for (gap, least) in between.iter().zip([1_u64, 2, 4]) {
        assert!(
            *gap >= Duration::from_secs(least)
                && *gap < Duration::from_secs(least) + Duration::from_millis(900),
            "NOT DOUBLED: the waits between its askings were {between:?}, for 1, 2 and 4 s"
        );
    }
    // It is listed as left alone, with how many times it said so, and is not down.
    let (peers, cells) = set_aside(nodo.ingress).await;
    assert_eq!(peers["later"].as_u64(), Some(4), "{peers}");
    assert_eq!(
        cells,
        serde_json::json!([]),
        "a cell that is there is not one that fell"
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_node_that_passes_on_the_busy_answer_of_another_names_who_said_it() {
    let (later, asked, _) = peer(IN_WORDS, true).await;
    let seed = format!("later=http://{later},model-later");
    let nodo = arrancar("cell-a", "model-a", &["--ingress-seed", &seed], &[]).await;

    // One model asked by name, which another node holds: this node passes the request on,
    // and the failure back.
    let question = serde_json::json!({ "prompt": "Question?", "model_id": "model-later" });
    let (status, reply) = completar(nodo.ingress, &question, Duration::from_secs(30))
        .await
        .expect("the node answers");
    assert_eq!(status, 502, "{reply}");
    assert_eq!(reply["error"]["kind"], serde_json::json!(KIND), "{reply}");
    assert_eq!(
        reply["error"]["from"],
        serde_json::json!("later"),
        "BLAMED: whoever asked this node would take it for the one whose service is busy: \
         {reply}"
    );
    assert_eq!(asked.load(Ordering::SeqCst), 1);
    // On this path the node asks a peer whether it is there before each request. That it
    // is there does not forget that it said it is busy: the node goes on saying so.
    //
    // NOT MENDED, and older than this: on this path a peer that is set aside or left alone
    // is still the one a request for its model is sent to. What is asserted here is what
    // the node says, not that it asks nobody.
    let _ = completar(nodo.ingress, &question, Duration::from_secs(30)).await;
    let (peers, _) = set_aside(nodo.ingress).await;
    assert_eq!(peers["later"].as_u64(), Some(1), "{peers}");
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_busy_answer_to_a_request_sent_before_the_wait_does_not_begin_another() {
    // The first question is answered "busy" after 200 ms and the cell is left alone for a
    // second, to 1.2 s. The second, sent before the first was answered, is answered "busy"
    // at 1.6 s: after that wait, and to a request that was sent before it.
    let (slow, asked, _) = peer_that_waits(IN_WORDS, true, |question| {
        Duration::from_millis(if question == 0 { 200 } else { 1600 })
    })
    .await;
    let seed = format!("slow=http://{slow},model-slow");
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
    let ingress = nodo.ingress;
    let first = tokio::spawn(async move { ask(ingress, 0, 1).await });
    tokio::time::sleep(Duration::from_millis(60)).await;
    let second = tokio::spawn(async move { ask(ingress, 1, 1).await });
    first.await.expect("the first question");
    second.await.expect("the second question");
    assert_eq!(
        asked.load(Ordering::SeqCst),
        2,
        "the instrument: both questions were sent to the cell before it said it is busy"
    );
    let (peers, _) = set_aside(nodo.ingress).await;
    assert!(
        peers.get("slow").is_none(),
        "LEFT ALONE AGAIN: a busy answer to a request sent before the wait began another,          of two seconds: {peers}"
    );
}
