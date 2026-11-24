//! The parts of HECATE that are written in Goose, behind a door a Rust caller can use.
//!
//! # What is here
//!
//! One kernel (`goose/tissue_kernel.goose`) with the rules a tissue applies to the answers of
//! its cells, each for the text it reads (ASCII, the accented Latin letters the rule folds and
//! the punctuation of typography):
//!
//! * whether two answers say the same thing, and the grouping of all the answers of a question
//!   (`mesh_router::tissue::same_answer`, `agreement`);
//! * the **judgement of a round** in one call: the grouping, the independent voices behind
//!   each group, whether one is settled and whether the cells still to answer could change it
//!   (`independent_support`, `settled`, `decided_without`);
//! * which answers say that their cell does not know (`says_it_does_not_know`);
//! * where every reply of a round concludes and where its working is (`split_conclusion`).
//!
//! Its C is written by the Goose compiler (`scripts/build-goose-kernel.sh`) and kept in the
//! tree, so that building the node needs a C compiler and not Goose.
//!
//! # Why a thread of its own
//!
//! A Goose program is called from the thread that started it: its exported functions are not
//! thread-safe (Goose reference, "Exporting Goose functions to C"). The node answers on many
//! threads, so the kernel lives on one thread of its own and is handed work through a channel.
//! That hand-over costs more than the comparison of two short answers does, which is why every
//! door offered here takes **all** the answers of a round in one call.
//!
//! # Where it is built, and what it does before it is trusted
//!
//! On 64-bit Windows and on 64-bit Linux, x86 and ARM. On Windows it was built and run by this
//! project; for Linux its C compiles and **had not been run when this was written**.
//!
//! # It is off unless asked for
//!
//! Measured on 2026-11-23, release build: a reading of a round takes 4,6 µs by the rules
//! written in Rust and 12,2 µs through the kernel, because the work has to be handed to its
//! thread and waited for. The holder's rule is that a part goes to Goose where that is faster
//! and does not where it is slower, so the node applies the rules in Rust and the kernel is
//! used only when [`SWITCH`] says `on`. `hecate-node goose` turns it on for one comparison
//! with the rules in Rust on the machine it is run on. Nor is the kernel taken at its word
//! when it is on: the first time it is needed it is asked a set of questions whose answers
//! are known ([`CHECKS`]), and if one comes back different it is left aside for the life of
//! the process and the caller applies its own rule, as it does where the kernel is not
//! built. [`state`] says which happened.
//!
//! # Unsafe
//!
//! This is the one crate of the workspace that allows `unsafe`: calling C needs it. Every
//! block says why it holds.

use std::sync::atomic::{AtomicU64, Ordering};

/// Calls the kernel answered.
static ANSWERED: AtomicU64 = AtomicU64::new(0);
/// Calls the kernel declined: a text it does not read.
static DECLINED: AtomicU64 = AtomicU64::new(0);

/// Whether the Goose kernel is built into this binary.
#[must_use]
pub const fn built_in() -> bool {
    cfg!(goose_kernel)
}

/// How many calls the kernel answered and how many it declined (a text it does not read),
/// since the process started.
#[must_use]
pub fn counts() -> (u64, u64) {
    (
        ANSWERED.load(Ordering::Relaxed),
        DECLINED.load(Ordering::Relaxed),
    )
}

/// The variable that turns the kernel on (`on`). Left unset, or with anything else, the
/// kernel is not used: the rules written in Rust are faster than reaching it.
pub const SWITCH: &str = "HECATE_GOOSE";

/// What [`turn`] set: 0 nothing, 1 on, 2 off.
static TURNED: std::sync::atomic::AtomicU8 = std::sync::atomic::AtomicU8::new(0);

/// Turns the kernel on or off for this process, whatever [`SWITCH`] says: what a command that
/// compares the kernel with the rules written in Rust does before it starts.
pub fn turn(on: bool) {
    TURNED.store(if on { 1 } else { 2 }, Ordering::Relaxed);
}

/// Whether the kernel is to be used: what [`turn`] set, else whether [`SWITCH`] says `on`.
fn wanted() -> bool {
    static WANTED: std::sync::OnceLock<bool> = std::sync::OnceLock::new();
    match TURNED.load(Ordering::Relaxed) {
        1 => true,
        2 => false,
        _ => *WANTED.get_or_init(|| std::env::var(SWITCH).as_deref() == Ok("on")),
    }
}

/// What can be said of the kernel in this process.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum State {
    /// Not built into this binary.
    NotBuilt,
    /// Built in and turned off by [`SWITCH`].
    Off,
    /// Built in, asked its known questions, and answered every one as expected.
    Checked,
    /// Built in, and it answered one of its known questions differently, or its thread did not
    /// start: it is left aside and the rules written in Rust are used.
    Failed,
}

impl State {
    /// The word a node publishes for it.
    #[must_use]
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::NotBuilt => "not built",
            Self::Off => "off",
            Self::Checked => "checked",
            Self::Failed => "failed its check",
        }
    }
}

/// The state of the kernel. Asking starts it and checks it, when it is built in and wanted.
#[must_use]
pub fn state() -> State {
    if !built_in() {
        State::NotBuilt
    } else if !wanted() {
        State::Off
    } else if kernel::usable() {
        State::Checked
    } else {
        State::Failed
    }
}

/// Counts a call as answered or declined, where the kernel is built in.
fn counted<T>(answer: Option<T>) -> Option<T> {
    if built_in() {
        let counter = if answer.is_some() {
            &ANSWERED
        } else {
            &DECLINED
        };
        counter.fetch_add(1, Ordering::Relaxed);
    }
    answer
}

/// Groups the answers of a question by what they say.
///
/// For each text, the number of its group in order of first appearance, or `None` for a text
/// without words. The whole result is `None` when the kernel is not built in, when a text is
/// not one it reads, or when it failed its check: the caller then applies the rule itself.
#[must_use]
pub fn agreement(texts: &[&str]) -> Option<Vec<Option<usize>>> {
    if !wanted() {
        return None;
    }
    counted(kernel::agreement(texts))
}

/// Whether two answers say the same thing, by the kernel. `None` as [`agreement`].
#[must_use]
pub fn same_answer(a: &str, b: &str) -> Option<bool> {
    if !wanted() {
        return None;
    }
    kernel::same_answer(a, b)
}

/// What the kernel says of a round of answers.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Judgement {
    /// For each answer, the number of its group in order of first appearance; `None` for an
    /// answer without words.
    pub groups: Vec<Option<usize>>,
    /// How many groups there are.
    pub count: usize,
    /// The group with two independent voices or more behind it and strictly more than behind
    /// any other, when the answers are divided and there is one.
    pub settled: Option<usize>,
    /// Whether the cells still to answer could not change which answer is taken.
    pub decided: bool,
}

/// One answer of a round, as the kernel is told of it.
#[derive(Debug, Clone, Copy)]
pub struct Voice<'a> {
    /// What the cell wrote.
    pub text: &'a str,
    /// A number for the family of its model: equal numbers are one voice.
    pub family: i32,
    /// Whether its cell counts as a voice.
    pub counts: bool,
}

/// The whole judgement of a round, in one call: the grouping, whether a group is settled and
/// whether the answer is decided without the `waiting` voices that have not answered.
///
/// `None` as [`agreement`].
#[must_use]
pub fn judge(voices: &[Voice<'_>], waiting: usize) -> Option<Judgement> {
    if !wanted() {
        return None;
    }
    counted(kernel::judge(voices, waiting))
}

/// For each answer, whether it says that its cell does not know. `None` as [`agreement`].
#[must_use]
pub fn shrugs(texts: &[&str]) -> Option<Vec<bool>> {
    if !wanted() {
        return None;
    }
    counted(kernel::shrugs(texts))
}

/// Where a reply concludes and where its working is, as places in its bytes.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Conclusion {
    /// The answer.
    pub answer: std::ops::Range<usize>,
    /// The working that led to it, when there is one.
    pub working: Option<std::ops::Range<usize>>,
}

/// The conclusion and the working of every reply of a round. `None` as [`agreement`].
#[must_use]
pub fn conclusions(texts: &[&str]) -> Option<Vec<Conclusion>> {
    if !wanted() {
        return None;
    }
    counted(kernel::conclusions(texts))
}

/// The questions the kernel is asked before it is trusted, with their answers: pairs of
/// answers and whether they say the same.
pub const CHECKS: [(&str, &str, bool); 8] = [
    ("2 + 2 = 4", "It is 4.", true),
    ("4.0", "4", true),
    ("El resultado es 1,50", "1.5", true),
    ("4", "5", false),
    ("Paris", "The capital of France is Paris", true),
    ("S\u{f3}crates es mortal", "socrates es mortal.", true),
    ("-3", "minus -3.0", true),
    ("07:05", "7:05", false),
];

#[cfg(not(goose_kernel))]
mod kernel {
    use super::{Conclusion, Judgement, Voice};

    /// Not built in.
    pub fn usable() -> bool {
        false
    }

    /// Not built in: the caller applies the rule itself.
    pub fn agreement(_texts: &[&str]) -> Option<Vec<Option<usize>>> {
        None
    }

    /// Not built in: the caller applies the rule itself.
    pub fn same_answer(_a: &str, _b: &str) -> Option<bool> {
        None
    }

    /// Not built in: the caller applies the rule itself.
    pub fn judge(_voices: &[Voice<'_>], _waiting: usize) -> Option<Judgement> {
        None
    }

    /// Not built in: the caller applies the rule itself.
    pub fn shrugs(_texts: &[&str]) -> Option<Vec<bool>> {
        None
    }

    /// Not built in: the caller applies the rule itself.
    pub fn conclusions(_texts: &[&str]) -> Option<Vec<Conclusion>> {
        None
    }
}

#[cfg(goose_kernel)]
#[allow(unsafe_code)]
mod kernel {
    use std::os::raw::{c_char, c_int};
    use std::sync::mpsc::{Sender, channel, sync_channel};
    use std::sync::{Mutex, OnceLock};

    use super::{CHECKS, Conclusion, Judgement, Voice};

    /// A view of bytes as the Goose header declares it (`sl_u8`, packed).
    #[repr(C, packed)]
    #[derive(Clone, Copy)]
    struct Bytes {
        data: *const u8,
        len: i64,
    }

    /// A view of 32-bit integers as the Goose header declares it (`sl_i32`, packed).
    #[repr(C, packed)]
    #[derive(Clone, Copy)]
    struct Integers {
        data: *mut i32,
        len: i64,
    }

    unsafe extern "C" {
        fn goose_init(argc: c_int, argv: *mut *mut c_char);
        fn hecate_same_answer(a: Bytes, b: Bytes) -> i32;
        fn hecate_agreement(texts: Bytes, ends: Integers, groups: Integers) -> i32;
        fn hecate_judge(
            texts: Bytes,
            ends: Integers,
            families: Integers,
            counts: Integers,
            waiting: i32,
            out: Integers,
        ) -> i32;
        fn hecate_shrugs(texts: Bytes, ends: Integers, out: Integers) -> i32;
        fn hecate_conclusions(texts: Bytes, ends: Integers, out: Integers) -> i32;
    }

    fn bytes(of: &[u8]) -> Bytes {
        Bytes {
            data: of.as_ptr(),
            len: i64::try_from(of.len()).unwrap_or(0),
        }
    }

    fn integers(of: &mut [i32]) -> Integers {
        Integers {
            data: of.as_mut_ptr(),
            len: i64::try_from(of.len()).unwrap_or(0),
        }
    }

    /// Something to do on the kernel's thread.
    type Work = Box<dyn FnOnce() + Send>;

    /// The comparison of two answers. Only ever called on the kernel's thread.
    fn same_on_this_thread(a: &[u8], b: &[u8]) -> i32 {
        // SAFETY: both views point at slices that live until the call returns; the kernel
        // only reads them. The caller is on the kernel's thread, after `goose_init`.
        unsafe { hecate_same_answer(bytes(a), bytes(b)) }
    }

    /// The way to the kernel's thread, started and checked the first time it is needed.
    /// `None`: the thread did not start, or the kernel answered a known question differently.
    fn way() -> Option<Sender<Work>> {
        static WAY: OnceLock<Option<Mutex<Sender<Work>>>> = OnceLock::new();
        WAY.get_or_init(|| {
            let (way, work) = channel::<Work>();
            let (checked, verdict) = sync_channel::<bool>(1);
            std::thread::Builder::new()
                .name("goose-kernel".to_owned())
                .spawn(move || {
                    // SAFETY: `goose_init` is called once, on this thread, before any exported
                    // function, and every exported function is called on this thread only.
                    // It accepts no arguments (`argc` 0, `argv` null is what a host without
                    // arguments passes).
                    unsafe { goose_init(0, std::ptr::null_mut()) };
                    let right = CHECKS.iter().all(|(a, b, same)| {
                        same_on_this_thread(a.as_bytes(), b.as_bytes()) == i32::from(*same)
                    });
                    let _ = checked.send(right);
                    if !right {
                        return;
                    }
                    for job in work {
                        job();
                    }
                })
                .ok()?;
            verdict
                .recv()
                .is_ok_and(|right| right)
                .then(|| Mutex::new(way))
        })
        .as_ref()
        .and_then(|way| way.lock().ok().map(|way| way.clone()))
    }

    /// Whether the kernel started and passed its check.
    pub fn usable() -> bool {
        way().is_some()
    }

    /// Runs `job` on the kernel's thread and waits for what it returns.
    fn on_the_kernel<T: Send + 'static>(job: impl FnOnce() -> T + Send + 'static) -> Option<T> {
        let (reply, answer) = sync_channel(1);
        way()?
            .send(Box::new(move || {
                let _ = reply.send(job());
            }))
            .ok()?;
        answer.recv().ok()
    }

    /// The texts one after another, and where each one ends.
    fn joined<'a>(texts: impl Iterator<Item = &'a str>) -> Option<(Vec<u8>, Vec<i32>)> {
        let mut all = Vec::new();
        let mut ends = Vec::new();
        for text in texts {
            all.extend_from_slice(text.as_bytes());
            ends.push(i32::try_from(all.len()).ok()?);
        }
        Some((all, ends))
    }

    /// The grouping, asked of the kernel's thread.
    pub fn agreement(texts: &[&str]) -> Option<Vec<Option<usize>>> {
        let (all, mut ends) = joined(texts.iter().copied())?;
        let groups = on_the_kernel(move || {
            let mut groups = vec![0_i32; ends.len()];
            // SAFETY: the three views point at vectors that live until the call returns and
            // carry their own lengths; the kernel reads `all` and `ends` and writes
            // `groups.len()` integers. This runs on the kernel's thread.
            let count = unsafe {
                hecate_agreement(bytes(&all), integers(&mut ends), integers(&mut groups))
            };
            (count >= 0).then_some(groups)
        })??;
        Some(
            groups
                .into_iter()
                .map(|group| usize::try_from(group).ok())
                .collect(),
        )
    }

    /// The comparison, asked of the kernel's thread.
    pub fn same_answer(a: &str, b: &str) -> Option<bool> {
        let (a, b) = (a.as_bytes().to_vec(), b.as_bytes().to_vec());
        match on_the_kernel(move || same_on_this_thread(&a, &b))? {
            1 => Some(true),
            0 => Some(false),
            _ => None,
        }
    }

    /// The judgement of a round, asked of the kernel's thread.
    pub fn judge(voices: &[Voice<'_>], waiting: usize) -> Option<Judgement> {
        let (all, mut ends) = joined(voices.iter().map(|voice| voice.text))?;
        let mut families: Vec<i32> = voices.iter().map(|voice| voice.family).collect();
        let mut counts: Vec<i32> = voices.iter().map(|voice| i32::from(voice.counts)).collect();
        let waiting = i32::try_from(waiting).ok()?;
        let out = on_the_kernel(move || {
            let mut out = vec![0_i32; ends.len() + 3];
            // SAFETY: every view points at a vector that lives until the call returns and
            // carries its own length; the kernel reads the first four and writes
            // `out.len()` integers. This runs on the kernel's thread.
            let status = unsafe {
                hecate_judge(
                    bytes(&all),
                    integers(&mut ends),
                    integers(&mut families),
                    integers(&mut counts),
                    waiting,
                    integers(&mut out),
                )
            };
            (status == 0).then_some(out)
        })??;
        let (head, groups) = out.split_at_checked(3)?;
        Some(Judgement {
            groups: groups
                .iter()
                .map(|group| usize::try_from(*group).ok())
                .collect(),
            count: usize::try_from(head[0]).ok()?,
            settled: usize::try_from(head[1]).ok(),
            decided: head[2] == 1,
        })
    }

    /// Which answers say they do not know, asked of the kernel's thread.
    pub fn shrugs(texts: &[&str]) -> Option<Vec<bool>> {
        let (all, mut ends) = joined(texts.iter().copied())?;
        let out = on_the_kernel(move || {
            let mut out = vec![0_i32; ends.len()];
            // SAFETY: the three views point at vectors that live until the call returns and
            // carry their own lengths; the kernel writes `out.len()` integers. This runs on
            // the kernel's thread.
            let status =
                unsafe { hecate_shrugs(bytes(&all), integers(&mut ends), integers(&mut out)) };
            (status == 0).then_some(out)
        })??;
        Some(out.into_iter().map(|said| said == 1).collect())
    }

    /// Where each reply concludes, asked of the kernel's thread.
    pub fn conclusions(texts: &[&str]) -> Option<Vec<Conclusion>> {
        let (all, mut ends) = joined(texts.iter().copied())?;
        let out = on_the_kernel(move || {
            let mut out = vec![0_i32; ends.len() * 4];
            // SAFETY: the three views point at vectors that live until the call returns and
            // carry their own lengths; the kernel writes `out.len()` integers. This runs on
            // the kernel's thread.
            let status =
                unsafe { hecate_conclusions(bytes(&all), integers(&mut ends), integers(&mut out)) };
            (status == 0).then_some(out)
        })??;
        out.as_chunks::<4>()
            .0
            .iter()
            .zip(texts)
            .map(|(places, text)| {
                let place = |at: i32| usize::try_from(at).ok().filter(|at| *at <= text.len());
                let answer = place(places[0])?..place(places[1])?;
                let working = match places[2] {
                    -1 => None,
                    from => Some(place(from)?..place(places[3])?),
                };
                // A place the kernel gives is a place between two characters, or the answer
                // is not taken from it.
                let whole = |range: &std::ops::Range<usize>| {
                    range.start <= range.end
                        && text.is_char_boundary(range.start)
                        && text.is_char_boundary(range.end)
                };
                (whole(&answer) && working.as_ref().is_none_or(whole))
                    .then_some(Conclusion { answer, working })
            })
            .collect()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn where_the_kernel_is_built_it_groups_answers_and_declines_what_it_does_not_read() {
        // Off unless asked for: the tests of the kernel ask for it.
        turn(true);
        if !built_in() {
            assert_eq!(agreement(&["4", "5"]), None);
            assert_eq!(state(), State::NotBuilt);
            return;
        }
        assert_eq!(
            state(),
            State::Checked,
            "the kernel answers its known questions"
        );
        assert_eq!(
            agreement(&["2 + 2 = 4", "It is 4.", "", "5", "El resultado es 4,0"]),
            Some(vec![Some(0), Some(0), None, Some(1), Some(0)])
        );
        for (a, b, same) in CHECKS {
            assert_eq!(same_answer(a, b), Some(same), "{a:?} and {b:?}");
        }
        // A text in another script is not one the kernel reads: the caller decides.
        assert_eq!(same_answer("日本", "x"), None);
        assert_eq!(agreement(&["日本", "x"]), None);
        let (answered, declined) = counts();
        assert!(answered >= 1 && declined >= 1, "{answered} {declined}");
    }

    #[test]
    fn a_round_is_judged_in_one_call() {
        turn(true);
        if !built_in() {
            return;
        }
        let voice = |text, family, counts| Voice {
            text,
            family,
            counts,
        };
        // Two families say 4, one says 5: settled on the first group; with one voice still
        // to answer it could tie nothing, so the answer is decided.
        let judged = judge(
            &[
                voice("4", 0, true),
                voice("It is 4", 1, true),
                voice("5", 2, true),
            ],
            0,
        )
        .expect("read");
        assert_eq!(judged.groups, [Some(0), Some(0), Some(1)]);
        assert_eq!(
            (judged.count, judged.settled, judged.decided),
            (2, Some(0), false)
        );
        // Two cells of one family are one voice: nothing is settled.
        let judged = judge(
            &[
                voice("4", 0, true),
                voice("4", 0, true),
                voice("5", 2, true),
            ],
            0,
        )
        .expect("read");
        assert_eq!(judged.settled, None);
        // A cell that does not count yet does not settle it either.
        let judged = judge(
            &[
                voice("4", 0, true),
                voice("4", 1, false),
                voice("5", 2, true),
            ],
            0,
        )
        .expect("read");
        assert_eq!(judged.settled, None);
        // Three families against one, one voice waited for: it cannot catch up.
        let judged = judge(
            &[
                voice("4", 0, true),
                voice("4", 1, true),
                voice("4", 2, true),
                voice("5", 3, true),
            ],
            1,
        )
        .expect("read");
        assert!(judged.decided);
    }

    #[test]
    fn shrugs_and_conclusions_are_read_for_a_whole_round() {
        turn(true);
        if !built_in() {
            return;
        }
        assert_eq!(
            shrugs(&[
                "I don\u{2019}t have enough information to say.",
                "The pressure is 4 bar; the rest is unknown.",
                "Paris",
                "No lo s\u{e9}.",
            ]),
            Some(vec![true, false, false, true])
        );
        let reply = "First 2 + 2.\nThen nothing else.\n**Answer:** `4`";
        let found = conclusions(&[reply, "  4  "]).expect("read");
        assert_eq!(&reply[found[0].answer.clone()], "4");
        assert_eq!(
            found[0].working.clone().map(|range| &reply[range]),
            Some("First 2 + 2.\nThen nothing else.")
        );
        assert_eq!(found[1].answer, 2..3);
        assert_eq!(found[1].working, None);
    }
}
