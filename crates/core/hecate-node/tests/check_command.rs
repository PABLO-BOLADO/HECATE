//! `hecate-node check` says whether a machine is ready to join a tissue, and fails when it is not.
//!
//! # What is measured
//!
//! The real binary, run as a command against a real node that asks for a token:
//!
//! * with the token of the tissue, the cell at the seed is named, the doors are found free and
//!   the command succeeds;
//! * with another token, the command fails, and the line of the seed says the tokens differ:
//!   that is the mistake of the first day with two machines;
//! * with a seed nobody listens at and a door that is taken, it fails and names both.

#![allow(clippy::unwrap_used, clippy::expect_used)]

mod bis_comun;

use std::process::Command;

use bis_comun::arrancar;

fn check(arguments: &[&str]) -> (bool, String) {
    let output = Command::new(env!("CARGO_BIN_EXE_hecate-node"))
        .arg("check")
        .args(arguments)
        .env_remove("HECATE_TOKEN")
        .output()
        .expect("the binary runs");
    (
        output.status.success(),
        format!(
            "{}{}",
            String::from_utf8_lossy(&output.stdout),
            String::from_utf8_lossy(&output.stderr)
        ),
    )
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_machine_is_told_whether_it_can_join_before_a_cell_is_started_on_it() {
    let laptop = arrancar("laptop", "text-model", &["--token", "s3cret"], &[]).await;
    let seed = format!("http://{}", laptop.ingress);
    // A remote cell needs no engine and no model on the machine: what is left to check is the
    // doors and the seed, which is what this test is about.
    let common = [
        "--cell",
        "remote",
        "--ingress",
        "127.0.0.1:0",
        "--listen",
        "127.0.0.1:0",
        "--ingress-seed",
        &seed,
    ];

    let (ready, said) = tokio::task::spawn_blocking({
        let arguments: Vec<String> = common
            .iter()
            .chain(&["--token", "s3cret"])
            .map(|&argument| argument.to_owned())
            .collect();
        move || check(&arguments.iter().map(String::as_str).collect::<Vec<_>>())
    })
    .await
    .expect("join");
    assert!(ready, "NOT READY with everything in order:\n{said}");
    assert!(said.contains("is `laptop`, serving text-model"), "{said}");
    assert!(said.contains("ready:"), "{said}");

    let (ready, said) = tokio::task::spawn_blocking({
        let arguments: Vec<String> = common
            .iter()
            .chain(&["--token", "another"])
            .map(|&argument| argument.to_owned())
            .collect();
        move || check(&arguments.iter().map(String::as_str).collect::<Vec<_>>())
    })
    .await
    .expect("join");
    assert!(!ready, "READY with the wrong token:\n{said}");
    assert!(
        said.lines()
            .any(|line| line.starts_with("FAIL") && line.contains("token")),
        "the line of the seed says the tokens differ:\n{said}"
    );

    // A seed nobody listens at, and a door somebody already holds (the laptop's own).
    let taken = laptop.ingress.to_string();
    let (ready, said) = tokio::task::spawn_blocking(move || {
        check(&[
            "--cell",
            "remote",
            "--ingress",
            &taken,
            "--listen",
            "127.0.0.1:0",
            "--ingress-seed",
            "http://127.0.0.1:1",
        ])
    })
    .await
    .expect("join");
    assert!(!ready, "{said}");
    assert!(said.contains("cannot be opened"), "{said}");
    assert!(said.contains("does not answer"), "{said}");
}
