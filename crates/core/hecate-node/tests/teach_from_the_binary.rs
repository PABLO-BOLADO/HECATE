//! A tissue is checked on questions whose answers are known from the binary itself.
//!
//! # The defect
//!
//! What a tissue knows of its cells it learns from questions that come with their answer, and
//! nothing in the product sent such questions: the script that measures the tissue did, and a
//! person who only had the binary could not teach a tissue as that script does (report, 23.64).
//!
//! # What is measured
//!
//! A real node with two cells that disagree, one saying `12` and the other `15`, and the
//! command `hecate-node teach` run as a person would run it, with a file:
//!
//! * the node then holds of each cell what the file showed, and the command prints it;
//! * a tissue taught that way takes the answer of the cell that was right more often;
//! * `--per-kind` asks so many of every kind and no more;
//! * a file with an example without its answer teaches nothing and says which.

#![allow(clippy::unwrap_used, clippy::expect_used)]

mod bis_comun;

use std::process::Command;
use std::time::Duration;

use bis_comun::{arrancar, completar, salud, servidor_falso_que_contesta};

const PLAZO: Duration = Duration::from_secs(60);

fn teach(
    node: std::net::SocketAddr,
    extra: &[&str],
    file: &std::path::Path,
) -> std::process::Output {
    Command::new(env!("CARGO_BIN_EXE_hecate-node"))
        .arg("teach")
        .args(["--node", &format!("http://{node}")])
        .args(extra)
        .arg(file)
        .env_remove("HECATE_TOKEN")
        .env_remove("HECATE_NODE")
        .output()
        .expect("run teach")
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn a_tissue_taught_from_the_binary_knows_which_cell_is_right() {
    let twelve = servidor_falso_que_contesta("b", false, "12".to_owned()).await;
    let fifteen = servidor_falso_que_contesta("c", false, "15".to_owned()).await;
    let node = arrancar(
        "cell-a",
        "model-a",
        &[
            "--tissue",
            "choose",
            "--role",
            "specialist:creative",
            "--ingress-seed",
            &format!("b=http://{},llama-3.2-3b", twelve.direccion),
            "--ingress-seed",
            &format!("c=http://{},qwen2.5-3b", fifteen.direccion),
        ],
        &[],
    )
    .await;
    let ask = serde_json::json!({ "prompt": "How many?" });
    let (_, before) = completar(node.ingress, &ask, PLAZO)
        .await
        .expect("an answer");
    assert_eq!(before["text"], serde_json::json!("12"), "{before}");

    // Sixteen questions with their answers: six times 12, ten times 15, one a line.
    let dir = bis_comun::directorio("teach-from-the-binary");
    let file = dir.join("examples.jsonl");
    let mut lines = String::new();
    for index in 0..16 {
        let answer = if index < 6 { "12" } else { "15" };
        lines.push_str(
            &serde_json::json!({ "question": "How many?", "answer": answer }).to_string(),
        );
        lines.push('\n');
    }
    std::fs::write(&file, lines).unwrap();
    let ran = teach(node.ingress, &[], &file);
    let (out, err) = (
        String::from_utf8_lossy(&ran.stdout).into_owned(),
        String::from_utf8_lossy(&ran.stderr).into_owned(),
    );
    assert!(ran.status.success(), "{err}");
    assert!(err.contains("16 examples of 16"), "{err}");
    let line_of = |cell: &str| {
        out.lines()
            .find(|line| line.starts_with(&format!("{cell}  ")))
            .unwrap_or_else(|| panic!("NOT PRINTED: what the node holds of {cell}: {out}"))
            .to_owned()
    };
    assert!(line_of("c").contains("right 10 of 16 checked"), "{out}");
    assert!(line_of("b").contains("right 6 of 16 checked"), "{out}");

    // And the node holds it: asked again, the tissue takes the answer of the cell that was
    // right more often.
    let (_, health) = salud(node.ingress, PLAZO).await.expect("/health");
    assert!(
        health["tissue"]["composition"]["competence"]
            .as_array()
            .is_some_and(|rows| rows
                .iter()
                .any(|row| row["node"] == "c" && row["right"] == 10 && row["checked"] == 16)),
        "{health}"
    );
    let (_, after) = completar(node.ingress, &ask, PLAZO)
        .await
        .expect("an answer");
    assert_eq!(
        after["text"],
        serde_json::json!("15"),
        "TAUGHT WITHOUT EFFECT: {after}"
    );
    drop(node);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn so_many_of_every_kind_are_asked_and_a_file_with_a_hole_teaches_nothing() {
    let twelve = servidor_falso_que_contesta("b", false, "12".to_owned()).await;
    let fifteen = servidor_falso_que_contesta("c", false, "15".to_owned()).await;
    let node = arrancar(
        "cell-a",
        "model-a",
        &[
            "--tissue",
            "choose",
            "--role",
            "specialist:creative",
            "--ingress-seed",
            &format!("b=http://{},llama-3.2-3b", twelve.direccion),
            "--ingress-seed",
            &format!("c=http://{},qwen2.5-3b", fifteen.direccion),
        ],
        &[],
    )
    .await;
    let dir = bis_comun::directorio("teach-per-kind");

    // A bank as the project's own are written: five of one kind, then three of another.
    let bank = dir.join("bank.json");
    let tasks: Vec<serde_json::Value> = (0..8)
        .map(|index| {
            serde_json::json!({
                "prompt": "How many?",
                "referencia": 15,
                "categoria": if index < 5 { "sums" } else { "dates" },
            })
        })
        .collect();
    std::fs::write(
        &bank,
        serde_json::json!({ "seed": 1, "tareas": tasks }).to_string(),
    )
    .unwrap();
    let ran = teach(node.ingress, &["--per-kind", "2", "--at-once", "3"], &bank);
    let (out, err) = (
        String::from_utf8_lossy(&ran.stdout).into_owned(),
        String::from_utf8_lossy(&ran.stderr).into_owned(),
    );
    assert!(ran.status.success(), "{err}");
    assert!(
        err.contains("4 examples of 8") && err.contains("2 kinds"),
        "{err}"
    );
    assert!(
        out.lines()
            .any(|line| line.starts_with("c  ") && line.contains("right 4 of 4 checked")),
        "{out}"
    );

    // An example without its answer: nothing is asked, and the command says which.
    let holed = dir.join("holed.json");
    std::fs::write(
        &holed,
        r#"[{"question": "How many?", "answer": "15"}, {"question": "And now?"}]"#,
    )
    .unwrap();
    let ran = teach(node.ingress, &[], &holed);
    assert!(!ran.status.success());
    assert!(
        String::from_utf8_lossy(&ran.stderr).contains("example 2"),
        "{}",
        String::from_utf8_lossy(&ran.stderr)
    );
    let (_, health) = salud(node.ingress, PLAZO).await.expect("/health");
    assert!(
        health["tissue"]["composition"]["competence"]
            .as_array()
            .is_some_and(|rows| rows
                .iter()
                .any(|row| row["node"] == "c" && row["checked"] == 4)),
        "A FILE WITH A HOLE TAUGHT SOMETHING: {health}"
    );
    drop(node);
}
