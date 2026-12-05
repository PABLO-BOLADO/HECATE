//! What `hecate-node up` starts an engine with, read from the engine's side.
//!
//! # What is measured
//!
//! The real binary, run as a command, with a stand-in for the engine: a script that answers
//! `--help` and `--list-devices` with what the test wrote for it and, started to serve, writes
//! down the arguments it was started with and the records it finds of what cells were given,
//! and ends. `up` then says its engine ended, which is how the test knows it got that far.
//!
//! * an engine that lists the option is told to keep nothing of past prompts, and what the
//!   operator grants when he grants some;
//! * a cell that names its device has its engine told that device, by the option the engine
//!   lists, and its record says the device beside a figure that is a figure alone;
//! * a cell that names none has its engine told no device, and leaves no name beside its record;
//! * a cell that names none, beside a cell of the machine known to be on a device, has its
//!   engine told the device with most room left, and its record names it; beside a cell
//!   that is on no known device it is told none, as before;
//! * a device the engine does not list, and an engine that lists no option to be told one, are
//!   refused before any engine is started to serve;
//! * a grant an engine cannot be told is refused;
//! * a cell that reads pictures has its engine handed the projector beside its model, and the
//!   record of what it was given says more than that of the same cell without one, by what the
//!   node says a projector takes;
//! * a cell served by an engine waits for its turn to be placed: while another cell of the
//!   machine holds it, its engine is not started to serve.
//!
//! # Why it exists
//!
//! The functions that say what an engine is told were tested each alone, and three outside
//! readers said three times that the tests passed with the call to them taken out of `up`
//! (report, 23.92 and 23.93). This one does not.
//!
//! On a board whose accelerator shares the system memory there is no device to name: there
//! the test asks that naming one is refused, and the rest of what is told is the same.

#![allow(clippy::unwrap_used, clippy::expect_used)]

use std::path::{Path, PathBuf};
use std::process::Command;

const HELP_KNOWS: &str = "usage: engine [options]\n\
-dev,  --device <dev1,dev2,..>   devices to use for offloading\n\
--list-devices                   print list of available devices and exit\n\
-cram, --cache-ram N             set the maximum cache size in MiB (default: 8192)\n\
--load-mode MODE                 how the model is loaded (default: mmap)\n";

const HELP_KNOWS_NEITHER: &str = "usage: engine [options]\n\
--list-devices                   print list of available devices and exit\n";

const DEVICES: &str = "Available devices:\n  \
STAND0: a card that is not there (16000 MiB, 15000 MiB free)\n  \
STAND1: another (6000 MiB, 5000 MiB free)\n";

/// Whether this machine's accelerator shares the system memory, as `up` tells it.
fn shares_the_memory() -> bool {
    Path::new("/etc/nv_tegra_release").exists()
}

/// A directory of this test's own, with the stand-in engine in it and a model that is a file.
struct Bench {
    dir: PathBuf,
    engine: PathBuf,
    model: PathBuf,
}

impl Bench {
    fn new(name: &str, help: &str) -> Self {
        Self::with_a_projector(name, help, 0)
    }

    /// The same, with a projector of `projector_mib` beside the model when that is not nothing.
    fn with_a_projector(name: &str, help: &str, projector_mib: usize) -> Self {
        let dir = std::env::temp_dir().join(format!(
            "hecate-engine-is-told-{name}-{}",
            std::process::id()
        ));
        let _ = std::fs::remove_dir_all(&dir);
        std::fs::create_dir_all(&dir).expect("a directory");
        std::fs::write(dir.join("help.txt"), help).expect("the help");
        std::fs::write(dir.join("devices.txt"), DEVICES).expect("the devices");
        let model = dir.join("stand-in-model.gguf");
        std::fs::write(&model, vec![0_u8; 4096]).expect("a model file");
        if projector_mib > 0 {
            std::fs::write(
                dir.join("mmproj-stand-in-model.gguf"),
                vec![0_u8; projector_mib * 1024 * 1024],
            )
            .expect("a projector file");
        }
        let engine = if cfg!(windows) {
            let path = dir.join("engine.cmd");
            std::fs::write(
                &path,
                "@echo off\r\n\
                 if \"%~1\"==\"--help\" ( type \"%~dp0help.txt\" & exit /b 0 )\r\n\
                 if \"%~1\"==\"--list-devices\" ( type \"%~dp0devices.txt\" & exit /b 0 )\r\n\
                 echo %* > \"%~dp0argv.txt\"\r\n\
                 dir /b \"%TEMP%\\hecate-accelerator-*\" > \"%~dp0records.txt\" 2>nul\r\n\
                 type \"%TEMP%\\hecate-accelerator-*.gib\" > \"%~dp0figure.txt\" 2>nul\r\n\
                 type \"%TEMP%\\hecate-accelerator-*.device\" > \"%~dp0named.txt\" 2>nul\r\n\
                 exit /b 3\r\n",
            )
            .expect("the stand-in");
            path
        } else {
            let path = dir.join("engine.sh");
            std::fs::write(
                &path,
                "#!/bin/sh\n\
                 d=$(dirname \"$0\")\n\
                 case \"$1\" in\n\
                 --help) cat \"$d/help.txt\"; exit 0;;\n\
                 --list-devices) cat \"$d/devices.txt\"; exit 0;;\n\
                 esac\n\
                 echo \"$@\" > \"$d/argv.txt\"\n\
                 ls \"$TMPDIR\" | grep '^hecate-accelerator-' > \"$d/records.txt\" 2>/dev/null\n\
                 cat \"$TMPDIR\"/hecate-accelerator-*.gib > \"$d/figure.txt\" 2>/dev/null\n\
                 cat \"$TMPDIR\"/hecate-accelerator-*.device > \"$d/named.txt\" 2>/dev/null\n\
                 exit 3\n",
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
        Self { dir, engine, model }
    }

    /// Runs `up` with this bench's engine and model and `more`; whether it ended well and
    /// everything it said.
    fn up(&self, more: &[&str]) -> (bool, String) {
        let output = self.command(more).output().expect("the binary runs");
        (
            output.status.success(),
            format!(
                "{}{}",
                String::from_utf8_lossy(&output.stdout),
                String::from_utf8_lossy(&output.stderr)
            ),
        )
    }

    /// Where the cells of this bench keep the records a machine's cells share.
    fn records(&self) -> PathBuf {
        self.dir.join("records")
    }

    /// `up` with this bench's engine and model and `more`, not yet run; what an earlier run
    /// left is taken away.
    fn command(&self, more: &[&str]) -> Command {
        for left in ["argv.txt", "records.txt", "figure.txt", "named.txt"] {
            let _ = std::fs::remove_file(self.dir.join(left));
        }
        let records = self.records();
        let _ = std::fs::remove_dir_all(&records);
        std::fs::create_dir_all(&records).expect("a directory for the records");
        let mut command = Command::new(env!("CARGO_BIN_EXE_hecate-node"));
        command
            .arg("up")
            .args(["--model", self.model.to_str().expect("a path in words")])
            .args(["--engine", self.engine.to_str().expect("a path in words")])
            .args(["--draft", "none", "--no-discovery"])
            .args(["--ingress", "127.0.0.1:0", "--listen", "127.0.0.1:0"])
            .args([
                "--node-id",
                "engine-is-told",
                "--token",
                "a-token-of-the-test",
            ])
            .args(more)
            // The records of what cells were given are this run's alone.
            .env("TMP", &records)
            .env("TEMP", &records)
            .env("TMPDIR", &records)
            .env_remove("HECATE_TOKEN")
            .env_remove("HECATE_ENGINE");
        command
    }

    /// What the stand-in wrote in `file`, or nothing if it was never started to serve.
    fn wrote(&self, file: &str) -> Option<String> {
        std::fs::read_to_string(self.dir.join(file))
            .ok()
            .map(|text| text.trim().to_owned())
    }

    /// The words the engine was started to serve with.
    fn told(&self) -> Option<Vec<String>> {
        self.wrote("argv.txt")
            .map(|line| line.split_whitespace().map(str::to_owned).collect())
    }
}

impl Drop for Bench {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.dir);
    }
}

/// Whether `words` has `option` followed by `value`.
fn says(words: &[String], option: &str, value: &str) -> bool {
    words
        .windows(2)
        .any(|pair| pair[0] == option && pair[1] == value)
}

#[test]
fn an_engine_is_started_with_what_the_node_says_it_tells_it() {
    let bench = Bench::new("knows", HELP_KNOWS);

    // No device named, nothing granted: nothing kept of past prompts, no device told.
    let (ended_well, said) = bench.up(&[]);
    assert!(
        !ended_well,
        "the stand-in ends, so `up` cannot have ended well:\n{said}"
    );
    let told = bench
        .told()
        .unwrap_or_else(|| panic!("THE ENGINE WAS NEVER STARTED TO SERVE:\n{said}"));
    assert!(
        says(&told, "--cache-ram", "0"),
        "AN ENGINE THAT LISTS THE OPTION WAS NOT TOLD TO KEEP NOTHING: {told:?}"
    );
    if !shares_the_memory() {
        assert!(
            !told.iter().any(|word| word == "--device"),
            "a cell that names no device has its engine told none: {told:?}"
        );
        assert!(
            bench
                .wrote("figure.txt")
                .is_some_and(|figure| figure.parse::<f64>().is_ok()),
            "the record of what the cell was given is a figure alone: {:?}",
            bench.wrote("figure.txt")
        );
        assert_eq!(
            bench.wrote("named.txt").unwrap_or_default(),
            "",
            "a cell that names no device leaves no name beside its record"
        );
    }

    // What the operator grants is what the engine is told.
    let (_, said) = bench.up(&["--engine-cache-mib", "256"]);
    let told = bench
        .told()
        .unwrap_or_else(|| panic!("THE ENGINE WAS NEVER STARTED TO SERVE:\n{said}"));
    assert!(
        says(&told, "--cache-ram", "256"),
        "THE GRANT DID NOT REACH THE ENGINE: {told:?}"
    );

    // A cell that names its device.
    let (ended_well, said) = bench.up(&["--accelerator-device", "STAND1"]);
    assert!(!ended_well);
    if shares_the_memory() {
        assert!(
            bench.told().is_none() && said.contains("--accelerator-device"),
            "where the memory is shared there is no device to name:\n{said}"
        );
    } else {
        let told = bench
            .told()
            .unwrap_or_else(|| panic!("THE ENGINE WAS NEVER STARTED TO SERVE:\n{said}"));
        assert!(
            says(&told, "--device", "STAND1"),
            "THE ENGINE WAS NOT TOLD THE DEVICE THE CELL NAMED: {told:?}"
        );
        assert!(says(&told, "--cache-ram", "0"), "{told:?}");
        assert_eq!(
            bench.wrote("named.txt").as_deref(),
            Some("STAND1"),
            "THE RECORD DOES NOT SAY THE DEVICE: {:?}",
            bench.wrote("records.txt")
        );
        assert!(
            bench
                .wrote("figure.txt")
                .is_some_and(|figure| figure.parse::<f64>().is_ok()),
            "A NODE BEFORE THIS ONE COULD NOT READ THE RECORD: {:?}",
            bench.wrote("figure.txt")
        );
    }

    // A device the engine does not list: refused, with the names it lists, and no engine
    // started to serve.
    let (ended_well, said) = bench.up(&["--accelerator-device", "STAND7"]);
    assert!(!ended_well && bench.told().is_none(), "{said}");
    if !shares_the_memory() {
        assert!(said.contains("STAND0, STAND1"), "{said}");
    }
}

#[test]
fn an_engine_that_cannot_be_told_is_not_started_as_if_it_had_been() {
    let bench = Bench::new("knows-neither", HELP_KNOWS_NEITHER);

    // It lists no option for what it keeps of past prompts: it is told nothing of it and serves.
    let (_, said) = bench.up(&[]);
    let told = bench
        .told()
        .unwrap_or_else(|| panic!("THE ENGINE WAS NEVER STARTED TO SERVE:\n{said}"));
    assert!(
        !told
            .iter()
            .any(|word| word == "--cache-ram" || word == "--load-mode"),
        "AN ENGINE WAS TOLD AN OPTION IT DOES NOT LIST: {told:?}"
    );

    // A grant it cannot be told is a bound nobody keeps: refused, in words that say why.
    let (ended_well, said) = bench.up(&["--engine-cache-mib", "256"]);
    assert!(!ended_well && said.contains("--engine-cache-mib"), "{said}");

    // A device it cannot be told: refused before it is started to serve.
    let (ended_well, said) = bench.up(&["--accelerator-device", "STAND1"]);
    assert!(
        !ended_well && bench.told().is_none() && said.contains("--accelerator-device"),
        "{said}"
    );
}

#[test]
fn the_projector_of_a_cell_is_handed_to_its_engine_and_counted_in_what_it_was_given() {
    const PROJECTOR_MIB: usize = 8;
    let words = Bench::new("words", HELP_KNOWS);
    let eyes = Bench::with_a_projector("eyes", HELP_KNOWS, PROJECTOR_MIB);

    let (_, said) = words.up(&[]);
    let told = words
        .told()
        .unwrap_or_else(|| panic!("THE ENGINE WAS NEVER STARTED TO SERVE:\n{said}"));
    assert!(
        !told.iter().any(|word| word == "--mmproj"),
        "a cell of words alone has its engine handed no projector: {told:?}"
    );
    let without = words.wrote("figure.txt");

    let (_, said) = eyes.up(&[]);
    let told = eyes
        .told()
        .unwrap_or_else(|| panic!("THE ENGINE WAS NEVER STARTED TO SERVE:\n{said}"));
    assert!(
        told.windows(2)
            .any(|pair| pair[0] == "--mmproj" && pair[1].ends_with("mmproj-stand-in-model.gguf")),
        "THE ENGINE WAS NOT HANDED THE PROJECTOR BESIDE THE MODEL: {told:?}"
    );
    if !shares_the_memory() {
        let figure = |text: Option<String>| {
            text.and_then(|text| text.parse::<f64>().ok())
                .expect("the record is a figure")
        };
        // What the node says a projector takes: its file by 1.5 and 0.1 GiB for the
        // picture being read. The record is written to a thousandth.
        #[allow(clippy::cast_precision_loss)]
        let counted = PROJECTOR_MIB as f64 / 1024.0 * 1.5 + 0.1;
        let more = figure(eyes.wrote("figure.txt")) - figure(without);
        assert!(
            (more - counted).abs() < 0.002,
            "THE PROJECTOR IS NOT IN WHAT THE CELL WAS GIVEN: {more:.3} GiB more, {counted:.3} counted"
        );
    }
}

/// A cell served by an engine waits for its turn to be placed.
///
/// The turn is a file of the machine the system keeps locked for the cell that has it. The
/// test holds it, as a cell loading a model of a size not known would: for as long as it
/// does, the engine is not started to serve; when it lets go, it is.
#[test]
fn a_cell_served_by_an_engine_waits_for_its_turn_to_be_placed() {
    let bench = Bench::new("turn", HELP_KNOWS);
    let mut command = bench.command(&[]);
    let turn = std::fs::OpenOptions::new()
        .read(true)
        .write(true)
        .create(true)
        .truncate(false)
        .open(bench.records().join("hecate-placing.lock"))
        .expect("the file of the turn");
    turn.try_lock().expect("nobody else has the turn");
    let said = bench.dir.join("said.txt");
    let file = std::fs::File::create(&said).expect("a file for what it says");
    let mut cell = command
        .stdout(file.try_clone().expect("the same file"))
        .stderr(file)
        .spawn()
        .expect("the binary runs");
    // Until it says it waits, and then six seconds more, three of its looks at the turn: a
    // cell that had not got as far as its placing would have started nothing either.
    let until = std::time::Instant::now() + std::time::Duration::from_secs(60);
    let mut waited = false;
    while !waited && std::time::Instant::now() < until {
        waited = std::fs::read_to_string(&said)
            .unwrap_or_default()
            .contains("waits for its turn");
        std::thread::sleep(std::time::Duration::from_millis(100));
    }
    std::thread::sleep(std::time::Duration::from_secs(6));
    let started_early = bench.told().is_some();
    let ended_early = cell.try_wait().expect("the cell can be asked").is_some();
    drop(turn);
    let until = std::time::Instant::now() + std::time::Duration::from_secs(60);
    while bench.told().is_none() && std::time::Instant::now() < until {
        std::thread::sleep(std::time::Duration::from_millis(200));
    }
    let started = bench.told().is_some();
    let _ = cell.kill();
    let _ = cell.wait();

    assert!(
        waited,
        "the cell never said it waited for its turn: {}",
        std::fs::read_to_string(&said).unwrap_or_default()
    );
    assert!(
        !started_early,
        "PLACED TOO SOON: the engine was started to serve while another cell had the turn"
    );
    assert!(!ended_early, "the cell ended while it waited for its turn");
    assert!(
        started,
        "the engine was never started once the turn was given back"
    );
}

/// A process of this program that is alive and does nothing: a cell that waits for a turn
/// to be placed which this test holds, in a directory of its own. A record counts only
/// under the number of a running process of this program.
struct Idle {
    cell: std::process::Child,
    _turn: std::fs::File,
}

impl Idle {
    fn new(bench: &Bench) -> Self {
        let dir = bench.dir.join("idle");
        std::fs::create_dir_all(&dir).expect("a directory of its own");
        let turn = std::fs::OpenOptions::new()
            .read(true)
            .write(true)
            .create(true)
            .truncate(false)
            .open(dir.join("hecate-placing.lock"))
            .expect("the file of the turn");
        turn.try_lock().expect("nobody else has the turn");
        let cell = Command::new(env!("CARGO_BIN_EXE_hecate-node"))
            .arg("up")
            .args(["--model", bench.model.to_str().expect("a path in words")])
            .args(["--engine", bench.engine.to_str().expect("a path in words")])
            .args(["--draft", "none", "--no-discovery"])
            .args(["--ingress", "127.0.0.1:0", "--listen", "127.0.0.1:0"])
            .env("TMP", &dir)
            .env("TEMP", &dir)
            .env("TMPDIR", &dir)
            .env_remove("HECATE_TOKEN")
            .env_remove("HECATE_ENGINE")
            .stdout(std::process::Stdio::null())
            .stderr(std::process::Stdio::null())
            .spawn()
            .expect("the binary runs");
        Self { cell, _turn: turn }
    }
}

impl Drop for Idle {
    fn drop(&mut self) {
        let _ = self.cell.kill();
        let _ = self.cell.wait();
    }
}

/// A record, as a cell of this machine leaves it, of `gib` given on `device` (or on no known
/// device), under the number of `cell`.
fn another_cell(bench: &Bench, cell: &Idle, gib: &str, device: Option<&str>) {
    let record = bench
        .records()
        .join(format!("hecate-accelerator-{}.gib", cell.cell.id()));
    match device {
        Some(name) => std::fs::write(record.with_extension("device"), name).expect("the name"),
        None => {
            let _ = std::fs::remove_file(record.with_extension("device"));
        }
    }
    std::fs::write(&record, gib).expect("the figure");
}

#[test]
fn a_cell_that_names_no_device_beside_a_cell_on_a_known_one_is_put_where_most_is_left() {
    if shares_the_memory() {
        return;
    }
    let bench = Bench::new("placed", HELP_KNOWS);
    let other = Idle::new(&bench);
    let run = |gib: &str, device: Option<&str>| {
        let mut command = bench.command(&[]);
        another_cell(&bench, &other, gib, device);
        let output = command.output().expect("the binary runs");
        let said = format!(
            "{}{}",
            String::from_utf8_lossy(&output.stdout),
            String::from_utf8_lossy(&output.stderr)
        );
        let told = bench
            .told()
            .unwrap_or_else(|| panic!("THE ENGINE WAS NEVER STARTED TO SERVE: {said}"));
        (told, bench.wrote("named.txt").unwrap_or_default(), said)
    };

    // The larger device nearly full of another cell: 2.6 GiB left there, 4.9 on the other.
    let (told, named, said) = run("12.000", Some("STAND0"));
    assert!(
        says(&told, "--device", "STAND1"),
        "SENT TO THE PROCESSOR OR SPREAD: a device had room and the engine was not told it: \
         {told:?} {said}"
    );
    assert!(
        named.contains("STAND1"),
        "THE RECORD DOES NOT SAY WHERE THE NODE PUT THE CELL: {named:?}"
    );
    // The smaller device nearly full: 0.9 GiB left there, 14.6 on the other.
    let (told, _, said) = run("4.000", Some("STAND1"));
    assert!(says(&told, "--device", "STAND0"), "{told:?} {said}");
    // The same cell on no known device: nobody is placed, the engine spreads as it did.
    let (told, named, _) = run("12.000", None);
    assert!(
        !told.iter().any(|word| word == "--device"),
        "PLACED with no cell on a known device: {told:?}"
    );
    assert_eq!(
        named, "",
        "a name beside the record of a cell nobody placed"
    );
}

#[test]
fn the_plan_of_a_file_of_cells_says_where_the_node_would_put_a_cell_that_names_no_device() {
    if shares_the_memory() {
        return;
    }
    let bench = Bench::new("plan", HELP_KNOWS);
    let file = bench.dir.join("cells.json");
    let cells = serde_json::json!({ "cells": [
        { "name": "one", "up": ["--model", bench.model.to_str().expect("a path in words")] }
    ] });
    std::fs::write(&file, cells.to_string()).expect("the file of cells");
    let other = Idle::new(&bench);
    let plan = |gib: &str, device: Option<&str>| {
        let records = bench.records();
        let _ = std::fs::remove_dir_all(&records);
        std::fs::create_dir_all(&records).expect("a directory for the records");
        another_cell(&bench, &other, gib, device);
        let output = Command::new(env!("CARGO_BIN_EXE_hecate-node"))
            .arg("check")
            .args(["--cells", file.to_str().expect("a path in words")])
            .args(["--engine", bench.engine.to_str().expect("a path in words")])
            .env("TMP", &records)
            .env("TEMP", &records)
            .env("TMPDIR", &records)
            .env_remove("HECATE_TOKEN")
            .env_remove("HECATE_ENGINE")
            .output()
            .expect("the binary runs");
        format!(
            "{}{}",
            String::from_utf8_lossy(&output.stdout),
            String::from_utf8_lossy(&output.stderr)
        )
    };
    let said = plan("12.000", Some("STAND0"));
    assert!(
        said.contains("put on STAND1"),
        "THE PLAN DOES NOT SAY WHERE `up` WOULD PUT THE CELL: {said}"
    );
    let said = plan("4.000", Some("STAND1"));
    assert!(said.contains("put on STAND0"), "{said}");
    let said = plan("12.000", None);
    assert!(
        !said.contains("put on"),
        "PLACED in the plan with no cell on a known device: {said}"
    );
}
