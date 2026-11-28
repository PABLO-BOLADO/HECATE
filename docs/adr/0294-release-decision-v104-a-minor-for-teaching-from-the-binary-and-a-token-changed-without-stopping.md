---
id: "0294"
title: Release decision of round 104 — a minor, 4.18.0, for teaching from the binary and a token changed without stopping the tissue
status: accepted
date: 2026-11-28
round: 104
rules: [R11, R211]
supersedes: null
superseded_by: null
---

# 0294 · Release decision of round 104 — 4.18.0

## The decision

The tree is released as **4.18.0**, a minor: there are a command and an option that were
not there, and a defect of 4.17.0 between machines is mended. Nothing changes in what a
tissue answers. Nodes of 4.17 and of 4.18 form a tissue across machines, with what one
announces reaching the other only where the one that listens is 4.18
([report §23.66 to §23.68](../benchmarks/tissue-through-the-binary.md)).

## What the binary does at 4.18.0 that it did not at 4.17.0

| | how it is shown |
| --- | --- |
| `hecate-node teach` asks a tissue a file of questions with their answers and prints what the node then holds of each cell | `tests/teach_from_the_binary.rs`, a real node with two cells that disagree (§23.67); not yet with the real cells (§23.68, written before it is asked) |
| `--token-old` beside `--token`: the token is changed one node at a time and the tissue is never stopped | `tests/tissue_tls.rs`, real nodes at the machine's address on its network, asked across after every step (§23.67); never between two machines |
| What a node announces, and a cancelled request, cross between machines over the tissue's TLS | a test that fails on 4.17.0 and passes now (§23.67) |

## How it was decided

- **The holder's plan of 2026-11-28 puts first whether bank 31 repeats.** Bank 32 was asked
  with what would refute it written before: three of four predictions hold and the fourth
  is published as failed. With the option the tissue is above its best cell over the two
  banks at the level written first; without it, not shown (§23.66).
- **The same plan asks for the token to be changed without stopping the tissue and for the
  teaching to be in the product.** The first was put blind to two outside models before
  anything was written, and what was built is what both said (§23.67).
- **The day of the board needs this binary**: 4.17.0 would have left the two machines
  without each other's announcements (§23.18, amended a ninth time).

## What it does not do

- **The tissue without the option above its best cell is not shown** (17 tasks for 9 over
  two banks), and the third voice of the slowest cell is three and six tasks on two banks,
  within what one cell asked twice differs by. No rule is built on it.
- **`teach` has not taught the real cells**; whether a tissue taught from the binary alone
  does what the one taught by the script did is §23.68, not yet asked.
- **While any node holds both tokens, whoever has the old one is in.** The change is as
  slow as the slowest restart. Gossip is not signed by default.
- **`--tissue-compute` is still off by default, and whether it is on is the holder's
  decision**, on the laptop and on the day of the board.
- **Nothing has run on ARM64, on Linux or between two machines.**
