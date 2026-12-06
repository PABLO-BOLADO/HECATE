//! The tissue in the request path: recruit by role, ask in parallel, compose.
//!
//! The rules are pure functions in [`mesh_router::tissue`]. This module is the part that needs
//! the node: it reads which cells exist, asks them, replaces the ones that fail with the
//! reserve, and turns their proposals into one answer.
//!
//! # When a request takes this path
//!
//! When the caller asked **the tissue** and not a model, the node was started with `--tissue`,
//! the request has not been forwarded already, and at least two cells qualify. Everything else
//! takes the single-expert path that existed before. A request that names a model is never
//! widened: the caller asked for that model.
//!
//! # What the reply says
//!
//! Under `tissue`: which cells proposed and with which role, which were left out and why, how
//! the proposals grouped, which path produced the answer (`unanimous`, `majority`,
//! `synthesized`, `chosen`, `single_survivor`) and how many generations it cost. The cost is published because it is the
//! price of the tissue: an answer composed from four cells and reported as one generation would
//! be a measurement that flatters.

use std::sync::atomic::{AtomicU64, Ordering};
use std::time::Instant;

use mesh_router::tissue::{self, Agreement, Cell, CellRole, Proposal};
use mesh_router::{ExpertRouter, ExpertSelection, Query};
use serde_json::{Value, json};
use tracing::{info, warn};

use super::{
    COMPLETIONS_PATH, Endpoint, ForwardFuture, IngressState, PromptRequest, error_body,
    next_request_sequence, post_json, race_first, refused_the_request, resolve_skill, said_busy,
    said_refused, version_que_exige, wrote_nothing,
};

/// Upper bound of cells read from the registry for one request.
///
/// It bounds a loop, not the tissue: the width of the recruitment is
/// [`mesh_router::tissue::RecruitPolicy::width`]. A registry with more cells than this is a different scale of
/// problem and the reply says how many were considered.
pub const MAX_CELLS_CONSIDERED: usize = 256;

/// How the tissue answers a request that names no model.
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq)]
pub enum TissueMode {
    /// One expert answers, as before the tissue path existed.
    #[default]
    Off,
    /// The recruited cells propose; when they disagree, one proposal is chosen by weight.
    Choose,
    /// The recruited cells propose; when they disagree, the best-placed cell composes.
    Synthesize,
    /// The recruited cells propose; when they disagree, every one of them is shown what the
    /// others concluded and works the question out once more. If they then agree, or two
    /// families do, that is the answer; otherwise one of the first proposals is chosen.
    Reconcile,
}

impl TissueMode {
    /// Parses `off`, `choose`, `synthesize` or `reconcile`.
    ///
    /// # Errors
    /// A sentence for the operator when the text is none of the three.
    pub fn parse(raw: &str) -> Result<Self, String> {
        match raw.trim().to_ascii_lowercase().as_str() {
            "off" => Ok(Self::Off),
            "choose" => Ok(Self::Choose),
            "synthesize" | "synthesise" => Ok(Self::Synthesize),
            "reconcile" => Ok(Self::Reconcile),
            other => Err(format!(
                "--tissue {other:?} is not a mode: use `off`, `choose`, `synthesize` or `reconcile`"
            )),
        }
    }

    /// The name [`Self::parse`] reads back.
    #[must_use]
    pub const fn label(self) -> &'static str {
        match self {
            Self::Off => "off",
            Self::Choose => "choose",
            Self::Synthesize => "synthesize",
            Self::Reconcile => "reconcile",
        }
    }
}

/// What the answers of one cell have been worth to the tissue, on the questions somebody
/// checked ([`TissueLedger::record_worth`]).
#[derive(Debug, Default, Clone, Copy, PartialEq, Eq)]
pub struct Worth {
    /// Answers of the cell that were compared with a reference.
    pub proposed: u64,
    /// Of those, the ones that said what the tissue then answered.
    pub with_the_answer: u64,
    /// Of those, the ones without which the other answers did not settle on it by themselves,
    /// where the tissue was right. Counted only where the tissue answered by the agreement of
    /// three answers or more: with fewer, or when the answer came another way (the record of
    /// the cells, the cells asked again, a program), taking one answer away says nothing of
    /// what it was worth, and nothing is counted (two outside reviews, report 23.74).
    pub tipped_right: u64,
    /// The same, where the tissue was wrong.
    pub tipped_wrong: u64,
    /// Answers of the cell that were right where the tissue answered something else.
    pub right_and_not_taken: u64,
    /// Questions on which the other answers, with this one taken away and no cell asked
    /// again, settled on the right answer.
    pub without_right: u64,
    /// The same, where they settled on a wrong one.
    pub without_wrong: u64,
    /// The same, where they settled on nothing: the tissue would have had to choose between
    /// them or ask again, and what it would then have answered is not known here.
    pub without_unsettled: u64,
    /// Questions the tissue had right where the others alone did not settle on the right
    /// answer: what asking this cell may have gained.
    pub changed_to_right: u64,
    /// Questions the tissue had wrong where the others alone settled on the right answer:
    /// what asking this cell lost.
    pub changed_to_wrong: u64,
}

/// One checked answer of a cell, as [`TissueLedger::record_worth`] counts it.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Checked {
    /// What the answer said beside the tissue's.
    pub said: Said,
    /// Whether the tissue was right.
    pub tissue_right: bool,
    /// What the other answers settled on without this one and with no cell asked again:
    /// the right answer, a wrong one, or nothing.
    pub without: Option<bool>,
}

/// What one checked answer of a cell said, beside what the tissue answered.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Said {
    /// What the tissue answered. `pivotal` says whether the other answers did not settle on
    /// it without this one; `None` where that cannot be said (see [`Worth::tipped_right`]).
    TheAnswer { pivotal: Option<bool> },
    /// Something else; `right` when it was the reference.
    Another { right: bool },
}

/// What the tissue path has done since the node started. Published under `/health`.
#[derive(Debug, Default)]
pub struct TissueLedger {
    /// What the answers of each cell have been worth ([`Worth`]), by node, model and kind of
    /// question: a cell that is worth asking about one kind of thing is not for that worth
    /// asking about another. Nothing
    /// reads it to decide whom to ask: it is kept so that a rule that weighs what a cell
    /// costs against what it gives has something measured to stand on (report, 23.72).
    pub worth: std::sync::Mutex<std::collections::BTreeMap<(String, String, String), Worth>>,
    /// Requests that took the tissue path.
    pub requests: AtomicU64,
    /// Answered because every proposal coincided.
    pub unanimous: AtomicU64,
    /// Answered with the proposal that two independent families stood behind.
    pub majority: AtomicU64,
    /// Answered by a cell that composed the proposals.
    pub synthesized: AtomicU64,
    /// Answered after the cells that disagreed saw each other's conclusions and came to agree.
    pub reconciled: AtomicU64,
    /// Answered by choosing one proposal by weight.
    pub chosen: AtomicU64,
    /// Answered with the proposal a program, written by a cell and run, came to.
    pub computed: AtomicU64,
    /// Answered by the only cell that produced text.
    pub single_survivor: AtomicU64,
    /// No cell produced text.
    pub unanswered: AtomicU64,
    /// Generations paid: proposals plus syntheses.
    pub generations: AtomicU64,
    /// Proposers that failed or answered nothing.
    pub proposer_failures: AtomicU64,
    /// Reserve cells called up, to replace a failure or to settle a disagreement.
    pub reserve_called: AtomicU64,
    /// Requests in which the reserve was called because the active cells could not settle.
    pub reserve_on_disagreement: AtomicU64,
    /// Requests put to one cell because the tissue was busy (`--tissue-spread-after`).
    pub spread_under_load: AtomicU64,
    /// Requests in which what one cell held was handed to the cells that did the rest
    /// (`--tissue-relay on`).
    pub relayed: AtomicU64,
    /// Requests whose one cell doubted its answer: every one of them, whatever was done
    /// next. The answer goes back marked as doubted.
    pub doubted: AtomicU64,
    /// Of those, the ones in which the cells that were held were asked too
    /// (`--tissue-doubt-asks held`, the default).
    pub doubt_asked_held: AtomicU64,
    /// Cells that were asked and not waited for, because the answer was decided without them.
    pub not_waited_for: AtomicU64,
    /// Requests the tissue has in hand right now.
    pub in_hand: AtomicU64,
    /// Whose turn it is when a request is put to one cell.
    pub turn: AtomicU64,
    /// How many requests each cell has in hand because this node put them to it alone.
    pub busy: std::sync::Mutex<std::collections::BTreeMap<String, u64>>,
    /// The cells that have failed several times in a row ([`mesh_orchestrator::CellFailover`]):
    /// they are not asked first again until they answer.
    pub fallen: std::sync::Mutex<mesh_orchestrator::CellFailover>,
    /// Cells told to stop because the tissue no longer waited for their answer.
    pub released: AtomicU64,
    /// By cell: how many waits in a row ran out with the cell still silent, and how many
    /// rounds have gone by since it was last waited for to the end
    /// ([`Self::held_for_the_late`]).
    pub late: std::sync::Mutex<std::collections::BTreeMap<String, (u32, u32)>>,
    /// Rounds that were not held for a cell that is late again and again.
    pub not_held_for_the_late: AtomicU64,
    /// Questions that were, whole, one a cell was taught, and were answered by that cell
    /// alone ([`IngressState::holder_of_the_whole`]).
    pub taught_whole: AtomicU64,
    /// Times another node was asked whether a question is, whole, one its cell was taught
    /// ([`super::PromptRequest::held_whole`]): a call over the network with no generation,
    /// paid by a question taken for a niche of facts whose specialist is on another node.
    pub taught_whole_asked: AtomicU64,
    /// The tokens each cell has generated for the tissue and in how many answers: what an
    /// answer of that cell costs.
    pub tokens: std::sync::Mutex<std::collections::BTreeMap<String, (f64, u64)>>,
    /// What each cell is estimated to be worth in each dimension of a question (reasoning,
    /// code, debugging, use of tools), from its checked answers, with how sure the estimate is
    /// ([`mesh_router::DimensionPosteriors`]). Keyed by node and model.
    pub by_dimension: std::sync::Mutex<
        std::collections::BTreeMap<(String, String), mesh_router::DimensionPosteriors>,
    >,
    /// Two cells head to head, by what the question asks for: how often the second was right
    /// where the first was wrong, and the other way round ([`mesh_router::Evidencia`]). Kept for
    /// the pair in the order of their names.
    pub duels: std::sync::Mutex<
        std::collections::BTreeMap<
            (mesh_router::Dimension, String, String),
            mesh_router::Evidencia,
        >,
    >,
    /// Two cells that looked again and came to agree: how often the second kept its answer
    /// and the first came over to it, and the other way round. Nobody checked those answers;
    /// it is what one cell made of the other's working once it had read it. Kept as the duels
    /// are, and apart from them ([`Self::record_yield`]).
    pub yields: std::sync::Mutex<
        std::collections::BTreeMap<
            (mesh_router::Dimension, String, String),
            mesh_router::Evidencia,
        >,
    >,
    /// The programs each cell wrote when asked for one: how many, and how many of them ran and
    /// printed one, and only one, of the answers the cells had given. Nobody checked those
    /// answers; it says which cell writes programs that come to something, which is not the
    /// cell that answers best ([`Self::record_program`]). Keyed by the node and the model it
    /// serves, and kept in the memory file with what was checked: a node started again asked
    /// the cell that answers best, which on bank 23 wrote no program on 43 tasks of 44.
    pub programs: std::sync::Mutex<std::collections::BTreeMap<(String, String), (u64, u64)>>,
    /// How long each cell usually takes to answer a request it was given alone, in seconds,
    /// smoothed. It is what a cell that has gone silent is compared with when no other cell
    /// was asked the same question.
    pub pace: std::sync::Mutex<std::collections::BTreeMap<String, f64>>,
    /// Cells that were asked alone and said nothing for several times their usual pace.
    pub silent: AtomicU64,
    /// Questions whose kind the fastest cell said, instead of the list of keywords.
    pub classified_by_cell: AtomicU64,
    /// The confidence each cell's engine gave its last answers, by cell: what "unsure" means
    /// for that cell. Bounded to [`SURENESS_KEPT`] answers a cell.
    pub sureness:
        std::sync::Mutex<std::collections::BTreeMap<String, std::collections::VecDeque<f32>>>,
    /// The model each cell's confidences in [`Self::sureness`] were of, by cell. What is low
    /// for one model says nothing of another: a cell that comes back serving another model
    /// starts with none. Locked before `sureness` wherever both are.
    pub sureness_model: std::sync::Mutex<std::collections::BTreeMap<String, String>>,
    /// What is known of each cell from answers that were checked against a reference, by
    /// `(node, model, niche)`. The niche `""` is every task, whatever its niche.
    ///
    /// The model is part of the key because the answers were the model's: a node that comes
    /// back serving another model is a cell nobody has checked, and it used to inherit the
    /// record of the model it replaced.
    pub checked: std::sync::Mutex<std::collections::BTreeMap<CellAndNiche, tissue::Checked>>,
    /// What pairs of models did on the tasks both answered and somebody checked: which make
    /// the same mistakes, and which is right where the other is wrong
    /// ([`tissue::SeenTogether`]). It is what says which cells are one voice; no name does.
    pub seen: std::sync::Mutex<tissue::SeenOfPairs>,
    /// Where what was checked is kept between runs (`--tissue-memory`). `None`: it is forgotten
    /// when the node stops.
    pub memory: Option<std::path::PathBuf>,
    /// A write of the memory file is waiting to be made ([`Self::remember_soon`]).
    pub to_write: std::sync::atomic::AtomicBool,
}

/// How long what was learnt may wait before it is written to the memory file.
///
/// A request that taught the tissue wrote the whole file before it answered, up to twice,
/// and a node asked ten questions at once wrote it twenty times. One write now carries
/// everything learnt in this long. A node killed inside it loses what it learnt in it, and
/// nothing older: the file is still written beside itself and renamed.
pub const REMEMBER_WITHIN: std::time::Duration = std::time::Duration::from_millis(250);

/// Waits in a row that have to run out with a cell still silent before a round is no longer
/// held for it ([`TissueLedger::held_for_the_late`]).
pub const LATE_AFTER: u32 = 5;

/// One round in this many, a cell that is late is waited for as any other.
pub const LATE_PROBE_EVERY: u32 = 20;

/// Families that have to have answered before a round stops waiting for a late cell.
///
/// It was two: with one, the late cell may be the only other voice. Measured on 2026-11-24
/// (report 23.23) on a tissue of one family and a late cell: held for it ten seconds a task,
/// the tissue was right on the same 118 tasks of 160, one by one, as when it was not, and
/// took 1 810 s where 772 were enough. A voice that does not come in five waits in a row is
/// not a voice the round can count on; one round in twenty still finds out whether it has
/// become one.
pub const FAMILIES_BEFORE_NOT_HOLDING: usize = 1;

/// How a set of cells is asked: with what room, and how long each kind of silence is borne.
#[derive(Debug, Clone)]
struct Asking {
    /// Upper bound of new tokens for each cell.
    max_tokens: u32,
    /// When the request started, for the times each cell reports.
    started: Instant,
    /// The least the others are waited for once one has answered. `None`: every cell is
    /// waited for, as in an examination.
    patience: Option<std::time::Duration>,
    /// How long a cell asked alone is waited for. `None`: it is not alone.
    alone_for: Option<std::time::Duration>,
    /// What is known of the cells, by their index.
    known: Known,
    /// Where the pieces of the answer go as they are written, when one cell of this node is
    /// asked alone and the caller reads a stream ([`IngressState::written_as_it_is`]).
    /// `None`: the answers arrive whole.
    written: Option<tokio::sync::mpsc::UnboundedSender<String>>,
}

/// What one cell writes that may still be replaced, on its way to the caller as steps.
struct Shown {
    /// The pieces, as the engine writes them.
    written: tokio::sync::mpsc::UnboundedReceiver<String>,
    /// Where the steps of the request go.
    progress: tokio::sync::mpsc::UnboundedSender<Value>,
    /// The cell that writes.
    cell: String,
    /// Which asking this is: no two have the same number on a node.
    attempt: u64,
}

impl Shown {
    /// Passes every piece on, in order, until nobody can write another.
    async fn forward(shown: Option<Self>) {
        let Some(mut shown) = shown else {
            return;
        };
        let mut piece: u64 = 0;
        while let Some(text) = shown.written.recv().await {
            // A caller that stopped reading is not an error of the tissue.
            let _ = shown.progress.send(json!({
                "writing": {
                    "cell": shown.cell,
                    "attempt": shown.attempt,
                    "piece": piece,
                    "text": text,
                },
            }));
            piece += 1;
        }
    }
}

/// What a wait knows of the cells it may be asked about.
#[derive(Debug, Clone, Default)]
struct Known {
    /// The record of each cell that has one: an answer of a poor cell does not start the wait
    /// for a clearly better one ([`tissue::starts_the_wait`]).
    records: Vec<(usize, f32)>,
    /// The voice of every cell, in the order of the cells ([`tissue::voice`]).
    families: Vec<String>,
}

/// What is known of the cells, as [`Asking`] carries it.
/// How much better at the kind of work a question asks for a cell that cannot hold what the
/// question needs has to be, than the best that can, for the tissue to hand one's output to
/// the other. Both figures are shares of checked answers that were right.
const RELAY_MARGIN: f32 = 0.25;

/// The key a cell's checked answers to questions asked in words alone are kept under: no
/// picture and no kind of answer but text. It is what the relay compares where the kind of
/// work was checked too little.
const IN_WORDS: &str = "input:words";

/// The key under which what was checked of a cell is kept for a kind of question, by what
/// the question carries and what it wants back: words alone ([`IN_WORDS`]), a picture, or
/// an answer that is not text (a mask, a vector, an action).
///
/// # Why it exists
///
/// A cell's place for a question was read from its record in the niche of the question or,
/// failing that, from its record over **everything**. A cell that reads pictures is asked
/// questions in words when a tissue is examined, gets them wrong, and that was held against
/// it on the questions it is for: a cell nobody had checked, added while the tissue ran,
/// stood before it and took every question about a picture (report 23.85). What a cell did
/// with one kind of input says nothing of another. The record over everything is still
/// kept and shown; it no longer orders anything.
fn carried_key(with_a_picture: bool, wants: Option<&str>) -> String {
    match wants {
        Some(kind) => format!("wants:{kind}"),
        None if with_a_picture => "input:vision".to_owned(),
        None => IN_WORDS.to_owned(),
    }
}

/// Whether a question that is answered whole already carries what its holder gave.
#[derive(Clone, Copy)]
enum HandedOn<'a> {
    /// It is the question as it was asked.
    No,
    /// It was handed on, from the specialist of this niche when the holder held by its niche.
    From(Option<&'a str>),
    /// It is, whole, a question this cell (node and model) was taught: the cell is asked
    /// alone and what it says stands ([`IngressState::holder_of_the_whole`]).
    Whole(&'a str, &'a str),
}

impl<'a> HandedOn<'a> {
    /// The niche the question must not be taken for again.
    fn holder_niche(self) -> Option<&'a str> {
        match self {
            Self::No | Self::Whole(..) => None,
            Self::From(niche) => niche,
        }
    }
}

/// A question that is handed on: who is asked for what it holds, and why.
struct Handing {
    selection: ExpertSelection,
    holder: Value,
    /// It reads what the question carries (`true`), or is the specialist of its niche.
    by_reading: bool,
    /// The niche it is the specialist of, when that is why it holds.
    niche: Option<String>,
    kind: String,
    of_holders: f32,
    of_others: f32,
}

fn known_of(cells: &[Cell]) -> Known {
    Known {
        records: cells
            .iter()
            .enumerate()
            .filter_map(|(index, cell)| Some((index, cell.competence?)))
            .collect(),
        families: cells
            .iter()
            .map(|cell| tissue::voice(cell).to_owned())
            .collect(),
    }
}

/// How many of a cell's last confidences are kept to know what is low for it.
pub const SURENESS_KEPT: usize = 256;

/// Fewest confidences of a cell before "low for this cell" means anything.
pub const SURENESS_NEEDED: usize = 20;

/// The confidence under which an answer falls in the least sure `share` of `history`, once
/// there is enough of it to say.
fn low_for(history: &std::collections::VecDeque<f32>, share: f64) -> Option<f32> {
    if share <= 0.0 || history.len() < SURENESS_NEEDED {
        return None;
    }
    // The threshold under which at most `share` of the cell's answers fall. It is the rule the
    // router's cascade already had (`hybrid_policy`), written once and used here: what is asked
    // of it is the same, how much of the work may be paid for twice.
    let confidences: Vec<f64> = history.iter().copied().map(f64::from).collect();
    #[allow(clippy::cast_possible_truncation)]
    mesh_router::hybrid_policy::umbral_por_cuantil(&confidences, share).map(|low| low as f32)
}

/// One request a cell was given alone: counted against the cell until it is dropped.
struct GivenTo<'a> {
    ledger: &'a TissueLedger,
    node: String,
}

impl<'a> GivenTo<'a> {
    fn new(ledger: &'a TissueLedger, node: &str) -> Self {
        *ledger
            .busy
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .entry(node.to_owned())
            .or_default() += 1;
        Self {
            ledger,
            node: node.to_owned(),
        }
    }
}

impl Drop for GivenTo<'_> {
    fn drop(&mut self) {
        let mut busy = self
            .ledger
            .busy
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        if let Some(count) = busy.get_mut(&self.node) {
            *count = count.saturating_sub(1);
            if *count == 0 {
                busy.remove(&self.node);
            }
        }
    }
}

/// One request the tissue has in hand: counted on entering, discounted when dropped.
struct InHand<'a> {
    counter: &'a AtomicU64,
    /// How many the tissue has in hand, this one included.
    count: u64,
}

impl<'a> InHand<'a> {
    fn enter(counter: &'a AtomicU64) -> Self {
        let count = counter.fetch_add(1, Ordering::Relaxed) + 1;
        Self { counter, count }
    }
}

impl Drop for InHand<'_> {
    fn drop(&mut self) {
        self.counter.fetch_sub(1, Ordering::Relaxed);
    }
}

/// A cell and a niche: the node, the model it serves, and the niche (`""`: every task).
pub type CellAndNiche = (String, String, String);

/// One row of the file a tissue keeps what it learnt in.
#[derive(Debug, serde::Serialize, serde::Deserialize)]
struct Remembered {
    node: String,
    /// The model the answers were of. A row written before this field existed has none, and
    /// matches no cell: it is not known which model it was about.
    #[serde(default)]
    model: String,
    #[serde(default)]
    niche: String,
    checked: u32,
    right: u32,
}

/// The file a tissue keeps what it learnt in.
#[derive(Debug, Default, serde::Serialize, serde::Deserialize)]
struct Memory {
    /// Version of this file's shape.
    version: u32,
    cells: Vec<Remembered>,
    /// What was seen of pairs of models. A file written before this existed has none.
    #[serde(default)]
    pairs: Vec<RememberedPair>,
    /// Who came over to whom after a second look. A file written before this existed has none.
    #[serde(default)]
    yields: Vec<RememberedYield>,
    /// The programs each cell wrote. A file written before this existed has none.
    #[serde(default)]
    programs: Vec<RememberedPrograms>,
    /// The confidences each cell gave. A file written before this existed has none.
    #[serde(default)]
    sureness: Vec<RememberedSureness>,
}

/// One row of the confidences a cell gave its last answers ([`TissueLedger::doubts`]).
#[derive(Debug, serde::Serialize, serde::Deserialize)]
struct RememberedSureness {
    node: String,
    /// The model they were of. A row without one matches no cell.
    #[serde(default)]
    model: String,
    /// The last of them, the oldest first; at most [`SURENESS_KEPT`] are read back.
    confidences: Vec<f32>,
}

/// One row of the programs a cell wrote ([`TissueLedger::record_program`]).
#[derive(Debug, serde::Serialize, serde::Deserialize)]
struct RememberedPrograms {
    node: String,
    model: String,
    written: u64,
    /// How many of them ran and printed one, and only one, of the answers given.
    pointed: u64,
}

/// One row of who came over to whom ([`TissueLedger::record_yield`]).
#[derive(Debug, serde::Serialize, serde::Deserialize)]
struct RememberedYield {
    asks_for: mesh_router::Dimension,
    first: String,
    second: String,
    /// The first kept its answer and the second came over to it.
    first_kept: usize,
    /// The second kept its answer and the first came over to it.
    second_kept: usize,
}

/// One row of what was seen of a pair of models ([`tissue::SeenTogether`]).
#[derive(Debug, serde::Serialize, serde::Deserialize)]
struct RememberedPair {
    first: String,
    second: String,
    first_wrong: u32,
    second_right: u32,
    same_mistake: u32,
}

impl TissueLedger {
    /// The position, among `proposers`, of the cell with the fewest requests in hand; by turn
    /// among those that tie.
    fn least_busy(&self, cells: &[Cell], proposers: &[usize]) -> usize {
        let turn = usize::try_from(self.turn.fetch_add(1, Ordering::Relaxed)).unwrap_or(0);
        let count = proposers.len();
        let busy = self
            .busy
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        (0..count)
            .map(|offset| (turn + offset) % count)
            .min_by_key(|position| {
                cells
                    .get(proposers[*position])
                    .and_then(|cell| busy.get(&cell.node))
                    .copied()
                    .unwrap_or(0)
            })
            .unwrap_or(0)
    }

    fn add(counter: &AtomicU64, amount: u64) {
        counter.fetch_add(amount, Ordering::Relaxed);
    }

    /// A ledger that remembers what it learns in `memory`, starting from what the file holds.
    ///
    /// # Why it exists
    ///
    /// What a tissue knows of its cells costs checked answers to learn, and it lived in the
    /// memory of the process: a node that restarted was back to knowing nothing, took the first
    /// cell recruited when its cells disagreed, and had to be taught again.
    ///
    /// # Errors
    /// A sentence for the operator when the file exists and cannot be read or is not such a
    /// file. A file that does not exist yet is an empty memory, not an error.
    pub fn remembering(memory: std::path::PathBuf) -> Result<Self, String> {
        let mut table = std::collections::BTreeMap::new();
        let mut seen = tissue::SeenOfPairs::new();
        let mut yields = std::collections::BTreeMap::new();
        let mut programs = std::collections::BTreeMap::new();
        let mut sureness = std::collections::BTreeMap::new();
        let mut sureness_model = std::collections::BTreeMap::new();
        match std::fs::read_to_string(&memory) {
            Ok(text) => {
                let stored: Memory = serde_json::from_str(&text)
                    .map_err(|error| format!("--tissue-memory {}: {error}", memory.display()))?;
                for row in stored.cells {
                    table.insert(
                        (row.node, row.model, row.niche),
                        tissue::Checked {
                            asked: row.checked,
                            right: row.right.min(row.checked),
                        },
                    );
                }
                for row in stored.pairs {
                    seen.insert(
                        (row.first, row.second),
                        tissue::SeenTogether {
                            first_wrong: row.first_wrong,
                            second_right: row.second_right.min(row.first_wrong),
                            same_mistake: row.same_mistake.min(row.first_wrong),
                        },
                    );
                }
                for row in stored.yields {
                    yields.insert(
                        (row.asks_for, row.first, row.second),
                        mesh_router::Evidencia {
                            aciertos: row.second_kept,
                            empates: 0,
                            fallos: row.first_kept,
                        },
                    );
                }
                for row in stored.programs {
                    programs.insert(
                        (row.node, row.model),
                        (row.written, row.pointed.min(row.written)),
                    );
                }
                for row in stored.sureness {
                    // What is not a number is not a confidence; no more than are kept in
                    // memory are read, the last ones.
                    let given: Vec<f32> = row
                        .confidences
                        .into_iter()
                        .filter(|confidence| confidence.is_finite())
                        .collect();
                    let from = given.len().saturating_sub(SURENESS_KEPT);
                    let kept: std::collections::VecDeque<f32> =
                        given.into_iter().skip(from).collect();
                    if row.model.is_empty() || kept.is_empty() {
                        continue;
                    }
                    sureness_model.insert(row.node.clone(), row.model);
                    sureness.insert(row.node, kept);
                }
            }
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => {}
            Err(error) => return Err(format!("--tissue-memory {}: {error}", memory.display())),
        }
        Ok(Self {
            checked: std::sync::Mutex::new(table),
            seen: std::sync::Mutex::new(seen),
            yields: std::sync::Mutex::new(yields),
            programs: std::sync::Mutex::new(programs),
            sureness: std::sync::Mutex::new(sureness),
            sureness_model: std::sync::Mutex::new(sureness_model),
            memory: Some(memory),
            ..Self::default()
        })
    }

    /// Has the memory file written within [`REMEMBER_WITHIN`], without waiting for it.
    ///
    /// Any number of requests that teach the tissue in that time are one write: the first
    /// asks for it, the others find it asked for.
    pub fn remember_soon(self: &std::sync::Arc<Self>) {
        if self.memory.is_none() || self.to_write.swap(true, Ordering::AcqRel) {
            return;
        }
        let ledger = std::sync::Arc::clone(self);
        tokio::spawn(async move {
            tokio::time::sleep(REMEMBER_WITHIN).await;
            // Cleared before the write: what is learnt while it is written asks for another.
            ledger.to_write.store(false, Ordering::Release);
            let _ = tokio::task::spawn_blocking(move || ledger.remember()).await;
        });
    }

    /// Writes what was checked to the memory file, if there is one.
    ///
    /// The file is written beside itself and renamed over, so that a node killed half-way leaves
    /// the previous memory and not half of the new one. A failure is logged and not returned:
    /// the request that taught the tissue was still served.
    pub fn remember(&self) {
        let Some(path) = self.memory.as_ref() else {
            return;
        };
        // One writer at a time, from reading what is known to renaming the file: two requests
        // that taught the tissue at once wrote the same file beside it, and the older of the
        // two could be the one renamed over.
        static ONE_WRITER: std::sync::Mutex<()> = std::sync::Mutex::new(());
        let _writing = ONE_WRITER
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        let stored = Memory {
            version: 1,
            cells: self
                .checked
                .lock()
                .unwrap_or_else(std::sync::PoisonError::into_inner)
                .iter()
                .map(|((node, model, niche), counts)| Remembered {
                    node: node.clone(),
                    model: model.clone(),
                    niche: niche.clone(),
                    checked: counts.asked,
                    right: counts.right,
                })
                .collect(),
            pairs: self
                .seen
                .lock()
                .unwrap_or_else(std::sync::PoisonError::into_inner)
                .iter()
                .map(|((first, second), pair)| RememberedPair {
                    first: first.clone(),
                    second: second.clone(),
                    first_wrong: pair.first_wrong,
                    second_right: pair.second_right,
                    same_mistake: pair.same_mistake,
                })
                .collect(),
            yields: self
                .yields
                .lock()
                .unwrap_or_else(std::sync::PoisonError::into_inner)
                .iter()
                .map(|((asks_for, first, second), seen)| RememberedYield {
                    asks_for: *asks_for,
                    first: first.clone(),
                    second: second.clone(),
                    first_kept: seen.fallos,
                    second_kept: seen.aciertos,
                })
                .collect(),
            programs: self
                .programs
                .lock()
                .unwrap_or_else(std::sync::PoisonError::into_inner)
                .iter()
                .map(|((node, model), (written, pointed))| RememberedPrograms {
                    node: node.clone(),
                    model: model.clone(),
                    written: *written,
                    pointed: *pointed,
                })
                .collect(),
            sureness: {
                let models = self
                    .sureness_model
                    .lock()
                    .unwrap_or_else(std::sync::PoisonError::into_inner);
                let sureness = self
                    .sureness
                    .lock()
                    .unwrap_or_else(std::sync::PoisonError::into_inner);
                sureness
                    .iter()
                    .filter_map(|(node, history)| {
                        Some(RememberedSureness {
                            node: node.clone(),
                            model: models.get(node)?.clone(),
                            confidences: history.iter().copied().collect(),
                        })
                    })
                    .collect()
            },
        };
        let written = serde_json::to_string_pretty(&stored)
            .map_err(|error| error.to_string())
            .and_then(|text| {
                if let Some(directory) = path.parent().filter(|d| !d.as_os_str().is_empty()) {
                    std::fs::create_dir_all(directory).map_err(|error| error.to_string())?;
                }
                let beside = path.with_extension("tmp");
                std::fs::write(&beside, text).map_err(|error| error.to_string())?;
                std::fs::rename(&beside, path).map_err(|error| error.to_string())
            });
        if let Err(error) = written {
            warn!(path = %path.display(), %error, "what the tissue learnt could not be written");
        }
    }

    /// Whether `confidence` is doubtful **for the cell that gave it**, and notes it.
    ///
    /// # Why it is relative to the cell
    ///
    /// The engine's confidence in what it wrote is a number between zero and one, and each
    /// model uses its own stretch of that range: measured on 200 worked tasks, one model's
    /// right answers had a median of 0,85 and another's of 0,94. A fixed threshold either never
    /// fires for the second or fires on most of the first. What carries over from model to
    /// model is the rank: for **both**, the least sure fifth of their own answers were wrong in
    /// 68 % of the cases, against 32 % and 37 % overall.
    ///
    /// So an answer is doubtful when its confidence falls in the cell's own least sure `share`.
    /// Until the cell has given [`SURENESS_NEEDED`] answers there is nothing to rank against
    /// and the fixed threshold `absolute` is used.
    ///
    /// # Why it takes the model
    ///
    /// The confidences are of a model. They are kept in the tissue's file with the checked
    /// answers (a node that restarted knew which cell to ask and had forgotten what unsure
    /// means for each, back to the fixed threshold), and a cell that comes back under the
    /// same name with another model is one that has said nothing yet.
    pub fn doubts(
        &self,
        node: &str,
        model: &str,
        confidence: f32,
        share: f64,
        absolute: f64,
    ) -> bool {
        let mut models = self
            .sureness_model
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        let mut sureness = self
            .sureness
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        if models.get(node).map(String::as_str) != Some(model) {
            sureness.remove(node);
            models.insert(node.to_owned(), model.to_owned());
        }
        let history = sureness.entry(node.to_owned()).or_default();
        let doubtful = match low_for(history, share) {
            Some(low) => {
                mesh_router::hybrid_policy::debe_escalar(f64::from(confidence), f64::from(low))
            }
            None => mesh_router::hybrid_policy::debe_escalar(f64::from(confidence), absolute),
        };
        if history.len() == SURENESS_KEPT {
            history.pop_front();
        }
        history.push_back(confidence);
        doubtful
    }

    /// What is known of each cell's confidence: how many of its answers are kept and under
    /// what an answer of its is doubtful (`null` while there are too few to say). Published so
    /// that whoever runs the tissue can see why a cell was or was not left alone.
    #[must_use]
    pub fn sureness_to_json(&self, share: f64) -> Value {
        let sureness = self
            .sureness
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        Value::Object(
            sureness
                .iter()
                .map(|(node, history)| {
                    let low = low_for(history, share);
                    (
                        node.clone(),
                        json!({ "answers": history.len(), "doubtful_under": low }),
                    )
                })
                .collect(),
        )
    }

    /// How long a cell asked alone is waited for: several times what it usually takes, and
    /// never less than `least`. A cell with no record yet is given four times `least`: nothing
    /// is known of its pace, and a first answer that is slow is not a silence.
    #[must_use]
    pub fn wait_alone(&self, node: &str, least: std::time::Duration) -> std::time::Duration {
        let usual = self
            .pace
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .get(node)
            .copied();
        match usual {
            Some(seconds) => std::time::Duration::from_secs_f64(
                seconds * f64::from(super::TISSUE_PATIENCE_FACTOR),
            )
            .max(least),
            None => least * 4,
        }
    }

    /// Notes how long `node` took to answer a request it was given alone.
    pub fn record_pace(&self, node: &str, took: std::time::Duration) {
        let mut pace = self
            .pace
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        let seconds = took.as_secs_f64();
        pace.entry(node.to_owned())
            .and_modify(|usual| *usual = 0.7 * *usual + 0.3 * seconds)
            .or_insert(seconds);
    }

    /// Counts one proposal of the cell `node` serving `model` that was compared with a
    /// reference, under the niche of the task and under "every task".
    pub fn record_checked(&self, node: &str, model: &str, niche: Option<&str>, was_right: bool) {
        let mut checked = self
            .checked
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        for key in [Some(""), niche].into_iter().flatten() {
            checked
                .entry((node.to_owned(), model.to_owned(), key.to_owned()))
                .or_default()
                .record(was_right);
        }
    }

    /// Counts what one checked answer of the cell `node` serving `model` was worth on a
    /// question of `kind`: what it said beside the tissue's answer, whether the tissue was
    /// right, and what the other answers settled on without it ([`Checked`]).
    pub fn record_worth(&self, (node, model): (&str, &str), kind: &str, checked: Checked) {
        let Checked {
            said,
            tissue_right,
            without,
        } = checked;
        let mut worth = self
            .worth
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        let of = worth
            .entry((node.to_owned(), model.to_owned(), kind.to_owned()))
            .or_default();
        of.proposed += 1;
        match without {
            Some(true) => of.without_right += 1,
            Some(false) => of.without_wrong += 1,
            None => of.without_unsettled += 1,
        }
        // The two that a rule on cost would read: counted together with what the tissue did,
        // since the sums above cannot be taken apart afterwards (two outside reviews).
        of.changed_to_right += u64::from(tissue_right && without != Some(true));
        of.changed_to_wrong += u64::from(!tissue_right && without == Some(true));
        match said {
            Said::TheAnswer { pivotal } => {
                of.with_the_answer += 1;
                if pivotal == Some(true) {
                    if tissue_right {
                        of.tipped_right += 1;
                    } else {
                        of.tipped_wrong += 1;
                    }
                }
            }
            Said::Another { right } => {
                if right {
                    of.right_and_not_taken += 1;
                }
            }
        }
    }

    /// What the answers of each cell have been worth, with how long the cell usually takes
    /// when that is known.
    #[must_use]
    pub fn worth_to_json(&self) -> Value {
        // Each is copied and let go: nothing here holds one lock while it takes the other.
        let worth = self
            .worth
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .clone();
        let pace = self
            .pace
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .clone();
        Value::Array(
            worth
                .iter()
                .map(|((node, model, kind), of)| {
                    json!({
                        "node": node,
                        "model": model,
                        "kind": kind,
                        "proposed": of.proposed,
                        "with_the_answer": of.with_the_answer,
                        "tipped_right": of.tipped_right,
                        "tipped_wrong": of.tipped_wrong,
                        "right_and_not_taken": of.right_and_not_taken,
                        "without_right": of.without_right,
                        "without_wrong": of.without_wrong,
                        "without_unsettled": of.without_unsettled,
                        "changed_to_right": of.changed_to_right,
                        "changed_to_wrong": of.changed_to_wrong,
                        "usual_seconds": pace.get(node),
                    })
                })
                .collect(),
        )
    }

    /// Counts one task two models both answered and somebody checked, on which `first` was
    /// wrong: whether `second` was right there, and whether it wrote the same answer.
    pub fn record_seen_together(
        &self,
        first: &str,
        second: &str,
        second_was_right: bool,
        same_answer: bool,
    ) {
        self.seen
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .entry((first.to_owned(), second.to_owned()))
            .or_default()
            .record(second_was_right, same_answer);
    }

    /// What was seen of pairs of models, as it is published: one row a pair and a side.
    #[must_use]
    pub fn seen_to_json(&self) -> Value {
        Value::Array(
            self.seen
                .lock()
                .unwrap_or_else(std::sync::PoisonError::into_inner)
                .iter()
                .map(|((first, second), pair)| {
                    json!({
                        "first": first,
                        "second": second,
                        "first_wrong": pair.first_wrong,
                        "second_right": pair.second_right,
                        "same_mistake": pair.same_mistake,
                        "same_mistakes": pair.same_mistakes(),
                        "second_adds_nothing": pair.adds_nothing(),
                    })
                })
                .collect(),
        )
    }

    /// Takes from another node what it has seen of pairs of models, where it has seen more:
    /// the record with more tasks wins whole and nothing is added together, as in
    /// [`Self::adopt`]. Returns how many rows were taken.
    pub fn adopt_seen(&self, rows: &Value) -> usize {
        let Some(rows) = rows.as_array() else {
            return 0;
        };
        let mut seen = self
            .seen
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        let mut taken = 0;
        for row in rows {
            let text = |key: &str| row.get(key).and_then(Value::as_str).map(str::to_owned);
            let count = |key: &str| {
                row.get(key)
                    .and_then(Value::as_u64)
                    .and_then(|count| u32::try_from(count).ok())
            };
            let (Some(first), Some(second), Some(first_wrong), Some(second_right), Some(same)) = (
                text("first"),
                text("second"),
                count("first_wrong"),
                count("second_right"),
                count("same_mistake"),
            ) else {
                continue;
            };
            if first.is_empty()
                || second.is_empty()
                || first == second
                || second_right.saturating_add(same) > first_wrong
            {
                continue;
            }
            let theirs = tissue::SeenTogether {
                first_wrong,
                second_right,
                same_mistake: same,
            };
            let key = (first, second);
            if seen.get(&key).is_none_or(|own| {
                (theirs.first_wrong, theirs.second_right, theirs.same_mistake)
                    > (own.first_wrong, own.second_right, own.same_mistake)
            }) {
                seen.insert(key, theirs);
                taken += 1;
            }
        }
        taken
    }

    /// Takes from another cell's record what it knows better than this one.
    ///
    /// `rows` is the `competence` list of a `/health`. A row replaces the local one when it
    /// holds **more checked answers** about the same cell, model and niche: the better-informed
    /// record wins whole. Counts are never added together —a record that travels round a tissue
    /// would then count the same answers at every turn—, so what two cells each saw on their own
    /// is not summed either; the one that saw more is believed. Returns how many rows were taken.
    pub fn adopt(&self, rows: &Value) -> usize {
        let Some(rows) = rows.as_array() else {
            return 0;
        };
        let mut checked = self
            .checked
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        let mut taken = 0;
        for row in rows {
            let text = |key: &str| row.get(key).and_then(Value::as_str).map(str::to_owned);
            let count = |key: &str| {
                row.get(key)
                    .and_then(Value::as_u64)
                    .and_then(|count| u32::try_from(count).ok())
            };
            let (Some(node), Some(model), Some(asked), Some(right)) = (
                text("node"),
                text("model"),
                count("checked"),
                count("right"),
            ) else {
                continue;
            };
            if node.is_empty() || model.is_empty() || right > asked {
                continue;
            }
            let key = (node, model, text("niche").unwrap_or_default());
            // A total order: more checked answers wins, and of two records with the same
            // number the one with more right. Without the second half two doors that each
            // saw ten answers kept two different records for ever, and which cell the tissue
            // deferred to depended on the door.
            if checked
                .get(&key)
                .is_none_or(|own| (asked, right) > (own.asked, own.right))
            {
                checked.insert(key, tissue::Checked { asked, right });
                taken += 1;
            }
        }
        taken
    }

    /// The competence of the cell `node` serving `model` for a task of `niche`: what was checked
    /// in that niche when there is enough of it, what was checked overall otherwise, `None` when
    /// neither is enough.
    #[must_use]
    pub fn competence(&self, node: &str, model: &str, niche: Option<&str>) -> Option<f32> {
        let checked = self
            .checked
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        let of = |key: &str| {
            checked
                .get(&(node.to_owned(), model.to_owned(), key.to_owned()))
                .and_then(|counts| counts.competence())
        };
        niche.and_then(of).or_else(|| of(""))
    }

    /// The share of right answers of a cell for a kind of question, together with how many
    /// checked answers stand behind it, read at once from the same record: those of the
    /// niche when there are enough, otherwise those of questions that carried and wanted
    /// the same (`carried`, [`carried_key`]). With neither, nothing: the cell was not
    /// checked for this, whatever was checked of it for something else.
    #[must_use]
    pub fn record_of(
        &self,
        node: &str,
        model: &str,
        niche: Option<&str>,
        carried: &str,
    ) -> Option<(f32, u32)> {
        let checked = self
            .checked
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        let of = |key: &str| {
            checked
                .get(&(node.to_owned(), model.to_owned(), key.to_owned()))
                .and_then(|counts| Some((counts.competence()?, counts.asked)))
        };
        // A niche is told by the words of a question, and what was checked in it was
        // checked on questions in words: it places a cell for a question in words and for
        // no other. Read for a picture, it was the same fault one step further in.
        niche
            .filter(|_| carried == IN_WORDS)
            .and_then(of)
            .or_else(|| of(carried))
    }

    /// The share of right answers of a cell under one key and the count behind it, from one
    /// reading of that record and of no other; nothing where the cell was not checked enough
    /// under that key.
    #[must_use]
    pub fn record_on(&self, node: &str, model: &str, key: &str) -> Option<(f32, u32)> {
        self.checked
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .get(&(node.to_owned(), model.to_owned(), key.to_owned()))
            .and_then(|counts| Some((counts.competence()?, counts.asked)))
    }

    /// Gives each cell its record on the kind of the question, where the cell has been
    /// checked enough on that kind: the share **and the count behind it**, from one reading.
    /// Elsewhere the cell keeps the share and the count it was built with.
    ///
    /// The share alone was replaced, and the count left was that of the record the cell was
    /// built with (its niche's, what the question carried, or none): what the cell is shown
    /// to be ([`Cell::shown`]), which orders the cells and says who is able and who is given
    /// company, was computed from a share of one record over the count of another. A cell
    /// right ten times of twelve on a kind was shown as sure as its eighty answers elsewhere
    /// made it, and one checked forty times on the kind and never elsewhere as unsure as a
    /// cell checked the least. Which record is read for a question is as it was.
    pub fn strengths_of_the_kind(&self, cells: &mut [Cell], kind: Option<&str>) {
        let Some(kind) = kind else {
            return;
        };
        for cell in cells {
            if let Some((share, answers)) = self.record_on(&cell.node, &cell.model, kind) {
                cell.competence = Some(share);
                cell.checked_answers = answers;
            }
        }
    }

    /// Marks each cell established weak ([`Cell::voiceless`]) or shown able
    /// ([`Cell::able_voice`]) for a question of `kind`, share and count from one record:
    /// that of the kind where the cell was checked enough on it, otherwise the one the
    /// cell holds (`built`: its share and count as it was built, before any share of the
    /// kind replaced it).
    pub fn mark_the_weak_and_the_able(&self, cells: &mut [Cell], kind: Option<&str>) {
        for cell in cells {
            let of_the_kind = kind
                .filter(|kind| self.measured_in(&cell.node, &cell.model, kind))
                .and_then(|kind| self.record_of(&cell.node, &cell.model, Some(kind), IN_WORDS));
            // Not checked enough on the kind: the share was not replaced, and the cell
            // still holds the share and the count it was built with.
            let (competence, checked_answers) = of_the_kind.map_or(
                (cell.competence, cell.checked_answers),
                |(share, answers)| (Some(share), answers),
            );
            cell.voiceless = tissue::establishes_weak(competence, checked_answers);
            cell.able_voice = tissue::shows_able(competence, checked_answers);
        }
    }

    /// Counts one checked answer of a cell under one key and nothing else: the record by kind
    /// of question, kept beside the record over everything that [`Self::record_checked`] keeps.
    pub fn record_checked_in(&self, node: &str, model: &str, key: &str, was_right: bool) {
        self.checked
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .entry((node.to_owned(), model.to_owned(), key.to_owned()))
            .or_default()
            .record(was_right);
    }

    /// Notes one checked answer of a cell in the dimension the question asked for.
    pub fn observe_in_dimension(
        &self,
        node: &str,
        model: &str,
        dimension: mesh_router::Dimension,
        was_right: bool,
    ) {
        self.by_dimension
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .entry((node.to_owned(), model.to_owned()))
            .or_default()
            .update(dimension, if was_right { 1.0 } else { 0.0 });
    }

    /// What a cell is estimated to be worth in each dimension it was checked in: the estimate,
    /// a cautious lower bound of it, and how many checked answers stand behind it.
    #[must_use]
    pub fn dimensions_of(&self, node: &str, model: &str) -> Value {
        let by_dimension = self
            .by_dimension
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        let Some(posteriors) = by_dimension.get(&(node.to_owned(), model.to_owned())) else {
            return json!({});
        };
        Value::Object(
            posteriors
                .dimensiones()
                .into_iter()
                .filter_map(|dimension| {
                    let estimate = posteriors.estimacion(dimension)?;
                    Some((
                        format!("{dimension:?}").to_lowercase(),
                        json!({
                            "estimate": estimate.mu,
                            "lower_bound": estimate.lower_bound(1.0),
                            "checked": estimate.observaciones,
                        }),
                    ))
                })
                .collect(),
        )
    }

    /// Counts one question on which exactly one of two cells was right.
    pub fn record_duel(&self, dimension: mesh_router::Dimension, winner: &str, loser: &str) {
        if winner == loser {
            return;
        }
        let (first, second, second_won) = if winner < loser {
            (winner, loser, false)
        } else {
            (loser, winner, true)
        };
        self.duels
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .entry((dimension, first.to_owned(), second.to_owned()))
            .or_insert_with(mesh_router::Evidencia::nueva)
            .registrar(second_won);
    }

    /// Counts one question on which two cells disagreed, looked again, and agreed on what
    /// `kept` had said from the start: `yielded` read its working and came over.
    ///
    /// # Why it is kept
    ///
    /// When two cells disagree and a second look does not bring them together, the tissue
    /// takes the answer of the cell with the better record. On this laptop the records of the
    /// two general cells are a tie (74 and 73 of 92 checked answers) and the cell they favour
    /// is the poorer one on what is asked afterwards: the tissue was right on 5 of 31 such
    /// tasks where the other cell alone was right on 14 (report, 23.34). What tells the two
    /// apart is in what the tissue already sees and never kept: when they do come to agree,
    /// it is nearly always the same cell that comes over to the other (27 times against 2),
    /// and the answer they then share was right in four of five.
    pub fn record_yield(&self, dimension: mesh_router::Dimension, kept: &str, yielded: &str) {
        if kept == yielded {
            return;
        }
        let (first, second, second_kept) = if kept < yielded {
            (kept, yielded, false)
        } else {
            (yielded, kept, true)
        };
        self.yields
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .entry((dimension, first.to_owned(), second.to_owned()))
            .or_insert_with(mesh_router::Evidencia::nueva)
            .registrar(second_kept);
    }

    /// How often `other` kept its answer and `default` came over to it, and the other way
    /// round, on questions that ask for `dimension`.
    #[must_use]
    pub fn yielded_to(
        &self,
        dimension: mesh_router::Dimension,
        default: &str,
        other: &str,
    ) -> mesh_router::Evidencia {
        Self::of_the_pair(&self.yields, dimension, default, other)
    }

    /// A cell was asked for a program: whether what it wrote ran and pointed to one answer.
    pub fn record_program(&self, node: &str, model: &str, pointed: bool) {
        let mut programs = self
            .programs
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        let entry = programs
            .entry((node.to_owned(), model.to_owned()))
            .or_insert((0, 0));
        entry.0 += 1;
        entry.1 += u64::from(pointed);
    }

    /// How often the programs of `node`, serving `model`, came to one of the answers given,
    /// with one for and one against before anything is seen: a cell never asked is in the
    /// middle, and so is a node that came back with another model.
    #[must_use]
    #[allow(clippy::cast_precision_loss)]
    pub fn programs_pointed(&self, node: &str, model: &str) -> f32 {
        let (written, pointed) = self
            .programs
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .get(&(node.to_owned(), model.to_owned()))
            .copied()
            .unwrap_or((0, 0));
        (pointed as f32 + 1.0) / (written as f32 + 2.0)
    }

    /// The programs each cell wrote, as they are published.
    #[must_use]
    pub fn programs_to_json(&self) -> Value {
        Value::Array(
            self.programs
                .lock()
                .unwrap_or_else(std::sync::PoisonError::into_inner)
                .iter()
                .map(|((node, model), (written, pointed))| {
                    json!({
                        "node": node,
                        "model": model,
                        "written": written,
                        "pointed_to_one_answer": pointed,
                    })
                })
                .collect(),
        )
    }

    /// The yields, as they are published: one row a pair.
    #[must_use]
    pub fn yields_to_json(&self) -> Value {
        Value::Array(
            self.yields
                .lock()
                .unwrap_or_else(std::sync::PoisonError::into_inner)
                .iter()
                .map(|((dimension, first, second), seen)| {
                    json!({
                        "asks_for": format!("{dimension:?}"),
                        "first": first,
                        "second": second,
                        "second_kept_and_first_came_over": seen.aciertos,
                        "first_kept_and_second_came_over": seen.fallos,
                    })
                })
                .collect(),
        )
    }

    /// What is known of `other` against `default` on questions that ask for `dimension`: how
    /// often `other` was right where `default` was wrong, and the other way round.
    #[must_use]
    pub fn evidence_against(
        &self,
        dimension: mesh_router::Dimension,
        default: &str,
        other: &str,
    ) -> mesh_router::Evidencia {
        Self::of_the_pair(&self.duels, dimension, default, other)
    }

    /// What a table kept for pairs in the order of their names says of `other` against
    /// `default`.
    fn of_the_pair(
        table: &std::sync::Mutex<
            std::collections::BTreeMap<
                (mesh_router::Dimension, String, String),
                mesh_router::Evidencia,
            >,
        >,
        dimension: mesh_router::Dimension,
        default: &str,
        other: &str,
    ) -> mesh_router::Evidencia {
        let duels = table
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        let (first, second) = if default < other {
            (default, other)
        } else {
            (other, default)
        };
        let Some(kept) = duels.get(&(dimension, first.to_owned(), second.to_owned())) else {
            return mesh_router::Evidencia::nueva();
        };
        if default < other {
            kept.clone()
        } else {
            mesh_router::Evidencia {
                aciertos: kept.fallos,
                empates: kept.empates,
                fallos: kept.aciertos,
            }
        }
    }

    /// Takes out of the proposers the cells that are down, and asks the next in line instead.
    ///
    /// A cell that failed [`mesh_orchestrator::FALLOS_PARA_CAIDA`] times in a row is down. Asked
    /// first again and again, it costs every question the wait for an answer that does not
    /// come. It goes to the end of the reserve —where it is still asked when the tissue calls
    /// its reserve, and comes back the first time it answers— and a cell that was waiting
    /// takes its place. With nobody to take its place the recruitment is left as it was: a
    /// tissue that asks a cell that may be down is better than one that asks nobody.
    ///
    /// The same is done, for as long as `left_alone` says so of its node, with a cell that
    /// was reached and only wrote nothing, time after time, or whose service said it is busy
    /// (`PeerReliability::left_alone`): it is not down, and asked first it costs every
    /// question the room its model spends, or the tries of its client, before another cell
    /// is asked.
    #[must_use]
    pub fn set_aside_the_fallen(
        &self,
        cells: &[Cell],
        mut recruitment: tissue::Recruitment,
        left_alone: &dyn Fn(&str) -> bool,
    ) -> tissue::Recruitment {
        let fallen = self
            .fallen
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        let is_down = |index: &usize| {
            cells
                .get(*index)
                .is_some_and(|cell| fallen.caida(&cell.node) || left_alone(&cell.node))
        };
        let down: Vec<usize> = recruitment
            .proposers
            .iter()
            .copied()
            .filter(is_down)
            .collect();
        if down.is_empty() {
            return recruitment;
        }
        let standing: Vec<usize> = recruitment
            .reserve
            .iter()
            .copied()
            .filter(|index| !is_down(index))
            .take(down.len())
            .collect();
        if standing.is_empty() && down.len() == recruitment.proposers.len() {
            return recruitment;
        }
        recruitment.proposers.retain(|index| !down.contains(index));
        recruitment.proposers.extend(standing.iter().copied());
        recruitment
            .reserve
            .retain(|index| !standing.contains(index));
        recruitment.held.retain(|index| !standing.contains(index));
        recruitment.reserve.extend(down);
        recruitment
    }

    /// Notes how a wait for several cells ended: who answered, and who was still silent
    /// **when the time ran out**.
    ///
    /// A cell that was not waited for because the others had already decided the answer is
    /// not late: it was not needed. Only running out of the time counts, and the wait itself
    /// says that it did. With several requests at once the count is of waits as they end,
    /// not of questions in the order they were asked.
    pub fn note_the_wait(&self, answered: &[String], silent_at_the_end: &[String]) {
        let mut late = self
            .late
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        for node in answered {
            late.remove(node);
        }
        for node in silent_at_the_end {
            late.entry(node.clone()).or_insert((0, 0)).0 += 1;
        }
    }

    /// Whether a cell has been still silent at the end of [`LATE_AFTER`] waits in a row.
    #[must_use]
    pub fn is_late(&self, node: &str) -> bool {
        self.late
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .get(node)
            .is_some_and(|(in_a_row, _)| *in_a_row >= LATE_AFTER)
    }

    /// Whether this round is held for the cells that are late, of those it asks: one round
    /// in every [`LATE_PROBE_EVERY`] a late cell is waited for as any other, so that a cell
    /// that has become fast enough is seen to be.
    ///
    /// # Why the round is not held, and the cell is still asked
    ///
    /// Measured on 2026-11-24 with nine cells on one machine (report 23.17): the cell on the
    /// neural processor did not propose once in 320 tasks, and the same tasks took 2 045 s
    /// with it and 1 457 s without it, with the same right answers. Every question the others
    /// disagreed on waited for it the whole time, for nothing.
    ///
    /// The first form of the rule left such a cell out of the round. Two outside reviewers,
    /// each alone, said the same of it: being late is not having nothing to say, and a cell
    /// left out cannot show that it has. So the cell is asked as before and its answer is
    /// used whenever it arrives before the others have finished; what changes is that, once
    /// every cell that is in time has answered and one of them with something
    /// ([`FAMILIES_BEFORE_NOT_HOLDING`]), the round does not go on waiting for a cell that
    /// has not been in time in five waits in a row. It costs the generation it always cost.
    #[must_use]
    pub fn held_for_the_late(&self, asked: &[String]) -> bool {
        let mut late = self
            .late
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        let mut held = false;
        for node in asked {
            if let Some((in_a_row, since)) = late.get_mut(node)
                && *in_a_row >= LATE_AFTER
            {
                *since += 1;
                if *since >= LATE_PROBE_EVERY {
                    *since = 0;
                    held = true;
                }
            }
        }
        held
    }

    /// Gives a cell that is down and alive again one more chance to answer
    /// (`CellFailover::otra_oportunidad`). Returns whether it was down.
    pub fn another_chance(&self, node: &str) -> bool {
        self.fallen
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .otra_oportunidad(node)
    }

    /// Notes which of the cells that were asked answered and which did not.
    pub fn note_who_answered(&self, cells: &[Cell], replies: &[(usize, u16, Value)]) {
        let mut fallen = self
            .fallen
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        for (index, status, value) in replies {
            let Some(cell) = cells.get(*index) else {
                continue;
            };
            if text_of(*status, value).is_some() {
                fallen.registrar_exito(&cell.node);
            } else if !wrote_nothing(*status, value)
                && !said_busy(*status, value)
                && !refused_the_request(*status)
                && !said_refused(*status, value)
            {
                // A cell whose model spent its room and wrote nothing was reached, and so
                // was one whose service said it is busy, and one that refused a request it
                // cannot take: none answered this task, and none is on its way to being
                // taken for fallen. A cell that refuses this node (its token, a model it
                // does not serve) is: it will refuse the next task too.
                fallen.registrar_fallo(&cell.node);
            }
            if let Some(generated) = value.get("tokens").and_then(Value::as_f64) {
                let mut tokens = self
                    .tokens
                    .lock()
                    .unwrap_or_else(std::sync::PoisonError::into_inner);
                let kept = tokens.entry(cell.node.clone()).or_insert((0.0, 0));
                kept.0 += generated;
                kept.1 += 1;
            }
        }
    }

    /// The tokens an answer of each cell takes, on average, for the cells that have answered.
    #[must_use]
    pub fn tokens_an_answer(&self) -> std::collections::BTreeMap<String, f64> {
        self.tokens
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .iter()
            .filter(|(_, (_, answers))| *answers > 0)
            .map(|(node, (sum, answers))| {
                #[allow(clippy::cast_precision_loss)]
                (node.clone(), sum / *answers as f64)
            })
            .collect()
    }

    /// The cells that are down, as they are published.
    #[must_use]
    pub fn down(&self) -> Vec<String> {
        self.fallen
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .caidas()
            .into_iter()
            .collect()
    }

    /// Whether enough answers of a cell to questions of `niche` were checked for its competence
    /// there to count as measured.
    #[must_use]
    pub fn measured_in(&self, node: &str, model: &str, niche: &str) -> bool {
        self.checked
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .get(&(node.to_owned(), model.to_owned(), niche.to_owned()))
            .is_some_and(|counts| counts.competence().is_some())
    }

    /// What was checked, as it is published: one row per cell and niche.
    #[must_use]
    pub fn checked_to_json(&self) -> Value {
        let checked = self
            .checked
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        Value::Array(
            checked
                .iter()
                .map(|((node, model, niche), counts)| {
                    json!({
                        "node": node,
                        "model": model,
                        "niche": if niche.is_empty() { Value::Null } else { json!(niche) },
                        "checked": counts.asked,
                        "right": counts.right,
                        "competence": counts.competence(),
                    })
                })
                .collect(),
        )
    }

    /// The ledger as it is published.
    #[must_use]
    pub fn to_json(&self) -> Value {
        let read = |counter: &AtomicU64| counter.load(Ordering::Relaxed);
        json!({
            "requests": read(&self.requests),
            "unanimous": read(&self.unanimous),
            "majority": read(&self.majority),
            "synthesized": read(&self.synthesized),
            "reconciled": read(&self.reconciled),
            "chosen": read(&self.chosen),
            "computed": read(&self.computed),
            "single_survivor": read(&self.single_survivor),
            "unanswered": read(&self.unanswered),
            "generations": read(&self.generations),
            "proposer_failures": read(&self.proposer_failures),
            "reserve_called": read(&self.reserve_called),
            "reserve_on_disagreement": read(&self.reserve_on_disagreement),
            "spread_under_load": read(&self.spread_under_load),
            "relayed": read(&self.relayed),
            "doubted": read(&self.doubted),
            "doubt_asked_held": read(&self.doubt_asked_held),
            "not_waited_for": read(&self.not_waited_for),
            "released": read(&self.released),
            "not_held_for_the_late": read(&self.not_held_for_the_late),
            "taught_whole": read(&self.taught_whole),
            "taught_whole_asked": read(&self.taught_whole_asked),
            "silent": read(&self.silent),
            "classified_by_cell": read(&self.classified_by_cell),
        })
    }
}

/// What the tissue is left with from these proposals, with no cell asked again and nothing
/// chosen by a record: what all of them say (one alone is what the tissue then answers), or
/// what the group it can take without composing says. `None` when they settle on nothing.
fn settles<'a>(cells: &[Cell], proposals: &'a [Proposal]) -> Option<&'a str> {
    let judged = tissue::judge(cells, proposals, 0);
    let position = match &judged.agreement {
        Agreement::Empty => None,
        Agreement::Unanimous(position) => Some(*position),
        Agreement::Divided(groups) => judged
            .settled
            .and_then(|group| groups.get(group))
            .and_then(|members| members.first())
            .copied(),
    }?;
    proposals
        .get(position)
        .map(|proposal| proposal.text.as_str())
}

/// The kind of question a cell said it is.
#[derive(Debug, Clone, PartialEq, Eq)]
enum Kind {
    /// One of the niches the tissue's specialists declare.
    Niche(String),
    /// None of them.
    General,
}

/// Reads the kind a cell said a question is: the first word of its answer, if it is one of
/// `niches` or `general`. Anything else is `None`: the cell said nothing usable.
///
/// Capitals do not count, on either side. A role's niche has its plain letters made small
/// where it is read and its others left as written, and the word the cell says has all of
/// them made small here: a niche declared with a capital that is not a plain letter (`Órdenes`)
/// was never the word a cell said, and its specialist was never told a question was its own.
fn kind_said(said: &str, niches: &[String]) -> Option<Kind> {
    let first = said
        .to_lowercase()
        .split(|letter: char| !letter.is_alphanumeric() && letter != '-' && letter != '_')
        .find(|word| !word.is_empty())?
        .to_owned();
    if first == "general" {
        return Some(Kind::General);
    }
    niches
        .iter()
        .find(|niche| niche.to_lowercase() == first)
        .map(|niche| Kind::Niche(niche.clone()))
}

/// How much of each distinct answer the reply shows.
const ANSWER_SHOWN: usize = 160;

/// The last `shown` characters of a text.
fn end_of(text: &str, shown: usize) -> String {
    let skipped = text.chars().count().saturating_sub(shown);
    text.chars().skip(skipped).collect()
}

/// Proposals that disagree, and what is needed to ask their cells again.
struct Disagreement<'a> {
    request: &'a PromptRequest,
    cells: &'a [Cell],
    selections: &'a [ExpertSelection],
    proposals: &'a [Proposal],
    groups: &'a [Vec<usize>],
    started: Instant,
}

/// What came of asking a cell for a program and running it ([`crate::compute`]).
#[derive(Default)]
struct Computed {
    /// How many cells were asked: a generation was paid for each.
    asked: usize,
    /// The cell that wrote the program.
    by: Option<usize>,
    /// What the program printed, when it ran.
    printed: Option<String>,
    /// The group of proposals what it printed is, when it is one and only one of them.
    matched: Option<usize>,
    /// Why nothing came of it, when nothing did.
    why: Option<String>,
}

/// What came of composing a disagreement.
#[derive(Default)]
struct Composed {
    /// Generations spent on it, whether or not an answer came out.
    generations: usize,
    /// The cell that composed, when one cell did.
    by: Option<usize>,
    /// The answer, or `None` when the tissue has to choose among the first proposals.
    answer: Option<(u16, Value)>,
    /// The working behind the answer, kept apart from it.
    working: Option<String>,
    /// Every cell that was asked to look again, with the group its second conclusion fell in
    /// among the second conclusions, or `None` if it did not answer.
    looked_again: Vec<(usize, Option<usize>)>,
    /// What each of them concluded the second time, by cell.
    second_conclusions: Vec<(usize, String)>,
}

/// Several cells and none reads what the task carries, or none produces what it wants: the
/// tissue says so, with the cells it considered, instead of letting the router hand an image to
/// a text model or a request for a mask to a cell that writes.
fn nobody_answers(cells: &[Cell], needs: &[&str], wanted: Option<&str>) -> (u16, Value) {
    let nobody_reads = cells
        .iter()
        .all(|cell| cell.unable == Some(tissue::Exclusion::CannotRead));
    let reason = match wanted {
        Some(kind) if !nobody_reads => {
            format!("no cell of this tissue produces a {kind} for this request")
        }
        _ => "no cell of this tissue reads images: start one with --modality vision".to_owned(),
    };
    let (status, mut value) = error_body(422, &reason);
    if let Some(map) = value.as_object_mut() {
        map.insert(
            "tissue".to_owned(),
            json!({
                "composition": "unanswered",
                "cells_considered": cells.len(),
                "needs": needs,
                "wants": wanted,
                "excluded": cells
                    .iter()
                    .map(|cell| {
                        json!({
                            "node": cell.node,
                            "model": cell.model,
                            "reason": cell.unable.map(tissue::Exclusion::label),
                        })
                    })
                    .collect::<Vec<_>>(),
            }),
        );
    }
    (status, value)
}

/// The text of a successful reply, if it has any.
fn text_of(status: u16, value: &Value) -> Option<&str> {
    if status >= 400 {
        return None;
    }
    value
        .get("text")
        .and_then(Value::as_str)
        .filter(|text| !text.trim().is_empty())
}

/// Orders the replies as the cells were recruited and reads the proposal of each.
///
/// A cell that worked the task out and marked its conclusion is compared by its conclusion: two
/// workings never coincide word for word, and two conclusions do. The working travels with it,
/// for the synthesizer.
fn proposals_of(
    replies: &mut [(usize, u16, Value)],
    proposers: &[usize],
    called_up: &[usize],
) -> Vec<Proposal> {
    replies.sort_by_key(|(index, ..)| {
        proposers
            .iter()
            .chain(called_up)
            .position(|recruited| recruited == index)
    });
    proposals_in(replies.iter())
}

/// [`proposals_of`] for replies that are only looked at: the order is taken on references,
/// and no reply is copied. While a round waits this is asked at every reply that arrives,
/// and it used to copy every reply received so far each time to put them in order.
fn proposals_seen(replies: &[(usize, u16, Value)], proposers: &[usize]) -> Vec<Proposal> {
    let mut ordered: Vec<&(usize, u16, Value)> = replies.iter().collect();
    ordered.sort_by_key(|(index, ..)| proposers.iter().position(|recruited| recruited == index));
    proposals_in(ordered.into_iter())
}

/// The proposals in replies already in order.
fn proposals_in<'a>(replies: impl Iterator<Item = &'a (usize, u16, Value)>) -> Vec<Proposal> {
    let answered: Vec<(usize, &str, &Value)> = replies
        .filter_map(|(index, status, value)| Some((*index, text_of(*status, value)?, value)))
        .collect();
    let texts: Vec<&str> = answered.iter().map(|(_, text, _)| *text).collect();
    answered
        .iter()
        .zip(tissue::split_conclusions(&texts))
        .map(|((index, _, value), (conclusion, working))| Proposal {
            cell: *index,
            text: conclusion,
            working,
            #[allow(clippy::cast_possible_truncation)]
            confidence: value
                .get("confianza")
                .and_then(Value::as_f64)
                .map(|confidence| confidence as f32),
        })
        .collect()
}

/// What a cell says of itself in its `/health`: who it is, what it serves and how.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Introduction {
    /// The name the cell runs under.
    pub node: String,
    /// The model it serves.
    pub model: String,
    /// Its role, as it travels (`multipotential`, `specialist:code`, `reserve`).
    pub role: Option<String>,
    /// What it reads besides text and what it answers when that is not text.
    pub kinds: Vec<String>,
    /// Whether its model is a service beyond this network.
    pub beyond: bool,
}

impl Introduction {
    /// Reads an introduction from the body of a `/health`.
    ///
    /// # Errors
    /// A sentence when the body does not say who the cell is: it is not JSON, or it is the
    /// short answer a cell gives to a caller that did not present the token of the tissue.
    pub fn read(body: &str) -> Result<Self, String> {
        let value: Value =
            serde_json::from_str(body).map_err(|_| "its /health is not JSON".to_owned())?;
        let text = |pointer: &str| {
            value
                .pointer(pointer)
                .and_then(Value::as_str)
                .map(str::trim)
                .filter(|text| !text.is_empty())
                .map(str::to_owned)
        };
        let (Some(node), Some(model)) = (text("/node"), text("/model")) else {
            return Err(
                "it answers and does not say who it is: is the token of the tissue the same on \
                 both cells?"
                    .to_owned(),
            );
        };
        let kinds: Vec<String> = value
            .pointer("/tissue/composition/reads")
            .and_then(Value::as_array)
            .map(|kinds| {
                kinds
                    .iter()
                    .filter_map(Value::as_str)
                    .map(str::to_owned)
                    .collect()
            })
            .unwrap_or_default();
        let beyond = value
            .pointer("/tissue/composition/beyond")
            .and_then(Value::as_bool)
            .unwrap_or(false)
            || super::gossip_door::said_among_what_it_reads(&kinds);
        Ok(Self {
            node,
            model,
            role: text("/tissue/composition/role"),
            kinds,
            beyond,
        })
    }
}

impl IngressState {
    /// Asks the cell at `base` who it is and writes down what it says, under its own name.
    ///
    /// # Why it exists
    ///
    /// A seed described a peer in the operator's words: its name, its model, its role, what it
    /// reads. Every one of them was a second copy of something the peer knows about itself, and
    /// a copy that differed failed far from its cause: a model spelt another way was a model
    /// nobody served, a name that was not the peer's own was a second cell in every list. A
    /// seed is now an address. The cell is asked, and what it says replaces what was written:
    /// one name for a node and one for its model, the ones the cell itself uses.
    ///
    /// `declared` is the name the seed was registered under; when the cell runs under another,
    /// the entry moves to its real name and keeps the address the operator gave.
    ///
    /// # Errors
    /// A sentence when the cell cannot be reached, does not say who it is, or is this node.
    pub async fn meet(&self, declared: &str, base: &str) -> Result<Introduction, String> {
        let endpoint = crate::par::Endpoint::parse(&format!("{base}{}", super::HEALTH_PATH))
            .map_err(|error| error.to_string())?;
        let reply = crate::par::get(&endpoint, std::time::Duration::from_secs(3))
            .await
            .map_err(|error| error.to_string())?;
        if reply.status != 200 {
            return Err(format!("its /health answered {}", reply.status));
        }
        let introduction = Introduction::read(&reply.body)?;
        if let Ok(health) = serde_json::from_str::<Value>(&reply.body) {
            crate::packed::learn_from_health(endpoint.host(), endpoint.port(), &health);
            crate::link::learn_from_health(endpoint.host(), endpoint.port(), &health);
            self.learn_what_a_niche_covers(&health);
        }
        if introduction.node == self.node_id {
            // Its own address, or another machine that runs under the same name: two boards
            // flashed from one image do. Either way it cannot be written down as a peer, and
            // the second case would silently merge two cells into one.
            return Err(format!(
                "the cell at that address is called `{}`, like this one: if it is another                  machine, give one of them another --node-id",
                self.node_id
            ));
        }
        let known = self
            .registry
            .get(declared)
            .map_err(|error| error.to_string())?
            .ok_or_else(|| format!("the seed `{declared}` is no longer in the registry"))?;
        let mut entry = mesh_discovery::DiscoveredNode::new(
            introduction.node.clone(),
            known
                .seeded
                .as_ref()
                .map_or(known.host.clone(), |seed| seed.host.clone()),
            known.seeded.as_ref().map_or(known.port, |seed| seed.port),
            known
                .seeded
                .as_ref()
                .map_or_else(|| known.capacities.clone(), |seed| seed.capacities.clone()),
        )
        .with_local_models(vec![introduction.model.clone()])
        .with_requires_auth(known.requires_auth);
        "seed".clone_into(&mut entry.source);
        self.note_arrival(&introduction.node);
        if declared != introduction.node {
            let _ = self.registry.remove(declared);
        }
        self.registry
            .upsert(entry)
            .map_err(|error| error.to_string())?;
        self.learn_peer_modalities(&introduction.node, introduction.kinds.clone());
        self.learn_peer_beyond(&introduction.node, introduction.beyond);
        if let Some(role) = introduction
            .role
            .as_deref()
            .and_then(|raw| CellRole::parse(raw).ok())
        {
            self.learn_peer_role(&introduction.node, role);
        }
        Ok(introduction)
    }

    /// Reads from every cell this node can reach what that cell has learnt of the tissue's
    /// cells, and keeps what is better informed than its own ([`TissueLedger::adopt`]).
    ///
    /// # Why it exists
    ///
    /// What a tissue knows of its cells was learnt, and kept, by the one node that was asked the
    /// checked questions. Asked through any other door, the same tissue knew nothing and took
    /// the first cell recruited. The state of a tissue that lives in one process is the state of
    /// a node. This is the first thing of the tissue's own that travels between its cells.
    ///
    /// Returns how many rows were taken, over all the cells that answered.
    pub async fn learn_from_the_others(&self) -> usize {
        let Ok(snapshot) = self.registry.snapshot() else {
            return 0;
        };
        // Every cell is asked at once. They were asked one after another, and a cell that was
        // gone held the others for the three seconds it was waited for.
        let endpoints: Vec<(String, Endpoint)> = snapshot
            .iter()
            .filter(|peer| peer.node_id != self.node_id)
            .filter_map(|peer| {
                let base =
                    self.peer_ingress_url(&mesh_router::NodeId::from(peer.node_id.as_str()))?;
                let endpoint =
                    crate::par::Endpoint::parse(&format!("{base}{}", super::HEALTH_PATH)).ok()?;
                Some((peer.node_id.clone(), endpoint))
            })
            .collect();
        let answers =
            super::futures_join_all(endpoints.into_iter().map(|(node, endpoint)| async move {
                let reply = crate::par::get(&endpoint, std::time::Duration::from_secs(3))
                    .await
                    .ok()
                    .filter(|reply| reply.status == 200)?;
                let health = serde_json::from_str::<Value>(&reply.body).ok()?;
                Some((node, endpoint, health))
            }))
            .await;
        let mut taken = 0;
        for (node, endpoint, health) in answers.into_iter().flatten() {
            // A cell that was down and answers its health is alive again: it is asked again.
            if self.tissue_ledger.another_chance(&node) {
                info!(node = %self.node_id, cell = %node, "a cell that was down answers again: it is asked again");
            }
            crate::packed::learn_from_health(endpoint.host(), endpoint.port(), &health);
            crate::link::learn_from_health(endpoint.host(), endpoint.port(), &health);
            self.learn_what_a_niche_covers(&health);
            self.take_bus_board(&health["bus_board"]);
            taken += self
                .tissue_ledger
                .adopt(&health["tissue"]["composition"]["competence"]);
            taken += self
                .tissue_ledger
                .adopt_seen(&health["tissue"]["composition"]["seen_together"]);
        }
        if taken > 0 && self.tissue_ledger.memory.is_some() {
            let ledger = std::sync::Arc::clone(&self.tissue_ledger);
            let _ = tokio::task::spawn_blocking(move || ledger.remember()).await;
        }
        taken
    }

    /// The catalogue of the tissue: every cell this node can reach, whatever its model and
    /// its type, with what it declares and what was **measured** of it.
    ///
    /// The vision's point 12 asks the tissue to know the strengths of each of its models. What
    /// a cell declares is its role and what it reads; what is measured is how often it was
    /// right on answers that were checked, overall and by kind of question. `strongest` names,
    /// for every kind that has a measured cell, the one that has been right most often: it is
    /// read from checked answers and from nothing a cell says of itself.
    #[must_use]
    pub fn catalogue(&self) -> Value {
        let (cells, _) = self.tissue_cells(None, &[], None);
        let checked = self.tissue_ledger.checked_to_json();
        let rows = checked.as_array().cloned().unwrap_or_default();
        let reads = |node: &str, is_local: bool| self.reads(node, is_local);
        let mut strongest: std::collections::BTreeMap<String, (f64, Value)> =
            std::collections::BTreeMap::new();
        let listed: Vec<Value> = cells
            .iter()
            .map(|cell| {
                let of_cell = |row: &&Value| row["node"] == cell.node && row["model"] == cell.model;
                let overall = rows
                    .iter()
                    .filter(of_cell)
                    .find(|row| row["niche"].is_null())
                    .cloned();
                let strengths: Vec<Value> = rows
                    .iter()
                    .filter(of_cell)
                    .filter(|row| !row["niche"].is_null())
                    .map(|row| {
                        json!({
                            "kind": row["niche"],
                            "checked": row["checked"],
                            "right": row["right"],
                            "competence": row["competence"],
                        })
                    })
                    .collect();
                for strength in &strengths {
                    let (Some(kind), Some(competence)) =
                        (strength["kind"].as_str(), strength["competence"].as_f64())
                    else {
                        continue;
                    };
                    let better = strongest
                        .get(kind)
                        .is_none_or(|(best, _)| competence > *best);
                    if better {
                        strongest.insert(
                            kind.to_owned(),
                            (
                                competence,
                                json!({ "node": cell.node, "model": cell.model, "competence": competence }),
                            ),
                        );
                    }
                }
                json!({
                    "node": cell.node,
                    "model": cell.model,
                    "voice": tissue::voice(cell),
                    "seen_to_add_nothing": cell.shadowed,
                    "role": cell.role.as_wire(),
                    "here": cell.is_local,
                    "reads": reads(&cell.node, cell.is_local),
                    "beyond": self.is_beyond(&cell.node, cell.is_local),
                    "checked": overall.as_ref().map(|row| row["checked"].clone()),
                    "right": overall.as_ref().map(|row| row["right"].clone()),
                    "competence": overall.as_ref().map(|row| row["competence"].clone()),
                    "strengths": strengths,
                    // What the cell is estimated to be worth in each dimension of a question,
                    // with a cautious lower bound: a cell that starts failing at code and still
                    // reasons well goes down in code and only there.
                    "dimensions": self.tissue_ledger.dimensions_of(&cell.node, &cell.model),
                })
            })
            .collect();
        // The same cells as the catalogue of experts the router keeps: which model serves
        // each declared niche and where its weights are, here or on another node.
        let mut experts = mesh_router::ExpertCatalog::new();
        for cell in &cells {
            let id = format!("{}@{}", cell.model, cell.node);
            let mut expert = if cell.is_local {
                mesh_router::Experto::local(&id, &cell.model, &cell.model)
            } else {
                mesh_router::Experto {
                    pesos: mesh_router::UbicacionPesos::Mesh {
                        model_id: cell.model.clone(),
                    },
                    ..mesh_router::Experto::local(&id, &cell.model, &cell.model)
                }
            };
            if let Some(niche) = cell.role.niche() {
                expert = expert.with_skill(niche);
            }
            // Two cells under one name are one entry: the catalogue refuses the second.
            let _ = experts.register(expert);
        }
        let niches: serde_json::Map<String, Value> = experts
            .skills()
            .into_iter()
            .map(|niche| {
                let serving: Vec<&str> = experts
                    .by_skill(niche)
                    .into_iter()
                    .map(|expert| expert.experto_id.as_str())
                    .collect();
                (niche.to_owned(), json!(serving))
            })
            .collect();
        let experts = experts
            .to_json()
            .ok()
            .and_then(|text| serde_json::from_str::<Value>(&text).ok());
        // Among the cells whose record cannot be told from the best one's, the one whose
        // answers cost fewest tokens: the router's own rule for a choice with cost
        // (`hybrid_policy`). It is said, not acted on: every cell still proposes.
        let records: Vec<(String, f64)> = cells
            .iter()
            .filter_map(|cell| Some((cell.node.clone(), f64::from(cell.competence?))))
            .collect();
        let doubts: std::collections::BTreeMap<String, f64> = rows
            .iter()
            .filter(|row| row["niche"].is_null())
            .filter_map(|row| {
                let (node, checked) = (row["node"].as_str()?, row["checked"].as_f64()?);
                let right = row["competence"].as_f64()?;
                // The standard error of a share: how far the record may be from the truth.
                Some((
                    node.to_owned(),
                    (right * (1.0 - right) / checked.max(1.0)).sqrt(),
                ))
            })
            .collect();
        let costs = self.tissue_ledger.tokens_an_answer();
        let with_cost = mesh_router::hybrid_policy::tabla_con_coste(&records, &doubts, &costs);
        let least_costly_among_the_best =
            mesh_router::hybrid_policy::elegir_con_coste(&with_cost, 1.0).map(|cell| {
                json!({ "node": cell.celda, "record": cell.mu, "tokens_an_answer": cell.tokens })
            });
        json!({
            "cells": listed,
            "least_costly_among_the_best": least_costly_among_the_best,
            // Every declared niche with the cells that serve it, and every cell as an expert:
            // its model, its niche and whether its weights are on this node or on another.
            "niches": niches,
            "experts": experts,
            "strongest": strongest
                .into_iter()
                .map(|(kind, (_, cell))| (kind, cell))
                .collect::<serde_json::Map<String, Value>>(),
            "measured_from": "answers that were checked against a reference, and nothing else",
        })
    }

    /// Reads from a peer's `/health` what its niche covers, when it is a specialist that says.
    fn learn_what_a_niche_covers(&self, health: &Value) {
        let role = health
            .pointer("/tissue/composition/role")
            .and_then(Value::as_str)
            .and_then(|raw| CellRole::parse(raw).ok());
        let covers = health
            .pointer("/tissue/composition/covers")
            .and_then(Value::as_str)
            .map(str::trim)
            .filter(|covers| !covers.is_empty());
        if let (Some(CellRole::Specialist(niche)), Some(covers)) = (role, covers) {
            self.niche_covers
                .write()
                .unwrap_or_else(std::sync::PoisonError::into_inner)
                .insert(niche, covers.to_owned());
        }
        // Whether that cell's node answers if a question is, whole, one its cell was taught.
        // The last thing it said is what holds; a node that does not say it is not asked.
        if let Some(node) = health.pointer("/node").and_then(Value::as_str) {
            let says = health
                .pointer("/tissue/composition/says_whole")
                .and_then(Value::as_bool)
                .unwrap_or(false);
            let mut whole = self
                .peer_says_whole
                .write()
                .unwrap_or_else(std::sync::PoisonError::into_inner);
            if says {
                whole.insert(node.to_owned());
            } else {
                whole.remove(node);
            }
        }
    }

    /// The adapter this cell published in its last round of learning, as it crosses to a peer:
    /// the round, the configuration and the weights of the adapter in base64. `404` when the
    /// cell is not learning or has published nothing yet.
    ///
    /// What is served is what the cell learnt, not what it learnt from: the directory holds
    /// adapters and the data file is somewhere else.
    #[must_use]
    pub fn own_adapter(&self) -> (u16, Value) {
        use base64::Engine as _;
        let Some(published) = self.adapter_dir.as_ref().map(|dir| dir.join("published")) else {
            return error_body(
                404,
                "this cell is not learning: it has no adapter to hand over",
            );
        };
        let round = std::fs::read_to_string(published.join("round.txt"))
            .ok()
            .and_then(|text| text.trim().parse::<u64>().ok());
        let config = std::fs::read_to_string(published.join("adapter_config.json")).ok();
        let weights = std::fs::read(published.join("adapter_model.safetensors")).ok();
        let (Some(round), Some(config), Some(weights)) = (round, config, weights) else {
            return error_body(404, "this cell has not published an adapter yet");
        };
        (
            200,
            json!({
                "node": self.node_id,
                "model": self.model,
                "round": round,
                "config": config,
                "weights": base64::engine::general_purpose::STANDARD.encode(weights),
            }),
        )
    }

    /// The adapters the peers of this cell publish, fetched by the node itself: with the token
    /// of the tissue and over whatever the cells speak. A peer that is not learning, or does
    /// not answer, is left out.
    pub async fn peers_adapters(&self) -> Value {
        let mut adapters: Vec<Value> = Vec::new();
        for peer in self.registry.snapshot().unwrap_or_default() {
            if peer.node_id == self.node_id {
                continue;
            }
            let Some(base) =
                self.peer_ingress_url(&mesh_router::NodeId::from(peer.node_id.as_str()))
            else {
                continue;
            };
            let Ok(endpoint) =
                crate::par::Endpoint::parse(&format!("{base}{}", super::ADAPTER_PATH))
            else {
                continue;
            };
            let Ok(reply) = crate::par::get(&endpoint, std::time::Duration::from_secs(120)).await
            else {
                continue;
            };
            if reply.status == 200
                && let Ok(adapter) = serde_json::from_str::<Value>(&reply.body)
            {
                adapters.push(adapter);
            }
        }
        json!({ "adapters": adapters })
    }

    /// Gives each cell its record on the kind of the question, share and count together,
    /// where the cell has been checked enough on that kind
    /// ([`TissueLedger::strengths_of_the_kind`]).
    fn strengths_of_the_kind(&self, cells: &mut [Cell], kind: Option<&str>) {
        self.tissue_ledger.strengths_of_the_kind(cells, kind);
    }

    /// The role declared by or for each known peer.
    #[must_use]
    pub fn peer_roles(&self) -> std::collections::BTreeMap<String, String> {
        self.peer_roles
            .read()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .iter()
            .map(|(node, role)| (node.clone(), role.as_wire()))
            .collect()
    }

    /// Records what a peer declared it reads besides text.
    pub(super) fn learn_peer_modalities(&self, node: &str, mut modalities: Vec<String>) {
        // Not a kind of input: a cell of 4.19.0 said it there, and it is kept apart.
        modalities.retain(|kind| kind != tissue::BEYOND);
        self.peer_modalities
            .write()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .insert(node.to_owned(), modalities);
    }

    /// Records whether a peer said its model is a service beyond this network. The last
    /// thing it said is what holds.
    pub(super) fn learn_peer_beyond(&self, node: &str, beyond: bool) {
        let mut far = self
            .peer_beyond
            .write()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        if beyond {
            far.insert(node.to_owned());
        } else {
            far.remove(node);
        }
    }

    /// Notes a cell this node did not know: if the tissue was already answering, the cell
    /// joined late, and stands behind the others until something was checked of it.
    pub(super) fn note_arrival(&self, node: &str) {
        if node == self.node_id || self.registry.get(node).ok().flatten().is_some() {
            return;
        }
        if self
            .tissue_ledger
            .requests
            .load(std::sync::atomic::Ordering::Relaxed)
            > 0
        {
            self.joined_late
                .write()
                .unwrap_or_else(std::sync::PoisonError::into_inner)
                .insert(node.to_owned());
        }
    }

    /// Whether `node` joined while the tissue was already answering.
    fn joined_late(&self, node: &str) -> bool {
        self.joined_late
            .read()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .contains(node)
    }

    /// Whether the model of `node` is a service beyond this network, by what the cell said.
    fn is_beyond(&self, node: &str, is_local: bool) -> bool {
        if is_local {
            return self.beyond;
        }
        self.peer_beyond
            .read()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .contains(node)
    }

    /// What `node` reads besides text: this cell's own declaration, or what is known of a peer.
    fn reads(&self, node: &str, is_local: bool) -> Vec<String> {
        if is_local {
            return self.modalities.clone();
        }
        self.peer_modalities
            .read()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .get(node)
            .cloned()
            .unwrap_or_default()
    }

    /// Records the role a peer declared in its announcement.
    pub(super) fn learn_peer_role(&self, node: &str, role: CellRole) {
        self.peer_roles
            .write()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .insert(node.to_owned(), role);
    }

    /// What `/health` publishes about the tissue path.
    #[must_use]
    pub fn tissue_report(&self) -> Value {
        json!({
            "mode": self.tissue.label(),
            "role": self.role.as_wire(),
            // The cells that failed several times in a row and are asked last until they answer.
            "down": self.tissue_ledger.down(),
            // The cells that joined while the tissue was answering: each stands behind the
            // others for a kind of question until something was checked of it there.
            "joined_late": *self
                .joined_late
                .read()
                .unwrap_or_else(std::sync::PoisonError::into_inner),
            // The cells that said they were leaving, or stopped answering their health, and
            // have not come back: they are not asked at all.
            "left": self.left(),
            // What this cell's niche covers, in its own words, when it is a specialist that
            // said so: what a cell reads to tell the kind of a question.
            "covers": self.role.niche().and_then(|niche| {
                self.niche_covers
                    .read()
                    .unwrap_or_else(std::sync::PoisonError::into_inner)
                    .get(niche)
                    .cloned()
            }),
            // This node says, asked, whether a question is whole one its cell was taught
            // ([`super::PromptRequest::held_whole`]): only a node that publishes this is
            // asked it. The questions themselves are published nowhere.
            "says_whole": !self.taught_questions.is_empty(),
            "peer_roles": self.peer_roles(),
            // What each cell reads besides text. A question about an image is only put to the
            // cells that appear here with `vision`.
            "reads": self.modalities,
            // Whether this cell's model is a service beyond this network, and the peers that
            // said so of themselves. By itself: it is not a kind of input.
            "beyond": self.beyond,
            "peer_beyond": *self
                .peer_beyond
                .read()
                .unwrap_or_else(std::sync::PoisonError::into_inner),
            "peer_reads": *self
                .peer_modalities
                .read()
                .unwrap_or_else(std::sync::PoisonError::into_inner),
            "width": self.tissue_policy.width,
            "min_cells": self.tissue_policy.min_cells,
            "relative_floor": self.tissue_policy.relative_floor,
            "record_reading": {
                "deviations": tissue::reading().deviations,
                "least": tissue::reading().least,
                "level": tissue::reading().level.name(),
            },
            "spread_after": self.tissue_spread_after,
            "first_one": self.tissue_first_one,
            "relay": self.tissue_relay,
            "in_hand_by_cell": *self
                .tissue_ledger
                .busy
                .lock()
                .unwrap_or_else(std::sync::PoisonError::into_inner),
            "doubt": self.tissue_doubt,
            "doubt_share": self.tissue_doubt_share,
            "doubt_asks": if self.tissue_doubt_asks_held { "held" } else { "nobody" },
            "weak_voices": if self.tissue_weak_voices_count { "count" } else { "silent" },
            "fact_rivals": if self.tissue_fact_rivals_checked { "checked" } else { "any" },
            "sureness": self.tissue_ledger.sureness_to_json(self.tissue_doubt_share),
            "ledger": self.tissue_ledger.to_json(),
            "memory": self
                .tissue_ledger
                .memory
                .as_ref()
                .map(|path| path.display().to_string()),
            // What each cell is known to get right, from answers that were checked. It is what
            // orders the cells and decides whom the tissue defers to when they disagree.
            "competence": self.tissue_ledger.checked_to_json(),
            // What the answers of each cell were worth on the questions somebody checked: how
            // often the tissue's answer was the cell's, and how often the others did not
            // settle on it without the cell, right and wrong. Read by nothing that decides.
            "worth": self.tissue_ledger.worth_to_json(),
            // What pairs of models did on the same checked tasks: which are one voice, and
            // which adds nothing to which. No name is read for it.
            "seen_together": self.tissue_ledger.seen_to_json(),
            // Which cell came over to which when two that disagreed looked again and agreed.
            "yields": self.tissue_ledger.yields_to_json(),
            // The programs each cell wrote when two did not agree, and how many came to one
            // of the answers given: it orders whom a program is asked of.
            "programs": self.tissue_ledger.programs_to_json(),
        })
    }

    /// Every cell this node can ask, with the selection that reaches it and what is known of
    /// it for a task of `niche`.
    /// Asks the fastest cell what kind of question this is, among `niches` and `general`.
    ///
    /// The fastest is the cell whose answers have taken least, by the pace the tissue keeps for
    /// every cell it asked alone; the local cell when nothing is known, because asking it costs
    /// no network. It is asked for one word and given a handful of tokens: a decision, not an
    /// answer. Returns the niche (`None` for `general`), or `None` when the
    /// cell said nothing usable, and the list of keywords stands. The first value says whether a
    /// cell was asked at all: that generation is paid either way.
    async fn what_the_question_needs(
        &self,
        request: &PromptRequest,
        cells: &[Cell],
        selections: &[ExpertSelection],
        niches: &[String],
        started: Instant,
    ) -> (bool, Option<Kind>) {
        let Some(fastest) = ({
            let pace = self
                .tissue_ledger
                .pace
                .lock()
                .unwrap_or_else(std::sync::PoisonError::into_inner);
            (0..cells.len())
                .filter(|index| cells[*index].unable.is_none())
                .min_by(|a, b| {
                    let key = |index: usize| {
                        let cell = &cells[index];
                        (
                            pace.get(&cell.node).copied().unwrap_or(f64::MAX),
                            u8::from(!cell.is_local),
                        )
                    };
                    let (pace_a, remote_a) = key(*a);
                    let (pace_b, remote_b) = key(*b);
                    pace_a.total_cmp(&pace_b).then(remote_a.cmp(&remote_b))
                })
        }) else {
            return (false, None);
        };
        let question: String = request.prompt.chars().take(1500).collect();
        let prompt = {
            let covers = self
                .niche_covers
                .read()
                .unwrap_or_else(std::sync::PoisonError::into_inner);
            tissue::kind_prompt(&question, niches, &covers)
        };
        let ask = PromptRequest {
            prompt,
            max_tokens: Some(6),
            temperature: Some(0.0),
            referencia: None,
            images: Vec::new(),
            wants: None,
            pieces: None,
            progress: None,
            ..request.clone()
        };
        let replies = self
            .ask_cells(&ask, selections, &[fastest], 6, started)
            .await;
        let said = replies
            .iter()
            .find_map(|(_, status, value)| text_of(*status, value))
            .unwrap_or_default();
        let kind = kind_said(said, niches);
        if kind.is_some() {
            TissueLedger::add(&self.tissue_ledger.classified_by_cell, 1);
        }
        (true, kind)
    }

    /// Gives each cell its voice and says which have been seen to add nothing, from what the
    /// node has seen pairs of models do ([`TissueLedger::seen`]).
    fn with_what_was_seen(&self, mut cells: Vec<Cell>, niche: Option<&str>) -> Vec<Cell> {
        let seen = self
            .tissue_ledger
            .seen
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        let voices = {
            let models: Vec<&str> = cells.iter().map(|cell| cell.model.as_str()).collect();
            tissue::voices_by_what_was_seen(&models, &seen)
        };
        for (cell, voice) in cells.iter_mut().zip(voices) {
            cell.voice = voice;
        }
        let hidden = tissue::shadowed(&cells, niche, &seen);
        for (cell, hidden) in cells.iter_mut().zip(hidden) {
            cell.shadowed = hidden;
        }
        // A specialist checked and found clearly poorer than another cell is not left alone.
        // In a niche of facts, where the tissue was told so, only by a cell checked there.
        let only_checked = self.only_rivals_checked_in(niche);
        let proven = tissue::still_proven_where(&cells, only_checked);
        for (cell, proven) in cells.iter_mut().zip(proven) {
            cell.proven = proven;
        }
        cells
    }

    /// Whether only a rival checked in `niche` takes a question of it from its specialist:
    /// the tissue was told so (`--tissue-fact-rivals checked`) and the niche is of facts.
    pub(super) fn only_rivals_checked_in(&self, niche: Option<&str>) -> bool {
        self.tissue_fact_rivals_checked && niche.is_some_and(|name| self.is_of_facts(name))
    }

    /// Whether a niche is of facts: a specialist described it, and it is not one of the
    /// general kinds of work, which any cell does more or less well.
    fn is_of_facts(&self, niche: &str) -> bool {
        self.niche_covers
            .read()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .contains_key(niche)
            && !tissue::GENERAL_KINDS.iter().any(|(kind, _)| *kind == niche)
    }

    /// Where the tissue was told so (`--tissue-weak-voices silent`), marks the cells
    /// established weak for this kind of question ([`Cell::voiceless`]).
    ///
    /// The share and the count are read **from one record**: that of the general kind of
    /// the question where the cell was checked enough on it, as its voice is weighed
    /// ([`Self::strengths_of_the_kind`]), and otherwise the record the cell was built
    /// with. That function replaced a cell's share and left the count of the record it
    /// had before (found reading this code, by an outside reviewer; it now gives both);
    /// what is established of a cell is not computed from a share of one record and a
    /// count of another.
    fn silence_the_weak(&self, cells: &mut [Cell], kind: Option<&str>) {
        if self.tissue_weak_voices_count {
            return;
        }
        self.tissue_ledger.mark_the_weak_and_the_able(cells, kind);
    }

    fn tissue_cells(
        &self,
        niche: Option<&str>,
        needs: &[&str],
        wanted: Option<&str>,
    ) -> (Vec<Cell>, Vec<ExpertSelection>) {
        let registry = self.build_registry();
        // What was checked of each cell is read for questions like this one. The key is the
        // one the answers are recorded under: `needs` holds a picture exactly when the
        // request carries one, and `wanted` is what the request wants.
        let carried = carried_key(needs.contains(&tissue::VISION), wanted);
        // An empty model is the router's wildcard and no skill is asked for: the roles decide
        // who answers, not the router's filter.
        let selections =
            self.router
                .route(&Query::new(String::new()), &registry, MAX_CELLS_CONSIDERED);
        let roles = self
            .peer_roles
            .read()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        let cells = selections
            .iter()
            .map(|selection| {
                let node = selection
                    .node
                    .as_ref()
                    .map_or_else(|| self.node_id.clone(), ToString::to_string);
                let role = if selection.is_local {
                    self.role.clone()
                } else {
                    roles.get(&node).cloned().unwrap_or_default()
                };
                // The share of right answers and the count behind it, from one reading.
                let record = self.tissue_ledger.record_of(
                    &node,
                    &selection.handle.model_id,
                    niche,
                    &carried,
                );
                let checked_here = niche.is_some_and(|niche| {
                    self.tissue_ledger
                        .measured_in(&node, &selection.handle.model_id, niche)
                });
                Cell {
                    // The competence of a cell comes from answers that were **checked** against
                    // a reference the caller sent, and from nothing else. The table of quality
                    // the node keeps for routing is filled, outside its judge's own bank, by a
                    // judge that scores without a reference: asked through the binary on 200
                    // tasks, that figure put one of three cells below the floor and the tissue
                    // recruited two cells in 199 of 200 requests. A cell nobody checked is
                    // unmeasured, and an unmeasured cell is always asked.
                    competence: record.map(|(share, _)| share),
                    checked_answers: record.map_or(0, |(_, answers)| answers),
                    unable: tissue::serves(&self.reads(&node, selection.is_local), needs, wanted),
                    proven: checked_here,
                    checked_in_niche: checked_here,
                    model: selection.handle.model_id.clone(),
                    is_local: selection.is_local,
                    role,
                    voice: String::new(),
                    shadowed: false,
                    on_probation: !selection.is_local && self.joined_late(&node),
                    beyond: self.is_beyond(&node, selection.is_local),
                    voiceless: false,
                    able_voice: false,
                    node,
                }
            })
            .collect();
        (self.with_what_was_seen(cells, niche), selections)
    }

    /// Where the pieces of the one cell that is asked go while it writes, for a caller
    /// that reads a stream. `None`: nothing is sent before the answer is whole.
    ///
    /// # Why it exists
    ///
    /// A caller that asked the tissue for a stream was told what the tissue was doing and
    /// then given the answer in one piece, whatever the tissue did: also when it put the
    /// question to one cell and returned what that cell wrote, unchanged. It waited for the
    /// whole of a generation it could have been reading.
    ///
    /// # What is sent, and as what
    ///
    /// A caller of the standard chat API adds up the pieces it is sent and cannot give one
    /// back. So a piece goes out as a piece of the answer only when nothing can take the
    /// answer's place once the cell starts: one cell is asked and no cell waits in reserve
    /// —a reserve is who is asked when the cell fails or says nothing, and whom a doubt
    /// needs before the cells held are asked—. If the cell then fails, the stream ends as
    /// an error.
    ///
    /// In every other case of one cell asked alone, what it writes may still be replaced.
    /// Its pieces go out as steps of the stream that carry no text of the answer
    /// (`hecate.writing`: the cell, the attempt, the number of the piece, the piece):
    /// a client of the standard API sees what it saw, silence and then the answer whole,
    /// and a client that knows the step can show the writing and put the answer in its
    /// place. Decided by four, each apart (report 23.108): a piece that may be taken back
    /// is never sent as a piece of the answer.
    ///
    /// The cell may be of this node or of another: a cell of another node is asked for its
    /// answer piece by piece through the door between cells
    /// ([`Self::forward_once_written`]), and one whose node does not stream answers whole,
    /// as before (report 23.109). It was only a cell of this node: with two machines the
    /// cell for a question is often not on the node that was asked, and its caller got
    /// nothing until the end.
    ///
    /// Not here: several cells asked at once are compared whole.
    ///
    /// Returns where the cell writes, and, when what it writes may be replaced, what is to
    /// be run beside the asking ([`Shown::forward`]): it passes each piece on as a step, in
    /// order, and ends when the asking does. It was a task of its own, and the answer could
    /// be ready and sent before the task had passed on the last pieces (an outside reader).
    fn written_as_it_is(
        &self,
        request: &PromptRequest,
        recruitment: &tissue::Recruitment,
        selections: &[ExpertSelection],
    ) -> (
        Option<tokio::sync::mpsc::UnboundedSender<String>>,
        Option<Shown>,
    ) {
        let nothing = (None, None);
        let Some(pieces) = request.pieces.as_ref() else {
            return nothing;
        };
        let [only] = recruitment.proposers.as_slice() else {
            return nothing;
        };
        let Some(selection) = selections.get(*only) else {
            return nothing;
        };
        if recruitment.reserve.is_empty() {
            return (Some(pieces.clone()), None);
        }
        let Some(progress) = request.progress.clone() else {
            return nothing;
        };
        let cell = selection
            .node
            .as_ref()
            .map_or_else(|| self.node_id.clone(), ToString::to_string);
        let (writing, written) = tokio::sync::mpsc::unbounded_channel::<String>();
        (
            Some(writing),
            Some(Shown {
                written,
                progress,
                cell,
                attempt: next_request_sequence(),
            }),
        )
    }

    /// Asks one cell for its own answer to the request, under the id the tissue will name if
    /// it stops waiting for it.
    async fn ask_cell(
        &self,
        request: &PromptRequest,
        selection: &ExpertSelection,
        max_tokens: u32,
        started: Instant,
        id: String,
        written: Option<tokio::sync::mpsc::UnboundedSender<String>>,
    ) -> (u16, Value) {
        let model = selection.handle.model_id.clone();
        if selection.is_local {
            let _turn = self.turn_for_the_tissue().await;
            return self
                .complete_locally(
                    // A proposal is compared whole with the others before anything is
                    // answered: its pieces go nowhere. Those of a cell asked alone go where
                    // the tissue says ([`Self::written_as_it_is`]).
                    super::Question {
                        pieces: written.as_ref(),
                        ..super::Question::of(request)
                    },
                    max_tokens,
                    &model,
                    selection,
                    "proposed for the tissue".to_owned(),
                    started,
                )
                .await;
        }
        // A cell of another node asked alone writes where the tissue says as well: its
        // node is asked for the answer piece by piece.
        self.forward_once_written(
            request,
            selection,
            max_tokens,
            &model,
            Some(id),
            written.as_ref(),
        )
        .await
    }

    /// Tells the cells the tissue stopped waiting for that their answer is no longer wanted.
    ///
    /// # Why it exists
    ///
    /// The tissue dropped the request of a cell it stopped waiting for, which closed a
    /// connection and nothing else: the cell serves a request of the tissue in a task of its
    /// own and went on generating to the end, for nobody. Every answer the tissue settled
    /// early, and every cell that was too slow, left an engine busy; it is what made a node's
    /// own answer slow while the tissue worked. A cell on this node needs no telling: dropping
    /// its request closes the connection to its engine.
    fn release_the_cells_not_waited_for(
        &self,
        selections: &[ExpertSelection],
        asked: &[(usize, String)],
        replies: &[(usize, u16, Value)],
    ) {
        let mut left: Vec<ExpertSelection> = Vec::new();
        let mut ids: Vec<String> = Vec::new();
        for (index, id) in asked {
            if replies.iter().any(|(answered, ..)| answered == index) {
                continue;
            }
            if let Some(selection) = selections.get(*index).filter(|one| !one.is_local) {
                left.push(selection.clone());
                ids.push(id.clone());
            }
        }
        if !left.is_empty() {
            // No winner among them: every one is told.
            let told = self.cancel_remotes(&left, &ids, usize::MAX);
            TissueLedger::add(&self.tissue_ledger.released, told as u64);
        }
    }

    /// Asks a set of cells at once and returns each reply with the index of its cell.
    async fn ask_cells(
        &self,
        request: &PromptRequest,
        selections: &[ExpertSelection],
        indices: &[usize],
        max_tokens: u32,
        started: Instant,
    ) -> Vec<(usize, u16, Value)> {
        self.ask_cells_with_patience(
            request,
            selections,
            indices,
            max_tokens,
            started,
            (None, Known::default()),
        )
        .await
    }

    /// As [`Self::ask_cells`], waiting for the cells that have not answered only a few times
    /// what the first one of them took (`patience` is the least it waits).
    ///
    /// The rounds after the first —a cell called up from the reserve, the cells asked when one
    /// doubts, the ones asked on a disagreement— waited for their slowest cell without limit:
    /// the patience of the first round was not theirs.
    async fn ask_cells_with_patience(
        &self,
        request: &PromptRequest,
        selections: &[ExpertSelection],
        indices: &[usize],
        max_tokens: u32,
        started: Instant,
        (patience, known): (Option<std::time::Duration>, Known),
    ) -> Vec<(usize, u16, Value)> {
        self.ask_cells_written(
            request,
            selections,
            indices,
            max_tokens,
            started,
            (patience, known, None),
        )
        .await
    }

    /// [`Self::ask_cells_with_patience`], and with `written` the one cell asked writes there
    /// as it answers (of several cells nothing is written: they are compared whole).
    async fn ask_cells_written(
        &self,
        request: &PromptRequest,
        selections: &[ExpertSelection],
        indices: &[usize],
        max_tokens: u32,
        started: Instant,
        (patience, known, written): (
            Option<std::time::Duration>,
            Known,
            Option<tokio::sync::mpsc::UnboundedSender<String>>,
        ),
    ) -> Vec<(usize, u16, Value)> {
        self.ask_cells_until(
            request,
            selections,
            indices,
            Asking {
                max_tokens,
                started,
                patience,
                alone_for: None,
                known,
                written,
            },
            |_, _| false,
        )
        .await
    }

    /// As [`Self::ask_cells`], and stops waiting as soon as `enough(replies, still_waiting)`
    /// says the cells that have not answered cannot change the outcome (`still_waiting` are
    /// their indices). Their requests are dropped, and the cells are told to stop
    /// ([`Self::release_the_cells_not_waited_for`]).
    async fn ask_cells_until(
        &self,
        request: &PromptRequest,
        selections: &[ExpertSelection],
        indices: &[usize],
        asking: Asking,
        enough: impl Fn(&[(usize, u16, Value)], &[usize]) -> bool,
    ) -> Vec<(usize, u16, Value)> {
        let Asking {
            max_tokens,
            started,
            patience,
            alone_for,
            known,
            written,
        } = asking;
        // Pieces are of one cell asked alone: of several, the answers are compared whole.
        let written = written.filter(|_| indices.len() == 1);
        let record = |index: usize| {
            known
                .records
                .iter()
                .find(|(of, _)| *of == index)
                .map(|(_, record)| *record)
        };
        let mut pending: Vec<(usize, ForwardFuture<'_>)> = Vec::new();
        // The id each cell was asked under: what it is told to stop by.
        let mut asked: Vec<(usize, String)> = Vec::new();
        for index in indices {
            let Some(selection) = selections.get(*index) else {
                continue;
            };
            let id = format!(
                "tissue-{:016x}-{}",
                super::process_salt(),
                next_request_sequence()
            );
            asked.push((*index, id.clone()));
            pending.push((
                *index,
                Box::pin(self.ask_cell(
                    request,
                    selection,
                    max_tokens,
                    started,
                    id,
                    written.clone(),
                )),
            ));
        }
        let name = |index: usize| {
            selections
                .get(index)
                .and_then(|selection| selection.node.as_ref())
                .map_or_else(|| self.node_id.clone(), ToString::to_string)
        };
        request.tell(
            || json!({ "asked": asked.iter().map(|(index, _)| name(*index)).collect::<Vec<_>>() }),
        );
        let mut replies = Vec::with_capacity(pending.len());
        let asked_at = Instant::now();
        // A cell that is late again and again is asked like the others and the round is not
        // held for it, except one round in so many ([`TissueLedger::held_for_the_late`]). Not
        // in an examination, where every cell is waited for, nor for a cell asked alone.
        let judged_by_time = patience.is_some() && alone_for.is_none() && asked.len() > 1;
        let names: Vec<String> = asked.iter().map(|(index, _)| name(*index)).collect();
        let held_for_the_late = !judged_by_time || self.tissue_ledger.held_for_the_late(&names);
        let mut the_time_ran_out = false;
        // Until when the cells that have not answered are waited for: set when the first one
        // answers something, from how long it took. A cell asked alone has nobody to be
        // compared with and is given `alone_for` from the start.
        let mut until: Option<Instant> = alone_for.map(|limit| asked_at + limit);
        let alone = alone_for.is_some();
        // While only poorer cells have answered and a clearly better one has not, the tissue
        // holds on for it, up to this.
        let mut held_until: Option<Instant> = None;
        loop {
            let next = match until.or(held_until) {
                Some(deadline) => {
                    let raced = tokio::time::timeout_at(deadline.into(), race_first(pending)).await;
                    // The cells still to answer took too long beside the ones that did.
                    let Ok(next) = raced else {
                        the_time_ran_out = true;
                        break;
                    };
                    next
                }
                None => race_first(pending).await,
            };
            let Some((index, (status, value), rest)) = next else {
                break;
            };
            if (until.is_none() || alone)
                && let Some(least) = patience
                && text_of(status, &value).is_some()
            {
                let still: Vec<Option<f32>> =
                    rest.iter().map(|(other, _)| record(*other)).collect();
                if alone || tissue::starts_the_wait(record(index), &still) {
                    let took = asked_at.elapsed();
                    until = Some(asked_at + (took * super::TISSUE_PATIENCE_FACTOR).max(least));
                } else if held_until.is_none() {
                    held_until = Some(asked_at + least * tissue::HELD_FOR_A_BETTER_CELL);
                }
            }
            request.tell(|| {
                json!({
                    "answered": name(index),
                    "with_an_answer": text_of(status, &value).is_some(),
                    "ms": u64::try_from(asked_at.elapsed().as_millis()).unwrap_or(u64::MAX),
                })
            });
            replies.push((index, status, value));
            pending = rest;
            let waiting: Vec<usize> = pending.iter().map(|(index, _)| *index).collect();
            if !waiting.is_empty() && enough(&replies, &waiting) {
                break;
            }
            // Only cells that are late again and again are still to answer, and a cell that
            // is in time has answered with something: the round is not held for them.
            if !held_for_the_late
                && !waiting.is_empty()
                && waiting
                    .iter()
                    .all(|index| self.tissue_ledger.is_late(&name(*index)))
            {
                let mut heard: Vec<&str> = replies
                    .iter()
                    .filter(|(_, status, value)| text_of(*status, value).is_some())
                    .filter_map(|(index, ..)| known.families.get(*index).map(String::as_str))
                    .collect();
                heard.sort_unstable();
                heard.dedup();
                if heard.len() >= FAMILIES_BEFORE_NOT_HOLDING {
                    TissueLedger::add(&self.tissue_ledger.not_held_for_the_late, 1);
                    break;
                }
            }
        }
        if judged_by_time {
            let answered: Vec<String> = replies
                .iter()
                .filter(|(_, status, value)| text_of(*status, value).is_some())
                .map(|(index, ..)| name(*index))
                .collect();
            let silent: Vec<String> = if the_time_ran_out {
                asked
                    .iter()
                    .filter(|(index, _)| !replies.iter().any(|(answered, ..)| answered == index))
                    .map(|(index, _)| name(*index))
                    .collect()
            } else {
                Vec::new()
            };
            self.tissue_ledger.note_the_wait(&answered, &silent);
        }
        self.release_the_cells_not_waited_for(selections, &asked, &replies);
        replies
    }

    /// Sends the synthesis task to a cell, without scoring the reply.
    ///
    /// It does not go through [`Self::forward_once`] on purpose. That function scores what the
    /// peer answers against the prompt it was sent and records the score as the peer's quality;
    /// here the prompt is the synthesis task, and a score against it would write into the
    /// routing table a measurement of a question nobody asked.
    async fn ask_to_synthesize(
        &self,
        task: &str,
        images: &[String],
        selection: &ExpertSelection,
        max_tokens: u32,
        started: Instant,
    ) -> (u16, Value) {
        let model = selection.handle.model_id.clone();
        if selection.is_local {
            let _turn = self.turn_for_the_tissue().await;
            return self
                .complete_locally(
                    super::Question {
                        prompt: task,
                        images,
                        wants: None,
                        pieces: None,
                        // The cell that composes is asked for its one best answer.
                        sampling: (None, None),
                        stop: &[],
                        without_confidence: false,
                    },
                    max_tokens,
                    &model,
                    selection,
                    "composed for the tissue".to_owned(),
                    started,
                )
                .await;
        }
        let Some(node) = selection.node.as_ref() else {
            return error_body(500, "a remote cell without a node");
        };
        let Some(peer) = self.peer_ingress_url(node) else {
            return error_body(502, &format!("the cell {node} announces no ingress"));
        };
        let payload = PromptRequest {
            prompt: task.to_owned(),
            model_id: Some(model),
            max_tokens: Some(max_tokens),
            // One hop consumed: the cell answers itself, it does not start a tissue of its own.
            hops: 1,
            // And it does not ask for a review of a synthesis.
            es_revision: true,
            protocol_version: Some(version_que_exige(!images.is_empty(), false)),
            // The cell that composes sees what the cells that proposed saw.
            images: images.to_vec(),
            ..PromptRequest::default()
        };
        let (Ok(body), Ok(endpoint)) = (
            serde_json::to_string(&payload),
            Endpoint::parse(&format!("{peer}{COMPLETIONS_PATH}")),
        ) else {
            return error_body(
                502,
                &format!("the synthesis task could not be sent to {node}"),
            );
        };
        let sent = Instant::now();
        match post_json(&endpoint, &body, self.forward_timeout).await {
            Ok(response) => {
                // A busy service and a model that wrote nothing are neither a failure nor an
                // answer of the cell: read in the one place that reads a reply for that.
                match self.reliability.note_reply(
                    node.as_str(),
                    response.status,
                    &response.body,
                    sent,
                ) {
                    super::Noted::Busy(ocupado) => {
                        warn!(peer = %node, ocupado, "the peer's service is busy: it is left alone for a moment");
                    }
                    super::Noted::Nothing(vacios) => {
                        warn!(peer = %node, vacios, "the peer's model spent its room and wrote nothing");
                    }
                    super::Noted::Failed(fallos) if response.status >= 500 => {
                        warn!(peer = %node, fallos, "the peer answered a server error");
                    }
                    super::Noted::Failed(fallos) => {
                        warn!(peer = %node, fallos, status = response.status, "the peer refused this node");
                    }
                    super::Noted::Answered(_) | super::Noted::Refused => {}
                }
                serde_json::from_str::<Value>(&response.body).map_or_else(
                    |_| {
                        error_body(
                            502,
                            &format!("the cell {node} answered something that is not JSON"),
                        )
                    },
                    |value| (response.status, value),
                )
            }
            Err(error) => {
                self.reliability.registrar_fallo(node.as_str());
                error_body(502, &format!("the cell {node} did not answer: {error}"))
            }
        }
    }

    /// The best-placed cell composes one answer out of proposals that disagree.
    ///
    /// The synthesizer works the question out, so it is given the whole ceiling of the node and
    /// not the caller's bound, which was sized for a bare answer: a working cut short has no
    /// conclusion.
    async fn synthesize(&self, the: &Disagreement<'_>, niche: Option<&str>) -> Composed {
        let Some(cell) = tissue::synthesizer(the.cells, the.proposals, niche) else {
            return Composed::default();
        };
        let Some(selection) = the.selections.get(cell) else {
            return Composed::default();
        };
        let task = tissue::synthesis_prompt(&the.request.prompt, the.proposals, the.groups);
        the.request
            .tell(|| json!({ "composing": the.cells.get(cell).map(|cell| cell.node.clone()) }));
        let (status, mut value) = self
            .ask_to_synthesize(
                &task,
                &the.request.images,
                selection,
                self.max_tokens_cap,
                the.started,
            )
            .await;
        let mut composed = Composed {
            generations: 1,
            by: Some(cell),
            ..Composed::default()
        };
        let Some(reply) = text_of(status, &value).map(str::to_owned) else {
            warn!(
                node = %self.node_id,
                cell = %the.cells[cell].node,
                status,
                "the synthesizer did not answer: the tissue chooses instead"
            );
            return composed;
        };
        // The answer is the conclusion; the working that led to it is kept, apart, for whoever
        // wants to read why.
        let (conclusion, working) = tissue::split_conclusion(&reply);
        if let Some(map) = value.as_object_mut() {
            map.insert("text".to_owned(), json!(conclusion));
            composed.working = working;
        }
        composed.answer = Some((status, value));
        composed
    }

    /// A cell writes a program for the question, the program is run, and what it prints is
    /// looked for among the answers the cells gave.
    ///
    /// The cell asked is the one with the best record among those that proposed. It is shown
    /// the question alone, not the answers: a program written to reach an answer already on
    /// the table checks nothing. The answer it points to is taken only when what the program
    /// printed is one, and only one, of the answers given; a program that prints something
    /// else, fails or is refused changes nothing, and the tissue goes on as it would have.
    async fn compute_between(&self, the: &Disagreement<'_>) -> Computed {
        let Some(python) = self.tissue_compute.clone() else {
            return Computed::default();
        };
        let record = |cell: usize| {
            the.cells
                .get(cell)
                .and_then(|cell| cell.competence)
                .unwrap_or(0.5)
        };
        // Who writes: the cell whose programs have come to something most often, and between
        // two that are level there, the one with the best record of answers. The cell that
        // answers best is not the one that writes best — of two general cells a hundredth
        // apart in what they got right, one wrote programs that pointed to an answer on 79
        // tasks of 157 and the other on 57 (report, 23.41) — and no name is read for it.
        let wrote = |cell: usize| {
            the.cells.get(cell).map_or(0.5, |cell| {
                self.tissue_ledger.programs_pointed(&cell.node, &cell.model)
            })
        };
        let mut writers: Vec<usize> = the.proposals.iter().map(|proposal| proposal.cell).collect();
        writers.sort_by(|a, b| {
            wrote(*b)
                .total_cmp(&wrote(*a))
                .then_with(|| record(*b).total_cmp(&record(*a)))
                .then_with(|| a.cmp(b))
        });
        writers.dedup();
        // A second cell is asked only when the first gave nothing that ran, and no third.
        let mut computed = Computed::default();
        for writer in writers.into_iter().take(2) {
            let asked = computed.asked;
            computed = self.a_program_of(writer, the, &python).await;
            computed.asked += asked;
            if let (Some(cell), Some(_)) = (the.cells.get(writer), computed.by) {
                self.tissue_ledger.record_program(
                    &cell.node,
                    &cell.model,
                    computed.matched.is_some(),
                );
            }
            if computed.printed.is_some() {
                break;
            }
        }
        // Kept with what was checked: a node started again knows who writes.
        if computed.asked > 0 {
            self.tissue_ledger.remember_soon();
        }
        computed
    }

    /// One cell is asked for a program for the question and what it wrote is run.
    async fn a_program_of(
        &self,
        writer: usize,
        the: &Disagreement<'_>,
        python: &std::path::Path,
    ) -> Computed {
        let python = python.to_path_buf();
        let Some(selection) = the.selections.get(writer) else {
            return Computed::default();
        };
        let task = tissue::program_prompt(&the.request.prompt);
        let (status, value) = self
            .ask_to_synthesize(
                &task,
                &the.request.images,
                selection,
                self.max_tokens_cap,
                the.started,
            )
            .await;
        let mut computed = Computed {
            asked: 1,
            by: Some(writer),
            ..Computed::default()
        };
        let Some(program) = text_of(status, &value).and_then(crate::compute::program_in) else {
            computed.why = Some("the cell wrote no program".to_owned());
            return computed;
        };
        let ran = tokio::task::spawn_blocking(move || {
            crate::compute::run(&python, &program, crate::compute::LIMIT)
        })
        .await;
        match ran {
            Ok(Ok(printed)) => {
                let is: Vec<usize> = the
                    .groups
                    .iter()
                    .enumerate()
                    .filter(|(_, members)| {
                        members
                            .first()
                            .and_then(|position| the.proposals.get(*position))
                            .is_some_and(|proposal| tissue::same_answer(&printed, &proposal.text))
                    })
                    .map(|(group, _)| group)
                    .collect();
                match is.as_slice() {
                    [one] => computed.matched = Some(*one),
                    [] => computed.why = Some("it is none of the answers given".to_owned()),
                    _ => computed.why = Some("it is more than one of the answers given".to_owned()),
                }
                computed.printed = Some(printed);
            }
            Ok(Err(why)) => computed.why = Some(why),
            Err(error) => computed.why = Some(error.to_string()),
        }
        computed
    }

    /// The cells that disagreed are each shown every conclusion and work the question out once
    /// more.
    ///
    /// It is mutual correction, not a judge: no cell is put above the others, and what counts
    /// is whether they then agree. An answer comes out only if they do; otherwise the caller
    /// chooses among the first proposals.
    async fn reconcile(&self, the: &Disagreement<'_>) -> Composed {
        // Every cell that looks again is given the same text: every answer without a name, and
        // "work it out yourself". Showing a cell its own answer as its own, and asking it to
        // keep it unless it found the step that was wrong, was built and measured (report,
        // 23.39): six tasks worse of 160, and fewer right where the cells came to agree. Taken
        // out.
        let task = tissue::synthesis_prompt(&the.request.prompt, the.proposals, the.groups);
        let mut pending: Vec<(usize, ForwardFuture<'_>)> = Vec::new();
        // One cell of each family looks again, the best placed: cells of one family are one
        // voice when the answers are counted, and each of them wrote a second answer of up to
        // the node's ceiling of tokens for a voice that was already there.
        let mut families: Vec<String> = Vec::new();
        for proposal in the.proposals {
            let kin = the
                .cells
                .get(proposal.cell)
                .map(|cell| tissue::voice(cell).to_owned())
                .unwrap_or_default();
            if families.contains(&kin) {
                continue;
            }
            families.push(kin);
            if let Some(selection) = the.selections.get(proposal.cell) {
                pending.push((
                    proposal.cell,
                    Box::pin(self.ask_to_synthesize(
                        &task,
                        &the.request.images,
                        selection,
                        self.max_tokens_cap,
                        the.started,
                    )),
                ));
            }
        }
        let asked = pending.len();
        the.request.tell(|| {
            json!({
                "looking_again": pending
                    .iter()
                    .filter_map(|(index, _)| the.cells.get(*index).map(|cell| cell.node.clone()))
                    .collect::<Vec<_>>(),
            })
        });
        let mut second: Vec<(usize, u16, Value)> = Vec::with_capacity(asked);
        // The cells that have not answered are waited for a few times what the first one took,
        // as in every other round.
        let asked_at = Instant::now();
        let mut until: Option<Instant> = None;
        loop {
            let next = match until {
                Some(deadline) => {
                    match tokio::time::timeout_at(deadline.into(), race_first(pending)).await {
                        Ok(next) => next,
                        Err(_) => break,
                    }
                }
                None => race_first(pending).await,
            };
            let Some((index, (status, value), rest)) = next else {
                break;
            };
            if until.is_none() && text_of(status, &value).is_some() {
                until = Some(
                    asked_at
                        + (asked_at.elapsed() * super::TISSUE_PATIENCE_FACTOR)
                            .max(self.tissue_patience),
                );
            }
            second.push((index, status, value));
            pending = rest;
        }
        let mut composed = Composed {
            // Every cell that was asked started generating, answered in time or not.
            generations: asked,
            ..Composed::default()
        };
        let answered: Vec<(usize, &str)> = second
            .iter()
            .filter_map(|(index, status, value)| Some((*index, text_of(*status, value)?)))
            .collect();
        let texts: Vec<&str> = answered.iter().map(|(_, text)| *text).collect();
        let revised: Vec<Proposal> = answered
            .iter()
            .zip(tissue::split_conclusions(&texts))
            .map(|((index, _), (conclusion, working))| Proposal {
                cell: *index,
                text: conclusion,
                working,
                confidence: None,
            })
            .collect();
        composed.second_conclusions = revised
            .iter()
            .map(|proposal| (proposal.cell, proposal.text.clone()))
            .collect();
        // One voice that came back is not an agreement.
        let judged = tissue::judge(the.cells, &revised, 0);
        let again = match judged.agreement {
            Agreement::Empty => Vec::new(),
            Agreement::Unanimous(_) => vec![(0..revised.len()).collect()],
            Agreement::Divided(again) => again,
        };
        let agreed = match again.len() {
            1 if revised.len() > 1 => Some(0),
            0 | 1 => None,
            _ => judged
                .settled
                .and_then(|group| again.get(group))
                .and_then(|members| members.first().copied()),
        };
        composed.looked_again = second
            .iter()
            .map(|(index, ..)| {
                let group = revised
                    .iter()
                    .position(|proposal| proposal.cell == *index)
                    .and_then(|position| {
                        again.iter().position(|members| members.contains(&position))
                    });
                (*index, group)
            })
            .collect();
        let Some(proposal) = agreed.and_then(|position| revised.into_iter().nth(position)) else {
            return composed;
        };
        if let Some((_, status, mut value)) = second
            .into_iter()
            .find(|(index, ..)| *index == proposal.cell)
        {
            if let Some(map) = value.as_object_mut() {
                map.insert("text".to_owned(), json!(proposal.text));
            }
            composed.working = proposal.working;
            composed.answer = Some((status, value));
        }
        composed
    }

    /// Answers a request as a tissue. `None` when fewer than two cells qualify: the caller then
    /// takes the single-expert path, which is the right one for a tissue of one.
    pub(super) async fn tissue_answer(
        &self,
        request: &PromptRequest,
        max_tokens: u32,
        started: Instant,
    ) -> Option<(u16, Value)> {
        // A question that is, whole, one a cell was taught: that cell alone, and what it
        // says stands. If the cell gives no answer the question is served as any other.
        if let Some((node, model)) = self.holder_of_the_whole(request, max_tokens, started).await
            && let Some((status, mut answer)) = Box::pin(self.tissue_answer_whole(
                request,
                max_tokens,
                started,
                HandedOn::Whole(&node, &model),
            ))
            .await
            && status < 400
        {
            TissueLedger::add(&self.tissue_ledger.taught_whole, 1);
            if let Some(report) = answer.get_mut("tissue").and_then(Value::as_object_mut) {
                report.insert(
                    "taught_whole".to_owned(),
                    json!({ "holder": { "node": node, "model": model } }),
                );
            }
            return Some((status, answer));
        }
        if self.tissue_relay
            && let Some(answer) = self.relayed(request, max_tokens, started).await
        {
            return Some(answer);
        }
        self.tissue_answer_whole(request, max_tokens, started, HandedOn::No)
            .await
    }

    /// The cell a question was taught to, when the question is that taught question whole
    /// and nothing else: its node and its model. `None`: the question is served as before.
    ///
    /// # Why it exists
    ///
    /// A fact that was made up and taught to one cell is known to that cell and to no
    /// other. The question that asks it went first to the cell with the best record, which
    /// cannot know it, and, when the taught cell answered unsure, to every cell that
    /// writes: on the 36 such tasks of an exam, 75 generations where 36 would do, and the
    /// tissue a task under the taught cell alone (report 23.145; decided three of three).
    ///
    /// Which questions a cell was taught with only its own node knows, and they stay there
    /// (the vision's point 13: the data never leaves its machine). This node looks in its
    /// own; of a specialist of facts on another node, whose niche the question is in, it
    /// asks **only whether** the question is one of them whole
    /// ([`super::PromptRequest::held_whole`]): yes or no, no generation, and only of a node
    /// that said it answers that.
    ///
    /// Whole is character for character ([`tissue::taught_question_whole`]): what the cell
    /// then says stands with nobody asked after it, so a question that only resembles a
    /// taught one must not be taken for it. Not found whole, nothing changes.
    async fn holder_of_the_whole(
        &self,
        request: &PromptRequest,
        max_tokens: u32,
        started: Instant,
    ) -> Option<(String, String)> {
        if request.wants.is_some()
            || request.referencia.is_some()
            || request.held_for.is_some()
            || !request.images.is_empty()
        {
            return None;
        }
        if tissue::taught_question_whole(&request.prompt, &self.taught_questions).is_some() {
            return Some((self.node_id.clone(), self.model.clone()));
        }
        let niche = tissue::niche_by_what_it_covers(
            &request.prompt,
            &self
                .niche_covers
                .read()
                .unwrap_or_else(std::sync::PoisonError::into_inner),
        )?;
        if !self.is_of_facts(&niche) {
            return None;
        }
        let says: Vec<String> = self
            .peer_says_whole
            .read()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .iter()
            .cloned()
            .collect();
        if says.is_empty() {
            return None;
        }
        let (cells, selections) = self.tissue_cells(Some(&niche), &[], None);
        for (cell, selection) in cells.iter().zip(&selections) {
            if selection.is_local
                || cell.role.niche() != Some(niche.as_str())
                || !says.contains(&cell.node)
            {
                continue;
            }
            // The question and nothing else of the request: not who asks, not its
            // conversation, not how it wants the answer. The reply is one word, whole.
            let asked = PromptRequest {
                prompt: request.prompt.clone(),
                hops: request.hops,
                held_for: Some(request.prompt.clone()),
                held_whole: true,
                ..PromptRequest::default()
            };
            TissueLedger::add(&self.tissue_ledger.taught_whole_asked, 1);
            let id = format!("whole-{}", started.elapsed().as_nanos());
            let (status, value) = self
                .ask_cell(&asked, selection, max_tokens, started, id, None)
                .await;
            if status < 400 && value.get("held_whole").and_then(Value::as_bool) == Some(true) {
                return Some((cell.node.clone(), cell.model.clone()));
            }
        }
        None
    }

    /// The cell that holds what a question needs and the others lack, when it is far poorer
    /// than one of the others at the kind of work the question asks for.
    ///
    /// # Why it exists
    ///
    /// Every question was answered whole by one cell, or by several that each answered it
    /// whole. A question that needs to read a picture **and** to work something out went to
    /// the cells that read pictures, which are poor at working things out, and the cells that
    /// are good at it never saw what was in the picture. Nothing one cell said ever reached
    /// another as what it starts from, so nothing could come of two cells that no one of them
    /// has.
    ///
    /// Two things make a cell the holder: it reads a kind of input the question carries, or it
    /// is the specialist of the niche the question is in. The same rule serves both, and it is
    /// decided by what was **checked** of the cells on the general kind of the question; no
    /// cell and no pair of kinds is named. With nothing checked, nothing is handed on.
    fn holder_for(&self, request: &PromptRequest) -> Option<Handing> {
        if request.wants.is_some() || request.referencia.is_some() {
            return None;
        }
        let kind = format!("kind:{}", tissue::kind_of(&request.prompt)?);
        let niche = tissue::niche_by_what_it_covers(
            &request.prompt,
            &self
                .niche_covers
                .read()
                .unwrap_or_else(std::sync::PoisonError::into_inner),
        );
        let needs: &[&str] = if request.images.is_empty() {
            &[]
        } else {
            &[tissue::VISION]
        };
        let by_reading = !needs.is_empty();
        if !by_reading && niche.is_none() {
            return None;
        }
        // A niche of **facts**: one its specialist described, whose name is not itself one of
        // the general kinds of work. The specialist of `code` is asked for the work, and
        // what was checked of it is its work; the specialist of the valves of a plant is
        // asked what it was taught, and what was checked of it is its facts.
        let described: std::collections::BTreeMap<String, String> = self
            .niche_covers
            .read()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .clone();
        let of_facts = |name: &str| {
            described.contains_key(name)
                && !tissue::GENERAL_KINDS.iter().any(|(kind, _)| *kind == name)
        };
        let held_as_facts = !by_reading && niche.as_deref().is_some_and(of_facts);
        // Held as facts, the question is handed on only when it asks for a kind of work by
        // words that are not the niche's own: something must be left for another cell. A
        // word that is in both counts as the niche's, so a question may go whole that could
        // have been handed on: the side on which nothing is made worse.
        let kind = if held_as_facts {
            let covers = described.get(niche.as_deref()?)?;
            format!("kind:{}", tissue::kind_beside(&request.prompt, covers)?)
        } else {
            kind
        };
        let (cells, selections) = self.tissue_cells(niche.as_deref(), needs, None);
        // Who holds it: the cells that read what the question carries, or, where it carries
        // nothing but words, the specialists of its niche.
        let holds = |cell: &Cell| {
            if by_reading {
                cell.unable.is_none()
            } else {
                cell.role.niche() == niche.as_deref()
            }
        };
        // What was checked of a cell on this kind of work, or, where too little of that
        // kind was ever checked, on everything. Asked with only the record of the kind, the
        // relay was never taken on 150 tasks made for it: the tissue had been taught eighty
        // questions and not ten of them were of the kind the tasks were told to be by their
        // words, so no cell had a record there (report, 23.82).
        //
        // "Everything" is everything asked in words alone ([`IN_WORDS`]): what goes on from
        // the holder is a question in words, and a cell that reads pictures has answers to
        // pictures in its whole record, right ones, that say nothing of how it works a sum.
        //
        // A cell that **keeps facts** (the specialist of a niche of facts, above) is asked
        // the questions of that niche and no others, so everything checked of it, under
        // whatever key, is its facts, and those it has right: read as its record at the
        // work, a specialist that knew its facts was held as good at sums as the cells
        // checked at sums, and the relay was taken on none of 36 questions that needed a
        // fact and a sum (reports 23.82, 23.84). The ledger cannot tell which of its rows
        // came from a question of its niche, so, where a question is held as facts, nothing
        // checked of such a cell is read as what it does at a kind of work, as holder or
        // among the others. That is a rule and not a measurement: a cell nothing is known
        // of at the work stands as not shown able at it, as every holder by a niche already
        // did. Where the question is held by what it carries (a picture), nothing changes.
        let of = |cell: &Cell, key: &str| {
            self.tissue_ledger
                .measured_in(&cell.node, &cell.model, key)
                .then(|| {
                    self.tissue_ledger
                        .competence(&cell.node, &cell.model, Some(key))
                })
                .flatten()
        };
        let keeps_facts = |cell: &Cell| held_as_facts && cell.role.niche().is_some_and(of_facts);
        let record = |cell: &Cell| {
            if keeps_facts(cell) {
                return None;
            }
            of(cell, &kind).or_else(|| of(cell, IN_WORDS))
        };
        // The holder that would be asked: the first the tissue would have put the question
        // to, among those something is known of. It is **its** record that is compared, not
        // the best of the holders': a good holder must not hide that a poor one is asked. A
        // holder that reads and was never checked on this kind of work may be good at it, and
        // is passed over. A specialist is not examined outside its niche, and by its role it
        // is not asked there either: it stands as not shown able at it.
        let recruitment = tissue::recruit(&cells, niche.as_deref(), &self.tissue_policy);
        let (first, of_holders) = recruitment.proposers.iter().copied().find_map(|index| {
            let cell = cells.get(index).filter(|cell| holds(cell))?;
            let checked = record(cell).or_else(|| (!by_reading).then_some(0.0))?;
            Some((index, checked))
        })?;
        let of_others = cells
            .iter()
            .filter(|cell| !holds(cell))
            .filter_map(record)
            .reduce(f32::max)?;
        if of_others - of_holders < RELAY_MARGIN {
            return None;
        }
        Some(Handing {
            selection: selections.get(first)?.clone(),
            holder: json!({
                "node": cells.get(first)?.node,
                "model": cells.get(first)?.model,
            }),
            by_reading,
            niche: (!by_reading).then_some(niche).flatten(),
            kind,
            of_holders,
            of_others,
        })
    }

    /// Answers a question that needs two cells at once: the holder says what it holds, and
    /// the question goes on with that to the cells that do the rest. `None`: the question is
    /// answered whole, as any other.
    async fn relayed(
        &self,
        request: &PromptRequest,
        max_tokens: u32,
        started: Instant,
    ) -> Option<(u16, Value)> {
        let handing = self.holder_for(request)?;
        let mut asked = PromptRequest {
            prompt: tissue::relay_prompt(&request.prompt, handing.by_reading),
            ..request.clone()
        };
        // A cell that holds taught facts says a fact to the question it was taught with and
        // to nothing else (1 of 48 by any wording of the tissue's, 45 of 48 by its own
        // question: report 23.100). Which question that is, only the node that serves the
        // cell knows, and it stays there: this node looks it up when the holder is its own
        // cell, and otherwise sends the question along for the holder's node to look it up
        // ([`PromptRequest::held_for`]; decided four of four, report 23.111).
        let mut taught: Option<String> = None;
        if !handing.by_reading {
            if handing.selection.is_local {
                // Nothing taught is asked again in the question: nothing is held for it,
                // and it is answered whole without a generation spent to find that out.
                let question = self.taught_question(&request.prompt)?;
                asked.prompt = question.to_owned();
                taught = Some(question.to_owned());
            } else {
                asked.held_for = Some(request.prompt.clone());
            }
        }
        let id = format!("relay-{}", started.elapsed().as_nanos());
        let (status, value) = self
            // What the holder writes is never the answer: it goes to the cell that does
            // the rest, and nowhere else.
            .ask_cell(&asked, &handing.selection, max_tokens, started, id, None)
            .await;
        let said = text_of(status, &value).map(|text| text.trim().to_owned());
        let held = if handing.by_reading {
            // A holder that says nothing: the question is answered whole after all.
            said?
        } else {
            // The holder's node says which taught question it put to its cell. One that
            // does not —an older node, or one never told what its cell was taught with—
            // answered a wording its cell says no fact to, and nothing of that is handed on.
            let taught = taught.or_else(|| {
                value
                    .get("held_question")
                    .and_then(Value::as_str)
                    .map(str::to_owned)
            });
            // Its node looked and found no taught question in this one, or could not be
            // asked at all: no cell generated anything.
            let spent = usize::from(
                status < 400 && !value.get("held_question").is_some_and(Value::is_null),
            );
            let not_handed = match (&taught, &said) {
                (None, _) => Some(("its node named no taught question", HandedOn::No)),
                (Some(_), None) => Some(("the holder said nothing", HandedOn::No)),
                (Some(question), Some(answer))
                    if tissue::adds_nothing(&request.prompt, question, answer) =>
                {
                    // The question states the fact itself: it needs no holder, and goes
                    // whole to the cells that do the work.
                    Some((
                        "what it holds is already in the question",
                        HandedOn::From(handing.niche.as_deref()),
                    ))
                }
                _ => None,
            };
            if let Some((why, handed)) = not_handed {
                let (status, mut answer) =
                    Box::pin(self.tissue_answer_whole(request, max_tokens, started, handed))
                        .await?;
                if let Some(report) = answer.get_mut("tissue").and_then(Value::as_object_mut) {
                    let generations = report
                        .get("generations")
                        .and_then(Value::as_u64)
                        .unwrap_or(0)
                        + spent as u64;
                    report.insert("generations".to_owned(), json!(generations));
                    report.insert(
                        "holder_asked".to_owned(),
                        json!({ "holder": handing.holder, "handed_on": false, "why": why }),
                    );
                }
                return Some((status, answer));
            }
            // The fact goes on as it was asked and answered.
            format!("{}\n{}", taught?, said?)
        };
        let onward = PromptRequest {
            prompt: tissue::relayed_prompt(&request.prompt, &held, handing.by_reading),
            images: Vec::new(),
            ..request.clone()
        };
        let handed = HandedOn::From(handing.niche.as_deref());
        let (status, mut answer) =
            Box::pin(self.tissue_answer_whole(&onward, max_tokens, started, handed)).await?;
        TissueLedger::add(&self.tissue_ledger.relayed, 1);
        if let Some(report) = answer.get_mut("tissue").and_then(Value::as_object_mut) {
            // The holder's generation is one the question cost.
            let generations = report
                .get("generations")
                .and_then(Value::as_u64)
                .unwrap_or(0)
                + 1;
            report.insert("generations".to_owned(), json!(generations));
            report.insert(
                "relay".to_owned(),
                json!({
                    "holder": handing.holder,
                    "holds": if handing.by_reading { "reads" } else { "niche" },
                    "kind": handing.kind,
                    "holders_checked": handing.of_holders,
                    "others_checked": handing.of_others,
                    "held": end_of(&held, ANSWER_SHOWN),
                }),
            );
        }
        Some((status, answer))
    }

    /// Answers a request whole: every cell that is asked is asked the question itself.
    /// `handed_on`: the question already carries what its holder gave, and is not taken for
    /// a question of that holder's niche again, by whatever way a niche is told.
    async fn tissue_answer_whole(
        &self,
        request: &PromptRequest,
        max_tokens: u32,
        started: Instant,
        handed_on: HandedOn<'_>,
    ) -> Option<(u16, Value)> {
        let not_again = |niche: &String| handed_on.holder_niche() != Some(niche.as_str());
        // What kind of question it is. First by the words a specialist described its niche
        // with, which is the only way a niche somebody made up can be known; then by the
        // short list of keywords the node has always had.
        let covered = tissue::niche_by_what_it_covers(
            &request.prompt,
            &self
                .niche_covers
                .read()
                .unwrap_or_else(std::sync::PoisonError::into_inner),
        )
        .filter(not_again);
        let mut niche_by = if covered.is_some() { "covers" } else { "words" };
        let mut niche = covered.or_else(|| {
            resolve_skill(&request.prompt)
                .map(|skill| skill.as_str().to_lowercase())
                .filter(not_again)
        });
        // The generation spent asking what kind of question it is, when one was.
        let mut classifying = 0;
        let needs: &[&str] = if request.images.is_empty() {
            &[]
        } else {
            &[tissue::VISION]
        };
        // And the kind of answer it wants, when that is not text.
        let wanted = request.wants.as_deref();
        let (mut cells, mut selections) = self.tissue_cells(niche.as_deref(), needs, wanted);
        // What the question asks for, as the router has always estimated it from its words:
        // the dimension head-to-head evidence between two cells is kept by.
        let asks_for = mesh_router::PoliticaDeRepartoConFallback::dimension_dominante(
            &mesh_router::Requisitos::estimar(&request.prompt),
        )
        .unwrap_or(mesh_router::Dimension::Razonamiento);
        // The general kind of the question, by its words: what each cell's record is read by
        // when a cell has been checked enough on that kind. It decides no specialist and keeps
        // no question; it changes which record weighs a voice.
        let general_kind = tissue::kind_of(&request.prompt).map(|kind| format!("kind:{kind}"));
        self.strengths_of_the_kind(&mut cells, general_kind.as_deref());
        self.silence_the_weak(&mut cells, general_kind.as_deref());
        // What kind of question it is decides which specialist it needs. The list of keywords
        // knows three kinds and loses to chance at telling them apart; the tissue asks its
        // fastest cell instead, among the niches its specialists declare, and only when it has
        // specialists: without them the kind changes nothing about who answers.
        // A question the specialists' own words already placed is not asked about again.
        let by_cell = self.tissue_classify_by_cell.unwrap_or(false)
            && niche_by != "covers"
            && handed_on.holder_niche().is_none();
        if by_cell && request.wants.is_none() {
            let mut niches: Vec<String> = cells
                .iter()
                .filter_map(|cell| cell.role.niche().map(str::to_owned))
                .collect();
            niches.sort();
            niches.dedup();
            if !niches.is_empty() {
                let (asked, said) = self
                    .what_the_question_needs(request, &cells, &selections, &niches, started)
                    .await;
                classifying = usize::from(asked);
                if let Some(kind) = said {
                    niche = match kind {
                        Kind::Niche(name) => Some(name),
                        Kind::General => None,
                    };
                    niche_by = "cell";
                    (cells, selections) = self.tissue_cells(niche.as_deref(), needs, wanted);
                    self.strengths_of_the_kind(&mut cells, general_kind.as_deref());
                    self.silence_the_weak(&mut cells, general_kind.as_deref());
                }
            }
        }
        // A request that carries the right answer is an occasion to learn, and every cell that
        // qualifies by role is asked: the floor is not applied. Otherwise a cell that was wrong
        // on its first ten checked tasks was left out for good and never checked again. Seen in
        // the first calibration through the binary: `qwen2.5-coder-1.5b` got none of the ten
        // arithmetic tasks a bank opens with, fell under the floor and stayed there, although on
        // word problems it is right in 23 of 25. A floor decides who is asked when nobody can
        // check; it must not decide who is examined when somebody can.
        // For the same reason every cell is examined, not only the ones the task needs.
        let policy = if request.referencia.is_some() {
            mesh_router::tissue::RecruitPolicy {
                relative_floor: 0.0,
                needed_only: false,
                ..self.tissue_policy
            }
        } else {
            self.tissue_policy
        };
        let recruitment = tissue::recruit(&cells, niche.as_deref(), &policy);
        // A cell that has failed several times in a row is not asked first again.
        let recruitment =
            self.tissue_ledger
                .set_aside_the_fallen(&cells, recruitment, &|node: &str| {
                    self.reliability.left_alone(node)
                });
        // A conversation goes back to the same cell of a family of equal cells.
        let recruitment = match request.session.as_deref() {
            Some(conversation) => tissue::keep_the_conversation(&cells, recruitment, conversation),
            None => recruitment,
        };
        // A question that is, whole, one a cell was taught goes to that cell and to no
        // other: nothing is held behind it, so nobody is asked if it answers unsure, which
        // the answer still says. A cell that does not qualify for the question (it left,
        // or the question was not taken for one of its niche) is not asked this way.
        let recruitment = match handed_on {
            HandedOn::Whole(node, model) => {
                let index = cells
                    .iter()
                    .position(|cell| cell.node == node && cell.model == model)?;
                if !recruitment.proposers.contains(&index) && !recruitment.reserve.contains(&index)
                {
                    return None;
                }
                tissue::Recruitment {
                    proposers: vec![index],
                    reserve: Vec::new(),
                    held: Vec::new(),
                    excluded: recruitment.excluded,
                }
            }
            HandedOn::No | HandedOn::From(_) => recruitment,
        };
        // A tissue of one cell is a cell: the single-expert path serves it. But a tissue of
        // several cells of which **one** qualifies —the others are outside their niche, or were
        // checked and found far below it— still answers as a tissue, through that cell: falling
        // back to the router here would hand the request to a cell the tissue had just set aside.
        if cells.len() < 2 {
            return None;
        }
        if recruitment.proposers.is_empty() {
            if needs.is_empty() && wanted.is_none() {
                return None;
            }
            // Several cells and none reads what the task carries, or none produces what it
            // wants: the tissue says so, with the cells it considered, instead of letting the
            // router hand an image to a text model or a request for a mask to a cell that writes.
            return Some(nobody_answers(&cells, needs, wanted));
        }
        TissueLedger::add(&self.tissue_ledger.requests, 1);

        // 0 · a busy tissue spreads. Counted from here to the end of the request, whatever way
        // it ends. A request that carries the right answer is an examination of every cell and
        // is never spread.
        let in_hand = InHand::enter(&self.tissue_ledger.in_hand);
        let under_load = request.referencia.is_none()
            && recruitment.proposers.len() > 1
            && self
                .tissue_spread_after
                .is_some_and(|limit| in_hand.count > limit);
        // One cell first (`--tissue-first one`): the question needs one answer, and the cells
        // that could also give it are asked only if the one that was asked doubts. The
        // proposers stand in order, the best placed first.
        // Unless what was checked says that cell is more often wrong than right on this kind
        // of question: one cell is enough where a cell was shown able, and where the best
        // placed was shown not to be, the question goes to the cells it needs as before.
        let first_shown_weak = recruitment
            .proposers
            .first()
            .and_then(|index| cells.get(*index))
            .is_some_and(tissue::Cell::shown_weak);
        let one_first = !under_load
            && self.tissue_first_one
            && request.referencia.is_none()
            && recruitment.proposers.len() > 1
            && !first_shown_weak;
        let spread = under_load || one_first;
        // The cells that are held: the ones the task did not need, and, when the request is put
        // to one, the other proposers. Asked after all if the cell that answered doubts, and
        // only where the tissue was told to (`--tissue-doubt-asks held`).
        let mut held: Vec<usize> = recruitment.held.clone();
        let recruitment = if spread {
            held.extend(recruitment.proposers.iter().copied());
            if under_load {
                TissueLedger::add(&self.tissue_ledger.spread_under_load, 1);
            }
            // To the cell with the fewest requests in hand, and by turn among those that tie.
            //
            // By turn alone, a cell three times slower than the other was given half of the
            // work: measured on two real engines sharing one accelerator, the slow one held
            // every second request and set the pace of the tissue. A cell that is slow keeps
            // its requests longer, has more in hand, and is given fewer.
            let position = if under_load {
                self.tissue_ledger
                    .least_busy(&cells, &recruitment.proposers)
            } else {
                0
            };
            let one = tissue::spread(recruitment, position);
            held.retain(|index| !one.proposers.contains(index));
            one
        } else {
            recruitment
        };
        // The one cell a spread request was put to.
        let lone: Option<String> = spread
            .then(|| {
                recruitment
                    .proposers
                    .first()
                    .and_then(|index| cells.get(*index))
            })
            .flatten()
            .map(|cell| cell.node.clone());
        // Counted against the cell from here to the end of the request.
        let _given = lone
            .as_deref()
            .map(|node| GivenTo::new(&self.tissue_ledger, node));

        // 1 · every recruited cell proposes, at once. The tissue stops waiting when the cells
        // still to answer cannot change which answer is taken. A request that carries the right
        // answer waits for all of them: every cell is being examined.
        let asked = recruitment.proposers.len();
        let examining = request.referencia.is_some();
        // A cell asked alone is compared with its own pace: there is nobody else's to go by.
        // One whose record is clearly better than that of every cell that would be asked in
        // its place is waited for as such a cell is in a round of several, and no less
        // ([`tissue::waited_for_as_the_better_cell`]).
        let alone_for = lone.as_deref().map(|node| {
            let usual = self.tissue_ledger.wait_alone(node, self.tissue_patience);
            let own = recruitment
                .proposers
                .first()
                .and_then(|index| cells.get(*index))
                .and_then(|cell| cell.competence);
            let in_its_place: Vec<Option<f32>> = held
                .iter()
                .chain(recruitment.reserve.iter())
                .filter_map(|index| cells.get(*index))
                .map(|cell| cell.competence)
                .collect();
            if tissue::waited_for_as_the_better_cell(own, &in_its_place) {
                usual.max(self.tissue_patience * tissue::HELD_FOR_A_BETTER_CELL)
            } else {
                usual
            }
        });
        let asked_at = Instant::now();
        // Where the time of this request goes, in milliseconds since it arrived, a stage: it
        // is in the reply (`tissue.timeline_ms`), so that what the node spends apart from
        // waiting for its cells is read from the binary and not supposed.
        let mut timeline: Vec<(&str, std::time::Duration)> = vec![("recruited", started.elapsed())];
        // The rounds after the first wait as the first does, unless every cell is examined.
        let later_patience = (!examining).then_some(self.tissue_patience);
        let (written, shown) = self.written_as_it_is(request, &recruitment, &selections);
        let asking = self.ask_cells_until(
            request,
            &selections,
            &recruitment.proposers,
            Asking {
                max_tokens,
                started,
                // An examination waits for every cell; any other request waits for the
                // cells that have not answered as long as the first one took, a few times
                // over.
                patience: (!examining).then_some(self.tissue_patience),
                alone_for,
                known: known_of(&cells),
                written,
            },
            |so_far, waiting| {
                if examining
                    || so_far
                        .iter()
                        .any(|(_, status, value)| text_of(*status, value).is_none())
                {
                    return false;
                }
                let proposals = proposals_seen(so_far, &recruitment.proposers);
                // Not knowing is not a vote: two cells that both wrote "unknown" agreed,
                // and the wait ended on them with a cell that knew still to answer (found
                // by an outside reviewer in the code). A round with a shrug waits.
                if proposals
                    .iter()
                    .any(|proposal| tissue::says_it_does_not_know(&proposal.text))
                {
                    return false;
                }
                // Cells of one voice count once: what can still change the outcome is
                // the number of voices among the cells that have not answered. And in a
                // tissue told that a cell established weak is no voice beside an able
                // one, such cells do not end the wait for an able cell still to answer.
                tissue::decided_while(&cells, &proposals, waiting)
            },
        );
        // What the cell writes that may be replaced is passed on beside the asking, and all
        // of it has been by the time the asking is over.
        let (mut replies, ()) = tokio::join!(asking, Shown::forward(shown));
        // Every cell that was asked started generating: all of them are paid for, including
        // the ones the tissue did not wait for.
        let not_waited_for = asked - replies.len();
        if not_waited_for > 0 {
            TissueLedger::add(&self.tissue_ledger.not_waited_for, not_waited_for as u64);
        }
        let mut generations = asked + classifying;

        // A cell asked alone that answered sets its own pace; one that said nothing for
        // several times that pace is treated as a cell that failed, and replaced.
        let mut silent = 0;
        if let Some(node) = lone.as_deref() {
            if replies
                .iter()
                .any(|(_, status, value)| text_of(*status, value).is_some())
            {
                self.tissue_ledger.record_pace(node, asked_at.elapsed());
            } else if replies.is_empty() {
                silent = 1;
                TissueLedger::add(&self.tissue_ledger.silent, 1);
                warn!(
                    node = %self.node_id,
                    cell = %node,
                    waited_ms = asked_at.elapsed().as_millis(),
                    "a cell that was asked alone said nothing: another is asked"
                );
            }
        }

        self.tissue_ledger.note_who_answered(&cells, &replies);

        // 2 · a cell that failed is replaced from the reserve, once.
        let failures = silent
            + replies
                .iter()
                .filter(|(_, status, value)| text_of(*status, value).is_none())
                .count();
        let mut called_up: Vec<usize> = Vec::new();
        if failures > 0 {
            TissueLedger::add(&self.tissue_ledger.proposer_failures, failures as u64);
            called_up = recruitment.reserve.iter().copied().take(failures).collect();
            if !called_up.is_empty() {
                TissueLedger::add(&self.tissue_ledger.reserve_called, called_up.len() as u64);
                // The last cell that can be asked answers as it is written. One cell was
                // asked and failed, and the reserve had one cell: nobody is left to take
                // the place of what that cell answers, as nobody is behind a cell asked
                // alone with no reserve ([`Self::written_as_it_is`]). What the first cell
                // wrote was only shown, so no piece of the answer has gone out yet; if this
                // one fails too, the stream ends as an error. With another cell still in
                // reserve it answers whole, as before (two outside readers, report 23.108;
                // taken in 23.110).
                let last_one = (recruitment.proposers.len() == 1
                    && recruitment.reserve.len() == 1
                    && called_up.len() == 1)
                    .then(|| request.pieces.clone())
                    .flatten();
                let extra = self
                    .ask_cells_written(
                        request,
                        &selections,
                        &called_up,
                        max_tokens,
                        started,
                        (later_patience, known_of(&cells), last_one),
                    )
                    .await;
                generations += called_up.len();
                replies.extend(extra);
            }
        }

        timeline.push(("cells_answered", started.elapsed()));
        // 3 · what was proposed, in the order the cells were recruited.
        let mut proposals = proposals_of(&mut replies, &recruitment.proposers, &called_up);

        // 3b · a cell that was asked alone and doubts its answer: the answer says so.
        //
        // The doubt is the engine's own confidence in what it wrote, and the answer is
        // marked as doubted whatever is done next.
        //
        // By default (`--tissue-doubt-asks held`) the cells that were held are asked
        // **before** answering, and what they say enters the answer by the same rules as
        // any other proposal. With `nobody` the answer goes back as it is: read again from
        // answers already kept, 26 doubted of 692 questions in words, the first cell alone
        // had 14 right and every held cell asked had 16, for 203 generations (report
        // 23.87). That is a reading and not a measurement, so it is an arm to be asked
        // through the binary and not the default.
        let mut doubted = false;
        // Every confidence a cell gives is noted, so that what is low for it is known when it
        // matters; the question is only acted on for a cell that was asked alone.
        let unsure: Vec<bool> = proposals
            .iter()
            .map(
                |proposal| match (proposal.confidence, cells.get(proposal.cell)) {
                    (Some(confidence), Some(cell)) if self.tissue_doubt > 0.0 => {
                        let low_for_the_cell = self.tissue_ledger.doubts(
                            &cell.node,
                            &cell.model,
                            confidence,
                            self.tissue_doubt_share,
                            self.tissue_doubt,
                        );
                        // With a curve fitted on checked answers, an answer the curve holds
                        // more likely wrong than right is doubtful too, however sure the
                        // cell usually sounds.
                        let more_likely_wrong = self
                            .tissue_calibration
                            .as_ref()
                            .is_some_and(|curve| curve.probabilidad_de_error(confidence) > 0.5);
                        low_for_the_cell || more_likely_wrong
                    }
                    _ => false,
                },
            )
            .collect();
        // A second opinion is only worth asking for if a disagreement can then be settled by
        // somebody: measured on 200 tasks (section 17.3 of the report), a cell that doubted and
        // had one other small cell to ask got 139 right against 144 left alone, for a third
        // more work; with a third voice behind them it got 163.
        let voices_left = recruitment.reserve.len().saturating_sub(called_up.len());
        let lone_doubts = proposals.len() == 1 && unsure.first() == Some(&true);
        if lone_doubts {
            TissueLedger::add(&self.tissue_ledger.doubted, 1);
            doubted = true;
        }
        if lone_doubts && self.tissue_doubt_asks_held && !held.is_empty() && voices_left >= 2 {
            TissueLedger::add(&self.tissue_ledger.doubt_asked_held, 1);
            let extra = self
                .ask_cells_with_patience(
                    request,
                    &selections,
                    &held,
                    max_tokens,
                    started,
                    (later_patience, known_of(&cells)),
                )
                .await;
            generations += held.len();
            replies.extend(extra);
            called_up.extend(held.iter().copied());
            proposals = proposals_of(&mut replies, &recruitment.proposers, &called_up);
        }

        // 4 · cells that cannot settle it call up the reserve. A reserve cell is an independent
        // voice that has not spoken yet: asked only now, it costs nothing on the requests the
        // active cells settle among themselves, which measured on 200 worked tasks were 124, and
        // right in 106 of them. It is asked once, and every reserve cell that is left is asked.
        //
        // In two steps. First one cell of every family that has not spoken: only a new family
        // is a new voice. Then, if that did not settle it, the cells that are left — cells of
        // families already heard, which can still side with another family's answer. All of
        // them used to be asked at once: with thirteen cells, a question two cells disagreed
        // on cost ten more generations whether or not the first two would have settled it.
        for step in 0..2 {
            let judged = tissue::judge(&cells, &proposals, 0);
            if !matches!(judged.agreement, Agreement::Divided(_)) || judged.settled.is_some() {
                break;
            }
            let left: Vec<usize> = recruitment
                .reserve
                .iter()
                .copied()
                .filter(|index| !called_up.contains(index))
                // A cell seen to add nothing to a better one is not what settles what the
                // better ones disagree on. Measured (report 23.28): called on 55 tasks of
                // 160, they took those tasks from some 700 s to 1 657 s and the tissue was
                // right on 32 of them where it was on 25 and 31 without. They still replace
                // a cell that fails.
                .filter(|index| cells.get(*index).is_none_or(|cell| !cell.shadowed))
                .collect();
            let waiting = if step == 0 {
                let heard: Vec<usize> = proposals.iter().map(|proposal| proposal.cell).collect();
                tissue::one_of_each_unheard_family(&cells, &left, &heard)
            } else {
                left
            };
            if waiting.is_empty() {
                continue;
            }
            TissueLedger::add(&self.tissue_ledger.reserve_called, waiting.len() as u64);
            if step == 0 {
                TissueLedger::add(&self.tissue_ledger.reserve_on_disagreement, 1);
            }
            let extra = self
                .ask_cells_with_patience(
                    request,
                    &selections,
                    &waiting,
                    max_tokens,
                    started,
                    (later_patience, known_of(&cells)),
                )
                .await;
            generations += waiting.len();
            replies.extend(extra);
            called_up.extend(waiting);
            proposals = proposals_of(&mut replies, &recruitment.proposers, &called_up);
        }
        // What the caller knows to be right teaches the tissue which of its cells to trust.
        // The reference is compared with what each cell proposed and is used for nothing else:
        // it never reaches the decision of which answer is returned. For that, who beat whom
        // on this question is counted only once the answer to it has been decided: counted
        // here, the decision below read it, and the reference chose the answer it came with
        // (found by an outside reviewer).
        timeline.push(("asked_again", started.elapsed()));
        let mut beaten_here: Vec<(String, String)> = Vec::new();
        if let Some(reference) = request.referencia.as_deref() {
            for proposal in &proposals {
                if let Some(cell) = cells.get(proposal.cell) {
                    let was_right = tissue::same_answer(&proposal.text, reference);
                    // Under the niche only what was asked in words alone: the record of a
                    // niche is read for such questions and must be made of them.
                    let in_words = request.images.is_empty() && request.wants.is_none();
                    self.tissue_ledger.record_checked(
                        &cell.node,
                        &cell.model,
                        niche.as_deref().filter(|_| in_words),
                        was_right,
                    );
                    self.tissue_ledger.observe_in_dimension(
                        &cell.node,
                        &cell.model,
                        asks_for,
                        was_right,
                    );
                    // And head to head: every other cell that got it wrong where this one got
                    // it right. It is what says, later, whether to leave the best cell for
                    // another when the two disagree.
                    if was_right {
                        for other in &proposals {
                            if let Some(loser) = cells.get(other.cell)
                                && !tissue::same_answer(&other.text, reference)
                            {
                                beaten_here.push((cell.node.clone(), loser.node.clone()));
                            }
                        }
                    }
                    // And what the pair did, where this one was wrong and both said something:
                    // whether the other was right there, and whether it wrote the same.
                    if !was_right && !tissue::says_it_does_not_know(&proposal.text) {
                        for other in &proposals {
                            if let Some(second) = cells.get(other.cell)
                                && second.model != cell.model
                                && !tissue::says_it_does_not_know(&other.text)
                            {
                                self.tissue_ledger.record_seen_together(
                                    &cell.model,
                                    &second.model,
                                    tissue::same_answer(&other.text, reference),
                                    tissue::same_answer(&other.text, &proposal.text),
                                );
                            }
                        }
                    }
                    if let Some(kind) = general_kind.as_deref() {
                        self.tissue_ledger.record_checked_in(
                            &cell.node,
                            &cell.model,
                            kind,
                            was_right,
                        );
                    }
                    // And apart, by what the question carried and wanted, whatever its kind:
                    // it is the record a cell is placed by for the next question like it.
                    self.tissue_ledger.record_checked_in(
                        &cell.node,
                        &cell.model,
                        &carried_key(!request.images.is_empty(), request.wants.as_deref()),
                        was_right,
                    );
                }
            }
            // Kept between runs, when the node was given somewhere to keep it: soon, and
            // the answer does not wait for the file.
            self.tissue_ledger.remember_soon();
        }

        // What each cell proposed has been recorded, a shrug as a wrong answer. From here on
        // only the cells that answered have a voice: not knowing is not a vote.
        let proposals = tissue::answers_only(proposals);

        let reply_of = |cell: usize| {
            replies
                .iter()
                .find(|(index, ..)| *index == cell)
                .map(|(_, status, value)| (*status, value.clone()))
        };

        // 5 · one answer out of the proposals.
        let mut synthesizer: Option<usize> = None;
        let mut reasoning: Option<String> = None;
        let mut left_the_best_for: Option<String> = None;
        let mut looked_again: Vec<(usize, Option<usize>)> = Vec::new();
        let mut second_conclusions: Vec<(usize, String)> = Vec::new();
        let mut computing: Option<Computed> = None;
        let groups: Vec<Vec<usize>>;
        timeline.push(("examined", started.elapsed()));
        let judged = tissue::judge(&cells, &proposals, 0);
        timeline.push(("judged", started.elapsed()));
        let (path, answer): (&str, Option<(u16, Value)>) = match judged.agreement {
            Agreement::Empty => {
                groups = Vec::new();
                TissueLedger::add(&self.tissue_ledger.unanswered, 1);
                ("unanswered", None)
            }
            Agreement::Unanimous(position) => {
                groups = vec![(0..proposals.len()).collect()];
                let single = proposals.len() == 1;
                TissueLedger::add(
                    if single {
                        &self.tissue_ledger.single_survivor
                    } else {
                        &self.tissue_ledger.unanimous
                    },
                    1,
                );
                (
                    if single {
                        "single_survivor"
                    } else {
                        "unanimous"
                    },
                    reply_of(proposals[position].cell),
                )
            }
            Agreement::Divided(divided) if judged.settled.is_some() => {
                // Two independent voices behind one answer, and fewer behind any other: the
                // tissue takes it. No generation is spent composing what is already settled.
                let group = judged.settled.unwrap_or(0);
                let chosen = divided
                    .get(group)
                    .and_then(|members| members.first())
                    .and_then(|position| proposals.get(*position))
                    .and_then(|proposal| reply_of(proposal.cell));
                TissueLedger::add(&self.tissue_ledger.majority, 1);
                groups = divided;
                ("majority", chosen)
            }
            Agreement::Divided(divided) => {
                // A mask, a vector or an action is not composed out of sentences about it:
                // when the answer wanted is not text, the tissue chooses between the cells.
                let disagreement = Disagreement {
                    request,
                    cells: &cells,
                    selections: &selections,
                    proposals: &proposals,
                    groups: &divided,
                    started,
                };
                let composed = match self.tissue {
                    TissueMode::Synthesize if wanted.is_none() => {
                        self.synthesize(&disagreement, niche.as_deref()).await
                    }
                    TissueMode::Reconcile if wanted.is_none() => {
                        self.reconcile(&disagreement).await
                    }
                    _ => Composed::default(),
                };
                generations += composed.generations;
                synthesizer = composed.by;
                reasoning = composed.working;
                looked_again = composed.looked_again;
                second_conclusions = composed.second_conclusions;
                let outcome = if let Some(answer) = composed.answer {
                    if self.tissue == TissueMode::Reconcile
                        && let Some(agreed) = answer.1.get("text").and_then(Value::as_str)
                    {
                        let mut seen_one = false;
                        // Where the caller said what is right and the cells came to agree on
                        // something else, who came over to whom says nothing of whom to trust:
                        // counted, it was evidence for the cell that led the other to a wrong
                        // answer. Seen in the point-10 test (report, 23.53): the fewer times
                        // the poorer of two general cells was counted as leading the better,
                        // the more the tissue had right, from 120 of 160 with eight such
                        // counts to 130 with none.
                        let agreed_on_a_wrong_answer = request
                            .referencia
                            .as_deref()
                            .is_some_and(|reference| !tissue::same_answer(agreed, reference));
                        // Who had said from the start what they came to agree on, and who
                        // came over to it: both **concluded it** the second time. A cell
                        // that answered the second time and still said something else did
                        // not come over to anybody, and was counted as if it had: with three
                        // cells, the one that kept apart was written down as led by the one
                        // the tissue took (an outside reviewer found it in the code).
                        let came_back = |cell: usize| {
                            second_conclusions.iter().any(|(index, concluded)| {
                                *index == cell && tissue::same_answer(concluded, agreed)
                            })
                        };
                        for kept in proposals.iter().filter(|proposal| {
                            !agreed_on_a_wrong_answer
                                && came_back(proposal.cell)
                                && tissue::same_answer(&proposal.text, agreed)
                        }) {
                            for yielded in proposals.iter().filter(|proposal| {
                                came_back(proposal.cell)
                                    && !tissue::same_answer(&proposal.text, agreed)
                            }) {
                                if let (Some(kept), Some(yielded)) =
                                    (cells.get(kept.cell), cells.get(yielded.cell))
                                {
                                    self.tissue_ledger.record_yield(
                                        asks_for,
                                        &kept.node,
                                        &yielded.node,
                                    );
                                    seen_one = true;
                                }
                            }
                        }
                        // Kept with what was checked: a node started again knows it still.
                        if seen_one {
                            self.tissue_ledger.remember_soon();
                        }
                    }
                    let (counter, path) = if self.tissue == TissueMode::Reconcile {
                        (&self.tissue_ledger.reconciled, "reconciled")
                    } else {
                        (&self.tissue_ledger.synthesized, "synthesized")
                    };
                    TissueLedger::add(counter, 1);
                    (path, Some(answer))
                } else if let Some(group) = {
                    // The cells do not agree, on a first look or a second. Before one answer
                    // is taken by their records, a cell is asked for a program and the
                    // program is run, where this node was given a Python to run it with.
                    let computed = if wanted.is_none() {
                        self.compute_between(&disagreement).await
                    } else {
                        Computed::default()
                    };
                    generations += computed.asked;
                    let matched = computed.matched;
                    if computed.asked > 0 {
                        computing = Some(computed);
                    }
                    matched
                } {
                    TissueLedger::add(&self.tissue_ledger.computed, 1);
                    let taken = divided
                        .get(group)
                        .and_then(|members| members.first())
                        .and_then(|position| proposals.get(*position))
                        .and_then(|proposal| reply_of(proposal.cell));
                    ("computed", taken)
                } else {
                    TissueLedger::add(&self.tissue_ledger.chosen, 1);
                    // The voice of the cell with the best record, unless another cell that
                    // proposed has been shown, head to head, to be right where that one is wrong
                    // on what this question asks for. The rule is the router's own
                    // (`fallback_policy`): start from the best cell and leave it only with
                    // evidence; with none, the choice is the one it always was.
                    let by_record = tissue::choose(&cells, &proposals, &divided)
                        .and_then(|position| proposals.get(position));
                    let by_evidence = by_record.and_then(|default| {
                        let default_node = cells.get(default.cell)?.node.clone();
                        let mut policy =
                            mesh_router::PoliticaDeRepartoConFallback::nueva(default_node.clone());
                        for other in &proposals {
                            let Some(cell) = cells.get(other.cell) else {
                                continue;
                            };
                            if cell.node == default_node
                                || tissue::same_answer(&other.text, &default.text)
                            {
                                continue;
                            }
                            let mut deviation =
                                mesh_router::DesvioConocido::nueva(asks_for, cell.node.clone());
                            // What was checked of the two, and what each made of the
                            // other's working when they came to agree: both say which of
                            // them is right where they differ.
                            let checked = self.tissue_ledger.evidence_against(
                                asks_for,
                                &default_node,
                                &cell.node,
                            );
                            let yielded =
                                self.tissue_ledger
                                    .yielded_to(asks_for, &default_node, &cell.node);
                            deviation.evidencia = mesh_router::Evidencia {
                                aciertos: checked.aciertos + yielded.aciertos,
                                empates: checked.empates + yielded.empates,
                                fallos: checked.fallos + yielded.fallos,
                            };
                            policy = policy.con_desvio(deviation);
                        }
                        let taken =
                            policy.elige(&mesh_router::Requisitos::nuevos(&[(asks_for, 0.5)]));
                        if taken == default_node {
                            return None;
                        }
                        proposals.iter().find(|proposal| {
                            cells
                                .get(proposal.cell)
                                .is_some_and(|cell| cell.node == taken)
                        })
                    });
                    if let Some(proposal) = by_evidence {
                        left_the_best_for = cells.get(proposal.cell).map(|cell| cell.node.clone());
                    }
                    let chosen = by_evidence
                        .or(by_record)
                        .and_then(|proposal| reply_of(proposal.cell));
                    ("chosen", chosen)
                };
                groups = divided;
                outcome
            }
        };
        TissueLedger::add(&self.tissue_ledger.generations, generations as u64);
        for (winner, loser) in &beaten_here {
            self.tissue_ledger.record_duel(asks_for, winner, loser);
        }
        // What each answer was worth, now that the answer is decided: counted and read by
        // nothing that decides.
        if let (Some(reference), Some(given)) = (
            request.referencia.as_deref(),
            answer
                .as_ref()
                .and_then(|(status, value)| text_of(*status, value)),
        ) {
            let tissue_right = tissue::same_answer(given, reference);
            // Whether one answer was needed is asked only where the answer came from the
            // agreement of three or more.
            let by_agreement = matches!(path, "unanimous" | "majority") && proposals.len() >= 3;
            let kind = format!("{asks_for:?}");
            for (position, proposal) in proposals.iter().enumerate() {
                let Some(cell) = cells.get(proposal.cell) else {
                    continue;
                };
                // A proposal of a cell that is not in the list is no part of what the others say.
                let others: Vec<Proposal> = proposals
                    .iter()
                    .enumerate()
                    .filter(|(other, said)| *other != position && cells.get(said.cell).is_some())
                    .map(|(_, other)| other.clone())
                    .collect();
                // What the tissue would have had from the others alone. Where they settle on
                // nothing it is left unsaid: it would have chosen or asked again, and that is
                // not replayed here.
                let settled = settles(&cells, &others);
                let said = if tissue::same_answer(&proposal.text, given) {
                    Said::TheAnswer {
                        pivotal: by_agreement
                            .then(|| !settled.is_some_and(|text| tissue::same_answer(text, given))),
                    }
                } else {
                    Said::Another {
                        right: tissue::same_answer(&proposal.text, reference),
                    }
                };
                self.tissue_ledger.record_worth(
                    (&cell.node, &cell.model),
                    &kind,
                    Checked {
                        said,
                        tissue_right,
                        without: settled.map(|text| tissue::same_answer(text, reference)),
                    },
                );
            }
        }

        // 6 · the reply says what the tissue did.
        let describe = |index: usize| {
            cells.get(index).map_or(Value::Null, |cell| {
                json!({ "node": cell.node, "model": cell.model, "role": cell.role.as_wire() })
            })
        };
        let proposers: Vec<Value> = replies
            .iter()
            .map(|(index, status, value)| {
                let mut entry = describe(*index);
                if let Some(map) = entry.as_object_mut() {
                    map.insert("status".to_owned(), json!(status));
                    map.insert(
                        "answered".to_owned(),
                        json!(text_of(*status, value).is_some()),
                    );
                    let group = proposals
                        .iter()
                        .position(|proposal| proposal.cell == *index)
                        .and_then(|position| {
                            groups
                                .iter()
                                .position(|members| members.contains(&position))
                        });
                    map.insert("group".to_owned(), json!(group));
                    map.insert("from_reserve".to_owned(), json!(called_up.contains(index)));
                    // How sure its engine said it was and how much it wrote: what a reader
                    // needs to see whether either says anything of which answer is right.
                    map.insert(
                        "confidence".to_owned(),
                        json!(
                            proposals
                                .iter()
                                .find(|proposal| proposal.cell == *index)
                                .and_then(|proposal| proposal.confidence)
                        ),
                    );
                    map.insert(
                        "tokens".to_owned(),
                        value.get("tokens").cloned().unwrap_or(Value::Null),
                    );
                }
                entry
            })
            .collect();
        let excluded: Vec<Value> = recruitment
            .excluded
            .iter()
            .map(|(index, why)| {
                let mut entry = describe(*index);
                if let Some(map) = entry.as_object_mut() {
                    map.insert("reason".to_owned(), json!(why.label()));
                }
                entry
            })
            .collect();
        timeline.push(("settled", started.elapsed()));
        let report = json!({
            "composition": path,
            "timeline_ms": timeline
                .iter()
                .map(|(stage, at)| json!([stage, (at.as_secs_f64() * 100_000.0).round() / 100.0]))
                .collect::<Vec<_>>(),
            // The tissue was busy and put this request to one cell, in turn.
            "spread_under_load": spread,
            // Cells that were asked and not waited for: the answer was decided without them.
            "not_waited_for": not_waited_for,
            // Its one cell doubted what it wrote. Whether the cells that were held were then
            // asked is in `generations` and in who proposed.
            "doubted": doubted,
            // Cells that proposed and were no voice (`--tissue-weak-voices silent`).
            "voiceless": tissue::not_counted(&cells, &proposals)
                .iter()
                .filter_map(|index| cells.get(*index))
                .map(|cell| cell.model.clone())
                .collect::<Vec<_>>(),
            // Cells that qualified and were not activated because the task did not need them.
            "held_back": recruitment.held.len(),
            "niche": niche,
            // The general kind of the question, by its words: the record a voice was weighed
            // by, for the cells checked enough on that kind.
            "kind": general_kind,
            // Who said what kind of question it is: `words` for the list of keywords, or the
            // cell that was asked.
            "niche_by": niche_by,
            "cells_considered": cells.len(),
            "proposers": proposers,
            "excluded": excluded,
            "reserve_held": recruitment.reserve.len().saturating_sub(called_up.len()),
            "distinct_answers": groups.len(),
            // How many independent voices —one per model family— stand behind each distinct
            // answer, in the order of `group`. It is what tells a settled answer from a
            // contested one: on the development bank all cells agreeing were right in 40 of 40,
            // two families against the rest in 66 of 84, and a composed answer in 32 of 76.
            "voices": groups
                .iter()
                .map(|group| tissue::independent_support(&cells, &proposals, group))
                .collect::<Vec<_>>(),
            // What each distinct answer was, in the order of `group`, cut short: it is what
            // lets a reader see what the cells disagreed about.
            "answers": groups
                .iter()
                .map(|group| {
                    group
                        .first()
                        .and_then(|position| proposals.get(*position))
                        .map(|proposal| proposal.text.chars().take(ANSWER_SHOWN).collect::<String>())
                })
                .collect::<Vec<_>>(),
            // How each distinct answer ended, in the same order: an answer that is worked out
            // says what it concludes at its end, and that is what lets whoever holds the right
            // answer count how often it was in hand and not taken.
            "answer_ends": groups
                .iter()
                .map(|group| {
                    group
                        .first()
                        .and_then(|position| proposals.get(*position))
                        .map(|proposal| end_of(&proposal.text, ANSWER_SHOWN))
                })
                .collect::<Vec<_>>(),
            // The cell whose voice was taken instead of the best cell's, when the two
            // disagreed and it had been shown to win head to head.
            "left_the_best_for": left_the_best_for,
            // The tokens of every answer that was asked for, not only of the one returned:
            // what the question cost the tissue.
            "tokens_paid": mesh_router::hybrid_policy::coste_de_la_cascada(
                &replies
                    .iter()
                    .filter_map(|(_, _, value)| value.get("tokens").and_then(Value::as_f64))
                    .collect::<Vec<_>>(),
            ),
            "synthesizer": synthesizer.map(describe),
            // The program a cell wrote and this node ran, when the cells did not agree: who
            // wrote it, what it printed, which of the answers given that is, or why nothing
            // came of it.
            "computed": computing.as_ref().map(|computed| {
                json!({
                    "by": computed.by.map(describe),
                    "asked": computed.asked,
                    "printed": computed.printed,
                    "group": computed.matched,
                    "why_not": computed.why,
                })
            }),
            // The cells that were shown every conclusion and worked the question out once
            // more, each with the group its second conclusion fell in: it is what says whether
            // a disagreement that was not reconciled came close.
            "looked_again": looked_again
                .iter()
                .map(|(index, group)| {
                    let mut entry = describe(*index);
                    if let Some(map) = entry.as_object_mut() {
                        map.insert("answered".to_owned(), json!(group.is_some()));
                        map.insert("group".to_owned(), json!(group));
                        // How its second conclusion ended, and whether it is the one it
                        // gave the first time: a cell that keeps its answer after reading
                        // the others' and one that leaves it are not the same thing.
                        let second = second_conclusions
                            .iter()
                            .find(|(cell, _)| cell == index)
                            .map(|(_, text)| text.as_str());
                        let first = proposals
                            .iter()
                            .find(|proposal| proposal.cell == *index)
                            .map(|proposal| proposal.text.as_str());
                        map.insert(
                            "end".to_owned(),
                            json!(second.map(|text| end_of(text, ANSWER_SHOWN))),
                        );
                        map.insert(
                            "kept".to_owned(),
                            json!(
                                second
                                    .zip(first)
                                    .map(|(second, first)| tissue::same_answer(second, first))
                            ),
                        );
                    }
                    entry
                })
                .collect::<Vec<_>>(),
            "reasoning": reasoning,
            "generations": generations,
        });

        let Some((status, mut value)) = answer else {
            let (status, mut value) = replies
                .iter()
                .find(|(_, status, _)| *status >= 400)
                .map_or_else(
                    || error_body(502, "no cell of the tissue produced an answer"),
                    |(_, status, value)| (*status, value.clone()),
                );
            if let Some(map) = value.as_object_mut() {
                map.insert("tissue".to_owned(), report);
            }
            return Some((status, value));
        };
        if let Some(map) = value.as_object_mut() {
            map.insert("tissue".to_owned(), report);
            map.insert(
                "latency_ms".to_owned(),
                json!(started.elapsed().as_secs_f64() * 1000.0),
            );
            map.insert(
                "routing_note".to_owned(),
                json!(format!(
                    "the tissue answered: {} proposers, {} distinct answers, {path}",
                    replies.len(),
                    groups.len()
                )),
            );
        }
        Some((status, value))
    }
}

#[cfg(test)]
mod tests {
    #![allow(clippy::unwrap_used, clippy::expect_used)]

    use super::*;

    #[test]
    fn the_mode_survives_its_own_name_and_refuses_anything_else() {
        for mode in [
            TissueMode::Off,
            TissueMode::Choose,
            TissueMode::Synthesize,
            TissueMode::Reconcile,
        ] {
            assert_eq!(TissueMode::parse(mode.label()), Ok(mode));
        }
        assert_eq!(
            TissueMode::parse(" Synthesise "),
            Ok(TissueMode::Synthesize)
        );
        assert!(TissueMode::parse("vote").is_err());
        assert_eq!(TissueMode::default(), TissueMode::Off);
    }

    #[test]
    fn only_a_successful_reply_with_text_counts_as_an_answer() {
        assert_eq!(text_of(200, &json!({ "text": "4" })), Some("4"));
        assert_eq!(text_of(200, &json!({ "text": "   " })), None);
        assert_eq!(text_of(200, &json!({})), None);
        assert_eq!(text_of(502, &json!({ "text": "4" })), None);
    }

    #[test]
    fn a_cell_is_late_after_waits_in_a_row_and_is_not_once_it_answers() {
        let ledger = TissueLedger::default();
        let slow = vec!["npu".to_owned()];
        let nobody: Vec<String> = Vec::new();
        for _ in 0..LATE_AFTER - 1 {
            ledger.note_the_wait(&nobody, &slow);
        }
        assert!(!ledger.is_late("npu"), "one wait short");
        ledger.note_the_wait(&nobody, &slow);
        assert!(ledger.is_late("npu"));
        assert!(!ledger.is_late("llama"), "a cell nothing is known of");
        // A wait that ended because the answer was decided says nothing of it.
        ledger.note_the_wait(&nobody, &nobody);
        assert!(ledger.is_late("npu"));
        // The first answer in time and it is a cell like the others.
        ledger.note_the_wait(&slow, &nobody);
        assert!(!ledger.is_late("npu"));
    }

    #[test]
    fn one_round_in_so_many_is_held_for_a_late_cell() {
        let ledger = TissueLedger::default();
        let asked = vec!["llama".to_owned(), "npu".to_owned()];
        // Nobody is late: nothing to hold a round for.
        assert!(!ledger.held_for_the_late(&asked));
        for _ in 0..LATE_AFTER {
            ledger.note_the_wait(&[], &["npu".to_owned()]);
        }
        let held: Vec<bool> = (0..2 * LATE_PROBE_EVERY)
            .map(|_| ledger.held_for_the_late(&asked))
            .collect();
        assert_eq!(held.iter().filter(|held| **held).count(), 2, "{held:?}");
        assert!(held[LATE_PROBE_EVERY as usize - 1], "the twentieth round");
        assert!(!held[0]);
    }

    #[test]
    fn the_ledger_publishes_every_counter() {
        let ledger = TissueLedger::default();
        TissueLedger::add(&ledger.requests, 3);
        TissueLedger::add(&ledger.generations, 7);
        let published = ledger.to_json();
        assert_eq!(published["requests"], json!(3));
        assert_eq!(published["generations"], json!(7));
        assert_eq!(published["synthesized"], json!(0));
        assert_eq!(published["released"], json!(0));
        assert_eq!(published["not_held_for_the_late"], json!(0));
        assert_eq!(published["taught_whole"], json!(0));
        assert_eq!(published["taught_whole_asked"], json!(0));
        assert_eq!(published["computed"], json!(0));
        assert_eq!(published["relayed"], json!(0));
        assert_eq!(published["doubt_asked_held"], json!(0));
        assert_eq!(published.as_object().map(serde_json::Map::len), Some(24));
    }

    #[test]
    fn the_kind_a_cell_said_is_its_first_word_if_the_tissue_has_it() {
        let niches = vec!["code".to_owned(), "math".to_owned()];
        assert_eq!(
            kind_said("code", &niches),
            Some(Kind::Niche("code".to_owned()))
        );
        assert_eq!(
            kind_said(" Math.\n", &niches),
            Some(Kind::Niche("math".to_owned()))
        );
        assert_eq!(
            kind_said("**code** because…", &niches),
            Some(Kind::Niche("code".to_owned()))
        );
        assert_eq!(
            kind_said("General", &niches),
            Some(Kind::General),
            "a known answer: no niche"
        );
        assert_eq!(kind_said("poetry", &niches), None, "a kind nobody declared");
        assert_eq!(kind_said("t0 t1 t2", &niches), None);
        assert_eq!(kind_said("", &niches), None);
        assert_eq!(
            kind_said("the code", &niches),
            None,
            "only the first word counts"
        );
        // A niche as a role leaves it: its plain letters small, the others as written.
        let declared = vec!["Órdenes".to_owned(), "code".to_owned()];
        assert_eq!(
            kind_said("órdenes", &declared),
            Some(Kind::Niche("Órdenes".to_owned())),
            "A NICHE WITH A CAPITAL THAT IS NOT A PLAIN LETTER IS NEVER WHAT A CELL SAID"
        );
        assert_eq!(
            kind_said("ÓRDENES.", &declared),
            Some(Kind::Niche("Órdenes".to_owned()))
        );
    }

    #[test]
    fn what_is_doubtful_is_what_is_low_for_the_cell_that_said_it() {
        let ledger = TissueLedger::default();
        // Before there is anything to rank against, the fixed threshold decides.
        assert!(ledger.doubts("timid", "m", 0.60, 0.3, 0.718));
        assert!(!ledger.doubts("timid", "m", 0.80, 0.3, 0.718));
        // One cell whose answers run from 0,80 to 0,90, another from 0,90 to 0,99.
        for step in 0..100_u8 {
            let _ = ledger.doubts("timid", "m", 0.80 + f32::from(step) * 0.001, 0.3, 0.718);
            let _ = ledger.doubts("bold", "m", 0.90 + f32::from(step) * 0.0009, 0.3, 0.718);
        }
        // 0,82 is among the least sure third of the first cell, and so is 0,91 for the second,
        // although 0,91 is higher than anything the first ever gave.
        assert!(ledger.doubts("timid", "m", 0.82, 0.3, 0.718));
        assert!(!ledger.doubts("timid", "m", 0.88, 0.3, 0.718));
        assert!(
            ledger.doubts("bold", "m", 0.91, 0.3, 0.718),
            "FIXED: a threshold that suits one model never fires for a surer one"
        );
        assert!(!ledger.doubts("bold", "m", 0.97, 0.3, 0.718));
        // What is low for each cell is published.
        let published = ledger.sureness_to_json(0.3);
        assert!(
            published["timid"]["doubtful_under"]
                .as_f64()
                .is_some_and(|low| low < 0.85)
        );
        assert!(
            published["bold"]["doubtful_under"]
                .as_f64()
                .is_some_and(|low| low > 0.9)
        );
        assert_eq!(
            ledger.sureness_to_json(0.0)["bold"]["doubtful_under"],
            Value::Null
        );
        // A share of zero keeps the fixed threshold, whatever the history.
        assert!(!ledger.doubts("timid", "m", 0.80, 0.0, 0.718));
        // The history does not grow without bound.
        for _ in 0..1000 {
            let _ = ledger.doubts("timid", "m", 0.85, 0.3, 0.718);
        }
        let kept = ledger
            .sureness
            .lock()
            .unwrap()
            .get("timid")
            .map_or(0, std::collections::VecDeque::len);
        assert_eq!(kept, SURENESS_KEPT);
    }

    #[test]
    fn what_is_unsure_for_a_cell_survives_in_the_file_for_the_same_model_only() {
        let dir = std::env::temp_dir().join(format!("hecate-sureness-{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&dir);
        let file = dir.join("competence.json");

        let first = TissueLedger::remembering(file.clone()).expect("no file yet");
        for step in 0..40_u8 {
            let _ = first.doubts("timid", "m", 0.80 + f32::from(step) * 0.001, 0.3, 0.718);
        }
        // Too few of this one to say what is low for it: kept all the same.
        let _ = first.doubts("new", "m", 0.5, 0.3, 0.718);
        first.remember();

        // The node started again: 0.805 is low for this cell and over the fixed threshold,
        // so only what was kept can say it is doubtful.
        let second = TissueLedger::remembering(file.clone()).expect("the file just written");
        assert_eq!(
            second.sureness_to_json(0.3),
            first.sureness_to_json(0.3),
            "FORGOTTEN: what is unsure for each cell did not survive in the file"
        );
        assert_eq!(second.sureness_to_json(0.3)["timid"]["answers"], json!(40));
        assert_eq!(second.sureness_to_json(0.3)["new"]["answers"], json!(1));
        assert!(
            second.doubts("timid", "m", 0.805, 0.3, 0.718),
            "FORGOTTEN: the node started again is back to the fixed threshold"
        );

        // The same name with another model: a cell that has said nothing yet.
        let third = TissueLedger::remembering(file.clone()).expect("the file just written");
        assert!(
            !third.doubts("timid", "another-model", 0.805, 0.3, 0.718),
            "INHERITED: what was low for one model was used for another"
        );
        assert_eq!(third.sureness_to_json(0.3)["timid"]["answers"], json!(1));
        // And in one life of the node as well.
        assert!(!second.doubts("timid", "another-model", 0.805, 0.3, 0.718));
        assert_eq!(second.sureness_to_json(0.3)["timid"]["answers"], json!(1));
        // What is written then is of the model that answers now.
        third.remember();
        let fourth = TissueLedger::remembering(file.clone()).expect("the file just written");
        assert_eq!(fourth.sureness_to_json(0.3)["timid"]["answers"], json!(1));
        assert_eq!(fourth.sureness_to_json(0.3)["new"]["answers"], json!(1));

        // A file written before this was kept reads as it did, and knows none.
        std::fs::write(&file, r#"{"version":1,"cells":[]}"#).expect("write");
        let before = TissueLedger::remembering(file.clone()).expect("a file of before");
        assert_eq!(before.sureness_to_json(0.3), json!({}));

        // No more are read than are kept, the last ones; a row with no model or with
        // nothing in it is of no cell.
        let many: Vec<f32> = (0..300_u16)
            .map(|step| 0.5 + f32::from(step) * 0.001)
            .collect();
        let stored = json!({
            "version": 1,
            "cells": [],
            "sureness": [
                { "node": "many", "model": "m", "confidences": many },
                { "node": "nameless", "confidences": [0.5, 0.6] },
                { "node": "empty", "model": "m", "confidences": [] },
                { "node": "wild", "model": "m", "confidences": [1e39, 0.5] },
            ],
        });
        std::fs::write(&file, stored.to_string()).expect("write");
        let bounded = TissueLedger::remembering(file).expect("a file with too many");
        let published = bounded.sureness_to_json(0.3);
        assert_eq!(published["many"]["answers"], json!(SURENESS_KEPT));
        assert_eq!(published.get("nameless"), None);
        assert_eq!(published.get("empty"), None);
        assert_eq!(
            published["wild"]["answers"],
            json!(1),
            "a figure too large to be a confidence was read as one"
        );
        let oldest = bounded
            .sureness
            .lock()
            .unwrap()
            .get("many")
            .and_then(|history| history.front().copied())
            .expect("kept");
        assert!(
            (oldest - 0.544).abs() < 0.0005,
            "the first forty-four are the ones let go: {oldest}"
        );
        let _ = std::fs::remove_dir_all(&dir);
    }

    #[test]
    fn a_cell_asked_alone_is_waited_for_by_its_own_pace() {
        use std::time::Duration;
        let ledger = TissueLedger::default();
        let least = Duration::from_secs(10);
        assert_eq!(
            ledger.wait_alone("b", least),
            Duration::from_secs(40),
            "nothing known of its pace: a slow first answer is not a silence"
        );
        ledger.record_pace("b", Duration::from_secs(2));
        // What an answer was worth is counted beside it and changes nothing of the pace.
        let tipped = Said::TheAnswer {
            pivotal: Some(true),
        };
        let checked = |said, tissue_right, without| Checked {
            said,
            tissue_right,
            without,
        };
        ledger.record_worth(("b", "m"), "k", checked(tipped, true, None));
        ledger.record_worth(
            ("b", "m"),
            "k",
            checked(
                Said::TheAnswer {
                    pivotal: Some(false),
                },
                true,
                Some(true),
            ),
        );
        ledger.record_worth(("b", "m"), "k", checked(tipped, false, Some(false)));
        // Where it cannot be said whether the answer was needed, nothing is counted as tipped.
        ledger.record_worth(
            ("c", "m"),
            "k",
            checked(Said::TheAnswer { pivotal: None }, true, None),
        );
        let unsaid = ledger.worth_to_json();
        assert_eq!(unsaid[1]["with_the_answer"], json!(1), "{unsaid}");
        assert_eq!(unsaid[1]["tipped_right"], json!(0), "{unsaid}");
        ledger.record_worth(
            ("b", "m"),
            "k",
            checked(Said::Another { right: true }, false, None),
        );
        // The same cell on another kind of question is counted apart.
        ledger.record_worth(
            ("b", "m"),
            "other",
            checked(Said::Another { right: false }, true, Some(true)),
        );
        let worth = ledger.worth_to_json();
        assert_eq!(worth[0]["kind"], json!("k"), "{worth}");
        assert_eq!(worth[1]["kind"], json!("other"), "{worth}");
        assert_eq!(worth[1]["proposed"], json!(1), "{worth}");
        assert_eq!(worth[0]["without_right"], json!(1), "{worth}");
        assert_eq!(worth[0]["without_wrong"], json!(1), "{worth}");
        assert_eq!(worth[0]["without_unsettled"], json!(2), "{worth}");
        // Right with the cell where the others did not settle on the right answer, once; wrong
        // with it where they did, never.
        assert_eq!(worth[0]["changed_to_right"], json!(1), "{worth}");
        assert_eq!(worth[0]["changed_to_wrong"], json!(0), "{worth}");
        assert_eq!(worth[1]["changed_to_right"], json!(0), "{worth}");
        assert_eq!(worth[0]["proposed"], json!(4), "{worth}");
        assert_eq!(worth[0]["with_the_answer"], json!(3), "{worth}");
        assert_eq!(worth[0]["tipped_right"], json!(1), "{worth}");
        assert_eq!(worth[0]["tipped_wrong"], json!(1), "{worth}");
        assert_eq!(worth[0]["right_and_not_taken"], json!(1), "{worth}");
        assert!(worth[0]["usual_seconds"].as_f64().is_some(), "{worth}");
        assert_eq!(
            ledger.wait_alone("b", least),
            least,
            "three times two seconds is under the least"
        );
        for _ in 0..40 {
            ledger.record_pace("b", Duration::from_secs(12));
        }
        let slow = ledger.wait_alone("b", least);
        assert!(
            slow > Duration::from_secs(34) && slow <= Duration::from_secs(36),
            "a cell that takes twelve seconds is given three times that: {slow:?}"
        );
        assert_eq!(
            ledger.wait_alone("c", least),
            Duration::from_secs(40),
            "another cell"
        );
    }

    /// Weak and able are marked from one record, share and count together: that of the
    /// kind of the question where the cell was checked enough on it, and the one the cell
    /// was built with otherwise. Never the share of one beside the count of the other.
    #[test]
    fn weak_and_able_are_marked_from_one_record() {
        let ledger = TissueLedger::default();
        // Right on all of eighty questions overall; on its twelve of reasoning, on none.
        for answer in 0..80 {
            ledger.record_checked("far", "m", None, true);
            if answer < 12 {
                ledger.record_checked_in("far", "m", "reasoning", false);
            }
        }
        assert!(ledger.measured_in("far", "m", "reasoning"));
        assert!(!ledger.measured_in("far", "m", "code"));
        let built = |share: f32, answers: u32| Cell {
            node: "far".to_owned(),
            model: "m".to_owned(),
            role: CellRole::Multipotential,
            is_local: false,
            competence: Some(share),
            checked_answers: answers,
            unable: None,
            proven: false,
            voice: "far".to_owned(),
            shadowed: false,
            on_probation: false,
            beyond: false,
            voiceless: false,
            able_voice: false,
            checked_in_niche: false,
        };
        // Built with its record over everything: able by it.
        let mut cells = vec![built(81.0 / 82.0, 80)];
        ledger.mark_the_weak_and_the_able(&mut cells, None);
        assert_eq!((cells[0].voiceless, cells[0].able_voice), (false, true));
        // For a question of reasoning, the record of reasoning is the one read, whole:
        // established weak. The share of the kind beside the count it was built with
        // (1/14 over 80) is what the fault would have read; so is the share it was built
        // with beside the count of the kind.
        ledger.mark_the_weak_and_the_able(&mut cells, Some("reasoning"));
        assert_eq!((cells[0].voiceless, cells[0].able_voice), (true, false));
        // And it is so whatever share the cell carries by then: the share of the kind put
        // in its place, as the node does before this, changes nothing.
        let mut replaced = vec![built(1.0 / 14.0, 80)];
        ledger.mark_the_weak_and_the_able(&mut replaced, Some("reasoning"));
        assert_eq!(
            (replaced[0].voiceless, replaced[0].able_voice),
            (true, false)
        );
        // Where the two readings part: three right of twelve on a kind. Over its twelve
        // answers that establishes nothing (it may be right up to 0.55 of the time); the
        // same share beside the eighty of the other record would establish it weak.
        for answer in 0..12 {
            ledger.record_checked_in("far", "m", "math", answer < 3);
        }
        assert!(!tissue::establishes_weak(Some(4.0 / 14.0), 12));
        assert!(tissue::establishes_weak(Some(4.0 / 14.0), 80));
        let mut mixed = vec![built(81.0 / 82.0, 80)];
        ledger.mark_the_weak_and_the_able(&mut mixed, Some("math"));
        assert_eq!(
            (mixed[0].voiceless, mixed[0].able_voice),
            (false, false),
            "A SHARE OF ONE RECORD BESIDE THE COUNT OF ANOTHER"
        );
        // A kind it was not checked enough on: the record it was built with.
        ledger.mark_the_weak_and_the_able(&mut cells, Some("code"));
        assert_eq!((cells[0].voiceless, cells[0].able_voice), (false, true));
        // A cell nobody checked is neither.
        let mut unknown = vec![Cell {
            node: "new".to_owned(),
            competence: None,
            checked_answers: 0,
            ..built(0.0, 0)
        }];
        ledger.mark_the_weak_and_the_able(&mut unknown, Some("reasoning"));
        assert_eq!(
            (unknown[0].voiceless, unknown[0].able_voice),
            (false, false)
        );
    }

    /// The record of the kind of a question is given to a cell whole: its share and the
    /// count that share rests on. What the cell is then shown to be is what that one record
    /// shows, and a cell not checked enough on the kind keeps the pair it was built with.
    #[test]
    fn the_share_of_a_kind_comes_with_the_count_it_rests_on() {
        let ledger = TissueLedger::default();
        // "sure": half right of eighty questions in words, ten right of twelve on reasoning.
        for answer in 0..80 {
            ledger.record_checked_in("sure", "m", IN_WORDS, answer < 40);
        }
        for answer in 0..12 {
            ledger.record_checked_in("sure", "m", "reasoning", answer < 10);
        }
        // "new": no record of its own beside thirty-four right of forty on reasoning.
        for answer in 0..40 {
            ledger.record_checked_in("new", "m", "reasoning", answer < 34);
        }
        // And nine answers on another kind: one too few to say anything of it there.
        for _ in 0..9 {
            ledger.record_checked_in("sure", "m", "math", true);
        }
        assert!(ledger.measured_in("sure", "m", "reasoning"));
        assert!(!ledger.measured_in("sure", "m", "code"));
        assert!(!ledger.measured_in("sure", "m", "math"));
        let built = |node: &str, record: Option<(f32, u32)>| Cell {
            node: node.to_owned(),
            model: "m".to_owned(),
            role: CellRole::Multipotential,
            is_local: false,
            competence: record.map(|(share, _)| share),
            checked_answers: record.map_or(0, |(_, answers)| answers),
            unable: None,
            proven: false,
            voice: node.to_owned(),
            shadowed: false,
            on_probation: false,
            beyond: false,
            voiceless: false,
            able_voice: false,
            checked_in_niche: false,
        };
        // As the node builds them: each with the record over what the question carried.
        let as_built = [
            built("sure", ledger.record_of("sure", "m", None, IN_WORDS)),
            built("new", ledger.record_of("new", "m", None, IN_WORDS)),
        ];
        let (of_sure, of_new) = ((11.0_f32 / 14.0, 12_u32), (35.0_f32 / 42.0, 40_u32));
        assert_eq!(ledger.record_on("sure", "m", "reasoning"), Some(of_sure));
        assert_eq!(ledger.record_on("new", "m", "reasoning"), Some(of_new));
        assert_eq!(ledger.record_on("sure", "m", "code"), None);

        let mut cells = as_built.to_vec();
        ledger.strengths_of_the_kind(&mut cells, Some("reasoning"));
        for (cell, (share, answers)) in cells.iter().zip([of_sure, of_new]) {
            assert_eq!(
                (cell.competence, cell.checked_answers),
                (Some(share), answers),
                "A SHARE OF ONE RECORD OVER THE COUNT OF ANOTHER ({})",
                cell.node
            );
            let (shown, may_be) = tissue::bounds(Some(share), answers);
            assert!((cell.shown() - shown).abs() < f32::EPSILON);
            assert!((cell.may_be() - may_be).abs() < f32::EPSILON);
        }
        // What the fault read, and that it is not what the record shows: the share of the
        // kind over the eighty of the other record (surer than twelve answers make it), and
        // over no count at all (as unsure as a cell checked the least, with forty behind it).
        assert!(tissue::bounds(Some(of_sure.0), 80).0 > cells[0].shown() + 0.01);
        assert!(tissue::bounds(Some(of_new.0), 0).0 < cells[1].shown() - 0.01);

        // A kind the cell was never checked on, one it was checked too little on, and no
        // kind: the pair it was built with.
        assert_eq!(ledger.record_on("sure", "m", "math"), None);
        for kind in [Some("code"), Some("math"), None] {
            let mut kept = as_built.to_vec();
            ledger.strengths_of_the_kind(&mut kept, kind);
            assert_eq!(kept, as_built, "{kind:?}");
        }
        assert_eq!(
            (as_built[0].competence, as_built[0].checked_answers),
            (Some(41.0 / 82.0), 80)
        );
        // The tenth answer on that kind makes a record of it, and then it is given whole.
        ledger.record_checked_in("sure", "m", "math", true);
        let mut tenth = as_built.to_vec();
        ledger.strengths_of_the_kind(&mut tenth, Some("math"));
        assert_eq!(
            (tenth[0].competence, tenth[0].checked_answers),
            (Some(11.0 / 12.0), 10)
        );
        assert_eq!(tenth[1], as_built[1]);
        assert_eq!(
            (as_built[1].competence, as_built[1].checked_answers),
            (None, 0)
        );
    }

    /// What was checked of a cell on questions in words places it for questions in words and
    /// for no other: a cell that reads pictures, examined on ninety-two questions it cannot
    /// do, is a cell nobody checked when the question carries a picture (report 23.85).
    #[test]
    fn what_was_checked_in_words_is_not_held_against_a_cell_on_pictures() {
        let ledger = TissueLedger::default();
        let (words, picture) = (carried_key(false, None), carried_key(true, None));
        for answer in 0..92 {
            let right = answer < 10;
            ledger.record_checked("eyes", "m", None, right);
            ledger.record_checked_in("eyes", "m", &words, right);
        }
        // In words it is known, and known poor.
        let (share, answers) = ledger
            .record_of("eyes", "m", None, &words)
            .expect("checked in words");
        assert!(share < 0.2 && answers == 92, "{share} {answers}");
        // With a picture, or where a mask is wanted, nothing was checked of it.
        assert_eq!(ledger.record_of("eyes", "m", None, &picture), None);
        assert_eq!(
            ledger.record_of("eyes", "m", None, &carried_key(true, Some("mask"))),
            None
        );
        // Checked on pictures, that record is the one read, and the words do not weigh on it.
        for _ in 0..12 {
            ledger.record_checked_in("eyes", "m", &picture, true);
        }
        let (share, answers) = ledger
            .record_of("eyes", "m", None, &picture)
            .expect("checked on pictures");
        assert!(share > 0.9 && answers == 12, "{share} {answers}");
        // A niche is of questions in words: its record is not read for a picture either.
        for _ in 0..12 {
            ledger.record_checked("sums", "m", Some("math"), true);
        }
        assert!(
            ledger
                .record_of("sums", "m", Some("math"), &words)
                .is_some()
        );
        assert_eq!(ledger.record_of("sums", "m", Some("math"), &picture), None);
    }

    #[test]
    fn the_better_informed_record_of_a_cell_is_taken_and_counts_are_never_added() {
        let ledger = TissueLedger::default();
        for _ in 0..4 {
            ledger.record_checked("b", "m", None, true);
        }
        let theirs = json!([
            { "node": "b", "model": "m", "niche": null, "checked": 12, "right": 9 },
            { "node": "c", "model": "m", "niche": "math", "checked": 20, "right": 20 },
            { "node": "d", "model": "m", "niche": null, "checked": 3, "right": 5 },
            { "node": "", "model": "m", "checked": 9, "right": 1 },
            { "model": "m", "checked": 9, "right": 1 },
        ]);
        assert_eq!(
            ledger.adopt(&theirs),
            2,
            "two rows better informed, three that are not rows"
        );
        let rows = ledger.checked_to_json();
        let of = |node: &str| {
            rows.as_array()
                .and_then(|rows| rows.iter().find(|row| row["node"] == node))
                .cloned()
                .unwrap_or(Value::Null)
        };
        assert_eq!(
            of("b")["checked"],
            json!(12),
            "ADDED if this is 16: the same answers twice"
        );
        assert_eq!(of("b")["right"], json!(9));
        assert_eq!(of("c")["niche"], json!("math"));
        assert_eq!(
            of("d"),
            Value::Null,
            "more right than asked is not a record"
        );

        // Told the same again, or less, nothing changes: a record that goes round does not grow.
        assert_eq!(ledger.adopt(&theirs), 0);
        let less = json!([{ "node": "b", "model": "m", "niche": null, "checked": 5, "right": 5 }]);
        assert_eq!(ledger.adopt(&less), 0);
        assert_eq!(ledger.adopt(&json!("not a list")), 0);

        // Two doors with as many answers each and different counts end with the same record.
        let (one, other) = (TissueLedger::default(), TissueLedger::default());
        let seen_by_one =
            json!([{ "node": "x", "model": "m", "niche": null, "checked": 10, "right": 7 }]);
        let seen_by_other =
            json!([{ "node": "x", "model": "m", "niche": null, "checked": 10, "right": 4 }]);
        one.adopt(&seen_by_one);
        other.adopt(&seen_by_other);
        one.adopt(&other.checked_to_json());
        other.adopt(&one.checked_to_json());
        assert_eq!(
            one.checked_to_json(),
            other.checked_to_json(),
            "DIVERGED: two doors of one tissue hold different records of the same cell"
        );
    }

    #[test]
    fn a_cell_introduces_itself_and_one_that_hides_behind_its_token_is_told_apart() {
        let said = Introduction::read(
            &json!({
                "alive": true, "node": "jetson", "model": "qwen2.5-3b-instruct",
                "tissue": { "composition": { "role": "specialist:code", "reads": ["vision"] } },
            })
            .to_string(),
        )
        .expect("a full /health");
        assert_eq!(
            said,
            Introduction {
                node: "jetson".to_owned(),
                model: "qwen2.5-3b-instruct".to_owned(),
                role: Some("specialist:code".to_owned()),
                kinds: vec!["vision".to_owned()],
                beyond: false,
            }
        );
        // A cell says by itself that it is beyond the network; one of 4.19.0 said it among
        // what it reads, and is still understood.
        for body in [
            r#"{"node":"far","model":"m","tissue":{"composition":{"beyond":true,"reads":[]}}}"#,
            r#"{"node":"far","model":"m","tissue":{"composition":{"reads":["beyond"]}}}"#,
        ] {
            assert!(
                Introduction::read(body).expect("it says who it is").beyond,
                "{body}"
            );
        }
        let hidden = Introduction::read(r#"{"alive":true}"#).expect_err("no name, no model");
        assert!(hidden.contains("token"), "{hidden}");
        assert!(Introduction::read("<html>").is_err());
    }

    #[test]
    fn what_was_checked_survives_in_its_file_and_a_broken_file_is_said() {
        let dir = std::env::temp_dir().join(format!("hecate-memory-{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&dir);
        let file = dir.join("deeper").join("competence.json");

        let first = TissueLedger::remembering(file.clone()).expect("no file yet: an empty memory");
        assert_eq!(first.competence("b", "m", None), None);
        for _ in 0..12 {
            first.record_checked("b", "m", Some("math"), true);
        }
        first.record_checked("c", "m", None, false);
        // Three times `c` came over to `b` after a second look, once the other way.
        for _ in 0..3 {
            first.record_yield(mesh_router::Dimension::Razonamiento, "b", "c");
        }
        first.record_yield(mesh_router::Dimension::Razonamiento, "c", "b");
        // `b` wrote three programs and two came to an answer; `c` wrote one that did not.
        first.record_program("b", "m", true);
        first.record_program("b", "m", true);
        first.record_program("b", "m", false);
        first.record_program("c", "m", false);
        first.remember();

        let second = TissueLedger::remembering(file.clone()).expect("the file just written");
        assert_eq!(
            second.competence("b", "m", Some("math")),
            first.competence("b", "m", Some("math"))
        );
        assert!(
            second.competence("b", "m", None).is_some(),
            "twelve checked answers were kept"
        );
        assert_eq!(second.checked_to_json(), first.checked_to_json());
        let to_b = second.yielded_to(mesh_router::Dimension::Razonamiento, "c", "b");
        assert_eq!(
            (to_b.aciertos, to_b.fallos),
            (3, 1),
            "FORGOTTEN: who came over to whom did not survive in the file"
        );
        assert_eq!(second.yields_to_json(), first.yields_to_json());
        assert_eq!(
            second.programs_to_json(),
            first.programs_to_json(),
            "FORGOTTEN: who writes programs that come to something did not survive in the file"
        );
        assert!(
            second.programs_pointed("b", "m") > second.programs_pointed("c", "m"),
            "the node started again asks first the cell whose programs came to something"
        );
        assert!(
            (second.programs_pointed("b", "another-model") - 0.5).abs() < f32::EPSILON,
            "INHERITED: a node that comes back with another model has written nothing yet"
        );
        assert_eq!(
            second.competence("b", "another-model", Some("math")),
            None,
            "INHERITED: a node that comes back with another model is a cell nobody has checked"
        );
        assert_eq!(
            second.to_json()["requests"],
            json!(0),
            "the counters of a run are not kept"
        );

        std::fs::write(&file, "{ not json").expect("write");
        let broken = TissueLedger::remembering(file).expect_err("a file that is not a memory");
        assert!(broken.contains("--tissue-memory"), "{broken}");
        let _ = std::fs::remove_dir_all(&dir);
    }

    #[test]
    fn the_ledger_learns_a_competence_from_checked_answers_by_niche_and_overall() {
        let ledger = TissueLedger::default();
        assert_eq!(
            ledger.competence("b", "m", Some("math")),
            None,
            "nobody was checked"
        );
        for _ in 0..10 {
            ledger.record_checked("b", "m", Some("math"), true);
            ledger.record_checked("b", "m", None, false);
        }
        // In its niche: ten right of ten. Overall: ten right of twenty.
        let in_niche = ledger.competence("b", "m", Some("math")).expect("measured");
        let overall = ledger.competence("b", "m", None).expect("measured");
        assert!((in_niche - 11.0 / 12.0).abs() < 1e-6, "{in_niche}");
        assert!((overall - 0.5).abs() < 1e-6, "{overall}");
        // A niche that was never checked falls back to what is known overall.
        assert_eq!(ledger.competence("b", "m", Some("code")), Some(overall));
        assert_eq!(ledger.competence("c", "m", None), None);
        let published = ledger.checked_to_json();
        assert_eq!(published.as_array().map(Vec::len), Some(2), "{published}");
        assert_eq!(published[0]["niche"], Value::Null);
        assert_eq!(published[0]["checked"], json!(20));
        assert_eq!(published[1]["niche"], json!("math"));
        assert_eq!(published[1]["right"], json!(10));
    }

    #[test]
    fn a_cell_whose_model_wrote_nothing_is_not_on_its_way_to_being_taken_for_fallen() {
        let cell = |node: &str| Cell {
            node: node.to_owned(),
            model: "m".to_owned(),
            role: CellRole::Multipotential,
            is_local: false,
            competence: None,
            checked_answers: 0,
            unable: None,
            proven: false,
            voice: node.to_owned(),
            shadowed: false,
            on_probation: false,
            beyond: false,
            voiceless: false,
            able_voice: false,
            checked_in_niche: false,
        };
        let cells = [cell("far"), cell("gone")];
        // As the node of a cell says it: the failure of the client, through the node's own
        // reply, which names its kind.
        let nothing = mesh_worker_net::backend::BackendError::Engine {
            status: 502,
            body: format!(
                "the model used its 256{}: ask with more room (max_tokens)",
                mesh_worker_net::backend::openai::WROTE_NOTHING
            ),
        };
        let (status, empty) = super::super::engine_failure(&nothing);
        assert_eq!(status, 502);
        assert_eq!(
            empty["error"]["kind"],
            json!(super::super::WROTE_NOTHING_KIND)
        );
        let said_in_words = empty["error"]["message"]
            .as_str()
            .expect("words")
            .to_owned();
        let broken = error_body(502, "the cell did not answer: transporte: refused").1;
        assert!(wrote_nothing(502, &empty) && !wrote_nothing(502, &broken));
        // Told by the kind and that status, and by nothing else.
        let other = mesh_worker_net::backend::BackendError::Engine {
            status: 502,
            body: "out of memory".to_owned(),
        };
        assert!(
            super::super::engine_failure(&other).1["error"]
                .get("kind")
                .is_none(),
            "an engine that broke is not said to have written nothing"
        );
        for status in [200, 400, 429, 500, 503] {
            assert!(
                !wrote_nothing(status, &empty),
                "NOT COUNTED: the kind under a {status} is not the answer of nothing of a cell"
            );
        }
        assert!(
            !wrote_nothing(502, &error_body(502, &said_in_words).1),
            "NOT COUNTED: the words alone, in a reply some node rewrote, are not the kind"
        );
        assert!(!wrote_nothing(
            502,
            &json!({ "error": { "kind": 7, "message": said_in_words } })
        ));
        assert!(!wrote_nothing(502, &json!("wrote_nothing")));
        let more_than_enough = mesh_orchestrator::cell_failover::FALLOS_PARA_CAIDA + 2;
        let ledger = TissueLedger::default();
        for _ in 0..more_than_enough {
            ledger.note_who_answered(&cells, &[(0, 502, empty.clone()), (1, 502, broken.clone())]);
        }
        assert_eq!(
            ledger.down(),
            vec!["gone".to_owned()],
            "SET ASIDE: a cell that was reached and wrote nothing was taken for one that fell"
        );
        // Neither a failure nor a success: what the cell had failed before is kept as it was.
        let ledger = TissueLedger::default();
        let far = &cells[..1];
        for _ in 0..mesh_orchestrator::cell_failover::FALLOS_PARA_CAIDA - 1 {
            ledger.note_who_answered(far, &[(0, 502, broken.clone())]);
        }
        for _ in 0..more_than_enough {
            ledger.note_who_answered(far, &[(0, 502, empty.clone())]);
        }
        assert_eq!(ledger.down(), Vec::<String>::new());
        ledger.note_who_answered(far, &[(0, 502, broken)]);
        assert_eq!(
            ledger.down(),
            vec!["far".to_owned()],
            "FORGOTTEN: an answer of nothing wiped the failures the cell had in a row"
        );
    }

    #[test]
    fn a_cell_whose_service_is_busy_is_said_so_by_its_kind_and_is_not_taken_for_fallen() {
        let cell = |node: &str| Cell {
            node: node.to_owned(),
            model: "m".to_owned(),
            role: CellRole::Multipotential,
            is_local: false,
            competence: None,
            checked_answers: 0,
            unable: None,
            proven: false,
            voice: node.to_owned(),
            shadowed: false,
            on_probation: false,
            beyond: false,
            voiceless: false,
            able_voice: false,
            checked_in_niche: false,
        };
        let cells = [cell("far"), cell("gone")];
        let engine = |status: u16, body: &str| mesh_worker_net::backend::BackendError::Engine {
            status,
            body: body.to_owned(),
        };
        // Each of the three a client asks again for, as the node of the cell says it.
        for status in mesh_worker_net::backend::openai::ASKED_AGAIN_ON {
            let (said, reply) = super::super::engine_failure(&engine(status, "rate limit"));
            assert_eq!(said, 502, "a cell that did not answer the task");
            assert_eq!(reply["error"]["kind"], json!(super::super::BUSY_KIND));
            assert!(said_busy(said, &reply) && !wrote_nothing(said, &reply));
        }
        let busy = super::super::engine_failure(&engine(429, "rate limit")).1;
        // A request the engine refused is said with a kind of its own, and not as busy.
        assert_eq!(
            super::super::engine_failure(&engine(400, "bad request")).1["error"]["kind"],
            json!(super::super::REFUSED_KIND)
        );
        // An engine that broke or a failure that is not of an engine is not a busy service.
        for other in [
            engine(500, "out of memory"),
            engine(502, "bad gateway"),
            engine(504, "timeout"),
            mesh_worker_net::backend::BackendError::Transport("429".to_owned()),
            mesh_worker_net::backend::BackendError::Protocol("503".to_owned()),
        ] {
            assert!(
                super::super::engine_failure(&other).1["error"]
                    .get("kind")
                    .is_none(),
                "SAID BUSY: {other}"
            );
        }
        // Told by the kind under that status, and by nothing else.
        for status in [200, 400, 429, 500, 503] {
            assert!(!said_busy(status, &busy), "the kind under a {status}");
        }
        let words = busy["error"]["message"].as_str().expect("words").to_owned();
        assert!(!said_busy(502, &error_body(502, &words).1));
        assert!(!said_busy(502, &json!({ "error": { "kind": 7 } })));
        assert!(!said_busy(502, &json!("busy")));
        // Not on its way to being taken for fallen, and what it had failed is kept.
        let broken = error_body(502, "the cell did not answer: transporte: refused").1;
        let more_than_enough = mesh_orchestrator::cell_failover::FALLOS_PARA_CAIDA + 2;
        let ledger = TissueLedger::default();
        for _ in 0..more_than_enough {
            ledger.note_who_answered(&cells, &[(0, 502, busy.clone()), (1, 502, broken.clone())]);
        }
        assert_eq!(
            ledger.down(),
            vec!["gone".to_owned()],
            "SET ASIDE: a cell whose service said it is busy was taken for one that fell"
        );
        let ledger = TissueLedger::default();
        let far = &cells[..1];
        for _ in 0..mesh_orchestrator::cell_failover::FALLOS_PARA_CAIDA - 1 {
            ledger.note_who_answered(far, &[(0, 502, broken.clone())]);
        }
        for _ in 0..more_than_enough {
            ledger.note_who_answered(far, &[(0, 502, busy.clone())]);
        }
        assert_eq!(ledger.down(), Vec::<String>::new());
        ledger.note_who_answered(far, &[(0, 502, broken)]);
        assert_eq!(
            ledger.down(),
            vec!["far".to_owned()],
            "FORGOTTEN: a busy answer wiped the failures the cell had in a row"
        );

        // A request a cell cannot take is not on its way to being taken for fallen either,
        // and forgets nothing; a cell that refuses this node is.
        let refused = |status: u16| error_body(status, "refused").1;
        let ledger = TissueLedger::default();
        for _ in 0..more_than_enough {
            for status in [400, 413, 422] {
                ledger.note_who_answered(far, &[(0, status, refused(status))]);
            }
        }
        assert_eq!(
            ledger.down(),
            Vec::<String>::new(),
            "SET ASIDE: a cell that refused requests it cannot take was taken for one that fell"
        );
        let broken = error_body(502, "the cell did not answer: transporte: refused").1;
        for _ in 0..mesh_orchestrator::cell_failover::FALLOS_PARA_CAIDA - 1 {
            ledger.note_who_answered(far, &[(0, 502, broken.clone())]);
        }
        ledger.note_who_answered(far, &[(0, 400, refused(400))]);
        assert_eq!(ledger.down(), Vec::<String>::new());
        ledger.note_who_answered(far, &[(0, 502, broken)]);
        assert_eq!(
            ledger.down(),
            vec!["far".to_owned()],
            "FORGOTTEN: a request that was wrong wiped the failures the cell had in a row"
        );
        // The same when it is the node of the cell that says its own engine refused the
        // request: a 502 with that kind, and not under any other status.
        let engine = |status: u16| mesh_worker_net::backend::BackendError::Engine {
            status,
            body: "no".to_owned(),
        };
        for status in [400, 413, 415, 422] {
            let (said, reply) = super::super::engine_failure(&engine(status));
            assert_eq!(said, 502, "a cell that did not answer the task");
            assert_eq!(reply["error"]["kind"], json!(super::super::REFUSED_KIND));
            assert!(said_refused(said, &reply) && !said_busy(said, &reply));
            assert!(!wrote_nothing(said, &reply));
        }
        // An engine that refuses this node, one that is busy and one that broke are not
        // said to have refused the request.
        for status in [401, 403, 404, 429, 500, 503] {
            assert_ne!(
                super::super::engine_failure(&engine(status)).1["error"]["kind"],
                json!(super::super::REFUSED_KIND),
                "SAID REFUSED: a {status}"
            );
        }
        let by_kind = super::super::engine_failure(&engine(400)).1;
        for status in [200, 400, 500, 503] {
            assert!(!said_refused(status, &by_kind), "the kind under a {status}");
        }
        let ledger = TissueLedger::default();
        for _ in 0..more_than_enough {
            ledger.note_who_answered(far, &[(0, 502, by_kind.clone())]);
        }
        assert_eq!(
            ledger.down(),
            Vec::<String>::new(),
            "SET ASIDE: a cell whose engine refused requests it cannot take was taken for fallen"
        );
        let broken = error_body(502, "the cell did not answer: transporte: refused").1;
        for _ in 0..mesh_orchestrator::cell_failover::FALLOS_PARA_CAIDA - 1 {
            ledger.note_who_answered(far, &[(0, 502, broken.clone())]);
        }
        ledger.note_who_answered(far, &[(0, 502, by_kind)]);
        assert_eq!(ledger.down(), Vec::<String>::new());
        ledger.note_who_answered(far, &[(0, 502, broken)]);
        assert_eq!(
            ledger.down(),
            vec!["far".to_owned()],
            "FORGOTTEN: a refusal said by its kind wiped the failures the cell had in a row"
        );
        let ledger = TissueLedger::default();
        for status in [401, 403, 404]
            .into_iter()
            .cycle()
            .take(more_than_enough as usize)
        {
            ledger.note_who_answered(far, &[(0, status, refused(status))]);
        }
        assert_eq!(
            ledger.down(),
            vec!["far".to_owned()],
            "ASKED FOR EVER: a cell that refuses this node was not taken for fallen"
        );
    }
}
