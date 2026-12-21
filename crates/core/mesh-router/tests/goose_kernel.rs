//! The kernel written in Goose against the rule written in Rust.
//!
//! The kernel is the same rule in another language, and a rule written twice drifts. Here the
//! two group thousands of generated sets of answers, built from the pieces that make the rule
//! branch: numbers with points and commas, signs, accents, code, one word inside a sentence,
//! times, dashes. Where the kernel is not built into the binary the test says so and passes.

#![allow(clippy::unwrap_used, clippy::expect_used)]

use mesh_router::tissue::{Proposal, agreement, agreement_by_this_rule, same_answer};

/// A generator with a seed: the sets of answers are the same in every run.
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

const PIECES: [&str; 50] = [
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
    "París",
    "Sócrates",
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
    "¿Cuántos?",
    "Ñu",
    "É",
    "...",
    ",",
    ":",
    "apples",
];

fn an_answer(seeded: &mut Seeded) -> String {
    let words = seeded.below(12);
    let mut text = String::new();
    for index in 0..words {
        if index > 0 {
            text.push(if seeded.below(9) == 0 { '\n' } else { ' ' });
        }
        text.push_str(PIECES[seeded.below(PIECES.len())]);
    }
    text
}

fn proposals(texts: &[String]) -> Vec<Proposal> {
    texts
        .iter()
        .enumerate()
        .map(|(cell, text)| Proposal {
            cell,
            text: text.clone(),
            confidence: None,
            working: None,
        })
        .collect()
}

#[test]
fn the_goose_kernel_groups_answers_as_the_rule_in_rust_does() {
    hecate_goose::turn(true);
    if !hecate_goose::built_in() {
        println!("the Goose kernel is not built into this binary: nothing to compare");
        return;
    }
    let mut seeded = Seeded(0x4845_4341_5445_0002);
    let mut compared = 0_u32;
    for _ in 0..4_000 {
        let texts: Vec<String> = (0..=seeded.below(6))
            .map(|_| an_answer(&mut seeded))
            .collect();
        let set = proposals(&texts);
        assert_eq!(
            agreement(&set),
            agreement_by_this_rule(&set),
            "THE TWO RULES DIFFER on {texts:?}"
        );
        for pair in texts.windows(2) {
            // A pair with a character the kernel does not read (`¿`) is declined, and the
            // rule in Rust decides it: there is nothing to compare.
            let Some(by_kernel) = hecate_goose::same_answer(&pair[0], &pair[1]) else {
                continue;
            };
            assert_eq!(
                by_kernel,
                same_answer(&pair[0], &pair[1]),
                "THE TWO RULES DIFFER on {:?} and {:?}",
                pair[0],
                pair[1]
            );
            compared += 1;
        }
    }
    let (answered, declined) = hecate_goose::counts();
    println!(
        "{compared} pairs compared; the kernel answered {answered} groupings, declined {declined}"
    );
    assert!(
        answered >= 2_000 && compared >= 4_000,
        "the kernel answered {answered} groupings and {compared} pairs: too few to say the two          rules agree"
    );
    // A text the kernel does not read is decided by the rule in Rust, and the answer is the
    // same as it always was.
    let other = proposals(&["日本".to_owned(), "日本".to_owned(), "x".to_owned()]);
    assert_eq!(agreement(&other), agreement_by_this_rule(&other));
}

/// What each takes. A measurement, so it is not part of the suite:
/// `cargo test -p mesh_router --release --test goose_kernel -- --ignored --nocapture`.
#[test]
#[ignore = "a timing, run by hand"]
fn what_the_kernel_and_the_rule_in_rust_take() {
    hecate_goose::turn(true);
    let mut seeded = Seeded(7);
    let sets: Vec<Vec<Proposal>> = (0..2_000)
        .map(|_| {
            let texts: Vec<String> = (0..6).map(|_| an_answer(&mut seeded)).collect();
            proposals(&texts)
        })
        .collect();
    let rounds = 20;
    let started = std::time::Instant::now();
    let mut in_rust_divided = 0_usize;
    for _ in 0..rounds {
        for set in &sets {
            in_rust_divided += usize::from(matches!(
                agreement_by_this_rule(set),
                mesh_router::tissue::Agreement::Divided(_)
            ));
        }
    }
    let in_rust = started.elapsed();
    let started = std::time::Instant::now();
    let mut through_kernel_divided = 0_usize;
    for _ in 0..rounds {
        for set in &sets {
            through_kernel_divided += usize::from(matches!(
                agreement(set),
                mesh_router::tissue::Agreement::Divided(_)
            ));
        }
    }
    let through_the_kernel = started.elapsed();
    assert_eq!(
        in_rust_divided, through_kernel_divided,
        "la regla en Rust separo {in_rust_divided} conjuntos y el kernel {through_kernel_divided}"
    );
    assert!(
        through_kernel_divided > 0,
        "ningun conjunto salio dividido en {rounds} rondas de {} conjuntos",
        sets.len()
    );
    let calls = (rounds * sets.len()) as u128;
    println!(
        "grouping six answers: the rule in Rust {} ns, through the Goose kernel (its thread \
         included) {} ns; built in: {}; {through_kernel_divided} divided",
        in_rust.as_nanos() / calls,
        through_the_kernel.as_nanos() / calls,
        hecate_goose::built_in()
    );
}

#[test]
fn the_kernel_judges_rounds_finds_shrugs_and_splits_conclusions_as_the_rules_in_rust_do() {
    hecate_goose::turn(true);
    if hecate_goose::state() != hecate_goose::State::Checked {
        println!(
            "the Goose kernel is {} here: nothing to compare",
            hecate_goose::state().as_str()
        );
        return;
    }
    let found = mesh_router::goose_conformance::run(4_000);
    assert!(
        found.different.is_empty(),
        "THE KERNEL AND THE RULES IN RUST DIFFER:\n{}",
        found.different.join("\n")
    );
    println!(
        "{} readings compared, {} declined; {} ns a reading in Rust, {} ns through the kernel",
        found.compared,
        found.declined,
        found.by_rust.as_nanos() / u128::from(found.compared.max(1)),
        found.by_kernel.as_nanos() / u128::from(found.compared.max(1)),
    );
    assert!(
        found.compared >= 3_000,
        "the kernel read {} of {} readings: too few to say the two agree",
        found.compared,
        found.rounds * 3
    );
}
