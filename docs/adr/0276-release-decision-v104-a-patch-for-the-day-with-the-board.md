---
id: "0276"
title: Release decision of round 104 — a patch, 4.4.1, for the day with the board
status: accepted
date: 2026-11-20
round: 104
rules: [R11, R211]
supersedes: null
superseded_by: null
---

# 0276 · Release decision of round 104 — 4.4.1

## The decision

The tree is released as **4.4.1**, a patch of round 104. It is the tree the second machine will be
tried with: the ARM64 binary copied to the board is built from it, and a tag says which tree that
was.

It is a patch and not a minor because what it adds is a mode of something the binary already did
(compose a disagreement) and two aids to the person at the machine, and because its own
measurement does not show the tissue above its best cell.

## What the binary does at 4.4.1 that it did not at 4.4.0

| | how it was measured |
| --- | --- |
| `--tissue reconcile`: cells that disagree are each shown what all concluded and work the question out once more; `up` starts a cell this way | 165 of 200 against 149 choosing by record, 30 gained and 14 lost, p = 0,023, at 38 % more generations ([report §21](../benchmarks/tissue-through-the-binary.md)) |
| A long working that never wrote its final line concludes on its last line and keeps its voice | unit test; part of the same run |
| `hecate-node check` says when the machine is on its battery | on this machine: a cell gave 1,3 tokens a second on battery and 29 on mains |
| Weighing a disagreement by each cell's own sureness | measured and **withdrawn**: 146 against 151 (report §20) |

`docs/operations/second-node.md` carries the day on one page.

## What it does not do, said here so that the version does not claim it

- **The tissue is not above its best cell.** Started as `up` starts them, `llama-3.2-3b` alone
  answered 167 of 200; the tissue that chooses 149 and the tissue that reconciles 165. The
  vision's point 10 is not met and the work it orders is open (report §21.2, §21.3).
- The reconcile result is one run on one bank, with more generations than the mode it is compared
  with; an outside auditor's objections are in report §21.3 and are not answered yet.
- **Nothing has run on ARM64 or on two machines.** The binary for the board was built, not
  executed.
- Federated adapters on real models, compression between nodes on the tissue path, the NPU, and an
  action cell are as they were at 4.4.0: not done.
