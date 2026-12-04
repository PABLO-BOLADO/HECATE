---
id: "0297"
title: Release decision of round 104 — a minor, 4.21.0, released after the exam of the three gates failed, for the tissue's answer as it is written and the rule of roles held by one test
status: accepted
date: 2026-12-04
round: 104
rules: [R11, R211]
supersedes: null
superseded_by: null
---

# 0297 · Release decision of round 104 — 4.21.0

## The decision

The tree is released as **4.21.0**, a minor: the door between cells takes a field it did
not take (`stream`), a caller that reads a stream is sent what it was not sent, and the
order in which cells are asked changes for every tissue. Nodes of 4.20 and of 4.21 form
a tissue: a node of 4.20 does not know the field, says so and answers whole, and is read
whole ([report §23.97 to §23.109](../benchmarks/tissue-through-the-binary.md)).

**It is released with its exam failed.** The exam of the three gates was asked once, on
the bank and with the judge fixed before (§23.99): **FAILED on the three gates.** Nothing
since has been asked through real cells, so nothing in this release is claimed to mend
it. A tag is a name for what is pushed and gated; it is not a measure.

Whether to release now was put to three outside models, each apart, the position of the
one who does the work written first: three of four for releasing now as what it is, one
for waiting for a measured run.

## What the binary does at 4.21.0 that it did not at 4.20.0

| | how it is shown |
| --- | --- |
| A caller that reads a stream receives the answer of the tissue as it is written, when one cell is asked and nothing can take its answer's place; what may still be replaced is sent beside the answer and never as it | by test, with stand-in engines, for a cell of the node asked and of another node, in the clear and over the operator's TLS (§23.108, §23.109). **No time to the first piece with a real engine or between two machines** |
| A caller that goes away stops the cell that was writing for it, on whichever node | by a test that counts what the engine of a far cell writes (§23.109) |
| An engine or a peer cut in the middle of its answer is an error, and no longer a short answer; a stream that fails does not say it is done | by test (§23.108, §23.109). An engine lost while it wrote was, until here, taken to have answered: **how often that happened in the runs published is not known** |
| "No role stands before what was checked of a cell" is one statement held by one test over pools made at random, and by forty-five breaks made on purpose, all noticed | §23.105 to §23.107; faults of the order found by the test and by its readers, and mended. **The order as it is now is not asked through real cells** |
| Whoever can read the task, somebody is asked | three ways the recruitment answered with nobody, found reading and mended (§23.107) |
| A cell that draws masks or makes vectors is ready when it holds its model; a model behind the sidecar is run by one thread of its own; the requests that wait for it are bounded | found by the rehearsal before the exam: a cell called ready without its model, and a model that leaked with every request (§23.98, §23.102) |
| One cell is placed at a time on a machine | by test (§23.102) |
| The harness asks four tasks at once, asks again when a door is full, and no longer writes a cut connection down as an answer | §23.100, §23.101 |
| Judges fixed before their runs: of the holder's wording, of a cell added and a cell told to leave | their runs are **written and not asked** (§23.103, §23.104) |

## What the exam said (§23.99)

- **Sum: failed**, by one to three tasks in five kinds, every one against the cell
  reached over a network.
- **Interstice: shown where a picture is read by one cell and a sum worked by another
  (110 of 114), and not where what is held is a learnt fact (1 of 36).**
- **Resources: failed** in the two kinds that rest on a learnt fact (1.83 generations a
  task against 1.2, and 2.81 against 2.5); every other kind passes, and the tissue has
  more right for what is paid than its best cell (0.70 against 0.48).

## How it was decided

- Decisions were taken by four, each apart, the first position written before the
  others were read; every change of the serving path was read by the three before it
  was kept, and what was not read by anybody outside is said in its section.
- What the one who does the work got wrong and was caught before it was kept is in the
  report: a count of breaks that was one run (§23.107), a mend that forgot a request it
  had only asked to end, and a change that would have turned an engine's whole answer
  into an empty one (§23.109).

## What it does not do

- **It does not pass the exam of the three gates.**
- **Nothing of 23.100 to 23.109 is measured through real cells.** The runs written for
  it wait for a machine with the memory free, and at the time of this release the
  external card is not seen by its driver.
- **With several multipotential cells and the options as they are, no answer is sent as
  it is written**: all are asked and compared whole. What streams is the tissue that
  asks one cell.
- **The tissue's own TLS with a stream is unrun**: it is only spoken to another machine.
- **With one cell first the tissue is, on text, the cell it asks**, as at 4.20.0.
- **Adding a cell made the tissue worse once**; the rule is mended and its run is not
  asked.
- **No cell that acts is measured against a bank**: the model was run once (§23.102).
- **Nothing has run between two machines** beyond their finding each other and the
  board serving its own cell.
