---
id: 0273
title: The project is measured by what the binary does — R41 and R38 retired, R82 rewritten, the gate split in two
status: accepted
date: 2026-11-19
round: 104
rules: [R38, R41, R82]
supersedes: "0061 (condition A), 0111 (the wording of the thesis)"
superseded_by: null
---

# 0273 · The project is measured by what the binary does

## The decision

The holder asked for the project to be re-centred on its objective and authorised changing
whatever caused the drift (2026-11-19). Four things change:

1. **R41 is retired.** Hardware is no longer parked behind "capacity ≥ 80 %". The second node is
   connected when the short list of defects that would stop two nodes from talking is closed
   (below), by the holder's decision.
2. **R38 is retired.** A release is no longer granted or denied by "+2,00 points of capacity".
   A release says what the binary does now that it did not do before, and how that was measured.
3. **R82 is rewritten.** "The superiority of the tissue is a theorem" is replaced by: *the
   superiority of the tissue is a hypothesis, measured against its best cell on tasks whose
   answers can be checked, and a negative result is published as a negative result.*
4. **The gate is split.** `scripts/gate.sh` answers "does the product work?" and runs on every
   push. `scripts/verify.sh` answers "do the documents tell the truth?" and runs before a release
   tag, or on demand with `HECATE_GATE=full`.

The capacity formula (`scripts/compute-capacity.py`) is no longer the objective of a round. It
stays in the tree as a historical instrument; nothing is gated on it.

## Why: what the audit measured

All figures are from the tree at `v4.3.21` and its history.

| what | at `v4.3.3` (round 85) | at `v4.3.21` (round 103) |
| --- | ---: | ---: |
| capacity | 70,38 | 70,43 |
| steps of the gate | 88 | 197 |
| decision records | 128 | 272 |
| lines added to `crates/` in between | — | 6 767 |
| lines added to `docs/`, `scripts/`, `examples/`, `rounds/` in between | — | 288 070 |

Eighteen rounds moved the figure by 0,05 and put about 2 % of the work into the product. The
causes are in the rules, not in any one round:

- **R41 could not be met.** The condition asks for capacity ≥ 80 %. The ceiling the repository
  itself measured as reachable in software is 71,56 (ADR 0228), and three physical nodes add
  3,33. The condition was a gate that could not open, and it produced a "do not connect" in
  every round while a board sat in its box.
- **The capacity figure barely looks at the tissue.** Of 70,44 points, about 49 are process
  hygiene, counts of `impl` blocks and single-node speed against thresholds, all saturated.
  The evidence of tissue against cell is worth 3,02, of which 3,00 is a tie (11 tasks each way).
- **R82 made the negative result unspeakable.** With superiority declared a theorem and the
  verdict "artefact" forbidden, every adverse measurement had to be read as an instrument that
  lied, and each of those readings produced a rule, a step of the gate and a record.
- **The gate cost 65 minutes per push**, about a dozen of its steps being about the product.

And three things the documents did not say about the product:

- The roles (`Specialist`, `Multipotential`, `Reserve`) were not in the binary. They are now
  (`mesh_router::tissue`, commit `5c10565`).
- The tissue had no way in of its own. It has one now (`/v1/chat/completions`, `hecate-node
  ask`, commit `0a10b43`).
- **The bank the figures came from cannot tell a tissue from a cell.** Sixty of the 140 tasks of
  `examples/judge-tasks.json` have no checkable answer, its comparison accepts containment in
  both directions, and the checkable tasks are easy enough for every cell. "71 tasks solved by no
  cell" was largely a property of the comparison. The bank that replaces it for this question is
  `examples/bank-verifiable.json`, generated from a seed with computed answers.

"The best score is at two cells" is **not** carried over as a limit. It was measured under a
majority vote, where an extra voter can only break a majority. The tissue path does not vote.

## What a round is from now on

One question: **what does the binary do after this round that it did not do before, and how was
it measured through the binary?** A round that only corrects an instrument is not a round; the
correction rides with the product change that needed it.

- New rules are frozen. A rule is added only when a defect of the product recurred and a test
  could not hold it.
- A measurement of the tissue goes through the running nodes (`scripts/measure-tissue.py`), on a
  bank with checkable answers, against the best single cell, with the generations paid and a
  paired test. Scores computed in Python over stored answers do not count as a measurement of
  the product.
- A negative result is a result. It is published with its table, and it decides the next step.

## The milestones, in order

These replace the capacity figure as the statement of where the project is. Each is a thing that
can be run.

| # | milestone | state on 2026-11-19 |
| --- | --- | --- |
| 1 | The tissue can be asked as one thing from any node | done (`0a10b43`) |
| 2 | Roles change who answers; disagreement is composed; no cap on cells | done (`5c10565`), measured below |
| 3 | The tissue beats its best cell on checkable tasks, through the binary | **open — being measured** |
| 4 | One command starts a cell: it detects the hardware and launches its engine | open |
| 5 | Nodes find and trust each other on a real network (discovery, authentication, a dead peer does not stall a request) | open |
| 6 | Every model type the pool declares answers a task inside the tissue (VLM, action, segmentation, concept, remote) | open: declared, never run |
| 7 | Two physical nodes form a tissue and it survives the loss of one | open |
| 8 | Performance: persistent connections, token streaming, batching, the Python sidecars | open |

## What has to be closed before the second node is connected

This is the list that replaces condition A. It is short on purpose, and every item is a defect
found by reading the code, not a score.

1. The mDNS announcement registers the service on `0.0.0.0` and very likely announces no
   address; every test passes `--no-discovery`.
2. `--listen` and the gossip host default to `127.0.0.1`.
3. `/v1/completions` and the chat door have no authentication; gossip is always sent in plain
   HTTP.
4. A dead peer is probed with the 60 s forward timeout, and 32 idle connections stop the node,
   `/health` included.
5. The judge's sidecar path is fixed at compile time; a cross-compiled binary falls back to
   Jaccard in silence.
6. The ARM64 binary on disk predates the two-node fixes and has never been run.

## What this record does not do

- It does not delete the rules, the ledgers or the earlier records: they are the history of how
  the figure was pursued, and `verify.sh` still checks them before a release tag.
- It does not claim that the tissue is superior. Milestone 3 is open.
- It does not repair `verify.sh` against the changes of this round. The documentary gate will
  need its counts and tables brought up to date before the next release tag; that is owed.
