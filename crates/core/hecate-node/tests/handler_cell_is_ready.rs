//! When `hecate-node up` calls a cell behind the handlers sidecar ready, read from outside.
//!
//! # What is measured
//!
//! The real binary, run as a command, with a stand-in in the sidecar's place: a script that
//! writes down what it was started with and stays, and a `/health` the test itself answers,
//! saying of the cell's model whatever the test wants said at that moment.
//!
//! * the sidecar is started told to load the model of the cell's type;
//! * while it says the model is loading, the cell opens no door: nobody can ask it and it is
//!   in no catalogue; when it says the model is held, the door opens;
//! * a model the sidecar could not load stops the cell with the sidecar's reason;
//! * a model that is never loaded stops the cell at the limit the operator gave, with the
//!   last thing the sidecar said;
//! * a sidecar that ends while its model loads stops the cell;
//! * in each of those the sidecar the cell started is stopped with it (asked on a system
//!   where a process can be asked whether it is there);
//! * a second cell of the machine started while the first loads its model starts no sidecar
//!   until the first holds it, and its sidecar is then told what the first was given.
//!
//! # Why it exists
//!
//! A cell behind the sidecar was called ready as soon as the sidecar answered, with its model
//! still on the disk: it held a fifth of what it would hold and took the rest at its first
//! question, after every other cell had been placed by what was free (report, 23.98). The
//! reading of the sidecar's health is a function with a test of its own; this one fails with
//! the wait taken out of `up`, which that one does not.

#![allow(clippy::unwrap_used, clippy::expect_used)]

use std::io::{Read, Write};
use std::net::{TcpListener, TcpStream};
use std::path::PathBuf;
use std::process::{Child, Command, Stdio};
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};

const LOADING: &str = r#"{"tipos": {"LAM": "sin_cargar", "LCM": "sin_cargar", "SAM": "cargando"}}"#;
const HELD: &str = r#"{"tipos": {"LAM": "sin_cargar", "LCM": "sin_cargar", "SAM": "cargado"}}"#;
const REFUSED: &str = r#"{"tipos": {"SAM": "no_disponible: the library torch is not installed"}}"#;

/// A port nobody listens on, for a door that is opened later.
fn a_free_port() -> u16 {
    TcpListener::bind("127.0.0.1:0")
        .expect("a port")
        .local_addr()
        .expect("its address")
        .port()
}

/// A stand-in sidecar: its `/health` answered here, and a script in the place of Python.
struct Bench {
    dir: PathBuf,
    python: PathBuf,
    health_port: u16,
    says: Arc<Mutex<String>>,
}

impl Bench {
    /// `remains`: the script remains as a sidecar would; if not, it ends at once.
    fn new(name: &str, says: &str, remains: bool) -> Self {
        let dir = std::env::temp_dir().join(format!(
            "hecate-handler-cell-is-ready-{name}-{}",
            std::process::id()
        ));
        let _ = std::fs::remove_dir_all(&dir);
        std::fs::create_dir_all(&dir).expect("a directory");
        let python = if cfg!(windows) {
            let path = dir.join("python.cmd");
            let rest = if remains {
                "ping -n 90 127.0.0.1 > nul\r\n"
            } else {
                "exit /b 3\r\n"
            };
            std::fs::write(
                &path,
                format!(
                    "@echo off\r\necho %* > \"%~dp0argv.txt\"\r\n\
                     echo %HECATE_GIVEN_TO_OTHERS% > \"%~dp0given.txt\"\r\n{rest}"
                ),
            )
            .expect("the stand-in");
            path
        } else {
            let path = dir.join("python.sh");
            let rest = if remains {
                "exec sleep 90\n"
            } else {
                "exit 3\n"
            };
            std::fs::write(
                &path,
                format!(
                    "#!/bin/sh\nd=$(dirname \"$0\")\necho \"$@\" > \"$d/argv.txt\"\n\
                     echo \"$HECATE_GIVEN_TO_OTHERS\" > \"$d/given.txt\"\n\
                     echo $$ > \"$d/pid.txt\"\n{rest}"
                ),
            )
            .expect("the stand-in");
            #[cfg(unix)]
            {
                use std::os::unix::fs::PermissionsExt;
                std::fs::set_permissions(&path, std::fs::Permissions::from_mode(0o755))
                    .expect("it can be run");
            }
            path
        };
        let says = Arc::new(Mutex::new(says.to_owned()));
        let listener = TcpListener::bind("127.0.0.1:0").expect("a port for the health");
        let health_port = listener.local_addr().expect("its address").port();
        let said = Arc::clone(&says);
        std::thread::spawn(move || {
            for stream in listener.incoming() {
                let Ok(mut stream) = stream else { continue };
                let mut request = [0_u8; 2048];
                let _ = stream.read(&mut request);
                let body = said.lock().expect("what is said").clone();
                let _ = stream.write_all(
                    format!(
                        "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n\
                         Content-Length: {}\r\nConnection: close\r\n\r\n{body}",
                        body.len()
                    )
                    .as_bytes(),
                );
            }
        });
        Self {
            dir,
            python,
            health_port,
            says,
        }
    }

    /// `up` for a cell that draws masks, with this bench's stand-in, its door at `door`.
    fn up(&self, door: u16, more: &[&str]) -> Command {
        self.up_as("handler-cell-is-ready", door, more)
    }

    /// Where this bench's cell keeps the records the cells of a machine share.
    fn records(&self) -> PathBuf {
        self.dir.join("records")
    }

    /// [`Bench::up`], the cell under a name of its own.
    fn up_as(&self, name: &str, door: u16, more: &[&str]) -> Command {
        let records = self.records();
        std::fs::create_dir_all(&records).expect("a directory for the records");
        let mut command = Command::new(env!("CARGO_BIN_EXE_hecate-node"));
        command
            .arg("up")
            .args(["--cell", "segmentation"])
            .args(["--python", self.python.to_str().expect("a path in words")])
            .args(["--engine-port", &self.health_port.to_string()])
            .args(["--no-discovery", "--listen", "127.0.0.1:0"])
            .args(["--ingress", &format!("127.0.0.1:{door}")])
            .args(["--node-id", name, "--token", "a-token-of-the-test"])
            .args(more)
            .env("TMP", &records)
            .env("TEMP", &records)
            .env("TMPDIR", &records)
            .env_remove("HECATE_TOKEN")
            .env_remove("HECATE_PYTHON")
            .env_remove("HECATE_HANDLER_SAM")
            .stdin(Stdio::null());
        command
    }

    /// Runs `up` to its end: whether it ended well, and everything it said.
    ///
    /// A cell that should have stopped and did not is a cell that serves for ever: it is
    /// given two and a half minutes, stopped, and said to have started. What it says goes to
    /// a file and not to a pipe, which whatever it started would hold open after it.
    fn up_to_its_end(&self, more: &[&str]) -> (bool, String) {
        let said = self.dir.join("said.txt");
        let file = std::fs::File::create(&said).expect("a file for what it says");
        let mut cell = self
            .up(a_free_port(), more)
            .stdout(file.try_clone().expect("the same file"))
            .stderr(file)
            .spawn()
            .expect("the binary runs");
        let deadline = Instant::now() + Duration::from_secs(150);
        let ended = loop {
            if let Some(status) = cell.try_wait().expect("the cell can be asked") {
                break Some(status.success());
            }
            if Instant::now() > deadline {
                break None;
            }
            std::thread::sleep(Duration::from_millis(200));
        };
        let text = std::fs::read_to_string(&said).unwrap_or_default();
        if let Some(well) = ended {
            return (well, text);
        }
        stop(cell);
        (
            true,
            format!("IT DID NOT END, and was stopped by the test: {text}"),
        )
    }

    /// What the stand-in was started with.
    fn told(&self) -> String {
        std::fs::read_to_string(self.dir.join("argv.txt")).unwrap_or_default()
    }

    /// What the stand-in was told the other cells of the machine had been given.
    fn told_given(&self) -> String {
        std::fs::read_to_string(self.dir.join("given.txt"))
            .unwrap_or_default()
            .trim()
            .to_owned()
    }

    /// Whether the stand-in the cell started is still there. Asked only where a process can
    /// be asked; elsewhere nothing is claimed.
    fn the_sidecar_is_still_there(&self) -> Option<bool> {
        if cfg!(windows) {
            return None;
        }
        let pid = std::fs::read_to_string(self.dir.join("pid.txt")).ok()?;
        let deadline = Instant::now() + Duration::from_secs(10);
        loop {
            let there = Command::new("kill")
                .args(["-0", pid.trim()])
                .stderr(Stdio::null())
                .status()
                .is_ok_and(|status| status.success());
            if !there || Instant::now() > deadline {
                return Some(there);
            }
            std::thread::sleep(Duration::from_millis(200));
        }
    }
}

impl Drop for Bench {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.dir);
    }
}

/// Stops a cell the test left running, and what it started.
fn stop(mut cell: Child) {
    if cfg!(windows) {
        let _ = Command::new("taskkill")
            .args(["/PID", &cell.id().to_string(), "/T", "/F"])
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .status();
    }
    let _ = cell.kill();
    let _ = cell.wait();
}

#[test]
fn a_cell_behind_the_sidecar_opens_its_door_when_its_model_is_held_and_not_before() {
    let bench = Bench::new("held", LOADING, true);
    let door = a_free_port();
    let mut cell = bench
        .up(door, &[])
        .stdout(Stdio::null())
        .stderr(Stdio::null())
        .spawn()
        .expect("the binary runs");

    // The sidecar answers and says its model is loading: for as long as it says so the cell
    // has no door. Four seconds is some eight of the node's looks at the health.
    let until = Instant::now() + Duration::from_secs(4);
    let mut opened_early = false;
    while Instant::now() < until {
        opened_early |= TcpStream::connect(("127.0.0.1", door)).is_ok();
        std::thread::sleep(Duration::from_millis(200));
    }
    let ended_early = cell.try_wait().expect("the cell can be asked").is_some();
    let told = bench.told();

    // Now it holds it.
    HELD.clone_into(&mut bench.says.lock().expect("what is said"));
    let until = Instant::now() + Duration::from_secs(60);
    let mut opened = false;
    while !opened && Instant::now() < until {
        opened = TcpStream::connect(("127.0.0.1", door)).is_ok();
        std::thread::sleep(Duration::from_millis(200));
    }
    stop(cell);

    assert!(
        told.contains("hecate.handlers.sidecar") && told.contains("--load SAM"),
        "the sidecar was not told to load the model of the cell: {told:?}"
    );
    assert!(
        !opened_early,
        "READY TOO SOON: the cell opened its door while its model was loading"
    );
    assert!(!ended_early, "the cell ended while its model was loading");
    assert!(
        opened,
        "the cell never opened its door once its model was held"
    );
}

#[test]
fn a_model_the_sidecar_could_not_load_stops_the_cell_with_the_reason() {
    let bench = Bench::new("refused", REFUSED, true);
    let (ended_well, said) = bench.up_to_its_end(&[]);
    assert!(!ended_well, "a cell with no model started: {said}");
    assert!(
        said.contains("the library torch is not installed"),
        "the reason was not given: {said}"
    );
    assert_ne!(
        bench.the_sidecar_is_still_there(),
        Some(true),
        "the sidecar of a cell that did not start was left running"
    );
}

#[test]
fn a_model_that_is_never_loaded_stops_the_cell_at_the_limit_the_operator_gave() {
    let bench = Bench::new("never", LOADING, true);
    let began = Instant::now();
    let (ended_well, said) = bench.up_to_its_end(&["--model-load-minutes", "1"]);
    let took = began.elapsed();
    assert!(!ended_well, "a cell with no model started: {said}");
    assert!(
        said.contains("was not loaded in 1 minutes") && said.contains("cargando"),
        "the limit and the last thing the sidecar said were not given: {said}"
    );
    assert!(
        took >= Duration::from_secs(60) && took < Duration::from_secs(120),
        "the limit was one minute and the cell waited {took:?}"
    );
    assert_ne!(
        bench.the_sidecar_is_still_there(),
        Some(true),
        "the sidecar of a cell that did not start was left running"
    );

    // And a limit that is not minutes is refused before anything is started.
    let unread = Bench::new("unread", LOADING, true);
    let (ended_well, said) = unread.up_to_its_end(&["--model-load-minutes", "soon"]);
    assert!(
        !ended_well && said.contains("--model-load-minutes"),
        "{said}"
    );
    assert!(unread.told().is_empty(), "a sidecar was started: {said}");
}

#[test]
fn a_sidecar_that_ends_while_its_model_loads_stops_the_cell() {
    let bench = Bench::new("ended", LOADING, false);
    let (ended_well, said) = bench.up_to_its_end(&[]);
    assert!(!ended_well, "a cell with no sidecar started: {said}");
    assert!(
        said.contains("the sidecar exited"),
        "it was not said that the sidecar ended: {said}"
    );
}

/// Whether a door answers before `limit` has passed.
fn opens_within(door: u16, limit: Duration) -> bool {
    let until = Instant::now() + limit;
    while Instant::now() < until {
        if TcpStream::connect(("127.0.0.1", door)).is_ok() {
            return true;
        }
        std::thread::sleep(Duration::from_millis(200));
    }
    false
}

/// Two cells of one machine, the second started while the first loads its model.
///
/// What a model behind the sidecar takes is not known until it is held, so nobody else is
/// placed meanwhile: the second cell starts no sidecar until the first says its model is
/// held, and its sidecar is then told what the first was given. The two share the folder of
/// the records, as two cells of a machine do; the first cell's record is written here, in
/// the place of the sidecar that would write it.
#[test]
fn a_second_cell_is_not_placed_while_the_first_loads_its_model() {
    let first = Bench::new("turn-first", LOADING, true);
    let second = Bench::new("turn-second", HELD, true);
    let (first_door, second_door) = (a_free_port(), a_free_port());
    let first_cell = first
        .up_as("the-first-cell", first_door, &[])
        .stdout(Stdio::null())
        .stderr(Stdio::null())
        .spawn()
        .expect("the binary runs");
    // The first has its turn once its sidecar has been started.
    let until = Instant::now() + Duration::from_secs(60);
    while first.told().is_empty() && Instant::now() < until {
        std::thread::sleep(Duration::from_millis(100));
    }
    let first_started = !first.told().is_empty();
    std::fs::write(
        first
            .records()
            .join(format!("hecate-accelerator-{}.gib", first_cell.id())),
        "1.800",
    )
    .expect("the record of the first cell");

    let records = first.records();
    let said = second.dir.join("said.txt");
    let file = std::fs::File::create(&said).expect("a file for what it says");
    let second_cell = second
        .up_as("the-second-cell", second_door, &[])
        .env("TMP", &records)
        .env("TEMP", &records)
        .env("TMPDIR", &records)
        .stdout(file.try_clone().expect("the same file"))
        .stderr(file)
        .spawn()
        .expect("the binary runs");
    // Until it says it waits, and then six seconds more, three of its looks at the turn: a
    // cell that had not got as far as its placing would have started nothing either.
    let until = Instant::now() + Duration::from_secs(60);
    let mut waited = false;
    while !waited && Instant::now() < until {
        waited = std::fs::read_to_string(&said)
            .unwrap_or_default()
            .contains("waits for its turn");
        std::thread::sleep(Duration::from_millis(100));
    }
    std::thread::sleep(Duration::from_secs(6));
    let started_early = !second.told().is_empty();
    let opened_early = TcpStream::connect(("127.0.0.1", second_door)).is_ok();

    // The first holds its model: its door opens, and the turn is the second's.
    HELD.clone_into(&mut first.says.lock().expect("what is said"));
    let first_opened = opens_within(first_door, Duration::from_secs(60));
    let second_opened = opens_within(second_door, Duration::from_secs(60));
    let told = second.told_given();
    stop(second_cell);
    stop(first_cell);

    assert!(first_started, "the first cell started no sidecar");
    assert!(
        waited,
        "the second cell never said it waited for its turn: {}",
        std::fs::read_to_string(&said).unwrap_or_default()
    );
    assert!(
        !started_early,
        "PLACED TOO SOON: the second cell started its sidecar while the first loaded its model"
    );
    assert!(!opened_early, "the second cell opened its door meanwhile");
    assert!(first_opened, "the first cell never opened its door");
    assert!(
        second_opened,
        "the second cell never opened its door after the first held its model"
    );
    assert_eq!(
        told, "1.800",
        "the second cell's sidecar was not told what the first was given"
    );
}

/// A cell that is ended while it is being placed leaves its turn free.
///
/// The turn is kept by the system for the process that has it: the first cell is stopped by
/// force while its model loads, with no chance to give anything back, and a second cell
/// started after it starts its sidecar at once.
#[test]
fn a_cell_ended_while_it_is_placed_leaves_its_turn_free() {
    let first = Bench::new("turn-ended", LOADING, true);
    let second = Bench::new("turn-after", HELD, true);
    let first_cell = first
        .up_as("the-cell-that-ends", a_free_port(), &[])
        .stdout(Stdio::null())
        .stderr(Stdio::null())
        .spawn()
        .expect("the binary runs");
    let until = Instant::now() + Duration::from_secs(60);
    while first.told().is_empty() && Instant::now() < until {
        std::thread::sleep(Duration::from_millis(100));
    }
    let first_started = !first.told().is_empty();
    stop(first_cell);

    let records = first.records();
    let door = a_free_port();
    let second_cell = second
        .up_as("the-cell-after", door, &[])
        .env("TMP", &records)
        .env("TEMP", &records)
        .env("TMPDIR", &records)
        .stdout(Stdio::null())
        .stderr(Stdio::null())
        .spawn()
        .expect("the binary runs");
    let opened = opens_within(door, Duration::from_secs(60));
    stop(second_cell);

    assert!(first_started, "the first cell started no sidecar");
    assert!(
        opened,
        "the turn of a cell that was ended was never given to the next"
    );
}
