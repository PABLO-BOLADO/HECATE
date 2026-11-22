---
id: "0280"
title: Release decision of round 104 — a minor, 4.8.0, after the technical audit
status: accepted
date: 2026-11-22
round: 104
rules: [R11, R211]
supersedes: null
superseded_by: null
---

# 0280 · Release decision of round 104 — 4.8.0

## The decision

The tree is released as **4.8.0**. It is a minor because the binary does things it did not do at
`v4.7.0`; one default changes, and it is said below.

## Why this release exists

The holder asked for a technical audit — alignment with the vision, where the time goes, recent
technology, what can be written in Goose — and for its findings to be applied and the test of the
tissue to be run. The audit is
[`docs/audit/technical-audit-2026-11-22.md`](../audit/technical-audit-2026-11-22.md); the test is
[report §23.6](../benchmarks/tissue-through-the-binary.md).

## What the binary does at 4.8.0 that it did not at 4.7.0

| | how it is shown |
| --- | --- |
| A cell the tissue stops waiting for is told to stop | test with a cell that is held; during the test of coverage, 77 of 77 |
| The rounds after the first, and the reconciliation, do not wait for a slow cell without limit; a cell that has not answered is a new voice only if its family has not spoken | tests of the tissue |
| On a disagreement, one cell of each family not yet heard is asked first; in a reconciliation one cell a family looks again | tests of the tissue |
| A proposal for the tissue does not wait for the quality judge | — |
| **Asked for no model, any node answers as a tissue** (the default of `serve` was the single-expert path) | the tests of that path now ask for `--tissue off` |
| A cell nobody has checked does not settle a disagreement until it has a record (the vision's point 10) | test with a new cell that sides with a wrong answer |
| `--link lora` carries a question between two cells | test with two real nodes; the medium is a local socket |
| The grouping of the answers of a question is written in Goose and built in on 64-bit Windows | the same groups as the rule in Rust on 7 806 generated pairs |
| A reply in chunks on a kept connection ends at its last chunk | test with a service that answers in chunks and keeps the connection |
| A cell that says it has no information is not answering | test with the case the test of coverage showed |

## The defect of 4.7.0 this release closes

4.7.0 kept the connections to engines under TLS and read a reply in chunks until the peer
closed. A cell that is a remote service answering in chunks stopped answering. **A node at 4.7.0
with such a cell should be replaced by 4.8.0.** Cells with a local engine were not affected.

## What the test of the tissue showed, and what it did not

Thirteen cells of thirteen models, 250 tasks of six kinds never asked before, each asked of
every cell alone and of the tissue (report §23.6):

- every cell alone leaves at least four of the six kinds undone; the best cell does 0,333 of
  the work counted by kinds, **the tissue 0,867**;
- in every kind the tissue is level with the cell that does that kind best (137 of 140 against
  140; 20 of 20; 30 of 30; 6 of 6; 6 of 6; 32 of 33);
- **in no kind did the tissue get right a task its best cell got wrong.** What is shown is
  superiority by sum; nothing shows an interstice;
- on text the tissue's answers were, 151 times of 160, those of a remote model. **The run with
  the nine local cells has no result**: two engines sharing the accelerator stopped generating
  seven minutes into it. What a tissue of local models does on this test is not known, and the
  vision's point 10 has not been read from the two runs.

## What it does not do, said here so that the version does not claim it

- The guardian of the host is still off under `up`; the worker of the tensor pipeline still
  starts in every node; most of the help of `serve` and of the logs is still in Spanish.
- The Goose kernel makes the step it replaces 22 microseconds slower, not faster, and is not in
  the ARM64 binary.
- A node does not notice an engine that answers its health check and generates nothing.
- Voices are counted, not weighed: a cell with the better record was outvoted three times by two
  that agreed on a wrong answer.
- No action cell has run. Nothing has run on ARM64 or on two machines.
