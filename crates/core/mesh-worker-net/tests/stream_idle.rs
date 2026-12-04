//! A stream that falls silent in the middle of an answer can be ended before the deadline of
//! the whole exchange — when the operator says how long a silence may be, and only then.
//!
//! What was decided of it (four apart, report 23.113), each line held here with the clock of
//! the test, not the wall's:
//!
//! - the limit is on the silence **between events, after the first one**; before the first
//!   event an engine reads its prompt or waits its turn, and only the caller's deadline counts;
//! - every event starts the wait again: many short silences are not one long one;
//! - only an event counts: bytes that are not yet one, and lines that are not one, do not;
//! - the deadline over the whole exchange stays: a stream that never falls silent ends there;
//! - a stream ended by silence is an error like a cut one, never a short answer;
//! - with no limit said, nothing changes.
#![allow(clippy::unwrap_used, clippy::expect_used)]

use std::time::Duration;

use mesh_worker_net::backend::BackendError;
use mesh_worker_net::backend::http::{events_over_within, set_stream_idle, stream_idle};
use tokio::io::{AsyncReadExt, AsyncWriteExt};

const HEAD: &str =
    "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nConnection: close\r\n\r\n";
const REQUEST: &str =
    "POST /v1/chat/completions HTTP/1.1\r\nHost: cell\r\nContent-Length: 2\r\n\r\n{}";

fn event(piece: &str) -> String {
    format!("data: {{\"piece\":\"{piece}\"}}\n\n")
}

/// Reads a stream whose writer waits `seconds` and then writes `bytes`, step by step, and then
/// closes. Returns what the reader returned and the events it was handed.
async fn read(
    script: Vec<(u64, String)>,
    idle: Option<Duration>,
) -> (Result<u16, BackendError>, Vec<String>) {
    let (mut ours, mut theirs) = tokio::io::duplex(64 * 1024);
    let writer = tokio::spawn(async move {
        let mut asked = vec![0_u8; 4096];
        let _ = theirs.read(&mut asked).await;
        for (seconds, bytes) in script {
            tokio::time::sleep(Duration::from_secs(seconds)).await;
            if theirs.write_all(bytes.as_bytes()).await.is_err() {
                return;
            }
        }
        let _ = theirs.shutdown().await;
    });
    let mut events: Vec<String> = Vec::new();
    let mut on_event = |text: &str| events.push(text.to_owned());
    let outcome = events_over_within(&mut ours, REQUEST, idle, &mut on_event)
        .await
        .map(|reply| reply.status);
    writer.abort();
    (outcome, events)
}

fn silence(outcome: &Result<u16, BackendError>) -> bool {
    matches!(outcome, Err(BackendError::Transport(why)) if why.contains("fell silent"))
}

const FIVE: Option<Duration> = Some(Duration::from_secs(5));

#[tokio::test(start_paused = true)]
async fn the_silence_before_the_first_event_is_not_limited() {
    // A minute before the first event, with five seconds allowed between events: the head
    // arrives at once and counts for nothing either.
    let script = vec![
        (0, HEAD.to_owned()),
        (60, event("a")),
        (1, event("b")),
        (0, "data: [DONE]\n\n".to_owned()),
    ];
    let (outcome, events) = read(script, FIVE).await;
    assert_eq!(outcome.ok(), Some(200));
    assert_eq!(events.len(), 2);
}

#[tokio::test(start_paused = true)]
async fn every_event_starts_the_wait_again() {
    // Twenty silences of four seconds: eighty in all, none of them over five.
    let mut script = vec![(0, HEAD.to_owned())];
    script.extend((0..20).map(|n| (4, event(&n.to_string()))));
    script.push((4, "data: [DONE]\n\n".to_owned()));
    let (outcome, events) = read(script, FIVE).await;
    assert_eq!(outcome.ok(), Some(200));
    assert_eq!(events.len(), 20);
}

#[tokio::test(start_paused = true)]
async fn a_silence_over_the_limit_after_the_answer_began_ends_the_stream_as_an_error() {
    let script = vec![
        (0, HEAD.to_owned()),
        (1, event("a")),
        (1, event("b")),
        (6, event("late")),
        (0, "data: [DONE]\n\n".to_owned()),
    ];
    let began = tokio::time::Instant::now();
    let (outcome, events) = read(script, FIVE).await;
    assert!(silence(&outcome), "an error that says silence: {outcome:?}");
    // The pieces that came went out; the one after the silence never did.
    assert_eq!(events.len(), 2);
    // Ended five seconds after the last event (at 2 s), not when the writer wrote again.
    assert_eq!(began.elapsed(), Duration::from_secs(7));
}

#[tokio::test(start_paused = true)]
async fn a_silence_over_the_limit_is_ended_and_one_under_it_is_not() {
    let at = |seconds: u64| {
        vec![
            (0, HEAD.to_owned()),
            (0, event("a")),
            (seconds, event("b")),
            (0, "data: [DONE]\n\n".to_owned()),
        ]
    };
    let (under, _) = read(at(4), FIVE).await;
    assert_eq!(under.ok(), Some(200));
    let (over, events) = read(at(6), FIVE).await;
    assert!(silence(&over));
    assert_eq!(events.len(), 1);
}

#[tokio::test(start_paused = true)]
async fn bytes_that_are_not_an_event_do_not_start_the_wait_again() {
    // After the first event the writer keeps the connection busy every two seconds with a
    // comment line, an empty line, a line that is no event and the start of an event that
    // never ends: nothing of it is an event, and the silence is counted from the last one.
    let mut script = vec![(0, HEAD.to_owned()), (0, event("a"))];
    for noise in [
        ": keep-alive\n",
        "\n",
        "event: ping\n",
        "data: {\"pie",
        "ce\":",
    ] {
        script.push((2, noise.to_owned()));
    }
    let began = tokio::time::Instant::now();
    let (outcome, events) = read(script, FIVE).await;
    assert!(silence(&outcome), "{outcome:?}");
    assert_eq!(events.len(), 1);
    assert_eq!(began.elapsed(), Duration::from_secs(5));
}

#[tokio::test(start_paused = true)]
async fn a_stream_that_never_falls_silent_still_ends_at_the_deadline_of_the_caller() {
    // An event a second, for ever as far as the reader knows: the silence limit never fires,
    // and the deadline over the whole exchange, which is the caller's, does.
    let mut script = vec![(0, HEAD.to_owned())];
    script.extend((0..600).map(|n| (1, event(&n.to_string()))));
    let whole = tokio::time::timeout(Duration::from_secs(30), read(script, FIVE)).await;
    assert!(whole.is_err(), "the deadline of the caller ended it");
}

#[tokio::test(start_paused = true)]
async fn a_stream_cut_is_still_a_cut_and_not_a_silence() {
    // The writer closes without its last event, well inside the limit.
    let script = vec![(0, HEAD.to_owned()), (1, event("a"))];
    let (outcome, events) = read(script, FIVE).await;
    assert!(
        matches!(&outcome, Err(BackendError::Transport(why)) if why.contains("broke off")),
        "{outcome:?}"
    );
    assert_eq!(events.len(), 1);
}

#[tokio::test(start_paused = true)]
async fn with_no_limit_said_a_long_silence_is_waited_for_as_it_was() {
    let script = vec![
        (0, HEAD.to_owned()),
        (1, event("a")),
        (600, event("b")),
        (0, "data: [DONE]\n\n".to_owned()),
    ];
    let (outcome, events) = read(script, None).await;
    assert_eq!(outcome.ok(), Some(200));
    assert_eq!(events.len(), 2);
}

#[test]
fn no_limit_is_set_unless_somebody_sets_one() {
    // The only test of this file that touches what the process holds; the others say their
    // limit themselves.
    assert_eq!(stream_idle(), None, "off by default");
    set_stream_idle(Some(Duration::from_secs(45)));
    assert_eq!(stream_idle(), Some(Duration::from_secs(45)));
    // Less than a millisecond is still a limit, not "none".
    set_stream_idle(Some(Duration::from_micros(1)));
    assert_eq!(stream_idle(), Some(Duration::from_millis(1)));
    set_stream_idle(None);
    assert_eq!(stream_idle(), None);
}
