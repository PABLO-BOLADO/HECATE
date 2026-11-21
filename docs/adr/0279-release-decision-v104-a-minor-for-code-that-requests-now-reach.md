---
id: "0279"
title: Release decision of round 104 — a minor, 4.7.0, for code that requests now reach
status: accepted
date: 2026-11-21
round: 104
rules: [R11, R211]
supersedes: null
superseded_by: null
---

# 0279 · Release decision of round 104 — 4.7.0

## The decision

The tree is released as **4.7.0**. It is a minor because the binary does things it did not do at
`v4.6.0`, and nothing it did is broken.

## Why this release exists

The audit of 2026-11-19 listed modules that were written, tested and reached by no request, and
points of the path between cells that were left as they were first written. The holder's word was
that there is to be no dead code. This release is that work: every row below is code a request
now reaches, each with a test through real nodes. **None of it was measured with real engines**,
by the holder's word: the measurements wait until he says.

## What the binary does at 4.7.0 that it did not at 4.6.0

| | how it is shown |
| --- | --- |
| A conversation keeps its cell (`session`; `session_hash`) | test with a family of equal cells |
| A curve from a cell's confidence to its chance of being wrong decides when it doubts (`--tissue-calibration`; `isotonic`) | test with two cells |
| The catalogue lists the cells as experts by niche, each cell's worth by dimension of the question, and the least costly cell among the best (`expert_catalog`, `dimension_posteriors`, `hybrid_policy`) | tests through the node |
| The doubt of a cell uses the cascade's own rule; the reply says the tokens of every answer asked for (`hybrid_policy`) | tests through the node |
| A cell that failed three times in a row is asked last until it answers (`CellFailover`) | test with a cell that fails |
| In a disagreement the best cell is left for another only with head-to-head evidence (`fallback_policy`) | test with two cells |
| `hecate-node profile --models-dir` says what each model would do on the machine before it is loaded and which engine the machine would be given; the plan of a MoE over nodes is audited (`latency_predictor`, `silicon_blocks`, `operator_split`, `backend_selector`, `moe_sharding`) | tests of the command |
| The record of a cell is kept by kind of question as well | test with two cells, each right on one kind |
| A question between two cells crosses a WiFi, a Bluetooth or a mobile link (`--link`, `--prefer-link`) | three tests with two real nodes; the medium is a local socket, not a radio |
| The board of the cell bus is one over the tissue: a node publishes it and takes its peers' | test with two real nodes |
| An answer is cut where the caller says (`stop`), through to the engine | tests of the door and of both engine clients |
| Two cells that speak TLS, and a cell that is a service under TLS, keep the connection: one handshake, not one a question | twenty forwards, at most four handshakes; three questions to a service, one |
| A peer that serves TLS hears the gossip, and every chosen peer is told at once | test with a TLS peer |
| A model that takes long to load does not hold the sidecar's `/health` or its other types | test with a load that is held |

Beside what the binary does: `ingress.rs` went from 7 586 lines to 4 383 and `serve()` from 1 022
to 575, with the code moved as it was.

## What it does not do, said here so that the version does not claim it

- **Nothing above was measured with real cells.** Whether a kept connection, a `stop`, the record
  by kind or the fallback rule change what a tissue of real cells answers, or how fast, is not
  known. The test of coverage (report §23.3) has not been run.
- The links were exercised over a local socket. No radio has carried a question.
- Three pieces are still reached by no request and wait for the holder's word: `jev` (the client
  of an outside decision service), `swarm_route` (routes among the pieces of a split model) and
  the epsilon exploration of `expert_profile` (routing already explores by sampling each peer's
  record).
- No action cell has run and nothing is written in Goose: both are authorised and neither is
  done. Nothing has run on ARM64 or on two machines.
