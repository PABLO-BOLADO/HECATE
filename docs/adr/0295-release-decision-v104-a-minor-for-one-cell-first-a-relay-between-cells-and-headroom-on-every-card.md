---
id: "0295"
title: Release decision of round 104 — a minor, 4.19.0, for one cell first, a relay between cells and headroom on every card
status: accepted
date: 2026-11-30
round: 104
rules: [R11, R211]
supersedes: null
superseded_by: null
---

# 0295 · Release decision of round 104 — 4.19.0

## The decision

The tree is released as **4.19.0**, a minor: there are three options that were not there
and none of them is on by default, and what a cell's place in the order is, and what a
machine with several cards keeps free, change for every tissue. Nodes of 4.18 and of 4.19
form a tissue: nothing changes in what crosses between them, and a cell of 4.19 that says
it is beyond the network says it in the list a node of 4.18 already reads
([report §23.76 to §23.82](../benchmarks/tissue-through-the-binary.md)).

## What the binary does at 4.19.0 that it did not at 4.18.0

| | how it is shown |
| --- | --- |
| `--tissue-first one` puts a question first to the one cell best placed for it; the others are asked only if it doubts, or if it was checked and found more often wrong than right | the exam of twelve cells and six kinds asked both ways (§23.77, §23.81): what one cell had learnt from 8 to 31 of 36, a question of reasoning from 4.4 generations to 1.0 |
| `--tissue-relay on` hands what one cell holds, a picture read or a fact known, to the cells that do the rest | `tests/tissue_composes.rs`, a real node and two cells (§23.80). **Through the real cells it has not answered one task yet** (§23.82); what is asked again is written before |
| `up --cell segmentation` and `--cell concept` take `--model`: a second cell of a kind that is not text on one machine | a second model of each served and asked alone (§23.76) |
| A specialist does not stand before a cell checked and found clearly better than what is known of it | code from 6 of 20 to 20 of 20 on a bank not seen, in a run with faults of a driver (§23.81, §23.82) |
| A cell of this network is asked before one beyond it unless the far one is clearly better | by test; not yet measured through the real cells |
| Each card keeps its headroom, and the cells served through another runtime are counted | by test; **whether the cards end a run with room is the fourth prediction of §23.82, not yet asked** |
| What a cell's answers were worth by kind of question, and what the others settled on without it | `/health`, read after every run since §23.76 |

## How it was decided

- **The holder stopped the work on 2026-11-29**: every bank since the heterogeneous test had
  measured text alone. The exam was written again with every kind of cell and a hundred
  tasks of each kind that is not text, and asked (§23.76, §23.77).
- **Decisions were taken by four** (the one who does the work and three outside models,
  each apart, the first position written before the others were read), fourteen of them:
  §23.78, §23.80, §23.82. Among them, that one cell first stays an option and the default
  does not change, and that the count of memory by card comes before anything else.
- **Every change of the serving path was read by outside models before it was measured**,
  and what two of them agreed on was applied before the run.
- **The second machine is ready and not joined**: a board runs this tree as one cell with
  one model; the day of two machines is written (§23.79) and opens on the holder's word.

## What it does not do

- **The interstice is not shown, and its first attempt did not run**: no cell alone
  answers one of 150 tasks that need two abilities, and neither did the tissue, the relay
  never taken (§23.82).
- **With one cell first the tissue is, on text, the cell it asks** (153 of 154 tasks): a
  router, which the vision says the tissue is not. It is an option for what it costs.
- **The tissue is not shown above its best cell on a kind they share.**
- **Nothing is known yet of whether the cards keep their room** under the new count, and
  the machine this is measured on restarted four times in a day for a fault of its own.
- **No cell that acts is measured**; the made bank of actions has not been asked.
- **Nothing has run between two machines** beyond their finding each other.
