---
id: "0275"
title: Release decision of round 104 — a minor, 4.4.0, for what the binary does now
status: accepted
date: 2026-11-20
round: 104
rules: [R11, R211]
supersedes: null
superseded_by: null
---

# 0275 · Release decision of round 104 — 4.4.0

## The decision

The tree is released as **4.4.0**. It is a minor and not a patch because the binary does things it
did not do at `v4.3.21`, and none of them breaks what it did: without `--tissue` a node answers as
before.

R38 (+2,00 points of capacity or no minor) was retired by
[ADR 0273](0273-the-project-is-measured-by-what-the-binary-does.md): a release says what the binary
does now that it did not do before, and how that was measured. The holder asked on 2026-11-20 for
the version tags that more than a hundred commits had gone without.

## What the binary does at 4.4.0 that it did not at 4.3.21

| | how it was measured |
| --- | --- |
| The tissue is asked as one AI from any node: the standard chat API with streaming, `hecate-node ask`, `tissue` | tests that drive the real node; first piece of a streamed answer in 0,06 s ([report §16](../benchmarks/tissue-through-the-binary.md)) |
| One command starts a cell: `up` reads the machine, fits a model and its engine slots, and drafts speculatively when a small model of the series is beside it; `check` says beforehand what would stop it | real engines on this machine; 10 to 20 % more tokens a second with the draft (report §19) |
| Roles, recruitment, composition, reserve, competence learnt from checked answers and kept between runs and between doors | banks with computed answers, through the running nodes (report §3 to §12) |
| Cells that are not text models: vision, segmentation, concept, and a remote API as a cell | real models answering through a text cell (report §7 to §9, §12) |
| A tissue under load spreads, does not wait for a cell that cannot change the answer or that went silent, and survives a cell killed or a bad network | report §13, §15 |
| A cell asked alone that is less sure than it usually is gets a second opinion | 163 of 200 against 144, p = 0,0005 (report §17) |
| Only the cells a question needs are activated | 16 % fewer generations, 130 against 138 right (p = 0,24) (report §18) |
| Network: one token for every route, seeds as addresses, discovery, a dead peer does not stall a request | tests on one machine |

## What it does not do, said here so that the version does not claim it

The vision's milestones 3 (activate only the experts and models needed) and 4 (adding a cell never
makes the tissue worse) are open: report §18.2 found that the tissue decides by the role a cell
declares and by three coarse kinds of question, not by what each model was measured to do well.
Milestones 5 (federated adapters on the tissue's path), 7 (other transports) and 9 (two physical
nodes) are open. Nothing has run on a second machine.

The vision itself changed in this release: `docs/vision.md` §1 is the holder's sixteen points,
approved by him ([ADR 0274](0274-the-holders-vision-and-r82-restored.md)).
