//! A caller that reads a stream is written to while the engine writes.
//!
//! # What is measured
//!
//! A real node in front of a fake engine that speaks the chat dialect with `stream: true` and
//! pauses between the pieces it writes. The test reads the node's reply **off the socket, with a
//! clock**:
//!
//! * asked for the model of the cell, the first piece reaches the caller long before the engine
//!   has finished, the pieces add up to the answer, and the last event says `incremental: true`;
//! * asked the same without `stream`, the answer is the same text, whole;
//! * a tissue of two cells compares their answers before returning one: the caller still gets
//!   well-formed events, in one piece, and is told `incremental: false`;
//! * an engine that fails is an error with its status, not an empty stream.

#![allow(clippy::unwrap_used, clippy::expect_used)]

mod bis_comun;

use std::time::{Duration, Instant};

use bis_comun::{arrancar_sin_motor, pedir, servidor_falso_que_contesta};
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::TcpListener;

const PAUSE: Duration = Duration::from_millis(350);
const PIECES: [&str; 3] = ["The answer", " is", " 42."];

async fn read_request(socket: &mut tokio::net::TcpStream) -> String {
    let mut data = Vec::new();
    let mut buffer = vec![0_u8; 8192];
    loop {
        let read = socket.read(&mut buffer).await.unwrap_or(0);
        if read == 0 {
            break;
        }
        data.extend_from_slice(&buffer[..read]);
        let text = String::from_utf8_lossy(&data);
        if let Some(end) = text.find("\r\n\r\n") {
            let length = text[..end]
                .lines()
                .find_map(|line| line.strip_prefix("Content-Length: "))
                .and_then(|value| value.trim().parse::<usize>().ok())
                .unwrap_or(0);
            if data.len() >= end + 4 + length {
                break;
            }
        }
    }
    String::from_utf8_lossy(&data).into_owned()
}

async fn reply(socket: &mut tokio::net::TcpStream, status: &str, body: &str) {
    let reply = format!(
        "HTTP/1.1 {status}\r\nContent-Type: application/json\r\nContent-Length: {}\r\n\
         Connection: close\r\n\r\n{body}",
        body.len()
    );
    let _ = socket.write_all(reply.as_bytes()).await;
    let _ = socket.shutdown().await;
}

/// A fake `llama-server`: healthy, and it answers a chat request whole or in pieces as asked.
/// With `fails`, every chat request is a `500`.
async fn engine(fails: bool) -> String {
    engine_that_remembers(fails).await.0
}

/// What an engine was sent, request by request.
type Seen = std::sync::Arc<std::sync::Mutex<Vec<String>>>;

/// [`engine`], and every request it was sent that is not a look at its health.
async fn engine_that_remembers(fails: bool) -> (String, Seen) {
    let listener = TcpListener::bind("127.0.0.1:0").await.expect("bind");
    let address = listener.local_addr().expect("address").to_string();
    let seen = Seen::default();
    let kept = std::sync::Arc::clone(&seen);
    tokio::spawn(async move {
        loop {
            let Ok((mut socket, _)) = listener.accept().await else {
                return;
            };
            let kept = std::sync::Arc::clone(&kept);
            tokio::spawn(async move {
                let request = read_request(&mut socket).await;
                if request.starts_with("GET ") {
                    reply(&mut socket, "200 OK", r#"{"status":"ok"}"#).await;
                    return;
                }
                kept.lock()
                    .unwrap_or_else(std::sync::PoisonError::into_inner)
                    .push(request.clone());
                if fails {
                    reply(
                        &mut socket,
                        "500 Internal Server Error",
                        r#"{"error":"the model is not loaded"}"#,
                    )
                    .await;
                    return;
                }
                if !request.contains("\"stream\":true") {
                    let body = serde_json::json!({
                        "choices": [{ "message": { "role": "assistant", "content": PIECES.concat() } }],
                        "usage": { "completion_tokens": 3 },
                    });
                    reply(&mut socket, "200 OK", &body.to_string()).await;
                    return;
                }
                let _ = socket
                    .write_all(
                        b"HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\n\
                          Transfer-Encoding: chunked\r\nConnection: close\r\n\r\n",
                    )
                    .await;
                for piece in PIECES {
                    let chunk =
                        serde_json::json!({ "choices": [{ "delta": { "content": piece } }] });
                    let event = format!("data: {chunk}\n\n");
                    let framed = format!("{:x}\r\n{event}\r\n", event.len());
                    let _ = socket.write_all(framed.as_bytes()).await;
                    let _ = socket.flush().await;
                    tokio::time::sleep(PAUSE).await;
                }
                // What it wrote, counted, as an engine says it at the end of a stream: the
                // same count its whole answer carries.
                let usage =
                    serde_json::json!({ "choices": [], "usage": { "completion_tokens": 3 } });
                let event = format!("data: {usage}\n\n");
                let framed = format!("{:x}\r\n{event}\r\n", event.len());
                let _ = socket.write_all(framed.as_bytes()).await;
                let _ = socket
                    .write_all(b"e\r\ndata: [DONE]\n\n\r\n0\r\n\r\n")
                    .await;
                let _ = socket.shutdown().await;
            });
        }
    });
    (format!("http://{address}"), seen)
}

/// Posts a chat request and reads the reply as it arrives: the status, and every event with the
/// time it was read at.
async fn stream_of(
    node: std::net::SocketAddr,
    body: &serde_json::Value,
) -> (u16, Vec<(serde_json::Value, Duration)>, Duration) {
    stream_at(node, "/v1/chat/completions", body).await
}

/// The events a node writes when `path` is asked with `body`, each with when it arrived.
async fn stream_at(
    node: std::net::SocketAddr,
    path: &str,
    body: &serde_json::Value,
) -> (u16, Vec<(serde_json::Value, Duration)>, Duration) {
    let started = Instant::now();
    let mut socket = tokio::net::TcpStream::connect(node).await.expect("connect");
    let body = body.to_string();
    let request = format!(
        "POST {path} HTTP/1.1\r\nHost: {node}\r\nContent-Type: application/json\r\n\
         Content-Length: {}\r\nConnection: close\r\n\r\n{body}",
        body.len()
    );
    socket.write_all(request.as_bytes()).await.expect("write");
    let mut raw = String::new();
    let mut events: Vec<(serde_json::Value, Duration)> = Vec::new();
    let mut parsed_to = 0;
    let mut buffer = vec![0_u8; 8192];
    loop {
        let read = socket.read(&mut buffer).await.unwrap_or(0);
        if read == 0 {
            break;
        }
        raw.push_str(&String::from_utf8_lossy(&buffer[..read]));
        let Some(head) = raw.find("\r\n\r\n") else {
            continue;
        };
        let from = parsed_to.max(head + 4);
        while let Some(end) = raw[from.max(parsed_to)..].find("\n\n") {
            let start = from.max(parsed_to);
            let frame = raw[start..start + end].trim().to_owned();
            parsed_to = start + end + 2;
            if let Some(data) = frame.strip_prefix("data: ")
                && data != "[DONE]"
                && let Ok(value) = serde_json::from_str::<serde_json::Value>(data)
            {
                events.push((value, started.elapsed()));
            }
        }
    }
    let status = raw
        .split_whitespace()
        .nth(1)
        .and_then(|code| code.parse().ok())
        .unwrap_or(0);
    (status, events, started.elapsed())
}

fn text_of(events: &[(serde_json::Value, Duration)]) -> String {
    events
        .iter()
        .filter_map(|(event, _)| event["choices"][0]["delta"]["content"].as_str())
        .collect()
}

fn question(model: &str, stream: bool) -> serde_json::Value {
    serde_json::json!({
        "model": model,
        "stream": stream,
        "messages": [{ "role": "user", "content": "What is the answer?" }],
    })
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn the_first_piece_reaches_the_caller_while_the_engine_is_still_writing() {
    let endpoint = engine(false).await;
    let cell = arrancar_sin_motor(
        "cell",
        "slow-model",
        &["--backend", "llama_cpp", "--backend-endpoint", &endpoint],
        &[],
    )
    .await;

    let (status, events, total) = stream_of(cell.ingress, &question("slow-model", true)).await;
    assert_eq!(status, 200, "{events:?}");
    assert_eq!(
        text_of(&events),
        PIECES.concat(),
        "the pieces add up to the answer"
    );
    let first_text = events
        .iter()
        .find(|(event, _)| event["choices"][0]["delta"]["content"].is_string())
        .map(|(_, at)| *at)
        .expect("a piece");
    assert!(
        first_text + PAUSE * 2 <= total,
        "LATE: the first piece reached the caller at {first_text:?} of {total:?}: the node held \
         the answer until the engine finished"
    );
    let (last, _) = events.last().expect("a last event");
    assert_eq!(last["choices"][0]["finish_reason"], "stop");
    assert_eq!(
        last["hecate"]["incremental"],
        serde_json::json!(true),
        "{last}"
    );
    assert_eq!(last["hecate"]["served_by"], "cell");
    assert_eq!(events[0].0["choices"][0]["delta"]["role"], "assistant");

    // The same question without a stream: the same text, whole.
    let (status, body) = pedir(
        cell.ingress,
        "POST",
        "/v1/chat/completions",
        Some(&question("slow-model", false).to_string()),
        Duration::from_secs(30),
    )
    .await
    .expect("the node answers");
    assert_eq!(status, 200, "{body}");
    let whole: serde_json::Value = serde_json::from_str(&body).unwrap_or_default();
    assert_eq!(whole["choices"][0]["message"]["content"], PIECES.concat());
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_tissue_of_several_cells_answers_in_one_piece_and_says_so() {
    let endpoint = engine(false).await;
    let other = servidor_falso_que_contesta("b", false, PIECES.concat()).await;
    let seed = format!("b=http://{},qwen2.5-3b", other.direccion);
    let cell = arrancar_sin_motor(
        "cell",
        "llama-3.2-3b",
        &[
            "--backend",
            "llama_cpp",
            "--backend-endpoint",
            &endpoint,
            "--tissue",
            "choose",
            "--ingress-seed",
            &seed,
        ],
        &[],
    )
    .await;
    let (status, events, _) = stream_of(cell.ingress, &question("hecate", true)).await;
    assert_eq!(status, 200, "{events:?}");
    assert_eq!(text_of(&events), PIECES.concat());
    let (last, _) = events.last().expect("a last event");
    assert_eq!(
        last["hecate"]["incremental"],
        serde_json::json!(false),
        "two cells proposed and were compared whole: nothing was sent as it was written: {last}"
    );
    assert_eq!(
        last["hecate"]["tissue"]["composition"], "unanimous",
        "{last}"
    );

    // What it did send while it worked: which cells it asked, and each one as it answered,
    // before the answer and apart from it.
    let steps: Vec<&serde_json::Value> = events
        .iter()
        .map(|(event, _)| &event["hecate"]["progress"])
        .filter(|step| !step.is_null())
        .collect();
    let mut asked: Vec<&str> = steps
        .iter()
        .filter_map(|step| step["asked"].as_array())
        .flatten()
        .filter_map(serde_json::Value::as_str)
        .collect();
    asked.sort_unstable();
    assert_eq!(
        asked,
        ["b", "cell"],
        "SILENT: the tissue did not say which cells it asked: {events:?}"
    );
    let mut answered: Vec<&str> = steps
        .iter()
        .filter_map(|step| step["answered"].as_str())
        .collect();
    answered.sort_unstable();
    assert_eq!(answered, ["b", "cell"], "{events:?}");
    let first_step = events
        .iter()
        .position(|(event, _)| !event["hecate"]["progress"].is_null())
        .expect("a step");
    let first_text = events
        .iter()
        .position(|(event, _)| event["choices"][0]["delta"]["content"].is_string())
        .expect("the answer");
    assert!(first_step < first_text, "the steps come before the answer");
    assert!(
        steps
            .iter()
            .all(|step| step.get("text").is_none() && step.get("content").is_none()),
        "a step says what the tissue does, never what a cell wrote"
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn an_engine_that_fails_is_an_error_and_not_an_empty_stream() {
    let endpoint = engine(true).await;
    let cell = arrancar_sin_motor(
        "cell",
        "broken-model",
        &["--backend", "llama_cpp", "--backend-endpoint", &endpoint],
        &[],
    )
    .await;
    let (status, body) = pedir(
        cell.ingress,
        "POST",
        "/v1/chat/completions",
        Some(&question("broken-model", true).to_string()),
        Duration::from_secs(30),
    )
    .await
    .expect("the node answers");
    assert_eq!(status, 502, "{body}");
    assert!(
        body.contains("not loaded"),
        "the engine's reason reaches the caller: {body}"
    );
}

/// A caller that reads a stream and says it reads no confidence, of a model it names: the
/// engine is asked for the stream without the probability of every token, and for what it
/// wrote in their place; the pieces still reach the caller, and they add up to the answer.
/// A caller that says nothing is served as before the option existed.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_stream_whose_caller_reads_no_confidence_does_not_ask_the_engine_for_it() {
    let (endpoint, seen) = engine_that_remembers(false).await;
    let cell = arrancar_sin_motor(
        "cell-spared",
        "slow-model",
        &["--backend", "llama_cpp", "--backend-endpoint", &endpoint],
        &[],
    )
    .await;
    let asked = |mark: &str, reads: Option<bool>| {
        let mut body = serde_json::json!({
            "model": "slow-model",
            "stream": true,
            "messages": [{ "role": "user", "content": mark }],
        });
        if let Some(reads) = reads {
            body["logprobs"] = serde_json::json!(reads);
        }
        body
    };
    let sent = |mark: &str| {
        seen.lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .iter()
            .find(|request| request.contains(mark))
            .cloned()
            .unwrap_or_else(|| panic!("the engine was never sent {mark}"))
    };

    let (status, events, _) = stream_of(cell.ingress, &asked("mark-spared", Some(false))).await;
    assert_eq!(status, 200, "{events:?}");
    assert_eq!(text_of(&events), PIECES.concat(), "{events:?}");
    let spared = sent("mark-spared");
    assert!(spared.contains("\"stream\":true"), "{spared}");
    assert!(
        !spared.contains("\"logprobs\":true"),
        "NOT SPARED: the caller reads no confidence and the engine was asked for it: {spared}"
    );
    assert!(
        spared.contains("\"include_usage\":true"),
        "what the engine wrote is not asked for, and would be counted by its pieces: {spared}"
    );

    let (status, events, _) = stream_of(cell.ingress, &asked("mark-silent", None)).await;
    assert_eq!(status, 200, "{events:?}");
    assert_eq!(text_of(&events), PIECES.concat(), "{events:?}");
    assert!(
        sent("mark-silent").contains("\"logprobs\":true"),
        "a caller that said nothing is served as before: the engine is asked"
    );

    let (status, _, _) = stream_of(cell.ingress, &asked("mark-wanted", Some(true))).await;
    assert_eq!(status, 200);
    assert!(sent("mark-wanted").contains("\"logprobs\":true"));
}

/// Every piece a cell wrote that was sent apart from the answer (`hecate.writing`), with when
/// it arrived.
fn writing_of(events: &[(serde_json::Value, Duration)]) -> Vec<(&serde_json::Value, Duration)> {
    events
        .iter()
        .filter(|(event, _)| !event["hecate"]["writing"].is_null())
        .map(|(event, at)| (&event["hecate"]["writing"], *at))
        .collect()
}

/// A tissue of two cells, the other a specialist of a niche the question is not of, puts the
/// question to one: no cell waits in reserve, so nothing can take the answer's place once
/// the cell starts. The caller reads the answer of the tissue while it is written.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_tissue_that_asks_one_cell_of_this_node_and_cannot_replace_it_answers_as_it_is_written() {
    let endpoint = engine(false).await;
    let other = servidor_falso_que_contesta("b", false, "something else".to_owned()).await;
    let seed = format!(
        "b=http://{},qwen2.5-3b,role:specialist:heraldry",
        other.direccion
    );
    let cell = arrancar_sin_motor(
        "cell",
        "llama-3.2-3b",
        &[
            "--backend",
            "llama_cpp",
            "--backend-endpoint",
            &endpoint,
            "--tissue",
            "choose",
            "--ingress-seed",
            &seed,
        ],
        &[],
    )
    .await;
    let (status, events, total) = stream_of(cell.ingress, &question("hecate", true)).await;
    assert_eq!(status, 200, "{events:?}");
    assert_eq!(text_of(&events), PIECES.concat(), "{events:?}");
    let (last, _) = events.last().expect("a last event");
    assert!(
        last["hecate"]["tissue"].is_object(),
        "it is the tissue that answered: {last}"
    );
    assert_eq!(
        last["hecate"]["tissue"]["generations"],
        serde_json::json!(1),
        "one cell was asked: {last}"
    );
    assert_eq!(
        last["hecate"]["tissue"]["reserve_held"],
        serde_json::json!(0),
        "{last}"
    );
    let pieces: Vec<Duration> = events
        .iter()
        .filter(|(event, _)| event["choices"][0]["delta"]["content"].is_string())
        .map(|(_, at)| *at)
        .collect();
    assert_eq!(pieces.len(), PIECES.len(), "{events:?}");
    assert!(
        pieces[0] + PAUSE * 2 <= total,
        "LATE: the first piece of the tissue's answer reached the caller at {:?} of {total:?}",
        pieces[0]
    );
    assert_eq!(
        last["hecate"]["incremental"],
        serde_json::json!(true),
        "{last}"
    );
    assert!(
        writing_of(&events).is_empty(),
        "what is sent as the answer is not sent a second time beside it: {events:?}"
    );
}

/// Told to ask one cell first, a tissue of two voices keeps the other in reserve: the answer
/// of the first may still be replaced. What it writes reaches the caller as it is written,
/// apart from the answer; the answer arrives whole, as it did.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn what_one_cell_writes_that_may_be_replaced_is_shown_apart_and_the_answer_arrives_whole() {
    let endpoint = engine(false).await;
    let other = servidor_falso_que_contesta("b", false, PIECES.concat()).await;
    let seed = format!("b=http://{},qwen2.5-3b", other.direccion);
    let cell = arrancar_sin_motor(
        "cell",
        "llama-3.2-3b",
        &[
            "--backend",
            "llama_cpp",
            "--backend-endpoint",
            &endpoint,
            "--tissue",
            "choose",
            "--tissue-first",
            "one",
            "--ingress-seed",
            &seed,
        ],
        &[],
    )
    .await;
    let (status, events, total) = stream_of(cell.ingress, &question("hecate", true)).await;
    assert_eq!(status, 200, "{events:?}");
    let (last, _) = events.last().expect("a last event");
    assert_eq!(
        last["hecate"]["tissue"]["generations"],
        serde_json::json!(1),
        "{last}"
    );
    assert_eq!(
        last["hecate"]["tissue"]["reserve_held"],
        serde_json::json!(1),
        "{last}"
    );

    // The answer: one piece, at the end, and said to be so.
    let answer: Vec<&(serde_json::Value, Duration)> = events
        .iter()
        .filter(|(event, _)| event["choices"][0]["delta"]["content"].is_string())
        .collect();
    assert_eq!(
        answer.len(),
        1,
        "the answer is not sent in pieces: {events:?}"
    );
    assert_eq!(text_of(&events), PIECES.concat());
    assert_eq!(
        last["hecate"]["incremental"],
        serde_json::json!(false),
        "{last}"
    );

    // The writing: every piece, in order, of one attempt of one cell, long before the end,
    // in events that carry no text of the answer.
    let writing = writing_of(&events);
    let text: String = writing
        .iter()
        .filter_map(|(piece, _)| piece["text"].as_str())
        .collect();
    assert_eq!(text, PIECES.concat(), "{events:?}");
    let numbers: Vec<u64> = writing
        .iter()
        .filter_map(|(piece, _)| piece["piece"].as_u64())
        .collect();
    assert_eq!(numbers, [0, 1, 2], "{events:?}");
    assert!(
        writing.iter().all(
            |(piece, _)| piece["cell"] == "cell" && piece["attempt"] == writing[0].0["attempt"]
        ),
        "{events:?}"
    );
    assert!(
        writing[0].1 + PAUSE * 2 <= total,
        "LATE: the first piece written reached the caller at {:?} of {total:?}",
        writing[0].1
    );
    assert!(
        writing[0].1 < answer[0].1,
        "the writing comes before the answer"
    );
    for (event, _) in &events {
        if !event["hecate"]["writing"].is_null() {
            assert_eq!(
                event["choices"][0]["delta"],
                serde_json::json!({}),
                "a piece that may be replaced is never a piece of the answer: {event}"
            );
            assert!(event["hecate"]["progress"].is_null(), "{event}");
        }
    }
}

/// An engine that writes the first piece of its answer and is gone.
async fn engine_that_breaks_off() -> String {
    let listener = TcpListener::bind("127.0.0.1:0").await.expect("bind");
    let address = listener.local_addr().expect("address").to_string();
    tokio::spawn(async move {
        loop {
            let Ok((mut socket, _)) = listener.accept().await else {
                return;
            };
            tokio::spawn(async move {
                let request = read_request(&mut socket).await;
                if request.starts_with("GET ") {
                    reply(&mut socket, "200 OK", r#"{"status":"ok"}"#).await;
                    return;
                }
                let _ = socket
                    .write_all(
                        b"HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\n\
                          Transfer-Encoding: chunked\r\nConnection: close\r\n\r\n",
                    )
                    .await;
                let chunk =
                    serde_json::json!({ "choices": [{ "delta": { "content": PIECES[0] } }] });
                let event = format!("data: {chunk}\n\n");
                let framed = format!("{:x}\r\n{event}\r\n", event.len());
                let _ = socket.write_all(framed.as_bytes()).await;
                let _ = socket.flush().await;
                tokio::time::sleep(PAUSE).await;
                // No last chunk and no end of the stream: the connection is dropped.
            });
        }
    });
    format!("http://{address}")
}

/// The cell whose pieces went out as the answer breaks off after the first: the caller is
/// told it failed, and is not handed the piece it has as if it were the whole answer.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_cell_that_breaks_off_after_its_first_piece_ends_the_stream_as_an_error() {
    let endpoint = engine_that_breaks_off().await;
    let other = servidor_falso_que_contesta("b", false, "something else".to_owned()).await;
    let seed = format!(
        "b=http://{},qwen2.5-3b,role:specialist:heraldry",
        other.direccion
    );
    let cell = arrancar_sin_motor(
        "cell",
        "llama-3.2-3b",
        &[
            "--backend",
            "llama_cpp",
            "--backend-endpoint",
            &endpoint,
            "--tissue",
            "choose",
            "--ingress-seed",
            &seed,
        ],
        &[],
    )
    .await;
    let (status, events, _) = stream_of(cell.ingress, &question("hecate", true)).await;
    assert_eq!(status, 200, "the head was written before the cell failed");
    assert_eq!(text_of(&events), PIECES[0], "{events:?}");
    let (last, _) = events.last().expect("a last event");
    assert!(
        last["error"]["message"].is_string(),
        "SILENT: the stream of an answer that broke off ended as if it were whole: {events:?}"
    );
    assert!(
        events
            .iter()
            .all(|(event, _)| event["choices"][0]["finish_reason"] != "stop"),
        "{events:?}"
    );

    // And the stream of an error does not close with the last event of one that ended well.
    let (_, raw) = pedir(
        cell.ingress,
        "POST",
        "/v1/chat/completions",
        Some(&question("hecate", true).to_string()),
        Duration::from_secs(30),
    )
    .await
    .expect("the node answers");
    assert!(raw.contains("\"error\""), "{raw}");
    assert!(
        !raw.contains("[DONE]"),
        "a stream that failed says it is done: {raw}"
    );
}

/// An engine that writes the first piece of its answer and then says nothing, with the
/// connection held open.
async fn engine_that_falls_silent() -> String {
    let listener = TcpListener::bind("127.0.0.1:0").await.expect("bind");
    let address = listener.local_addr().expect("address").to_string();
    tokio::spawn(async move {
        loop {
            let Ok((mut socket, _)) = listener.accept().await else {
                return;
            };
            tokio::spawn(async move {
                let request = read_request(&mut socket).await;
                if request.starts_with("GET ") {
                    reply(&mut socket, "200 OK", r#"{"status":"ok"}"#).await;
                    return;
                }
                let _ = socket
                    .write_all(
                        b"HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\n\
                          Transfer-Encoding: chunked\r\nConnection: close\r\n\r\n",
                    )
                    .await;
                let chunk =
                    serde_json::json!({ "choices": [{ "delta": { "content": PIECES[0] } }] });
                let event = format!("data: {chunk}\n\n");
                let framed = format!("{:x}\r\n{event}\r\n", event.len());
                let _ = socket.write_all(framed.as_bytes()).await;
                let _ = socket.flush().await;
                // Not gone: silent. Long enough that only a limit on silence ends the wait
                // inside this test.
                tokio::time::sleep(Duration::from_secs(120)).await;
            });
        }
    });
    format!("http://{address}")
}

/// A cell that falls silent after its first piece, on a node whose operator said how long a
/// silence may be (`--stream-idle-seconds`): the caller is told the answer failed, as for a
/// cell that breaks off, and long before the timeout of the whole answer. The option is off
/// unless given (the transport holds that; report 23.113).
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_cell_that_falls_silent_is_ended_as_an_error_when_the_operator_set_a_limit() {
    let endpoint = engine_that_falls_silent().await;
    let other = servidor_falso_que_contesta("b", false, "something else".to_owned()).await;
    let seed = format!(
        "b=http://{},qwen2.5-3b,role:specialist:heraldry",
        other.direccion
    );
    let cell = arrancar_sin_motor(
        "cell",
        "llama-3.2-3b",
        &[
            "--backend",
            "llama_cpp",
            "--backend-endpoint",
            &endpoint,
            "--tissue",
            "choose",
            "--ingress-seed",
            &seed,
            "--stream-idle-seconds",
            "2",
        ],
        &[],
    )
    .await;
    let (status, events, took) = stream_of(cell.ingress, &question("hecate", true)).await;
    assert_eq!(
        status, 200,
        "the head was written before the cell fell silent"
    );
    assert_eq!(text_of(&events), PIECES[0], "{events:?}");
    let (last, _) = events.last().expect("a last event");
    assert!(
        last["error"]["message"].is_string(),
        "SILENT: the stream of an answer that stopped ended as if it were whole: {events:?}"
    );
    assert!(
        events
            .iter()
            .all(|(event, _)| event["choices"][0]["finish_reason"] != "stop"),
        "{events:?}"
    );
    assert!(
        took >= Duration::from_secs(2) && took < Duration::from_secs(30),
        "ended by the limit on silence, not at once and not by the whole timeout: {took:?}"
    );
}

/// Two nodes. The node that is asked has a cell that does not take the question (a
/// specialist of another niche); the cell that does is on the other node, behind an engine
/// that writes in pieces. Nothing can take that answer's place: the caller of the first node
/// reads it while the second node's cell writes it.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn the_answer_of_a_cell_of_another_node_reaches_the_caller_as_it_is_written() {
    let far_engine = engine(false).await;
    let far = arrancar_sin_motor(
        "far",
        "qwen2.5-3b",
        &["--backend", "llama_cpp", "--backend-endpoint", &far_engine],
        &[],
    )
    .await;
    let near_engine = engine(false).await;
    let seed = format!("far=http://{},qwen2.5-3b", far.ingress);
    let near = arrancar_sin_motor(
        "near",
        "llama-3.2-3b",
        &[
            "--backend",
            "llama_cpp",
            "--backend-endpoint",
            &near_engine,
            "--role",
            "specialist:heraldry",
            "--tissue",
            "choose",
            "--ingress-seed",
            &seed,
        ],
        &[],
    )
    .await;
    let (status, events, total) = stream_of(near.ingress, &question("hecate", true)).await;
    assert_eq!(status, 200, "{events:?}");
    assert_eq!(text_of(&events), PIECES.concat(), "{events:?}");
    let (last, _) = events.last().expect("a last event");
    assert_eq!(last["hecate"]["served_by"], "far", "{last}");
    assert_eq!(
        last["hecate"]["tissue"]["generations"],
        serde_json::json!(1),
        "{last}"
    );
    let pieces: Vec<Duration> = events
        .iter()
        .filter(|(event, _)| event["choices"][0]["delta"]["content"].is_string())
        .map(|(_, at)| *at)
        .collect();
    assert_eq!(
        pieces.len(),
        PIECES.len(),
        "each piece once, and no whole answer after them: {events:?}"
    );
    assert!(
        pieces[0] + PAUSE * 2 <= total,
        "LATE: the first piece of the far cell reached the caller at {:?} of {total:?}",
        pieces[0]
    );
    assert!(
        pieces.windows(2).all(|pair| pair[0] + PAUSE / 2 <= pair[1]),
        "the pieces are spread in time as the far cell wrote them: {pieces:?}"
    );
    assert_eq!(
        last["hecate"]["incremental"],
        serde_json::json!(true),
        "{last}"
    );
    assert!(writing_of(&events).is_empty(), "{events:?}");
}

/// The same two nodes, the cell of the node asked a reserve that waits: the answer of the far
/// cell may still be replaced. What it writes reaches the caller beside the answer, as it is written.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn what_a_cell_of_another_node_writes_that_may_be_replaced_is_shown_apart() {
    let far_engine = engine(false).await;
    let far = arrancar_sin_motor(
        "far",
        "qwen2.5-3b",
        &["--backend", "llama_cpp", "--backend-endpoint", &far_engine],
        &[],
    )
    .await;
    let near_engine = engine(false).await;
    let seed = format!("far=http://{},qwen2.5-3b", far.ingress);
    let near = arrancar_sin_motor(
        "near",
        "llama-3.2-3b",
        &[
            "--backend",
            "llama_cpp",
            "--backend-endpoint",
            &near_engine,
            "--role",
            "reserve",
            "--tissue",
            "choose",
            // One cell is enough for the tissue: the reserve waits.
            "--tissue-min-cells",
            "1",
            "--ingress-seed",
            &seed,
        ],
        &[],
    )
    .await;
    let (status, events, total) = stream_of(near.ingress, &question("hecate", true)).await;
    assert_eq!(status, 200, "{events:?}");
    let (last, _) = events.last().expect("a last event");
    assert_eq!(last["hecate"]["served_by"], "far", "{last}");
    let answer: Vec<&(serde_json::Value, Duration)> = events
        .iter()
        .filter(|(event, _)| event["choices"][0]["delta"]["content"].is_string())
        .collect();
    assert_eq!(answer.len(), 1, "the answer arrives whole: {events:?}");
    assert_eq!(text_of(&events), PIECES.concat());
    assert_eq!(
        last["hecate"]["incremental"],
        serde_json::json!(false),
        "{last}"
    );
    let writing = writing_of(&events);
    let text: String = writing
        .iter()
        .filter_map(|(piece, _)| piece["text"].as_str())
        .collect();
    assert_eq!(text, PIECES.concat(), "{events:?}");
    assert!(
        writing.iter().all(|(piece, _)| piece["cell"] == "far"),
        "{events:?}"
    );
    assert!(
        writing[0].1 + PAUSE * 2 <= total,
        "LATE: the first piece the far cell wrote reached the caller at {:?} of {total:?}",
        writing[0].1
    );
}

/// The far cell breaks off after its first piece, and nothing can take its place: the caller
/// that was reading its answer is told it failed.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_far_cell_that_breaks_off_ends_the_stream_as_an_error() {
    let far_engine = engine_that_breaks_off().await;
    let far = arrancar_sin_motor(
        "far",
        "qwen2.5-3b",
        &["--backend", "llama_cpp", "--backend-endpoint", &far_engine],
        &[],
    )
    .await;
    let near_engine = engine(false).await;
    let seed = format!("far=http://{},qwen2.5-3b", far.ingress);
    let near = arrancar_sin_motor(
        "near",
        "llama-3.2-3b",
        &[
            "--backend",
            "llama_cpp",
            "--backend-endpoint",
            &near_engine,
            "--role",
            "specialist:heraldry",
            "--tissue",
            "choose",
            "--ingress-seed",
            &seed,
        ],
        &[],
    )
    .await;
    let (status, events, _) = stream_of(near.ingress, &question("hecate", true)).await;
    assert_eq!(
        status, 200,
        "the head was written before the far cell failed"
    );
    assert_eq!(text_of(&events), PIECES[0], "{events:?}");
    let (last, _) = events.last().expect("a last event");
    assert!(
        last["error"]["message"].is_string(),
        "SILENT: the answer of a far cell that broke off ended as if it were whole: {events:?}"
    );
    assert!(
        events
            .iter()
            .all(|(event, _)| event["choices"][0]["finish_reason"] != "stop"),
        "{events:?}"
    );
}

/// The far cell breaks off and a reserve waits: what the far cell wrote was shown beside the
/// answer and never as it, so the reserve answers and the caller holds one whole answer.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_far_cell_that_breaks_off_is_replaced_when_what_it_wrote_was_only_shown() {
    let far_engine = engine_that_breaks_off().await;
    let far = arrancar_sin_motor(
        "far",
        "qwen2.5-3b",
        &["--backend", "llama_cpp", "--backend-endpoint", &far_engine],
        &[],
    )
    .await;
    let near_engine = engine(false).await;
    let seed = format!("far=http://{},qwen2.5-3b", far.ingress);
    let near = arrancar_sin_motor(
        "near",
        "llama-3.2-3b",
        &[
            "--backend",
            "llama_cpp",
            "--backend-endpoint",
            &near_engine,
            "--role",
            "reserve",
            "--tissue",
            "choose",
            "--tissue-min-cells",
            "1",
            "--ingress-seed",
            &seed,
        ],
        &[],
    )
    .await;
    let (status, events, _) = stream_of(near.ingress, &question("hecate", true)).await;
    assert_eq!(status, 200, "{events:?}");
    let (last, _) = events.last().expect("a last event");
    assert_eq!(last["choices"][0]["finish_reason"], "stop", "{events:?}");
    assert_eq!(
        last["hecate"]["served_by"], "near",
        "the reserve answered: {last}"
    );
    assert_eq!(
        text_of(&events),
        PIECES.concat(),
        "one whole answer, and nothing of the cell that broke off in it: {events:?}"
    );
    let shown: String = writing_of(&events)
        .iter()
        .filter(|(piece, _)| piece["cell"] == "far")
        .filter_map(|(piece, _)| piece["text"].as_str())
        .collect();
    assert_eq!(shown, PIECES[0], "{events:?}");
    // The reserve was the last cell that could be asked: it answers as it is written.
    assert_eq!(
        last["hecate"]["incremental"],
        serde_json::json!(true),
        "{last}"
    );
}

/// The far cell breaks off and the reserve asked in its place breaks off too. The reserve
/// was the last cell that could be asked, so what it wrote went out as pieces of the
/// answer: the stream ends as an error, and nothing says the answer is whole.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn the_last_cell_that_breaks_off_too_ends_the_stream_as_an_error() {
    let far_engine = engine_that_breaks_off().await;
    let far = arrancar_sin_motor(
        "far",
        "qwen2.5-3b",
        &["--backend", "llama_cpp", "--backend-endpoint", &far_engine],
        &[],
    )
    .await;
    let near_engine = engine_that_breaks_off().await;
    let seed = format!("far=http://{},qwen2.5-3b", far.ingress);
    let near = arrancar_sin_motor(
        "near",
        "llama-3.2-3b",
        &[
            "--backend",
            "llama_cpp",
            "--backend-endpoint",
            &near_engine,
            "--role",
            "reserve",
            "--tissue",
            "choose",
            "--tissue-min-cells",
            "1",
            "--ingress-seed",
            &seed,
        ],
        &[],
    )
    .await;
    let (_, events, _) = stream_of(near.ingress, &question("hecate", true)).await;
    let (last, _) = events.last().expect("a last event");
    assert!(
        last["error"]["message"].is_string(),
        "SILENT: the last cell broke off and the stream ended as if the answer were whole: {events:?}"
    );
    assert!(
        events
            .iter()
            .all(|(event, _)| event["choices"][0]["finish_reason"] != "stop"),
        "{events:?}"
    );
}

/// The far cell breaks off and TWO reserves wait: the one asked in its place is not the
/// last that can be asked, so what it writes is not sent as pieces of the answer. The
/// answer arrives whole, in one piece.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_reserve_with_another_behind_it_does_not_answer_as_it_is_written() {
    let far_engine = engine_that_breaks_off().await;
    let far = arrancar_sin_motor(
        "far",
        "qwen2.5-3b",
        &["--backend", "llama_cpp", "--backend-endpoint", &far_engine],
        &[],
    )
    .await;
    let third_engine = engine(false).await;
    let third = arrancar_sin_motor(
        "third",
        "phi-3.5-mini",
        &[
            "--backend",
            "llama_cpp",
            "--backend-endpoint",
            &third_engine,
            "--role",
            "reserve",
        ],
        &[],
    )
    .await;
    let near_engine = engine(false).await;
    let seed = format!("far=http://{},qwen2.5-3b", far.ingress);
    let second = format!("third=http://{},phi-3.5-mini,role:reserve", third.ingress);
    let near = arrancar_sin_motor(
        "near",
        "llama-3.2-3b",
        &[
            "--backend",
            "llama_cpp",
            "--backend-endpoint",
            &near_engine,
            "--role",
            "reserve",
            "--tissue",
            "choose",
            "--tissue-min-cells",
            "1",
            "--ingress-seed",
            &seed,
            "--ingress-seed",
            &second,
        ],
        &[],
    )
    .await;
    let (status, events, _) = stream_of(near.ingress, &question("hecate", true)).await;
    assert_eq!(status, 200, "{events:?}");
    let (last, _) = events.last().expect("a last event");
    assert_eq!(last["choices"][0]["finish_reason"], "stop", "{events:?}");
    assert_eq!(text_of(&events), PIECES.concat(), "{events:?}");
    assert_eq!(
        last["hecate"]["tissue"]["reserve_held"],
        serde_json::json!(1),
        "one reserve was not asked: {last}"
    );
    assert_eq!(
        last["hecate"]["incremental"],
        serde_json::json!(false),
        "{last}"
    );
    let answer: Vec<&serde_json::Value> = events
        .iter()
        .map(|(event, _)| event)
        .filter(|event| {
            event["choices"][0]["delta"]["content"]
                .as_str()
                .is_some_and(|text| !text.is_empty())
        })
        .collect();
    assert_eq!(answer.len(), 1, "the answer in one piece: {events:?}");
}

/// A far cell whose node does not stream answers whole, as it always did: the caller gets
/// the answer in one piece.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_far_cell_whose_node_does_not_stream_answers_whole() {
    let far = servidor_falso_que_contesta("far", false, PIECES.concat()).await;
    let near_engine = engine(false).await;
    let seed = format!("far=http://{},qwen2.5-3b", far.direccion);
    let near = arrancar_sin_motor(
        "near",
        "llama-3.2-3b",
        &[
            "--backend",
            "llama_cpp",
            "--backend-endpoint",
            &near_engine,
            "--role",
            "specialist:heraldry",
            "--tissue",
            "choose",
            "--ingress-seed",
            &seed,
        ],
        &[],
    )
    .await;
    let (status, events, _) = stream_of(near.ingress, &question("hecate", true)).await;
    assert_eq!(status, 200, "{events:?}");
    assert_eq!(text_of(&events), PIECES.concat(), "{events:?}");
    let (last, _) = events.last().expect("a last event");
    assert_eq!(last["choices"][0]["finish_reason"], "stop", "{events:?}");
    assert_eq!(last["hecate"]["served_by"], "far", "{last}");
}

/// A self-signed certificate for the loopback, and its key, in a folder of this process.
fn certificate(name: &str) -> (std::path::PathBuf, std::path::PathBuf) {
    let dir = bis_comun::directorio(name);
    let pair =
        rcgen::generate_simple_self_signed(vec!["localhost".to_owned(), "127.0.0.1".to_owned()])
            .expect("generate the certificate");
    let cert = dir.join("far.crt");
    let key = dir.join("far.key");
    std::fs::write(&cert, pair.cert.pem()).expect("write the certificate");
    std::fs::write(&key, pair.key_pair.serialize_pem()).expect("write the key");
    (cert, key)
}

/// The far node serves its door over TLS (the operator's certificate): its cell is read piece
/// by piece all the same, by the way a whole answer would travel. Declared `https://`, and
/// declared `http://` and found to speak TLS when asked.
///
/// One machine, the loopback, a certificate the test makes: the scheme is carried, the
/// handshake is done and the certificate is verified. It is not TLS between two hosts, and it
/// is not the tissue's own TLS, which is only spoken to another machine.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn the_answer_of_a_far_cell_behind_tls_reaches_the_caller_as_it_is_written() {
    for scheme in ["https", "http"] {
        let (cert, key) = certificate(&format!("stream-tls-{scheme}"));
        let far_engine = engine(false).await;
        let far = arrancar_sin_motor(
            "far",
            "qwen2.5-3b",
            &[
                "--backend",
                "llama_cpp",
                "--backend-endpoint",
                &far_engine,
                "--tls-cert",
                cert.to_str().expect("utf-8"),
                "--tls-key",
                key.to_str().expect("utf-8"),
            ],
            &[],
        )
        .await;
        let near_engine = engine(false).await;
        let seed = format!("far={scheme}://127.0.0.1:{},qwen2.5-3b", far.ingress.port());
        let near = arrancar_sin_motor(
            "near",
            "llama-3.2-3b",
            &[
                "--backend",
                "llama_cpp",
                "--backend-endpoint",
                &near_engine,
                "--role",
                "specialist:heraldry",
                "--tissue",
                "choose",
                "--ingress-seed",
                &seed,
                "--peer-ca",
                cert.to_str().expect("utf-8"),
            ],
            &[],
        )
        .await;
        let (status, events, total) = stream_of(near.ingress, &question("hecate", true)).await;
        assert_eq!(status, 200, "{scheme}: {events:?}");
        assert_eq!(text_of(&events), PIECES.concat(), "{scheme}: {events:?}");
        let (last, _) = events.last().expect("a last event");
        assert_eq!(last["hecate"]["served_by"], "far", "{scheme}: {last}");
        assert_eq!(
            last["hecate"]["incremental"],
            serde_json::json!(true),
            "{scheme}: {last}"
        );
        let pieces: Vec<Duration> = events
            .iter()
            .filter(|(event, _)| event["choices"][0]["delta"]["content"].is_string())
            .map(|(_, at)| *at)
            .collect();
        assert_eq!(pieces.len(), PIECES.len(), "{scheme}: {events:?}");
        assert!(
            pieces[0] + PAUSE * 2 <= total,
            "{scheme}: LATE: the first piece reached the caller at {:?} of {total:?}",
            pieces[0]
        );
    }
}

/// The door between cells, asked for a stream: what its last event carries is what the whole
/// answer carries, field by field, but the text, which is the sum of the pieces. It is what
/// the node that asked puts the answer together from, so nothing a whole answer says of how it
/// was made —who served it, how sure the engine was— is lost by reading it piece by piece.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn the_last_event_of_the_door_between_cells_carries_what_the_whole_answer_carries() {
    let cell_engine = engine(false).await;
    let cell = arrancar_sin_motor(
        "far",
        "qwen2.5-3b",
        &["--backend", "llama_cpp", "--backend-endpoint", &cell_engine],
        &[],
    )
    .await;
    let asked = |stream: bool| {
        let mut body = serde_json::json!({
            "prompt": "What is six times seven?",
            "model_id": "qwen2.5-3b",
            "max_tokens": 16,
            "hops": 1,
        });
        if stream {
            body["stream"] = serde_json::json!(true);
        }
        body
    };
    let (status, whole) =
        bis_comun::completar(cell.ingress, &asked(false), Duration::from_secs(20))
            .await
            .expect("the whole answer");
    assert_eq!(status, 200, "{whole}");
    let (status, events, _) = stream_at(cell.ingress, "/v1/completions", &asked(true)).await;
    assert_eq!(status, 200, "{events:?}");
    assert_eq!(
        whole["text"],
        serde_json::json!(text_of(&events)),
        "{events:?}"
    );
    let (last, _) = events.last().expect("a last event");
    let said = last["hecate"].as_object().expect("the details");
    // What differs between two askings of one question, and what the door adds for a caller.
    let apart = [
        "text",
        "latency_ms",
        "elapsed_ms",
        "request_id",
        "asked_for",
        "incremental",
    ];
    for (field, value) in whole.as_object().expect("an object") {
        if apart.contains(&field.as_str()) {
            continue;
        }
        assert_eq!(
            said.get(field),
            Some(value),
            "`{field}` of the whole answer is not in the last event as it is: {last}"
        );
    }
    for field in said.keys() {
        assert!(
            apart.contains(&field.as_str()) || whole.get(field).is_some(),
            "`{field}` is in the last event and not in the whole answer: {whole}"
        );
    }
}

/// A stand-in engine that writes `pieces` pieces, one every `every`, and counts the ones it
/// could write: the count stops when whoever asked it closes the connection.
async fn engine_that_counts(
    pieces: usize,
    every: Duration,
) -> (String, std::sync::Arc<std::sync::atomic::AtomicUsize>) {
    use std::sync::atomic::{AtomicUsize, Ordering};
    let listener = TcpListener::bind("127.0.0.1:0").await.expect("bind");
    let address = listener.local_addr().expect("address").to_string();
    let written = std::sync::Arc::new(AtomicUsize::new(0));
    let count = std::sync::Arc::clone(&written);
    tokio::spawn(async move {
        loop {
            let Ok((mut socket, _)) = listener.accept().await else {
                return;
            };
            let count = std::sync::Arc::clone(&count);
            tokio::spawn(async move {
                let request = read_request(&mut socket).await;
                if request.starts_with("GET ") {
                    reply(&mut socket, "200 OK", r#"{"status":"ok"}"#).await;
                    return;
                }
                if socket
                    .write_all(
                        b"HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\n\
                          Transfer-Encoding: chunked\r\nConnection: close\r\n\r\n",
                    )
                    .await
                    .is_err()
                {
                    return;
                }
                for _ in 0..pieces {
                    let chunk =
                        serde_json::json!({ "choices": [{ "delta": { "content": " word" } }] });
                    let event = format!("data: {chunk}\n\n");
                    let framed = format!("{:x}\r\n{event}\r\n", event.len());
                    if socket.write_all(framed.as_bytes()).await.is_err()
                        || socket.flush().await.is_err()
                    {
                        return;
                    }
                    count.fetch_add(1, Ordering::SeqCst);
                    tokio::time::sleep(every).await;
                }
                let _ = socket
                    .write_all(b"e\r\ndata: [DONE]\n\n\r\n0\r\n\r\n")
                    .await;
                let _ = socket.shutdown().await;
            });
        }
    });
    (format!("http://{address}"), written)
}

/// The caller goes away after the first piece of a far cell: the node asked stops reading the
/// far node, the far node stops reading its engine, and the engine is not left writing an
/// answer nobody reads. Counted at the engine: of forty pieces, far fewer are written.
///
/// Each of the three connections learns of the one before it when it next writes, so the
/// engine is not stopped at once: a few pieces more are written, and the test allows them.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_caller_that_goes_away_stops_the_far_cell_that_was_writing_for_it() {
    use std::sync::atomic::Ordering;
    const ALL: usize = 40;
    let every = Duration::from_millis(150);
    let (far_engine, written) = engine_that_counts(ALL, every).await;
    let far = arrancar_sin_motor(
        "far",
        "qwen2.5-3b",
        &["--backend", "llama_cpp", "--backend-endpoint", &far_engine],
        &[],
    )
    .await;
    let near_engine = engine(false).await;
    let seed = format!("far=http://{},qwen2.5-3b", far.ingress);
    let near = arrancar_sin_motor(
        "near",
        "llama-3.2-3b",
        &[
            "--backend",
            "llama_cpp",
            "--backend-endpoint",
            &near_engine,
            "--role",
            "specialist:heraldry",
            "--tissue",
            "choose",
            "--ingress-seed",
            &seed,
        ],
        &[],
    )
    .await;
    let mut socket = tokio::net::TcpStream::connect(near.ingress)
        .await
        .expect("connect");
    let body = question("hecate", true).to_string();
    let request = format!(
        "POST /v1/chat/completions HTTP/1.1\r\nHost: {}\r\nContent-Type: application/json\r\n\
         Content-Length: {}\r\nConnection: close\r\n\r\n{body}",
        near.ingress,
        body.len()
    );
    socket.write_all(request.as_bytes()).await.expect("write");
    // Read until the first piece of the far cell is here, then go away.
    let mut raw = String::new();
    let mut buffer = vec![0_u8; 4096];
    while !raw.contains(" word") {
        let read = tokio::time::timeout(Duration::from_secs(20), socket.read(&mut buffer))
            .await
            .expect("the first piece arrives")
            .expect("read");
        assert!(read > 0, "the stream closed before a piece: {raw}");
        raw.push_str(&String::from_utf8_lossy(&buffer[..read]));
    }
    drop(socket);
    // Long enough for the engine to have written all forty, had nobody stopped it.
    tokio::time::sleep(every * 20).await;
    let then = written.load(Ordering::SeqCst);
    tokio::time::sleep(every * 4).await;
    let later = written.load(Ordering::SeqCst);
    assert_eq!(
        then, later,
        "the engine of the far cell is still writing after its caller went away"
    );
    assert!(
        later < ALL / 2,
        "the engine of the far cell wrote {later} of {ALL} pieces for a caller that left after the first"
    );
}

/// The door between cells serves a stream only to a request it understands whole. One that
/// carries a field this node does not know is answered whole, where the field is named
/// (`ignored_fields`): a stream has nowhere to say it. And one the contract refuses is refused
/// as it always was, as a JSON body with its status.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn the_door_between_cells_streams_only_a_request_it_understands_whole() {
    let cell_engine = engine(false).await;
    let cell = arrancar_sin_motor(
        "far",
        "qwen2.5-3b",
        &["--backend", "llama_cpp", "--backend-endpoint", &cell_engine],
        &[],
    )
    .await;
    let unknown = serde_json::json!({
        "prompt": "What is six times seven?",
        "model_id": "qwen2.5-3b",
        "max_tokens": 16,
        "stream": true,
        "a_field_of_a_later_version": 1,
    });
    let (status, whole) = bis_comun::completar(cell.ingress, &unknown, Duration::from_secs(20))
        .await
        .expect("a whole answer, as JSON");
    assert_eq!(status, 200, "{whole}");
    assert_eq!(whole["text"], serde_json::json!(PIECES.concat()), "{whole}");
    assert_eq!(
        whole["ignored_fields"],
        serde_json::json!(["a_field_of_a_later_version"]),
        "{whole}"
    );
    let refused = serde_json::json!({
        "prompt": "What is six times seven?",
        "stream": true,
        "protocol_version": 999_999,
    });
    let (status, body) = bis_comun::completar(cell.ingress, &refused, Duration::from_secs(20))
        .await
        .expect("a refusal, as JSON");
    assert_eq!(status, 400, "{body}");
    assert!(body["protocol_version"]["supported"].is_number(), "{body}");
}

/// A stand-in for a far node that answers the door between cells as a stream, well ended,
/// with one event in the middle that cannot be read: the piece it carried is lost.
async fn far_node_with_an_event_that_cannot_be_read() -> std::net::SocketAddr {
    let listener = TcpListener::bind("127.0.0.1:0").await.expect("bind");
    let address = listener.local_addr().expect("address");
    tokio::spawn(async move {
        loop {
            let Ok((mut socket, _)) = listener.accept().await else {
                return;
            };
            tokio::spawn(async move {
                let request = read_request(&mut socket).await;
                if !request.starts_with("POST /v1/completions") {
                    reply(&mut socket, "200 OK", r#"{"status":"ok"}"#).await;
                    return;
                }
                let first =
                    serde_json::json!({ "choices": [{ "delta": { "content": PIECES[0] } }] });
                let last = serde_json::json!({
                    "choices": [{ "delta": {}, "finish_reason": "stop" }],
                    "hecate": {
                        "backend": "mock", "model_id": "qwen2.5-3b", "served_by": "far",
                        "served_by_local": true, "mode": "normal", "expert": "far",
                        "estimated_latency_ms": 1.0, "latency_ms": 1.0, "tokens": 3,
                        "forwarded": false, "routing_note": "fake", "incremental": true,
                    },
                });
                let body = format!(
                    "data: {first}\n\ndata: {{\"choices\":[{{\"delta\":{{\"content\":\" is\n\n\
                     data: {last}\n\ndata: [DONE]\n\n"
                );
                let _ = socket
                    .write_all(
                        format!(
                            "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\n\
                             Connection: close\r\n\r\n{body}"
                        )
                        .as_bytes(),
                    )
                    .await;
                let _ = socket.shutdown().await;
            });
        }
    });
    address
}

/// The stream of a far cell ends as it should and one of its events cannot be read: the text
/// put together lacks whatever that event carried. It is not returned as the answer: the
/// caller, who was sent the first piece as a piece of the answer, is told the stream failed.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_far_stream_with_an_event_that_cannot_be_read_is_not_an_answer() {
    let far = far_node_with_an_event_that_cannot_be_read().await;
    let near_engine = engine(false).await;
    let seed = format!("far=http://{far},qwen2.5-3b");
    let near = arrancar_sin_motor(
        "near",
        "llama-3.2-3b",
        &[
            "--backend",
            "llama_cpp",
            "--backend-endpoint",
            &near_engine,
            "--role",
            "specialist:heraldry",
            "--tissue",
            "choose",
            "--ingress-seed",
            &seed,
        ],
        &[],
    )
    .await;
    let (_, events, _) = stream_of(near.ingress, &question("hecate", true)).await;
    let (last, _) = events.last().expect("a last event");
    assert!(
        last["error"]["message"].is_string(),
        "SILENT: an answer that lacks a piece ended as if it were whole: {events:?}"
    );
    assert!(
        events
            .iter()
            .all(|(event, _)| event["choices"][0]["finish_reason"] != "stop"),
        "{events:?}"
    );
}
