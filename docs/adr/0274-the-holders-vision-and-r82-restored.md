---
id: 0274
title: The holder's vision, approved point by point, and R82 restored
status: accepted
date: 2026-11-20
round: 104
rules: [R82]
supersedes: "0273 (point 3, the rewording of R82; the milestone table)"
superseded_by: null
---

# 0274 · The holder's vision, approved point by point, and R82 restored

## The decision

On 2026-11-20 the holder approved, point by point, the sixteen points that are now section 1 of
[`docs/vision.md`](../vision.md). They gather what he has said since the first day of the project,
in his words, and the best of the two earlier visions (the one frozen at `v3.9.1` and the one
written on 2026-11-19). **Section 1 is not reworded, shortened or reinterpreted without his
explicit consent.** If code, a rule or another document contradicts it, the code, the rule or the
document moves.

Two things change with it.

1. **R82 is restored as [ADR 0111](0111-superiority-by-construction.md) wrote it.** "The
   superiority of the tissue is by construction: by sum and by interstice. Whether it exists is
   not measured; how much of it shows is." ADR 0273 had rewritten it as "a hypothesis, measured
   against its best cell". That rewording was made without the holder's consent and against his
   rule, and it is withdrawn. A negative result is still published as one: it says how little
   shows today and where the bottleneck is, not that the tissue is not superior.
2. **The milestones are those of section 3 of the vision**, each derived from the points of
   section 1. They replace the table of ADR 0273.

## Why

Reading every conversation of the project (2026-10-21 to 2026-11-20) and its history showed the
same pattern again and again: each negative measurement led to a rewording of the objective or of
the instrument, and the rewording became the new objective. ADR 0273 did it once more: it turned
"the tissue is superior by construction" into "the tissue has to beat its best cell", and the
work of 2026-11-19 and 2026-11-20 was organised around that question. The holder's objective was
never that. In his words of 2026-11-20, translated: it does not have to be better than the best
cell, because that is its ceiling; it has to be better through the diversity of its cells. The way
to stop the pattern is to write the
objective once, in his words, and to move everything else to it.

## The milestones and their state on 2026-11-20

| # | milestone | points | state |
| --- | --- | --- | --- |
| 1 | The tissue is asked from any node, and every node keeps its own local output | 4, 5 | done: the standard chat API on every node, `hecate-node ask`; a node answers for its own model as before (`0a10b43`). Measured on 2026-11-21: while the tissue is asked, the node's own answer is never refused and takes 3,9 times as long, from 12,7 before the cell learnt to give way ([report §25](../benchmarks/tissue-through-the-binary.md)); not measured on two machines |
| 2 | Roles change who answers | 8 | done (`5c10565`) |
| 3 | The tissue activates only the experts and models each question needs | 12 | partial (2026-11-21): the cells a question needs are the only ones activated, by role, niche and model family, and the others wait in reserve ([report §18](../benchmarks/tissue-through-the-binary.md)); the tissue publishes a catalogue of its cells, whatever their model and type, with what was measured of each from checked answers, overall and by kind of question (`hecate-node tissue --catalogue`), and a disagreement is weighed by it, by kind of question since 2026-11-21 (eight general kinds told by their words; its effect with real cells is not measured); what kind a question is, is still told by lists of words, and the experts inside a MoE model cannot be activated one by one with the engine in use |
| 4 | A heterogeneous pool of every type, a remote API included, and adding a cell does not make the tissue worse | 9, 10 | partial: text, vision, segmentation, concept and remote cells run inside the tissue; no action cell has run; with similar small cells, adding one did not help ([report §11](../benchmarks/tissue-through-the-binary.md)) |
| 5 | Federated adapters on the tissue's path | 13 | partial (2026-11-21): on a real model each cell trains an adapter on its own data, the adapters are merged and a cell started with `up --adapter` answers with what the other learnt: 44 of the 48 facts of two cells, having been given the data of neither, when the adapters are merged every two passes (19 of 48 when merged every eight), against 20 of 24 for a cell that learnt alone ([report §24](../benchmarks/tissue-through-the-binary.md)); the cells do it by themselves with `up --learn`: each trains on its own file, the nodes hand the adapters to each other and each engine starts again with the average (22 of the other's 24 facts each, report §24.7); one run, facts that are memorised, two cells of one model on one machine; cells of different models cannot merge their adapters and the nodes do not exchange adapters by themselves |
| 6 | One command starts a cell that gets the most out of GPU, CPU and NPU, with headroom | 1, 2 | partial (2026-11-21): `hecate-node up` reads the machine, fits the model and the engine slots to the cell's share; `check` says when the machine has a neural processor; a model served on the NPU by `scripts/npu-cell.py` answered through a node as a cell of its own on this machine (`phi-3.5-mini` on Intel AI Boost); `hecate-node up --cell npu --model <dir>` starts it with one command; a machine's text cell and its NPU cell are still two commands, and the headroom left to the person at the machine is not measured |
| 7 | Nodes find and trust each other over any network | 7 | partial: discovery, token and a dead peer over IP, on one machine; the other transports exist in the tree and are not on the tissue's path |
| 8 | Frontier: compression between nodes, speculative decoding, streaming | 15 | partial (2026-11-21): tokens are streamed (`2f776dc`); `up` starts a cell that decodes speculatively (report §19); what two nodes say to each other crosses the network deflated when the peer said it unpacks (`packed.rs`); the compact codec of the tensor plane is not on the tissue's path |
| 9 | Two physical nodes; more hardware gives more | 6, 16 | after the software; the ARM64 binary is built from this tree, nothing has run on a board |

## What this record does not do

- It does not delete a measurement. The runs in the report stand as measured; where their prose
  asks "does the tissue beat its best cell", that question is not the project's.
- It does not change any other rule. The rest of ADR 0273 (the split of the gate, R38 and R41
  retired) stands.
