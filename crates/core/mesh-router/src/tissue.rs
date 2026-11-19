//! The tissue: which cells answer a task, and how their answers become one.
//!
//! # What this module is for
//!
//! HECATE is an organism of cells, not a router with a pool behind it. Until this module the
//! difference lived in documents: a request went to **one** expert, or to `k` experts whose
//! answers were voted on or measured by length, and the roles a cell declares —`Specialist` of a
//! niche, `Multipotential`, `Reserve`— existed only in JSON files no line of the binary read.
//!
//! Three decisions make a set of cells a tissue, and this module is those three decisions as
//! pure functions, with no socket and no clock, so that each can be tested on its own:
//!
//! 1. **Who is asked** ([`recruit`]). By role, not by a fixed number. A specialist answers inside
//!    its niche and stays out of everything else; multipotential cells answer anything; reserve
//!    cells wait until the tissue is short of cells. There is no constant that says "at most two":
//!    every cell that has something to contribute is asked, and a cell *measured* to contribute
//!    little is the only one left out.
//! 2. **Whether they agree** ([`agreement`]). Agreement between different models is evidence, and
//!    it is free: when every cell says the same thing there is nothing to compose.
//! 3. **How disagreement is resolved** ([`synthesis_prompt`], [`choose`]). Not by counting heads.
//!    A vote discards every answer but one and lets a weak voter break a majority. The tissue
//!    hands **all** the proposals to its most competent cell for that task and asks it for the
//!    answer that keeps what is right in each: that is composing. When no cell can do that, it
//!    falls back to choosing by measured competence and declared confidence, and says so.
//!
//! # Why the number of cells is not capped
//!
//! An earlier measurement found the best score at two cells and it was written down as a ceiling.
//! It was a property of the rule, not of the tissue: under a majority vote each extra voter can
//! only break a majority the others had. Synthesis does not have that failure mode —a proposal
//! the synthesizer finds useless costs tokens, not correctness— so the width is a cost decision
//! the operator takes ([`RecruitPolicy::width`]), not a limit of the design.

use std::collections::BTreeMap;

/// The role a cell declares in the tissue.
#[derive(Debug, Clone, Default, PartialEq, Eq, PartialOrd, Ord)]
pub enum CellRole {
    /// Answers tasks of one niche, and only those.
    Specialist(String),
    /// Answers any task. The default: a cell that declares nothing is a generalist.
    #[default]
    Multipotential,
    /// Held back. Enters when the tissue has fewer active cells than it needs, or a cell fails.
    Reserve,
}

impl CellRole {
    /// Parses `specialist:<niche>`, `multipotential` or `reserve`.
    ///
    /// # Errors
    /// A sentence for the operator when the text is none of the three.
    pub fn parse(raw: &str) -> Result<Self, String> {
        let raw = raw.trim();
        let lower = raw.to_ascii_lowercase();
        if lower == "multipotential" {
            return Ok(Self::Multipotential);
        }
        if lower == "reserve" {
            return Ok(Self::Reserve);
        }
        if let Some(niche) = lower.strip_prefix("specialist:") {
            let niche = niche.trim();
            if niche.is_empty() {
                return Err("`specialist:` needs a niche, for example `specialist:code`".to_owned());
            }
            return Ok(Self::Specialist(niche.to_owned()));
        }
        Err(format!(
            "unknown role {raw:?}: use `specialist:<niche>`, `multipotential` or `reserve`"
        ))
    }

    /// The text [`Self::parse`] reads back. It is what travels between nodes.
    #[must_use]
    pub fn as_wire(&self) -> String {
        match self {
            Self::Specialist(niche) => format!("specialist:{niche}"),
            Self::Multipotential => "multipotential".to_owned(),
            Self::Reserve => "reserve".to_owned(),
        }
    }

    /// The niche, for a specialist.
    #[must_use]
    pub fn niche(&self) -> Option<&str> {
        match self {
            Self::Specialist(niche) => Some(niche),
            _ => None,
        }
    }
}

/// One cell as the tissue sees it when it decides who answers.
#[derive(Debug, Clone, PartialEq)]
pub struct Cell {
    /// The node that hosts the cell.
    pub node: String,
    /// The model it serves.
    pub model: String,
    /// The role it declares.
    pub role: CellRole,
    /// Whether it lives on the node that is deciding. Asking it costs no network.
    pub is_local: bool,
    /// Measured quality of its answers, in `[0, 1]`. `None` is "never measured", not zero.
    pub competence: Option<f32>,
}

/// How wide the tissue recruits.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct RecruitPolicy {
    /// At most this many cells propose. `None` asks every cell that qualifies.
    ///
    /// It is a budget, not a belief about where quality peaks: each proposer is one generation.
    pub width: Option<usize>,
    /// The tissue wants at least this many proposers before it leaves the reserve alone.
    pub min_cells: usize,
    /// A cell **measured** below this fraction of the best measured competence is not asked.
    ///
    /// It never excludes an unmeasured cell: not knowing is a reason to ask, or the cell would
    /// stay unmeasured forever.
    pub relative_floor: f32,
}

impl Default for RecruitPolicy {
    fn default() -> Self {
        Self {
            width: None,
            min_cells: 2,
            relative_floor: 0.5,
        }
    }
}

/// Why a cell was not asked.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Exclusion {
    /// A specialist, and the task is outside its niche.
    OutsideNiche,
    /// Measured well below the best cell for this task.
    BelowFloor,
    /// Qualified, and the width budget was already spent on better-placed cells.
    OverBudget,
}

impl Exclusion {
    /// A short label for the reply.
    #[must_use]
    pub const fn label(self) -> &'static str {
        match self {
            Self::OutsideNiche => "outside_niche",
            Self::BelowFloor => "below_floor",
            Self::OverBudget => "over_budget",
        }
    }
}

/// Who answers a task. Indices point into the slice of cells [`recruit`] was given.
#[derive(Debug, Clone, PartialEq, Eq, Default)]
pub struct Recruitment {
    /// The cells that are asked, best placed first.
    pub proposers: Vec<usize>,
    /// Reserve cells that were not needed, best placed first. They replace a proposer that fails.
    pub reserve: Vec<usize>,
    /// The cells left out, each with its reason.
    pub excluded: Vec<(usize, Exclusion)>,
}

/// Where a cell stands for a task: lower sorts first.
///
/// A specialist inside its niche goes before a generalist: it is what the role means. Among
/// equals, measured competence decides; an unmeasured cell is placed at the middle of the scale
/// —neither trusted nor distrusted—; and the local cell breaks the last tie because asking it
/// costs no network.
fn standing(cell: &Cell, niche: Option<&str>) -> (u8, i32, u8, String) {
    let in_niche = match (&cell.role, niche) {
        (CellRole::Specialist(own), Some(wanted)) if own == wanted => 0,
        _ => 1,
    };
    let competence = cell.competence.unwrap_or(0.5).clamp(0.0, 1.0);
    // Sorted descending by competence: negate, in thousandths, so the key stays `Ord`.
    #[allow(clippy::cast_possible_truncation)]
    let by_competence = -((competence * 1000.0).round() as i32);
    (
        in_niche,
        by_competence,
        u8::from(!cell.is_local),
        cell.node.clone(),
    )
}

/// Decides who answers a task of the given niche (`None` for a task nobody classified).
///
/// # The rules
///
/// * A **specialist** is asked when the task is in its niche. Outside it, it is excluded: a
///   specialist that answers everything is a generalist with a label.
/// * A **multipotential** cell is asked for any task.
/// * A **reserve** cell waits. It is called up only while the tissue has fewer than
///   [`RecruitPolicy::min_cells`] proposers.
/// * A cell *measured* below [`RecruitPolicy::relative_floor`] of the best measured competence is
///   left out, as long as that leaves at least one proposer.
/// * [`RecruitPolicy::width`], when set, keeps the best-placed cells and names the rest.
///
/// If no multipotential cell and no specialist of the niche exists, the specialists of other
/// niches are asked anyway: a tissue that has cells and answers nothing is worse than one that
/// answers out of its depth and says who answered.
#[must_use]
pub fn recruit(cells: &[Cell], niche: Option<&str>, policy: &RecruitPolicy) -> Recruitment {
    let mut active: Vec<usize> = Vec::new();
    let mut reserve: Vec<usize> = Vec::new();
    let mut outside: Vec<usize> = Vec::new();
    for (index, cell) in cells.iter().enumerate() {
        match &cell.role {
            CellRole::Reserve => reserve.push(index),
            CellRole::Multipotential => active.push(index),
            CellRole::Specialist(own) => {
                if niche == Some(own.as_str()) {
                    active.push(index);
                } else {
                    outside.push(index);
                }
            }
        }
    }
    let order = |indices: &mut Vec<usize>| {
        indices.sort_by_key(|index| standing(&cells[*index], niche));
    };
    order(&mut active);
    order(&mut reserve);
    order(&mut outside);

    let mut excluded: Vec<(usize, Exclusion)> = Vec::new();
    if active.is_empty() && reserve.is_empty() {
        // Nobody in the niche and no generalist: the out-of-niche specialists are all there is.
        active = std::mem::take(&mut outside);
    }
    excluded.extend(
        outside
            .iter()
            .map(|index| (*index, Exclusion::OutsideNiche)),
    );

    // The floor, relative to the best **measured** cell among the active ones.
    let best = active
        .iter()
        .filter_map(|index| cells[*index].competence)
        .fold(None, |best: Option<f32>, value| {
            Some(best.map_or(value, |current| current.max(value)))
        });
    if let Some(best) = best {
        let floor = best * policy.relative_floor;
        let (kept, dropped): (Vec<usize>, Vec<usize>) = active
            .iter()
            .partition(|index| cells[**index].competence.is_none_or(|value| value >= floor));
        if !kept.is_empty() {
            active = kept;
            excluded.extend(
                dropped
                    .into_iter()
                    .map(|index| (index, Exclusion::BelowFloor)),
            );
        }
    }

    // The reserve is called up only to reach the minimum.
    while active.len() < policy.min_cells && !reserve.is_empty() {
        active.push(reserve.remove(0));
    }

    if let Some(width) = policy.width {
        let width = width.max(1);
        if active.len() > width {
            let over = active.split_off(width);
            excluded.extend(over.into_iter().map(|index| (index, Exclusion::OverBudget)));
        }
    }

    Recruitment {
        proposers: active,
        reserve,
        excluded,
    }
}

/// One answer a cell proposed.
#[derive(Debug, Clone, PartialEq)]
pub struct Proposal {
    /// Index of the cell in the slice [`recruit`] was given.
    pub cell: usize,
    /// What it answered.
    pub text: String,
    /// The engine's own confidence in the answer, in `[0, 1]`, when it reports one.
    pub confidence: Option<f32>,
}

/// Reduces an answer to what has to coincide for two cells to be saying the same thing.
///
/// Case, surrounding punctuation and runs of whitespace are not disagreement. Anything else is:
/// this is deliberately strict, because calling two different answers "the same" would skip the
/// composition exactly where it is needed.
#[must_use]
pub fn normalize(text: &str) -> String {
    let lowered = text.to_lowercase();
    let collapsed: Vec<&str> = lowered.split_whitespace().collect();
    collapsed
        .join(" ")
        .trim_matches(|c: char| c.is_ascii_punctuation() || c.is_whitespace())
        .to_owned()
}

/// What the proposals say when put side by side.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Agreement {
    /// No proposal carries text.
    Empty,
    /// Every proposal says the same. Holds the position of the first one.
    Unanimous(usize),
    /// At least two different answers. Each group holds the positions of the proposals that
    /// coincide, in order of first appearance.
    Divided(Vec<Vec<usize>>),
}

/// Groups the proposals by what they say. Positions index into `proposals`.
#[must_use]
pub fn agreement(proposals: &[Proposal]) -> Agreement {
    let mut groups: Vec<(String, Vec<usize>)> = Vec::new();
    for (position, proposal) in proposals.iter().enumerate() {
        let key = normalize(&proposal.text);
        if key.is_empty() {
            continue;
        }
        match groups.iter_mut().find(|(other, _)| *other == key) {
            Some((_, members)) => members.push(position),
            None => groups.push((key, vec![position])),
        }
    }
    match groups.len() {
        0 => Agreement::Empty,
        1 => Agreement::Unanimous(groups[0].1[0]),
        _ => Agreement::Divided(groups.into_iter().map(|(_, members)| members).collect()),
    }
}

/// Chooses the cell that composes: the best placed for the niche among those that proposed.
///
/// It is one of the proposers on purpose. It has already read the task, and a cell that did not
/// qualify to propose does not qualify to judge the proposals either.
#[must_use]
pub fn synthesizer(cells: &[Cell], proposals: &[Proposal], niche: Option<&str>) -> Option<usize> {
    proposals
        .iter()
        .filter(|proposal| !normalize(&proposal.text).is_empty())
        .map(|proposal| proposal.cell)
        .min_by_key(|index| standing(&cells[*index], niche))
}

/// The task a synthesizer receives: the question and every distinct proposal, unattributed.
///
/// # Why the proposals carry no names
///
/// A model told which answer came from the "best" model copies it. The letters are assigned in
/// order of appearance and say nothing about who wrote what, so the synthesizer has to read the
/// content. Proposals that coincide are shown once, with how many cells gave them: independent
/// agreement is evidence the synthesizer is entitled to.
#[must_use]
pub fn synthesis_prompt(question: &str, proposals: &[Proposal], groups: &[Vec<usize>]) -> String {
    let mut prompt = String::from(
        "Several assistants answered the same question independently. Their answers are below. \
         Some may be wrong or incomplete. Write the single best final answer: keep what is \
         correct in each, fix what is wrong, and do not mention the candidates or that there \
         were several.\n\nQuestion:\n",
    );
    prompt.push_str(question.trim());
    prompt.push_str("\n\n");
    for (letter, members) in ('A'..='Z').zip(groups) {
        let Some(first) = members
            .first()
            .and_then(|position| proposals.get(*position))
        else {
            continue;
        };
        prompt.push_str("Candidate ");
        prompt.push(letter);
        if members.len() > 1 {
            prompt.push_str(" (given independently by ");
            prompt.push_str(&members.len().to_string());
            prompt.push_str(" assistants)");
        }
        prompt.push_str(":\n");
        prompt.push_str(first.text.trim());
        prompt.push_str("\n\n");
    }
    prompt.push_str("Final answer:");
    prompt
}

/// Chooses one proposal without composing: the fallback when no cell can synthesize.
///
/// Each group of coinciding proposals weighs the sum, over its members, of the cell's measured
/// competence times the confidence the engine reported. An unmeasured cell and an answer without
/// confidence both count one half: unknown, not zero. The heaviest group wins and its
/// best-placed member is returned; a tie goes to the group that appeared first.
///
/// This is a weighted vote and has a vote's weakness. It is here so that the tissue always
/// answers, and the reply says which of the two paths produced the answer.
#[must_use]
pub fn choose(cells: &[Cell], proposals: &[Proposal], groups: &[Vec<usize>]) -> Option<usize> {
    let weight = |position: &usize| -> f32 {
        proposals.get(*position).map_or(0.0, |proposal| {
            let competence = cells
                .get(proposal.cell)
                .and_then(|cell| cell.competence)
                .unwrap_or(0.5);
            competence.clamp(0.0, 1.0) * proposal.confidence.unwrap_or(0.5).clamp(0.0, 1.0)
        })
    };
    let mut best: Option<(&Vec<usize>, f32)> = None;
    for group in groups {
        let total: f32 = group.iter().map(weight).sum();
        if best.is_none_or(|(_, current)| total > current) {
            best = Some((group, total));
        }
    }
    let (group, _) = best?;
    group
        .iter()
        .copied()
        .max_by(|a, b| weight(a).total_cmp(&weight(b)).then_with(|| b.cmp(a)))
}

/// Counts cells by role, for `/health`.
#[must_use]
pub fn census(cells: &[Cell]) -> BTreeMap<String, usize> {
    let mut count = BTreeMap::new();
    for cell in cells {
        let key = match &cell.role {
            CellRole::Specialist(_) => "specialist",
            CellRole::Multipotential => "multipotential",
            CellRole::Reserve => "reserve",
        };
        *count.entry(key.to_owned()).or_insert(0) += 1;
    }
    count
}

#[cfg(test)]
mod tests {
    #![allow(clippy::unwrap_used, clippy::expect_used)]

    use super::*;

    fn cell(node: &str, role: CellRole, competence: Option<f32>) -> Cell {
        Cell {
            node: node.to_owned(),
            model: format!("model-{node}"),
            role,
            is_local: node == "local",
            competence,
        }
    }

    fn specialist(node: &str, niche: &str) -> Cell {
        cell(node, CellRole::Specialist(niche.to_owned()), None)
    }

    fn proposal(cell: usize, text: &str) -> Proposal {
        Proposal {
            cell,
            text: text.to_owned(),
            confidence: None,
        }
    }

    #[test]
    fn a_role_survives_the_wire() {
        for role in [
            CellRole::Specialist("code".to_owned()),
            CellRole::Multipotential,
            CellRole::Reserve,
        ] {
            assert_eq!(CellRole::parse(&role.as_wire()), Ok(role));
        }
        assert_eq!(
            CellRole::parse(" Specialist:Math "),
            Ok(CellRole::Specialist("math".to_owned()))
        );
        assert!(CellRole::parse("specialist:").is_err());
        assert!(CellRole::parse("router").is_err());
        assert_eq!(CellRole::default(), CellRole::Multipotential);
    }

    #[test]
    fn a_specialist_answers_inside_its_niche_and_stays_out_of_the_rest() {
        let cells = [
            cell("local", CellRole::Multipotential, None),
            specialist("coder", "code"),
            specialist("poet", "creative"),
        ];
        let code = recruit(&cells, Some("code"), &RecruitPolicy::default());
        assert_eq!(
            code.proposers,
            vec![1, 0],
            "the specialist of the niche goes first"
        );
        assert_eq!(code.excluded, vec![(2, Exclusion::OutsideNiche)]);

        let unclassified = recruit(&cells, None, &RecruitPolicy::default());
        assert_eq!(unclassified.proposers, vec![0], "only the generalist");
        assert_eq!(unclassified.excluded.len(), 2);
    }

    #[test]
    fn every_cell_that_qualifies_is_asked_and_nothing_caps_the_number() {
        let cells: Vec<Cell> = (0..9)
            .map(|index| cell(&format!("n{index}"), CellRole::Multipotential, None))
            .collect();
        let all = recruit(&cells, None, &RecruitPolicy::default());
        assert_eq!(all.proposers.len(), 9, "nine cells, nine proposers");
        assert_eq!(all.excluded, vec![]);

        let budget = RecruitPolicy {
            width: Some(4),
            ..RecruitPolicy::default()
        };
        let four = recruit(&cells, None, &budget);
        assert_eq!(four.proposers.len(), 4);
        assert_eq!(four.excluded.len(), 5);
        assert!(
            four.excluded
                .iter()
                .all(|(_, why)| *why == Exclusion::OverBudget)
        );
    }

    #[test]
    fn the_reserve_waits_until_the_tissue_is_short_of_cells() {
        let cells = [
            cell("local", CellRole::Multipotential, None),
            cell("b", CellRole::Multipotential, None),
            cell("spare", CellRole::Reserve, None),
        ];
        let enough = recruit(&cells, None, &RecruitPolicy::default());
        assert_eq!(enough.proposers, vec![0, 1]);
        assert_eq!(
            enough.reserve,
            vec![2],
            "held, and named, to replace a failure"
        );

        let short = recruit(&cells[1..], None, &RecruitPolicy::default());
        assert_eq!(
            short.proposers,
            vec![0, 1],
            "one active cell: the reserve is called up"
        );
        assert_eq!(short.reserve, Vec::<usize>::new());
    }

    #[test]
    fn a_cell_measured_far_below_the_best_is_left_out_and_an_unmeasured_one_is_not() {
        let cells = [
            cell("strong", CellRole::Multipotential, Some(0.8)),
            cell("weak", CellRole::Multipotential, Some(0.3)),
            cell("new", CellRole::Multipotential, None),
            cell("fair", CellRole::Multipotential, Some(0.5)),
        ];
        let recruited = recruit(&cells, None, &RecruitPolicy::default());
        assert_eq!(
            recruited.proposers,
            vec![0, 3, 2],
            "by competence; unmeasured in the middle"
        );
        assert_eq!(recruited.excluded, vec![(1, Exclusion::BelowFloor)]);
    }

    #[test]
    fn with_only_out_of_niche_specialists_the_tissue_still_answers() {
        let cells = [specialist("coder", "code"), specialist("poet", "creative")];
        let recruited = recruit(&cells, Some("math"), &RecruitPolicy::default());
        assert_eq!(recruited.proposers.len(), 2);
        assert_eq!(recruited.excluded, vec![]);
    }

    #[test]
    fn agreement_ignores_case_and_punctuation_and_nothing_else() {
        let same = [
            proposal(0, " The answer is 4. "),
            proposal(1, "the answer   is 4"),
        ];
        assert_eq!(agreement(&same), Agreement::Unanimous(0));

        let different = [
            proposal(0, "4"),
            proposal(1, "5"),
            proposal(2, "4."),
            proposal(3, "   "),
        ];
        assert_eq!(
            agreement(&different),
            Agreement::Divided(vec![vec![0, 2], vec![1]])
        );
        assert_eq!(agreement(&[proposal(0, " . ")]), Agreement::Empty);
    }

    #[test]
    fn the_synthesizer_is_the_best_placed_proposer_and_never_a_silent_one() {
        let cells = [
            cell("local", CellRole::Multipotential, Some(0.6)),
            specialist("coder", "code"),
            cell("strong", CellRole::Multipotential, Some(0.9)),
        ];
        let proposals = [proposal(0, "a"), proposal(1, "b"), proposal(2, "c")];
        assert_eq!(synthesizer(&cells, &proposals, Some("code")), Some(1));
        assert_eq!(synthesizer(&cells, &proposals, None), Some(2));
        let silent = [proposal(0, "a"), proposal(2, "  ")];
        assert_eq!(synthesizer(&cells, &silent, None), Some(0));
        assert_eq!(synthesizer(&cells, &[], None), None);
    }

    #[test]
    fn the_synthesis_task_shows_each_distinct_answer_once_and_names_nobody() {
        let proposals = [proposal(0, "4"), proposal(1, "5"), proposal(2, "4")];
        let Agreement::Divided(groups) = agreement(&proposals) else {
            panic!("two different answers");
        };
        let prompt = synthesis_prompt("  2+2?  ", &proposals, &groups);
        assert!(prompt.contains("Question:\n2+2?\n"), "{prompt}");
        assert!(prompt.contains("Candidate A (given independently by 2 assistants):\n4\n"));
        assert!(prompt.contains("Candidate B:\n5\n"), "{prompt}");
        assert!(!prompt.contains("Candidate C"), "{prompt}");
        assert!(!prompt.contains("model-"), "no cell is named: {prompt}");
        assert!(prompt.ends_with("Final answer:"));
    }

    #[test]
    fn choosing_weighs_competence_and_confidence_not_heads() {
        let cells = [
            cell("strong", CellRole::Multipotential, Some(0.9)),
            cell("weak1", CellRole::Multipotential, Some(0.2)),
            cell("weak2", CellRole::Multipotential, Some(0.2)),
        ];
        let proposals = [
            Proposal {
                cell: 0,
                text: "right".to_owned(),
                confidence: Some(0.9),
            },
            Proposal {
                cell: 1,
                text: "wrong".to_owned(),
                confidence: Some(0.9),
            },
            Proposal {
                cell: 2,
                text: "wrong".to_owned(),
                confidence: Some(0.9),
            },
        ];
        let Agreement::Divided(groups) = agreement(&proposals) else {
            panic!("two different answers");
        };
        assert_eq!(
            choose(&cells, &proposals, &groups),
            Some(0),
            "two weak cells do not outvote a strong one: 0.81 against 0.36"
        );
        assert_eq!(choose(&cells, &proposals, &[]), None);
    }

    #[test]
    fn the_census_counts_by_role() {
        let cells = [
            cell("a", CellRole::Multipotential, None),
            specialist("b", "code"),
            specialist("c", "math"),
            cell("d", CellRole::Reserve, None),
        ];
        let count = census(&cells);
        assert_eq!(count["specialist"], 2);
        assert_eq!(count["multipotential"], 1);
        assert_eq!(count["reserve"], 1);
    }
}
