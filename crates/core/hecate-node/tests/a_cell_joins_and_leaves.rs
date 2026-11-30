//! A cell added to a tissue that is running, a cell told to leave it, and a cell that is
//! stopped without a word.
//!
//! # What is measured
//!
//! The vision's tenth point says adding a cell cannot make the tissue worse. Until now a
//! tissue was changed by stopping it and starting another: what it does while its cells
//! change had no test. With real `hecate-node serve` on this machine, and the tissue never
//! restarted:
//!
//! * a cell started with the address of a cell of the tissue is asked from then on, at the
//!   door that was already open;
//! * a cell told to leave (`POST /v1/leave`, what `hecate-node leave` sends) says so to the
//!   others and stops: the next question is not put to it at all, where a cell that was
//!   stopped used to be asked three times in vain first;
//! * a cell stopped without a word is taken out once it has been silent for the registry's
//!   time to live and does not answer its health, and is back when it is started again where
//!   it was, without anybody telling the cell that stayed.
//!
//! The network between the cells is the loopback of one machine.

#![allow(clippy::unwrap_used, clippy::expect_used)]

mod bis_comun;

use std::net::SocketAddr;
use std::time::{Duration, Instant};

use bis_comun::{completar, direccion_libre, intentar_arrancar_en, pedir, salud};

const PLAZO: Duration = Duration::from_secs(60);

/// The nodes the tissue put the question to, whether they answered or not. A tissue left
/// with one cell answers as a cell, and says who served: that cell is the one asked.
fn who_was_asked(reply: &serde_json::Value) -> Vec<String> {
    if reply["tissue"]["proposers"].is_null() {
        return reply["served_by"]
            .as_str()
            .map(|node| vec![node.to_owned()])
            .unwrap_or_default();
    }
    let mut nodes: Vec<String> = reply["tissue"]["proposers"]
        .as_array()
        .map(|proposers| {
            proposers
                .iter()
                .filter_map(|proposer| proposer["node"].as_str().map(str::to_owned))
                .collect()
        })
        .unwrap_or_default();
    nodes.sort();
    nodes
}

async fn ask(door: SocketAddr) -> (serde_json::Value, Duration) {
    let started = Instant::now();
    let (status, reply) = completar(door, &serde_json::json!({ "prompt": "How many?" }), PLAZO)
        .await
        .expect("SILENT: the node did not answer at all");
    assert_eq!(status, 200, "{reply}");
    (reply, started.elapsed())
}

/// Asks at `door` until the cells asked are `wanted`, for at most `within`. Returns the last
/// reply when they never are.
async fn asked_until(
    door: SocketAddr,
    wanted: &[&str],
    within: Duration,
) -> Result<Duration, serde_json::Value> {
    let started = Instant::now();
    loop {
        let (reply, _) = ask(door).await;
        if who_was_asked(&reply) == wanted {
            return Ok(started.elapsed());
        }
        if started.elapsed() > within {
            return Err(reply);
        }
        tokio::time::sleep(Duration::from_millis(200)).await;
    }
}

/// The cells a node counts as gone, from its health.
async fn left(door: SocketAddr) -> Vec<String> {
    let (_, health) = salud(door, PLAZO).await.expect("the node says how it is");
    health["tissue"]["composition"]["left"]
        .as_array()
        .map(|left| {
            left.iter()
                .filter_map(|node| node.as_str().map(str::to_owned))
                .collect()
        })
        .unwrap_or_default()
}

/// The token of the gossip of this tissue: who holds it may tell a cell to leave.
const TOKEN: &str = "a-token-of-this-test";

const GOSSIP: [&str; 7] = [
    "--mock-backend",
    "--gossip-ingest",
    "--gossip-emit",
    "--gossip-interval-ms",
    "200",
    "--gossip-token",
    TOKEN,
];

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_cell_is_added_and_told_to_leave_while_the_tissue_runs() {
    let (door_a, door_b) = (direccion_libre(), direccion_libre());
    let a = intentar_arrancar_en("a", "llama-3.2-3b", door_a, &GOSSIP, &[])
        .await
        .expect("the node a starts");
    // A tissue of one cell is a cell: it answers, and there is nobody else to ask.
    let (alone, _) = ask(a.ingress).await;
    assert!(!who_was_asked(&alone).contains(&"b".to_owned()), "{alone}");

    // A cell is added: it is told where a cell of the tissue is, and nothing else is touched.
    let seed = format!("a=http://{door_a}");
    let mut with_seed = GOSSIP.to_vec();
    with_seed.extend_from_slice(&["--ingress-seed", &seed]);
    let mut b = intentar_arrancar_en("b", "qwen2.5-3b", door_b, &with_seed, &[])
        .await
        .expect("the node b starts");
    let joined = asked_until(a.ingress, &["a", "b"], Duration::from_secs(20))
        .await
        .unwrap_or_else(|reply| {
            panic!("NOT ADDED: twenty seconds after the cell b started, the door that was open does not ask it: {reply}")
        });
    assert_eq!(left(a.ingress).await, Vec::<String>::new());

    // The cell is told to leave. It says so, and stops by itself.
    // Without the token it is not: anybody who reaches a door could stop a cell.
    let (status, reply) = pedir(b.ingress, "POST", "/v1/leave", Some("{}"), PLAZO)
        .await
        .expect("the cell answers");
    assert_eq!(status, 401, "{reply}");
    // With it, by the command an operator types.
    let told = std::process::Command::new(env!("CARGO_BIN_EXE_hecate-node"))
        .args([
            "leave",
            "--node",
            &format!("http://{door_b}"),
            "--token",
            TOKEN,
        ])
        .output()
        .expect("hecate-node leave runs");
    let said = String::from_utf8_lossy(&told.stdout);
    assert!(
        told.status.success() && said.contains("b is leaving the tissue"),
        "{said} {}",
        String::from_utf8_lossy(&told.stderr)
    );

    // From its farewell on it is not asked: not asked and found gone, not asked at all.
    let gone = asked_until(a.ingress, &["a"], Duration::from_secs(5))
        .await
        .unwrap_or_else(|reply| {
            panic!("STILL ASKED: five seconds after the cell b said it was leaving, the tissue still puts the question to it: {reply}")
        });
    for attempt in 0..5 {
        let (reply, took) = ask(a.ingress).await;
        assert_eq!(who_was_asked(&reply), ["a"], "attempt {attempt}: {reply}");
        assert!(took < Duration::from_secs(5), "attempt {attempt}: {took:?}");
    }
    assert_eq!(left(a.ingress).await, ["b"]);
    let started = Instant::now();
    while !b.ha_salido() {
        assert!(
            started.elapsed() < Duration::from_secs(15),
            "STILL RUNNING: the cell said it was leaving and its process is still there"
        );
        tokio::time::sleep(Duration::from_millis(100)).await;
    }
    eprintln!("added in {joined:?}, no longer asked {gone:?} after it was told to leave");
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_cell_stopped_without_a_word_is_taken_out_and_is_back_when_it_starts_again() {
    let (door_a, door_b) = (direccion_libre(), direccion_libre());
    let seed_of_a = format!("a=http://{door_a}");
    let seed_of_b = format!("b=http://{door_b}");
    let start_b = || async {
        intentar_arrancar_en(
            "b",
            "qwen2.5-3b",
            door_b,
            &["--mock-backend", "--ingress-seed", &seed_of_a],
            &[],
        )
        .await
        .expect("the node b starts")
    };
    // No gossip: what the node a knows of b is what it is told at start and what it finds out
    // by asking. Two seconds without hearing of a cell, and it is asked whether it lives.
    let a = intentar_arrancar_en(
        "a",
        "llama-3.2-3b",
        door_a,
        &[
            "--mock-backend",
            "--ingress-seed",
            &seed_of_b,
            "--peer-ttl-s",
            "2",
        ],
        &[],
    )
    .await
    .expect("the node a starts");
    let b = start_b().await;
    asked_until(a.ingress, &["a", "b"], Duration::from_secs(20))
        .await
        .expect("both cells are asked");
    // Alive and never heard of again, since nothing is announced here: asked for its health,
    // it answers, and it stays.
    tokio::time::sleep(Duration::from_secs(4)).await;
    let gone = left(a.ingress).await;
    assert!(
        gone.is_empty(),
        "a cell that is alive was taken out: {gone:?}"
    );
    asked_until(a.ingress, &["a", "b"], Duration::from_secs(5))
        .await
        .expect("both cells are still asked");
    // A cell started with no token is not told to leave over the network.
    let (status, reply) = pedir(a.ingress, "POST", "/v1/leave", Some("{}"), PLAZO)
        .await
        .expect("the cell answers");
    assert_eq!(status, 403, "{reply}");

    drop(b);
    let started = Instant::now();
    while left(a.ingress).await != ["b"] {
        assert!(
            started.elapsed() < Duration::from_secs(20),
            "NEVER TAKEN OUT: twenty seconds after the cell b was stopped it is still a cell of the tissue"
        );
        tokio::time::sleep(Duration::from_millis(250)).await;
    }
    let (reply, _) = ask(a.ingress).await;
    assert_eq!(who_was_asked(&reply), ["a"], "{reply}");

    let b = start_b().await;
    asked_until(a.ingress, &["a", "b"], Duration::from_secs(30))
        .await
        .unwrap_or_else(|reply| {
            panic!("FORGOTTEN: thirty seconds after the cell b came back, the cell that stayed still answers without it: {reply}")
        });
    assert_eq!(left(a.ingress).await, Vec::<String>::new());
    drop(b);
}
