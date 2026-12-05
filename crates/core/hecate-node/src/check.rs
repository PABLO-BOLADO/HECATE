//! `hecate-node check`: what would stop a cell from starting on this machine, said before it is
//! started.
//!
//! # Why it exists
//!
//! `up` does a dozen things in a row and stops at the first that fails. On a machine that has
//! never run a cell —a board, the first day— that is a dozen starts, each ending in one line.
//! This command looks at all of it without starting anything and says, one line each, what is
//! there and what is missing: the machine, the engine, the models and which one would be served
//! and how, whether the door can be opened, and whether the cells this one is told about can be
//! reached and say who they are.
//!
//! ```text
//! hecate-node check --models-dir ~/models --engine ~/llama.cpp/build/bin/llama-server \
//!     --token "$TOKEN" --ingress-seed http://192.168.1.20:8080
//! ```
//!
//! It takes the options of `up` and reads them the same way. It exits with a failure when
//! something a cell needs is missing, so that it can gate a script.

use std::net::SocketAddr;
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};
use std::time::{Duration, Instant};

use crate::par;
use crate::up;

/// One line of the report.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Line {
    /// Whether what was looked at is in order. `None`: said for information, nothing to pass.
    pub ok: Option<bool>,
    /// What was looked at.
    pub what: String,
    /// What was found, and what to do about it when it is not in order.
    pub found: String,
}

impl Line {
    fn pass(what: &str, found: impl Into<String>) -> Self {
        Self {
            ok: Some(true),
            what: what.to_owned(),
            found: found.into(),
        }
    }

    fn fail(what: &str, found: impl Into<String>) -> Self {
        Self {
            ok: Some(false),
            what: what.to_owned(),
            found: found.into(),
        }
    }

    fn note(what: &str, found: impl Into<String>) -> Self {
        Self {
            ok: None,
            what: what.to_owned(),
            found: found.into(),
        }
    }

    /// The line as it is printed.
    #[must_use]
    pub fn render(&self) -> String {
        let mark = match self.ok {
            Some(true) => "ok  ",
            Some(false) => "FAIL",
            None => "    ",
        };
        format!("{mark}  {:<10} {}", self.what, self.found)
    }
}

/// Whether a report has a line that fails.
#[must_use]
pub fn failed(lines: &[Line]) -> bool {
    lines.iter().any(|line| line.ok == Some(false))
}

/// The address a flag names, or its default, and whether it can be bound right now.
fn door(args: &[String], flag: &str, default: &str) -> Line {
    let raw = crate::value(args, flag).unwrap_or(default);
    match raw.parse::<SocketAddr>() {
        Err(_) => Line::fail("door", format!("{flag} {raw}: not an address (host:port)")),
        Ok(address) => match std::net::TcpListener::bind(address) {
            Ok(_) => Line::pass("door", format!("{flag} {address} can be opened")),
            Err(error) => Line::fail(
                "door",
                format!(
                    "{flag} {address} cannot be opened ({error}): another process holds it, or \
                     choose another port"
                ),
            ),
        },
    }
}

/// What the engine binary says of itself, if it runs at all.
/// Whether the machine is on mains power, when that can be told: `Some(false)` on a battery.
///
/// On Linux it is read from `/sys/class/power_supply`; on Windows the system is asked. A machine
/// with no battery, or one that does not say, gives `None`.
fn on_mains() -> Option<bool> {
    if cfg!(windows) {
        let output = Command::new("powershell")
            .args([
                "-NoProfile",
                "-Command",
                "(Get-CimInstance -Namespace root/wmi -ClassName BatteryStatus).PowerOnline",
            ])
            .stdin(Stdio::null())
            .output()
            .ok()?;
        let said = String::from_utf8_lossy(&output.stdout)
            .trim()
            .to_lowercase();
        return match said.lines().next()? {
            "true" => Some(true),
            "false" => Some(false),
            _ => None,
        };
    }
    let supplies = std::fs::read_dir("/sys/class/power_supply").ok()?;
    let mut battery = false;
    for supply in supplies.filter_map(Result::ok) {
        let kind = std::fs::read_to_string(supply.path().join("type")).unwrap_or_default();
        match kind.trim() {
            "Mains" | "USB" | "USB_C" | "USB_PD" => {
                if std::fs::read_to_string(supply.path().join("online"))
                    .is_ok_and(|online| online.trim() == "1")
                {
                    return Some(true);
                }
            }
            "Battery" => battery = true,
            _ => {}
        }
    }
    battery.then_some(false)
}

/// The line about power: said only when the machine runs on its battery.
///
/// # Why it exists
///
/// A measurement of 2026-11-20 ran with the laptop on its battery: the system held the
/// processor back and a cell on the processor wrote 1,3 tokens a second where it writes 29 on
/// mains, answers timed out, and nothing said why. A cell is a guest on its machine and has to
/// say what the machine is giving it.
fn power() -> Option<Line> {
    (on_mains() == Some(false)).then(|| {
        Line::note(
            "power",
            "on battery: the system may hold the processor back and the cell will be slow; plug the machine in before it serves or is measured",
        )
    })
}

/// The name of the neural processor of this machine, when it has one that says so.
///
/// On Windows the system is asked for a device that names itself as one; on Linux a compute
/// accelerator registers under `/sys/class/accel`. A machine that has none, or does not say,
/// gives `None`.
fn neural_processor() -> Option<String> {
    if cfg!(windows) {
        let output = Command::new("powershell")
            .args([
                "-NoProfile",
                "-Command",
                "(Get-CimInstance Win32_PnPEntity | Where-Object { $_.Name -match 'NPU|AI Boost|Neural Process' } | Select-Object -First 1).Name",
            ])
            .stdin(Stdio::null())
            .output()
            .ok()?;
        return first_line(&String::from_utf8_lossy(&output.stdout));
    }
    let devices = std::fs::read_dir("/sys/class/accel").ok()?;
    for device in devices.filter_map(Result::ok) {
        let about =
            std::fs::read_to_string(device.path().join("device/uevent")).unwrap_or_default();
        if let Some(driver) = about.lines().find_map(|line| line.strip_prefix("DRIVER=")) {
            return Some(driver.trim().to_owned());
        }
    }
    None
}

/// The first line that says something, trimmed.
fn first_line(said: &str) -> Option<String> {
    said.lines()
        .map(str::trim)
        .find(|line| !line.is_empty())
        .map(str::to_owned)
}

/// The line about the neural processor: said when the machine has one, because the engine of
/// a text cell does not use it and the operator should know that part of the machine is idle.
fn npu() -> Option<Line> {
    neural_processor().map(|name| {
        Line::note(
            "npu",
            format!(
                "{name} is here and the engine of this cell does not use it: a model served on it by another engine can join the tissue as one more cell (--backend remote)"
            ),
        )
    })
}

fn engine(binary: &Path) -> Line {
    match Command::new(binary)
        .arg("--version")
        .stdin(Stdio::null())
        .output()
    {
        Ok(output) => {
            let said = String::from_utf8_lossy(&output.stderr).into_owned()
                + &String::from_utf8_lossy(&output.stdout);
            let first = said
                .lines()
                .find(|line| !line.trim().is_empty())
                .unwrap_or("it ran and said nothing")
                .trim()
                .to_owned();
            // It started and ended badly: a library it needs is missing, or it is a build
            // for another machine. That is not an engine that is ready.
            if output.status.success() {
                Line::pass("engine", format!("{}: {first}", binary.display()))
            } else {
                Line::fail(
                    "engine",
                    format!(
                        "{} ran and ended with {}: {first}",
                        binary.display(),
                        output.status
                    ),
                )
            }
        }
        Err(error) => Line::fail(
            "engine",
            format!(
                "{} does not run ({error}): pass --engine <path to llama-server> or set {}",
                binary.display(),
                up::ENGINE_VARIABLE
            ),
        ),
    }
}

/// The seeds of the command line: every address a cell is told about.
fn seeds(args: &[String]) -> Vec<String> {
    let mut found = Vec::new();
    let mut rest = args.iter();
    while let Some(arg) = rest.next() {
        if arg == "--ingress-seed"
            && let Some(raw) = rest.next()
        {
            // `name=url,model,…` or the address alone.
            let url = raw.split_once('=').map_or(raw.as_str(), |(_, rest)| rest);
            found.push(url.split(',').next().unwrap_or(url).trim().to_owned());
        }
    }
    found
}

/// Asks the cell at `base` who it is, with the token this process was given.
async fn seed(base: &str) -> Line {
    let Ok(endpoint) = par::Endpoint::parse(&format!("{base}/health")) else {
        return Line::fail("seed", format!("{base}: not an address (http://host:port)"));
    };
    let began = Instant::now();
    match par::get(&endpoint, Duration::from_secs(5)).await {
        Err(error) => Line::fail(
            "seed",
            format!(
                "{base} does not answer ({error}): is the cell up, is its door on the network \
                 (--ingress 0.0.0.0:…), does a firewall let the port in?"
            ),
        ),
        Ok(reply) if reply.status != 200 => {
            Line::fail("seed", format!("{base} answered {}", reply.status))
        }
        Ok(reply) => match crate::ingress::Introduction::read(&reply.body) {
            Ok(cell) => Line::pass(
                "seed",
                format!(
                    "{base} is `{}`, serving {} ({} ms)",
                    cell.node,
                    cell.model,
                    began.elapsed().as_millis()
                ),
            ),
            Err(reason) => Line::fail("seed", format!("{base}: {reason}")),
        },
    }
}

/// The model `up` would serve with these options, and how.
fn model(args: &[String], accelerator: up::Accelerator, free_ram_gib: f64) -> Vec<Line> {
    placed(args, accelerator, free_ram_gib).0
}

/// [`model`], and where the model would be put and what it would be given there, in GiB.
fn placed(
    args: &[String],
    accelerator: up::Accelerator,
    free_ram_gib: f64,
) -> (Vec<Line>, Option<(up::Placement, f64)>) {
    let mut given = None;
    let lines = placed_into(args, accelerator, free_ram_gib, &mut given);
    (lines, given)
}

fn placed_into(
    args: &[String],
    accelerator: up::Accelerator,
    free_ram_gib: f64,
    given: &mut Option<(up::Placement, f64)>,
) -> Vec<Line> {
    let share = crate::value(args, "--memory-share")
        .and_then(|raw| raw.parse::<f64>().ok())
        .filter(|share| *share > 0.0 && *share <= 1.0)
        .unwrap_or(up::DEFAULT_MEMORY_SHARE);
    let asked_slots = crate::value(args, "--engine-slots").and_then(|raw| raw.parse::<u32>().ok());
    let slots = asked_slots.unwrap_or(up::DEFAULT_ENGINE_SLOTS);
    // As `up` counts it: what the engine was granted for prompts it has read is not free.
    // A value that is not one stops `up`, so it is said here.
    let cache_mib = match up::engine_cache_mib(args) {
        Ok(mib) => mib,
        Err(why) => return vec![Line::fail("model", why)],
    };
    let free_ram_gib = (free_ram_gib - f64::from(cache_mib) / 1024.0).max(0.0);
    let named = crate::value(args, "--model");
    let mut models: Vec<up::ModelFile> =
        if let Some(path) = named.map(Path::new).filter(|path| path.is_file()) {
            up::model_at(path).into_iter().collect()
        } else {
            let Some(directory) = crate::value(args, "--models-dir")
                .map(PathBuf::from)
                .or_else(|| std::env::var_os(up::MODELS_VARIABLE).map(PathBuf::from))
            else {
                return vec![Line::fail(
                    "models",
                    format!(
                        "no directory named: pass --models-dir <dir> or set {}",
                        up::MODELS_VARIABLE
                    ),
                )];
            };
            let found = up::models_in(&directory);
            if found.is_empty() {
                return vec![Line::fail(
                    "models",
                    format!("{} holds no .gguf file", directory.display()),
                )];
            }
            match named {
                Some(wanted) => match up::find_model(wanted, &found) {
                    Ok(index) => vec![found[index].clone()],
                    Err(reason) => return vec![Line::fail("models", reason)],
                },
                None => found,
            }
        };
    // The projector the operator names is the one the engine is handed: counted as `up` does.
    if let Err(why) = up::with_the_projector_named(args, &mut models) {
        return vec![Line::fail("model", why)];
    }
    let mut lines = vec![Line::note(
        "models",
        format!(
            "{} to choose from: {}",
            models.len(),
            models
                .iter()
                .map(|model| format!("{} ({:.1} GiB)", model.name, model.gib))
                .collect::<Vec<_>>()
                .join(", ")
        ),
    )];
    // The same two rules `up` applies: a named model is served even beyond the cell's share
    // and takes the slots that fit inside it; an unnamed one is chosen inside the share.
    let chosen = if named.is_some() {
        up::choose_named(
            &models[0],
            accelerator,
            free_ram_gib,
            share,
            slots,
            asked_slots.is_some(),
        )
        .map(|(placement, with)| (0, placement, with))
    } else {
        up::choose_model_and_slots(
            &models,
            accelerator,
            free_ram_gib,
            share,
            slots,
            asked_slots.is_none(),
        )
    };
    match chosen {
        None => lines.push(Line::fail(
            "model",
            format!(
                "none fits in {:.0} % of the free memory: name a smaller one with --model, or \
                 raise --memory-share",
                share * 100.0
            ),
        )),
        Some((index, placement, with)) => {
            let model = &models[index];
            let stated = if model.shape.is_some() {
                "its file states its shape"
            } else {
                "its file does not state its shape: judged by its size"
            };
            lines.push(Line::pass(
                "model",
                format!(
                    "{} would be served {} with {with} slot(s), needing {:.1} GiB ({stated})",
                    model.name,
                    match placement {
                        up::Placement::Gpu => "on the accelerator",
                        up::Placement::Cpu => "on the processor",
                    },
                    up::required_gib_with(model, with)
                ),
            ));
            let draft = up::draft_of(
                args,
                model,
                with,
                placement,
                accelerator,
                free_ram_gib,
                share,
            )
            .ok()
            .flatten();
            *given = Some((placement, up::given_gib(model, with, draft.as_deref())));
            if placement == up::Placement::Cpu && accelerator != up::Accelerator::None {
                lines.push(Line::note(
                    "model",
                    "it does not fit on the accelerator: expect a slow cell".to_owned(),
                ));
            }
        }
    }
    lines
}

/// Where each cell of a file of cells would be put, one after another, before any is started.
///
/// # Why it exists
///
/// `up --cells` starts the cells in turn, and each asks what is free when its turn comes. A
/// fault in that count put six models on a card that holds two, and it was found by a run
/// that took 2.7 times as long, not by anything that looked at the start (report, 23.55).
/// This says the whole placement without loading a model: each cell is placed by the rules
/// of `up` on what the cells before it leave, on the accelerator and in the system memory.
#[must_use]
pub fn cells_report(args: &[String], path: &str) -> Vec<Line> {
    let file = match std::fs::read_to_string(path)
        .map_err(|error| error.to_string())
        .and_then(|text| {
            serde_json::from_str::<up::CellsFile>(&text).map_err(|error| error.to_string())
        }) {
        Ok(file) => file,
        Err(reason) => return vec![Line::fail("cells", format!("{path}: {reason}"))],
    };
    let mut common: Vec<String> = Vec::new();
    let mut rest = args.iter();
    while let Some(arg) = rest.next() {
        if arg == "--cells" {
            rest.next();
            continue;
        }
        common.push(arg.clone());
    }
    let hardware = mesh_profiler::detect();
    // What the cells before were given, each with the device it named if it named one.
    let mut given_there: Vec<up::Grant> = Vec::new();
    let mut accelerator =
        up::accelerator_once_given(&common, &given_there).unwrap_or_else(|_| up::accelerator());
    let mut free_ram_gib = hardware.ram_available_gb;
    let mut lines = vec![Line::note(
        "machine",
        format!(
            "{:.1} GiB of memory free, accelerator: {}",
            free_ram_gib,
            match accelerator {
                up::Accelerator::Dedicated(free) => format!("its own memory, {free:.1} GiB free"),
                up::Accelerator::Shared => "shares the system memory".to_owned(),
                up::Accelerator::None => "none found".to_owned(),
            }
        ),
    )];
    let mut on_the_accelerator = 0_usize;
    for (index, cell) in file.cells.iter().enumerate() {
        let arguments = up::cell_arguments(index, cell, &common);
        // A cell that names no device beside a cell known to be on one: as `up` places it.
        let named = crate::value(&arguments, up::DEVICE_FLAG).is_some();
        let arguments = if crate::value(&arguments, "--cell").is_some() {
            arguments
        } else {
            up::with_the_device_chosen(&arguments, &given_there)
        };
        if let (false, Some(device)) = (named, crate::value(&arguments, up::DEVICE_FLAG)) {
            lines.push(Line::note(
                &cell.name,
                format!(
                    "names no device and another cell is on one: put on {device}, the \
                     device with most room"
                ),
            ));
        }
        if let Some(kind) = crate::value(&arguments, "--cell") {
            lines.push(Line::note(
                &cell.name,
                format!("a cell of kind {kind}: its engine places it, not this check"),
            ));
            continue;
        }
        // Asked with the cell's own arguments, as `up` asks: a cell that names its device
        // is placed by what is left on that one. What `up` would refuse is said here.
        let accelerator = match up::accelerator_once_given(&arguments, &given_there) {
            Ok(found) => found,
            Err(why) => {
                lines.push(Line::fail(&cell.name, why));
                continue;
            }
        };
        let (found, given) = placed(&arguments, accelerator, free_ram_gib);
        for line in found
            .into_iter()
            .filter(|line| line.what == "model" || line.ok == Some(false))
        {
            lines.push(Line {
                what: cell.name.clone(),
                ..line
            });
        }
        // What a cell's engine was granted for past prompts is the machine's memory wherever
        // its model lives, and is not there for the cells after it.
        if given.is_some() {
            let granted = f64::from(up::engine_cache_mib(&arguments).unwrap_or(0)) / 1024.0;
            free_ram_gib = (free_ram_gib - granted).max(0.0);
        }
        match (given, accelerator) {
            (Some((up::Placement::Gpu, gib)), up::Accelerator::Dedicated(_)) => {
                given_there.push(up::Grant {
                    device: crate::value(&arguments, up::DEVICE_FLAG).map(str::to_owned),
                    gib,
                });
                on_the_accelerator += 1;
            }
            (Some((up::Placement::Gpu, gib)), _) => {
                free_ram_gib = (free_ram_gib - gib).max(0.0);
                on_the_accelerator += 1;
            }
            (Some((up::Placement::Cpu, gib)), _) => {
                free_ram_gib = (free_ram_gib - gib).max(0.0);
            }
            (None, _) => {}
        }
    }
    // What a cell that names no device would find after them all.
    accelerator = up::accelerator_once_given(&common, &given_there).unwrap_or(accelerator);
    lines.push(Line::note(
        "left",
        format!(
            "{on_the_accelerator} cell(s) on the accelerator{}; {free_ram_gib:.1} GiB of memory left",
            match accelerator {
                up::Accelerator::Dedicated(free) => format!(", {free:.1} GiB left there"),
                _ => String::new(),
            }
        ),
    ));
    lines
}

/// Everything the command looks at, in order.
pub async fn report(args: &[String]) -> Vec<Line> {
    let hardware = mesh_profiler::detect();
    // A value of the option that cannot be read is said by `up`; here the machine is asked.
    // A device the cell names and cannot have is said here too: `up` would not start.
    let asked = up::accelerator_for(args);
    let refused = asked
        .as_ref()
        .err()
        .filter(|_| crate::value(args, up::DEVICE_FLAG).is_some())
        .cloned();
    let accelerator = asked.unwrap_or_else(|_| up::accelerator());
    let mut lines = vec![Line::note(
        "machine",
        format!(
            "{}, {:.1} GiB of memory free, accelerator: {}",
            hardware.cpu_brand,
            hardware.ram_available_gb,
            match accelerator {
                up::Accelerator::Dedicated(free) => format!("its own memory, {free:.1} GiB free"),
                up::Accelerator::Shared => "shares the system memory".to_owned(),
                up::Accelerator::None =>
                    "none found: the model will run on the processor".to_owned(),
            }
        ),
    )];
    if let Some(why) = refused {
        lines.push(Line::fail("accelerator", why));
    }
    if let Some(line) = npu() {
        lines.push(line);
    }
    if let Some(line) = power() {
        lines.push(line);
    }
    lines.push(match crate::lan_address() {
        Some(address) => Line::pass(
            "network",
            format!("this machine is {address} on its network: what its peers will call"),
        ),
        None => Line::fail(
            "network",
            "this machine has no address on a network: other cells cannot reach it".to_owned(),
        ),
    });
    let remote =
        crate::value(args, "--cell").is_some_and(|kind| kind.eq_ignore_ascii_case("remote"));
    if !remote && crate::value(args, "--cell").is_none() {
        lines.push(engine(&up::engine_binary(args)));
        lines.extend(model(args, accelerator, hardware.ram_available_gb));
    }
    lines.push(door(args, "--ingress", "0.0.0.0:8080"));
    lines.push(door(args, "--listen", "127.0.0.1:17010"));
    lines.push(
        if crate::value(args, "--token").is_some() || std::env::var_os("HECATE_TOKEN").is_some() {
            Line::pass(
                "token",
                "one is given: every cell of the tissue has to hold the same".to_owned(),
            )
        } else {
            Line::note(
                "token",
                "none: this cell will answer any host that can reach its door (--token)".to_owned(),
            )
        },
    );
    let told = seeds(args);
    if told.is_empty() {
        lines.push(Line::note(
            "seed",
            "none: this cell starts a tissue of its own (--ingress-seed http://host:port joins one)"
                .to_owned(),
        ));
    }
    for base in told {
        lines.push(seed(&base).await);
    }
    lines
}

/// `hecate-node check`.
///
/// # Errors
/// When something a cell needs is missing: the report says what.
pub async fn check(args: &[String]) -> crate::CliResult {
    let token = crate::value(args, "--token")
        .map(str::to_owned)
        .or_else(|| std::env::var("HECATE_TOKEN").ok());
    let _ = par::configurar(par::of_a_command(token)?);
    if let Some(path) = crate::value(args, "--cells") {
        let lines = cells_report(args, path);
        for line in &lines {
            println!("{}", line.render());
        }
        if failed(&lines) {
            return Err("a cell of this file would not start: see the lines marked FAIL".into());
        }
        println!("\n`hecate-node up` with the same options starts these cells");
        return Ok(());
    }
    let lines = report(args).await;
    for line in &lines {
        println!("{}", line.render());
    }
    if failed(&lines) {
        return Err("this machine is not ready to be a cell: see the lines marked FAIL".into());
    }
    println!("\nready: `hecate-node up` with the same options starts the cell");
    Ok(())
}

#[cfg(test)]
mod tests {
    #![allow(clippy::unwrap_used, clippy::expect_used)]

    use super::*;

    fn words(line: &str) -> Vec<String> {
        line.split_whitespace().map(str::to_owned).collect()
    }

    #[test]
    fn the_seeds_of_a_command_line_are_read_in_both_forms() {
        assert_eq!(
            seeds(&words(
                "--ingress-seed http://a:8080 --token t --ingress-seed b=http://b:8081,model,role:reserve"
            )),
            ["http://a:8080", "http://b:8081"]
        );
        assert_eq!(seeds(&words("--token t")), Vec::<String>::new());
    }

    #[test]
    fn a_door_that_is_taken_and_an_address_that_is_not_one_fail_and_say_why() {
        let held = std::net::TcpListener::bind("127.0.0.1:0").expect("bind");
        let taken = held.local_addr().expect("address").to_string();
        let line = door(
            &words(&format!("--ingress {taken}")),
            "--ingress",
            "0.0.0.0:8080",
        );
        assert_eq!(line.ok, Some(false), "{line:?}");
        assert!(line.found.contains("cannot be opened"), "{line:?}");
        drop(held);
        // Free, once nobody holds it. On Linux a test beside this one that starts a
        // program holds a copy of every open socket of this process from the moment its
        // child is made until the child runs its own program: the door stays taken for
        // that instant, and the look said so (it failed three runs of four on a board
        // with the tests of this file together, none of thirty alone). It is looked at
        // again for a second before that is called a failure.
        let look = || {
            door(
                &words(&format!("--ingress {taken}")),
                "--ingress",
                "0.0.0.0:8080",
            )
        };
        let mut free = look();
        for _ in 0..50 {
            if free.ok == Some(true) {
                break;
            }
            std::thread::sleep(std::time::Duration::from_millis(20));
            free = look();
        }
        assert_eq!(free.ok, Some(true), "{free:?}");
        let nonsense = door(&words("--ingress nowhere"), "--ingress", "0.0.0.0:8080");
        assert_eq!(nonsense.ok, Some(false));
    }

    #[test]
    fn an_engine_that_is_not_there_and_models_that_are_not_there_fail_with_what_to_do() {
        let line = engine(Path::new("/no/such/llama-server"));
        assert_eq!(line.ok, Some(false));
        assert!(line.found.contains("--engine"), "{line:?}");

        let empty = std::env::temp_dir().join(format!("hecate-check-{}", std::process::id()));
        let _ = std::fs::create_dir_all(&empty);
        let lines = model(
            &words(&format!("--models-dir {}", empty.display())),
            up::Accelerator::None,
            16.0,
        );
        assert!(failed(&lines), "{lines:?}");
        assert!(lines[0].found.contains("holds no .gguf"), "{lines:?}");
        let _ = std::fs::remove_dir_all(&empty);

        assert!(failed(&[Line::pass("a", "b"), Line::fail("c", "d")]));
        assert!(!failed(&[Line::pass("a", "b"), Line::note("c", "d")]));
        assert_eq!(Line::fail("door", "shut").render(), "FAIL  door       shut");
    }

    #[test]
    fn the_name_of_a_device_is_its_first_line_that_says_something() {
        assert_eq!(
            first_line(
                "
  Intel(R) AI Boost 
"
            ),
            Some("Intel(R) AI Boost".to_owned())
        );
        assert_eq!(
            first_line(
                " 
"
            ),
            None,
            "a machine without one says nothing"
        );
    }
}
