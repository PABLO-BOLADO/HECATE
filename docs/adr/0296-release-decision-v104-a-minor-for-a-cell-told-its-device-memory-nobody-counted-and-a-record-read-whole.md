---
id: "0296"
title: Release decision of round 104 — a minor, 4.20.0, for a cell told its device, memory nobody counted and a record read whole
status: accepted
date: 2026-12-03
round: 104
rules: [R11, R211]
supersedes: null
superseded_by: null
---

# 0296 · Release decision of round 104 — 4.20.0

## The decision

The tree is released as **4.20.0**, a minor: there are options that were not there, none
of them on by default, and what a cell counts of its machine and what a cell is shown to
be change for every tissue. Nodes of 4.19 and of 4.20 form a tissue: a cell of 4.20 that
is beyond the network still says it in the list a node of 4.19 reads
([report §23.83 to §23.96](../benchmarks/tissue-through-the-binary.md)).

**It is released with its exam not asked.** The exam of the three gates is written, with
its judge, its bank and its seed fixed before anything is asked (§23.90), and the machine
it is asked on has not had the memory free for the pool since (§23.92, §23.95). Nothing
in this release is claimed from it.

## What the binary does at 4.20.0 that it did not at 4.19.0

| | how it is shown |
| --- | --- |
| The tissue answers tasks none of its cells answers alone: a picture read by one cell and a sum worked by another | 57 and 65 of 114 on banks never asked, every cell alone and the tissue without the relay right on none (§23.84, §23.85). **Half of what was written for it, at three generations where two were written, and none of 36 where a learnt fact is held** |
| A cell leaves a running tissue (`hecate-node leave`) and one is added to it (`up --cells … --only`) | by test and through the real cells (§23.83, §23.85); **a cell added made the tissue worse** on pictures, and a cell that has just joined and that nobody checked now waits behind the others (§23.86), not asked again |
| Cells stand by what was checked of them and by nothing else first; a cell of this network goes before one beyond it only where the two are shown the same | reasoning held and code lost on the first asking (§23.85); the order as it is now is **not asked** |
| The record of a kind of question is given to a cell whole, its share with the count it rests on | by test; a fault in the path that is always on, found reading the code; **its effect on what the tissue answers is not measured**, and what is asked of it is written (§23.96) |
| `--tissue-doubt-asks nobody`, `--tissue-weak-voices silent`, `--tissue-fact-rivals checked`; the holder of a learnt fact read by what was checked of it in its niche; a caller that reads no confidence does not pay the engine for it | by test, each read by outside models before it was compiled (§23.88, §23.89, §23.91); **none asked through the real cells** |
| An engine is told the bound of the memory it keeps of past prompts: nothing unless granted (`--engine-cache-mib`) | twelve cells took a machine of 32 GB from 6 GB free to 2 in four minutes without it, and end where they started with it (§23.92) |
| A cell can be told the one device its model lives on (`--accelerator-device`), and the node then counts by device | one model: 108 tokens a second spread over two cards, 157 on the larger alone (§23.93); **not asked on a whole pool** |
| The projector of a cell that reads pictures is counted, on the card and in the machine's memory | four measures, two projectors (§23.94); through the node the count is over what was taken |
| A model that lives on a card is not kept in the machine's memory as well | 2 380 MiB to 772 for one engine (§23.87, §23.96) |
| `scripts/judge-three-gates.py` says PASSED, FAILED or VOID of an exam of the three gates | its rules decided by four and written before; 69 changes of it all noticed by its tests (§23.90) |

## How it was decided

- **Decisions were taken by four** (the one who does the work and three outside models,
  each apart, the first position written before the others were read), and every change
  of the serving path or of what a cell counts was read by them before it was kept.
- **Three figures of the one who does the work were refuted before they were kept**: a
  projector counted by its file and a thirtieth (§23.94), a count of tasks that do not
  exist (§23.92), and the cause of a test that failed at times (§23.95).
- **The three said on 2026-12-01 that the work was drifting toward instruments**: nothing
  had been asked of the tissue in two days. It is still so, for want of memory on the
  machine, and it is said in every section since.

## What it does not do

- **It has not passed, failed or been put to the exam of the three gates.**
- **The interstice is shown in one kind of task and at half of what was written**, and
  not at all where what is held is a learnt fact.
- **With one cell first the tissue is, on text, the cell it asks** (153 of 154 tasks at
  as 4.19.0 was released; a router, which the vision says the tissue is not).
- **Adding a cell made the tissue worse once**, and the mend is not asked.
- **The pool this is measured with fits this machine only when little else runs on it**:
  an engine on a card keeps some 0.8 GB of the machine's memory whatever it is told, and
  the default with a draft model beside each cell did not fit (§23.92, §23.96).
- **The processor, the integrated graphics and the neural processor of the machine each
  serve a cell, and none is in the pool** (§23.95).
- **No cell that acts is measured.**
- **Nothing has run between two machines** beyond their finding each other: the board
  compiles and tests this tree and is not joined.
