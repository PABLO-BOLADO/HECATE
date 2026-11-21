---
id: "0278"
title: Release decision of round 104 — a minor, 4.6.0, for cells that learn by themselves
status: accepted
date: 2026-11-21
round: 104
rules: [R11, R211]
supersedes: null
superseded_by: null
---

# 0278 · Release decision of round 104 — 4.6.0

## The decision

The tree is released as **4.6.0**. It is a minor because the binary does something it did not do
at `v4.5.0`, and nothing it did is broken.

## What the binary does at 4.6.0 that it did not at 4.5.0

| | how it was measured |
| --- | --- |
| `hecate-node up --learn <its own file>`: a cell learns from its own data, its node hands its adapter to its peers and fetches theirs (`GET /v1/adapter`, `GET /v1/adapter/peers`), and its engine starts again with the average, round after round, with nobody coordinating | two cells started with one command, twenty rounds: each knows 22 of the 24 facts of the other, which it was never given, and 22 of its own ([report §24.7](../benchmarks/tissue-through-the-binary.md)) |

Beside the binary: `scripts/measure-coverage.py`, the harness of the test of what a tissue of
different cells covers (report §23.3 to §23.5), and the guide of the day with the board brought
up to date.

## What it does not do, said here so that the version does not claim it

- **The test of coverage has not been run**, by the holder's word: it waits until he says. The
  tissue has not been shown above its best cell on tasks of one kind (report §21, §22).
- Cells that learn are two cells of one model on one machine, on facts that are memorised. Cells
  of different models cannot merge their adapters. Every cell that trains needs the full weights
  of its model and a Python environment; a board that only carries an adapter others merged has
  not been tried. A peer that leaves holds the others up to half an hour a round.
- A node's own answer is still 3,9 times slower while the tissue uses it (report §25).
- No action cell has run. Nothing has run on ARM64 or on two machines.
