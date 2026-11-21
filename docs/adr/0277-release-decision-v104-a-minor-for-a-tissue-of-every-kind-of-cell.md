---
id: "0277"
title: Release decision of round 104 — a minor, 4.5.0, for a tissue of every kind of cell
status: accepted
date: 2026-11-21
round: 104
rules: [R11, R211]
supersedes: null
superseded_by: null
---

# 0277 · Release decision of round 104 — 4.5.0

## The decision

The tree is released as **4.5.0**. It is a minor because the binary does things it did not do at
`v4.4.1`, and none of them breaks what it did.

## What the binary does at 4.5.0 that it did not at 4.4.1

| | how it was measured |
| --- | --- |
| `hecate-node up --cells <file>`: every cell of a machine with one command, as one tissue; nothing about a remote service is written in the program | thirteen cells on this machine: nine local of six types and four reached over a network |
| What two nodes say to each other crosses the network deflated when the peer said it unpacks | test with two real nodes: 3 198 bytes cross in under a third |
| `up --adapter`: a cell starts with what the cells learnt, each from its own data | one cell answers 44 of the 48 facts of two cells, having been given the data of neither ([report §24](../benchmarks/tissue-through-the-binary.md)) |
| `up --cell npu`: a model on the neural processor is one more cell; `check` names the processor | `phi-3.5-mini` on Intel AI Boost, asked through a node |
| The tissue publishes a catalogue of its cells and what was measured of each | test that drives the real node |
| A specialist says what its niche covers; it answers alone only once its answers there were checked; a cell that does not know has no vote | by hand with thirteen cells: twelve of twelve facts by the cell that learnt them |
| A cell gives way to its own local AI while it is being used | a node's own answer 3,9 times slower under tissue load, from 12,7 (report §25) |
| A remote model that refuses the temperature or spends its room thinking is still a cell | the services themselves |
| The API answers its errors in English | the tests that quote them |

## What it does not do, said here so that the version does not claim it

- **The tissue has not been shown above its best cell** on tasks of one kind (report §21, §22),
  and the test of what a tissue of different cells covers (report §23.3) **has not been run**.
  Two outside auditors read its protocol; what they asked for is in §23.4.
- The rule that tells a niche by the words its specialist described it with is brittle; the check
  the auditors asked for has not been run.
- A node's own answer is still 3,9 times slower while the tissue uses it, over the three written
  beforehand, on one machine with two cells on one accelerator.
- The cells do not exchange adapters by themselves: a script runs the rounds.
- No action cell has run. Nothing has run on ARM64 or on two machines.
