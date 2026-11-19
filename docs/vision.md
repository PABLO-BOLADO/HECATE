# Vision

> A short, stable document. It says **what this is, what it is not, and where it is going**. It
> publishes no figures of its own: it cites the document that measures each one. If this document
> contradicts a measurement, the measurement wins and this document is corrected.
>
> Rewritten on 2026-11-19 ([ADR 0273](adr/0273-the-project-is-measured-by-what-the-binary-does.md)).
> The previous text was frozen at `v3.9.1` and described an earlier objective.

---

## 1. What HECATE is

**A pluricellular organism of autonomous local AIs.**

- Every node is a **cell**: a machine with its own AI, chosen for the hardware it runs on. A cell
  works alone, and it is a guest on its machine: it takes a share of what is free and leaves the
  rest to whoever else is using it.
- Every cell declares a **role**, as in nature: `Specialist` of a niche, `Multipotential`, or
  `Reserve`. The pool is varied by nature: different models, sizes, families, types and
  hardware.
- Cells that connect form a **tissue**. The tissue is asked as one thing, from any of its nodes,
  and it decides which cells answer and how their answers become one.

The claim the project exists to test is that **the tissue is worth more than its best cell**, in
four ways the holder named, all of which have to hold:

| what the tissue has to do | how it is checked |
| --- | --- |
| **answer better** than its best cell | tasks with checkable answers, through the running nodes, against the best single cell ([`docs/benchmarks/tissue-through-the-binary.md`](benchmarks/tissue-through-the-binary.md)) |
| **do more**: more work at once, larger models spread over machines | throughput and model size across physical nodes |
| **survive**: lose a cell and keep answering; join without configuration | a node is removed while the tissue serves |
| **cover more kinds of task** than any one cell can | cells of different types (text, vision, action…) answering tasks only their type can |

That claim is a **hypothesis**. It is measured, and a negative result is published as one.

## 2. What HECATE is not

- **Not a router with a pool behind it.** A router sends a request to one model. The tissue
  recruits by role, lets several cells propose, and composes what they said.
- **Not an ensemble that votes.** A vote keeps one answer and lets a weak voter break a majority.
  That is why "more cells made it worse" was measured under voting, and it is not a limit of the
  tissue: the number of cells is a budget, not a ceiling.
- **Not an orchestrator with a conductor.** There is no central node. Any node receives the
  question and any node can be lost.
- **Not a job queue.**
- **Not a claim that hardware exists.** What has not run on a second machine is said to be
  unrun.

## 3. Where it is

The state of the project is the list of things that can be run, in order
([ADR 0273](adr/0273-the-project-is-measured-by-what-the-binary-does.md) keeps it current):

| # | milestone |
| --- | --- |
| 1 | The tissue can be asked as one thing from any node |
| 2 | Roles change who answers; disagreement is composed; no cap on cells |
| 3 | The tissue beats its best cell on checkable tasks, through the binary |
| 4 | One command starts a cell: it reads the hardware and launches its engine |
| 5 | Nodes find and trust each other on a real network |
| 6 | Every model type the pool declares answers a task inside the tissue |
| 7 | Two physical nodes form a tissue and it survives the loss of one |
| 8 | Performance: token streaming, batching, the Python sidecars |

Software first: the tissue is made to work on one machine, with real engines, before the second
node is connected. Hardware is not gated on a score. It is connected when the defects that would
stop two nodes from talking are closed, and the holder decides when.

## 4. How it is asked

```text
hecate-node up                                   # this machine becomes a cell
hecate-node ask --node http://host:8080 "…"      # ask the tissue, through any node
hecate-node tissue --node http://host:8080       # what the tissue can be asked for
```

Any client of the standard chat API can do the same: `POST /v1/chat/completions` with
`"model": "hecate"` asks the tissue; any other model name asks for that model, wherever it lives.

## 5. How the work is judged

One question per round: **what does the binary do now that it did not do before, and how was that
measured through the binary?**

- A measurement of the tissue goes through the running nodes, on tasks whose answers are computed
  or checkable, against the best single cell given the same room to work, with the generations it
  cost and a paired test.
- The rule under test is chosen on one bank and reported on another that was not looked at.
- A figure computed over stored answers is not a measurement of the product.
- New technology enters last: first what exists is made to work and is measured, then it is made
  faster, then it is extended.
