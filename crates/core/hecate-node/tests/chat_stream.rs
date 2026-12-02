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
    let started = Instant::now();
    let mut socket = tokio::net::TcpStream::connect(node).await.expect("connect");
    let body = body.to_string();
    let request = format!(
        "POST /v1/chat/completions HTTP/1.1\r\nHost: {node}\r\nContent-Type: application/json\r\n\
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
