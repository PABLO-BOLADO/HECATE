//! Two nodes that are each other's tissue, and what happens when one of them is lost.
//!
//! # What is measured
//!
//! What the day a second machine joins will ask of the binary, with two real
//! `hecate-node serve` on this machine, each naming the other as its seed:
//!
//! * asked at the door of either, the tissue answers and both cells proposed;
//! * one node is stopped **while it is answering** a question the other asked it: the one
//!   that is left answers by itself, and does not make its caller wait for the one that is
//!   gone;
//! * while the node is gone, the one that is left goes on answering, quickly;
//! * the node is started again where it was: without anybody telling the one that stayed, it
//!   is asked again and proposes again.
//!
//! The network between the two is the loopback of one machine: nothing here is lost, delayed
//! or reordered. What two machines do to it is measured on two machines.

#![allow(clippy::unwrap_used, clippy::expect_used)]

mod bis_comun;

use std::net::SocketAddr;
use std::time::{Duration, Instant};

use bis_comun::{completar, direccion_libre, intentar_arrancar_en, servidor_falso_que_contesta};

const PLAZO: Duration = Duration::from_secs(60);

/// The nodes that proposed and answered, by what the reply says.
fn who_answered(reply: &serde_json::Value) -> Vec<String> {
    let mut nodes: Vec<String> = reply["tissue"]["proposers"]
        .as_array()
        .map(|proposers| {
            proposers
                .iter()
                .filter(|proposer| proposer["answered"] == serde_json::json!(true))
                .filter_map(|proposer| proposer["node"].as_str().map(str::to_owned))
                .collect()
        })
        .unwrap_or_default();
    nodes.sort();
    nodes
}

async fn ask(door: SocketAddr, question: &str) -> (u16, serde_json::Value, Duration) {
    let started = Instant::now();
    let (status, reply) = completar(door, &serde_json::json!({ "prompt": question }), PLAZO)
        .await
        .expect("SILENT: the node did not answer at all");
    (status, reply, started.elapsed())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn either_door_answers_and_a_node_that_is_lost_and_comes_back_is_asked_again() {
    let (door_a, door_b) = (direccion_libre(), direccion_libre());
    let seed_of_a = format!("a=http://{door_a},llama-3.2-3b");
    let seed_of_b = format!("b=http://{door_b},qwen2.5-3b");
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
    let a = intentar_arrancar_en(
        "a",
        "llama-3.2-3b",
        door_a,
        &["--mock-backend", "--ingress-seed", &seed_of_b],
        &[],
    )
    .await
    .expect("the node a starts");
    let b = start_b().await;

    // Either door: the tissue, and both cells in it.
    for door in [a.ingress, b.ingress] {
        let (status, reply, _) = ask(door, "How many?").await;
        assert_eq!(status, 200, "{reply}");
        assert_eq!(
            who_answered(&reply),
            ["a", "b"],
            "ONE CELL: asked at {door}, the tissue did not ask both nodes: {reply}"
        );
    }

    // The node b is gone. The one that is left answers by itself, and quickly, every time.
    drop(b);
    for attempt in 0..6 {
        let (status, reply, took) = ask(a.ingress, "How many?").await;
        assert_eq!(status, 200, "attempt {attempt}: {reply}");
        assert_eq!(who_answered(&reply), ["a"], "attempt {attempt}: {reply}");
        assert!(
            took < Duration::from_secs(8),
            "attempt {attempt}: {took:?} — a node that is gone must not hold the answer"
        );
    }

    // It comes back where it was. Nobody tells the node that stayed: it finds out, and the
    // tissue is two cells again.
    let b = start_b().await;
    let started = Instant::now();
    let mut both = false;
    let mut last = serde_json::Value::Null;
    while started.elapsed() < Duration::from_secs(90) && !both {
        let (status, reply, _) = ask(a.ingress, "How many?").await;
        assert_eq!(status, 200, "{reply}");
        both = who_answered(&reply) == ["a", "b"];
        last = reply;
        if !both {
            tokio::time::sleep(Duration::from_secs(2)).await;
        }
    }
    assert!(
        both,
        "FORGOTTEN: ninety seconds after the node b came back, the node that stayed still \
         answers without it: {last}"
    );
    drop(b);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_node_stopped_while_it_answers_does_not_take_the_answer_with_it() {
    // The engine of b never answers until it is let go: b is caught in the middle of the
    // question a asked it.
    let engine_of_b = servidor_falso_que_contesta("engine", true, "42".to_owned()).await;
    let endpoint = format!("http://{}", engine_of_b.direccion);
    let (door_a, door_b) = (direccion_libre(), direccion_libre());
    let seed_of_a = format!("a=http://{door_a},llama-3.2-3b");
    let seed_of_b = format!("b=http://{door_b},qwen2.5-3b");
    let a = intentar_arrancar_en(
        "a",
        "llama-3.2-3b",
        door_a,
        &["--mock-backend", "--ingress-seed", &seed_of_b],
        &[],
    )
    .await
    .expect("the node a starts");
    let b = intentar_arrancar_en(
        "b",
        "qwen2.5-3b",
        door_b,
        &[
            "--backend",
            "llama_cpp",
            "--backend-endpoint",
            &endpoint,
            "--ingress-seed",
            &seed_of_a,
        ],
        &[],
    )
    .await
    .expect("the node b starts");

    let asking = tokio::spawn(ask(a.ingress, "How many?"));
    tokio::time::sleep(Duration::from_millis(1500)).await;
    drop(b);
    let (status, reply, took) = asking.await.expect("the question ends");
    assert_eq!(
        status, 200,
        "LOST: the node that was asked died and the answer died with it: {reply}"
    );
    assert_eq!(who_answered(&reply), ["a"], "{reply}");
    assert!(
        took < Duration::from_secs(30),
        "{took:?} — the caller waited for a node that was gone"
    );
}
