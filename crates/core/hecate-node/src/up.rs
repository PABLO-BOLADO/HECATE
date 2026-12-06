//! `hecate-node up`: one command starts a cell.
//!
//! # The defect it closes
//!
//! A node did not start its own engine. To have one cell an operator had to find a
//! `llama-server`, choose a model that fits the machine, choose how many layers go to the GPU,
//! start it, wait for it, and then start `hecate-node serve` with eight flags that repeat what
//! the first command already said. "Each node is a cell with its own AI adapted to its hardware"
//! was a sentence about the operator, not about the node.
//!
//! # What `up` does
//!
//! 1. Looks at the machine: accelerator and free memory.
//! 2. Chooses the model: the one named with `--model`, or the largest in the models directory
//!    that fits in the share of memory the cell is allowed (`--memory-share`, half by default).
//!    The cell is a guest on the machine: it adapts to the hardware and leaves room for whoever
//!    else is using it.
//! 3. Starts the engine with that model, on the GPU when it fits there.
//! 4. Waits until the engine answers.
//! 5. Serves, with the role, the token and the peers given, listening on the network.
//!
//! When the node stops, the engine it started stops with it.
//!
//! ```text
//! hecate-node up
//! hecate-node up --role specialist:code --model qwen2.5-coder-1.5b --token s3cret \
//!     --ingress-seed laptop=http://192.168.1.10:8080,llama-3.2-3b
//! ```
//!
//! Every flag `up` does not know is passed to `serve` untouched.

use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::time::{Duration, Instant};

use tracing::{info, warn};

/// Environment variable with the directory of GGUF models.
pub const MODELS_VARIABLE: &str = "HECATE_MODELS";

/// Environment variable with the path of `llama-server`.
pub const ENGINE_VARIABLE: &str = "HECATE_LLAMA_SERVER";

/// The share of the free memory a cell takes when nobody says otherwise.
///
/// Half. A cell lives on a machine somebody else is using; taking everything that is free the
/// moment it starts would leave nothing for the next program the owner opens.
pub const DEFAULT_MEMORY_SHARE: f64 = 0.5;

/// Video memory a model the operator named leaves free on an accelerator with memory of its
/// own, in GiB.
///
/// # Why it exists
///
/// A model the operator names is served beyond the cell's share of the memory: he asked for
/// it. "Beyond the share" was "as long as it fits in what is free", and a machine with several
/// cells, each with a named model, filled its accelerator cell after cell: seen on 2026-11-22,
/// six engines left 94 % of the video memory taken, the desktop and everything else the owner
/// runs had the rest, and that machine's graphics driver reported errors and its engines
/// stopped generating. A named model now goes to the accelerator only if it leaves this much
/// of it free; otherwise it runs on the processor.
pub const ACCELERATOR_HEADROOM_GIB: f64 = 1.0;

/// System memory a model the operator named leaves free, in GiB: the same, for the processor.
pub const RAM_HEADROOM_GIB: f64 = 4.0;

/// The accelerator as a named model may count on it: what is free, less the headroom.
fn leaving_headroom(accelerator: Accelerator) -> Accelerator {
    match accelerator {
        Accelerator::Dedicated(free) => {
            Accelerator::Dedicated((free - ACCELERATOR_HEADROOM_GIB).max(0.0))
        }
        other => other,
    }
}

/// Memory a model needs beyond its file, as a factor of the file size.
///
/// The weights are the file; the context, the scratch buffers and the runtime come on top. A
/// quarter more is what the three-billion-parameter models of this repository take at a context
/// of 4096 tokens.
pub const OVERHEAD_FACTOR: f64 = 1.25;

/// Fixed memory an engine needs whatever the model, in GiB.
pub const OVERHEAD_GIB: f64 = 0.4;

/// Context the engine is started with, in tokens.
pub const CONTEXT_TOKENS: u32 = 4096;

/// How long the engine has to load the model and answer its health check.
pub const ENGINE_START_TIMEOUT: Duration = Duration::from_secs(300);

/// The accelerator a machine offers to the engine.
#[derive(Debug, Clone, Copy, PartialEq)]
pub enum Accelerator {
    /// A GPU with memory of its own. Holds what is free right now, in GiB.
    Dedicated(f64),
    /// A GPU that shares the system memory (a Jetson). The model has to fit in RAM.
    Shared,
    /// No accelerator the engine can use.
    None,
}

/// The file that makes a model read pictures, as it was found: the one counted is the one
/// the engine is handed.
#[derive(Debug, Clone, PartialEq)]
pub struct Projector {
    /// Where it is.
    pub path: PathBuf,
    /// Size of the file, in GiB; nothing if it could not be read.
    pub gib: f64,
}

impl Projector {
    /// The projector at `path`.
    #[must_use]
    pub fn at(path: PathBuf) -> Self {
        Self {
            gib: gib_of(&path),
            path,
        }
    }
}

/// A GGUF file a cell could serve.
#[derive(Debug, Clone, PartialEq)]
pub struct ModelFile {
    /// Where it is.
    pub path: PathBuf,
    /// The name the tissue knows it by. See [`model_name`].
    pub name: String,
    /// Size of the file, in GiB.
    pub gib: f64,
    /// What the file says of the model's architecture, when it says it: it decides the memory
    /// of the context. `None`: unknown, and the size of the file is all there is to go by.
    pub shape: Option<crate::gguf::Shape>,
    /// The projector the engine loads with it: the file that makes it read pictures. `None`
    /// for a model of words alone. See [`projector_needs`].
    pub projector: Option<Projector>,
}

/// Where the engine runs the model.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Placement {
    /// Every layer on the accelerator.
    Gpu,
    /// On the processor.
    Cpu,
}

/// The name of a model from its file: lower case, without the extension and the quantization.
///
/// `Qwen2.5-Coder-1.5B-Instruct-Q4_K_M.gguf` is `qwen2.5-coder-1.5b-instruct`. The quantization
/// is how the file was packed, not which model it is: two packings of one model answer to one
/// name, and an operator who wants a particular file names its path.
#[must_use]
pub fn model_name(path: &Path) -> String {
    let stem = path
        .file_stem()
        .and_then(|stem| stem.to_str())
        .unwrap_or("model")
        .to_lowercase();
    // The quantization is the last component and starts with `q` or `f` followed by a digit:
    // `q4_k_m`, `q8_0`, `f16`.
    match stem.rfind(['-', '.']) {
        Some(at)
            if stem[at + 1..].starts_with(['q', 'f'])
                && stem[at + 2..].starts_with(|c: char| c.is_ascii_digit()) =>
        {
            stem[..at].to_owned()
        }
        _ => stem,
    }
}

/// What a projector takes for each GiB of its file, once loaded.
pub const PROJECTOR_FACTOR: f64 = 1.5;

/// What reading a picture takes beyond the projector that is loaded, in GiB.
pub const PICTURE_WORKING_GIB: f64 = 0.1;

/// What the projector of a model that reads pictures takes, in GiB, where the model is.
///
/// # Why it exists
///
/// The node counted a cell's model and its contexts, and found its projector after it had
/// chosen where the cell goes: nothing was counted for it, on the card or in the machine's
/// memory, and nothing was said of it to the cells started after. Measured on one machine
/// (2026-12-02; each cell alone, one slot, a picture of 1024 by 768 asked two and three
/// times, the most the engine held while it was read):
///
/// | projector (its file) | on a card | on the processor |
/// |---|---:|---:|
/// | 677 MiB | 1 072 MiB | 990 MiB |
/// | 104 MiB | 234 MiB | 156 MiB |
///
/// A cell counted as needing 1.4 GiB took 2.55 of a card: more than the gigabyte of
/// headroom a device keeps. The figure here is one those four measures are under: the file
/// by [`PROJECTOR_FACTOR`] and [`PICTURE_WORKING_GIB`] for the picture being read (1 118
/// and 258 MiB). Between the two projectors what was taken rises by 1.46 MiB for each MiB
/// of file, on the card and on the processor alike: the factor is over that, so that a
/// projector larger than the ones measured is not counted under by the rule itself. Two
/// projectors, one size of picture, one engine, one slot: a measure that says otherwise
/// changes the two numbers, and they are named so that it can.
///
/// A projector that is there is counted even if its size could not be read: having one is
/// not the same as its size.
///
/// The projector is counted where the model is: an engine told to keep the model off the
/// accelerator is told the same of the projector, and one that puts the model on a card
/// puts the projector there unless told otherwise, which the node does not tell it.
#[must_use]
pub fn projector_needs(model: &ModelFile) -> f64 {
    model.projector.as_ref().map_or(0.0, |projector| {
        projector.gib * PROJECTOR_FACTOR + PICTURE_WORKING_GIB
    })
}

/// What a model needs to run, in GiB, its projector included.
#[must_use]
pub fn required_gib(model: &ModelFile) -> f64 {
    model.gib * OVERHEAD_FACTOR + OVERHEAD_GIB + projector_needs(model)
}

/// What the engine adds to the weights of a model whose shape is known, besides its context.
pub const WORKING_GIB: f64 = 0.3;

/// What a model needs to run with `slots` answers generated at once, each with the whole
/// context, in GiB.
///
/// With the shape of the model: its weights, the context of every slot and what the engine
/// works in. Checked against what the accelerator reported on this machine: 2,7 against 2,5
/// measured for one model with four slots, 4,0 against 4,0 for another of the same file size.
/// Without the shape it is [`required_gib`], which knows nothing of slots.
#[must_use]
pub fn required_gib_with(model: &ModelFile, slots: u32) -> f64 {
    match model.shape {
        Some(shape) => {
            model.gib * 1.03
                + shape.context_gib(CONTEXT_TOKENS, slots.max(1))
                + WORKING_GIB
                + projector_needs(model)
        }
        None => required_gib(model),
    }
}

/// Chooses the model, where it runs and with how many slots.
///
/// `share` is the fraction of the free memory the cell may take. With an accelerator that has
/// memory of its own, the **largest** model that fits in its share of the free video memory,
/// there. Otherwise the largest that fits in its share of the free system memory: on the
/// accelerator when it shares that memory, on the processor when there is none. "Largest"
/// stands for "most capable" and is only that, a stand-in: the file size is the one thing
/// known about every model without running it. An operator who knows better names the model.
/// `None` when nothing fits: the cell does not start with a model that would swap.
///
/// The largest model that fits is kept and the slots give way: a model is what the cell knows,
/// the slots are how many it serves at once. On an accelerator with memory of its own, the
/// largest model that fits with at least one slot is served there with as many slots, up to
/// `slots`, as fit beside it. `may_reduce` is false when the operator asked for that number:
/// then it is that number or the processor.
#[must_use]
pub fn choose_model_and_slots(
    models: &[ModelFile],
    accelerator: Accelerator,
    free_ram_gib: f64,
    share: f64,
    slots: u32,
    may_reduce: bool,
) -> Option<(usize, Placement, u32)> {
    let slots = slots.max(1);
    let lowest = if may_reduce { 1 } else { slots };
    let largest_within = |budget: f64| {
        let mut order: Vec<usize> = (0..models.len()).collect();
        order.sort_by(|a, b| {
            models[*b]
                .gib
                .total_cmp(&models[*a].gib)
                .then_with(|| models[*a].name.cmp(&models[*b].name))
        });
        order.into_iter().find_map(|index| {
            (lowest..=slots)
                .rev()
                .find(|with| required_gib_with(&models[index], *with) <= budget)
                .map(|with| (index, with))
        })
    };
    if let Accelerator::Dedicated(free_vram_gib) = accelerator
        && let Some((index, with)) = largest_within(free_vram_gib * share)
    {
        return Some((index, Placement::Gpu, with));
    }
    let placement = if accelerator == Accelerator::Shared {
        Placement::Gpu
    } else {
        Placement::Cpu
    };
    largest_within(free_ram_gib * share).map(|(index, with)| (index, placement, with))
}

/// Where a model the operator **named** runs, and with how many slots.
///
/// A named model is served even beyond the cell's share of the memory; its slots are not. The
/// cell takes as many as fit **inside its share**, and when none does, one, with whatever
/// memory that takes. Started first on an empty accelerator, a cell that took four slots
/// because they fitted left the next cell no room: measured, the second cell went to the
/// processor and ran five times slower. With `slots_asked`, the operator's number stands and
/// only where the model runs is decided. `None` when the model fits nowhere.
#[must_use]
pub fn choose_named(
    model: &ModelFile,
    accelerator: Accelerator,
    free_ram_gib: f64,
    share: f64,
    slots: u32,
    slots_asked: bool,
) -> Option<(Placement, u32)> {
    let one = std::slice::from_ref(model);
    // Beyond its share, and not beyond the headroom of the machine.
    let whole = leaving_headroom(accelerator);
    let ram = (free_ram_gib - RAM_HEADROOM_GIB).max(0.0);
    if slots_asked {
        return choose_model_and_slots(one, whole, ram, 1.0, slots, false)
            .map(|(_, placement, with)| (placement, with));
    }
    choose_model_and_slots(one, accelerator, free_ram_gib, share, slots, true)
        .filter(|(_, placement, _)| *placement == Placement::Gpu)
        .or_else(|| choose_model_and_slots(one, whole, ram, 1.0, 1, true))
        // On the processor the slots cost system memory, which is not what was short.
        .map(|(_, placement, with)| {
            if placement == Placement::Cpu {
                (placement, slots)
            } else {
                (placement, with)
            }
        })
}

/// Finds a model by the name the operator gave: a path to a file, or a name in the directory.
///
/// A name matches a file whose [`model_name`] is equal to it or starts with it, so `llama-3.2-3b`
/// finds `Llama-3.2-3B-Instruct-Q4_K_M.gguf`. Two files that match are an error that lists them:
/// choosing one in silence would serve a model the operator did not ask for.
///
/// # Errors
/// A sentence for the operator when nothing matches or more than one does.
pub fn find_model(wanted: &str, models: &[ModelFile]) -> Result<usize, String> {
    let wanted_lower = wanted.to_lowercase();
    let exact: Vec<usize> = (0..models.len())
        .filter(|index| models[*index].name == wanted_lower)
        .collect();
    let matches = if exact.is_empty() {
        (0..models.len())
            .filter(|index| models[*index].name.starts_with(&wanted_lower))
            .collect()
    } else {
        exact
    };
    match matches.as_slice() {
        [one] => Ok(*one),
        [] => Err(format!(
            "no model named {wanted:?}: the directory holds {}",
            models
                .iter()
                .map(|model| model.name.as_str())
                .collect::<Vec<_>>()
                .join(", ")
        )),
        several => Err(format!(
            "{wanted:?} matches {} models ({}): name one, or give the path of the file",
            several.len(),
            several
                .iter()
                .map(|index| models[*index].name.as_str())
                .collect::<Vec<_>>()
                .join(", ")
        )),
    }
}

/// Whether a GGUF file is a vision projector and not a model: the half of a vision model that
/// turns an image into what the language half reads. By convention its name says `mmproj`.
#[must_use]
pub fn is_projector(path: &Path) -> bool {
    path.file_name()
        .and_then(|name| name.to_str())
        .is_some_and(|name| name.to_lowercase().contains("mmproj"))
}

/// The projector that goes with a model, among the files of its directory.
///
/// A projector belongs to a model when its name, without the `mmproj` mark, names the same
/// model: `mmproj-SmolVLM-256M-Instruct-Q8_0.gguf` goes with `SmolVLM-256M-Instruct-Q8_0.gguf`
/// and with any other packing of it. `None` when there is none, and then the cell is text only.
#[must_use]
pub fn projector_for(model: &Path, files: &[PathBuf]) -> Option<PathBuf> {
    let wanted = model_name(model);
    files
        .iter()
        .filter(|file| is_projector(file))
        .find(|file| {
            let cleaned = model_name(file)
                .replace("mmproj", "")
                .trim_matches(['-', '_', '.'])
                .to_owned();
            !cleaned.is_empty() && (cleaned == wanted || wanted.starts_with(&cleaned))
        })
        .cloned()
}

/// The projector that sits beside `model` in its directory, if one does: what the engine is
/// handed when the operator names none, and what is counted with the model.
#[must_use]
pub fn projector_beside(model: &Path) -> Option<PathBuf> {
    let siblings: Vec<PathBuf> = model
        .parent()
        .and_then(|directory| std::fs::read_dir(directory).ok())
        .map(|entries| {
            entries
                .filter_map(Result::ok)
                .map(|entry| entry.path())
                .collect()
        })
        .unwrap_or_default();
    projector_for(model, &siblings)
}

/// The size of a file in GiB, or nothing if it cannot be read.
fn gib_of(path: &Path) -> f64 {
    #[allow(clippy::cast_precision_loss)]
    std::fs::metadata(path).map_or(0.0, |file| {
        file.len() as f64 / mesh_profiler::detect::BYTES_PER_GIB
    })
}

/// The projector the operator named (`--mmproj`) is the one the engine is handed whatever
/// model is served: it is the one counted with each of `models`.
///
/// # Errors
///
/// When the file named is not there, in the words `up` says it.
pub fn with_the_projector_named(args: &[String], models: &mut [ModelFile]) -> Result<(), String> {
    let Some(path) = crate::value(args, "--mmproj") else {
        return Ok(());
    };
    if !Path::new(path).is_file() {
        return Err(format!("--mmproj {path}: no such file"));
    }
    let named = Projector::at(PathBuf::from(path));
    for model in models {
        model.projector = Some(named.clone());
    }
    Ok(())
}

/// The arguments the engine is started with. With a projector, the engine reads images.
#[must_use]
pub fn engine_arguments(
    model: &Path,
    port: u16,
    placement: Placement,
    projector: Option<&Path>,
) -> Vec<String> {
    engine_arguments_with_slots(model, port, placement, projector, DEFAULT_ENGINE_SLOTS)
}

/// What a cell started with `up` tells its model before every question.
///
/// It says how to answer and not in which language. What it does to the share of right answers
/// against the instruction of the measurements has not been measured.
pub const CELL_INSTRUCTION: &str = "Answer briefly and directly, in the language of the question.";

/// Tokens of the generation `up` asks for before the cell joins a tissue.
pub const WARM_UP_TOKENS: u32 = 24;

/// Below this many tokens a second a cell is told it is slow. Not a limit: a number below which
/// a person stops reading along, and a board that falls back to the processor lands under it.
pub const SLOW_CELL_TOKENS_PER_SECOND: f64 = 5.0;

/// How many answers an engine started by `up` generates at once, unless told otherwise.
///
/// Four is what the engine chose by itself when nothing was said, and that is how this was
/// found: it also **divided** the context it was given among those four, so a cell started with
/// a context of 4 096 tokens gave each request 1 024, and nobody had decided that. The number
/// is now said, and each slot has the whole context. Measured on this machine with eight
/// callers and answers of some fifty tokens (`scripts/measure-load.py --work`): one slot 70
/// requests a minute, four 150, eight 220, for 2,1, 2,6 and 3,2 GB of the accelerator.
pub const DEFAULT_ENGINE_SLOTS: u32 = 4;

/// As [`engine_arguments`], with `slots` requests generated at once.
///
/// # Why it exists
///
/// An engine started by `up` generated one answer at a time: a second request waited for the
/// first to finish, whatever the accelerator could have done in between. With several slots the
/// engine advances several answers in the same pass over the model. Each slot is given the
/// whole context a single one had, so the memory the context takes grows with the slots; the
/// operator chooses the number (`--engine-slots`), `up` does not guess it.
#[must_use]
pub fn engine_arguments_with_slots(
    model: &Path,
    port: u16,
    placement: Placement,
    projector: Option<&Path>,
    slots: u32,
) -> Vec<String> {
    let slots = slots.max(1);
    let layers = match placement {
        Placement::Gpu => "99",
        Placement::Cpu => "0",
    };
    let mut arguments = vec![
        "-m".to_owned(),
        model.display().to_string(),
        "--host".to_owned(),
        "127.0.0.1".to_owned(),
        "--port".to_owned(),
        port.to_string(),
        "-ngl".to_owned(),
        layers.to_owned(),
        "-c".to_owned(),
        // The engine divides its context among its slots: each keeps what one had.
        (CONTEXT_TOKENS * slots).to_string(),
    ];
    // Always said: an engine left to choose divides the context behind the operator's back.
    arguments.push("--parallel".to_owned());
    arguments.push(slots.to_string());
    if let Some(projector) = projector {
        arguments.push("--mmproj".to_owned());
        arguments.push(projector.display().to_string());
    }
    arguments
}

/// Whether one dash-separated part of a model's name is its size: `3b`, `0.5b`, `135m`.
fn is_size(part: &str) -> bool {
    let Some(number) = part.strip_suffix(['b', 'm']) else {
        return false;
    };
    number.starts_with(|c: char| c.is_ascii_digit())
        && number.chars().all(|c| c.is_ascii_digit() || c == '.')
}

/// The name of a model without its size: the models of one series share it.
///
/// `qwen2.5-3b-instruct` and `qwen2.5-0.5b-instruct` are both `qwen2.5-instruct`;
/// `qwen2.5-coder-1.5b-instruct` is `qwen2.5-coder-instruct`, another series.
#[must_use]
pub fn series(name: &str) -> String {
    name.split('-')
        .filter(|part| !is_size(part))
        .collect::<Vec<_>>()
        .join("-")
}

/// The model that drafts for `model` in speculative decoding, among `models`: the smallest of
/// its own series that is less than half its size.
///
/// # Why it exists
///
/// The vision asks for speculative decoding and for the GPU and the processor to work at once.
/// A small model of the same series proposes several tokens and the cell's model checks them in
/// one pass: what it accepts costs one step of the large model instead of several, and the
/// answer is the one the large model would have written. It only works when the two models read
/// and write the same tokens, and a series shares its vocabulary, so the draft is looked for in
/// the series and nowhere else. No candidate, no speculation: the cell serves as it did.
#[must_use]
pub fn draft_for(model: &ModelFile, models: &[ModelFile]) -> Option<ModelFile> {
    let wanted = series(&model.name);
    models
        .iter()
        .filter(|candidate| candidate.path != model.path)
        .filter(|candidate| candidate.gib < model.gib / 2.0)
        .filter(|candidate| series(&candidate.name) == wanted)
        .min_by(|a, b| a.gib.total_cmp(&b.gib))
        .cloned()
}

/// What the engine is told to draft with `draft`, kept where the cell's model is.
///
/// The kind of speculation is said: given only the draft, the engine loads it and does not use
/// it. And the draft goes where the model goes. Measured on this machine with `qwen2.5-3b` on
/// the accelerator and `qwen2.5-0.5b` drafting (40 worked tasks, greedy): 68,9 tokens a second
/// without a draft and 75,6 with the draft on the accelerator (170,1 and 204,3 with four
/// callers; eight drafted tokens in ten accepted), and 44,5 with the draft on the processor,
/// which is slower than not drafting at all. The answers are worded differently in about half
/// of the tasks and are right as often (20 and 21 of 40).
#[must_use]
pub fn draft_arguments(draft: &Path, placement: Placement) -> Vec<String> {
    let layers = match placement {
        Placement::Gpu => "99",
        Placement::Cpu => "0",
    };
    vec![
        "--spec-draft-model".to_owned(),
        draft.display().to_string(),
        "--spec-type".to_owned(),
        "draft-simple".to_owned(),
        "--spec-draft-ngl".to_owned(),
        layers.to_owned(),
    ]
}

/// What an engine placed on the processor is told on a machine whose accelerator has memory of
/// its own: to take none of that memory.
///
/// # Why it exists
///
/// "No layer on the accelerator" is not "nothing on the accelerator". Measured on this machine
/// (6 GiB of video memory, 2026-11-23): an engine of the accelerated build started with no
/// layer offloaded still took 164 MiB of it, and a vision model 1 082 MiB, because its
/// projector is loaded there whatever the layers are. Six cells placed on the processor
/// filled the memory that had been left free for the cells placed on the accelerator. With
/// these arguments the same engines take 0 MiB.
#[must_use]
pub fn off_the_accelerator(
    placement: Placement,
    accelerator: Accelerator,
    projector: bool,
) -> Vec<String> {
    if placement != Placement::Cpu || !matches!(accelerator, Accelerator::Dedicated(_)) {
        return Vec::new();
    }
    let mut arguments = vec!["--device".to_owned(), "none".to_owned()];
    if projector {
        arguments.push("--no-mmproj-offload".to_owned());
    }
    arguments
}

/// What an engine whose model lives on an accelerator with memory of its own is told, so that
/// the machine's memory does not keep the file of the model as well.
///
/// # Why it exists
///
/// The vision's point 2: a cell leaves headroom to whoever uses the machine. An engine maps
/// the file of its model into memory to read it; with every layer on the accelerator nothing
/// reads those pages again, and they stay counted to the engine. Measured on this machine
/// (2026-12-01, a model of 2.4 GB, every layer on the card, 106 tokens a second either way):
/// the engine kept 2 800 MB of the machine's memory with the file mapped and 625 MB with it
/// read. Eleven cells started one after the other took the machine from 14 GB free to 1 GB
/// at the fifth.
///
/// The option has had two names. Which one the engine knows is read in what the engine says
/// of itself (`help`, the text of its `--help`); an engine that knows neither is told nothing
/// and serves as before. A model on the processor is left mapped: there the pages are the
/// model, and mapped they are shared with the cache of the system. A model is placed on such
/// an accelerator only when it fits in what is free of it ([`choose_model_and_slots`]), so
/// "on the accelerator" here is every layer.
#[must_use]
pub fn not_kept_twice(placement: Placement, accelerator: Accelerator, help: &str) -> Vec<String> {
    if placement != Placement::Gpu || !matches!(accelerator, Accelerator::Dedicated(_)) {
        return Vec::new();
    }
    if lists_option(help, "--load-mode") && help.contains("- none:") {
        vec!["--load-mode".to_owned(), "none".to_owned()]
    } else if lists_option(help, "--no-mmap") {
        vec!["--no-mmap".to_owned()]
    } else {
        Vec::new()
    }
}

/// The option that says how much of the machine's memory the engine may keep for the prompts
/// it has already read.
pub const ENGINE_CACHE_FLAG: &str = "--engine-cache-mib";

/// What `--engine-cache-mib` grants, in MiB: nothing unless the operator says so.
///
/// # Errors
///
/// When the value is not a whole number of MiB up to 65 536.
pub fn engine_cache_mib(args: &[String]) -> Result<u32, String> {
    match crate::value(args, ENGINE_CACHE_FLAG) {
        None => Ok(0),
        Some(raw) => raw
            .parse::<u32>()
            .ok()
            .filter(|mib| *mib <= 65_536)
            .ok_or_else(|| {
                format!("{ENGINE_CACHE_FLAG} is a number of MiB up to 65536, not {raw:?}")
            }),
    }
}

/// What an engine is told so that it keeps no more than `mib` of the machine's memory for
/// the prompts it has read before.
///
/// # Why it exists
///
/// The vision's point 2: a cell leaves headroom to whoever uses the machine. An engine may
/// keep the state of prompts it has read, in the machine's memory, to read them faster if
/// they come again, and its own bound for that can be large: the one this repository is
/// measured with keeps up to 8 192 MiB **each**. The node counted the model and its context
/// and nothing of this. Measured on this machine (2026-12-02, twelve cells, the questions of
/// a teaching): one engine whose model lives on a card went from 0.6 to 2.8 GB of the
/// machine's memory in two minutes, and the machine from 6 GB free to 2; with the bound at
/// nothing every engine stayed where it was and the same questions ended with 5 GB free.
///
/// So the node says the bound, and it is nothing unless the operator grants some
/// (`--engine-cache-mib`), which is then taken from the memory the cell counts on. The
/// engine still keeps, in its context, the prompt it has just read: that is not this.
/// The name of the option is read in what the engine says of itself; an engine that does
/// not list it is told nothing and serves as before.
#[must_use]
pub fn cache_bound(help: &str, mib: u32) -> Vec<String> {
    if lists_option(help, "--cache-ram") {
        vec!["--cache-ram".to_owned(), mib.to_string()]
    } else {
        Vec::new()
    }
}

/// Everything an engine is told that depends on the names it knows its options by: where its
/// model is kept ([`not_kept_twice`]), how much it may keep of the prompts it has read
/// ([`cache_bound`]) and the one device its model lives on if the cell named one
/// ([`on_one_device`]). One function, so that what `up` starts an engine with is what is tested.
#[must_use]
pub fn told_by_its_own_names(
    placement: Placement,
    accelerator: Accelerator,
    help: &str,
    cache_mib: u32,
    device: Option<&str>,
) -> Vec<String> {
    let mut told = not_kept_twice(placement, accelerator, help);
    told.extend(cache_bound(help, cache_mib));
    told.extend(on_one_device(placement, accelerator, help, device));
    told
}

/// Whether `help` lists `option` among its options: on a line that begins with a dash, as a
/// word of its own. A mention in the description of another option is not a listing.
fn lists_option(help: &str, option: &str) -> bool {
    help.lines().any(|line| {
        line.trim_start().starts_with('-')
            && line
                .split(|c: char| c.is_whitespace() || c == ',')
                .any(|word| word == option)
    })
}

/// How long an engine is given to say what its options are.
const ENGINE_HELP_TIMEOUT: Duration = Duration::from_secs(10);

/// What the engine says of its own options (`--help`), or nothing if it cannot be asked.
///
/// Written to a file and not read from a pipe: the text is longer than a pipe holds, and an
/// engine nobody reads from would wait for ever. An engine that has not ended in
/// [`ENGINE_HELP_TIMEOUT`] —one that takes `--help` for something else and starts to serve—
/// is stopped, and one that is stopped or ends badly has said nothing: what it wrote may be
/// an error that names an option, not a list of the options it takes.
fn engine_help(binary: &Path) -> String {
    let said = std::env::temp_dir().join(format!("hecate-engine-help-{}.txt", std::process::id()));
    let Ok(output) = std::fs::File::create(&said) else {
        return String::new();
    };
    let Ok(errors) = output.try_clone() else {
        return String::new();
    };
    let text = Command::new(binary)
        .arg("--help")
        .stdin(Stdio::null())
        .stdout(output)
        .stderr(errors)
        .spawn()
        .map(|mut child| {
            let started = Instant::now();
            let ended_well = loop {
                match child.try_wait() {
                    Ok(Some(status)) => break status.success(),
                    Ok(None) if started.elapsed() <= ENGINE_HELP_TIMEOUT => {
                        std::thread::sleep(Duration::from_millis(50));
                    }
                    _ => {
                        let _ = child.kill();
                        let _ = child.wait();
                        break false;
                    }
                }
            };
            if !ended_well {
                return String::new();
            }
            std::fs::read(&said)
                .map(|bytes| String::from_utf8_lossy(&bytes).into_owned())
                .unwrap_or_default()
        })
        .unwrap_or_default();
    let _ = std::fs::remove_file(&said);
    text
}

/// What the engine is told to carry an adapter: what this cell, or the tissue, learnt.
///
/// The vision's point 13. An adapter is a small file of low-rank changes to the model's weights
/// (`scripts/federated-adapters.py` writes one from what the cells learnt, each from its own
/// data). The engine applies it over the model it loads; the model file is not touched.
#[must_use]
pub fn adapter_arguments(adapter: &Path) -> Vec<String> {
    vec!["--lora".to_owned(), adapter.display().to_string()]
}

/// The file a teaching leaves beside an adapter: the questions its facts were taught with,
/// as `--taught-questions` reads them. `<adapter>.taught.json`.
#[must_use]
pub fn taught_beside(adapter: &Path) -> PathBuf {
    let mut name = adapter.as_os_str().to_owned();
    name.push(".taught.json");
    PathBuf::from(name)
}

/// The questions a cell was taught with, found by the node itself when its operator named
/// none: the file its own cell learns from (`--learn`), or the file a teaching done on this
/// machine left beside the adapter the cell carries ([`taught_beside`]).
///
/// # Why it exists
///
/// A cell that was taught a fact says it to the question it was taught with and to no
/// other wording, and only its node can know which question that is. Told by a file its
/// operator had to pass by hand, a tissue started as the product is knew none: on an exam
/// the task that needs a taught fact and a sum stood at 0 of 36, at 7.6 generations a task,
/// where the same pool told its questions has 32 to 34 (reports 23.117, 23.143, 23.145;
/// decided two of three, the third's objection kept there).
///
/// Only from this machine. The questions are part of what the cell learnt from, and the
/// data never leaves its machine (the vision's point 13): nothing here reads a question
/// that came with an adapter from somewhere else, and the merge of adapters carries none.
/// `--taught-questions none` tells the node none, and a file its operator names is the
/// only one read.
#[must_use]
pub fn taught_by_itself(args: &[String], adapter: Option<&Path>) -> Option<PathBuf> {
    if crate::value(args, "--taught-questions").is_some() {
        return None;
    }
    // A cell that learns from a file is told the questions of that file and of no other: if
    // the file is no list of questions the node is told none, and not those beside an
    // adapter its operator did not name for this.
    if let Some(own) = crate::value(args, "--learn").map(PathBuf::from) {
        return own
            .to_str()
            .is_some_and(|path| crate::taught_questions(path).is_ok())
            .then_some(own);
    }
    let beside = taught_beside(adapter?);
    beside.is_file().then_some(beside)
}

/// The flags of `up` itself, with their values removed from what is passed on to `serve`.
const OWN_FLAGS_WITH_VALUE: [&str; 20] = [
    MODEL_LOAD_FLAG,
    ACCELERATOR_FLAG,
    DEVICE_FLAG,
    ENGINE_CACHE_FLAG,
    "--engine-watch",
    "--learn",
    "--learn-rounds",
    "--learn-passes",
    "--adapter",
    "--device",
    "--draft",
    "--engine-slots",
    "--cell",
    "--python",
    "--mmproj",
    "--model",
    "--models-dir",
    "--engine",
    "--memory-share",
    "--engine-port",
];

/// The arguments `serve` is started with: what `up` decided, then what the operator passed.
///
/// A flag the operator gave wins over the default `up` would add, so `--ingress 127.0.0.1:9000`
/// keeps a cell off the network and `--node-id` names it. The flags of `up` itself are dropped.
///
/// `lan` is the address of this machine on its network, when it has one. It is what the cell
/// tells its peers to call. `reads_images` says the engine was started with a projector: the
/// cell then declares that it reads images, so that the tissue sends it the questions that
/// carry one.
#[must_use]
pub fn serve_arguments(
    args: &[String],
    node_id: &str,
    model: &str,
    engine_port: u16,
    lan: Option<&str>,
    reads_images: bool,
) -> Vec<String> {
    serve_arguments_for(
        args,
        node_id,
        model,
        ("llama_cpp", &format!("http://127.0.0.1:{engine_port}")),
        lan,
        reads_images,
    )
}

/// As [`serve_arguments`], for any engine: `engine` is the kind `serve` knows it by and the
/// address it answers on.
#[must_use]
pub fn serve_arguments_for(
    args: &[String],
    node_id: &str,
    model: &str,
    engine: (&str, &str),
    lan: Option<&str>,
    reads_images: bool,
) -> Vec<String> {
    let mut passed: Vec<String> = Vec::new();
    let mut rest = args.iter();
    while let Some(arg) = rest.next() {
        if OWN_FLAGS_WITH_VALUE.contains(&arg.as_str()) {
            rest.next();
            continue;
        }
        passed.push(arg.clone());
    }
    let given = |flag: &str| passed.iter().any(|arg| arg == flag);
    let mut serve: Vec<String> = Vec::new();
    let mut default = |flag: &str, value: &str| {
        if !given(flag) {
            serve.push(flag.to_owned());
            serve.push(value.to_owned());
        }
    };
    default("--node-id", node_id);
    // The door of the tissue is opened on every interface: a cell is started to be part of a
    // tissue. `--token` is what keeps that from meaning "open to anyone", and `serve` warns when
    // there is none.
    default("--ingress", "0.0.0.0:8080");
    // The worker plane (the tensor pipeline of earlier phases) stays on loopback. Cells talk to
    // each other through the ingress; opening a second port on the network that the tissue does
    // not use would be exposure with nothing bought.
    default("--listen", "127.0.0.1:17010");
    // Asked for `hecate`, a cell started with `up` answers as a tissue, and cells that disagree
    // look again: measured on 200 unseen tasks, that answered 165 where choosing by record
    // answered 149 (report §21.2), for 38 % more generations.
    default("--tissue", "reconcile");
    // The cell answers in the language it is asked in. `serve` alone keeps the instruction
    // the measurements were made with, which is in Spanish: a cell started for use answered
    // an English question in Spanish, seen the first time the guide was run as written.
    if !given("--sin-instruccion") {
        default("--instruccion-sistema", CELL_INSTRUCTION);
    }
    // What the peers are told to call. `serve` derives it from `--listen`, which is loopback
    // here, so the address of the machine on its network is given explicitly.
    if let Some(lan) = lan {
        default("--gossip-host", lan);
    }
    if reads_images {
        default("--modality", mesh_router::tissue::VISION);
    }
    // What the cell learns of the tissue's cells is kept in the user's directory, by cell.
    if let Some(home) = std::env::var_os("USERPROFILE").or_else(|| std::env::var_os("HOME")) {
        let memory = PathBuf::from(home).join(".hecate").join(format!(
            "{}-competence.json",
            passed_node_id(&passed, node_id)
        ));
        default("--tissue-memory", &memory.display().to_string());
    }
    serve.push("--model".to_owned());
    serve.push(model.to_owned());
    serve.push("--backend".to_owned());
    serve.push(engine.0.to_owned());
    serve.push("--backend-endpoint".to_owned());
    serve.push(engine.1.to_owned());
    // A cell announces itself to the cells it knows and accepts their announcements: given the
    // address of one cell of a tissue, it becomes known to that cell, and through it to the rest.
    for flag in ["--gossip-ingest", "--gossip-emit", "--no-guard"] {
        if !given(flag) {
            serve.push(flag.to_owned());
        }
    }
    serve.extend(passed);
    serve
}

/// The name of the cell `serve` will run under: the operator's `--node-id`, or the default.
fn passed_node_id(passed: &[String], default: &str) -> String {
    let named = passed
        .iter()
        .position(|arg| arg == "--node-id")
        .and_then(|at| passed.get(at + 1))
        .map_or(default, String::as_str);
    named
        .chars()
        .map(|c| {
            if c.is_ascii_alphanumeric() || c == '-' {
                c
            } else {
                '_'
            }
        })
        .collect()
}

/// The model at `path`, as `up` sees a file the operator named. `None` if it cannot be read.
#[must_use]
pub fn model_at(path: &Path) -> Option<ModelFile> {
    let bytes = std::fs::metadata(path).ok()?.len();
    #[allow(clippy::cast_precision_loss)]
    let gib = bytes as f64 / mesh_profiler::detect::BYTES_PER_GIB;
    Some(ModelFile {
        path: path.to_path_buf(),
        name: model_name(path),
        gib,
        shape: crate::gguf::shape_of(path),
        projector: projector_beside(path).map(Projector::at),
    })
}

/// The GGUF files of a directory, sorted by name.
pub fn models_in(directory: &Path) -> Vec<ModelFile> {
    let Ok(entries) = std::fs::read_dir(directory) else {
        return Vec::new();
    };
    let mut models: Vec<ModelFile> = entries
        .filter_map(Result::ok)
        .map(|entry| entry.path())
        .filter(|path| {
            path.extension()
                .is_some_and(|extension| extension.eq_ignore_ascii_case("gguf"))
        })
        // A projector is the other half of a vision model, not a model a cell can serve.
        .filter(|path| !is_projector(path))
        .filter_map(|path| {
            let bytes = std::fs::metadata(&path).ok()?.len();
            #[allow(clippy::cast_precision_loss)]
            let gib = bytes as f64 / mesh_profiler::detect::BYTES_PER_GIB;
            Some(ModelFile {
                name: model_name(&path),
                shape: crate::gguf::shape_of(&path),
                projector: projector_beside(&path).map(Projector::at),
                path,
                gib,
            })
        })
        .collect();
    models.sort_by(|a, b| a.name.cmp(&b.name));
    models
}

/// The option that says what the accelerator is, for a machine the node reads wrongly.
pub const ACCELERATOR_FLAG: &str = "--accelerator";

/// The option that names the one device, of those the engine lists, a cell's model lives on.
pub const DEVICE_FLAG: &str = "--accelerator-device";

/// One device as the engine lists it: its name there, what it holds and what it says is free.
#[derive(Debug, Clone, PartialEq)]
pub struct Device {
    /// The name the engine knows it by, and is told it by.
    pub name: String,
    /// Its whole memory, in GiB.
    pub total_gib: f64,
    /// What the engine says is free on it, in GiB.
    pub free_gib: f64,
}

/// What a cell of this machine was given on an accelerator, and on which device if it said.
#[derive(Debug, Clone, PartialEq)]
pub struct Grant {
    /// The device the cell named, or `None`: a cell that named none, whose engine may have
    /// put its model on any of them or over several.
    pub device: Option<String>,
    /// How much, in GiB.
    pub gib: f64,
}

/// All of `grants` together, wherever they went.
fn all_of(grants: &[Grant]) -> f64 {
    grants.iter().map(|grant| grant.gib).sum()
}

/// The devices of the engine's own list (`--list-devices`): a line `Available devices:` and
/// one line a device, `  NAME: description (TOTAL MiB, FREE MiB free)`. `None` when it is not
/// such a list.
#[must_use]
pub fn devices_said(listing: &str) -> Option<Vec<Device>> {
    let (_, devices) = listing.split_once("Available devices:")?;
    let mut found = Vec::new();
    for line in devices.lines() {
        let Some((name, rest)) = line.trim().split_once(':') else {
            continue;
        };
        let Some((before, free)) = rest.rsplit_once(',') else {
            continue;
        };
        let Some(free) = free
            .trim()
            .strip_suffix("MiB free)")
            .and_then(|mib| mib.trim().parse::<f64>().ok())
        else {
            continue;
        };
        let total = before
            .rsplit_once('(')
            .and_then(|(_, total)| total.trim().strip_suffix("MiB"))
            .and_then(|mib| mib.trim().parse::<f64>().ok())
            .unwrap_or(free);
        found.push(Device {
            name: name.to_owned(),
            total_gib: total / 1024.0,
            free_gib: free / 1024.0,
        });
    }
    Some(found)
}

/// What a cell that names its device may count on there, before the headroom its model leaves.
///
/// # Why it exists
///
/// An engine that is told no device spreads a model over all it sees. Measured on a machine
/// with two cards (2026-12-02; one engine, one model of 3 B parameters, the same 200 tokens):
/// 108 tokens a second spread over both, 157 on the larger card alone, 64 on the smaller
/// alone, and 0.26 GiB more of the cards' memory spread than on one. And the node, which
/// counted what its cells were given on "the accelerator", could not say where a cell was.
///
/// So a cell can be told one device (`--accelerator-device`), by the name the engine itself
/// lists it under, and then no more is free for it than that device holds less what this
/// machine's cells were given **on it**. A cell that named no device may be anywhere: what it
/// was given is taken from every device, the side to be wrong on. What cells were given on
/// another device they named is not taken from this one.
///
/// Which device is faster the node does not know and does not guess: the operator says where
/// a cell lives. A cell that names no device is placed and counted as it always was, unless
/// cells that named one are running ([`accelerator_left_among`]).
///
/// # What is taken to be free
///
/// The engine's figure of what is free may or may not hold what the cells were given (see
/// [`accelerator_left`]). Where that figure and what was given are together more than the
/// device holds, the engine evidently does not see it: what was given is taken from its
/// figure, which still holds what other programs use of the device. Otherwise its figure is
/// taken as it is. That last case is still too much when the engine does not see what was
/// given **and** other programs use more of the device than the cells were given: by no
/// more than what was given, and the headroom of the device is what there is against it.
///
/// # Errors
///
/// When the engine lists no device of that name: the sentence says the names it does list.
/// When the device shares the machine's memory (`Metal`, `MTL`): nothing of its own to count.
pub fn left_on(listing: &str, name: &str, grants: &[Grant]) -> Result<Accelerator, String> {
    let devices = devices_said(listing)
        .ok_or_else(|| format!("{DEVICE_FLAG} {name}: the engine did not list its devices"))?;
    let device = devices
        .iter()
        .find(|device| device.name == name)
        .ok_or_else(|| {
            format!(
                "{DEVICE_FLAG} {name}: the engine lists no device of that name; it lists: {}",
                if devices.is_empty() {
                    "none".to_owned()
                } else {
                    devices
                        .iter()
                        .map(|device| device.name.as_str())
                        .collect::<Vec<_>>()
                        .join(", ")
                }
            )
        })?;
    if shares_the_memory(&device.name) {
        return Err(format!(
            "{DEVICE_FLAG} {name}: this device shares the machine's memory, a cell is not \
             counted on it; start the cell without {DEVICE_FLAG}"
        ));
    }
    let given_here: f64 = grants
        .iter()
        .filter(|grant| grant.device.as_deref().is_none_or(|on| on == name))
        .map(|grant| grant.gib)
        .sum();
    let left = if device.free_gib + given_here > device.total_gib {
        device.free_gib - given_here
    } else {
        device.free_gib
    };
    Ok(Accelerator::Dedicated(left.max(0.0)))
}

/// Whether a device of this name shares the machine's memory, as the engine names such.
fn shares_the_memory(name: &str) -> bool {
    name.starts_with("Metal") || name.starts_with("MTL")
}

/// [`accelerator_left`] for a cell that names no device, given what the cells of this machine
/// were given and where.
///
/// While no cell has named a device it is [`accelerator_left`] of all that was given, as it
/// always was. Once one has, a cell that names none is the odd one: its engine will spread
/// its model over every device, by the engine's own figures, and one of them may be the
/// device a named cell has filled. So such a cell counts on no more than is left on the
/// device with **least** left ([`left_on`]): it goes to the processor sooner than it might
/// have had to, the side to be wrong on. An operator who names the device of one cell names
/// it for the others.
///
/// A cell served by an engine that can be told a device no longer gets here in that case:
/// the node gives it the device with most left ([`device_with_most_left`]) and it is
/// counted there. This count is what is left for the rest: an engine that cannot be told
/// a device, and what `check` says is left after the cells of a file.
#[must_use]
pub fn accelerator_left_among(listing: &str, grants: &[Grant]) -> Option<Accelerator> {
    let whole = accelerator_left(listing, all_of(grants))?;
    let Accelerator::Dedicated(left) = whole else {
        return Some(whole);
    };
    if grants.iter().all(|grant| grant.device.is_none()) {
        return Some(whole);
    }
    let least = devices_said(listing)?
        .iter()
        .filter_map(|device| match left_on(listing, &device.name, grants) {
            Ok(Accelerator::Dedicated(left)) => Some(left),
            _ => None,
        })
        .fold(f64::INFINITY, f64::min);
    Some(Accelerator::Dedicated(left.min(least)))
}

/// The device a cell that names none is put on, when some cell of this machine is known to
/// be on one: the device with most left ([`left_on`]), the first listed among equals.
/// `None` while no cell is on a known device, and where no device has memory of its own.
///
/// # Why it exists
///
/// A cell that names no device counted on the device with least left once another cell had
/// named one ([`accelerator_left_among`]): written for an operator who names devices, and
/// then names them for every cell. Since a model served by the handlers says which card it
/// is on ([`cards_record`]), a device is known with nobody having named any: beside one
/// such model two cells that write were sent to the processor with 4.6 GiB unused on the
/// other card, and the machine's memory fell to half a gigabyte over its floor (report
/// 23.133). So in that case the node places the cell: on the device with most room, said
/// to the engine by the engine's own option and counted there, as if the operator had
/// named it. If its model does not fit there it fits on no device, and goes to the
/// processor as before. It is a count of room and not a guess of which device is faster;
/// with no cell on a known device nothing changes, and the engine spreads the model.
#[must_use]
pub fn device_with_most_left(listing: &str, grants: &[Grant]) -> Option<String> {
    if grants.iter().all(|grant| grant.device.is_none()) {
        return None;
    }
    let mut most: Option<(String, f64)> = None;
    for device in devices_said(listing)? {
        let Ok(Accelerator::Dedicated(left)) = left_on(listing, &device.name, grants) else {
            continue;
        };
        if most.as_ref().is_none_or(|(_, best)| left > *best) {
            most = Some((device.name, left));
        }
    }
    most.map(|(name, _)| name)
}

/// The arguments of a cell with the device the node chose for it ([`device_with_most_left`])
/// said as the operator would have said it ([`DEVICE_FLAG`]), once `given` is counted beside
/// what the running cells of this machine were given; the arguments as they came when the
/// cell names its device, when the operator said what the accelerator is, on a machine
/// whose accelerator shares its memory, and with an engine that cannot be told a device.
#[must_use]
pub fn with_the_device_chosen(args: &[String], given: &[Grant]) -> Vec<String> {
    let mut chosen = args.to_vec();
    if crate::value(args, DEVICE_FLAG).is_some()
        || !matches!(crate::value(args, ACCELERATOR_FLAG), None | Some("auto"))
        || Path::new("/etc/nv_tegra_release").exists()
    {
        return chosen;
    }
    let engine = engine_binary(args);
    if !lists_option(&engine_help(&engine), "--device") {
        return chosen;
    }
    let device = devices_of(&engine).and_then(|listing| {
        let mut grants = given_to_the_other_cells(Some(&listing));
        grants.extend_from_slice(given);
        device_with_most_left(&listing, &grants)
    });
    if let Some(device) = device {
        chosen.push(DEVICE_FLAG.to_owned());
        chosen.push(device);
    }
    chosen
}

/// What the engine is told so that a cell's model lives on the one device the cell named:
/// only for a model that goes to an accelerator with memory of its own, and only by an
/// option the engine itself lists. Its draft and its projector follow where the engine says
/// they follow the model.
#[must_use]
pub fn on_one_device(
    placement: Placement,
    accelerator: Accelerator,
    help: &str,
    device: Option<&str>,
) -> Vec<String> {
    match device {
        Some(name)
            if placement == Placement::Gpu
                && matches!(accelerator, Accelerator::Dedicated(_))
                && lists_option(help, "--device") =>
        {
            vec!["--device".to_owned(), name.to_owned()]
        }
        _ => Vec::new(),
    }
}

/// What a cell that names its device finds there, once `given` is counted beside what the
/// running cells of this machine were given.
fn on_the_device_named(
    args: &[String],
    name: &str,
    given: &[Grant],
) -> Result<Accelerator, String> {
    if !matches!(crate::value(args, ACCELERATOR_FLAG), None | Some("auto")) {
        return Err(format!(
            "{DEVICE_FLAG} names a device with memory of its own: it cannot be said with \
             {ACCELERATOR_FLAG} shared or none"
        ));
    }
    if Path::new("/etc/nv_tegra_release").exists() {
        return Err(format!(
            "{DEVICE_FLAG} {name}: this machine's accelerator shares the system memory, there \
             is no device to name"
        ));
    }
    let engine = engine_binary(args);
    if !lists_option(&engine_help(&engine), "--device") {
        return Err(format!(
            "{DEVICE_FLAG} {name}: this engine lists no option to be told a device, so the \
             cell cannot be kept on one; start it without {DEVICE_FLAG}"
        ));
    }
    let listing = devices_of(&engine)
        .ok_or_else(|| format!("{DEVICE_FLAG} {name}: the engine did not list its devices"))?;
    let mut grants = given_to_the_other_cells(Some(&listing));
    grants.extend_from_slice(given);
    left_on(&listing, name, &grants)
}

/// The accelerator of this machine: what the operator said with [`ACCELERATOR_FLAG`], else what
/// the machine says; and for a cell that names its device ([`DEVICE_FLAG`]), what is left on
/// that one.
///
/// # Errors
///
/// A value of the option that is none of `auto`, `shared`, `none`; a device the engine does
/// not list, or an engine that cannot be told one.
pub fn accelerator_for(args: &[String]) -> Result<Accelerator, String> {
    if let Some(name) = crate::value(args, DEVICE_FLAG) {
        return on_the_device_named(args, name, &[]);
    }
    match crate::value(args, ACCELERATOR_FLAG) {
        None | Some("auto") => Ok(accelerator_with(&engine_binary(args))),
        Some("shared") => Ok(Accelerator::Shared),
        Some("none") => Ok(Accelerator::None),
        Some(other) => Err(format!(
            "{ACCELERATOR_FLAG} has to be auto, shared (a GPU that shares the system memory, as \
             on a Jetson) or none (the model runs on the processor), not {other:?}"
        )),
    }
}

/// What the accelerator is, given what the machine said.
///
/// A board that says it is a Jetson shares its memory **whatever** `nvidia-smi` answers there:
/// some of its system images carry an `nvidia-smi` that prints a number, and a number read as a
/// card's own free memory would have the model placed by a figure that is not one.
#[must_use]
pub fn accelerator_from(is_a_jetson: bool, free_mib_of_a_card: Option<f64>) -> Accelerator {
    if is_a_jetson {
        return Accelerator::Shared;
    }
    free_mib_of_a_card.map_or(Accelerator::None, |mib| {
        Accelerator::Dedicated(mib / 1024.0)
    })
}

/// The accelerator of this machine, asked of the machine.
///
/// A Jetson says what it is in `/etc/nv_tegra_release`; its GPU shares the system memory. A
/// discrete NVIDIA card answers `nvidia-smi` with the memory that is free now. Anything else is
/// "none": the engine runs on the processor.
pub fn accelerator() -> Accelerator {
    if Path::new("/etc/nv_tegra_release").exists() {
        return accelerator_from(true, None);
    }
    let free = Command::new("nvidia-smi")
        .args(["--query-gpu=memory.free", "--format=csv,noheader,nounits"])
        .output()
        .ok()
        .filter(|output| output.status.success())
        .and_then(|output| {
            String::from_utf8_lossy(&output.stdout)
                .lines()
                .filter_map(|line| line.trim().parse::<f64>().ok())
                .fold(None, |best: Option<f64>, mib| {
                    Some(best.map_or(mib, |current| current.max(mib)))
                })
        });
    accelerator_from(false, free)
}

/// How long the engine has to say which devices it can use.
pub const DEVICES_TIMEOUT: Duration = Duration::from_secs(20);

/// What the engine's own list of devices says the accelerator is.
///
/// `listing` is what the engine prints for `--list-devices`: a line `Available devices:` and
/// one line a device, `  NAME: description (TOTAL MiB, FREE MiB free)`. `None` when it is not
/// such a list: the engine did not answer, or is too old to know the option.
///
/// A list with no device is an engine built for the processor alone: the accelerator is
/// "none" whatever card the machine has, because this engine cannot use it. A device called
/// `Metal` or `MTL` shares the system memory. Anything else has memory of its own: the most
/// that is free on any one device.
#[cfg(test)]
#[must_use]
pub fn accelerator_said(listing: &str) -> Option<Accelerator> {
    accelerator_left(listing, 0.0)
}

/// [`accelerator_said`], less what the cells of this machine were already given there.
///
/// # Why the node keeps its own count
///
/// The engine's figure of what is free is the engine's view from a process that has just
/// started, and it does not have to hold what other processes took: measured on a Windows
/// machine with one card, it said 4.9 GiB free before a first cell loaded 2.7 GiB there and
/// 4.9 GiB after, where the maker's own tool said 5.7 and 3.3. Six cells started one after
/// another were all put on a card that holds two of them. So a device is taken to have free
/// no more than what the engine says **and** no more than its whole memory less `given_gib`,
/// what this machine's running cells were given on it.
///
/// With several devices the count does not say which one a cell went to, and an engine may
/// spread a model over them: a cell is taken to have no more than the most that is free on
/// one device **and** no more than what is free on all of them together less `given_gib`.
/// Left as the engine said it, six cells were foreseen on two cards whatever the cards held;
/// counted against what the cards hold and not against what was free on them, seven models
/// filled two cards to the last 0.4 GiB of 21.8, engines stopped answering for two minutes
/// at a time and the driver of one card logged a fault twice (report, 23.74). Where an
/// engine does see what the other cells took, this takes it away twice and a cell goes to
/// the processor sooner than it had to: that is the side to be wrong on.
///
/// And each device keeps its headroom ([`ACCELERATOR_HEADROOM_GIB`]). One headroom was kept
/// for all of them together: twelve cells on two cards left the larger at 16.0 of 16.3 GiB
/// and the smaller at 5.2 of 6.1, a gigabyte between the two (report, 23.77). The headroom of
/// the device a cell goes to is taken by whoever asks ([`leaving_headroom`]); here the other
/// devices' is taken from what is free on all of them.
#[must_use]
pub fn accelerator_left(listing: &str, given_gib: f64) -> Option<Accelerator> {
    let devices = devices_said(listing)?;
    if devices.iter().any(|device| shares_the_memory(&device.name)) {
        return Some(Accelerator::Shared);
    }
    let found: Vec<(f64, f64)> = devices
        .iter()
        .map(|device| (device.total_gib, device.free_gib))
        .collect();
    Some(match found.as_slice() {
        [] => Accelerator::None,
        [(total, free)] => Accelerator::Dedicated(free.min(total - given_gib).max(0.0)),
        several => {
            let most_free = several.iter().map(|(_, free)| *free).fold(0.0, f64::max);
            let free: f64 = several.iter().map(|(_, free)| *free).sum();
            #[allow(clippy::cast_precision_loss)]
            let kept_on_the_others = ACCELERATOR_HEADROOM_GIB * (several.len() - 1) as f64;
            Accelerator::Dedicated(
                most_free
                    .min(free - given_gib - kept_on_the_others)
                    .max(0.0),
            )
        }
    })
}

/// The variable that tells a sidecar where to write what its model took on an accelerator,
/// in GiB: the record of the cell it serves ([`given_record`]).
pub const GIVEN_RECORD: &str = "HECATE_GIVEN_RECORD";

/// Where a cell writes what it was given on the accelerator, by the process that serves it.
fn given_record(pid: u32) -> PathBuf {
    std::env::temp_dir().join(format!("hecate-accelerator-{pid}.gib"))
}

/// The variable that tells a sidecar what the other running cells of this machine had been
/// given on its accelerators when it was started, in GiB.
///
/// The sidecar puts its model on the card with the most memory free as its runtime sees it,
/// and that figure does not hold what a cell was promised and has not taken yet: an engine
/// that is still reading its model. With this the sidecar takes the cards to have, for it,
/// no more than what they hold less what was given less the headroom, and stays on the
/// processor when that is nothing. It is what the cards **hold** and not what is free on
/// them, because the runtime's figure of what is free already has what the loaded cells
/// took: taken from that, a loaded cell would be counted twice.
pub const GIVEN_TO_OTHERS: &str = "HECATE_GIVEN_TO_OTHERS";

/// Where the cell that is being placed on this machine holds its turn.
fn placing_record() -> PathBuf {
    std::env::temp_dir().join("hecate-placing.lock")
}

/// What a cell that asks for its turn to be placed is told.
enum Turn {
    /// It is this cell's, until the value is dropped.
    Mine(Placing),
    /// Another cell of this machine is being placed.
    Another,
    /// The turn cannot be kept on this machine: nobody can be made to wait.
    Unknown,
}

/// The turn of one cell to be placed on this machine: from before it counts what is free to
/// when what it was given is written where the next cell reads it.
///
/// # Why one at a time
///
/// A cell counts what the others were given and then writes its own figure. Two cells
/// started at the same moment each counted without the other. For a cell served by an
/// engine that is a moment; for a cell whose model runs behind the sidecar it is the whole
/// load, because what such a model takes is not known until it is held: two of them, or
/// one and an engine, were placed on what the other was about to take. Put to three outside
/// models apart, three of three asked for the count to be made one cell at a time.
///
/// # How it is kept
///
/// A file of the machine, locked by the system for the cell whose turn it is. The system
/// gives the lock to one process and takes it back when that process ends, however it ends:
/// a cell that dies while it is being placed leaves no turn behind for anyone to judge. The
/// first form of this was a file that held a process number, made only if it was not there;
/// an outside model that read it found four ways two cells could both take a turn left by a
/// dead one, and none of them is possible when it is the system that keeps it.
///
/// What it does not hold: a node of a version before this one asks for no turn, and a folder
/// of temporary files on a disk shared over a network may not keep locks.
struct Placing {
    /// Open for as long as the turn lasts: closing it gives the turn back.
    _held: std::fs::File,
}

impl Placing {
    /// Asks once, without waiting.
    ///
    /// Nothing is ever written in the file: it is there to be locked. A folder of temporary
    /// files is often everyone's, and a file there may have been put by somebody else to
    /// point at another; a name written in it would have been written in that one.
    fn ask(record: &Path) -> Turn {
        let Ok(file) = std::fs::OpenOptions::new()
            .read(true)
            .append(true)
            .create(true)
            .open(record)
        else {
            return Turn::Unknown;
        };
        match file.try_lock() {
            Ok(()) => Turn::Mine(Self { _held: file }),
            Err(std::fs::TryLockError::WouldBlock) => Turn::Another,
            Err(std::fs::TryLockError::Error(_)) => Turn::Unknown,
        }
    }
}

/// Waits for this cell's turn to be placed ([`Placing`]).
///
/// For no longer than `limit`, the time this cell gives a model to load, or the time a model
/// is given when nothing is said, whichever is longer: the cell before may be loading a
/// model with all the time it was given.
///
/// # Errors
///
/// The cell before is still being placed after that, or the turn cannot be kept on this
/// machine. Either stops this cell with the reason. It went on without a turn at first, on
/// the ground that a cell that never starts is worse than a count that misses one; three
/// outside models that read it apart said, three of three, that a cell placed without its
/// turn is the very fault the turn is there to end, and that is what is done.
async fn turn_to_be_placed(limit: Duration) -> Result<Placing, String> {
    turn_within(&placing_record(), limit.max(HANDLER_LOAD_TIMEOUT)).await
}

/// [`turn_to_be_placed`], at `record` and for `limit` as it is given.
async fn turn_within(record: &Path, limit: Duration) -> Result<Placing, String> {
    let waiting = Instant::now();
    let mut said = false;
    loop {
        match Placing::ask(record) {
            Turn::Mine(placing) => return Ok(placing),
            Turn::Unknown => {
                return Err(format!(
                    "the turn of this cell to be placed cannot be kept at {}: the cells of a                      machine are placed one at a time, by a file there that the system locks.                      Start the cell with its folder of temporary files (TMP, TEMP or TMPDIR)                      on a disk of this machine that this user can write",
                    record.display()
                ));
            }
            Turn::Another => {}
        }
        if !said {
            said = true;
            info!("another cell of this machine is being placed: this one waits for its turn");
        }
        let left = limit.saturating_sub(waiting.elapsed());
        if left.is_zero() {
            return Err(format!(
                "another cell of this machine is still being placed after {} minutes, and                  this one is not placed beside it without knowing what that one takes: see                  what that cell is doing, or stop it, and start this one again",
                limit.as_secs() / 60
            ));
        }
        // Never past the limit: the last wait is what is left of it.
        tokio::time::sleep(Duration::from_secs(2).min(left)).await;
    }
}

/// Whether a process with this id is running and is this program.
///
/// A process id is reused by the system: a record left by a cell that was killed must not be
/// counted because something else now has its number.
fn is_a_running_cell(pid: u32) -> bool {
    let Some(image) = std::env::current_exe().ok().and_then(|path| {
        path.file_name()
            .and_then(|name| name.to_str())
            .map(str::to_owned)
    }) else {
        return false;
    };
    if cfg!(windows) {
        Command::new("tasklist")
            .args(["/FI", &format!("PID eq {pid}"), "/FO", "CSV", "/NH"])
            .stdin(Stdio::null())
            .output()
            .is_ok_and(|output| {
                String::from_utf8_lossy(&output.stdout)
                    .to_ascii_lowercase()
                    .contains(&image.to_ascii_lowercase())
            })
    } else {
        Command::new("kill")
            .args(["-0", &pid.to_string()])
            .stdin(Stdio::null())
            .stderr(Stdio::null())
            .status()
            .is_ok_and(|status| status.success())
    }
}

/// Where a cell says, beside its record, the device it named.
///
/// A file of its own: the record holds a figure and nothing else, as it always did, so a
/// node of a version before this one, and a sidecar, read and write it as they did. Had the
/// name been written after the figure, such a node would have read no figure at all and
/// counted the cell as given nothing.
fn device_record(record: &Path) -> PathBuf {
    record.with_extension("device")
}

/// Where a sidecar says, beside its record, which cards its model is on: one line a card,
/// the GiB it holds there, a tab, and the card as the sidecar's own runtime names it.
///
/// A file of its own, for the reason [`device_record`] is one. And not the name the engine
/// knows the card by: a sidecar's runtime and an engine each number the cards their own
/// way, so the sidecar writes what the card is called and the node finds it in the
/// engine's list ([`device_of_a_card`]).
fn cards_record(record: &Path) -> PathBuf {
    record.with_extension("cards")
}

/// The name the engine knows a card by, given what another runtime calls the card: the
/// device of the engine's own list whose description is those words, when there is exactly
/// one.
///
/// Two cards of one model are described alike and a name that is not in the list matches
/// nothing: either way there is no answer, and whoever asked counts the model as one whose
/// card nobody knows. A wrong card would be worse than none: the room taken from one card
/// would be given away on another.
#[must_use]
pub fn device_of_a_card(listing: &str, card: &str) -> Option<String> {
    let (_, devices) = listing.split_once("Available devices:")?;
    let card = card.trim();
    if card.is_empty() {
        return None;
    }
    let mut found = devices.lines().filter_map(|line| {
        let (name, rest) = line.trim().split_once(':')?;
        let (described, _) = rest.rsplit_once('(')?;
        (described.trim() == card).then(|| name.to_owned())
    });
    let only = found.next()?;
    found.next().is_none().then_some(only)
}

/// What a sidecar's cards say ([`cards_record`]), each matched to a device of the engine's
/// list. `None` unless every line is a positive figure and a card that is found: a model
/// half placed by guess is not placed.
fn cards_read(cards: &str, listing: &str) -> Option<Vec<Grant>> {
    let mut grants = Vec::new();
    for line in cards.lines().filter(|line| !line.trim().is_empty()) {
        let (gib, card) = line.split_once('\t')?;
        let gib = gib
            .trim()
            .parse::<f64>()
            .ok()
            .filter(|gib| gib.is_finite() && *gib > 0.0)?;
        grants.push(Grant {
            device: Some(device_of_a_card(listing, card)?),
            gib,
        });
    }
    (!grants.is_empty()).then_some(grants)
}

/// What one cell's record says, with what stands beside it: the device the cell named, or
/// else the cards its sidecar said, when the engine's list is at hand to find them in.
///
/// A cell that named its device is on it. A sidecar that said its cards, all of them found,
/// is counted card by card, by the figures of its cards. Anything else is what it always
/// was: the record's figure, on nobody knows which card.
fn grants_read(
    figure: &str,
    device: Option<&str>,
    cards: Option<&str>,
    listing: Option<&str>,
) -> Vec<Grant> {
    let Some(whole) = record_read(figure, device) else {
        return Vec::new();
    };
    if whole.device.is_none()
        && let Some(on_cards) = cards
            .zip(listing)
            .and_then(|(cards, listing)| cards_read(cards, listing))
    {
        return on_cards;
    }
    vec![whole]
}

/// What a record says: `figure` is the record's text, a number of GiB, and `device` the text
/// of the file beside it, if there is one. A record that is not a positive number says
/// nothing; a name that is empty is no name.
fn record_read(figure: &str, device: Option<&str>) -> Option<Grant> {
    let gib = figure
        .trim()
        .parse::<f64>()
        .ok()
        .filter(|gib| gib.is_finite() && *gib > 0.0)?;
    Some(Grant {
        device: device
            .map(str::trim)
            .filter(|name| !name.is_empty())
            .map(str::to_owned),
        gib,
    })
}

/// What the other running cells of this machine were given on the accelerator, each with the
/// device it named if it named one. A record whose cell is gone is taken away.
///
/// `listing` is the engine's own list of devices, when whoever asks has it: with it a model
/// served by a sidecar is counted on the cards the sidecar said ([`grants_read`]). Without
/// it, and for whoever only adds the figures up, such a model is on no card that is known.
fn given_to_the_other_cells(listing: Option<&str>) -> Vec<Grant> {
    let Ok(entries) = std::fs::read_dir(std::env::temp_dir()) else {
        return Vec::new();
    };
    let mut given = Vec::new();
    for entry in entries.filter_map(Result::ok) {
        let name = entry.file_name();
        let Some(pid) = name
            .to_str()
            .and_then(|name| name.strip_prefix("hecate-accelerator-"))
            .and_then(|rest| rest.strip_suffix(".gib"))
            .and_then(|pid| pid.parse::<u32>().ok())
        else {
            continue;
        };
        if pid == std::process::id() {
            continue;
        }
        let beside = device_record(&entry.path());
        let cards = cards_record(&entry.path());
        if !is_a_running_cell(pid) {
            let _ = std::fs::remove_file(entry.path());
            let _ = std::fs::remove_file(beside);
            let _ = std::fs::remove_file(cards);
            continue;
        }
        if let Ok(figure) = std::fs::read_to_string(entry.path()) {
            given.extend(grants_read(
                &figure,
                std::fs::read_to_string(beside).ok().as_deref(),
                std::fs::read_to_string(cards).ok().as_deref(),
                listing,
            ));
        }
    }
    given
}

/// What this cell was given on the accelerator, written for the cells started after it and
/// taken away when the cell ends in order.
struct Given(PathBuf);

impl Given {
    /// `device` is the one the cell named, if it named one: written beside the record
    /// ([`device_record`]) and before it, so that nobody reads the figure without the name.
    fn write(gib: f64, device: Option<&str>) -> Self {
        let record = given_record(std::process::id());
        let beside = device_record(&record);
        match device {
            Some(name) => {
                let _ = std::fs::write(&beside, name);
            }
            // A name left by a process that had this number before is not this cell's.
            None => {
                let _ = std::fs::remove_file(&beside);
            }
        }
        let _ = std::fs::write(&record, format!("{gib:.3}"));
        Self(record)
    }
}

impl Drop for Given {
    fn drop(&mut self) {
        let _ = std::fs::remove_file(&self.0);
        let _ = std::fs::remove_file(device_record(&self.0));
        let _ = std::fs::remove_file(cards_record(&self.0));
    }
}

/// What `engine --list-devices` prints, or `None` if it does not end well in
/// [`DEVICES_TIMEOUT`].
fn devices_of(engine: &Path) -> Option<String> {
    let mut child = Command::new(engine)
        .arg("--list-devices")
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::null())
        .spawn()
        .ok()?;
    let until = Instant::now() + DEVICES_TIMEOUT;
    loop {
        match child.try_wait() {
            Ok(Some(status)) if status.success() => break,
            Ok(None) if Instant::now() < until => std::thread::sleep(Duration::from_millis(50)),
            _ => {
                let _ = child.kill();
                let _ = child.wait();
                return None;
            }
        }
    }
    let mut said = String::new();
    std::io::Read::read_to_string(&mut child.stdout.take()?, &mut said).ok()?;
    Some(said)
}

/// The accelerator of this machine as the engine that will run on it can use it.
///
/// # Why the engine is asked
///
/// The node asked `nvidia-smi`, so the only accelerator it knew was one maker's card with one
/// maker's tool installed: on a machine with any other (Vulkan on an AMD or Intel card, Metal
/// on a Mac) it found none and ran every model on the processor. The engine knows what it was
/// built for and what it sees; it is asked, whatever it is, and the node knows no maker.
/// A Jetson is still told by its own file, because its memory is shared whatever is printed.
/// An engine that does not answer leaves what there was: `nvidia-smi`, or none.
pub fn accelerator_with(engine: &Path) -> Accelerator {
    if Path::new("/etc/nv_tegra_release").exists() {
        return accelerator_from(true, None);
    }
    devices_of(engine)
        .as_deref()
        .and_then(|listing| {
            accelerator_left_among(listing, &given_to_the_other_cells(Some(listing)))
        })
        .unwrap_or_else(accelerator)
}

/// The draft model a cell would decode speculatively with: one the operator names, none, or
/// the smallest model of the same series beside the cell's own, when it fits in what is left.
///
/// # Errors
///
/// A sentence for the operator when the file `--draft` names is not there.
pub fn draft_of(
    args: &[String],
    model: &ModelFile,
    slots: u32,
    placement: Placement,
    accelerator: Accelerator,
    free_ram_gib: f64,
    share: f64,
) -> Result<Option<PathBuf>, String> {
    match crate::value(args, "--draft") {
        Some("none") => Ok(None),
        Some(path) if path != "auto" => {
            if !Path::new(path).is_file() {
                return Err(format!("--draft {path}: no such file"));
            }
            Ok(Some(PathBuf::from(path)))
        }
        _ => {
            let siblings = model.path.parent().map(models_in).unwrap_or_default();
            Ok(draft_for(model, &siblings)
                .filter(|candidate| {
                    // A draft is loaded alone: a projector that sits beside its file is not.
                    let alone = ModelFile {
                        projector: None,
                        ..candidate.clone()
                    };
                    let needed = required_gib_with(model, slots) + required_gib(&alone);
                    let room = match (placement, accelerator) {
                        (Placement::Gpu, Accelerator::Dedicated(free)) => free,
                        _ => free_ram_gib * share,
                    };
                    let fits = needed <= room;
                    if !fits {
                        info!(
                            draft = %candidate.name,
                            needs_gib = format!("{needed:.1}"),
                            room_gib = format!("{room:.1}"),
                            "a draft model exists and does not fit beside the cell's: no speculation"
                        );
                    }
                    fits
                })
                .map(|candidate| candidate.path))
        }
    }
}

/// What a cell is given on the accelerator or in memory: its model with its slots, and the
/// file of its draft when it has one.
#[must_use]
pub fn given_gib(model: &ModelFile, slots: u32, draft: Option<&Path>) -> f64 {
    #[allow(clippy::cast_precision_loss)]
    let draft_gib = draft
        .and_then(|path| std::fs::metadata(path).ok())
        .map_or(0.0, |file| {
            file.len() as f64 / mesh_profiler::detect::BYTES_PER_GIB
        });
    required_gib_with(model, slots) + draft_gib
}

/// [`accelerator_for`], as a cell would find it once the cells before it in a file of cells
/// had been given `given` on the accelerator: the same count `up` keeps, made beforehand.
///
/// # Errors
///
/// As [`accelerator_for`].
pub fn accelerator_once_given(args: &[String], given: &[Grant]) -> Result<Accelerator, String> {
    if let Some(name) = crate::value(args, DEVICE_FLAG) {
        return on_the_device_named(args, name, given);
    }
    let given_gib = all_of(given);
    let less = |accelerator: Accelerator| match accelerator {
        Accelerator::Dedicated(free) => Accelerator::Dedicated((free - given_gib).max(0.0)),
        other => other,
    };
    match crate::value(args, ACCELERATOR_FLAG) {
        None | Some("auto") => {
            if Path::new("/etc/nv_tegra_release").exists() {
                return Ok(Accelerator::Shared);
            }
            Ok(devices_of(&engine_binary(args))
                .as_deref()
                .and_then(|listing| {
                    let mut grants = given_to_the_other_cells(Some(listing));
                    grants.extend_from_slice(given);
                    accelerator_left_among(listing, &grants)
                })
                .unwrap_or_else(|| less(accelerator())))
        }
        _ => accelerator_for(args).map(less),
    }
}

/// Whether the doors `serve` will open can be opened now: `--ingress` and `--listen`, or
/// their defaults.
///
/// An address that is not one is left for `serve` to say, in its own words.
///
/// # Errors
///
/// A sentence for the operator naming the door that is taken and the option that moves it.
pub fn doors_can_be_opened(args: &[String]) -> Result<(), String> {
    for (flag, default) in [
        ("--ingress", "0.0.0.0:8080"),
        ("--listen", "127.0.0.1:17010"),
    ] {
        let raw = crate::value(args, flag).unwrap_or(default);
        let Ok(address) = raw.parse::<std::net::SocketAddr>() else {
            continue;
        };
        if let Err(error) = std::net::TcpListener::bind(address) {
            return Err(format!(
                "the door {address} cannot be opened ({error}): another cell or another program has it; pass {flag} <host:port> with a port that is free"
            ));
        }
    }
    Ok(())
}

/// The engine binary: `--engine`, the environment, or `llama-server` on the path.
pub fn engine_binary(args: &[String]) -> PathBuf {
    crate::value(args, "--engine")
        .map(PathBuf::from)
        .or_else(|| std::env::var_os(ENGINE_VARIABLE).map(PathBuf::from))
        .unwrap_or_else(|| PathBuf::from("llama-server"))
}

/// A name for this cell when the operator gives none: the name of the machine.
fn default_node_id() -> String {
    std::env::var("COMPUTERNAME")
        .or_else(|_| std::env::var("HOSTNAME"))
        .ok()
        .or_else(|| {
            std::fs::read_to_string("/etc/hostname")
                .ok()
                .map(|name| name.trim().to_owned())
        })
        .filter(|name| !name.is_empty())
        .map_or_else(|| "cell".to_owned(), |name| name.to_lowercase())
}

/// An engine this process started. Dropping it stops the engine and forgets its record.
struct Engine {
    child: Child,
    record: PathBuf,
    /// What the engine is started with besides its arguments: the variables of its
    /// environment. Empty for an engine that needs none.
    environment: Vec<(String, std::ffi::OsString)>,
    /// Whether what the engine writes when it fails is kept ([`engine_log`]).
    keeps_log: bool,
}

/// Where what an engine wrote before it stopped is kept: a file beside its record.
///
/// # Why it exists
///
/// Seen on 2026-11-23 with nine cells on one machine (report 23.13): the engine of the cell on
/// the neural processor stopped while the tissue was being taught, and nothing said why. Its
/// output went nowhere, so the reason went with it. The engines written in Python — the one
/// of the neural processor and the handlers sidecar — now write their errors to this file.
/// So does the engine of a text cell ([`fresh_engine_log`]).
fn engine_log(record: &Path) -> Stdio {
    std::fs::OpenOptions::new()
        .create(true)
        .append(true)
        .open(record.with_extension("log"))
        .map_or_else(|_| Stdio::null(), Stdio::from)
}

/// The same file, emptied, for the two outputs of an engine that is being started for the
/// first time by this process.
///
/// # Why the engine of a text cell keeps what it writes
///
/// It did not: it writes a line for every request, and its output went nowhere. On a machine
/// nobody has started it on — a board, an engine built that morning — an engine that does
/// not know an option, or has no memory for the model, says why in its first lines and then
/// exits, and the node could only say "run it by hand to see why". The file is emptied at
/// every start, so it holds one run; the lines of a request are short.
fn fresh_engine_log(record: &Path) -> (Stdio, Stdio) {
    let Ok(file) = std::fs::File::create(record.with_extension("log")) else {
        return (Stdio::null(), Stdio::null());
    };
    match file.try_clone() {
        Ok(other) => (Stdio::from(file), Stdio::from(other)),
        Err(_) => (Stdio::null(), Stdio::from(file)),
    }
}

/// The last lines an engine wrote, for the message that says it did not come up. Empty when
/// it wrote nothing or the file cannot be read.
fn last_of_the_engine_log(record: &Path, lines: usize) -> String {
    let Ok(bytes) = std::fs::read(record.with_extension("log")) else {
        return String::new();
    };
    last_lines(&String::from_utf8_lossy(&bytes), lines)
}

/// The last `lines` lines of a text that are not blank, each indented, after a heading; empty
/// for a text with none.
fn last_lines(text: &str, lines: usize) -> String {
    let kept: Vec<&str> = text
        .lines()
        .map(str::trim_end)
        .filter(|line| !line.trim().is_empty())
        .collect();
    if kept.is_empty() {
        return String::new();
    }
    let from = kept.len().saturating_sub(lines);
    format!(
        "\nthe last lines the engine wrote:\n    {}",
        kept[from..].join("\n    ")
    )
}

impl Engine {
    /// Starts the engine again with other arguments, on the same port: what a cell does when
    /// the tissue hands it a new adapter. The node keeps asking the same address; a question
    /// that arrives while the engine loads fails, and the tissue goes on with its other cells.
    fn restart(&mut self, binary: &Path, arguments: &[String]) -> std::io::Result<()> {
        // The whole tree, as when it is dropped: on Windows the Python of a virtual
        // environment is a launcher and the engine is its child.
        stop_with_what_it_started(&mut self.child);
        self.child = Command::new(binary)
            .args(arguments)
            .envs(self.environment.iter().map(|(name, value)| (name, value)))
            .stdin(Stdio::null())
            .stdout(Stdio::null())
            .stderr(if self.keeps_log {
                engine_log(&self.record)
            } else {
                Stdio::null()
            })
            .spawn()?;
        let _ = std::fs::write(&self.record, self.child.id().to_string());
        Ok(())
    }
}

/// How often the engine of a cell is looked at.
pub const ENGINE_LOOK_EVERY: Duration = Duration::from_secs(10);

/// Looks in a row without an answer after which the engine is started again.
pub const ENGINE_SILENT_LOOKS: u32 = 6;

/// How long a slot may be on the same task without getting further before the engine is
/// started again. Two minutes: reading a long prompt on a slow board takes tens of seconds
/// and shows no progress until it is done.
pub const ENGINE_STALLED_AFTER: Duration = Duration::from_secs(120);

/// Generations in a row the engine of this cell was asked for and did not answer in time.
///
/// Seen on 2026-11-24 with an engine written in Python (the cell on the neural processor): it
/// went on accepting connections and listing its model, and returned no generation for an
/// hour — 70 questions waited two minutes each. Such an engine has no slots to look at, so
/// the watch saw nothing. What the node itself sees is the surest sign there is: it asked
/// and nothing came. One process is one cell, so the count is the process's.
pub static ENGINE_UNANSWERED: std::sync::atomic::AtomicU32 = std::sync::atomic::AtomicU32::new(0);

/// Generations in a row without an answer after which the engine is started again.
pub const ENGINE_UNANSWERED_BEFORE_RESTART: u32 = 2;

/// Whether the engine is being started again: what is asked of it meanwhile fails because it
/// is not there, and that is not an engine that does not answer.
///
/// Seen on 2026-11-24, the first time a real engine was started again for this: the questions
/// cut by stopping it and the one refused while it loaded counted as two more, and it was
/// started a second time sixteen seconds after the first.
pub static ENGINE_STARTING: std::sync::atomic::AtomicBool =
    std::sync::atomic::AtomicBool::new(false);

/// Says the engine is being started again, or that it is no longer; either forgets the count.
pub fn note_the_engine_starting(starting: bool) {
    use std::sync::atomic::Ordering;
    ENGINE_STARTING.store(starting, Ordering::Relaxed);
    ENGINE_UNANSWERED.store(0, Ordering::Relaxed);
}

/// Notes how a generation asked of this cell's engine ended: `Some(true)` it answered,
/// `Some(false)` it did not answer in time, `None` anything else (an error of its own says
/// the engine is alive).
pub fn note_the_generation(answered_in_time: Option<bool>) {
    use std::sync::atomic::Ordering;
    match answered_in_time {
        Some(false) => {
            if !ENGINE_STARTING.load(Ordering::Relaxed) {
                ENGINE_UNANSWERED.fetch_add(1, Ordering::Relaxed);
            }
        }
        Some(true) | None => ENGINE_UNANSWERED.store(0, Ordering::Relaxed),
    }
}

/// Whether the engine has left enough generations unanswered to be started again.
#[must_use]
pub fn engine_is_deaf() -> bool {
    ENGINE_UNANSWERED.load(std::sync::atomic::Ordering::Relaxed) >= ENGINE_UNANSWERED_BEFORE_RESTART
}

/// What one look at an engine found.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum EngineLook {
    /// It did not answer in time.
    NoAnswer,
    /// It answered something this node does not read: the engine is not watched by its slots.
    Unreadable,
    /// For each slot that is working: the task it is on, and how far it has got with it.
    Working(Vec<(i64, i64)>),
}

/// Reads what an engine says of its slots (`GET /slots` of llama.cpp).
#[must_use]
pub fn engine_look_of(body: &str) -> EngineLook {
    let Ok(serde_json::Value::Array(slots)) = serde_json::from_str::<serde_json::Value>(body)
    else {
        return EngineLook::Unreadable;
    };
    let mut working = Vec::new();
    for slot in &slots {
        if slot["is_processing"] != serde_json::json!(true) {
            continue;
        }
        let Some(task) = slot["id_task"].as_i64() else {
            return EngineLook::Unreadable;
        };
        // How far: the tokens of the prompt it has read and the tokens it has written. The
        // engine has reported the second as an object and as a list of one object.
        let next = &slot["next_token"];
        let written = next["n_decoded"]
            .as_i64()
            .or_else(|| next[0]["n_decoded"].as_i64())
            .unwrap_or(0);
        let read = slot["n_prompt_tokens_processed"].as_i64().unwrap_or(0);
        working.push((task, read + written));
    }
    EngineLook::Working(working)
}

/// The watch kept on the engine of a cell.
///
/// # Why it exists
///
/// Seen on 2026-11-22 with nine cells on one machine (report §23.6): two engines stopped
/// generating at the same instant. Each still answered its health check, held one core busy
/// and returned nothing; every question to those cells waited two minutes and failed, for as
/// long as the node ran. Nothing noticed: a health check that answers says the model is
/// loaded, not that the engine generates. The watch looks at what the slots of the engine
/// are doing; an engine that stops answering that, or whose slot stays on one task without
/// getting any further, is started again.
#[derive(Debug, Default)]
pub struct EngineWatch {
    /// Looks in a row without an answer.
    silent: u32,
    /// What the working slots were doing at the last look.
    last: Vec<(i64, i64)>,
    /// Since when they have been doing exactly that.
    unchanged_since: Option<Instant>,
}

impl EngineWatch {
    /// Takes one look into account. `true`: the engine is to be started again.
    pub fn look(&mut self, seen: EngineLook, now: Instant) -> bool {
        match seen {
            EngineLook::NoAnswer => {
                self.silent += 1;
                self.silent >= ENGINE_SILENT_LOOKS
            }
            EngineLook::Unreadable => {
                *self = Self::default();
                false
            }
            EngineLook::Working(slots) => {
                self.silent = 0;
                if slots.is_empty() || slots != self.last {
                    // Idle, or getting somewhere.
                    self.last = slots;
                    self.unchanged_since = None;
                    return false;
                }
                let since = *self.unchanged_since.get_or_insert(now);
                now.duration_since(since) >= ENGINE_STALLED_AFTER
            }
        }
    }
}

/// One `GET` to the engine on this machine, without the async runtime: the watch runs on a
/// thread of its own. `None` when the engine does not answer in time.
fn engine_get(port: u16, path: &str, within: Duration) -> Option<(u16, String)> {
    use std::io::{Read, Write};
    let address = std::net::SocketAddr::from(([127, 0, 0, 1], port));
    let mut stream = std::net::TcpStream::connect_timeout(&address, within).ok()?;
    stream.set_read_timeout(Some(within)).ok()?;
    stream.set_write_timeout(Some(within)).ok()?;
    stream
        .write_all(
            format!("GET {path} HTTP/1.1\r\nHost: 127.0.0.1\r\nConnection: close\r\n\r\n")
                .as_bytes(),
        )
        .ok()?;
    let mut raw = Vec::new();
    stream.read_to_end(&mut raw).ok()?;
    let text = String::from_utf8_lossy(&raw);
    let (head, body) = text.split_once("\r\n\r\n")?;
    let status = head.split_whitespace().nth(1)?.parse().ok()?;
    Some((status, body.to_owned()))
}

/// Watches the engine of a cell for as long as the process lives, and starts it again when it
/// has exited or has stopped generating ([`EngineWatch`]).
fn watch_the_engine(
    engine: std::sync::Arc<std::sync::Mutex<Engine>>,
    binary: PathBuf,
    arguments: std::sync::Arc<std::sync::Mutex<Vec<String>>>,
    (port, ready): (u16, &'static str),
) {
    std::thread::spawn(move || {
        let mut watch = EngineWatch::default();
        loop {
            std::thread::sleep(ENGINE_LOOK_EVERY);
            let exited = engine
                .lock()
                .ok()
                .and_then(|mut engine| engine.child.try_wait().ok().flatten());
            let seen = match engine_get(port, "/slots", Duration::from_secs(5)) {
                None => EngineLook::NoAnswer,
                Some((200, body)) => engine_look_of(&body),
                // An engine started without the slots route: it is not watched by them.
                Some(_) => EngineLook::Unreadable,
            };
            // An engine whose slots can be read is judged by them: it is stalled when a slot
            // stops getting anywhere, and one that is slow and still writing is left alone. Two
            // outside reviewers said it of a board slower than the caller's limit: counted by
            // unanswered generations it would be started again and again while it worked.
            let read_by_its_slots = matches!(seen, EngineLook::Working(_));
            let stalled = watch.look(seen, Instant::now());
            // An engine that answers its door, shows no slots and returns no generation: the
            // node says so.
            let deaf = engine_is_deaf() && !read_by_its_slots;
            if exited.is_none() && !stalled && !deaf {
                continue;
            }
            // Which engine: its record carries the name of the cell. Seen on 2026-11-24, a
            // line that gave a port and nothing else, with nine cells on the machine.
            let record = engine
                .lock()
                .map(|engine| engine.record.display().to_string())
                .unwrap_or_default();
            warn!(
                port,
                exited = exited.is_some(),
                deaf,
                engine = %binary.display(),
                record = %record,
                "the engine stopped generating: it is started again"
            );
            let with = arguments
                .lock()
                .map(|arguments| arguments.clone())
                .unwrap_or_default();
            note_the_engine_starting(true);
            let again = engine
                .lock()
                .map_err(|_| std::io::Error::other("the engine is held by a thread that failed"))
                .and_then(|mut engine| engine.restart(&binary, &with));
            if let Err(error) = again {
                warn!(%error, "the engine could not be started again");
            }
            watch = EngineWatch::default();
            // Until it has loaded its model it answers nothing, and that is not a stall.
            let loading = Instant::now();
            while loading.elapsed() < ENGINE_START_TIMEOUT {
                std::thread::sleep(Duration::from_secs(1));
                if engine_get(port, ready, Duration::from_secs(2))
                    .is_some_and(|(status, _)| status == 200)
                {
                    info!(port, "the engine answers again");
                    break;
                }
            }
            // From here what it leaves unanswered is its own again.
            note_the_engine_starting(false);
        }
    });
}

/// The arguments of the process that learns beside a cell (`scripts/federated-cell.py`).
#[must_use]
pub fn learner_arguments(
    script: &Path,
    data: &Path,
    directory: &Path,
    door: &str,
    rounds: &str,
    passes: &str,
) -> Vec<String> {
    vec![
        script.display().to_string(),
        "--data".to_owned(),
        data.display().to_string(),
        "--dir".to_owned(),
        directory.display().to_string(),
        "--node".to_owned(),
        door.to_owned(),
        "--rounds".to_owned(),
        rounds.to_owned(),
        "--passes".to_owned(),
        passes.to_owned(),
    ]
}

/// How long a process that was asked to stop is given before it is stopped outright.
const ASKED_TO_STOP_FOR: Duration = Duration::from_secs(8);

/// Stops a process this one started, and what that process started in turn.
///
/// On Windows the whole tree is stopped by the system. Elsewhere there is no tree to name: the
/// process is asked to stop first (the signal a service manager sends), so that a cell stops
/// its own engine and a launcher its child, and is stopped outright only if it does not go.
/// Stopping it outright at once left the engines of `up --cells` running on Linux, each with
/// its model in memory (found by two outside reviewers; nothing here can run Linux to see it).
fn stop_with_what_it_started(child: &mut Child) {
    if cfg!(windows) {
        let _ = Command::new("taskkill")
            .args(["/T", "/F", "/PID", &child.id().to_string()])
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .status();
    } else {
        let asked = Command::new("kill")
            .args(["-TERM", &child.id().to_string()])
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .status()
            .is_ok_and(|status| status.success());
        let asked_at = Instant::now();
        while asked && asked_at.elapsed() < ASKED_TO_STOP_FOR {
            if matches!(child.try_wait(), Ok(Some(_))) {
                return;
            }
            std::thread::sleep(Duration::from_millis(100));
        }
    }
    let _ = child.kill();
    let _ = child.wait();
}

/// Ends when this process is asked to stop: Ctrl-C on any system, and on Unix also the signal
/// `kill` and a service manager send. A cell that only heard Ctrl-C was stopped outright by
/// anything else and left its engine behind.
pub async fn asked_to_stop() {
    #[cfg(unix)]
    {
        use tokio::signal::unix::{SignalKind, signal};
        if let Ok(mut asked) = signal(SignalKind::terminate()) {
            tokio::select! {
                _ = tokio::signal::ctrl_c() => {}
                _ = asked.recv() => {}
                () = TOLD_TO_STOP.notified() => {}
            }
            return;
        }
    }
    tokio::select! {
        _ = tokio::signal::ctrl_c() => {}
        () = TOLD_TO_STOP.notified() => {}
    }
}

/// Set when the node itself decides to stop: it was told to leave the tissue.
static TOLD_TO_STOP: tokio::sync::Notify = tokio::sync::Notify::const_new();

/// Ends [`asked_to_stop`] from inside the process, as a signal does from outside.
pub fn tell_to_stop() {
    TOLD_TO_STOP.notify_one();
}

/// When a file was last written, if it is there.
fn written_at(path: &Path) -> Option<std::time::SystemTime> {
    std::fs::metadata(path)
        .and_then(|data| data.modified())
        .ok()
}

impl Drop for Engine {
    fn drop(&mut self) {
        // The process this cell started may not be the engine itself. The Python of a virtual
        // environment on Windows is a launcher that starts the real interpreter as its child:
        // stopping the launcher alone left the sidecar running with its models in memory, seen
        // the first time a handler cell was stopped. The whole tree is stopped.
        stop_with_what_it_started(&mut self.child);
        let _ = std::fs::remove_file(&self.record);
    }
}

/// Where a cell records the engine it started, so that its next start can find it.
fn engine_record(node_id: &str) -> PathBuf {
    let safe: String = node_id
        .chars()
        .map(|c| {
            if c.is_ascii_alphanumeric() || c == '-' {
                c
            } else {
                '_'
            }
        })
        .collect();
    std::env::temp_dir().join(format!("hecate-engine-{safe}.pid"))
}

/// Reads a process id from an engine record. `None` if the file is not one.
fn recorded_pid(record: &Path) -> Option<u32> {
    std::fs::read_to_string(record)
        .ok()?
        .trim()
        .parse()
        .ok()
        .filter(|pid| *pid > 0)
}

/// Stops the engine a previous run of this cell left behind, if it is still there.
///
/// # Why it exists
///
/// A node that stops in order stops its engine. A node that is killed does not get to: measured,
/// a forced kill of `hecate-node up` left its `llama-server` running, holding the model in
/// memory, and the next `up` would have loaded a second copy beside it.
///
/// # Why it cannot stop the wrong process
///
/// A process id is reused by the system. The recorded one is only stopped if a process with that
/// id **and the name of the engine binary** exists: on Windows the two filters are given to
/// `taskkill` together, elsewhere the name is read from `/proc` first. Anything else and the
/// record is simply forgotten.
fn stop_leftover_engine(record: &Path, binary: &Path) {
    let Some(pid) = recorded_pid(record) else {
        return;
    };
    let Some(image) = binary.file_name().and_then(|name| name.to_str()) else {
        return;
    };
    let stopped = if cfg!(windows) {
        let image = if image.to_ascii_lowercase().ends_with(".exe") {
            image.to_owned()
        } else {
            format!("{image}.exe")
        };
        Command::new("taskkill")
            .args([
                // With its children: see `Engine::drop`.
                "/T",
                "/F",
                "/FI",
                &format!("PID eq {pid}"),
                "/FI",
                &format!("IMAGENAME eq {image}"),
            ])
            .output()
            .is_ok_and(|output| String::from_utf8_lossy(&output.stdout).contains(&pid.to_string()))
    } else {
        let is_the_engine = std::fs::read_to_string(format!("/proc/{pid}/comm"))
            .is_ok_and(|name| image.starts_with(name.trim()) && !name.trim().is_empty());
        is_the_engine
            && Command::new("kill")
                .arg(pid.to_string())
                .status()
                .is_ok_and(|status| status.success())
    };
    if stopped {
        warn!(
            pid,
            "an engine left by a previous run of this cell was stopped"
        );
    }
    let _ = std::fs::remove_file(record);
}

/// How long a cell behind the sidecar may take to load its model before `up` gives up,
/// unless the operator says ([`MODEL_LOAD_FLAG`]): a model that is not on the disk yet is
/// fetched first, and that is not seconds. It is a guard against a load that will never
/// end, not a figure of how long a model takes.
pub const HANDLER_LOAD_TIMEOUT: Duration = Duration::from_secs(1800);

/// The option that says how many minutes a cell behind the sidecar may take to load its model.
pub const MODEL_LOAD_FLAG: &str = "--model-load-minutes";

/// The limit of a model's load, from what the operator said.
///
/// # Errors
/// A sentence for the operator when the value is not a whole number of minutes, one or more.
pub fn model_load_limit(args: &[String]) -> Result<Duration, String> {
    match crate::value(args, MODEL_LOAD_FLAG) {
        None => Ok(HANDLER_LOAD_TIMEOUT),
        Some(raw) => match raw.trim().parse::<u64>() {
            Ok(minutes) if minutes >= 1 => Ok(Duration::from_secs(minutes.saturating_mul(60))),
            _ => Err(format!(
                "{MODEL_LOAD_FLAG} has to be a whole number of minutes, one or more, not {raw:?}"
            )),
        },
    }
}

/// What the sidecar says of the model of one type.
#[derive(Debug, PartialEq, Eq)]
pub enum HandlerModel {
    /// It holds it.
    Loaded,
    /// It is loading it, has not begun, or said nothing that can be read.
    Loading,
    /// It could not load it, and why.
    Refused(String),
}

/// Reads the sidecar's `/health` for the model of one type (`{"tipos": {"SAM": "cargado"}}`).
///
/// Only `cargado` is a model that is held. A body that cannot be read, or that does not
/// name the type, is a model still loading: the caller waits, up to its own limit, and never
/// takes a cell as ready on a reply it did not understand.
#[must_use]
pub fn handler_model_state(body: &str, tipo: &str) -> HandlerModel {
    let Ok(health) = serde_json::from_str::<serde_json::Value>(body) else {
        return HandlerModel::Loading;
    };
    match health["tipos"][tipo].as_str() {
        Some("cargado") => HandlerModel::Loaded,
        Some(state) => match state.strip_prefix("no_disponible") {
            Some(reason) => HandlerModel::Refused(reason.trim_start_matches(':').trim().to_owned()),
            None => HandlerModel::Loading,
        },
        None => HandlerModel::Loading,
    }
}

/// A kind of cell whose model does not write text, as `--cell` names it: the type the handlers
/// sidecar knows it by, the variable that names another model of the type, and the default model.
///
/// # Errors
/// A sentence for the operator when the kind is none of the three.
pub fn handler_cell(kind: &str) -> Result<(&'static str, &'static str, &'static str), String> {
    match kind.trim().to_ascii_lowercase().as_str() {
        "segmentation" => Ok(("SAM", "HECATE_HANDLER_SAM", "facebook/sam2.1-hiera-tiny")),
        "concept" => Ok((
            "LCM",
            "HECATE_HANDLER_LCM",
            "cointegrated/SONAR_200_text_encoder",
        )),
        "action" => Ok(("LAM", "HECATE_HANDLER_LAM", "openvla/openvla-7b")),
        other => Err(format!(
            "--cell {other}: the kinds are segmentation, concept and action (a text or a vision \
             cell needs no --cell: it is a .gguf model)"
        )),
    }
}

/// The name a handler cell serves its model under: the last part of the model's identifier, in
/// lower case. `facebook/sam2.1-hiera-tiny` is `sam2.1-hiera-tiny`.
#[must_use]
pub fn handler_model_name(identifier: &str) -> String {
    identifier
        .trim()
        .trim_end_matches('/')
        .rsplit('/')
        .next()
        .unwrap_or(identifier)
        .to_lowercase()
        .replace('_', "-")
}

/// The first directory of `candidates` that holds the data plane (`python/hecate/handlers`).
fn tree_with_the_handlers(candidates: &[PathBuf]) -> Option<PathBuf> {
    candidates
        .iter()
        .find(|root| {
            root.join("python")
                .join("hecate")
                .join("handlers")
                .join("sidecar.py")
                .is_file()
        })
        .cloned()
}

/// Where the data plane is, looked for at run time: `HECATE_TREE`, then beside the binary and
/// above it, then the working directory, then where the binary was compiled.
fn data_plane_root() -> Option<PathBuf> {
    let mut candidates: Vec<PathBuf> = Vec::new();
    if let Some(named) = std::env::var_os("HECATE_TREE") {
        candidates.push(PathBuf::from(named));
    }
    if let Ok(executable) = std::env::current_exe() {
        candidates.extend(executable.ancestors().skip(1).take(5).map(PathBuf::from));
    }
    if let Ok(working) = std::env::current_dir() {
        candidates.push(working);
    }
    candidates.push(PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../.."));
    tree_with_the_handlers(&candidates)
}

/// The Python that runs the sidecar: `--python`, `HECATE_PYTHON`, the environment of the tree,
/// or the one on the path.
fn python_for(args: &[String], root: &Path) -> PathBuf {
    if let Some(named) = crate::value(args, "--python") {
        return PathBuf::from(named);
    }
    if let Some(named) = std::env::var_os("HECATE_PYTHON") {
        return PathBuf::from(named);
    }
    let own = if cfg!(windows) {
        root.join(".venv").join("Scripts").join("python.exe")
    } else {
        root.join(".venv").join("bin").join("python")
    };
    if own.is_file() {
        own
    } else {
        PathBuf::from("python")
    }
}

/// `hecate-node up --cell <kind>`: this machine becomes a cell whose model answers a mask, a
/// vector or an action.
///
/// # Why it exists
///
/// One command started a text or a vision cell. A segmentation or a concept cell took three by
/// hand —the sidecar with its `PYTHONPATH`, then a node told the sidecar's address and type—, so
/// "any kind of cell joins the tissue the same way" was true of two kinds out of five.
async fn up_handler_cell(args: &[String], kind: &str) -> crate::CliResult {
    let (tipo, variable, default_model) = handler_cell(kind)?;
    // `--model` names another model of the kind for this cell alone: with it a machine serves
    // two cells of a kind, each its own model, where the variable of the environment gave
    // every cell of the kind the same one.
    let identifier = crate::value(args, "--model")
        .map(str::to_owned)
        .or_else(|| std::env::var(variable).ok())
        .filter(|named| !named.trim().is_empty())
        .unwrap_or_else(|| default_model.to_owned());
    let root = data_plane_root().ok_or(
        "the data plane (python/hecate/handlers) was not found beside the binary: set \
         HECATE_TREE to the directory of the repository",
    )?;
    let python = python_for(args, &root);
    let port = match crate::value(args, "--engine-port") {
        Some(raw) => raw
            .parse::<u16>()
            .map_err(|_| format!("--engine-port has to be a port, not {raw:?}"))?,
        None => free_port()?,
    };
    // Read before anything is started: a limit that cannot be read stops the cell here.
    let load_limit = model_load_limit(args)?;
    let node_id = crate::value(args, "--node-id").map_or_else(default_node_id, str::to_owned);
    let record = engine_record(&node_id);
    stop_leftover_engine(&record, &python);
    info!(
        kind,
        model = %identifier,
        python = %python.display(),
        "the model this cell serves, behind the handlers sidecar"
    );
    // Nothing is known of what the model takes until it is loaded: the record is this
    // cell's, empty for now, and is taken away with the cell.
    let given = Given(given_record(std::process::id()));
    // And its turn to be placed lasts until the model is held and that record written:
    // nobody else counts while a model of a size not known is being put on a card.
    let placing = turn_to_be_placed(load_limit).await?;
    let given_to_others: f64 = given_to_the_other_cells(None)
        .iter()
        .map(|grant| grant.gib)
        .sum();
    let sidecar_arguments = vec![
        "-m".to_owned(),
        "hecate.handlers.sidecar".to_owned(),
        "--port".to_owned(),
        port.to_string(),
        // The model is loaded now and not at the first question: a cell that says it is
        // ready holds what it will hold (report 23.98).
        "--load".to_owned(),
        tipo.to_owned(),
    ];
    let environment = vec![
        (
            "PYTHONPATH".to_owned(),
            root.join("python").into_os_string(),
        ),
        ("PYTHONDONTWRITEBYTECODE".to_owned(), "1".into()),
        // The sidecar of this cell serves the model this cell was told.
        (variable.to_owned(), identifier.clone().into()),
        // And writes here what its model took on an accelerator once it is loaded, for the
        // cells started after it: the node did not count the cells served through another
        // runtime, and they went to the cards beside cells that had been counted.
        (GIVEN_RECORD.to_owned(), given.0.clone().into_os_string()),
        // And is told what the cells before it were given, some of it not taken yet.
        (
            GIVEN_TO_OTHERS.to_owned(),
            format!("{given_to_others:.3}").into(),
        ),
    ];
    let _ = std::fs::remove_file(record.with_extension("log"));
    let child = Command::new(&python)
        .args(&sidecar_arguments)
        .envs(environment.iter().map(|(name, value)| (name, value)))
        .stdin(Stdio::null())
        .stdout(Stdio::null())
        .stderr(engine_log(&record))
        .spawn()
        .map_err(|error| {
            format!(
                "the sidecar did not start with {} ({error}): pass --python <interpreter> or \
                 set HECATE_PYTHON",
                python.display()
            )
        })?;
    let _ = std::fs::write(&record, child.id().to_string());
    let mut engine = Engine {
        child,
        record,
        environment,
        keeps_log: true,
    };
    let health = mesh_worker_net::backend::http::Endpoint::parse(&format!(
        "http://127.0.0.1:{port}/health"
    ))?;
    let started = Instant::now();
    loop {
        if let Some(status) = engine.child.try_wait()? {
            return Err(format!(
                "the sidecar exited with {status}: run it by hand to see why (PYTHONPATH={} {} \
                 -m hecate.handlers.sidecar), and install its libraries with pip install -e \
                 \".[cells]\"",
                root.join("python").display(),
                python.display()
            )
            .into());
        }
        let answered = mesh_worker_net::backend::http::get(&health, Duration::from_secs(2)).await;
        if answered.is_ok_and(|response| response.status == 200) {
            break;
        }
        if started.elapsed() > ENGINE_START_TIMEOUT {
            return Err("the sidecar did not answer in time".into());
        }
        tokio::time::sleep(Duration::from_millis(300)).await;
    }
    // The cell is not ready until its model is: it was called ready with the model still on
    // the disk, held a fifth of what it would hold, and took the rest at its first question,
    // after every other cell had been placed by what was free (report 23.98).
    // Every way out of here that is not a model held drops the engine, which stops the
    // sidecar and whatever it started: no cell is left loading with nobody waiting for it.
    let loading = Instant::now();
    let mut said = Instant::now();
    let mut last: String;
    loop {
        if let Some(status) = engine.child.try_wait()? {
            return Err(format!(
                "the sidecar exited with {status} while it loaded {identifier}: its log is {}",
                engine.record.with_extension("log").display()
            )
            .into());
        }
        let answered = mesh_worker_net::backend::http::get(&health, Duration::from_secs(2)).await;
        match answered {
            Ok(response) => {
                match handler_model_state(&response.body, tipo) {
                    HandlerModel::Loaded => {
                        // It said so and may have ended since: a cell is not ready on the
                        // word of a process that is no longer there.
                        if let Some(status) = engine.child.try_wait()? {
                            return Err(format!(
                                "the sidecar exited with {status} after it loaded {identifier}"
                            )
                            .into());
                        }
                        break;
                    }
                    HandlerModel::Refused(reason) => {
                        return Err(format!(
                            "the model {identifier} is not served: at its start the sidecar \
                             said: {reason}"
                        )
                        .into());
                    }
                    HandlerModel::Loading => {}
                }
                last = response.body.chars().take(200).collect();
            }
            // A health check that did not get through while the model loads.
            Err(error) => last = format!("no answer ({error})"),
        }
        if loading.elapsed() > load_limit {
            return Err(format!(
                "the model {identifier} was not loaded in {} minutes (the last its sidecar \
                 said: {last}; its log is {}): give it longer with {MODEL_LOAD_FLAG}",
                load_limit.as_secs() / 60,
                engine.record.with_extension("log").display()
            )
            .into());
        }
        if said.elapsed() > Duration::from_secs(30) {
            said = Instant::now();
            info!(model = %identifier, seconds = loading.elapsed().as_secs(), "the model is still being loaded");
        }
        tokio::time::sleep(Duration::from_millis(500)).await;
    }
    info!(
        port,
        seconds = loading.elapsed().as_secs(),
        "the sidecar answers and holds its model"
    );
    drop(placing);
    let lan = crate::lan_address().map(|address| address.to_string());
    let serve = serve_arguments_for(
        args,
        &node_id,
        &handler_model_name(&identifier),
        ("py_torch", &format!("http://127.0.0.1:{port}/{tipo}")),
        lan.as_deref(),
        false,
    );
    let engine = std::sync::Arc::new(std::sync::Mutex::new(engine));
    if crate::value(args, "--engine-watch") != Some("off") {
        watch_the_engine(
            std::sync::Arc::clone(&engine),
            python,
            std::sync::Arc::new(std::sync::Mutex::new(sidecar_arguments)),
            (port, "/health"),
        );
    }
    let outcome = Box::pin(crate::serve(&serve)).await;
    drop(engine);
    outcome
}

/// What the engine of a cell on the neural processor is started with: the script, the model
/// in OpenVINO form, the device as OpenVINO names it, the port and the name it is listed under.
#[must_use]
pub fn openvino_engine_arguments(
    script: &Path,
    model: &Path,
    device: &str,
    port: u16,
    name: &str,
) -> Vec<String> {
    // The compiled model is kept beside the model, by device: the first start on an NPU takes
    // half a minute and the next ones a few seconds.
    let cache = model.with_file_name(format!("cache-{}", device.to_ascii_lowercase()));
    vec![
        script.display().to_string(),
        "--model".to_owned(),
        model.display().to_string(),
        "--device".to_owned(),
        device.to_owned(),
        "--port".to_owned(),
        port.to_string(),
        "--name".to_owned(),
        name.to_owned(),
        "--cache".to_owned(),
        cache.display().to_string(),
    ]
}

/// `hecate-node up --cell npu --model <dir>`: this machine becomes a cell whose model runs on
/// its neural processor (or, with `--device`, on its integrated GPU or its processor).
///
/// The vision's point 2. The engine of a text cell does not use an NPU; the engine started
/// here (`scripts/npu-cell.py`, OpenVINO) does, and the node takes it as it takes any engine
/// that answers in the chat dialect. The cell is a cell like any other: it has a role, it
/// proposes, and the tissue works without it.
async fn up_openvino_cell(args: &[String]) -> crate::CliResult {
    let model = crate::value(args, "--model")
        .map(PathBuf::from)
        .filter(|path| path.is_dir())
        .ok_or("--cell npu needs --model <the directory of a model in OpenVINO form>")?;
    let device = crate::value(args, "--device").unwrap_or("NPU");
    let root = data_plane_root().ok_or(
        "the tree (scripts/npu-cell.py) was not found beside the binary: set HECATE_TREE to \
         the directory of the repository",
    )?;
    let script = root.join("scripts").join("npu-cell.py");
    let python = python_for(args, &root);
    let port = match crate::value(args, "--engine-port") {
        Some(raw) => raw
            .parse::<u16>()
            .map_err(|_| format!("--engine-port has to be a port, not {raw:?}"))?,
        None => free_port()?,
    };
    let name = model.file_name().map_or_else(
        || "openvino".to_owned(),
        |name| name.to_string_lossy().to_ascii_lowercase(),
    );
    let node_id = crate::value(args, "--node-id").map_or_else(default_node_id, str::to_owned);
    let record = engine_record(&node_id);
    stop_leftover_engine(&record, &python);
    info!(model = %name, device, "the model this cell serves, on the device it was told");
    let engine_arguments = openvino_engine_arguments(&script, &model, device, port, &name);
    let environment = vec![("PYTHONDONTWRITEBYTECODE".to_owned(), "1".into())];
    let _ = std::fs::remove_file(record.with_extension("log"));
    let child = Command::new(&python)
        .args(&engine_arguments)
        .envs(environment.iter().map(|(name, value)| (name, value)))
        .stdin(Stdio::null())
        .stdout(Stdio::null())
        .stderr(engine_log(&record))
        .spawn()
        .map_err(|error| {
            format!(
                "the engine did not start with {} ({error}): pass --python <interpreter> or \
                 set HECATE_PYTHON",
                python.display()
            )
        })?;
    let _ = std::fs::write(&record, child.id().to_string());
    let mut engine = Engine {
        child,
        record,
        environment,
        keeps_log: true,
    };
    let listing = mesh_worker_net::backend::http::Endpoint::parse(&format!(
        "http://127.0.0.1:{port}/v1/models"
    ))?;
    let started = Instant::now();
    loop {
        if let Some(status) = engine.child.try_wait()? {
            return Err(format!(
                "the engine exited with {status}: run it by hand to see why ({} {} --model {} \
                 --device {device}), and install its library with pip install openvino-genai",
                python.display(),
                script.display(),
                model.display()
            )
            .into());
        }
        let answered = mesh_worker_net::backend::http::get(&listing, Duration::from_secs(2)).await;
        if answered.is_ok_and(|response| response.status == 200) {
            break;
        }
        if started.elapsed() > ENGINE_START_TIMEOUT {
            return Err(format!("the model did not load on {device} in time").into());
        }
        tokio::time::sleep(Duration::from_millis(500)).await;
    }
    info!(
        port,
        seconds = started.elapsed().as_secs(),
        "the model is loaded on the device"
    );
    let lan = crate::lan_address().map(|address| address.to_string());
    let serve = serve_arguments_for(
        args,
        &node_id,
        &name,
        ("remote", &format!("http://127.0.0.1:{port}/v1")),
        lan.as_deref(),
        false,
    );
    // This engine has no slots to look at: it is started again when it has exited or has
    // stopped accepting connections, which is how it was lost on 2026-11-23.
    let engine = std::sync::Arc::new(std::sync::Mutex::new(engine));
    if crate::value(args, "--engine-watch") != Some("off") {
        watch_the_engine(
            std::sync::Arc::clone(&engine),
            python,
            std::sync::Arc::new(std::sync::Mutex::new(engine_arguments)),
            (port, "/v1/models"),
        );
    }
    let outcome = Box::pin(crate::serve(&serve)).await;
    drop(engine);
    outcome
}

/// One cell of a file of cells: the name it runs under and what `up` is given for it.
#[derive(Debug, Clone, PartialEq, Eq, serde::Deserialize)]
pub struct CellOfTheFile {
    /// The name of the cell (`--node-id`).
    pub name: String,
    /// The arguments of `hecate-node up` for this cell, as they would be typed.
    #[serde(default)]
    pub up: Vec<String>,
}

/// A file of cells: every cell this machine contributes to a tissue.
#[derive(Debug, Clone, PartialEq, Eq, serde::Deserialize)]
pub struct CellsFile {
    /// The cells, in the order they are started. The others are told where the first is.
    pub cells: Vec<CellOfTheFile>,
}

/// The first door of a machine's cells, and the first port of their worker plane.
const FIRST_INGRESS_PORT: u16 = 8080;
const FIRST_LISTEN_PORT: u16 = 17010;

/// What `hecate-node up` is started with for the cell at `index` of a file of cells.
///
/// What the file says for the cell comes first and wins; what was typed after `--cells <file>`
/// (a token, an engine, a models directory) goes to every cell; and what neither says is given
/// here: the name, a door and a worker port of its own, and the address of the first cell, so
/// that the cells of one machine are one tissue without anything else being said.
#[must_use]
pub fn cell_arguments(index: usize, cell: &CellOfTheFile, common: &[String]) -> Vec<String> {
    let mut arguments = vec!["up".to_owned()];
    arguments.extend(cell.up.iter().cloned());
    let said = |flag: &str| cell.up.iter().chain(common).any(|arg| arg == flag);
    let offset = u16::try_from(index).unwrap_or(u16::MAX);
    if !said("--node-id") {
        arguments.extend(["--node-id".to_owned(), cell.name.clone()]);
    }
    if !said("--ingress") {
        arguments.extend([
            "--ingress".to_owned(),
            format!("0.0.0.0:{}", FIRST_INGRESS_PORT.saturating_add(offset)),
        ]);
    }
    if !said("--listen") {
        arguments.extend([
            "--listen".to_owned(),
            format!("127.0.0.1:{}", FIRST_LISTEN_PORT.saturating_add(offset)),
        ]);
    }
    if index > 0 && !said("--ingress-seed") {
        arguments.extend([
            "--ingress-seed".to_owned(),
            format!("http://127.0.0.1:{FIRST_INGRESS_PORT}"),
        ]);
    }
    arguments.extend(common.iter().cloned());
    arguments
}

/// The door a cell was given, as a caller on this machine reaches it.
fn door_of(arguments: &[String]) -> Option<String> {
    let at = arguments.iter().position(|arg| arg == "--ingress")?;
    let port = arguments.get(at + 1)?.rsplit(':').next()?;
    Some(format!("http://127.0.0.1:{port}"))
}

/// `hecate-node up --cells <file>`: every cell this machine contributes, with one command.
///
/// # Why it exists
///
/// A machine is not one cell. This one has an accelerator, a processor and a neural processor,
/// and room for a text model on each, a vision model, a model behind a handler; and, while the
/// tissue has few machines, cells whose model is reached over a network. Each took a command of
/// its own, with ports worked out by hand and the address of the first passed to the others.
/// The file says which cells; nothing about a service is written in the program: its address,
/// the name of its model and the variable that holds its key are in the file, and the key is in
/// the environment.
///
/// The cells are started one after the other —each reads how much memory is free before it
/// places its model, and two starting at once would both count the same memory— and stopped
/// together.
///
/// # Some of the cells
///
/// `--only a,b` starts the cells of the file with those names and `--without a,b` every cell
/// but those. A cell keeps the door and the ports it has in the whole file, and is told where
/// the first cell is, so a cell left out when the tissue was started is **added to the tissue
/// while it runs** with the same file and `--only`; `hecate-node leave` takes one out. When
/// every cell this command started has stopped by itself, the command ends.
async fn up_cells(args: &[String], path: &str) -> crate::CliResult {
    let text = std::fs::read_to_string(path).map_err(|error| format!("--cells {path}: {error}"))?;
    let file: CellsFile =
        serde_json::from_str(&text).map_err(|error| format!("--cells {path}: {error}"))?;
    if file.cells.is_empty() {
        return Err(format!("--cells {path}: the file names no cell").into());
    }
    let mut common: Vec<String> = Vec::new();
    let mut only: Option<Vec<String>> = None;
    let mut without: Vec<String> = Vec::new();
    let mut rest = args.iter();
    while let Some(arg) = rest.next() {
        match arg.as_str() {
            "--cells" => {
                rest.next();
            }
            "--only" | "--without" => {
                let names: Vec<String> = rest
                    .next()
                    .ok_or_else(|| format!("{arg} needs the names of cells, by commas"))?
                    .split(',')
                    .map(|name| name.trim().to_owned())
                    .filter(|name| !name.is_empty())
                    .collect();
                if let Some(unknown) = names
                    .iter()
                    .find(|name| !file.cells.iter().any(|cell| &cell.name == *name))
                {
                    return Err(
                        format!("{arg} {unknown}: --cells {path} names no such cell").into(),
                    );
                }
                if arg.as_str() == "--only" {
                    only.get_or_insert_with(Vec::new).extend(names);
                } else {
                    without.extend(names);
                }
            }
            _ => common.push(arg.clone()),
        }
    }
    let chosen = |name: &String| {
        only.as_ref().is_none_or(|only| only.contains(name)) && !without.contains(name)
    };
    if !file.cells.iter().any(|cell| chosen(&cell.name)) {
        return Err(format!("--cells {path}: --only and --without leave no cell to start").into());
    }
    let binary = std::env::current_exe()?;
    let mut running: Vec<(String, Engine)> = Vec::new();
    for (index, cell) in file.cells.iter().enumerate() {
        if !chosen(&cell.name) {
            continue;
        }
        let arguments = cell_arguments(index, cell, &common);
        let door = door_of(&arguments);
        let child = Command::new(&binary)
            .args(&arguments)
            .stdin(Stdio::null())
            .spawn()
            .map_err(|error| format!("the cell {} did not start: {error}", cell.name))?;
        let record = std::env::temp_dir().join(format!("hecate-cells-{}.pid", child.id()));
        let mut engine = Engine {
            child,
            record,
            environment: Vec::new(),
            keeps_log: false,
        };
        // The next cell is started when this one answers at its door, or has given up.
        let started = Instant::now();
        loop {
            if let Some(status) = engine.child.try_wait()? {
                warn!(cell = %cell.name, %status, "this cell did not start: the others go on");
                break;
            }
            if let Some(door) = door.as_deref()
                && let Ok(health) =
                    mesh_worker_net::backend::http::Endpoint::parse(&format!("{door}/health"))
                && mesh_worker_net::backend::http::get(&health, Duration::from_secs(2))
                    .await
                    .is_ok_and(|response| response.status == 200)
            {
                info!(cell = %cell.name, door, "the cell answers at its door");
                break;
            }
            if started.elapsed() > ENGINE_START_TIMEOUT * 2 {
                warn!(cell = %cell.name, "this cell did not answer in time: the others go on");
                break;
            }
            tokio::time::sleep(Duration::from_millis(500)).await;
        }
        running.push((cell.name.clone(), engine));
    }
    info!(
        cells = running.len(),
        "the cells of this machine are started: Ctrl-C stops them all"
    );
    // Until it is asked to stop, or every cell it started has stopped by itself: a cell told
    // to leave the tissue ends, and a command that holds no cell has nothing to wait for.
    let all_ended = async {
        loop {
            tokio::time::sleep(Duration::from_secs(1)).await;
            // A cell told to leave ends well; one that fell does not, and one that cannot
            // be asked whether it ended is counted with those.
            let ended: Vec<Option<bool>> = running
                .iter_mut()
                .map(|(_, engine)| match engine.child.try_wait() {
                    Ok(Some(status)) => Some(status.success()),
                    Ok(None) => None,
                    Err(_) => Some(false),
                })
                .collect();
            if ended.iter().all(Option::is_some) {
                return ended.iter().all(|well| *well == Some(true));
            }
        }
    };
    let ended_well = tokio::select! {
        () = asked_to_stop() => true,
        well = all_ended => {
            info!("every cell this command started has stopped");
            well
        }
    };
    drop(running);
    if !ended_well {
        return Err("a cell this command started stopped with an error".into());
    }
    Ok(())
}

/// What `serve` is started with for a cell whose engine is a remote service.
///
/// The cell is a `reserve` unless the operator says otherwise: a remote model is the one that
/// costs money and leaves the machine, so it is asked when the local cells do not agree or one
/// fails, not for every question.
///
/// # Errors
/// A sentence for the operator when the address of the service is missing.
pub fn remote_serve_arguments(
    args: &[String],
    node_id: &str,
    lan: Option<&str>,
) -> Result<Vec<String>, String> {
    let endpoint = crate::value(args, "--backend-endpoint").ok_or(
        "a remote cell needs --backend-endpoint https://… (the base of the service, ending in          /v1), --backend-model <its name there> and --backend-key-env <the variable that          holds the key>",
    )?;
    let served = crate::value(args, "--backend-model")
        .ok_or("a remote cell needs --backend-model: the name of the model at the service")?;
    let mut passed: Vec<String> = Vec::new();
    let mut rest = args.iter();
    while let Some(arg) = rest.next() {
        // `--backend-endpoint` is given again below, by `serve_arguments_for`.
        if arg == "--backend-endpoint" {
            rest.next();
            continue;
        }
        passed.push(arg.clone());
    }
    if !passed.iter().any(|arg| arg == "--role") {
        passed.push("--role".to_owned());
        passed.push("reserve".to_owned());
    }
    Ok(serve_arguments_for(
        &passed,
        node_id,
        &handler_model_name(served),
        ("remote", endpoint),
        lan,
        false,
    ))
}

/// `hecate-node up --cell remote`: this machine serves a model that lives at a remote service,
/// as a cell of the tissue. No engine is started; the key is read from the environment by the
/// variable `--backend-key-env` names and is never written anywhere.
async fn up_remote_cell(args: &[String]) -> crate::CliResult {
    let node_id = crate::value(args, "--node-id").map_or_else(default_node_id, str::to_owned);
    let lan = crate::lan_address().map(|address| address.to_string());
    let serve = remote_serve_arguments(args, &node_id, lan.as_deref())?;
    info!(node = %node_id, "this cell's engine is a remote service");
    Box::pin(crate::serve(&serve)).await
}

/// A port nobody is listening on right now.
fn free_port() -> Result<u16, std::io::Error> {
    Ok(std::net::TcpListener::bind(("127.0.0.1", 0))?
        .local_addr()?
        .port())
}

/// `hecate-node up`.
///
/// # Errors
/// When no model fits, the engine is not found or does not start, or `serve` fails.
pub async fn up(args: &[String]) -> crate::CliResult {
    if let Some(path) = crate::value(args, "--cells") {
        return up_cells(args, path).await;
    }
    if let Some(kind) = crate::value(args, "--cell") {
        if kind.eq_ignore_ascii_case("remote") {
            return up_remote_cell(args).await;
        }
        if kind.eq_ignore_ascii_case("npu") || kind.eq_ignore_ascii_case("openvino") {
            return up_openvino_cell(args).await;
        }
        return up_handler_cell(args, kind).await;
    }
    let share = match crate::value(args, "--memory-share") {
        Some(raw) => raw
            .parse::<f64>()
            .ok()
            .filter(|share| *share > 0.0 && *share <= 1.0)
            .ok_or_else(|| format!("--memory-share has to be in (0, 1], not {raw:?}"))?,
        None => DEFAULT_MEMORY_SHARE,
    };
    // Before a model is loaded: a door that is taken was found out after the engine had
    // read the whole model, minutes later on a small machine.
    doors_can_be_opened(args)?;
    let mut hardware = mesh_profiler::detect();
    // What the engine may keep of the machine's memory for prompts it has read is not free
    // for a model: it is taken from what the cell counts on before anything is chosen.
    let cache_mib = engine_cache_mib(args)?;
    hardware.ram_available_gb =
        (hardware.ram_available_gb - f64::from(cache_mib) / 1024.0).max(0.0);
    // One cell is placed at a time on this machine: this one's turn lasts from its count
    // to its record ([`Placing`]).
    let placing = turn_to_be_placed(model_load_limit(args)?).await?;
    // A cell that names no device, beside a cell known to be on one, is given the device
    // with most room, inside its turn: from here on it is a cell that named it.
    let placed_by_the_node = with_the_device_chosen(args, &[]);
    let chose = placed_by_the_node.len() > args.len();
    let args: &[String] = &placed_by_the_node;
    if chose {
        info!(
            device = crate::value(args, DEVICE_FLAG).unwrap_or_default(),
            "this cell named no device and another cell is on one: it is put on the device \
             with most room"
        );
    }
    let accelerator = accelerator_for(args)?;
    info!(
        cpu = %hardware.cpu_brand,
        ram_free_gib = format!("{:.1}", hardware.ram_available_gb),
        accelerator = ?accelerator,
        share,
        "the machine this cell runs on"
    );

    // How many answers at once: what the operator asked for, or the default, which gives way
    // when the model and that many contexts do not fit together.
    let asked_slots = match crate::value(args, "--engine-slots") {
        Some(raw) => Some(
            raw.parse::<u32>()
                .ok()
                .filter(|slots| (1..=16).contains(slots))
                .ok_or_else(|| format!("--engine-slots has to be between 1 and 16, not {raw:?}"))?,
        ),
        None => None,
    };
    let wanted_slots = asked_slots.unwrap_or(DEFAULT_ENGINE_SLOTS);
    let pick = |models: &[ModelFile], share: f64| {
        choose_model_and_slots(
            models,
            accelerator,
            hardware.ram_available_gb,
            share,
            wanted_slots,
            asked_slots.is_none(),
        )
    };
    let pick_named = |model: &ModelFile| {
        choose_named(
            model,
            accelerator,
            hardware.ram_available_gb,
            share,
            wanted_slots,
            asked_slots.is_some(),
        )
        .map(|(placement, slots)| (0_usize, placement, slots))
    };

    // The model: a file the operator names, or one chosen from the directory.
    let named = crate::value(args, "--model");
    let (model, placement, slots) = if let Some(path) =
        named.map(Path::new).filter(|path| path.is_file())
    {
        let mut file =
            model_at(path).ok_or_else(|| format!("{}: cannot be read", path.display()))?;
        with_the_projector_named(args, std::slice::from_mut(&mut file))?;
        // Named by the operator: it is served, on the processor if that is where it fits.
        // Where it fits nowhere it is still his file and is served, with one answer at a
        // time and not the usual several: each more is a context this machine has not got.
        let (placement, slots) = pick_named(&file).map_or_else(
            || {
                warn!(
                    model = %file.name,
                    needs_gib = format!("{:.1}", required_gib_with(&file, 1)),
                    ram_free_gib = format!("{:.1}", hardware.ram_available_gb),
                    "this model does not fit in what is free: served on the processor with one slot"
                );
                (Placement::Cpu, asked_slots.unwrap_or(1))
            },
            |(_, placement, slots)| (placement, slots),
        );
        (file, placement, slots)
    } else {
        let directory = crate::value(args, "--models-dir")
            .map(PathBuf::from)
            .or_else(|| std::env::var_os(MODELS_VARIABLE).map(PathBuf::from))
            .ok_or_else(|| {
                format!("where are the models? pass --models-dir <dir> or set {MODELS_VARIABLE}")
            })?;
        let mut models = models_in(&directory);
        if models.is_empty() {
            return Err(format!("{} holds no .gguf file", directory.display()).into());
        }
        with_the_projector_named(args, &mut models)?;
        if let Some(wanted) = named {
            // Named by the operator: it is served if it fits at all, with the whole free memory.
            let index = find_model(wanted, &models)?;
            let (_, placement, slots) = pick_named(&models[index]).ok_or_else(|| {
                format!(
                    "{} needs {:.1} GiB and this machine has {:.1} GiB free",
                    models[index].name,
                    required_gib_with(&models[index], 1),
                    hardware.ram_available_gb
                )
            })?;
            (models[index].clone(), placement, slots)
        } else {
            let (index, placement, slots) = pick(&models, share).ok_or_else(|| {
                format!(
                    "no model of {} fits in {:.0} % of the free memory ({:.1} GiB free): \
                     name one with --model, or raise --memory-share",
                    directory.display(),
                    share * 100.0,
                    hardware.ram_available_gb
                )
            })?;
            (models[index].clone(), placement, slots)
        }
    };
    if slots < wanted_slots {
        info!(
            slots,
            asked = wanted_slots,
            "fewer answers at once than asked for: the model and that many contexts do not \
             fit together in the memory this cell may take"
        );
    }
    info!(
        model = %model.name,
        file = %model.path.display(),
        needs_gib = format!("{:.1}", required_gib_with(&model, slots)),
        slots,
        placement = ?placement,
        "the model this cell serves"
    );
    if let (Some(device), Placement::Cpu) = (crate::value(args, DEVICE_FLAG), placement) {
        warn!(
            device,
            model = %model.name,
            "the device this cell named has no room for its model: it is served on the \
             processor, and on no other device"
        );
    }

    // The projector: the one found and counted before the cell was placed, named by the
    // operator or sitting next to the model.
    let projector: Option<PathBuf> = model
        .projector
        .as_ref()
        .map(|projector| projector.path.clone());
    if let Some(projector) = projector.as_deref() {
        info!(
            projector = %projector.display(),
            counted_gib = format!("{:.2}", projector_needs(&model)),
            "this cell reads images"
        );
    }

    // The draft for speculative decoding: one the operator names, none, or the smallest model
    // of the same series beside the cell's model, when it fits in what is left.
    let draft = draft_of(
        args,
        &model,
        slots,
        placement,
        accelerator,
        hardware.ram_available_gb,
        share,
    )?;
    if let Some(draft) = draft.as_deref() {
        info!(draft = %draft.display(), "this cell decodes speculatively");
    }
    // Said to the cells started after this one: the engine they ask does not have to see it.
    let _given = (placement == Placement::Gpu && matches!(accelerator, Accelerator::Dedicated(_)))
        .then(|| {
            Given::write(
                given_gib(&model, slots, draft.as_deref()),
                crate::value(args, DEVICE_FLAG),
            )
        });

    drop(placing);

    // What the cell learnt, or the tissue did: an adapter the engine applies over the model.
    let adapter: Option<PathBuf> = match crate::value(args, "--adapter") {
        Some(path) if !Path::new(path).is_file() => {
            return Err(format!("--adapter {path}: no such file").into());
        }
        Some(path) => Some(PathBuf::from(path)),
        None => None,
    };
    if let Some(adapter) = adapter.as_deref() {
        info!(adapter = %adapter.display(), "this cell carries an adapter over its model");
    }

    // The engine.
    let binary = engine_binary(args);
    let port = match crate::value(args, "--engine-port") {
        Some(raw) => raw
            .parse::<u16>()
            .map_err(|_| format!("--engine-port has to be a port, not {raw:?}"))?,
        None => free_port()?,
    };
    let node_id = crate::value(args, "--node-id").map_or_else(default_node_id, str::to_owned);
    let record = engine_record(&node_id);
    stop_leftover_engine(&record, &binary);
    // What the engine is started with whatever adapter it carries: kept, because a cell that
    // learns starts its engine again with the adapter of every round.
    let mut engine_base =
        engine_arguments_with_slots(&model.path, port, placement, projector.as_deref(), slots);
    engine_base.extend(off_the_accelerator(
        placement,
        accelerator,
        projector.is_some(),
    ));
    // The engine is run once more to read its options: what it is told depends on the
    // names it knows them by.
    let help = engine_help(&binary);
    engine_base.extend(told_by_its_own_names(
        placement,
        accelerator,
        &help,
        cache_mib,
        crate::value(args, DEVICE_FLAG),
    ));
    if cache_mib > 0 && cache_bound(&help, cache_mib).is_empty() {
        // A grant the engine cannot be told is a bound nobody keeps: the cell does not start
        // as if it were one.
        return Err(format!(
            "{ENGINE_CACHE_FLAG} {cache_mib}: this engine lists no option to bound what it \
             keeps of past prompts, so the grant cannot be kept; start the cell without it"
        )
        .into());
    }
    engine_base.extend(
        draft
            .as_deref()
            .map(|draft| draft_arguments(draft, placement))
            .unwrap_or_default(),
    );
    let (engine_output, engine_errors) = fresh_engine_log(&record);
    let child = Command::new(&binary)
        .args(&engine_base)
        .args(
            adapter
                .as_deref()
                .map(adapter_arguments)
                .unwrap_or_default(),
        )
        .stdin(Stdio::null())
        .stdout(engine_output)
        .stderr(engine_errors)
        .spawn()
        .map_err(|error| {
            format!(
                "the engine {} did not start ({error}): pass --engine <path to llama-server> or \
                 set {ENGINE_VARIABLE}",
                binary.display()
            )
        })?;
    let _ = std::fs::write(&record, child.id().to_string());
    let mut engine = Engine {
        child,
        record,
        environment: Vec::new(),
        keeps_log: true,
    };
    let health = mesh_worker_net::backend::http::Endpoint::parse(&format!(
        "http://127.0.0.1:{port}/health"
    ))?;
    let started = Instant::now();
    loop {
        if let Some(status) = engine.child.try_wait()? {
            return Err(format!(
                "the engine exited with {status} while loading {}: run it by hand to see why \
                 ({} {}){}\nif it does not know an option, start the cell with --draft none; \
                 if it has no memory for the model, with --engine-slots 1 or a smaller model",
                model.name,
                binary.display(),
                engine_arguments(&model.path, port, placement, projector.as_deref()).join(" "),
                last_of_the_engine_log(&engine.record, 12)
            )
            .into());
        }
        let answered = mesh_worker_net::backend::http::get(&health, Duration::from_secs(2)).await;
        if answered.is_ok_and(|response| response.status == 200) {
            break;
        }
        if started.elapsed() > ENGINE_START_TIMEOUT {
            return Err(format!(
                "the engine did not answer in {} s{}",
                ENGINE_START_TIMEOUT.as_secs(),
                last_of_the_engine_log(&engine.record, 12)
            )
            .into());
        }
        tokio::time::sleep(Duration::from_millis(500)).await;
    }
    info!(
        port,
        seconds = format!("{:.1}", started.elapsed().as_secs_f64()),
        "the engine answers"
    );
    if placement == Placement::Cpu && accelerator != Accelerator::None {
        warn!("the model does not fit on the accelerator: it runs on the processor");
    }
    // One short generation before the cell joins a tissue. An engine that answers its health
    // check has loaded the model; it has not shown that it generates, nor how fast. A board
    // whose model fell back to the processor is alive, is not failing, and is ten times
    // slower than it looks: this is where that is seen, on the day the cell is started.
    {
        use mesh_worker_net::backend::{CompletionRequest, InferenceBackend, llama_cpp::LlamaCpp};
        let engine = LlamaCpp::new(&format!("http://127.0.0.1:{port}"), ENGINE_START_TIMEOUT)?;
        let began = Instant::now();
        match engine
            .complete(
                CompletionRequest::greedy("Count from one to twenty.", WARM_UP_TOKENS)
                    .con_sistema(Some("Answer briefly.")),
            )
            .await
        {
            Ok(answer) => {
                let seconds = began.elapsed().as_secs_f64();
                let tokens = f64::from(answer.tokens.unwrap_or(WARM_UP_TOKENS));
                let speed = if seconds > 0.0 { tokens / seconds } else { 0.0 };
                info!(
                    tokens_per_second = format!("{speed:.1}"),
                    seconds = format!("{seconds:.1}"),
                    "the cell generates"
                );
                if speed < SLOW_CELL_TOKENS_PER_SECOND {
                    warn!(
                        tokens_per_second = format!("{speed:.1}"),
                        "this cell is slow: in a tissue it will be asked and often not waited                          for. A smaller model (--model) or fewer slots may suit the machine"
                    );
                }
            }
            Err(error) => {
                return Err(format!(
                    "the engine loaded {} and could not generate with it: {error}",
                    model.name
                )
                .into());
            }
        }
    }

    // The node. The engine lives exactly as long as this call.
    let lan = crate::lan_address().map(|address| address.to_string());
    let mut serve = serve_arguments(
        args,
        &node_id,
        &model.name,
        port,
        lan.as_deref(),
        projector.is_some(),
    );
    // The questions the cell was taught with, when this machine holds them and the operator
    // named none: the node is told them as if he had ([`taught_by_itself`]).
    if let Some(taught) = taught_by_itself(args, adapter.as_deref()) {
        info!(
            taught = %taught.display(),
            "this node is told the questions its cell was taught with, found on this machine \
             (`--taught-questions none` tells it none)"
        );
        serve.extend([
            "--taught-questions".to_owned(),
            taught.display().to_string(),
        ]);
    }
    // A cell that learns (`--learn <its own file>`): a process beside it trains an adapter on
    // that file, the node hands the adapter to its peers and fetches theirs, the process
    // merges them, and the engine is started again with the result, round after round. The
    // file is read by that process and by nothing else.
    let engine = std::sync::Arc::new(std::sync::Mutex::new(engine));
    // What the engine runs with now: what it is started again with, by the watch or with the
    // adapter of a round.
    let running_with = {
        let mut arguments = engine_base.clone();
        arguments.extend(
            adapter
                .as_deref()
                .map(adapter_arguments)
                .unwrap_or_default(),
        );
        std::sync::Arc::new(std::sync::Mutex::new(arguments))
    };
    if crate::value(args, "--engine-watch") != Some("off") {
        watch_the_engine(
            std::sync::Arc::clone(&engine),
            binary.clone(),
            std::sync::Arc::clone(&running_with),
            (port, "/health"),
        );
    }
    let mut learner: Option<Engine> = None;
    if let Some(data) = crate::value(args, "--learn") {
        let data = PathBuf::from(data);
        if !data.is_file() {
            return Err(format!("--learn {}: no such file", data.display()).into());
        }
        let root = data_plane_root().ok_or(
            "the tree (scripts/federated-cell.py) was not found beside the binary: set \
             HECATE_TREE to the directory of the repository",
        )?;
        let home = std::env::var_os("USERPROFILE")
            .or_else(|| std::env::var_os("HOME"))
            .map_or_else(std::env::temp_dir, PathBuf::from);
        let directory = home.join(".hecate").join(format!("{node_id}-learning"));
        std::fs::create_dir_all(&directory)?;
        serve.extend(["--adapter-dir".to_owned(), directory.display().to_string()]);
        let door = door_of(&serve).unwrap_or_else(|| "http://127.0.0.1:8080".to_owned());
        let python = python_for(args, &root);
        let child = Command::new(&python)
            .args(learner_arguments(
                &root.join("scripts").join("federated-cell.py"),
                &data,
                &directory,
                &door,
                crate::value(args, "--learn-rounds").unwrap_or("20"),
                crate::value(args, "--learn-passes").unwrap_or("2"),
            ))
            .env("PYTHONDONTWRITEBYTECODE", "1")
            .stdin(Stdio::null())
            .spawn()
            .map_err(|error| {
                format!(
                    "the learner did not start with {}: {error}",
                    python.display()
                )
            })?;
        let record = std::env::temp_dir().join(format!("hecate-learner-{}.pid", child.id()));
        learner = Some(Engine {
            child,
            record,
            environment: Vec::new(),
            keeps_log: false,
        });
        info!(directory = %directory.display(), "this cell learns from its own data");
        // The engine takes the adapter of every round: when the learner writes a new one, the
        // engine is started again with it.
        let current = directory.join("current.gguf");
        let (watched, binary, base) = (std::sync::Arc::clone(&engine), binary.clone(), engine_base);
        let running_with = std::sync::Arc::clone(&running_with);
        std::thread::spawn(move || {
            let mut seen = written_at(&current);
            loop {
                std::thread::sleep(Duration::from_secs(2));
                let now = written_at(&current);
                if now.is_some() && now != seen {
                    seen = now;
                    let mut arguments = base.clone();
                    arguments.extend(adapter_arguments(&current));
                    if let Ok(mut engine) = watched.lock() {
                        match engine.restart(&binary, &arguments) {
                            Ok(()) => {
                                if let Ok(mut with) = running_with.lock() {
                                    with.clone_from(&arguments);
                                }
                                info!(
                                    "the engine was started again with the adapter of this round"
                                );
                            }
                            Err(error) => warn!(%error, "the engine could not be started again"),
                        }
                    }
                }
            }
        });
    }
    let outcome = Box::pin(crate::serve(&serve)).await;
    drop(learner);
    // The engine is stopped here and not when its last owner goes: the thread that watches for
    // a new adapter holds it for as long as the process lives.
    if let Ok(mut engine) = engine.lock() {
        stop_with_what_it_started(&mut engine.child);
        let _ = std::fs::remove_file(&engine.record);
    }
    outcome
}

#[cfg(test)]
mod tests {
    #![allow(clippy::unwrap_used, clippy::expect_used)]

    use super::*;

    /// The limit of a model's load is thirty minutes unless said, and what is said has to be
    /// minutes: a value that is not is refused before anything is started.
    #[test]
    fn the_limit_of_a_models_load_is_what_the_operator_says() {
        assert_eq!(
            model_load_limit(&words("--cell concept")),
            Ok(HANDLER_LOAD_TIMEOUT)
        );
        assert_eq!(
            model_load_limit(&words("--cell concept --model-load-minutes 90")),
            Ok(Duration::from_secs(5400))
        );
        for refused in ["0", "-3", "1.5", "soon", ""] {
            let said = vec![MODEL_LOAD_FLAG.to_owned(), refused.to_owned()];
            assert!(
                model_load_limit(&said).is_err(),
                "{refused:?} is not minutes"
            );
        }
        assert!(
            OWN_FLAGS_WITH_VALUE.contains(&MODEL_LOAD_FLAG),
            "the option is up's own and is not passed on to serve"
        );
    }

    /// A cell behind the sidecar is ready when the sidecar says it holds the model of the
    /// cell's type, and at nothing else: not while it loads, not for another type's model,
    /// not on a reply that cannot be read. A model that could not be loaded stops the cell
    /// with the reason.
    #[test]
    fn a_handler_cell_is_ready_only_when_its_model_is_held() {
        let held = r#"{"tipos": {"LAM": "sin_cargar", "LCM": "cargando", "SAM": "cargado"}}"#;
        assert_eq!(handler_model_state(held, "SAM"), HandlerModel::Loaded);
        assert_eq!(handler_model_state(held, "LCM"), HandlerModel::Loading);
        assert_eq!(handler_model_state(held, "LAM"), HandlerModel::Loading);
        assert_eq!(
            handler_model_state(held, "XYZ"),
            HandlerModel::Loading,
            "a type the sidecar does not name is not a model that is held"
        );
        assert_eq!(
            handler_model_state(
                r#"{"tipos": {"SAM": "no_disponible: the library torch is not installed"}}"#,
                "SAM"
            ),
            HandlerModel::Refused("the library torch is not installed".to_owned())
        );
        for unreadable in [
            "",
            "ok",
            "{}",
            r#"{"tipos": "cargado"}"#,
            r#"{"tipos": {"SAM": 1}}"#,
        ] {
            assert_eq!(
                handler_model_state(unreadable, "SAM"),
                HandlerModel::Loading,
                "{unreadable:?} is not a model that is held"
            );
        }
    }

    #[test]
    fn an_engine_that_leaves_generations_unanswered_is_deaf_until_it_answers() {
        // One test for the whole of it: the count is the process's.
        super::note_the_generation(None);
        assert!(!super::engine_is_deaf());
        super::note_the_generation(Some(false));
        assert!(
            !super::engine_is_deaf(),
            "one generation without an answer is not enough"
        );
        super::note_the_generation(Some(false));
        assert!(super::engine_is_deaf(), "two in a row are");
        // An error of its own says the engine is alive, and so does an answer.
        super::note_the_generation(None);
        assert!(!super::engine_is_deaf());
        super::note_the_generation(Some(false));
        super::note_the_generation(Some(true));
        super::note_the_generation(Some(false));
        assert!(!super::engine_is_deaf(), "not in a row");
        // While it is being started again, what fails is not counted against it.
        super::note_the_engine_starting(true);
        super::note_the_generation(Some(false));
        super::note_the_generation(Some(false));
        assert!(!super::engine_is_deaf(), "it is not there: it is not deaf");
        super::note_the_engine_starting(false);
        super::note_the_generation(Some(false));
        assert!(!super::engine_is_deaf(), "the count starts again");
        super::note_the_generation(None);
    }

    #[test]
    fn an_engine_that_answers_and_gets_nowhere_is_started_again_and_one_that_works_is_not() {
        let start = Instant::now();
        let at = |seconds: u64| start + Duration::from_secs(seconds);
        // What the engine that hung on 2026-11-22 said of its slot: working, on one task,
        // nothing of the prompt read, for as long as it was asked.
        let stuck = r#"[{"id":0,"is_processing":true,"id_task":1872,"n_prompt_tokens":70,
            "n_prompt_tokens_processed":0,"next_token":[{"n_decoded":0,"n_remain":64}]}]"#;
        assert_eq!(engine_look_of(stuck), EngineLook::Working(vec![(1872, 0)]));
        let mut watch = EngineWatch::default();
        assert!(!watch.look(engine_look_of(stuck), at(0)));
        assert!(!watch.look(engine_look_of(stuck), at(10)));
        assert!(!watch.look(engine_look_of(stuck), at(100)));
        assert!(
            watch.look(engine_look_of(stuck), at(131)),
            "LEFT HUNG: a slot on one task for two minutes without a token further"
        );

        // An engine that writes a long answer is on one task and gets further at every look.
        let mut watch = EngineWatch::default();
        for look in 0..40_i64 {
            let writing = format!(
                r#"[{{"id":0,"is_processing":true,"id_task":7,"n_prompt_tokens_processed":70,
                    "next_token":{{"n_decoded":{}}}}}]"#,
                look * 30
            );
            assert!(
                !watch.look(
                    engine_look_of(&writing),
                    at(u64::try_from(look).unwrap() * 10)
                ),
                "an engine that was writing was started again"
            );
        }
        // An idle engine says the same thing at every look, and is left alone.
        let idle = r#"[{"id":0,"is_processing":false,"id_task":7}]"#;
        let mut watch = EngineWatch::default();
        for look in 0..40 {
            assert!(!watch.look(engine_look_of(idle), at(look * 10)));
        }
        // One that stops answering its slots is started again after a minute of looks, and
        // not for one look it missed while it was busy.
        let mut watch = EngineWatch::default();
        assert!(!watch.look(EngineLook::NoAnswer, at(0)));
        assert!(!watch.look(engine_look_of(idle), at(10)));
        for look in 0..5 {
            assert!(!watch.look(EngineLook::NoAnswer, at(20 + look * 10)));
        }
        assert!(watch.look(EngineLook::NoAnswer, at(70)));
        // What this node does not read is not a reason to stop an engine.
        let mut watch = EngineWatch::default();
        for look in 0..40 {
            assert!(!watch.look(engine_look_of("<html>"), at(look * 10)));
        }
    }

    /// The choice of a model with one slot: what the tests written before slots existed ask.
    fn choose_model(
        models: &[ModelFile],
        accelerator: Accelerator,
        free_ram_gib: f64,
        share: f64,
    ) -> Option<(usize, Placement)> {
        choose_model_and_slots(models, accelerator, free_ram_gib, share, 1, true)
            .map(|(index, placement, _)| (index, placement))
    }

    fn model(name: &str, gib: f64) -> ModelFile {
        ModelFile {
            path: PathBuf::from(format!("/models/{name}.gguf")),
            name: name.to_owned(),
            gib,
            shape: None,
            projector: None,
        }
    }

    fn words(line: &str) -> Vec<String> {
        line.split_whitespace().map(str::to_owned).collect()
    }

    #[test]
    fn the_name_of_a_model_drops_the_extension_and_the_quantization() {
        for (file, name) in [
            (
                "Qwen2.5-Coder-1.5B-Instruct-Q4_K_M.gguf",
                "qwen2.5-coder-1.5b-instruct",
            ),
            ("Llama-3.2-3B-Instruct-Q4_K_M.gguf", "llama-3.2-3b-instruct"),
            (
                "Qwen1.5-MoE-A2.7B-Chat.Q4_K_M.gguf",
                "qwen1.5-moe-a2.7b-chat",
            ),
            ("model-f16.gguf", "model"),
            ("SmolLM2-135M-Instruct-Q8_0.gguf", "smollm2-135m-instruct"),
            // Not a quantization: the last component is part of the name.
            (
                "granite-3.0-3b-a800m-instruct.gguf",
                "granite-3.0-3b-a800m-instruct",
            ),
            ("phi-quick.gguf", "phi-quick"),
        ] {
            assert_eq!(model_name(Path::new(file)), name, "{file}");
        }
    }

    #[test]
    fn the_largest_model_that_fits_in_the_share_is_chosen_and_the_gpu_is_preferred() {
        let models = [
            model("small", 0.5),
            model("medium", 1.9),
            model("large", 3.9),
        ];
        // 6 GiB of video memory free, half of it for the cell: 3 GiB. `medium` needs 2.8.
        assert_eq!(
            choose_model(&models, Accelerator::Dedicated(6.0), 16.0, 0.5),
            Some((1, Placement::Gpu))
        );
        // The whole card: `large` needs 5.3 and fits.
        assert_eq!(
            choose_model(&models, Accelerator::Dedicated(6.0), 16.0, 1.0),
            Some((2, Placement::Gpu))
        );
        // A card with almost nothing free: the processor, with half of 16 GiB of RAM.
        assert_eq!(
            choose_model(&models, Accelerator::Dedicated(0.5), 16.0, 0.5),
            Some((2, Placement::Cpu))
        );
    }

    #[test]
    fn a_shared_gpu_is_budgeted_on_the_system_memory_and_still_used() {
        let models = [
            model("small", 0.5),
            model("medium", 1.9),
            model("large", 3.9),
        ];
        // A Jetson with 6 GiB free, half for the cell: 3 GiB. `medium`, on the GPU.
        assert_eq!(
            choose_model(&models, Accelerator::Shared, 6.0, 0.5),
            Some((1, Placement::Gpu))
        );
        assert_eq!(
            choose_model(&models, Accelerator::None, 6.0, 0.5),
            Some((1, Placement::Cpu))
        );
    }

    #[test]
    fn a_cell_does_not_start_with_a_model_that_does_not_fit() {
        let models = [model("medium", 1.9), model("large", 3.9)];
        assert_eq!(choose_model(&models, Accelerator::None, 2.0, 0.5), None);
        assert_eq!(
            choose_model(&[], Accelerator::Dedicated(24.0), 64.0, 1.0),
            None
        );
    }

    #[test]
    fn a_model_is_found_by_its_name_or_its_beginning_and_ambiguity_is_an_error() {
        let models = [
            model("llama-3.2-3b-instruct", 1.9),
            model("qwen2.5-3b-instruct", 2.0),
            model("qwen2.5-coder-1.5b-instruct", 1.0),
        ];
        assert_eq!(find_model("Llama-3.2-3B", &models), Ok(0));
        assert_eq!(find_model("qwen2.5-coder-1.5b-instruct", &models), Ok(2));
        let ambiguous = find_model("qwen2.5", &models).expect_err("two models");
        assert!(ambiguous.contains("matches 2"), "{ambiguous}");
        let missing = find_model("mistral", &models).expect_err("no model");
        assert!(
            missing.contains("llama-3.2-3b-instruct"),
            "it lists what there is: {missing}"
        );
    }

    #[test]
    fn the_record_of_an_engine_is_a_pid_in_a_file_named_after_the_cell() {
        let record = engine_record("cell a/1");
        assert!(
            record
                .file_name()
                .and_then(|name| name.to_str())
                .is_some_and(|name| name == "hecate-engine-cell_a_1.pid"),
            "{}",
            record.display()
        );
        let file = std::env::temp_dir().join(format!("hecate-record-{}.pid", std::process::id()));
        std::fs::write(&file, " 4242\n").expect("write");
        assert_eq!(recorded_pid(&file), Some(4242));
        std::fs::write(&file, "not a pid").expect("write");
        assert_eq!(recorded_pid(&file), None);
        std::fs::write(&file, "0").expect("write");
        assert_eq!(recorded_pid(&file), None, "0 is not a process");
        // A record that names a process that is not the engine is forgotten, and nothing is
        // stopped: this very test is the process with that id.
        std::fs::write(&file, std::process::id().to_string()).expect("write");
        stop_leftover_engine(&file, Path::new("llama-server"));
        assert!(!file.exists(), "the record is forgotten");
    }

    #[test]
    fn a_projector_next_to_its_model_makes_the_cell_read_images() {
        let files: Vec<PathBuf> = [
            "/m/SmolVLM-256M-Instruct-Q8_0.gguf",
            "/m/mmproj-SmolVLM-256M-Instruct-Q8_0.gguf",
            "/m/Llama-3.2-3B-Instruct-Q4_K_M.gguf",
            "/m/qwen2.5-vl-3b-q4_k_m.gguf",
            "/m/qwen2.5-vl-3b.mmproj-f16.gguf",
        ]
        .iter()
        .map(PathBuf::from)
        .collect();
        assert!(is_projector(&files[1]) && !is_projector(&files[0]));
        assert_eq!(projector_for(&files[0], &files), Some(files[1].clone()));
        assert_eq!(projector_for(&files[3], &files), Some(files[4].clone()));
        assert_eq!(
            projector_for(&files[2], &files),
            None,
            "a text model has none"
        );

        let engine = engine_arguments(&files[0], 9001, Placement::Gpu, Some(&files[1]));
        assert!(
            engine
                .windows(2)
                .any(|pair| pair[0] == "--mmproj" && pair[1].contains("mmproj-SmolVLM")),
            "{engine:?}"
        );
        let serve = serve_arguments(&[], "laptop", "smolvlm-256m-instruct", 9001, None, true);
        assert!(
            serve
                .windows(2)
                .any(|pair| pair == ["--modality", "vision"]),
            "the cell declares what its engine can do: {serve:?}"
        );
        // The operator's own declaration is not doubled.
        let own = serve_arguments(
            &["--modality".to_owned(), "vision,audio".to_owned()],
            "laptop",
            "m",
            9001,
            None,
            true,
        );
        assert_eq!(own.iter().filter(|arg| *arg == "--modality").count(), 1);
    }

    #[test]
    fn the_engine_gets_every_layer_on_the_gpu_or_none() {
        let on_gpu = engine_arguments(Path::new("/m/a.gguf"), 9001, Placement::Gpu, None);
        assert_eq!(on_gpu[..2], ["-m".to_owned(), "/m/a.gguf".to_owned()]);
        assert!(on_gpu.windows(2).any(|pair| pair == ["-ngl", "99"]));
        assert!(on_gpu.windows(2).any(|pair| pair == ["--port", "9001"]));
        assert!(
            on_gpu
                .windows(2)
                .any(|pair| pair == ["--host", "127.0.0.1"]),
            "never exposed"
        );
        let several =
            engine_arguments_with_slots(Path::new("/m/a.gguf"), 9001, Placement::Gpu, None, 4);
        let value_of = |flag: &str| {
            several
                .iter()
                .position(|arg| arg == flag)
                .and_then(|at| several.get(at + 1))
                .cloned()
        };
        assert_eq!(value_of("--parallel").as_deref(), Some("4"));
        assert_eq!(
            value_of("-c"),
            Some((CONTEXT_TOKENS * 4).to_string()),
            "each slot keeps the context one had"
        );
        let said = |arguments: &[String], flag: &str| {
            arguments
                .iter()
                .position(|arg| arg == flag)
                .and_then(|at| arguments.get(at + 1))
                .cloned()
        };
        assert_eq!(
            said(&on_gpu, "--parallel"),
            Some(DEFAULT_ENGINE_SLOTS.to_string()),
            "the number of slots is always said: an engine left to choose divides the context"
        );
        assert_eq!(
            said(&on_gpu, "-c"),
            Some((CONTEXT_TOKENS * DEFAULT_ENGINE_SLOTS).to_string())
        );
        let one =
            engine_arguments_with_slots(Path::new("/m/a.gguf"), 9001, Placement::Gpu, None, 1);
        assert_eq!(said(&one, "--parallel").as_deref(), Some("1"));
        assert_eq!(said(&one, "-c"), Some(CONTEXT_TOKENS.to_string()));
        let processor = engine_arguments(Path::new("/m/a.gguf"), 9001, Placement::Cpu, None);
        assert!(processor.windows(2).any(|pair| pair == ["-ngl", "0"]));
    }

    /// A model on a card with memory of its own is not kept in the machine's memory as well,
    /// said in the words the engine knows; anywhere else, and to an engine that knows neither
    /// word, nothing is said.
    #[test]
    fn a_model_on_the_card_is_not_kept_in_the_memory_of_the_machine_too() {
        let card = Accelerator::Dedicated(8.0);
        let new = "-lm,   --load-mode MODE   model loading mode (default: auto)
   - none: no special loading mode
";
        let old = "   --no-mmap   do not memory-map model";
        // Named in the description of another option, or without the value that is passed.
        let nothing: Vec<String> = Vec::new();
        let mentioned = "--mlock   keep the model in memory (see also --no-mmap)";
        assert_eq!(not_kept_twice(Placement::Gpu, card, mentioned), nothing);
        let other_values = "-lm, --load-mode MODE   one of mmap, mlock";
        assert_eq!(not_kept_twice(Placement::Gpu, card, other_values), nothing);
        assert_eq!(
            not_kept_twice(Placement::Gpu, card, new),
            ["--load-mode", "none"]
        );
        assert_eq!(not_kept_twice(Placement::Gpu, card, old), ["--no-mmap"]);
        assert_eq!(not_kept_twice(Placement::Gpu, card, "usage:"), nothing);
        // The cache of prompts read before: bounded where the engine lists the option,
        // wherever the model lives, at nothing unless some was granted.
        let lists = "-cram, --cache-ram N   set the maximum cache size in MiB (default: 8192)";
        assert_eq!(cache_bound(lists, 0), ["--cache-ram", "0"]);
        assert_eq!(cache_bound(lists, 512), ["--cache-ram", "512"]);
        let names = "--cache-idle-slots   save idle slots (requires --cache-ram)";
        assert_eq!(cache_bound(names, 0), nothing);
        assert_eq!(cache_bound("", 0), nothing);
        let said = |value: &str| vec![ENGINE_CACHE_FLAG.to_owned(), value.to_owned()];
        assert_eq!(engine_cache_mib(&[]), Ok(0), "nothing unless granted");
        assert_eq!(engine_cache_mib(&said("512")), Ok(512));
        assert!(
            engine_cache_mib(&said("-1")).is_err(),
            "no bound is not a bound"
        );
        assert!(engine_cache_mib(&said("lots")).is_err());
        assert!(engine_cache_mib(&said("70000")).is_err());
        // What `up` starts the engine with: both, on a card; the bound alone on the
        // processor, where the model stays mapped; nothing for an engine that lists neither.
        let both = format!("{new}{lists}\n");
        assert_eq!(
            told_by_its_own_names(Placement::Gpu, card, &both, 0, None),
            ["--load-mode", "none", "--cache-ram", "0"]
        );
        assert_eq!(
            told_by_its_own_names(Placement::Cpu, card, &both, 256, None),
            ["--cache-ram", "256"]
        );
        assert_eq!(
            told_by_its_own_names(Placement::Gpu, Accelerator::Shared, &both, 0, None),
            ["--cache-ram", "0"]
        );
        assert_eq!(
            told_by_its_own_names(Placement::Gpu, card, "usage:", 0, None),
            nothing
        );
        // The one device a cell named: told to an engine that lists the option, for a model
        // that goes to a card; not on the processor, not where the memory is shared, not to
        // an engine that lists no such option.
        let knows = format!("{both}-dev,  --device <dev1,dev2,..>   devices to use\n");
        assert_eq!(
            told_by_its_own_names(Placement::Gpu, card, &knows, 0, Some("CUDA1")),
            [
                "--load-mode",
                "none",
                "--cache-ram",
                "0",
                "--device",
                "CUDA1"
            ]
        );
        assert_eq!(
            on_one_device(Placement::Cpu, card, &knows, Some("CUDA1")),
            nothing
        );
        assert_eq!(
            on_one_device(Placement::Gpu, Accelerator::Shared, &knows, Some("CUDA1")),
            nothing
        );
        assert_eq!(
            on_one_device(Placement::Gpu, card, &both, Some("CUDA1")),
            nothing
        );
        assert_eq!(on_one_device(Placement::Gpu, card, &knows, None), nothing);
        assert_eq!(not_kept_twice(Placement::Gpu, card, ""), nothing);
        // On the processor the mapped pages are the model.
        assert_eq!(not_kept_twice(Placement::Cpu, card, new), nothing);
        // A card that shares the machine's memory holds the model in that memory anyway.
        assert_eq!(
            not_kept_twice(Placement::Gpu, Accelerator::Shared, new),
            nothing
        );
        assert_eq!(
            not_kept_twice(Placement::Gpu, Accelerator::None, new),
            nothing
        );
    }

    /// One cell is placed at a time: while a turn is held a second ask is told to wait, with
    /// the turn left as it was, and once it is given back the next ask has it. (A turn left
    /// by a cell that died is the system's to give back, and is asked through the binary.)
    #[test]
    fn one_cell_is_placed_at_a_time() {
        let record =
            std::env::temp_dir().join(format!("hecate-placing-test-{}.lock", std::process::id()));
        let Turn::Mine(first) = Placing::ask(&record) else {
            panic!("the first cell did not get its turn");
        };
        assert!(
            matches!(Placing::ask(&record), Turn::Another),
            "a second cell was placed while the first was"
        );
        assert!(
            matches!(Placing::ask(&record), Turn::Another),
            "asking took the first cell's turn away"
        );
        drop(first);
        let Turn::Mine(second) = Placing::ask(&record) else {
            panic!("the turn given back could not be taken");
        };
        drop(second);
        assert_eq!(
            std::fs::read(&record).ok().as_deref(),
            Some(&[][..]),
            "something was written in the file of the turn"
        );
        let _ = std::fs::remove_file(&record);

        // Where the file cannot be there is no turn, and the cell is told so.
        let nowhere = Path::new("/no/such/folder/of/hecate/placing.lock");
        assert!(matches!(Placing::ask(nowhere), Turn::Unknown));
    }

    /// A cell is not placed without its turn: when the cell before is still being placed at
    /// the limit, and where the turn cannot be kept, it is stopped with the reason; and it
    /// has its turn as soon as the turn is given back.
    #[test]
    fn a_cell_is_not_placed_without_its_turn() {
        let record = std::env::temp_dir().join(format!(
            "hecate-placing-limit-test-{}.lock",
            std::process::id()
        ));
        let runtime = tokio::runtime::Builder::new_current_thread()
            .enable_time()
            .build()
            .expect("a runtime");
        let Turn::Mine(held) = Placing::ask(&record) else {
            panic!("the turn could not be taken");
        };
        let began = Instant::now();
        let refused = runtime.block_on(turn_within(&record, Duration::from_secs(3)));
        let took = began.elapsed();
        assert!(
            refused
                .as_ref()
                .is_err_and(|reason| reason.contains("still being placed")),
            "a cell was placed while another had the turn"
        );
        assert!(
            took >= Duration::from_secs(3) && took < Duration::from_secs(6),
            "the limit was three seconds and the cell waited {took:?}"
        );
        drop(held);
        assert!(
            runtime
                .block_on(turn_within(&record, Duration::from_secs(3)))
                .is_ok(),
            "the turn given back was not had"
        );
        let _ = std::fs::remove_file(&record);

        let nowhere = Path::new("/no/such/folder/of/hecate/placing.lock");
        assert!(
            runtime
                .block_on(turn_within(nowhere, Duration::from_secs(3)))
                .is_err_and(|reason| reason.contains("cannot be kept")),
            "a cell was placed where no turn can be kept"
        );
    }

    /// What a program says of its options is read whole, and a program that is not there says
    /// nothing. The program asked is this one: every test binary answers `--help`.
    #[test]
    fn what_a_program_says_of_its_options_is_read() {
        let this = std::env::current_exe().expect("a test knows what it is");
        assert!(engine_help(&this).contains("--test-threads"));
        assert_eq!(engine_help(Path::new("/no/such/engine")), "");
    }

    #[test]
    fn what_an_engine_wrote_last_is_what_is_shown() {
        assert_eq!(last_lines("", 3), "");
        assert_eq!(last_lines("\n  \n", 3), "");
        let shown = last_lines("one\ntwo\n\nthree\nerror: invalid argument: --x\n", 2);
        assert!(
            shown.ends_with("three\n    error: invalid argument: --x"),
            "{shown}"
        );
        assert!(!shown.contains("two"));
        // Fewer lines than asked for: all of them.
        assert!(last_lines("only", 12).ends_with("    only"));
    }

    #[test]
    fn a_jetson_shares_its_memory_whatever_its_nvidia_smi_prints() {
        // The board: its file is there. A number from `nvidia-smi` does not make it a card.
        assert_eq!(accelerator_from(true, Some(7_000.0)), Accelerator::Shared);
        assert_eq!(accelerator_from(true, None), Accelerator::Shared);
        // A machine with a card of its own, and one with nothing.
        assert_eq!(
            accelerator_from(false, Some(2_048.0)),
            Accelerator::Dedicated(2.0)
        );
        assert_eq!(accelerator_from(false, None), Accelerator::None);
    }

    #[test]
    fn the_engine_says_what_the_accelerator_is_whoever_made_it() {
        let cuda = "Available devices:\n  CUDA0: NVIDIA RTX (6085 MiB, 4233 MiB free)\n";
        assert_eq!(
            accelerator_said(cuda),
            Some(Accelerator::Dedicated(4233.0 / 1024.0))
        );
        // Two cards of any maker: the one with the most free.
        let vulkan = "log line\nAvailable devices:\n  Vulkan0: AMD Radeon (8176 MiB, 2048 MiB free)\n  \
                      Vulkan1: Intel(R) Arc(TM) (16000 MiB, 8192 MiB free)\n";
        assert_eq!(accelerator_said(vulkan), Some(Accelerator::Dedicated(8.0)));
        let metal = "Available devices:\n  Metal: Apple M2 (10922 MiB, 10922 MiB free)\n";
        assert_eq!(accelerator_said(metal), Some(Accelerator::Shared));
        // An engine built for the processor alone lists nothing: there is none for it.
        assert_eq!(
            accelerator_said("Available devices:\n"),
            Some(Accelerator::None)
        );
        // Not a list: nothing is known from it.
        assert_eq!(
            accelerator_said("error: invalid argument: --list-devices"),
            None
        );
        // One card, and cells of this machine already on it that the engine does not see:
        // no more is free than the card holds less what they were given.
        assert_eq!(
            accelerator_left(cuda, 2.7),
            Some(Accelerator::Dedicated(6085.0 / 1024.0 - 2.7))
        );
        // What the engine does see is not taken away twice.
        assert_eq!(
            accelerator_left(cuda, 1.0),
            Some(Accelerator::Dedicated(4233.0 / 1024.0))
        );
        assert_eq!(
            accelerator_left(cuda, 9.0),
            Some(Accelerator::Dedicated(0.0))
        );
        // Several cards: the count does not say which. The most free on one of them, and no
        // more than is free on all of them less what the cells of this machine were given.
        assert_eq!(
            accelerator_left(vulkan, 1.0),
            Some(Accelerator::Dedicated(8.0))
        );
        assert_eq!(
            accelerator_left(vulkan, 4.0),
            Some(Accelerator::Dedicated(
                (2048.0 + 8192.0) / 1024.0 - 4.0 - ACCELERATOR_HEADROOM_GIB
            ))
        );
        assert_eq!(
            accelerator_left(vulkan, 30.0),
            Some(Accelerator::Dedicated(0.0))
        );
        assert_eq!(accelerator_left(metal, 4.0), Some(Accelerator::Shared));
        // A cell that names its device: what that one holds less what was given on it. What
        // went to the other device it named is not taken from this one; what went nobody
        // knows where is taken from both.
        let on = |name: &str, gib: f64| Grant {
            device: Some(name.to_owned()),
            gib,
        };
        let anywhere = |gib: f64| Grant { device: None, gib };
        assert_eq!(
            left_on(vulkan, "Vulkan1", &[]),
            Ok(Accelerator::Dedicated(8.0))
        );
        assert_eq!(
            left_on(vulkan, "Vulkan0", &[]),
            Ok(Accelerator::Dedicated(2.0))
        );
        // 10 GiB on the other device: counted here it would leave 8 - 10, nothing.
        assert_eq!(
            left_on(vulkan, "Vulkan1", &[on("Vulkan0", 10.0)]),
            Ok(Accelerator::Dedicated(8.0)),
            "COUNTED ON THE WRONG DEVICE"
        );
        // Given here, and more with the engine's figure than the device holds: the engine
        // does not see it, and its figure still holds what other programs use.
        assert_eq!(
            left_on(vulkan, "Vulkan1", &[on("Vulkan1", 7.0), on("Vulkan0", 5.0)]),
            Ok(Accelerator::Dedicated(8.0)),
            "8 free and 7 given are no more than the 15.6 it holds: the figure is taken"
        );
        assert_eq!(
            left_on(
                vulkan,
                "Vulkan1",
                &[on("Vulkan1", 7.75), on("Vulkan0", 5.0)]
            ),
            Ok(Accelerator::Dedicated(8.0 - 7.75))
        );
        assert_eq!(
            left_on(vulkan, "Vulkan1", &[on("Vulkan1", 6.0), anywhere(1.75)]),
            Ok(Accelerator::Dedicated(8.0 - 7.75)),
            "a cell that named no device may be on this one"
        );
        // One card other programs use a gigabyte and a half of: a cell given 2.5 there the
        // engine does not show leaves what was free less 2.5, not what the card holds less 2.5.
        assert_eq!(
            left_on(cuda, "CUDA0", &[on("CUDA0", 2.5)]),
            Ok(Accelerator::Dedicated(4233.0 / 1024.0 - 2.5)),
            "WHAT OTHER PROGRAMS USE OF THE DEVICE WAS COUNTED AS FREE"
        );
        assert!(
            left_on(metal, "Metal", &[]).is_err_and(|why| why.contains("shares")),
            "a device on the machine's memory has nothing of its own to count"
        );
        // A cell that names no device: as it always was while nobody has named one...
        assert_eq!(
            accelerator_left_among(vulkan, &[anywhere(1.5)]),
            accelerator_left(vulkan, 1.5)
        );
        assert_eq!(
            accelerator_left_among(vulkan, &[]),
            accelerator_left(vulkan, 0.0)
        );
        assert_eq!(
            accelerator_left(vulkan, 1.5),
            Some(Accelerator::Dedicated(7.5))
        );
        // ...and once one has, no more than is left on the device with least left: its
        // engine spreads the model over both, and one of them is the device that cell is on.
        assert_eq!(
            accelerator_left_among(vulkan, &[on("Vulkan0", 1.5)]),
            Some(Accelerator::Dedicated(2.0)),
            "A SPREAD CELL WAS PROMISED ROOM ON A DEVICE A NAMED CELL IS ON"
        );
        assert_eq!(
            accelerator_left_among(vulkan, &[on("Vulkan1", 7.75)]),
            Some(Accelerator::Dedicated(8.0 - 7.75))
        );
        assert_eq!(
            accelerator_left_among(metal, &[on("Metal", 1.0)]),
            Some(Accelerator::Shared)
        );
        assert_eq!(accelerator_left_among("usage:", &[on("CUDA0", 1.0)]), None);
        // A cell that names no device, beside a cell known to be on one, is put on the
        // device with most left; while no cell is on a known device, on none.
        assert_eq!(device_with_most_left(vulkan, &[]), None);
        assert_eq!(
            device_with_most_left(vulkan, &[anywhere(1.5)]),
            None,
            "PLACED with no cell on a known device: the engine spreads, as it always did"
        );
        let most = |grants: &[Grant]| {
            let name = device_with_most_left(vulkan, grants).expect("a device");
            let Ok(Accelerator::Dedicated(left)) = left_on(vulkan, &name, grants) else {
                panic!("no figure for {name}");
            };
            for other in ["Vulkan0", "Vulkan1"] {
                let Ok(Accelerator::Dedicated(there)) = left_on(vulkan, other, grants) else {
                    panic!("no figure for {other}");
                };
                assert!(
                    left >= there,
                    "NOT THE MOST: {name} has {left}, {other} {there}"
                );
            }
            name
        };
        // Each device filled in turn: the cell goes to the other one.
        assert_ne!(most(&[on("Vulkan0", 7.75)]), "Vulkan0");
        assert_ne!(most(&[on("Vulkan1", 7.75)]), "Vulkan1");
        // What a cell that named none was given is taken from both: it changes nothing here.
        assert_eq!(
            most(&[on("Vulkan1", 7.75), anywhere(1.0)]),
            most(&[on("Vulkan1", 7.75)])
        );
        assert_eq!(device_with_most_left(metal, &[on("Metal", 1.0)]), None);
        assert_eq!(device_with_most_left("usage:", &[on("CUDA0", 1.0)]), None);
        assert_eq!(
            left_on(vulkan, "Vulkan0", &[anywhere(30.0)]),
            Ok(Accelerator::Dedicated(0.0))
        );
        assert!(
            left_on(vulkan, "CUDA0", &[]).is_err_and(|why| why.contains("Vulkan0, Vulkan1")),
            "a name the engine does not list is said, with the names it lists"
        );
        assert!(
            left_on("Available devices:\n", "CUDA0", &[]).is_err_and(|why| why.contains("none"))
        );
        assert!(left_on("usage:", "CUDA0", &[]).is_err());
        assert_eq!(
            devices_said(cuda),
            Some(vec![Device {
                name: "CUDA0".to_owned(),
                total_gib: 6085.0 / 1024.0,
                free_gib: 4233.0 / 1024.0,
            }])
        );
        // The record of a cell: a figure and nothing else, as a node before this one and a
        // sidecar write and read it; the device in a file beside it.
        assert_eq!(
            record_read("2.700", Some("CUDA1\n")),
            Some(on("CUDA1", 2.7))
        );
        assert_eq!(record_read(" 1.5\n", None), Some(anywhere(1.5)));
        assert_eq!(record_read("1.5", Some("  ")), Some(anywhere(1.5)));
        assert_eq!(record_read("", Some("CUDA1")), None);

        // A sidecar says what its card is called, and the node finds it in the engine's
        // list: by the words, whatever number each runtime gives the card.
        let two = "Available devices:\n  CUDA0: A Large Card (16283 MiB, 15174 MiB free)\n  \
                   CUDA1: A Small Card (6085 MiB, 5050 MiB free)\n";
        assert_eq!(
            device_of_a_card(two, "A Small Card"),
            Some("CUDA1".to_owned())
        );
        assert_eq!(
            device_of_a_card(two, " A Large Card\n"),
            Some("CUDA0".to_owned())
        );
        assert_eq!(
            device_of_a_card(two, "A Card"),
            None,
            "MATCHED: a part of a name"
        );
        assert_eq!(
            device_of_a_card(two, "Small Card"),
            None,
            "MATCHED: words inside one name"
        );
        assert_eq!(device_of_a_card(two, ""), None);
        assert_eq!(device_of_a_card("usage:", "A Small Card"), None);
        // Two cards described alike: which one is not known, and none is said.
        let twins = "Available devices:\n  CUDA0: A Card (8000 MiB, 7000 MiB free)\n  \
                     CUDA1: A Card (8000 MiB, 7000 MiB free)\n";
        assert_eq!(
            device_of_a_card(twins, "A Card"),
            None,
            "GUESSED between twins"
        );

        // Its model is then counted on that card, by the figure of the card.
        assert_eq!(
            grants_read("7.797", None, Some("7.797\tA Large Card\n"), Some(two)),
            vec![on("CUDA0", 7.797)]
        );
        // Over two cards, each with its own.
        assert_eq!(
            grants_read(
                "3.0",
                None,
                Some("2.0\tA Large Card\n1.0\tA Small Card\n"),
                Some(two)
            ),
            vec![on("CUDA0", 2.0), on("CUDA1", 1.0)]
        );
        // A card that is not found, a line that is no figure, twins, no list at hand, no
        // cards said: the whole figure on nobody knows which card, as it always was.
        for (cards, listing) in [
            (Some("7.797\tAnother Card\n"), Some(two)),
            (Some("2.0\tA Large Card\n1.0\tAnother Card\n"), Some(two)),
            (Some("much\tA Large Card\n"), Some(two)),
            (Some("7.797 A Large Card\n"), Some(two)),
            (Some("7.797\tA Card\n"), Some(twins)),
            (Some("7.797\tA Large Card\n"), None),
            (Some(""), Some(two)),
            (None, Some(two)),
        ] {
            assert_eq!(
                grants_read("7.797", None, cards, listing),
                vec![anywhere(7.797)],
                "{cards:?}"
            );
        }
        // A cell that named its device is on it, whatever cards are said beside.
        assert_eq!(
            grants_read("2.5", Some("CUDA1"), Some("2.5\tA Large Card\n"), Some(two)),
            vec![on("CUDA1", 2.5)]
        );
        // A record that is no figure says nothing, cards or not.
        assert_eq!(
            grants_read("", None, Some("7.797\tA Large Card\n"), Some(two)),
            Vec::new()
        );
        // And the count that follows: with the model known to be on the large card, a
        // cell that names the small one finds it whole, where it found it short before.
        assert_eq!(
            left_on(two, "CUDA1", &grants_read("7.797", None, None, Some(two))),
            left_on(two, "CUDA1", &[anywhere(7.797)])
        );
        assert_eq!(
            left_on(
                two,
                "CUDA1",
                &grants_read("7.797", None, Some("7.797\tA Large Card\n"), Some(two))
            ),
            left_on(two, "CUDA1", &[])
        );
        assert_eq!(record_read("0", None), None);
        assert_eq!(
            record_read("2.700 CUDA1", None),
            None,
            "a figure with anything after it is what a node before this one cannot read"
        );
        // Written and read back, by this process's own number: the figure in the record as
        // it always was, the name beside it, both gone with the cell.
        let record = given_record(std::process::id());
        {
            let _given = Given::write(2.7, Some("CUDA1"));
            assert_eq!(
                std::fs::read_to_string(&record).ok().as_deref(),
                Some("2.700")
            );
            assert_eq!(
                std::fs::read_to_string(device_record(&record))
                    .ok()
                    .as_deref(),
                Some("CUDA1")
            );
        }
        assert!(!record.exists() && !device_record(&record).exists());
        {
            let _named = std::fs::write(device_record(&record), "CUDA1");
            let _given = Given::write(1.0, None);
            assert!(
                !device_record(&record).exists(),
                "a name left by another process with this number is not this cell's"
            );
        }
        // Said with an accelerator that has no device to name: refused before anything runs.
        let both_said = [
            DEVICE_FLAG.to_owned(),
            "CUDA0".to_owned(),
            ACCELERATOR_FLAG.to_owned(),
            "shared".to_owned(),
        ];
        assert!(accelerator_for(&both_said).is_err());
        assert!(accelerator_once_given(&both_said, &[]).is_err());
        assert_eq!(
            accelerator_with(Path::new("no-such-engine-anywhere")),
            accelerator()
        );
    }

    #[test]
    fn a_door_that_is_taken_is_said_before_anything_is_loaded() {
        let taken = std::net::TcpListener::bind("127.0.0.1:0").expect("a port");
        let address = taken.local_addr().expect("its address").to_string();
        let free = {
            let listener = std::net::TcpListener::bind("127.0.0.1:0").expect("a port");
            listener.local_addr().expect("its address").to_string()
        };
        let with = |ingress: &str| {
            let args: Vec<String> = ["--ingress", ingress, "--listen", &free]
                .iter()
                .map(|word| (*word).to_owned())
                .collect();
            doors_can_be_opened(&args)
        };
        assert!(with(&address).is_err_and(|why| why.contains("--ingress")));
        assert_eq!(with(&free), Ok(()));
        // Not an address: `serve` says so, this does not guess.
        assert_eq!(with("somewhere"), Ok(()));
    }

    #[test]
    fn the_projector_of_a_cell_that_reads_pictures_is_counted_with_its_model() {
        let seen = |gib: f64| {
            Some(Projector {
                path: PathBuf::from("/models/mmproj.gguf"),
                gib,
            })
        };
        let words = model("words", 2.0);
        let eyes = ModelFile {
            projector: seen(0.661),
            ..model("eyes", 2.0)
        };
        // Having one is not the same as its size: one whose size could not be read is
        // still what a picture is read with.
        let unread = ModelFile {
            projector: seen(0.0),
            ..model("unread", 2.0)
        };
        assert!((projector_needs(&unread) - PICTURE_WORKING_GIB).abs() < 1e-9);
        let more = 0.661 * PROJECTOR_FACTOR + PICTURE_WORKING_GIB;
        assert!(projector_needs(&words).abs() < f64::EPSILON);
        assert!((projector_needs(&eyes) - more).abs() < 1e-9);
        // In what the cell needs, whether its file states its shape or not, and in what is
        // said to the cells started after it.
        assert!(
            (required_gib(&eyes) - required_gib(&words) - more).abs() < 1e-9,
            "THE PROJECTOR IS NOT IN WHAT THE CELL NEEDS"
        );
        let shape = Some(crate::gguf::Shape {
            blocks: 28,
            width: 1536,
            heads: 12,
            heads_kv: 2,
        });
        let (shaped_words, shaped_eyes) = (
            ModelFile {
                shape,
                ..words.clone()
            },
            ModelFile {
                shape,
                ..eyes.clone()
            },
        );
        for slots in [1, 4] {
            assert!(
                (required_gib_with(&shaped_eyes, slots)
                    - required_gib_with(&shaped_words, slots)
                    - more)
                    .abs()
                    < 1e-9,
                "the projector is counted once, however many answers at once"
            );
        }
        assert!(
            (given_gib(&shaped_eyes, 1, None) - given_gib(&shaped_words, 1, None) - more).abs()
                < 1e-9,
            "THE CELLS STARTED AFTER ARE NOT TOLD OF THE PROJECTOR"
        );
        // What was measured (2026-12-02), in MiB: the file, and the most the engine held
        // while a picture was read, on a card and on the processor. The count is not under.
        for (file, most) in [
            (677.0, 1072.0),
            (677.0, 990.0),
            (104.0, 234.0),
            (104.0, 156.0),
        ] {
            let counted = projector_needs(&ModelFile {
                projector: seen(file / 1024.0),
                ..model("measured", 1.0)
            }) * 1024.0;
            assert!(
                counted >= most,
                "A PROJECTOR OF {file} MiB IS COUNTED {counted:.0} AND TOOK {most}"
            );
        }
        // A card with room for the model and its headroom and not for the projector too: the
        // model of words goes there, the one that reads pictures to the processor.
        let card = Accelerator::Dedicated(required_gib(&words) + ACCELERATOR_HEADROOM_GIB + 0.05);
        assert_eq!(
            choose_named(&words, card, 64.0, 0.5, 1, true),
            Some((Placement::Gpu, 1))
        );
        assert_eq!(
            choose_named(&eyes, card, 64.0, 0.5, 1, true),
            Some((Placement::Cpu, 1)),
            "A CELL WAS PUT ON A CARD ITS PROJECTOR DOES NOT FIT ON"
        );
        // "The largest model that fits" is still the largest by its own file, and one that
        // does not fit with its projector gives way to the next.
        let small_eyes = ModelFile {
            projector: seen(3.0),
            ..model("small-eyes", 1.0)
        };
        let both = [small_eyes, model("big-words", 1.5)];
        assert_eq!(
            choose_model_and_slots(&both, Accelerator::None, 64.0, 1.0, 1, true)
                .map(|(index, _, _)| index),
            Some(1),
            "the projector does not make a model the larger one"
        );
        let big_eyes = ModelFile {
            projector: seen(3.0),
            ..model("big-eyes", 1.5)
        };
        let room = required_gib(&model("small-words", 1.0)) + 0.1;
        assert_eq!(
            choose_model_and_slots(
                &[model("small-words", 1.0), big_eyes],
                Accelerator::None,
                room,
                1.0,
                1,
                true
            )
            .map(|(index, _, _)| index),
            Some(0),
            "a model that does not fit with its projector gives way to one that fits"
        );

        // From the files: the projector beside a model is found before the cell is placed,
        // by the function that hands it to the engine; the one the operator names is the one
        // counted, whatever model is served.
        let dir = std::env::temp_dir().join(format!("hecate-projector-{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&dir);
        std::fs::create_dir_all(&dir).expect("a directory");
        let mib = |n: usize| vec![0_u8; n * 1024 * 1024];
        let eyes_file = dir.join("Eyes-2B-Instruct-Q4_K_M.gguf");
        let words_file = dir.join("Words-3B-Instruct-Q4_K_M.gguf");
        let beside = dir.join("mmproj-Eyes-2B-Instruct-Q8_0.gguf");
        let named = dir.join("another-mmproj.gguf");
        std::fs::write(&eyes_file, mib(1)).expect("a model");
        std::fs::write(&words_file, mib(1)).expect("a model");
        std::fs::write(&beside, mib(2)).expect("a projector");
        std::fs::write(&named, mib(3)).expect("a projector");
        let gib = |n: f64| n / 1024.0;
        assert_eq!(projector_beside(&eyes_file), Some(beside.clone()));
        assert_eq!(projector_beside(&words_file), None);
        assert_eq!(
            model_at(&eyes_file).expect("it is there").projector,
            Some(Projector {
                path: beside.clone(),
                gib: gib(2.0)
            }),
            "what is counted is the file found beside the model"
        );
        assert_eq!(model_at(&words_file).expect("it is there").projector, None);
        let mut found = models_in(&dir);
        assert_eq!(
            found
                .iter()
                .map(|model| (model.name.as_str(), model.projector.is_some()))
                .collect::<Vec<_>>(),
            [("eyes-2b-instruct", true), ("words-3b-instruct", false)]
        );
        let said = |path: &Path| {
            vec![
                "--mmproj".to_owned(),
                path.to_str().expect("a path in words").to_owned(),
            ]
        };
        assert_eq!(with_the_projector_named(&[], &mut found), Ok(()));
        assert_eq!(found[1].projector, None, "none named: as found");
        assert_eq!(with_the_projector_named(&said(&named), &mut found), Ok(()));
        assert!(
            found.iter().all(|model| model.projector
                == Some(Projector {
                    path: named.clone(),
                    gib: gib(3.0)
                })),
            "THE PROJECTOR COUNTED IS NOT THE ONE THE ENGINE IS HANDED"
        );
        assert!(
            with_the_projector_named(&said(&dir.join("not-there.gguf")), &mut found)
                .is_err_and(|why| why.contains("no such file"))
        );
        let _ = std::fs::remove_dir_all(&dir);
    }

    #[test]
    fn the_operator_can_say_what_the_accelerator_is() {
        let said = |value: &str| accelerator_for(&[ACCELERATOR_FLAG.to_owned(), value.to_owned()]);
        assert_eq!(said("shared"), Ok(Accelerator::Shared));
        assert_eq!(said("none"), Ok(Accelerator::None));
        assert!(said("cuda").is_err());
    }

    #[test]
    fn an_engine_on_the_processor_takes_no_memory_of_the_accelerator() {
        let dedicated = Accelerator::Dedicated(5.0);
        assert_eq!(
            off_the_accelerator(Placement::Cpu, dedicated, false),
            ["--device", "none"],
            "LEFT ON THE ACCELERATOR: no layer offloaded still takes its memory"
        );
        assert_eq!(
            off_the_accelerator(Placement::Cpu, dedicated, true),
            ["--device", "none", "--no-mmproj-offload"],
            "the projector of a vision model is loaded on the accelerator unless told"
        );
        // A cell placed on the accelerator uses it, and a machine without memory of its own
        // for the accelerator has nothing to keep free: the engine is started as it was.
        let nothing: [String; 0] = [];
        assert_eq!(
            off_the_accelerator(Placement::Gpu, dedicated, true),
            nothing
        );
        assert_eq!(
            off_the_accelerator(Placement::Cpu, Accelerator::Shared, true),
            nothing
        );
        assert_eq!(
            off_the_accelerator(Placement::Cpu, Accelerator::None, true),
            nothing
        );
    }

    #[test]
    fn serve_gets_what_up_decided_and_the_operator_has_the_last_word() {
        let args = words(
            "--model llama --models-dir /m --memory-share 0.3 --role specialist:code \
             --token s3cret --ingress 127.0.0.1:9000 --ingress-seed b=http://10.0.0.2:8080,qwen",
        );
        let serve = serve_arguments(
            &args,
            "laptop",
            "llama-3.2-3b-instruct",
            9001,
            Some("192.168.1.20"),
            false,
        );
        let pair = |flag: &str| {
            serve
                .iter()
                .position(|arg| arg == flag)
                .and_then(|at| serve.get(at + 1))
                .map(String::as_str)
        };
        assert_eq!(pair("--node-id"), Some("laptop"));
        assert_eq!(
            pair("--model"),
            Some("llama-3.2-3b-instruct"),
            "the name, not what was typed"
        );
        assert_eq!(pair("--backend"), Some("llama_cpp"));
        assert_eq!(pair("--backend-endpoint"), Some("http://127.0.0.1:9001"));
        assert_eq!(
            pair("--listen"),
            Some("127.0.0.1:17010"),
            "the worker plane stays local"
        );
        assert_eq!(
            pair("--gossip-host"),
            Some("192.168.1.20"),
            "what the peers are told to call"
        );
        assert_eq!(pair("--tissue"), Some("reconcile"));
        assert_eq!(
            pair("--ingress"),
            Some("127.0.0.1:9000"),
            "the operator's, not the default"
        );
        assert_eq!(serve.iter().filter(|arg| *arg == "--ingress").count(), 1);
        assert_eq!(pair("--role"), Some("specialist:code"));
        assert_eq!(pair("--token"), Some("s3cret"));
        assert_eq!(pair("--ingress-seed"), Some("b=http://10.0.0.2:8080,qwen"));
        assert!(serve.contains(&"--gossip-ingest".to_owned()));
        assert!(
            serve.contains(&"--gossip-emit".to_owned()),
            "a cell announces itself"
        );
        for own in ["--models-dir", "--memory-share", "/m", "0.3"] {
            assert!(!serve.contains(&own.to_owned()), "{own} is a flag of `up`");
        }
        assert_eq!(serve.iter().filter(|arg| *arg == "--model").count(), 1);

        // What the operator says about the tissue and the address wins, and a machine without a
        // network adds no address.
        let own = serve_arguments(
            &words("--tissue off --gossip-host 10.0.0.9"),
            "laptop",
            "m",
            9001,
            Some("192.168.1.20"),
            false,
        );
        let pair = |flag: &str| {
            own.iter()
                .position(|arg| arg == flag)
                .and_then(|at| own.get(at + 1))
                .map(String::as_str)
        };
        assert_eq!(pair("--tissue"), Some("off"));
        assert_eq!(pair("--gossip-host"), Some("10.0.0.9"));
        assert_eq!(own.iter().filter(|arg| *arg == "--gossip-host").count(), 1);
        // A cell whose model is behind the handlers sidecar: the same defaults, its own engine.
        let handler = serve_arguments_for(
            &words("--cell segmentation --python /usr/bin/python3 --token s3cret"),
            "seg",
            "sam2.1-hiera-tiny",
            ("py_torch", "http://127.0.0.1:9100/SAM"),
            None,
            false,
        );
        let at = |flag: &str| {
            handler
                .iter()
                .position(|arg| arg == flag)
                .and_then(|index| handler.get(index + 1))
                .map(String::as_str)
        };
        assert_eq!(at("--backend"), Some("py_torch"));
        assert_eq!(at("--backend-endpoint"), Some("http://127.0.0.1:9100/SAM"));
        assert_eq!(at("--model"), Some("sam2.1-hiera-tiny"));
        assert_eq!(
            at("--token"),
            Some("s3cret"),
            "what the operator passed goes on"
        );
        assert!(
            !handler
                .iter()
                .any(|arg| arg == "--cell" || arg == "--python"),
            "the flags of `up` are not passed to `serve`: {handler:?}"
        );
        assert_eq!(handler_cell("Segmentation").map(|found| found.0), Ok("SAM"));
        assert_eq!(handler_cell("concept").map(|found| found.0), Ok("LCM"));
        assert_eq!(handler_cell("action").map(|found| found.0), Ok("LAM"));
        assert!(
            handler_cell("vision").is_err(),
            "a vision cell is a .gguf model"
        );
        assert_eq!(
            handler_model_name("cointegrated/SONAR_200_text_encoder"),
            "sonar-200-text-encoder"
        );
        assert_eq!(
            handler_model_name("facebook/sam2.1-hiera-tiny"),
            "sam2.1-hiera-tiny"
        );
        // The sidecar is told to load the model of the cell at the start.
        // (Its health is read by `handler_model_state`, below.)
        // A cell whose engine is a remote service: a reserve unless told otherwise.
        let remote = remote_serve_arguments(
            &words(
                "--cell remote --backend-endpoint https://api.example.com/v1                  --backend-model Big-Model_X --backend-key-env THE_KEY --token s3cret",
            ),
            "far",
            None,
        )
        .expect("a remote cell");
        let of = |flag: &str| {
            remote
                .iter()
                .position(|arg| arg == flag)
                .and_then(|index| remote.get(index + 1))
                .map(String::as_str)
        };
        assert_eq!(of("--backend"), Some("remote"));
        assert_eq!(of("--backend-endpoint"), Some("https://api.example.com/v1"));
        assert_eq!(
            of("--backend-model"),
            Some("Big-Model_X"),
            "the name at the service"
        );
        assert_eq!(of("--model"), Some("big-model-x"), "the name in the tissue");
        assert_eq!(of("--backend-key-env"), Some("THE_KEY"));
        assert_eq!(of("--role"), Some("reserve"), "the dear cell waits");
        assert_eq!(
            remote
                .iter()
                .filter(|arg| *arg == "--backend-endpoint")
                .count(),
            1
        );
        let active = remote_serve_arguments(
            &words(
                "--cell remote --backend-endpoint https://x/v1 --backend-model m --role multipotential",
            ),
            "far",
            None,
        )
        .expect("a remote cell");
        assert_eq!(
            active.iter().filter(|arg| *arg == "--role").count(),
            1,
            "the operator's role is the only one: {active:?}"
        );
        assert!(remote_serve_arguments(&words("--cell remote"), "far", None).is_err());
        let said = |arguments: &[String]| {
            arguments
                .iter()
                .position(|arg| arg == "--instruccion-sistema")
                .and_then(|index| arguments.get(index + 1))
                .cloned()
        };
        assert_eq!(
            said(&serve_arguments(&[], "laptop", "m", 9001, None, false)).as_deref(),
            Some(CELL_INSTRUCTION),
            "a cell started for use answers in the language of the question"
        );
        assert_eq!(
            said(&serve_arguments(
                &words("--instruccion-sistema Be-terse"),
                "laptop",
                "m",
                9001,
                None,
                false
            ))
            .as_deref(),
            Some("Be-terse"),
            "the operator's instruction is the only one"
        );
        assert_eq!(
            said(&serve_arguments(
                &words("--sin-instruccion"),
                "laptop",
                "m",
                9001,
                None,
                false
            )),
            None,
            "and no instruction means none"
        );
        // A model the operator named: its slots stay inside the cell's share of the memory.
        let llama = ModelFile {
            shape: Some(crate::gguf::Shape {
                blocks: 28,
                width: 3072,
                heads: 24,
                heads_kv: 8,
            }),
            ..model("llama", 1.9)
        };
        assert_eq!(
            choose_named(&llama, Accelerator::Dedicated(5.7), 32.0, 0.5, 4, false),
            Some((Placement::Gpu, 1)),
            "GREEDY if this is four: the next cell would find the accelerator full"
        );
        assert_eq!(
            choose_named(&llama, Accelerator::Dedicated(5.7), 32.0, 0.9, 4, false),
            Some((Placement::Gpu, 4)),
            "a machine with one cell gives it the room"
        );
        assert_eq!(
            choose_named(&llama, Accelerator::Dedicated(5.7), 32.0, 0.5, 4, true),
            Some((Placement::Gpu, 4)),
            "the operator's number stands"
        );
        assert_eq!(
            choose_named(&llama, Accelerator::Dedicated(1.0), 32.0, 0.5, 4, false),
            Some((Placement::Cpu, 4)),
            "on the processor the slots are not what is short"
        );
        // The second cell of a machine: 3,3 GiB of video memory are left and its model needs
        // 2,7. It fitted, and the accelerator was left with half a GiB for everything else.
        assert_eq!(
            choose_named(&llama, Accelerator::Dedicated(3.3), 32.0, 0.5, 4, false),
            Some((Placement::Cpu, 4)),
            "NO HEADROOM: a named model took the accelerator down to its last half GiB"
        );
        assert_eq!(
            choose_named(&llama, Accelerator::Dedicated(3.8), 32.0, 0.5, 4, false),
            Some((Placement::Gpu, 1)),
            "with a GiB left over it goes to the accelerator"
        );
        // And a model that would leave the machine without system memory is not started.
        assert_eq!(
            choose_named(&llama, Accelerator::None, 5.0, 0.5, 4, false),
            None,
            "it would leave the owner 2 GiB of memory"
        );
        // The slots give way before the model does, and before the accelerator is given up.
        let shaped = |name: &str, gib: f64| ModelFile {
            shape: Some(crate::gguf::Shape {
                blocks: 28,
                width: 3072,
                heads: 24,
                heads_kv: 8,
            }),
            ..model(name, gib)
        };
        let two = [shaped("big", 1.9), shaped("small", 0.4)];
        // 1,9 GiB of weights and 0,44 GiB of context a slot.
        assert!((required_gib_with(&two[0], 1) - 2.69).abs() < 0.05);
        assert!((required_gib_with(&two[0], 4) - 4.0).abs() < 0.06);
        assert_eq!(
            choose_model_and_slots(&two, Accelerator::Dedicated(5.7), 32.0, 1.0, 4, true),
            Some((0, Placement::Gpu, 4)),
            "everything fits"
        );
        assert_eq!(
            choose_model_and_slots(&two, Accelerator::Dedicated(3.4), 32.0, 1.0, 4, true),
            Some((0, Placement::Gpu, 2)),
            "LOST THE ACCELERATOR if this is the processor: two slots fit beside the model"
        );
        assert_eq!(
            choose_model_and_slots(&two, Accelerator::Dedicated(3.4), 32.0, 1.0, 4, false),
            Some((1, Placement::Gpu, 4)),
            "the operator asked for four: the model that fits with four is the small one"
        );
        assert_eq!(
            choose_model_and_slots(&two, Accelerator::Dedicated(0.5), 32.0, 1.0, 4, true),
            Some((0, Placement::Cpu, 4)),
            "nothing fits on the accelerator: the processor, with what was asked"
        );
        assert_eq!(
            choose_model_and_slots(
                &[model("plain", 1.0)],
                Accelerator::Dedicated(2.0),
                32.0,
                1.0,
                4,
                true
            ),
            Some((0, Placement::Gpu, 4)),
            "a model that does not say its shape is judged by its file, as before"
        );
        let offline = serve_arguments(&[], "laptop", "m", 9001, None, false);
        assert!(!offline.contains(&"--gossip-host".to_owned()));
        assert!(
            !offline.contains(&"--modality".to_owned()),
            "a text cell declares nothing"
        );
    }

    #[test]
    fn a_draft_is_the_smallest_model_of_the_same_series() {
        let file = |name: &str, gib: f64| ModelFile {
            path: PathBuf::from(format!("/m/{name}.gguf")),
            name: name.to_owned(),
            gib,
            shape: None,
            projector: None,
        };
        assert_eq!(series("qwen2.5-3b-instruct"), "qwen2.5-instruct");
        assert_eq!(series("qwen2.5-0.5b-instruct"), "qwen2.5-instruct");
        assert_eq!(
            series("qwen2.5-coder-1.5b-instruct"),
            "qwen2.5-coder-instruct"
        );
        assert_eq!(series("smollm2-135m-instruct"), "smollm2-instruct");
        assert_eq!(
            series("granite-3.0-3b-a800m-instruct"),
            "granite-3.0-a800m-instruct",
            "a version and an active size are not a size"
        );
        let models = vec![
            file("qwen2.5-3b-instruct", 2.0),
            file("qwen2.5-0.5b-instruct", 0.46),
            file("qwen2.5-coder-0.5b-instruct", 0.46),
            file("qwen2.5-coder-1.5b-instruct", 1.04),
            file("llama-3.2-3b-instruct", 1.9),
            file("smollm2-135m-instruct", 0.1),
            file("smollm2-360m-instruct", 0.25),
        ];
        let draft = |target: &str| {
            let model = models.iter().find(|model| model.name == target).unwrap();
            draft_for(model, &models).map(|draft| draft.name)
        };
        assert_eq!(
            draft("qwen2.5-3b-instruct").as_deref(),
            Some("qwen2.5-0.5b-instruct")
        );
        assert_eq!(
            draft("qwen2.5-coder-1.5b-instruct").as_deref(),
            Some("qwen2.5-coder-0.5b-instruct"),
            "the coder's own series, not the general one"
        );
        assert_eq!(
            draft("smollm2-360m-instruct").as_deref(),
            Some("smollm2-135m-instruct")
        );
        assert_eq!(
            draft("llama-3.2-3b-instruct"),
            None,
            "no small llama: no speculation"
        );
        assert_eq!(
            draft("qwen2.5-0.5b-instruct"),
            None,
            "nothing smaller in its series"
        );
        assert_eq!(
            draft_arguments(Path::new("/m/d.gguf"), Placement::Gpu),
            vec![
                "--spec-draft-model",
                "/m/d.gguf",
                "--spec-type",
                "draft-simple",
                "--spec-draft-ngl",
                "99"
            ],
            "SILENT: given only the draft, the engine loads it and does not use it"
        );
        assert_eq!(
            draft_arguments(Path::new("/m/d.gguf"), Placement::Cpu)[5],
            "0"
        );
    }

    #[test]
    fn a_cell_on_the_neural_processor_starts_its_engine_with_the_model_and_the_device() {
        let arguments = openvino_engine_arguments(
            Path::new("/t/scripts/npu-cell.py"),
            Path::new("/m/ov/phi-3.5-mini"),
            "NPU",
            19060,
            "phi-3.5-mini",
        );
        assert_eq!(arguments[0], "/t/scripts/npu-cell.py");
        assert_eq!(
            arguments[1..5],
            ["--model", "/m/ov/phi-3.5-mini", "--device", "NPU"]
        );
        assert_eq!(
            arguments[5..9],
            ["--port", "19060", "--name", "phi-3.5-mini"]
        );
        assert!(
            arguments[10]
                .replace('\\', "/")
                .ends_with("/m/ov/cache-npu"),
            "COMPILED EVERY TIME: the model compiled for the device is not kept: {arguments:?}"
        );
        assert!(OWN_FLAGS_WITH_VALUE.contains(&"--device"));
    }

    #[test]
    fn the_cells_of_a_file_get_a_door_each_and_the_address_of_the_first() {
        let file: CellsFile = serde_json::from_str(
            r#"{ "cells": [
                { "name": "text", "up": ["--model", "/m/a.gguf"] },
                { "name": "far", "up": ["--cell", "remote", "--backend-endpoint",
                    "https://api.example.com/v1", "--backend-model", "some-model",
                    "--backend-key-env", "EXAMPLE_API_KEY", "--ingress", "127.0.0.1:9100"] }
            ] }"#,
        )
        .expect("the file is read");
        let common = ["--token".to_owned(), "secret".to_owned()];
        let first = cell_arguments(0, &file.cells[0], &common);
        assert_eq!(first[..3], ["up", "--model", "/m/a.gguf"]);
        assert!(first.windows(2).any(|pair| pair == ["--node-id", "text"]));
        assert!(
            first
                .windows(2)
                .any(|pair| pair == ["--ingress", "0.0.0.0:8080"])
        );
        assert!(
            !first.iter().any(|arg| arg == "--ingress-seed"),
            "the first cell has nobody to be told about: {first:?}"
        );
        assert_eq!(first[first.len() - 2..], ["--token", "secret"]);
        let second = cell_arguments(1, &file.cells[1], &common);
        assert!(
            second
                .windows(2)
                .any(|pair| pair == ["--ingress-seed", "http://127.0.0.1:8080"]),
            "TWO TISSUES: the second cell is not told where the first is: {second:?}"
        );
        assert!(
            second
                .windows(2)
                .any(|pair| pair == ["--listen", "127.0.0.1:17011"])
        );
        assert_eq!(
            second.iter().filter(|arg| *arg == "--ingress").count(),
            1,
            "what the file says for a cell wins: {second:?}"
        );
        assert_eq!(door_of(&second).as_deref(), Some("http://127.0.0.1:9100"));
        // Nothing of a service is in the program: its address and the name of the variable
        // that holds its key are read from the file.
        assert!(
            second
                .windows(2)
                .any(|pair| pair == ["--backend-key-env", "EXAMPLE_API_KEY"])
        );
    }

    #[test]
    fn the_process_that_learns_is_given_the_cells_own_file_and_its_own_door() {
        let arguments = learner_arguments(
            Path::new("/t/scripts/federated-cell.py"),
            Path::new("/data/mine.json"),
            Path::new("/home/.hecate/a-learning"),
            "http://127.0.0.1:8080",
            "20",
            "2",
        );
        assert_eq!(arguments[0], "/t/scripts/federated-cell.py");
        assert_eq!(arguments[1..3], ["--data", "/data/mine.json"]);
        assert_eq!(arguments[5..7], ["--node", "http://127.0.0.1:8080"]);
        assert_eq!(arguments[7..], ["--rounds", "20", "--passes", "2"]);
        for flag in ["--learn", "--learn-rounds", "--learn-passes"] {
            assert!(
                OWN_FLAGS_WITH_VALUE.contains(&flag),
                "PASSED ON: `serve` would be started with {flag}, which it does not know"
            );
        }
    }

    #[test]
    fn a_cell_that_carries_an_adapter_tells_its_engine_and_not_its_node() {
        assert_eq!(
            adapter_arguments(Path::new("/m/learnt.gguf")),
            ["--lora", "/m/learnt.gguf"]
        );
        assert!(
            OWN_FLAGS_WITH_VALUE.contains(&"--adapter"),
            "PASSED ON: `serve` would be started with a flag it does not know"
        );
    }

    /// The node finds the questions its cell was taught with on its own machine, and only
    /// there: beside the adapter, or in the file its cell learns from; a file its operator
    /// names, or `none`, and it looks for nothing.
    #[test]
    fn the_taught_questions_are_found_on_this_machine_unless_the_operator_said() {
        let directory =
            std::env::temp_dir().join(format!("hecate-taught-up-{}", std::process::id()));
        std::fs::create_dir_all(&directory).unwrap();
        let adapter = directory.join("merged.gguf");
        let beside = taught_beside(&adapter);
        assert_eq!(beside, directory.join("merged.gguf.taught.json"));
        let args = |list: &[&str]| list.iter().map(|arg| (*arg).to_owned()).collect::<Vec<_>>();
        // Nothing beside the adapter: nothing is told.
        let _ = std::fs::remove_file(&beside);
        assert_eq!(taught_by_itself(&args(&[]), Some(&adapter)), None);
        // No adapter and nothing learnt from: nothing is looked for.
        assert_eq!(taught_by_itself(&args(&[]), None), None);
        std::fs::write(&beside, r#"["What is valve A set to?"]"#).unwrap();
        assert_eq!(
            taught_by_itself(&args(&[]), Some(&adapter)),
            Some(beside.clone())
        );
        // The operator named a file, or said none: his word and nothing else.
        for said in ["none", "other.json"] {
            assert_eq!(
                taught_by_itself(&args(&["--taught-questions", said]), Some(&adapter)),
                None,
                "LOOKED FOR ANOTHER after the operator said {said:?}"
            );
        }
        // The file the cell learns from comes first, when it is a list of questions.
        let own = directory.join("own.json");
        std::fs::write(
            &own,
            r#"[{"question": "What is valve B set to?", "answer": "7"}]"#,
        )
        .unwrap();
        let own_text = own.to_string_lossy().into_owned();
        assert_eq!(
            taught_by_itself(&args(&["--learn", &own_text]), Some(&adapter)),
            Some(own.clone())
        );
        // A file to learn from that is not a list of questions is not taken for one, and
        // the node is not sent to another file instead.
        std::fs::write(&own, r#"{"not": "a list"}"#).unwrap();
        assert_eq!(
            taught_by_itself(&args(&["--learn", &own_text]), Some(&adapter)),
            None,
            "TOLD THE QUESTIONS OF ANOTHER FILE than the one its cell learns from"
        );
        assert!(beside.is_file());
        let _ = std::fs::remove_dir_all(&directory);
    }
}
