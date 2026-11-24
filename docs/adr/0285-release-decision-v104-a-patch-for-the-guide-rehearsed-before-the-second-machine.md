---
id: "0285"
title: Release decision of round 104 — a patch, 4.10.1, for the guide of the second machine rehearsed on one
status: accepted
date: 2026-11-24
round: 104
rules: [R11, R211]
supersedes: null
superseded_by: null
---

# 0285 · Release decision of round 104 — 4.10.1

## The decision

The tree is released as **4.10.1**, a patch: two corrections found by following the guide for
the second machine on one machine, and what will be measured on the day written before the
machine is there. The binary carried to the board has to be this one.

## What the binary does at 4.10.1 that it did not at 4.10.0

| | how it is shown |
| --- | --- |
| `hecate-node --version` prints the version and what the binary was built for. The guide had it as the first thing to see on the board, and the binary answered "unknown subcommand" | a test that runs the binary |

Beside the binary: `scripts/measure-coverage.py` carries the token of the tissue (`--token`,
`HECATE_TOKEN`). Without it every request of a run on two machines started with a token
would have come back 401.

## How they were found

Two outside models, asked blind what would break on the day, both said to run the guide's own
commands before it. The guide was followed on one machine: a "laptop" of two cells, a "board"
that was a second node with its own models folder and a model of a third family
(Phi-3.5-mini), one token, a seed, then the tissue asked a bank with the measuring script.
The door refuses without the token, the board's `check` names the laptop's cell, the three
cells are listed from either door, a question asked at the board's door is answered by the
tissue, the bank is asked with the token. One machine, a loopback network: it is a rehearsal
of the commands, not of a board.

## What is written before the day

[Report §23.18](../benchmarks/tissue-through-the-binary.md): the laptop's tissue without the
board and with it, on a bank never asked (`examples/bank-verifiable-test-14.json`). Predicted:
the tissue with the board is not below the tissue without it; and a tissue left without its
first general cell, which answered nearly alone on the laptop (§23.17), is given a second
voice by the board on more than half of those tasks. Not predicted: that the board makes the
tissue better.

## What it does not do

- **Nothing has run on ARM64 or on Linux.** What the ARM64 binary asks of the board's system
  is read when it is built (its loader, glibc 2.30 at most); it has never been executed. This
  machine has nothing that executes it and the project runs no gates in the cloud.
- The two faults of §23.17 — a tissue of one family answers nearly alone; the cell on the NPU
  slows the tissue and never proposes in it — are not corrected. The first is what the second
  machine is predicted to change; neither rule is changed without a measurement.
- Everything [ADR 0284](0284-release-decision-v104-a-minor-for-goose-where-it-is-faster-and-a-node-that-comes-back.md)
  lists as not done.
