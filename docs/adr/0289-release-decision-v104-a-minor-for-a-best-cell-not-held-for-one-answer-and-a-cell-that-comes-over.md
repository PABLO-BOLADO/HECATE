---
id: "0289"
title: Release decision of round 104 — a minor, 4.14.0, for a best cell not held for one answer and a cell that comes over to another
status: accepted
date: 2026-11-26
round: 104
rules: [R11, R211]
supersedes: null
superseded_by: null
---

# 0289 · Release decision of round 104 — 4.14.0

## The decision

The tree is released as **4.14.0**, a minor, one day after 4.13.0. It has to be: 4.13.0 held
the best cell of a tissue as adding nothing for one answer of the teaching, and the day of
the second machine would have run on it. The binary of that day is this one
([report §23.18](../benchmarks/tissue-through-the-binary.md), amended a fourth time).

## What the binary does at 4.14.0 that it did not at 4.13.0

| | how it is shown |
| --- | --- |
| A cell is held as adding nothing only when it is shown to: a test of what was seen, not a share of a handful of tasks | a unit test with the numbers of the laptop; report §23.33 and the runs after it, in which the best cell is asked |
| The reply says how each distinct answer ended, what each engine said of itself, and what each cell concluded when it looked again | tests that drive the binary; every run from §23.34 on is read with it |
| Who comes over to whom after a second look is kept, counted as evidence when two cells do not agree, and written to the node's file | a test that drives the binary, a unit test of the file; report §23.35 |
| Commas that part the thousands of a number are read as that, in Rust and in the kernel in Goose | the test that compares the two |
| On Unix a cell asked to stop stops what it started | built for ARM64; **not run** |

## How it was decided

The holder asked for the noise of the measurement before anything else, for blind audits by
two outside models, and said what the tissue has to do: be above its best cell.

- **The noise** (§23.31, §23.33). What made two runs of one binary differ by thirty tasks
  was the clock. With the wait longer than any cell takes, two runs are the same run: no
  task of 160 answered differently. Decisions are compared that way now.
- **The audits** (§23.32). Both said the tissue loses where its cells disagree, that nothing
  protects the best cell's answer, that "not below" had been read from tests that only
  failed to find a difference, and that the runs had no arm of the best cell alone. All
  four were true. What is written before a run is now a margin, and every run says what the
  best cell alone got right on the same tasks.
- **Where it loses** (§23.34), counted on what each cell answered: where two cells that
  disagree look again and agree the tissue is above its best cell; where they do not and one
  answer is taken it was right on 15 of 64 and its best cell on 26.
- **What was built for that, and what it did** (§23.35), on a bank never asked, the clock
  out, margins written first:

| | the tissue | its best cell alone | one of its two general cells |
| --- | ---: | ---: | ---: |
| before | 131 | 133 | 151 |
| **with it** | 132 | 133 | 151 |
| with it, the product's wait | 135 | 135 | 149 |

It does not lose and is not below its best cell by more than the margin. It gained one task
where three were asked of it: kept, and not called a gain.

## What it does not do

- **The tissue is not above its best cell.** Level, on one machine. The vision's points 3
  and 14 are contradicted as a result today, and 10 holds on the margin only.
- **Nothing tells which of two answers is right when two cells do not come to agree**: 33
  right of 106 such tasks over three banks, where the best cell was right on 48 and one of
  the two on 77. That is the open question, and no release of this week answers it.
- **What is released is not byte for byte what was measured**: the writing of who comes
  over to whom to the node's file came after the run.
- The teaching does not look like what is asked afterwards: the two general cells are a tie
  on it and 43 tasks apart on the banks. Records taken from it decide badly, and nothing
  here changes what the tissue is taught with.
- Not done from the audit, and said in §23.32: a second look that is not waited for is not
  cancelled on a remote cell and its tokens are not counted; `same_answer` takes two short
  answers that end in the same number for one whatever they count; TLS by default.
- **The late cell is still asked in every round** (ADR 0287); how long a round is held is
  not changed until the board has run §23.18.
- **Nothing has run on ARM64 or on Linux**, and the scripts for the board have not been run
  with one.
