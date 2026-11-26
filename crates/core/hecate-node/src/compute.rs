//! A program a cell wrote is run, and what it prints is read.
//!
//! # Why it exists
//!
//! Where two cells give different answers and a second look does not bring them together, the
//! tissue took one answer by the cells' records and was right on 45 of 157 such tasks of four
//! banks, where its best cell alone was right on 73 and one of the two on 112 (report, 23.40).
//! Seven ways of telling which answer is right from the cells themselves were tried and none
//! did. A model does not check its own reasoning; a program does not reason. Asked for a
//! program instead of an answer, the same cell wrote one that printed the right answer on 94 of
//! the 157, and where what it printed was one —and only one— of the answers on the table, that
//! answer was right 70 times of 77.
//!
//! # What it is and is not
//!
//! It runs a Python the operator names (`--tissue-compute <python>`); without it nothing is
//! run. The program is given to a small runner that refuses anything a computation does not
//! need ([`RUNNER`]) and is stopped after [`LIMIT`]. That is a short list of refusals written
//! in Python, not a sandbox of the operating system: an operator who names a Python here lets
//! the cells of the tissue run arithmetic on this machine, and it is off unless asked for.

use std::io::Write as _;
use std::path::Path;
use std::process::{Command, Stdio};
use std::time::{Duration, Instant};

/// The runner: reads a program from its input, refuses what is not a computation, runs it.
pub const RUNNER: &str = include_str!("compute_runner.py");

/// How long a program may run.
pub const LIMIT: Duration = Duration::from_secs(5);

/// How much of what a program printed is read.
pub const PRINTED_READ: usize = 400;

/// The program in a cell's reply: what is inside its first fenced block, or the whole reply
/// when it wrote no fence. `None` when there is nothing.
#[must_use]
pub fn program_in(reply: &str) -> Option<String> {
    let found = reply.find("```").and_then(|open| {
        let after = &reply[open + 3..];
        // The line of the fence may name the language.
        let body = after.split_once('\n').map_or(after, |(_, body)| body);
        body.find("```").map(|close| body[..close].to_owned())
    });
    let program = found.unwrap_or_else(|| reply.to_owned());
    let program = program.trim();
    (!program.is_empty()).then(|| program.to_owned())
}

/// Runs `program` with `python` and returns what it printed, cut at [`PRINTED_READ`].
///
/// # Errors
/// A sentence when the Python cannot be started, the program is refused or fails, prints
/// nothing, or is still running at `limit`.
pub fn run(python: &Path, program: &str, limit: Duration) -> Result<String, String> {
    let nowhere = std::env::temp_dir().join(format!(
        "hecate-compute-{}-{}",
        std::process::id(),
        Instant::now().elapsed().as_nanos()
    ));
    std::fs::create_dir_all(&nowhere).map_err(|error| error.to_string())?;
    let mut command = Command::new(python);
    command
        .args(["-I", "-S", "-c", RUNNER])
        .current_dir(&nowhere)
        .env_clear()
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped());
    // Windows does not start a process without knowing where the system is.
    if let Some(root) = std::env::var_os("SYSTEMROOT") {
        command.env("SYSTEMROOT", root);
    }
    let outcome = (|| {
        let mut child = command
            .spawn()
            .map_err(|error| format!("{}: {error}", python.display()))?;
        if let Some(mut input) = child.stdin.take() {
            // A program that does not read its input closes it: that is not a failure here.
            let _ = input.write_all(program.as_bytes());
        }
        let started = Instant::now();
        loop {
            match child.try_wait() {
                Ok(Some(_)) => break,
                Ok(None) if started.elapsed() >= limit => {
                    let _ = child.kill();
                    let _ = child.wait();
                    return Err(format!("still running after {} s", limit.as_secs()));
                }
                Ok(None) => std::thread::sleep(Duration::from_millis(20)),
                Err(error) => return Err(error.to_string()),
            }
        }
        let output = child
            .wait_with_output()
            .map_err(|error| error.to_string())?;
        if !output.status.success() {
            let said = String::from_utf8_lossy(&output.stderr);
            return Err(said
                .lines()
                .last()
                .unwrap_or("the program failed")
                .trim()
                .to_owned());
        }
        let printed = String::from_utf8_lossy(&output.stdout).trim().to_owned();
        if printed.is_empty() {
            return Err("the program printed nothing".to_owned());
        }
        let skipped = printed.chars().count().saturating_sub(PRINTED_READ);
        Ok(printed.chars().skip(skipped).collect())
    })();
    let _ = std::fs::remove_dir_all(&nowhere);
    outcome
}

/// A Python to test with: the one of the tree's environment, or the one on the path.
#[cfg(test)]
pub(crate) fn a_python() -> std::path::PathBuf {
    let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../..");
    for candidate in [".venv/Scripts/python.exe", ".venv/bin/python"] {
        let found = root.join(candidate);
        if found.is_file() {
            return found;
        }
    }
    std::path::PathBuf::from(if cfg!(windows) { "python" } else { "python3" })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_program_is_what_is_inside_the_fence_or_the_whole_reply() {
        assert_eq!(
            program_in("Here it is:\n```python\nprint(6 * 7)\n```\nDone.").as_deref(),
            Some("print(6 * 7)")
        );
        assert_eq!(
            program_in("```\nprint(1)\n```").as_deref(),
            Some("print(1)")
        );
        assert_eq!(program_in("print(2)\n").as_deref(), Some("print(2)"));
        assert_eq!(program_in("  \n"), None);
    }

    #[test]
    fn a_program_that_computes_is_run_and_one_that_does_anything_else_is_refused() {
        let python = a_python();
        assert_eq!(
            run(&python, "import math\nprint(math.gcd(84, 36) * 7)", LIMIT),
            Ok("84".to_owned())
        );
        assert_eq!(
            run(
                &python,
                "from datetime import timedelta\nprint(timedelta(minutes=95))",
                LIMIT
            ),
            Ok("1:35:00".to_owned())
        );
        for (program, why) in [
            ("import os\nprint(os.getcwd())", "refused"),
            ("print(open('x').read())", "refused"),
            ("import subprocess", "refused"),
            ("print(().__class__)", "refused"),
            ("print(__import__('os').name)", "refused"),
            ("exec('print(1)')", "refused"),
            ("print(1 / 0)", "failed"),
            ("x = 1", "printed nothing"),
            ("def (:", "not a program"),
        ] {
            let refused = run(&python, program, LIMIT).expect_err(program);
            assert!(refused.contains(why), "{program}: {refused}");
        }
        let endless = run(&python, "while True:\n    pass", Duration::from_millis(600))
            .expect_err("a program that does not end");
        assert!(endless.contains("still running"), "{endless}");
    }
}
