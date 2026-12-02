//! The kernel written in Goose against the rules written in Rust, on the machine this runs on.
//!
//! # Why it exists
//!
//! The kernel is the rules of the tissue in another language, and a rule written twice
//! drifts. It is also C written by a compiler for targets this project had not run it on. So
//! the comparison is not only a test of the development machine: it is a function of the
//! library, and `hecate-node goose` runs it wherever the binary is — on a board that has just
//! joined, before its kernel is turned on.
//!
//! Rounds of answers are generated from a seed out of the pieces that make the rules branch:
//! numbers with points and commas, signs, accents, code, one word inside a sentence, times,
//! dashes, the marker of a conclusion, long workings, the ways of saying "I do not know", the
//! punctuation of typography. Each round is judged, searched for shrugs and split into
//! conclusions by the kernel and by the rules in Rust, and every difference is kept.

use std::time::{Duration, Instant};

use crate::tissue::{
    Cell, CellRole, Proposal, judge_by_the_kernel, judge_by_this_rule, says_it_does_not_know,
    split_conclusion,
};

/// A generator with a seed: the rounds are the same in every run.
struct Seeded(u64);

impl Seeded {
    fn next(&mut self) -> u64 {
        self.0 ^= self.0 >> 12;
        self.0 ^= self.0 << 25;
        self.0 ^= self.0 >> 27;
        self.0.wrapping_mul(0x2545_F491_4F6C_DD1D)
    }

    fn below(&mut self, top: usize) -> usize {
        usize::try_from(self.next() % top as u64).unwrap_or(0)
    }
}

/// What the answers are made of.
const PIECES: [&str; 78] = [
    "4",
    "4.0",
    "4,0",
    "1,000",
    "1000",
    "It is 1,234,567.50 in all",
    "1234567.5",
    "1,0000",
    "-12,000",
    "04",
    "-4",
    "5",
    "1,50",
    "1.5",
    "-2.50",
    "0",
    "-0",
    "0.0",
    "07:05",
    "7:05",
    "The",
    "answer",
    "is",
    "es",
    "el",
    "resultado",
    "Paris",
    "Par\u{ed}s",
    "S\u{f3}crates",
    "socrates",
    "MORTAL",
    "mortal.",
    "It",
    "follows",
    "that",
    "x-",
    "-x",
    "--",
    "a-b",
    "(",
    "{",
    "```",
    "`",
    "\u{bf}Cu\u{e1}ntos?",
    "\u{d1}u",
    "\u{c9}",
    "...",
    ",",
    ":",
    "apples",
    "Answer:",
    "answer:",
    "**Answer:**",
    "ANSWER:",
    "*",
    "#",
    "I don't know",
    "I don\u{2019}t know",
    "Unknown",
    "it is not specified",
    "No lo s\u{e9}",
    "NO TENGO INFORMACI\u{d3}N",
    "cannot be determined",
    "\u{2014}",
    "\u{2026}",
    "\u{d7}",
    "\u{f7}",
    "\u{ab}s\u{ed}\u{bb}",
    "\u{201c}yes\u{201d}",
    "\u{a0}",
    "\u{b0}",
    "\u{a1}Hola!",
    "one two three four five six seven eight nine ten eleven twelve thirteen",
    "first this and then that and then the other and so on until the end of it",
    "\u{65e5}\u{672c}",
    "\u{e7}a",
    "\t",
    "\u{2003}",
];

fn an_answer(seeded: &mut Seeded) -> String {
    let words = seeded.below(14);
    let mut text = String::new();
    if seeded.below(8) == 0 {
        text.push_str("  ");
    }
    for index in 0..words {
        if index > 0 {
            text.push(match seeded.below(9) {
                0 => '\n',
                1 => '\t',
                _ => ' ',
            });
        }
        text.push_str(PIECES[seeded.below(PIECES.len())]);
    }
    if seeded.below(8) == 0 {
        text.push_str(" \n");
    }
    text
}

/// The models the generated cells run: four families, two of them with two models.
const MODELS: [&str; 6] = [
    "qwen2.5-3b",
    "qwen2.5-coder-1.5b",
    "llama-3.2-3b",
    "llama-3.2-1b",
    "phi-3.5-mini",
    "granite-3.0-3b",
];

/// What the comparison found.
#[derive(Debug, Clone, Default)]
pub struct Conformance {
    /// Rounds generated.
    pub rounds: u32,
    /// Readings the kernel made that were compared with the rule in Rust.
    pub compared: u32,
    /// Readings the kernel declined: a text it does not read. The rule in Rust decides those.
    pub declined: u32,
    /// The differences, each said in a line. Empty: the two agree.
    pub different: Vec<String>,
    /// What the readings that were compared took by the rules in Rust.
    pub by_rust: Duration,
    /// What the same readings took through the kernel, its thread included.
    pub by_kernel: Duration,
}

/// How many differences are kept: after these the comparison only counts.
const DIFFERENCES_KEPT: usize = 20;

/// Compares the kernel with the rules written in Rust on `rounds` generated rounds.
///
/// It uses the kernel as this process has it: built in or not, on or off
/// (`hecate_goose::state`). Where the kernel is not used nothing is compared, and the result
/// says so with `compared` at zero.
#[must_use]
pub fn run(rounds: u32) -> Conformance {
    let mut found = Conformance {
        rounds,
        ..Conformance::default()
    };
    let mut seeded = Seeded(0x4845_4341_5445_0003);
    let differs = |found: &mut Conformance, what: String| {
        if found.different.len() < DIFFERENCES_KEPT {
            found.different.push(what);
        }
    };
    for _ in 0..rounds {
        let texts: Vec<String> = (0..=seeded.below(6))
            .map(|_| an_answer(&mut seeded))
            .collect();
        let cells: Vec<Cell> = MODELS
            .iter()
            .enumerate()
            .map(|(index, model)| Cell {
                node: format!("cell-{index}"),
                model: (*model).to_owned(),
                role: CellRole::Multipotential,
                is_local: false,
                competence: (seeded.below(3) > 0).then_some(0.5),
                checked_answers: 0,
                unable: None,
                proven: false,
                // The letters the name starts with: how this test says which cells are one voice.
                voice: model
                    .chars()
                    .take_while(char::is_ascii_alphabetic)
                    .collect(),
                shadowed: false,
                on_probation: false,
                beyond: false,
                voiceless: false,
                able_voice: false,
                checked_in_niche: false,
            })
            .collect();
        let proposals: Vec<Proposal> = texts
            .iter()
            .map(|text| Proposal {
                cell: seeded.below(MODELS.len() + 1),
                text: text.clone(),
                confidence: None,
                working: None,
            })
            .collect();
        let waiting = seeded.below(4);
        let views: Vec<&str> = texts.iter().map(String::as_str).collect();

        // The judgement of the round.
        let started = Instant::now();
        let by_kernel = judge_by_the_kernel(&cells, &proposals, waiting);
        let kernel_took = started.elapsed();
        if let Some(by_kernel) = by_kernel {
            let started = Instant::now();
            let by_rust = judge_by_this_rule(&cells, &proposals, waiting);
            found.by_rust += started.elapsed();
            found.by_kernel += kernel_took;
            found.compared += 1;
            if by_kernel != by_rust {
                differs(
                    &mut found,
                    format!(
                        "judge: {texts:?} waiting {waiting}: kernel {by_kernel:?}, rust {by_rust:?}"
                    ),
                );
            }
        } else {
            found.declined += 1;
        }

        // Who says it does not know.
        let started = Instant::now();
        let by_kernel = hecate_goose::shrugs(&views);
        let kernel_took = started.elapsed();
        if let Some(by_kernel) = by_kernel {
            let started = Instant::now();
            let by_rust: Vec<bool> = views
                .iter()
                .map(|text| says_it_does_not_know(text))
                .collect();
            found.by_rust += started.elapsed();
            found.by_kernel += kernel_took;
            found.compared += 1;
            if by_kernel != by_rust {
                differs(
                    &mut found,
                    format!("shrugs: {texts:?}: kernel {by_kernel:?}, rust {by_rust:?}"),
                );
            }
        } else {
            found.declined += 1;
        }

        // Where each reply concludes.
        let started = Instant::now();
        let by_kernel = hecate_goose::conclusions(&views);
        let kernel_took = started.elapsed();
        if let Some(by_kernel) = by_kernel {
            let started = Instant::now();
            let by_rust: Vec<(String, Option<String>)> =
                views.iter().map(|text| split_conclusion(text)).collect();
            found.by_rust += started.elapsed();
            found.by_kernel += kernel_took;
            found.compared += 1;
            let by_kernel: Vec<(String, Option<String>)> = views
                .iter()
                .zip(by_kernel)
                .map(|(text, places)| {
                    (
                        text.get(places.answer).unwrap_or("?").to_owned(),
                        places
                            .working
                            .map(|range| text.get(range).unwrap_or("?").to_owned()),
                    )
                })
                .collect();
            if by_kernel != by_rust {
                differs(
                    &mut found,
                    format!("conclusions: {texts:?}: kernel {by_kernel:?}, rust {by_rust:?}"),
                );
            }
        } else {
            found.declined += 1;
        }
    }
    found
}
