---
id: "0288"
title: Release decision of round 104 — a minor, 4.13.0, for a voice that is what a cell was seen to do
status: accepted
date: 2026-11-25
round: 104
rules: [R11, R211]
supersedes: null
superseded_by: null
---

# 0288 · Release decision of round 104 — 4.13.0

## The decision

The tree is released as **4.13.0**, a minor: the tissue no longer reads the name of a model
to decide who is asked and whose agreement counts. The holder asked for it ("the tissue has
to be agnostic") and asked that it be done before the second machine. The binary carried to
the board that day is this one, and
[report §23.18](../benchmarks/tissue-through-the-binary.md) is amended a third time to say
so.

## What the binary does at 4.13.0 that it did not at 4.12.0

| | how it is shown |
| --- | --- |
| A voice is the model a cell serves, joined to another only when the two were seen to make the same mistakes; no name is read | unit tests, one of them renaming every model and finding every decision unchanged; a test that drives the binary; report §23.28 |
| A cell seen to add nothing to a better one is held, not left out | the same, and §23.28 |
| A cell held so is not called to settle what the cells that proposed disagree on | a test that drives the binary; §23.30 |
| A specialist checked and found poor is not left alone with its niche | a unit test |
| A round is not ended early on two cells that both wrote they do not know | a test |
| An engine whose slots can be read is started again only for a slot that stops | a test of the watch |
| What the tissue learnt is written by one writer at a time | by construction; not tested under load |

Beside the binary: `scripts/board-setup.sh` compares the model on the board by its digest.
**Not run with a board.**

## How it was decided

Two measurements through the binary, each on a bank never asked, each with what would decide
written first and the binary before it run twice (§23.26 to §23.30).

| bank 18, nine cells | right | seconds | generations a task |
| --- | ---: | ---: | ---: |
| 4.12.0 | 122 | 1 454 | 4,08 |
| **the voice by what was seen** | 130 | 2 215 | 3,56 |
| 4.12.0 again | 128 | 1 403 | 3,77 |

Not below either run and not asking more: kept. The seconds had not been predicted and were
half as long again, all of them on the tasks where the cells held as adding nothing were
called to settle a disagreement. One line stops that, measured in turn:

| bank 19, nine cells | right | seconds | generations a task |
| --- | ---: | ---: | ---: |
| the binary above | 129 | 2 742 | 3,62 |
| **held cells not called to settle** | 125 | **1 402** | **3,06** |
| the binary above again | 121 | 1 738 | 3,99 |

Predicted: at most 0,80 of the mean of the seconds (0,626) and not below either run (15
against 19, p = 0,61; 9 against 5, p = 0,42). Kept.

Before either, the holder asked for a deep audit by two outside models, each alone and blind
(§23.27). Where both said the same and it was true, it was done here or is said not to be,
with why. What is released is built from the sources that were measured, with the number of
the version changed and nothing else.

## What it does not do

- **The tissue is not above its best cell.** Neither measurement shows the tissue answering
  better for any of this. The vision's points 3 and 14 stand where they stood.
- **That calling the held cells bought nothing is not established.** Two runs of one binary
  differed by 30 tasks and a thousand seconds on bank 19, and why is not known; one run of
  each binary cannot tell them apart by less than about ten tasks.
- **A tissue taught nothing asks every general cell of a different model.**
- The numbers that hold a cell (eight tasks, one in eight; the same mistake in half) were
  written before the runs and have been tried on one machine's teaching. No pair of models
  has yet been seen to make the same mistakes, so that rule has acted only in tests.
- **The late cell is still asked in every round** (ADR 0287). How long a round is held is
  not changed again until the board has run §23.18.
- Not done from the audit, and said in §23.27: TLS by default and plain connections kept
  open between nodes; `same_answer` on answers with units; the process tree of `up --cells`
  on Linux.
- **Nothing has run on ARM64 or on Linux**, and the scripts for the board have not been run
  with one.
