---
id: "0293"
title: Release decision of round 104 — a minor, 4.17.0, for a TLS made from the token between machines
status: accepted
date: 2026-11-28
round: 104
rules: [R11, R211]
supersedes: null
superseded_by: null
---

# 0293 · Release decision of round 104 — 4.17.0

## The decision

The tree is released as **4.17.0**, a minor: a node given a token and nothing else does
between machines what 4.16.0 did not, there are a command and an option that were not
there, and **a tissue of nodes of 4.16 and of 4.17 does not form across machines** unless
the new ones are told `--plain-lan`
([report §23.57 to §23.64](../benchmarks/tissue-through-the-binary.md)).

## What the binary does at 4.17.0 that it did not at 4.16.0

| | how it is shown |
| --- | --- |
| With `--token` and no certificates of its own, a node serves a caller from another machine only over a TLS made from the token, verified both ways, calls a peer on another machine only over it, and does not send it the token; the door on the machine itself is as it was | `tests/tissue_tls.rs`, real nodes with a door at the machine's address on its network (§23.63); never between two machines |
| `hecate-node token` prints a token made by the machine; `--plain-lan` keeps the old way | through the binary |
| `hecate-node check --cells <file>` says where each cell of a file would be put before any is started | through the binary, the same as `up` then does with the nine cells of this machine (§23.59) |
| Where the tissue chooses between answers, a cell nobody has checked weighs nothing | unit tests; bank 29, 121 right for 120 before (§23.59) |
| A cell that looked again and kept apart is not counted as having come over; a cell with a record that said nothing puts nobody on probation | a test through the tissue (§23.57) |

## How it was decided

- **The holder's plan of 2026-11-28 puts TLS between machines in the short term.** Three
  designs were put blind to two outside models; both chose the one built, for the same
  reason, and both said what it does not do (§23.63).
- **A fourth blind review from outside** read the counts the tissue learns from (§23.57).
  What was true is mended here; what was read and is not a fault is said there, and the
  claims not yet read are listed.
- **The third bank for the option that runs a program** was asked with what would refute it
  written first: the gain repeats (15 tasks for 5, p = 0.04), two of the predictions do not
  hold and are published as failed, and against its best cell the tissue with the option is
  level over three banks (§23.61).
- **Why the tissue fell under its best cell was read from a run and was in the script that
  measures**: it taught the tissue on three families and a little of a fourth. Taught on
  every family, on a bank never asked, the tissue is right on 134 tasks of 160 for its best
  cell's 130, and on 138 with the option (§23.64).

## What it does not do

- **The tissue above its best cell is one bank and not a difference** (p = 0.42 and 0.06),
  and it costs twice the time a task. The gain is on the tasks where the slowest cell is
  asked as a third voice; how much is the teaching and how much that cell is not separated.
- **The TLS tells the tissue from the rest, not one node from another**, is as strong as
  the token, and cannot be changed without stopping the tissue. Gossip is not signed by
  default.
- **`--tissue-compute` is still off by default, and whether it is on is the holder's
  decision**, on the laptop and on the day of the board (§23.18, amended an eighth time).
- **Nothing has run on ARM64, on Linux or between two machines**, and the scripts for the
  board have not been run with one.
