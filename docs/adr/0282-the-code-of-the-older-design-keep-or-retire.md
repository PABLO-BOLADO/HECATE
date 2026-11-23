---
id: "0282"
title: The code of the older design — keep or retire (for the holder to decide)
status: proposed
date: 2026-11-22
round: 104
rules: [R11]
supersedes: null
superseded_by: null
---

# 0282 · The code of the older design: keep or retire

## Why this is written

The holder's word is that there is to be no code a request does not reach, and his word is also
that nothing is deleted without him. Three pieces are still reached by no request to the tissue
(`jev`, `swarm_route`, the epsilon exploration of `expert_profile`), and an outside audit of
2026-11-22 said to retire them first. Looking at them showed they are not three loose modules:
they are part of **one older design**, and the decision is about that design. This record sets
it out. **Nothing is decided here and nothing was removed.**

## What the older design is

Before the vision of 2026-11-20 the project built *one model split in layers across machines*:
a pipeline of nodes, each running some layers, tensors crossing between them. The vision's
point 3 says the opposite in so many words: the tissue is larger "as a whole, not a model
physically split across machines".

| piece | where | lines, about | reached today by |
| --- | --- | --- | --- |
| planning of the split: partition, plan, swarm, growth, halda, MoE sharding, model zoo | `mesh-scheduler` | 9 000 | the commands `plan`, `swarm`, `swarm-sim`, `fine`, `halda`, `moe`, `zoo`; `profile --models-dir` uses a little of it |
| routing among the pieces of a split model | `mesh-router`: `route`, `score_route`, `swarm_route` | 2 000 | `swarm`, `swarm-live` |
| orchestration of a cluster of stages, the client of an outside decision service | `mesh-orchestrator`: `cluster`, `swarm`, `jev` | 3 000 | `orchestrate`, `swarm-live`; **`jev` by nothing** |
| the worker that carries tensors, its transports (TCP, QUIC, UDP), its codec | `mesh-worker-net`: `worker` and the frame plane | 4 000 | `serve` when it is told of a pipeline (since 2026-11-22 a cell starts none) |
| the gRPC data plane in Python | `python/hecate` (not the handlers) | — | `probe`, `bench`, `swarm-live` |
| the single-expert router, its skills, review layer, quality judge, replicated read | `hecate-node`: `ingress.rs`, `ingress/forwarding.rs`, `ingress/review.rs` | 3 000 | a request that names a model, and any request with `--tissue off` |
| epsilon exploration | `mesh-router::expert_profile::Explorador` | 300 | nothing (routing explores by sampling each peer's record) |

Twelve of the twenty commands of the binary belong to it. Its tests are a large share of the
suite: they pass, and they test a product the vision no longer describes.

## What the tissue takes from it, and would keep in any case

- The transports: `--link wifi|bluetooth|mobile|lora` carries a question between cells over
  the transports that were written for tensors.
- The profile of a machine and the fit of a model (`profile`, `check`, `up`).
- The path of a request that names a model on another cell (forwarding), which the chat door
  needs: "any other model name asks for that model, wherever it lives".

## The three options

1. **Keep it as it is.** Nothing breaks. The binary goes on describing itself half as a tissue
   and half as a pipeline; every reader and every audit has to tell the two apart; the suite
   and the gate spend most of their time on the older half.
2. **Retire it.** Remove the commands and the crates' modules of the split model, the worker,
   the gRPC data plane, `jev`, `Explorador`; keep the transports, the profiler, forwarding by
   model name. It is in the history of the repository and in the tags up to `v4.8.1`. It is
   the option the vision's point 3 and the "no dead code" rule point to, and it is a large
   deletion: of the order of twenty thousand lines and their tests, done in steps, each with
   the suite green.
3. **Set it apart.** Move it behind a feature of the build (off by default) or to a crate of
   its own that the node does not depend on. The default binary is the tissue; the older
   design still builds for whoever wants it.

For the single-expert router in particular (the last row of the table) the choice is narrower:
it is what answers `--tissue off` and what forwards a request by model name. Its review layer,
its quality judge and its aggregation by vote are the parts no tissue request reaches.

## What is asked of the holder

Which of the three, for the split-model design; and, separately, whether `--review`,
`--evaluate-quality` and `--skill-aggregate` stay. Until then nothing is removed, and the
three pieces named at the top stay as they are: connecting `jev` would make the node depend on
an outside decision service, and connecting the epsilon exploration would add a second way of
exploring beside the one that runs.
