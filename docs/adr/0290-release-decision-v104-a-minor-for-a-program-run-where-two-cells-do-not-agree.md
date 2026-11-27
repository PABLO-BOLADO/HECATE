---
id: "0290"
title: Release decision of round 104 — a minor, 4.15.0, for a program run where two cells do not agree
status: accepted
date: 2026-11-27
round: 104
rules: [R11, R211]
supersedes: null
superseded_by: null
---

# 0290 · Release decision of round 104 — 4.15.0

## The decision

The tree is released as **4.15.0**, a minor. It adds one thing a node can be told to do and
is not told by default: run a program a cell wrote where two cells do not agree, and take
the answer the program comes to ([report §23.40 to §23.42](../benchmarks/tissue-through-the-binary.md)).

## What the binary does at 4.15.0 that it did not at 4.14.0

| | how it is shown |
| --- | --- |
| `--tissue-compute <python>`: a cell writes a program for the question, the node runs it, what it prints picks between the answers given | tests that drive the binary; report §23.42 |
| Who writes is learnt from whose programs came to one of the answers; a second cell is asked when the first gave nothing that ran | a test that drives the binary; `/health` |
| The runner is a list of what a program may do; a program that computes nothing is refused | unit tests, with the programs two outside reviewers wrote to get out |
| The duels of a request that carries its answer are counted after the decision | a test that drives the binary |

## How it was decided

The holder said what the tissue has to do — be above its best cell, by using the best of
each — and asked for outside models as auditors and to look at what is published.

- Seven ways of telling which of two answers is right from the cells themselves had been
  tried and none did; the last, a second look that shows a cell its own answer, lost six
  tasks and was taken out (§23.39).
- Both outside models, each alone, named the same thing: do not ask a model which answer is
  right, ask for a program and run it. Tried outside the node on 157 tasks, it was the
  first thing that told (§23.40).
- **Built, measured, and it failed**: one task decided of 44 (§23.41). The node asked the
  cell with the best record of answers, which was not the cell of the trial, and with the
  words used that cell answered instead of writing. The words, who is asked and what counts
  as a program were changed, and what was predicted was written again before a new bank.
- **Measured again on a bank never asked** (§23.42):

| | the tissue | its best cell alone |
| --- | ---: | ---: |
| without the option | 115 | 127 |
| with it, the clock out | 131 | 127 |
| with it, the product's wait | 131 | 128 |

24 answers taken by a program, 23 right.

- Both outside models got out of the first runner; it was written again as a list of what
  is allowed. Asked again, one found a way to print a private object through `str.format`,
  mended; the other did not answer.

## What it does not do

- **It is off by default, and whether it is on is the holder's decision**, on the laptop
  and on the day of the board. The day is written without it (§23.18, amended).
- **It is not a sandbox.** A model's program runs with the node's rights; on Windows its
  memory is not limited; what a review left open is in §23.42.
- **"Above its best cell" is one bank**, four tasks of 160, of questions whose answer can be
  computed. A second bank never asked is owed. On questions that are not computations the
  tissue is level with its best cell and follows it (§23.38).
- **What is released is not byte for byte what was measured**: `format` was refused after
  the run.
- The count of whose programs come to something is not written to the node's file.
- Not done from the audits, as before: TLS by default; `same_answer` on short answers that
  end in the same number; a second look not cancelled on a remote cell.
- **Nothing has run on ARM64 or on Linux**, and the scripts for the board have not been run
  with one. The rlimits of the runner have therefore not run either.
