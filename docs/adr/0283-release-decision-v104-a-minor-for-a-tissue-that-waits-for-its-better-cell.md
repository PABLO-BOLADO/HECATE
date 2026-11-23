---
id: "0283"
title: Release decision of round 104 — a minor, 4.9.0, for a tissue that waits for its better cell
status: accepted
date: 2026-11-23
round: 104
rules: [R11, R211]
supersedes: null
superseded_by: null
---

# 0283 · Release decision of round 104 — 4.9.0

## The decision

The tree is released as **4.9.0**. It is a minor: the binary does things it did not do at
`v4.8.1`, and one of them changes where a cell puts its model.

## What the binary does at 4.9.0 that it did not at 4.8.1

| | how it is shown |
| --- | --- |
| The answer of a poor cell does not start the wait for a clearly better one; the tissue holds on for it three times the least wait | a test with fake cells, red before and green now; **and through the binary on a bank not looked at** (report §23.11): no answer in text is the vision cell's alone (seven were), and the tissue of nine local cells has 133 of 160 against the 130 of its best cell (it had 122 against 129) |
| A cell gives way to whoever is using its machine: it reads what processes other than the tissue's own take of the processor (`--yield-to-host`, `/health` → `host`) | on a real node: 0,14 at rest, 0,56 with eight other processes working and giving way, back after they stop |
| A cell of the tissue starts no worker of the tensor pipeline of earlier phases | test with a real node |
| A model the operator named leaves a gigabyte of the accelerator and four of the system memory free; it used to take whatever was free | tests of the choice of placement. **It changes where the second cell of a machine runs**: it may go to the processor |
| The help and thirty-one log lines are in English | — |

## What the test on the new bank showed, and did not

Nine local cells, 160 tasks in text never asked before (report §23.10, written before, and
§23.11). Both predictions held: no answer is the vision cell's alone, and the tissue is not
under its best cell — 133 against 130, eight tasks one way and five the other, which the test
cannot tell apart. **It is not a tissue above its best cell.** In code the tissue is six under
the best cell of code, because the declared specialist of code speaks for its family and is the
weaker of that family's two cells; that is read on a bank now looked at and is not changed in
this release. Some cell had 156 of the 160.

## The machine

The runs of these days were made on a machine that restarted without warning five times in
three days, with hardware and graphics-driver errors in its system log, each time under the
load of many cells. The engine stall of report §23.7 and the runs that were cut are most likely
that. It is said here because every figure of sections 23.6 to 23.11 comes from that machine.

## What it does not do

- Nothing shows the tissue superior to its best cell on a kind several cells share.
- The vision's point 10 is still untested: no run has asked one tissue with and without one
  cell.
- The watch on the engine has not been seen to recover a real stall.
- The kernel in Goose is still on by default and slower than the rule it replaces; whether it
  stays on is the holder's decision, as is what to do with the code of the older design
  ([ADR 0282](0282-the-code-of-the-older-design-keep-or-retire.md)).
- A tissue answer is not streamed. No action cell has run: its model is on the machine and
  has not been started. Nothing has run on ARM64 or on two machines.
