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
//! run. The program is given to a small runner ([`RUNNER`]) and is stopped after [`LIMIT`].
//!
//! The runner was first a list of what a program may not do. Two outside reviewers, each
//! alone, wrote in a few lines a program that passed it and read a file. It is now a list of
//! what a program **may** do — the statements of arithmetic and loops, a dozen modules handed
//! over without the modules they import, attributes by name from a list — and anything else
//! is refused before a line is run; the programs those reviewers wrote are in the tests. It
//! is refused before a line is run; so is a program that computes nothing and prints what was
//! written into it, which is a cell's answer said twice. It
//! is still written in Python and still not a sandbox of the operating system: an operator
//! who names a Python here lets the cells of the tissue run arithmetic on this machine, and
//! it is off unless asked for.

use std::io::Write as _;
use std::path::Path;
use std::process::{Command, Stdio};
use std::time::{Duration, Instant};

/// The runner: reads a program from its input, refuses what is not a computation, runs it.
pub const RUNNER: &str = include_str!("compute_runner.py");

/// How long a program may run.
pub const LIMIT: Duration = Duration::from_secs(5);

/// How much a program may print and still be read as an answer. More than this is not an
/// answer: it used to be cut to its end, and a program that printed a page ending in one of
/// the answers given pointed to it (an outside reviewer's finding).
pub const PRINTED_READ: usize = 400;

/// The longest program that is handed to the runner. The runner refuses a longer one; this
/// is so that the node does not write one to it first.
pub const PROGRAM_AT_MOST: usize = 20_000;

/// How many programs run at once on this node. Each may take its memory limit and a
/// processor for [`LIMIT`]; a node asked many questions at once would otherwise start as
/// many interpreters as it has disagreements in hand. The others wait their turn.
pub const AT_ONCE: usize = 2;

/// A turn among the programs that run at once ([`AT_ONCE`]); given back when dropped.
struct Turn;

static RUNNING: (std::sync::Mutex<usize>, std::sync::Condvar) =
    (std::sync::Mutex::new(0), std::sync::Condvar::new());

impl Turn {
    fn wait() -> Self {
        let (running, freed) = &RUNNING;
        let mut running = running
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        while *running >= AT_ONCE {
            running = freed
                .wait(running)
                .unwrap_or_else(std::sync::PoisonError::into_inner);
        }
        *running += 1;
        Self
    }
}

impl Drop for Turn {
    fn drop(&mut self) {
        let (running, freed) = &RUNNING;
        *running
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner) -= 1;
        freed.notify_one();
    }
}

/// How much of what a program wrote is kept in memory; the rest is read and dropped.
const KEPT: usize = 64 * 1024;

/// Reads everything `pipe` gives, on a thread of its own, and keeps the first [`KEPT`] bytes.
///
/// A pipe nobody reads fills, and the program that writes to it waits for ever: a program
/// that printed more than the pipe holds was killed at the limit as "still running".
fn drained(pipe: Option<impl std::io::Read + Send + 'static>) -> std::thread::JoinHandle<Vec<u8>> {
    std::thread::spawn(move || {
        let mut kept = Vec::new();
        let Some(mut pipe) = pipe else {
            return kept;
        };
        let mut piece = [0_u8; 4096];
        while let Ok(read) = std::io::Read::read(&mut pipe, &mut piece) {
            if read == 0 {
                break;
            }
            let room = KEPT.saturating_sub(kept.len()).min(read);
            kept.extend_from_slice(&piece[..room]);
        }
        kept
    })
}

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

/// Runs `program` with `python` and returns what it printed.
///
/// # Errors
/// A sentence when the Python cannot be started, the program is refused or fails, prints
/// nothing or more than [`PRINTED_READ`] characters, or is still running at `limit`.
pub fn run(python: &Path, program: &str, limit: Duration) -> Result<String, String> {
    if program.len() > PROGRAM_AT_MOST {
        return Err("refused: the program is too long".to_owned());
    }
    let _turn = Turn::wait();
    // A directory of its own for every run: the process, the moment and a count.
    static RUNS: std::sync::atomic::AtomicU64 = std::sync::atomic::AtomicU64::new(0);
    let moment = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .map_or(0, |since| since.as_nanos());
    let nowhere = std::env::temp_dir().join(format!(
        "hecate-compute-{}-{moment}-{}",
        std::process::id(),
        RUNS.fetch_add(1, std::sync::atomic::Ordering::Relaxed)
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
        // The limit counts from before the interpreter is started, not from when it has read
        // the program.
        let started = Instant::now();
        let mut child = command
            .spawn()
            .map_err(|error| format!("{}: {error}", python.display()))?;
        if let Some(mut input) = child.stdin.take() {
            // A program that does not read its input closes it: that is not a failure here.
            let _ = input.write_all(program.as_bytes());
        }
        let printed = drained(child.stdout.take());
        let said = drained(child.stderr.take());
        let status = loop {
            match child.try_wait() {
                Ok(Some(status)) => break status,
                Ok(None) if started.elapsed() >= limit => {
                    let _ = child.kill();
                    let _ = child.wait();
                    return Err(format!("still running after {} s", limit.as_secs()));
                }
                Ok(None) => std::thread::sleep(Duration::from_millis(20)),
                Err(error) => return Err(error.to_string()),
            }
        };
        let printed = printed.join().unwrap_or_default();
        let said = said.join().unwrap_or_default();
        if !status.success() {
            let said = String::from_utf8_lossy(&said);
            return Err(said
                .lines()
                .last()
                .unwrap_or("the program failed")
                .trim()
                .to_owned());
        }
        let printed = String::from_utf8_lossy(&printed).trim().to_owned();
        if printed.is_empty() {
            return Err("the program printed nothing".to_owned());
        }
        if printed.chars().count() > PRINTED_READ {
            return Err(format!(
                "it printed more than {PRINTED_READ} characters: that is not an answer"
            ));
        }
        Ok(printed)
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
    fn a_program_that_prints_a_page_is_not_left_waiting_and_is_not_an_answer() {
        let python = a_python();
        // What it printed used to be cut to its end, and the end is one of the answers given.
        // The runner stops a program at 4 000 characters; this one stays under that.
        let started = Instant::now();
        let page = run(
            &python,
            "for i in range(300):\n    print(i * 7)\nprint(6 * 7)",
            LIMIT,
        )
        .expect_err("a page is not an answer");
        assert!(
            page.contains("more than"),
            "LEFT WAITING or READ BY ITS END: {page}"
        );
        assert!(started.elapsed() < LIMIT, "it waited for the limit: {page}");
        assert_eq!(
            run(&python, "print('x' * 3 + 'y' * (400 - 3))", LIMIT).map(|text| text.len()),
            Ok(PRINTED_READ)
        );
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
        assert_eq!(
            run(
                &python,
                "from datetime import datetime, timedelta\nt = datetime.strptime('07:45', \
                 '%H:%M') + timedelta(minutes=95)\nprint(t.strftime('%H:%M'))",
                LIMIT
            ),
            Ok("09:20".to_owned())
        );
        assert_eq!(
            run(
                &python,
                "def main():\n    print('keyboard'[::-1])\nif __name__ == '__main__':\n    main()",
                LIMIT
            ),
            Ok("draobyek".to_owned())
        );
        assert_eq!(
            run(
                &python,
                "s = [3, 7, 11, 15]
d = s[1] - s[0]
if any(b - a != d for a, b in zip(s, s[1:])):
                     raise ValueError('no rule')
print(s[-1] + d)",
                LIMIT
            ),
            Ok("19".to_owned())
        );
        for (program, why) in [
            // What two outside reviewers wrote to get out of the first runner.
            ("from functools import __dict__ as d\nprint(d)", "refused"),
            ("from fractions import sys\nprint(sys.modules)", "refused"),
            ("import calendar\nprint(calendar.sys)", "refused"),
            ("from re._compiler import sys\nprint(1)", "refused"),
            (
                "import operator\nprint(operator.attrgetter('x'))",
                "refused",
            ),
            ("print('{0.__class__}'.format(0))", "refused"),
            (
                "import string\nprint(string.Formatter().get_field('0.real', (1,), {}))",
                "refused",
            ),
            (
                "g = (g.gi_frame.f_back for _ in [1])\nprint(next(g))",
                "refused",
            ),
            ("print(type(1))", "refused"),
            // What a reviewer wrote to get out of the second: a private name spelt at run time.
            (
                "u = '_' * 2
s = '{0.' + u + 'globals' + u + '[builtins].open}'
print(s.format(print))",
                "refused",
            ),
            // The answer the cell had in mind, printed: it checks nothing.
            ("print(37)", "computes nothing"),
            (
                "who = 'Ben'
print(who)",
                "computes nothing",
            ),
            (
                "def main():
    print(-3)
if __name__ == '__main__':
    main()",
                "computes nothing",
            ),
            ("class A:\n    pass\nprint(1)", "refused"),
            ("print('A' * 1000000)", "failed"),
            ("import os\nprint(os.getcwd())", "refused"),
            ("print(open('x').read())", "refused"),
            ("import subprocess", "refused"),
            ("print(().__class__)", "refused"),
            ("print(__import__('os').name)", "refused"),
            ("exec('print(1)')", "refused"),
            ("print(1 / 0)", "failed"),
            // An exception made and thrown away is not a computation (an outside reviewer's).
            (
                "ValueError(0)
print(37)",
                "computes nothing",
            ),
            // Memory: more than the runner allows itself, asked for once. Were the limit not
            // there this takes a gigabyte and a half and gives it back; a test that grows
            // for ever would take the machine with it the day the limit failed.
            (
                "x = [0] * 200000000
print(len(x) + 1)",
                "failed: MemoryError",
            ),
            // A program may say it found no rule and stop: that is a failure, not a refusal.
            (
                "d = [7 - 4, 10 - 7]
if d[0] != d[1] + 1:
    raise ValueError('no rule')
print(d[0])",
                "failed: ValueError",
            ),
            // And there is still no way to hold what was raised.
            (
                "try:
    raise ValueError(1)
except ValueError as e:
    print(e.args[0] + 1)",
                "refused",
            ),
            ("x = 2 + 2", "printed nothing"),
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
