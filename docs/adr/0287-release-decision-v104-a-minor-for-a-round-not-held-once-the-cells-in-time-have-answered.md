---
id: "0287"
title: Release decision of round 104 — a minor, 4.12.0, for a round not held for a late cell once the cells in time have answered
status: accepted
date: 2026-11-25
round: 104
rules: [R11, R211]
supersedes: null
superseded_by: null
---

# 0287 · Release decision of round 104 — 4.12.0

## The decision

The tree is released as **4.12.0**, a minor: the tissue changes again how long it holds a
round, measured through the binary before it was kept. The binary carried to the board the
day of the second machine is this one, and
[report §23.18](../benchmarks/tissue-through-the-binary.md) is amended a second time to say
so and to say what that day would undo.

## What the binary does at 4.12.0 that it did not at 4.11.0

| | how it is shown |
| --- | --- |
| A round is not held for a cell late five waits in a row once every cell in time has answered and one of them with something, whatever their families (it was: once two families had) | a test that drives the binary, and report §23.25 |
| A node counts the generations in a row its engine left unanswered; at two the engine is started again, and nothing is counted while it is being started | a unit test of the count; seen once on a real engine, §23.25 |

Beside the binary: `scripts/board-setup.sh` says when the board did not answer, and
`scripts/board-day.sh` refuses an arrangement when the board cannot be stopped. **Neither has
been run with a board.**

## How it was decided

[ADR 0286](0286-release-decision-v104-a-minor-for-a-round-not-held-for-a-late-cell.md) left
open a tissue whose only second family is a late cell. A first answer — ask a second cell in
time of the same family — was written with its predictions, amended before any run after an
outside reviewer asked that the second answer be shown to be needed, measured, and taken
out: the same tasks right with it and without (§23.23). What that measurement showed instead
was that the whole of the time went in waiting for the late cell, which changed no answer.

The rule kept is one constant. On a bank never asked (160 tasks, eight cells):

| run | right | seconds | of the mean of the two runs of 4.11.0 |
| --- | ---: | ---: | ---: |
| 4.11.0 | 104 | 1 838 | 1,011 |
| **the change** | 104 | **728** | **0,400** |
| 4.11.0 again | 104 | 1 798 | 0,989 |

Written before: at most 0,60 and no more than three tasks lost. No task was answered
differently in any run.

Two outside models, each alone and blind, were sent the change while it ran. Both said the
bank cannot show what the rule risks — a late cell that is good — and that is accepted: the
day of the board is written to be that control, and the constant goes back to two if the
tissue is below with this rule.

## What it does not do

- **The tissue of one family still answers with one answer in hand** (114 of 160 tasks). It
  does so sooner. What it lacks is a second family in time; that is the board.
- **The late cell is still asked in every round** and most of what it generates is thrown
  away. Whether being asked at that pace is what stopped its engine in two runs is not known.
- **The binary released is not byte for byte the one measured**: after the run, the count of
  unanswered generations was made to ignore an engine that is being started again. The run
  had shown it started twice.
- The count of unanswered generations is one for the process: overlapping questions can add
  up or clear each other, and two generations that both run past two minutes start a healthy
  engine again.
- One machine, one bank, one run of the change.
- **Nothing has run on ARM64 or on Linux**, and the two scripts for the board have not been
  run with one.
- Everything ADR 0286 lists as not done, but the second point, which this answers in part.
