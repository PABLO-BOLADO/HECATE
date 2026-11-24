---
id: "0286"
title: Release decision of round 104 — a minor, 4.11.0, for a round that is not held for a cell late again and again
status: accepted
date: 2026-11-24
round: 104
rules: [R11, R211]
supersedes: null
superseded_by: null
---

# 0286 · Release decision of round 104 — 4.11.0

## The decision

The tree is released as **4.11.0**, a minor: the tissue changes how long it holds a round, and
that change was measured through the binary before it was kept. The binary carried to the
board the day of the second machine is this one, and
[report §23.18](../benchmarks/tissue-through-the-binary.md) is amended to say so.

## What the binary does at 4.11.0 that it did not at 4.10.1

| | how it is shown |
| --- | --- |
| A cell that had not answered when the wait ran out in five waits in a row is still asked, but once cells of two families have answered the round is not held for it. One round in twenty is held as before; the first time it is in time it is a cell like the others | two tests that drive the binary (the round is not held; it is still held when one family has answered), two of the ledger, and report §23.21 |
| `/health` counts those rounds: `tissue.composition.ledger.not_held_for_the_late` | the same tests |

Beside the binary: `scripts/board-setup.sh` and `scripts/board-day.sh`, which run the board's
half of the guide and the measurement of the day from the laptop over ssh. **Neither has been
run with a board.**

## How it was decided

[Report §23.17](../benchmarks/tissue-through-the-binary.md) found that the cell on the neural
processor never proposed and that the same tasks took 2 045 s with it and 1 457 s without it.
A first rule left such a cell out of the round. It and its pre-registration were put to two
outside models, each alone and blind, while the first run was going and before any result was
read; both said the same — being late is not having nothing to say, and two cells of one
family are not two voices — and both proposed the rule that is kept. The section was amended
then: a second form, a second run of the binary before, and which form is kept under which
result.

On a bank never asked (160 tasks, nine cells):

| run | right | seconds | of the mean of the two runs of 4.10.1 |
| --- | ---: | ---: | ---: |
| 4.10.1 | 125 | 1 828 | 1,015 |
| first form | 126 | 1 605 | 0,891 |
| **second form** | 124 | **1 349** | **0,749** |
| 4.10.1 again | 124 | 1 773 | 0,985 |

The first form failed what was written of it (at most 0,80; it was 0,878). The second held
what was written of it (at most 0,85; not below either run) and is kept. The first form is
not in the tree.

## What it does not do

- **The late cell still proposes nothing**, and its generation is still paid. What a cell that
  is always slower than the wait is for is not decided here.
- **A tissue whose only second family is the late cell is not helped**: the round is still
  held for it, and it answers with one answer in hand as §23.17 found. Open.
- One machine, one bank, one run of each form. Two runs of one binary differed by thirteen
  tasks answered differently; a loss of that size could not be seen.
- **Nothing has run on ARM64 or on Linux**, and the two scripts for the board have not been
  run with one. This machine has nothing that executes the ARM64 binary and the project runs
  no gates in the cloud.
- Everything [ADR 0285](0285-release-decision-v104-a-patch-for-the-guide-rehearsed-before-the-second-machine.md)
  lists as not done, but the second of the two faults it names, which this changes in part.
