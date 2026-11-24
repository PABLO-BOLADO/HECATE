---
id: "0284"
title: Release decision of round 104 — a minor, 4.10.0, for Goose where it is the faster one and a node that comes back
status: accepted
date: 2026-11-24
round: 104
rules: [R11, R211]
supersedes: null
superseded_by: null
---

# 0284 · Release decision of round 104 — 4.10.0

## The decision

The tree is released as **4.10.0**. It is a minor: the binary does things it did not do at
`v4.9.0`, two of them correct what a tissue of two machines would have done wrong, and one
changes a default.

## What the binary does at 4.10.0 that it did not at 4.9.0

| | how it is shown |
| --- | --- |
| A node that was lost and comes back is asked again. It was not: a cell that had failed three times waited at the end of a reserve nobody calls in a tissue of two | a test with two real nodes, red before and green now: the node is back in the tissue within the half minute |
| An engine written in Python that stops is started again, and what it wrote is kept. Two runs had lost a cell to this without anybody noticing | read from the stored runs (report §23.13); the watch itself has a unit of its own, and in the last run of §23.17 it started again an engine that exited while the tissue was coming up: once, and which engine is not in what was kept |
| A cell placed on the processor takes no memory of the accelerator | measured: 164 MiB an engine and 1 082 MiB the vision cell before, 0 MiB now; nine cells leave the accelerator at 4,3 of 6 GiB where it was at 5,8 |
| A declared specialist that has not proven itself does not silence a clearly better cell of its family | a test on the rule; **and through the binary on a bank not looked at** (report §23.13): on code the tissue has 13 of 20 and its best cell 13, where it had been six under |
| The tissue says what it is doing on a stream: the cells asked, each one as it answers, the second look, the composing | a test that reads the events off the socket. The answer itself still arrives in one piece |
| Every cell is asked at once for what it learnt, not one after another | — |
| `hecate-node goose` compares the kernel written in Goose with the rules written in Rust on the machine it runs on | 7 068 readings on 4 000 generated rounds, none different |
| An engine of a text cell that does not come up says why: what it wrote is kept and its last lines are in the message | through the binary: a cell started on a model file that is not one prints the engine's own twelve lines (`invalid magic characters … expected 'GGUF'`). Not seen on a board |
| A Jetson is read as a Jetson before `nvidia-smi` is asked, and `--accelerator shared\|none\|auto` says it by hand | a unit on the rule; no board |
| The build for ARM64 is told the C library it may ask for (glibc 2.31) and reads the binary afterwards | the binary of this release asks for 2.30 at most; **it has still never been executed** |
| **The kernel written in Goose is off unless asked for** (`HECATE_GOOSE=on`). It had been on since 4.7.0 | measured: 12,2 µs a reading through its thread against 4,6 µs by the rules in Rust. The holder's rule: Goose only where it is the faster one |

Beside the binary, two programs written in Goose that stand alone, each faster than what it
stands in for: the reader of a run (10 ms against 238 ms of the same count in Python; it
agrees with the summary of the stored runs) and the merger of adapters (21 ms against 1 652 ms
in a process of its own, the same values bit for bit; a process that already has torch merges
with torch, which is then the faster).

## What the runs showed, and did not

- **On a third bank not looked at the tissue is where its best cell is**: 131 of 160 against
  132 (report §23.13). Three banks, three times level. Nothing shows a tissue above its best
  cell on a kind of work several cells share.
- **Replayed on the stored answers, neither weighing the voices nor knowing the kind of the
  question passes the best cell** (§23.16). The tasks are lost where the cells disagree and the
  second look does not bring them together: 31 right of 51 on the last bank, with 44 within
  reach.
- **The vision's point 10 held on the bank it was written for** (§23.17): for none of the
  seven cells that write text is the whole tissue below the tissue without it (sign test,
  p < 0,05). Two runs of the same whole tissue differ by eight tasks (121 and 123 of 160),
  and five of the seven cells move the count no more than that: they have not been shown to
  add anything. The two general cells are what it stands on (110 and 112 without one or the
  other). Without the first, the tissue that is left is of one family and answers nearly
  alone; and the cell on the NPU never proposed in the whole tissue and makes it a third
  slower. Both are faults to work on and neither is corrected in this release.

## Two outside auditors

Asked a second time, each alone and without the project's opinion, what would break the day
a second machine is switched on, both put first that the ARM64 binary has never been
executed. What could be done without a board is in the table above and in
[the guide for the day](../operations/second-node.md); executing the binary is not: this
machine has nothing that runs ARM64 or Linux, and the project runs no gates in the cloud.

The list of what is still owed was put to two outside models, each alone (report §23.15).
What both asked for before a second machine — the reader of runs, a test of a node lost and
found, the kernel off where it is not the faster — is in this release. What both asked for and
is **not** done, because it is the holder's to decide: taking the code of the older design out
of the default binary ([ADR 0282](0282-the-code-of-the-older-design-keep-or-retire.md)).

## What it does not do

- Nothing has run on ARM64 or on two machines. The test of a node lost and found is two nodes
  on one machine, with a network that loses and delays nothing.
- A cell gives way to whoever uses the processor of its machine and does not look at the
  accelerator; the cells of one machine do not coordinate among themselves.
- The answer of a tissue of several cells is not streamed; its steps are.
- Nothing says an action of the action cell is right.
- Errors of the older design's crates, some flags and several keys of the JSON are still in
  Spanish.
- Of the eight techniques of the audit's survey, one is measured in every run, two were
  replayed and not built, and five are not started
  ([the audit, section 6](../audit/technical-audit-2026-11-22.md)).

## The machine

The development machine stopped without warning six times in four days, with hardware errors
of its discrete graphics card in its system log. Every figure of these days comes from it.
