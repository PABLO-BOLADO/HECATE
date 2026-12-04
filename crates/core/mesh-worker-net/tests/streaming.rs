//! The pieces of an answer reach the caller while the engine is still writing.
//!
//! A fake engine speaks the chat dialect with `stream: true`: it writes three events, a pause
//! between each, in chunks that do not line up with the events. The test reads the pieces as they
//! come and looks at the clock: the first has to arrive long before the last is written.

#![allow(clippy::unwrap_used, clippy::expect_used)]

use std::time::{Duration, Instant};

use mesh_worker_net::backend::llama_cpp::LlamaCpp;
use mesh_worker_net::backend::{BackendError, CompletionRequest, InferenceBackend};
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::TcpListener;

const PAUSE: Duration = Duration::from_millis(300);

fn event(piece: &str, logprob: f64) -> String {
    let chunk = serde_json::json!({
        "choices": [{
            "delta": { "content": piece },
            "logprobs": { "content": [{ "token": piece, "logprob": logprob }] },
        }],
    });
    format!("data: {chunk}\n\n")
}

/// Writes `text` as HTTP chunks of at most `size` bytes: the chunks cut the events anywhere.
async fn write_chunked(socket: &mut tokio::net::TcpStream, text: &str, size: usize) {
    for part in text.as_bytes().chunks(size) {
        let head = format!("{:x}\r\n", part.len());
        let _ = socket.write_all(head.as_bytes()).await;
        let _ = socket.write_all(part).await;
        let _ = socket.write_all(b"\r\n").await;
        let _ = socket.flush().await;
    }
}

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

/// A fake engine. `refuse` makes it answer `500` instead of streaming.
async fn engine(refuse: bool) -> String {
    let listener = TcpListener::bind("127.0.0.1:0").await.expect("bind");
    let address = listener.local_addr().expect("address").to_string();
    tokio::spawn(async move {
        loop {
            let Ok((mut socket, _)) = listener.accept().await else {
                return;
            };
            let request = read_request(&mut socket).await;
            if refuse {
                let body = r#"{"error":"the model is not loaded"}"#;
                let reply = format!(
                    "HTTP/1.1 500 Internal Server Error\r\nContent-Type: application/json\r\n\
                     Content-Length: {}\r\nConnection: close\r\n\r\n{body}",
                    body.len()
                );
                let _ = socket.write_all(reply.as_bytes()).await;
                continue;
            }
            assert!(
                request.contains("\"stream\":true"),
                "the engine was not asked to stream: {request}"
            );
            let _ = socket
                .write_all(
                    b"HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\n\
                      Transfer-Encoding: chunked\r\nConnection: close\r\n\r\n",
                )
                .await;
            // Asked for probabilities, each event carries one; not asked, none does, and the
            // count of tokens is said at the end only if it was asked for by its own name.
            // Seven, where the events of text are three: an event is not a token.
            let with_probabilities = request.contains("\"logprobs\":true");
            for (piece, logprob) in [("The answer", -0.1), (" is", -0.2), (" 42.", -0.3)] {
                let written = if with_probabilities {
                    event(piece, logprob)
                } else {
                    let chunk =
                        serde_json::json!({ "choices": [{ "delta": { "content": piece } }] });
                    format!("data: {chunk}\n\n")
                };
                write_chunked(&mut socket, &written, 23).await;
                tokio::time::sleep(PAUSE).await;
            }
            if request.contains("\"include_usage\":true") {
                let usage =
                    serde_json::json!({ "choices": [], "usage": { "completion_tokens": 7 } });
                write_chunked(&mut socket, &format!("data: {usage}\n\n"), 23).await;
            }
            write_chunked(&mut socket, "data: [DONE]\n\n", 23).await;
            let _ = socket.write_all(b"0\r\n\r\n").await;
            let _ = socket.shutdown().await;
        }
    });
    format!("http://{address}")
}

fn question() -> CompletionRequest {
    CompletionRequest::greedy("What is the answer?", 16).con_sistema(Some("Be brief."))
}

#[tokio::test]
async fn the_first_piece_arrives_while_the_engine_is_still_writing() {
    let backend = LlamaCpp::new(&engine(false).await, Duration::from_secs(10)).expect("endpoint");
    let (pieces, mut arriving) = tokio::sync::mpsc::unbounded_channel();
    let started = Instant::now();
    let generation =
        tokio::spawn(async move { backend.complete_streaming(question(), pieces).await });

    let mut seen: Vec<(String, Duration)> = Vec::new();
    while let Some(piece) = arriving.recv().await {
        seen.push((piece, started.elapsed()));
    }
    let whole = generation.await.expect("join").expect("the engine answers");
    let total = started.elapsed();

    let texts: Vec<&str> = seen.iter().map(|(piece, _)| piece.as_str()).collect();
    assert_eq!(texts, ["The answer", " is", " 42."], "the pieces, in order");
    assert_eq!(
        whole.text, "The answer is 42.",
        "and the whole is their sum"
    );
    assert!(
        seen[0].1 + PAUSE * 2 <= total,
        "LATE: the first piece arrived at {:?} of {total:?}: it was held until the engine finished",
        seen[0].1
    );
    assert!(
        seen[2].1 >= seen[0].1 + PAUSE,
        "the pieces are spread in time as the engine wrote them: {seen:?}"
    );
    assert_eq!(whole.tokens, Some(3));
    let confidence = f64::from(whole.confianza.expect("the engine gave probabilities"));
    assert!(
        (confidence - (-0.2_f64).exp()).abs() < 1e-3,
        "the confidence is that of the whole answer: {confidence}"
    );
}

#[tokio::test]
async fn an_engine_that_refuses_is_an_error_with_its_reason_and_no_piece() {
    let backend = LlamaCpp::new(&engine(true).await, Duration::from_secs(10)).expect("endpoint");
    let (pieces, mut arriving) = tokio::sync::mpsc::unbounded_channel();
    let error = backend
        .complete_streaming(question(), pieces)
        .await
        .expect_err("a 500 is not an answer");
    match error {
        BackendError::Engine { status, body } => {
            assert_eq!(status, 500);
            assert!(body.contains("not loaded"), "{body}");
        }
        other => panic!("expected the engine's error, got {other:?}"),
    }
    assert!(
        arriving.recv().await.is_none(),
        "nothing was sent as a piece"
    );
}

#[tokio::test]
async fn an_engine_that_cannot_stream_sends_its_whole_answer_as_one_piece() {
    use mesh_worker_net::backend::{BackendKind, from_kind};
    let backend = from_kind(BackendKind::Mock, "mock://local", Duration::from_secs(5))
        .expect("the mock engine");
    let (pieces, mut arriving) = tokio::sync::mpsc::unbounded_channel();
    let whole = backend
        .complete_streaming(CompletionRequest::greedy("hello", 4), pieces)
        .await
        .expect("the mock answers");
    assert_eq!(arriving.recv().await.as_deref(), Some(whole.text.as_str()));
    assert!(arriving.recv().await.is_none());
}

/// A stream nobody reads the confidence of: the engine is not asked for probabilities, and the
/// tokens are what the engine says it wrote, never the number of events of text.
#[tokio::test]
async fn a_stream_without_probabilities_counts_what_the_engine_says_it_wrote() {
    let backend = LlamaCpp::new(&engine(false).await, Duration::from_secs(10)).expect("endpoint");
    let (pieces, mut arriving) = tokio::sync::mpsc::unbounded_channel();
    let generation = tokio::spawn(async move {
        backend
            .complete_streaming(question().sin_confianza(true), pieces)
            .await
    });
    let mut seen = Vec::new();
    while let Some(piece) = arriving.recv().await {
        seen.push(piece);
    }
    let response = generation.await.expect("join").expect("the engine answers");
    assert_eq!(seen.concat(), "The answer is 42.");
    assert_eq!(
        response.confianza, None,
        "no probability was asked for and a confidence was made of something"
    );
    assert_eq!(
        response.tokens,
        Some(7),
        "the tokens are what the engine counted, not the three events of text"
    );
}

/// How a fake engine ends the stream it started.
#[derive(Clone, Copy)]
enum Ending {
    /// In chunks, cut before the last chunk.
    ChunksCut,
    /// Not in chunks, the connection closed with no last event.
    PlainCut,
    /// Not in chunks, the last event of the dialect and then the close.
    PlainSaidDone,
}

/// An engine that writes one piece and ends as it is told.
async fn engine_that_ends(ending: Ending) -> String {
    let listener = TcpListener::bind("127.0.0.1:0").await.expect("bind");
    let address = listener.local_addr().expect("address").to_string();
    tokio::spawn(async move {
        loop {
            let Ok((mut socket, _)) = listener.accept().await else {
                return;
            };
            tokio::spawn(async move {
                let _ = read_request(&mut socket).await;
                let piece = event("The answer", -0.1);
                match ending {
                    Ending::ChunksCut => {
                        let _ = socket
                            .write_all(
                                b"HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\n\
                                  Transfer-Encoding: chunked\r\nConnection: close\r\n\r\n",
                            )
                            .await;
                        write_chunked(&mut socket, &piece, 7).await;
                    }
                    Ending::PlainCut | Ending::PlainSaidDone => {
                        let _ = socket
                            .write_all(
                                b"HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\n\
                                  Connection: close\r\n\r\n",
                            )
                            .await;
                        let _ = socket.write_all(piece.as_bytes()).await;
                        if matches!(ending, Ending::PlainSaidDone) {
                            let _ = socket.write_all(b"data: [DONE]\n\n").await;
                        }
                    }
                }
                let _ = socket.flush().await;
                let _ = socket.shutdown().await;
            });
        }
    });
    format!("http://{address}")
}

/// An engine that is lost while it writes has not answered: what it had written is not its
/// answer, whether its stream came in chunks or not. One that says it is over, has.
#[tokio::test]
async fn a_stream_that_is_cut_is_an_error_and_not_a_short_answer() {
    for (ending, cut) in [
        (Ending::ChunksCut, true),
        (Ending::PlainCut, true),
        (Ending::PlainSaidDone, false),
    ] {
        let backend = LlamaCpp::new(&engine_that_ends(ending).await, Duration::from_secs(10))
            .expect("endpoint");
        let (pieces, mut arriving) = tokio::sync::mpsc::unbounded_channel();
        let outcome = backend.complete_streaming(question(), pieces).await;
        let mut seen = String::new();
        while let Ok(piece) = arriving.try_recv() {
            seen.push_str(&piece);
        }
        assert_eq!(seen, "The answer", "the piece was read before the end");
        if cut {
            assert!(
                matches!(outcome, Err(BackendError::Transport(_))),
                "SILENT: an engine cut after its first piece was taken to have answered: {outcome:?}"
            );
        } else {
            assert_eq!(outcome.expect("it said it was over").text, "The answer");
        }
    }
}

/// An engine that does not stream: asked for a stream, it answers whole, says how long its
/// body is and keeps the connection open. The answer is that body, in one piece, read to the
/// length that was said and not waited for until the deadline.
///
/// Before this the reply was read as a stream of events with none in it: an empty answer
/// taken for a good one, once the reader was taught to return a whole reply as it is.
#[tokio::test]
async fn an_engine_that_answers_a_stream_whole_is_read_whole_and_at_once() {
    let listener = TcpListener::bind("127.0.0.1:0").await.expect("bind");
    let address = listener.local_addr().expect("address").to_string();
    tokio::spawn(async move {
        loop {
            let Ok((mut socket, _)) = listener.accept().await else {
                return;
            };
            tokio::spawn(async move {
                let _ = read_request(&mut socket).await;
                let body = serde_json::json!({
                    "choices": [{ "message": { "role": "assistant", "content": "The answer is 42." } }],
                    "usage": { "completion_tokens": 7 },
                })
                .to_string();
                let reply = format!(
                    "HTTP/1.1 200 OK\r\nContent-Type: application/json; charset=utf-8\r\n\
                     Content-Length: {}\r\n\r\n{body}",
                    body.len()
                );
                let _ = socket.write_all(reply.as_bytes()).await;
                let _ = socket.flush().await;
                // The connection is kept: nothing tells the reader the body is over but its length.
                tokio::time::sleep(Duration::from_secs(8)).await;
            });
        }
    });
    let backend =
        LlamaCpp::new(&format!("http://{address}"), Duration::from_secs(6)).expect("endpoint");
    let (pieces, mut arriving) = tokio::sync::mpsc::unbounded_channel();
    let started = Instant::now();
    let response = backend
        .complete_streaming(question(), pieces)
        .await
        .expect("the engine answered");
    assert!(
        started.elapsed() < Duration::from_secs(3),
        "the reader waited {:?} for a connection the engine keeps open",
        started.elapsed()
    );
    assert_eq!(response.text, "The answer is 42.");
    assert_eq!(response.tokens, Some(7));
    assert_eq!(arriving.recv().await.as_deref(), Some("The answer is 42."));
    assert!(arriving.recv().await.is_none());
}
