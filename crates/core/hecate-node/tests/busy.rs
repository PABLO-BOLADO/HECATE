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
/// The kind a node gives to a request its own engine refused (`REFUSED_KIND`).
const REFUSED: &str = "refused";
const NOT_TAKEN: &str = "the local engine failed: el motor respondió 400: needs an image";

/// When a stand-in cell was asked each of its questions.
type Asked = Arc<Mutex<Vec<Instant>>>;

/// A peer that answers `GET` with 200 and each question with a 502 of `message`, with the
/// kind of a busy service or without it ([`peer_that_waits`] takes any kind). Returns its address, how many questions it was
/// asked and when.
async fn peer(
    message: &'static str,
    busy: bool,
) -> (std::net::SocketAddr, Arc<AtomicUsize>, Asked) {
    peer_that_waits(message, busy.then_some(KIND), |_| Duration::ZERO).await
}

/// [`peer`], which answers its `n`-th question after `waits(n)`.
async fn peer_that_waits(
    message: &'static str,
    kind: Option<&'static str>,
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
                    if let Some(kind) = kind {
                        failure["error"]["kind"] = serde_json::json!(kind);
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
    // It is the only one that serves the model, so it is still the one asked: a peer left
    // alone goes after the others on this path, and is not taken out (the test below has
    // another to go to). What is asserted here is what the node says.
    let _ = completar(nodo.ingress, &question, Duration::from_secs(30)).await;
    let (peers, _) = set_aside(nodo.ingress).await;
    assert_eq!(peers["later"].as_u64(), Some(1), "{peers}");
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_busy_answer_to_a_request_sent_before_the_wait_does_not_begin_another() {
    // The first question is answered "busy" after 200 ms and the cell is left alone for a
    // second, to 1.2 s. The second, sent before the first was answered, is answered "busy"
    // at 1.6 s: after that wait, and to a request that was sent before it.
    let (slow, asked, _) = peer_that_waits(IN_WORDS, Some(KIND), |question| {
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

/// One model asked by name that two nodes serve, by a node that asks one of them at a time:
/// the one whose service said "later" is left alone for its second, and the requests of that
/// second go to the other, which answers. Before this the path of one model did not look at
/// what the node knew of its peers: every request was sent to the busy one and came back as
/// its failure, with a node that would have answered beside it.
///
/// With the reading of two at once that a node has unless told otherwise, both are asked
/// every time and the order between them is not what decides: the node is told to ask one.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn one_model_asked_by_name_goes_to_the_node_that_is_not_left_alone() {
    let (later, asked, _) = peer(IN_WORDS, true).await;
    let well = arrancar("well", "model-x", &[], &[]).await;
    let seed_later = format!("later=http://{later},model-x");
    let seed_well = format!("well=http://{},model-x", well.ingress);
    let nodo = arrancar(
        "cell-a",
        "model-a",
        &[
            "--replicated-read-fanout",
            "1",
            "--ingress-seed",
            &seed_later,
            "--ingress-seed",
            &seed_well,
        ],
        &[],
    )
    .await;

    let question = serde_json::json!({ "prompt": "Question?", "model_id": "model-x" });
    let mut statuses = Vec::new();
    let mut since_busy = None;
    for _ in 0..4 {
        let (status, reply) = completar(nodo.ingress, &question, Duration::from_secs(30))
            .await
            .expect("the node answers");
        if status == 502 && since_busy.is_none() {
            assert_eq!(
                reply["error"]["from"],
                serde_json::json!("later"),
                "{reply}"
            );
            since_busy = Some(Instant::now());
        }
        statuses.push(status);
    }
    // The router puts the busy one first, by its name (the test says nothing otherwise).
    assert_eq!(
        statuses[0], 502,
        "NOTHING SHOWN: the busy node was not the first asked: {statuses:?}"
    );
    let times = asked.load(Ordering::SeqCst);
    if since_busy.is_some_and(|at| at.elapsed() < Duration::from_millis(900)) {
        assert_eq!(
            (times, &statuses[1..]),
            (1, &[200_u16, 200, 200][..]),
            "STILL SENT TO THE BUSY ONE: {statuses:?}"
        );
    } else {
        // A machine too slow for four requests in the second the busy one is left alone
        // for: it may have had its second asking, and no more than that.
        assert!(times <= 2, "STILL SENT TO THE BUSY ONE: {statuses:?}");
    }
}

/// A node that is there and fails every question is set aside at three on the path of one
/// model too, and the node that serves the same model is asked from then on. The probe of
/// whether a peer is there used to forget its failures before each request, so on this path
/// three in a row were never reached.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_node_that_is_there_and_fails_every_question_is_set_aside_on_the_path_of_one_model() {
    let (broke, asked, _) = peer(BROKE, false).await;
    let well = arrancar("well", "model-x", &[], &[]).await;
    let seed_broke = format!("broke=http://{broke},model-x");
    let seed_well = format!("well=http://{},model-x", well.ingress);
    let nodo = arrancar(
        "cell-a",
        "model-a",
        &[
            "--replicated-read-fanout",
            "1",
            "--ingress-seed",
            &seed_broke,
            "--ingress-seed",
            &seed_well,
        ],
        &[],
    )
    .await;

    let question = serde_json::json!({ "prompt": "Question?", "model_id": "model-x" });
    let mut statuses = Vec::new();
    for request in 0..6 {
        if request == 1 || request == 2 {
            // Longer than a peer counts as just heard from (5 s), so that the second and the
            // third request have their probe, which the stand-in answers.
            tokio::time::sleep(Duration::from_millis(5300)).await;
        }
        let (status, _) = completar(nodo.ingress, &question, Duration::from_secs(30))
            .await
            .expect("the node answers");
        statuses.push(status);
    }
    assert_eq!(
        (asked.load(Ordering::SeqCst), statuses.as_slice()),
        (3, &[502_u16, 502, 502, 200, 200, 200][..]),
        "NEVER SET ASIDE, or asked while it was"
    );
    let (peers, _) = set_aside(nodo.ingress).await;
    assert_eq!(peers["broke"].as_u64(), Some(3), "{peers}");
}

/// A node whose own engine refuses a request it cannot take (a 400: an action model asked
/// without its picture, report 23.129) answers 502, and three of those set its cell aside
/// for everybody. Said with its kind it is a refusal of the request: nothing of the cell.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_cell_whose_engine_refuses_the_request_is_not_set_aside_and_is_named_when_passed_on() {
    let (refuses, asked, _) = peer_that_waits(NOT_TAKEN, Some(REFUSED), |_| Duration::ZERO).await;
    let (broken, _, _) = peer(BROKE, false).await;
    let seeds = [
        format!("refuses=http://{refuses},model-refuses"),
        format!("broken=http://{broken},model-broken"),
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
        ],
        &[],
    )
    .await;

    // Twice the three failures in a row a cell is set aside for; each is answered by the
    // cell that is left.
    ask(nodo.ingress, 0, 6).await;
    let (peers, cells) = set_aside(nodo.ingress).await;
    assert!(
        peers["broken"].as_u64() >= Some(3) && cells.to_string().contains("broken"),
        "the instrument: a cell that breaks is set aside: {peers} {cells}"
    );
    assert!(
        peers.get("refuses").is_none() && !cells.to_string().contains("refuses"),
        "DEFECT REPRODUCED: a cell that refused requests it cannot take was set aside: \
         {peers} {cells}"
    );
    assert_eq!(
        asked.load(Ordering::SeqCst),
        6,
        "it is there and is asked: a refusal of one request says nothing of the next"
    );

    // One model asked by name, which that node holds: the failure comes back with its kind
    // and with who said it.
    let question = serde_json::json!({ "prompt": "Question?", "model_id": "model-refuses" });
    let (status, reply) = completar(nodo.ingress, &question, Duration::from_secs(30))
        .await
        .expect("the node answers");
    assert_eq!(status, 502, "{reply}");
    assert_eq!(
        reply["error"]["kind"],
        serde_json::json!(REFUSED),
        "{reply}"
    );
    assert_eq!(
        reply["error"]["from"],
        serde_json::json!("refuses"),
        "BLAMED: whoever asked this node would not know whose engine refused: {reply}"
    );
    let (peers, _) = set_aside(nodo.ingress).await;
    assert!(peers.get("refuses").is_none(), "{peers}");
}
