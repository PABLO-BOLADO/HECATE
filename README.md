# HECATE

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Rust 1.89+](https://img.shields.io/badge/rust-1.89%2B%20(%2A--windows--gnu)-000000.svg?logo=rust)](Cargo.toml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B%20%7C%20PyTorch-3776AB.svg?logo=python)](pyproject.toml)
![Local verification](docs/badges/local-verify.svg)

**HECATE adds local AIs together into a larger AI: the tissue.** Every piece of hardware has its
own local AI, fitted to its machine; when they connect they form one larger AI that is asked from
any node, while every node keeps answering locally. The holder's vision, in sixteen points:
[`docs/vision.md`](docs/vision.md).

```text
hecate-node up                                   # this machine becomes a cell
hecate-node ask --node http://host:8080 "…"      # ask the tissue, through any node
hecate-node tissue --node http://host:8080       # what the tissue can be asked for
```

What it is, what it is not and where it stands: [`docs/vision.md`](docs/vision.md). What the
tissue answers against each of its cells, measured through the running nodes:
[`docs/benchmarks/tissue-through-the-binary.md`](docs/benchmarks/tissue-through-the-binary.md).

**How much of that shows today.** The last exam asked through the binary (2026-12-05, one
machine, ten cells, a bank not looked at, asked twice; report §23.143) **FAILED on each of its
three gates, in both askings**. Kind by kind the tissue was one or two tasks under its best cell
in three kinds of eight and level with it in five, each time. On tasks that need two cells it
answered 111 and 112 of 114 of a picture and a sum, which none of its cells alone answered and
the same tissue without the hand-on did not, and 0 of 36 of a learnt fact and a sum, at more
than seven generations a task. Counting kinds alike it was above any one cell (0.894 against
0.433) and gave more right answers for what it spent. That the tissue is above its best cell
in every kind is not shown, and no exam has been asked on two machines.

Control plane in **Rust + Tokio**, data plane in **Python + PyTorch**, contract in
**Protobuf**.

**1867 Rust tests defined (1860 run by default, 7 `#[ignore]`) and 1176 Python tests**, with no
cloud CI: verification is local (`just check`, `scripts/verify.sh`, `pre-push` hook).
Version **4.22.0**, MIT license.

### Measured figures (one machine, release binary)

| Metric | Value | Note |
| --- | --- | --- |
| Compute (192×192 matmul) | **34-37 GFLOPS** | in debug: 0.49 GFLOPS (70× less) |
| Memory bandwidth | **12-20 GB/s** | 32 MiB copy |
| Sequential disk | **1210 MB/s** read | 24 MiB |
| 3-node pipeline, p50 | **0.39 / 0.89 / 2.68 ms** | concurrency 1 / 8 / 32, 0 errors |
| Pipeline throughput | **2 228 / 7 852 / 11 183 rps** | concurrency 1 / 8 / 32 |
| Control plane footprint | **CPU 8.1 % · RAM 0.02 %** | p50 over the whole machine |
| Real engine (`llama.cpp`, Qwen2.5-0.5B) | **1 155.8 ms** p50 for 16 tokens | CPU, 1 stage, `bench-engine` |
| p95 under host load | **1.52×** (control) · **2.47×** (engine, c8) | median of 6 and 4 interleaved pairs; **no maximum-factor guarantee** |

Machine: Core Ultra 7 255H (16 threads), 64 GB, RTX PRO 500 Laptop (6.4 GB), Windows 11.
Every figure carries its method and provenance in
[`docs/benchmarks/`](docs/benchmarks/hardware-real.md); the ones that could not be measured
are marked as blocked, not estimated.

---

## 1. What HECATE is

HECATE is a **pluricellular organism of autonomous local AIs**.

- A **cell** is a node: a machine with its own AI, chosen for the hardware it runs on. `hecate-node
  up` reads the machine, picks the model that fits in the share of memory the cell may take, starts
  the engine and serves. A cell works alone and is a guest on its machine.
- A cell declares a **role**: `specialist:<niche>` answers the tasks of its niche and stays out of
  the rest, `multipotential` answers anything, `reserve` waits until the tissue is short of cells or
  one fails. The role travels in every announcement.
- Cells that know each other form a **tissue**. Asked for the model `hecate` —through the standard
  chat API of any node, or with `hecate-node ask`—, the node recruits by role, every recruited cell
  proposes, agreement is taken as it comes, and disagreement is **composed**: the best-placed cell
  works the question out with every proposal in front of it. Nothing caps the number of cells; the
  width is a budget (`--tissue-width`).
- A cell declares **what it reads** besides text (`--modality vision`). A question about an image
  is put only to the cells that read images, whichever cell was asked
  (`hecate-node ask --image photo.png "…"`); `hecate-node up` makes a cell a vision cell when the
  model has its projector next to it.
- A cell can **answer something that is not text**: the mask of a segmentation, the vector of a
  sentence. The tissue is asked for the kind of answer wanted (`"modalities": ["mask"]`,
  `hecate-node ask --want vector`) and finds the cell that produces it; the answer comes back
  beside the message ([how](docs/operations/handler-cells.md)).
- What the tissue learns is **kept between runs** (`--tissue-memory`) and **shared between its
  cells**: asked through any door, it knows which cell to defer to.
- A **busy** tissue spreads: with `--tissue-spread-after <n>`, beyond `n` requests in hand each
  new one is put to one cell, in turn, and the others stand by to replace it. Asking every cell
  buys agreement and costs capacity; this is the switch between the two. A cell asked alone
  whose engine **doubts** what it wrote (`--tissue-doubt`) is not left alone: the others are
  asked before the tissue answers, and the answer says the cell doubted. With
  `--tissue-doubt-asks nobody` it goes back marked and nobody is asked: an arm **not yet
  measured** (report §23.88). Two more, also off and **not yet measured** (report §23.91):
  `--tissue-weak-voices silent`, a cell checked and established more often wrong than right
  on a kind of question proposes without being a voice when a disagreement is settled; and
  `--tissue-fact-rivals checked`, in a niche of taught facts only a cell checked in that
  niche takes a question from its specialist.
- A caller that does **not read the confidence** of an answer says so (`"logprobs": false`)
  and, asking one model by its name, is answered without the engine being asked for the
  probability of each token: 18.2 tokens a second against 16.0 on one model of a large
  vocabulary (report §23.89). Said of nothing else: asked of the tissue, or saying nothing,
  the request is what it was.
- A cell can be **remote**: a model served by an HTTPS API (`--backend remote`, with the key read
  from an environment variable) is a cell like any other, and the tissue works without it.
- The tissue **learns its cells**: a request that carries the right answer (`referencia`) teaches
  it which cell to defer to when they disagree.
- Asked with `reasoning_effort` (or `hecate-node ask --think`), the cells **work the question
  out** and the message is their conclusion.
- A tissue has a **token** (`--token`): every route asks for it and every cell presents it.

It is not a router with a pool behind it, not an ensemble that votes, and not an orchestrator with a
conductor: any node receives the question and any node can be lost.

**Is the tissue better than its best cell?** That was the hypothesis the project set out to test.
It was measured through the running nodes, with real engines, on tasks whose answers are computed,
with the hypothesis and the rule of decision written before each run. The answer has two parts:

| | measured on this machine, 2026-11-19 |
| --- | --- |
| three small local cells of similar strength | **no.** A pre-declared replication refuted it: 142 of 200 against 146 for the best cell. Over 400 tasks the tissue is about as good as its best cell, at two and a half times the generations; the best cell asked three times does at least as well |
| two small local cells and a stronger one held in reserve | **yes, against the best local cell**: 192 of 200 against 136 (57 tasks won, one lost). The strong cell is asked on 107 of the 200; on the other 93 nothing leaves the machine. Six tasks below the strong cell alone |
| a kind of question or of answer one cell cannot give | pictures, masks and sentence vectors are answered through a text cell that cannot |
| capacity, eight callers | asking every cell, the tissue serves what its slowest cell serves; a busy tissue that spreads serves two to four times that. On one accelerator a second cell buys a second model, not capacity |
| losing a cell | a real cell killed under load: 64 of 64 questions answered, none an error |

Every table, what each does and does not show, and the output of every run:
[`docs/benchmarks/tissue-through-the-binary.md`](docs/benchmarks/tissue-through-the-binary.md).
The earlier figures of this section (a mean score on 140 tasks) came from a bank that cannot tell
a tissue from a cell and from scores computed over stored answers; they are kept in the reports
that published them and are no longer quoted here.

**What has not been done:** nothing has run on a second physical machine; the action cell ran
once (report §23.129, 2026-12-05) and got 0 right of 100 on its made bank of 100 actions, and
the pair (the pool with and without it) is still owed; and what a second machine adds in
capacity, which is what a tissue is for, has not been seen. They are milestones of
[ADR 0273](docs/adr/0273-the-project-is-measured-by-what-the-binary-does.md), which lists the state
of the project as things that can be run.

The sections below describe mechanisms that were built in earlier phases and are still in the tree
(layer pipelines, growth, telomerase). They are described as they were written; the tissue above is
what a node does today when it is asked a question.

Three pillars that reinforce each other:

### Pillar A · Multi-model swarm with redundancy

With enough nodes, the scheduler instantiates **several concurrent pipelines** from
replicated fragments. `redundancy_map` stops being only a safety net: it becomes the
**deployment map**. The same layer lives on several nodes and feeds several pipelines at
once.

With 100 nodes, 10 complete copies of the model are deployed: 10 replicas per layer, 10
times the serving capacity, and any single node can fall and be replaced.

### Pillar B · Growth by adding hardware

A new node does not restart the cluster. The scheduler runs an **expansion protocol** and
decides whether that node:

- becomes a **replica** of a fragment (more redundancy and throughput),
- extends the model with **new layers** (*Growing Transformers*: modular composition on a
  frozen substrate), or
- joins as an **expert** in a *Composition of Experts*, contributing its own AI.

The extension score follows the **FSENNL** framework: it combines the device profile
(VRAM, RAM, NPU, latency) to decide *where* to expand.

### Pillar C · Telomerase

Each node can run an independent local AI. **Telomerase** lets it hand over a **neural
payload** to the swarm: a LoRA adapter trained on its local data, which the swarm merges by
federated averaging and returns applied.

The node keeps its adapter and stays autonomous. The swarm takes in a merged copy that
makes it grow in intelligence **without centralising a single datum**.

```mermaid
flowchart TB
    subgraph SWARM["Swarm · Rust + Tokio"]
        direction LR
        P0["ncm-base#0<br/>gpu → mini → laptop"]
        P1["ncm-base#1<br/>laptop → gpu → mini"]
        P2["ncm-vision#0<br/>seer (expert)"]
        R["redundancy_map<br/>layer 0 → [gpu, laptop]<br/>layer 1 → [gpu, laptop]<br/>..."]
    end

    NEW["🆕 arriving node"] -->|"growth_decision"| D{what does it bring?}
    D -->|"more capacity"| R
    D -->|"high score"| EXT["ExtendDepth<br/>+N layers"]
    D -->|"local AI"| P2
    R -.->|"enables"| P0
    R -.->|"enables"| P1

    subgraph EMBRYO["Data plane · Python + PyTorch"]
        A["ncm-a<br/>local LoRA"] -->|"Extract"| M["FedAvg merge"]
        B["ncm-b<br/>local LoRA"] -->|"Extract"| M
        M -->|"Apply"| A
        M -->|"Apply"| B
    end
```

---

## 2. The biological metaphor and its technical translation

Biology is not decoration here: every term has an exact counterpart in the code.

| Biology | HECATE | What it means technically |
| --- | --- | --- |
| **Telomere** | Local LoRA adapter | A parameter-efficient module on the frozen substrate. Small, replaceable, does not touch the core. |
| **Telomerase** | Federated merge protocol | The enzyme that renews without losing information: `merge_payloads` with sample-weighted averaging. |
| **Neural payload** | `AdapterPayload` | The serialised adapter weights, with `samples` as the merge weight. |
| **Neural growth** | `ExtendDepth` / `AddExpert` | New layers at the end of the pipeline, or a new expert contributing another model. |
| **Plasticity** | `Replicate` | The same function somewhere else: more redundancy and throughput without changing the model. |
| **Shared DNA** | `base_model` of the payload | Two adapters from different models cannot be merged: they are rejected. |
| **Immune rejection** | `TelomeraseError` | An adapter with an incompatible rank or layers is rejected instead of corrupting the model. |
| **Organism** | `SwarmPlan` | The whole body: which node runs which stretch of which copy. |

### The cell, the tissue and the organ

The metaphor goes one level down and one level up. One level down, a node is not a generic worker:
it is a **cell with a profile**. One level up, the set of cells is not a list: it is a **tissue**
with coverage, redundancy and single points of failure.

| Biology | HECATE | What it means technically |
| --- | --- | --- |
| **Cell** | `ExpertProfile` | Four measured dimensions —reasoning, code, debugging, tool use— not one `skill` label. A cell is not "good": it is good **at something**. |
| **Vital signs** | `CellHealth` | CPU, free RAM, free VRAM and temperature, reduced to **one** score. The score is the **minimum** of the margins, not the average: an average hides the one resource that is exhausted. |
| **Homeostasis** | `DimensionPosteriors` | The measured profile is the **prior**, and observations update it per dimension. A cell that starts failing at code drops in code **and only in code**. |
| **Reflex arc** | `CascadaCalibrada` | Turn the raw confidence into an actual error probability with an isotonic curve before comparing it with `alpha`. The threshold comes from the data, not from a hunch — and the raw confidence, measured, was off by 31 points. |
| **Tissue** | `TissueTopology` | Which cell covers which skill, who is **irreplaceable**, and what the cascade policy is. A skill with a single cell flips the cascade from *escalate* to *accept the first*: escalating with no target is choosing a cell that does not exist. |
| **Organ** | `ExpertRouter` + ingress | The function of distributing a request. Real, necessary, and **not** the identity of the organism. |

Each of those pieces is measured in `docs/benchmarks/`: `router-slm.md`, `context-compression.md`,
`conformal-cascade.md`, `calibration.md` and `emergence-four-metrics-v2.md`. The last one is the
honest scoreboard: **coverage met** (+17 tasks), **redundancy partial**, **first-responder met**
(23 answers), **specialisation unmet with a measured ceiling of 37,5 %**. It also records the number
that matters most — the tissue covers 78 tasks and the routing captures 54, so **24 are lost to
choosing badly** — and `docs/operations/road-to-hardware.md` says what is blocked and why.

---

## 3. Operating modes: three states and one transition

The roadmap called these four *modes*. The code has three states and one action, and
[ADR 0023](docs/adr/0023-four-modes-disposition.md) records why the fourth is not a state.

| State | When | What it does | `NodeMode` |
| --- | --- | --- | --- |
| **Autonomous** | One machine working alone with its local AI. | Runs its fragments and does not depend on the swarm. It does **not** train its adapter on its own: `tap_adapter.py` can train from what the node served, and nothing calls it from the node loop yet. | `Standalone` |
| **Swarm** | 2–100 machines on the same LAN. | `N` concurrent pipelines with per-layer replicas; the router picks the cheapest copy per model. | `Cluster { role, peers }` |
| **Degraded** | A node falls with no complete replica. | Reroutes to the replica, splices by layer, or serves `ncm-tiny`. Never stops serving unless no node is left alive. | `Degraded { reason, active_peers }` |

The fourth name is a **transition**, not a state: when hardware is added, `growth_decision` returns a
`GrowthAction` —`Replicate`, `ExtendDepth` or `AddExpert`— and applying it changes **what each node
runs**, not **which state it is in**. A node that grows is `Standalone` or `Cluster` before and
after.

---

## 4. Technical grounding

| Reference | What it contributes to the design |
| --- | --- |
| **Mesh LLM** | Different nodes serve different models at the same time and are routed by the request's `model` field. This is the basis of **Pillar A**: `route_request(model_id, …)` filters pipelines by model instead of mixing them. |
| **PipeBoost / SOLLOL** | Multiple requests are spread across the cluster in parallel. It confirms that concurrency between copies is the right lever, and that per-hop cost must be measured, not assumed. |
| **Growing Transformers** | Modular composition and layer-by-layer expansion on a frozen substrate. It justifies `ExtendDepth`: adding layers without retraining what already works. |
| **Composition of Experts (CoE)** | Many small models together match or beat one monolithic model. It justifies `AddExpert` and the router keeping pipelines of different models. |
| **FSENNL** (Federated Self-Expanding Neural Network Learning) | An extension score combining Fisher information with device profiles to decide **when and where** to expand. HECATE implements the half that is observable from the control plane: `score = w_vram·vram + w_ram·ram + w_npu·npu − w_lat·latency`. |
| **FedAvg / FedMerge** | Federated averaging of weights with layer matching. It justifies `merge_payloads`: each node's weight is its number of local samples. |

Section 6 measures what the design promises; section 9 says what it does **not** promise.

---

## 4.bis The five v4 upgrades

v4 does not change the three-pillar design: **it stresses the three pieces where the
bottleneck was badly solved**. Each upgrade has its research document with the figures, its
provenance, and what remains unmeasured.

| # | Upgrade | Module | Document |
| --- | --- | --- | --- |
| 1 | Transport abstraction and RDMA probe | `mesh-worker-net::transport` | [`docs/deep-research/latency.md`](docs/deep-research/latency.md) |
| 2 | Fine-grained partition (heads + FFN sub-blocks) | `mesh-scheduler::partition` | [`docs/deep-research/decomposition.md`](docs/deep-research/decomposition.md) |
| 3 | MoE sharding with zero traffic between nodes | `mesh-scheduler::moe` | [`docs/deep-research/decomposition.md`](docs/deep-research/decomposition.md) |
| 4 | Modular growth (composition, depth, merge) | `hecate.telomerase.growth` | [`docs/deep-research/growth.md`](docs/deep-research/growth.md) |
| 5 | JEV as the decision plane (System One) | `mesh-orchestrator::jev` | [`docs/deep-research/jev.md`](docs/deep-research/jev.md) |

### What v4 adds, in one table

| Before (v3) | Now (v4) |
| --- | --- |
| gRPC with no alternative | `TransportEngine` with real TCP, an honest RDMA probe and visible degradation |
| Cut by layers | `plan_fine_grained` evaluates layer, attention, and attention+FFN |
| Dense pipeline only | `plan_moe_experts`: replicated trunk, spread experts, 0 bytes per token |
| Telomerase = LoRA + FedAvg | + `compose_experts`, `grow_depth`, `merge_with_nash` |
| Numeric router | + `JevClient` with timeout and deterministic fallback |

### Two new commands

```bash
# Fine-grained partition with its Lyapunov stability test
./target/release/hecate-node fine --topology examples/swarm.json

# MoE expert split (verifies 0 bytes of traffic and per-node balance)
./target/release/hecate-node moe --topology examples/swarm.json --profile olmoe
```

### And a warning that is meant seriously

**RoCEv2 is not implemented.** The trait, the probe and the selection are; the data path is
not. The reason is in `docs/deep-research/latency.md` §4: `libibverbs` does not exist on
Windows and this machine has no NIC with RoCE, so an RDMA engine would be code that neither
compiles nor can be tested. I preferred to leave it out and document the exact route rather
than ship a stub that looks like it works.

The same applies to **JEV**: the client is tested against a local server, but the contract
(`POST /v1/systemone`) comes from the project report and **has not been checked against the
real service**. It is isolated in `build_request` and `parse_decision` so that a schema
change touches nothing else.

---

## 4.ter Plastic allocation: each node gets its model

v4 distributed a given model. That fails when the fleet runs from a 2012 laptop to a
workstation with two GPUs: the big one is underused and the small one chokes. v5 changes the
question from "where do I distribute this model?" to **"which variant belongs to this node,
measured right now?"**.

```text
  real benchmark  →  NodeCapabilityProfile  →  selector  →  ModelVariant  →  loaded module
        │                     │                    │              │
   matmul, memory,      tier + provenance      hard filters    packaged
   disk, network        of every field         + quality       quantisation
   (measured)           (measured/detected)    band            (int4/ternary)
```

| Piece | Module | Document |
| --- | --- | --- |
| Benchmark profiling and tier classification | `mesh-profiler` | [`profiling.md`](docs/data-architecture/profiling.md) |
| Variant catalogue and device-aware selector | `mesh-scheduler::{model_zoo, selector}` | [`model-zoo.md`](docs/data-architecture/model-zoo.md) |
| Yielding resources to the host (degrade / pause) | `mesh-orchestrator::host_guard` | [`host-coexistence.md`](docs/data-architecture/host-coexistence.md) |
| Hardware abstraction and its gaps | — | [`modularity.md`](docs/data-architecture/modularity.md) |
| Versioned catalogue (Rust ↔ Python contract) | `examples/model-zoo.json` | — |

### The same catalogue, three answers

With the reference catalogue and the balanced objective:

| Node | VRAM | Variant | Weight footprint |
| --- | --- | --- | --- |
| Geekom (2× 3080) | 24 GB | `ncm-chat-int8` | 3.50 GB |
| ThinkPad T14 | 6 GB | `ncm-chat-int4` | 1.75 GB |
| Old laptop | 0 GB | `ncm-chat-ternary` | 0.30 GB |

And when the host gets busy, the node yields instead of competing:

```bash
./target/release/hecate-node profile          # real benchmarks + tier
./target/release/hecate-node zoo --task chat  # which variant this node gets
./target/release/hecate-node guard --ramp     # int8 → int4 → ternary → pause → recover
```

### Three things that are not assumed

1. **No number in the profile is a typical value.** Every field carries its origin
   (`measured`/`detected`/`declared`/`absent`), and a declared NPU TOPS is not confused with
   a measured GFLOPS.
2. **No catalogue figure is a promise.** `resident_gb` is computed from the parameters and
   the quantisation, and a variant whose minimums do not cover its footprint is rejected
   when the catalogue loads.
3. **No degradation increases the footprint.** Stepping down is filtered by memory and done
   one step at a time; a ramp test verifies it, because the first version *raised* from
   `int4` to `int8` and the test caught it, not a review.

---

## 5. Architecture: two planes and one contract

```mermaid
flowchart TB
    subgraph CTRL["Control plane · Rust + Tokio"]
        direction LR
        DISC["mesh-discovery<br/>mDNS + NodeProfile"]
        SCHED["mesh-scheduler<br/>plan_swarm + growth"]
        ROUTER["mesh-router<br/>route_request + failover"]
        ORCH["mesh-orchestrator<br/>Swarm + telomerase_round"]
        WORKER["mesh-worker-net<br/>network loop + gRPC clients"]
        NODE["hecate-node<br/>serve · orchestrate · swarm · swarm-sim · swarm-live · bench"]
        DISC --> SCHED --> ROUTER --> ORCH --> WORKER
        NODE -.-> ORCH
    end

    subgraph CONTRACT["Contract · proto/hecate.proto"]
        PB["service DataPlane<br/>Describe · Health · Forward · Profile<br/><br/>service Telomerase<br/>Extract · Merge · Apply · Stats"]
    end

    subgraph DATA["Data plane · Python + PyTorch"]
        direction LR
        TOK["ncm_tokenizer<br/>residual VQ-VAE"]
        FRAG["ncm_transformer<br/>RMSNorm + SDPA + SwiGLU"]
        TEL["telomerase<br/>LoRA + FedAvg"]
        SRV["dataplane<br/>gRPC server"]
        TOK --> SRV
        FRAG --> SRV
        TEL --> SRV
    end

    WORKER ==>|"Forward (critical path)"| PB
    ORCH ==>|"Extract / Merge / Apply (cold path)"| PB
    PB ==> SRV
```

### Division of responsibility

| Layer | Language | What it does | What it does **not** do |
| --- | --- | --- | --- |
| `crates/core/mesh-profiler` | Rust | Profiles the node (GFLOPS, bandwidth, disk, network) with per-field provenance. | Does not measure other nodes. |
| `crates/core/mesh-scheduler` | Rust | `NodeProfile`, `plan_swarm` (N pipelines), `growth_decision`, model zoo and variant selector. | Does not move bytes. |
| `crates/core/mesh-router` | Rust | `route_request` by model, `failover_in_swarm` by redundancy. | Does not run layers. |
| `crates/core/mesh-quality` | Rust | The replaceable judge (`QualityEvaluator`), the 100-task reference bank and the vote normaliser. | Does not claim to measure quality. |
| `crates/core/mesh-orchestrator` | Rust | `Swarm` (plan + telemetry + growth), `telomerase_round` and `host_guard`. | Does no tensor maths. |
| `crates/core/mesh-worker-net` | Rust | Framing, peer pool, `DataPlane` and `Telomerase` clients. | Never runs a fragment. |
| `python/hecate/ncm_*` | Python | Transformer and tokenizer in PyTorch. | Knows nothing about the cluster. |
| `python/hecate/telomerase` | Python | LoRA, federated merge, gRPC service. | Does not decide which nodes take part. |

**Rule of gold:** if something needs to know *who* runs *what*, it lives in Rust. If
something needs to know *how big a tensor is*, it lives in Python.

### Repository layout

```text
HECATE/
├── Cargo.toml                    # workspace: members, single version, lints
├── justfile                      # task surface (just check / audit / build)
├── pyproject.toml                # Python package; the version comes from Cargo.toml
├── CITATION.cff                  # citation metadata
├── CHANGELOG.md                  # Keep a Changelog
├── CONTRIBUTING.md               # branches, commits and PR flow
├── proto/hecate.proto            # single contract (DataPlane + Telomerase)
├── scripts/
│   ├── verify.sh                 # 197 steps: Rust + Python + SCM + docs + lab
│   ├── check_versions.py         # single version (Cargo.toml as the source)
│   ├── check-scaffolding.sh      # policy files and justfile recipes
│   ├── check_docker_lab.py       # lab consistency without Docker
│   ├── emit_quant_fixture.py     # freezes the Python quantizer
│   ├── emit_acceleration_fixture.py # freezes the ADR 0001 policy
│   ├── gen-proto.sh              # regenerates Python stubs
│   └── install-hooks.sh          # pre-push hook
├── docker/                       # behaviour lab (network and failover)
│   ├── docker-compose.yml        # five services, fixed subnet, healthchecks
│   ├── Dockerfile.node           # control plane + data plane
│   ├── Dockerfile.slm            # llama.cpp + Qwen2.5-0.5B-Instruct
│   ├── apply-netem.sh            # delay, partition and cleanup with tc
│   └── test-failover.sh          # seven steps, exits 0 if all pass
├── docs/adr/                     # policy decisions (0001, 0002)
├── crates/
│   ├── core/                     # frozen API for v1.0
│   │   ├── hecate-node/          # CLI (serve, plan, zoo, guard, bench…)
│   │   ├── mesh-proto/           # generated stubs from the .proto
│   │   ├── mesh-discovery/       # mDNS, announces profile and telomerase
│   │   ├── mesh-profiler/        # real node profiling
│   │   ├── mesh-router/          # multi-model routing and failover
│   │   ├── mesh-scheduler/       # plan_swarm, model zoo, selector
│   │   ├── mesh-worker-net/      # network loop
│   │   ├── mesh-quality/         # quality judge + 100-task reference bank
│   │   └── mesh-orchestrator/    # Swarm + telomerase_round + host_guard
│   └── experimental/             # unstable API (empty today, see its README)
├── python/hecate/
│   ├── ncm_tokenizer/            # residual VQ-VAE
│   ├── ncm_transformer/          # NCM fragment
│   ├── telomerase/               # LoRA adapter + federated merge
│   ├── dataplane/                # gRPC service
│   └── mesh/v1/                  # generated stubs
├── docs/
│   ├── architecture.md           # three pillars
│   ├── scm.md                    # core/experimental split and versioning
│   ├── hosting.md                # the PABLO-BOLADO organisation as canonical source
│   ├── audit/                    # concurrency, quantisation, network security
│   ├── benchmarks/               # real hardware and host guarantee
│   └── performance/              # hot paths and locks
├── tests/rust/                   # control plane integration
└── tests/python/                 # data plane and telomerase
```

Documentation: [`docs/architecture.md`](docs/architecture.md) ·
[`docs/growth-protocol.md`](docs/growth-protocol.md) ·
[`docs/telomerase.md`](docs/telomerase.md) ·
[`docs/architecture/ncm-harness.md`](docs/architecture/ncm-harness.md) ·
[`docs/swarm-routing.md`](docs/swarm-routing.md) ·
[`docs/verify.md`](docs/verify.md) · [`docs/targets.md`](docs/targets.md)

Operations: [`docs/operations/sync-workflow.md`](docs/operations/sync-workflow.md) — how the working
tree in OneDrive and the git repository outside it coexist, and what to do when OneDrive replaces
the `.git` pointer.

---

## 6. What the design measures

Measured with `hecate-node swarm-sim` and `bench` on an Intel Core Ultra 7 255H laptop,
data plane on the same machine.

### Can the NCM generate language? No, and it is now measured in both directions

The honest answer is in one line: **the codec no longer loses anything, and the model does not
predict well enough to be a language model.**

An audit ([`docs/audit/ncm-vs-spec.md`](docs/audit/ncm-vs-spec.md)) measured why byte frames could
not work: **98.1 %** of them are unique, and only **1.04 %** of the frames in unseen text had ever
been seen during training. An objective that never repeats cannot be learned.

The unit is now a subword (`python/hecate/ncm_tokenizer/subword.py`, 4096 tokens, 2.29 bytes per
token, **exact** round trip on every document). Because decoding is a table lookup, byte recovery
*is* the head's accuracy. The metric below excludes the space token, because 35.44 % of the corpus
tokens are spaces and predicting space every time scores 34.81 % without learning anything.

Four cells on a **fixed** holdout (`examples/ncm-corpus-split.json`), 30 epochs each, changing one
thing at a time:

| Run | What changes | `top1_sin_espacio` |
| --- | --- | --- |
| **A** frozen fragment, 32 dim, 4 blocks | — (reference) | **10.19 %** |
| **B** trained, same architecture | only `requires_grad` | 9.32 % |
| **C** trained, 20 dim, 1 block, dropout + wd | **architecture** | 9.44 % |
| **D** C + 3 MB of external corpus | **corpus** | **3.72 %** |

**The best number in the whole matrix comes from the random, frozen fragment.** Training the
fragment *hurts* — and on the fixed holdout it hurts more than in the previous attempt: the
memorisation gap climbs to **+9.85 points** while validation goes down. Shrinking the architecture
10× costs three quarters of a point and the regularisation does fix the overfitting (gap **+3.23**)
without saving the accuracy. And adding Wikipedia and Rust to train **collapses** the prediction on
the repository's own documents to a third, stalling there for 30 epochs with the smallest
memorisation gap of the whole matrix and the worst accuracy. All three levers move away from the
15 % gate instead of towards it.

So HECATE is an **LLM orchestrator** and the NCM is a **byte compressor and cheap local predictor**.
The draft head and MHA2MLA of the previous attempt are cancelled — they exist to accelerate a model
that predicts. Decision, discarded alternatives and reopening conditions in
[ADR 0025](docs/adr/0025-ncm-final-decision.md); the curves are in
[`docs/benchmarks/ncm-transformer-small.md`](docs/benchmarks/ncm-transformer-small.md) and the gate
application in [`docs/benchmarks/ncm-transformer-eval-v2.md`](docs/benchmarks/ncm-transformer-eval-v2.md).

### Swarm: replicas per layer against the requested pipelines (3 nodes, 12 layers)

| Pipelines requested | Pipelines built | Minimum replicas | State |
| --- | --- | --- | --- |
| 1 | 1 | 1 | `healthy` |
| 2 | 2 | 2 | `healthy` |
| 3 | 3 | 3 | `healthy` |
| 8 | 3 | 3 | `saturated` (not enough nodes) |

### Growth: decision with 3 nodes and 2 pipelines

| Arriving node | FSENNL score | Decision | Reason |
| --- | --- | --- | --- |
| `old-tablet` (0 GB VRAM, 60 ms) | −2.0 | `Replicate` | Cannot hold a new stretch, but can hold a replica. |
| `beast` (20 GB VRAM, 14 TOPS) | 20.9 | `ExtendDepth` | Capacity to lengthen the model. |
| `seer` (16 GB, telomerase + local AI) | 49.9 | `AddExpert` | Brings different knowledge, not more compute. |

### Full lifecycle (simulated and against real nodes)

```text
start     → 2 pipelines, healthy
kill gpu  → 1 pipeline,  degraded   (the request is still served by the replica)
add seer  → 2 pipelines, degraded   (expert added without restarting)
add tablet→ 3 pipelines, degraded   (replica added)
plan_valid = true
```

### Latency and concurrency (inherited from the hybrid plane)

| Plane | p50 @ 1 | p99 @ 1 | Throughput @ 32 |
| --- | --- | --- | --- |
| Control alone (`--mock`, 3 hops) | 1.17 ms | 1.96 ms | 5 195 rps |
| Hybrid with real PyTorch | 13.11 ms | 18.39 ms | 87.8 rps |

Over 90 % of a request's time is tensor compute: the control plane is not the bottleneck,
which is exactly the point of having it in Rust. Full methodology in
[`docs/benchmarks/methodology.md`](docs/benchmarks/methodology.md).

---

## 7. Quick start guide

### 7.0 A tissue, asked

With the node built (7.1, 7.2), `llama-server` on the machine and a directory of `.gguf` models:

```bash
hecate-node up --models-dir <dir> --token "$TOKEN"            # this machine becomes a cell
hecate-node up --models-dir <dir> --token "$TOKEN" \
    --ingress-seed http://<address of a cell>:8080           # a second cell joins it
hecate-node tissue --node http://<any cell>:8080              # what it can be asked for
hecate-node ask    --node http://<any cell>:8080 "…"          # ask it, as one thing
hecate-node ask    --node http://<any cell>:8080 --stream --image photo.png "…"
```

`up` reads the machine, picks the model that fits, starts the engine and says how fast the cell
generates. Any client of the standard chat API can ask instead of `ask`
(`POST /v1/chat/completions`, `"model": "hecate"`). A small tissue of two local cells and a
remote one, step by step: [`docs/operations/mini-tissue.md`](docs/operations/mini-tissue.md). A
second machine: [`docs/operations/second-node.md`](docs/operations/second-node.md). Cells that
answer a mask or a vector: [`docs/operations/handler-cells.md`](docs/operations/handler-cells.md).

The subsections below start the layer pipeline of earlier phases, which is still in the tree.

### 7.1 Requirements

```bash
# Rust toolchain (control plane)
winget install Rustlang.Rustup
rustup default stable-x86_64-pc-windows-gnu
winget install BrechtSanders.WinLibs.POSIX.MSVCRT   # GNU linker, no Visual Studio
```

```bash
# Python environment (data plane)
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
```

Minimum Rust **1.89** (edition 2024; file locks in the standard library). Data plane
dependencies: `torch>=2.4`, `grpcio>=1.66`, `protobuf>=5.28`, `numpy>=1.26`.

### 7.2 Build and verify

```bash
cargo build --release
./scripts/verify.sh                # 197 steps, Rust + Python + docs
./scripts/install-hooks.sh         # pre-push hook
```

### 7.3 A node with a local AI (telomerase)

```bash
python -m hecate.dataplane \
  --node-id ncm-a --listen 127.0.0.1:50251 \
  --layers 0-5 --model ncm-base \
  --telomerase --adapter-rank 4 \
  --vram-gb 6 --ram-gb 32 --npu-tops 2 --latency-ms 2 \
  --local-model ncm-base
```

The node announces its profile (RPC `Profile`) and exposes `Extract`/`Merge`/`Apply` on the
same port as inference.

### 7.4 Plan the swarm without starting anything

```bash
./target/release/hecate-node swarm --topology examples/swarm.json
```

Returns the pipelines, the redundancy map and the growth decision for every node in
`newcomers`.

### 7.5 Simulate the lifecycle (no network)

```bash
./target/release/hecate-node swarm-sim \
  --topology examples/swarm.json --kill gpu --pipelines 2
```

Every step (`start`, `failover`, `growth`), the resulting state, and whether the final plan
validates.

### 7.6 Lifecycle against real nodes

```bash
# Terminals 1 and 2: two data planes with telomerase (ports 50251 and 50252)
# Terminal 3:
./target/release/hecate-node swarm-live \
  --topology examples/swarm-live.json --merge
```

Discovers profiles over gRPC, plans, integrates the new node and runs one telomerase round:
collects from each node, merges and hands back.

### 7.7 Swarm with real inference

```bash
./target/release/hecate-node orchestrate --topology examples/swarm-live.json --serve
./target/release/hecate-node bench --data-plane http://127.0.0.1:50251 \
  --nodes 3 --layers 12 --requests 400 --concurrency 1,4,8,32 --json
```

### 7.8 Telomerase from Python

```python
from hecate.ncm_transformer.layer_fragment import FragmentConfig, NcmLayerFragment
from hecate.telomerase import LoraConfig, TelomeraseAdapter, merge_payloads

adapter = TelomeraseAdapter(
    NcmLayerFragment(FragmentConfig(layer_start=0, layer_end=1)),
    LoraConfig(rank=4, alpha=8.0),
)
history = adapter.fit_local(local_pairs, epochs=30)  # data that never leaves the node
payload = adapter.extract_local_payload(node_id="node-a", samples=len(local_pairs))
collective = merge_payloads([payload, other_payload])  # FedAvg by samples
adapter.apply_to_swarm(collective)  # adopts the knowledge
```

---

## 8. Local verification (no cloud CI)

This repository **contains no `.github/workflows/`** and does not rely on GitHub Actions,
CircleCI, GitLab CI or Travis. Three reasons:

- **Sovereignty**: the quality bar lives in the repository and runs on your machine.
- **Zero cost**: no CI minutes, no quotas, no runners that change version.
- **Forge independence**: if the project migrates tomorrow, verification stays the same.

And one reason specific to this project: **a hybrid architecture that only verified Python
would leave the most critical code with no net**. The network loop, the swarm scheduler and
the growth protocol are in Rust; the tensors are in Python. Verifying only half would be a
mirage.

```bash
just check     # lint + test of both planes + Docker lab consistency
just audit     # plus: version, scaffolding and verify.sh
./scripts/verify.sh
```

| Step | Command | What it guarantees |
| --- | --- | --- |
| 1 | `ruff check` | No dead imports or suspicious patterns in Python. |
| 2 | `ruff format --check` | Stable formatting. |
| 3 | `mypy` (strict) | Real type contracts in `python/hecate`. |
| 4 | `pytest --cov` | **326 tests** of the data plane and telomerase, coverage ≥ 70 %. |
| 5 | `gen-proto.sh --check` | The Python stubs do not drift from the `.proto`. |
| 6 | `emit_quant_fixture.py --check` | The parity fixture still describes what the quantizer does. |
| 7 | `emit_acceleration_fixture.py --check` | The ADR 0001 acceleration ratio matches on both planes. |
| 8 | `cargo fmt --all --check` | Rust formatting. |
| 9 | `cargo clippy --all-targets -- -D warnings` | `unsafe_code = forbid`, `missing_docs = deny`, `clippy::all = deny`. |
| 10 | `cargo clippy -- -W clippy::pedantic` | No warnings outside the list justified in `Cargo.toml`. |
| 11 | `cargo test --workspace` | **1867 tests**: unit, integration and doctests. |
| 12 | `cargo build --release -p hecate_node` | The binary compiles and links with the GNU linker. |
| 13 | `bench` in debug | The debug binary refuses to measure (and it is checked that it refuses). |
| 14 | `check_versions.py` | The version matches in Cargo.toml, pyproject, CHANGELOG and CITATION. |
| 15 | `check-scaffolding.sh` | Policy files, visibility and `justfile` recipes. |
| 16 | `check_docker_lab.py` | The Docker lab is consistent (syntax, compose, ports, `.dockerignore`). |
| 17 | docs check | `README.md` and `docs/*.md` exist and are not skeletons. |

Step 16 checks the lab **without running it**: this machine has no Docker, so what is
verified is its static consistency, not that the containers start. What remains is declared
in [`docs/benchmarks/docker-lab.md`](docs/benchmarks/docker-lab.md).

Variables: `COVERAGE_MIN`, `SKIP_RUST=1`, `PYTHON=...`, `CARGO=...`. The `pre-push` hook
invokes `verify.sh` and aborts `git push` if anything fails. Full guide in
[`docs/verify.md`](docs/verify.md).

---

## 9. Honest limitations

- **Growth in intelligence is gradual, not instant.** Merging an adapter improves behaviour
  in the direction of the local data; it does not turn a small model into a large one. It
  takes many rounds and representative data.
- **Averaging can make a node worse.** FedAvg does not guarantee that everyone improves: two
  nodes with opposite distributions produce a middle point that can be worse than both
  extremes. Mitigating it needs loss weighting or adapter clustering; neither exists today.
- **Network latency remains the physical limit.** Every hop adds milliseconds; over WiFi the
  tail explodes. Ethernet is a requirement, not a recommendation.
- **Heterogeneity demands precise profiles.** A badly declared `vram_gb` makes the scheduler
  place a stretch that does not fit. The profile can be faked and HECATE does not verify it.
- **`ExtendDepth` does not retrain the substrate.** The scheduler decides *where* to grow;
  the new layers have to be tuned separately.
- **An expert does not replace the base model.** They are pipelines of different models; the
  router does not mix them even when the expert is idle.
- **There is no provenance check in telomerase.** The merge validates *shape*, not
  *quality*: a node could hand over a poisoned adapter. Acceptable on a trusted LAN;
  unacceptable in an open cluster.
- **Failover does not migrate state.** A request in flight whose node falls mid-pipeline is
  lost; the client retries, it does not resume.
- **Load spreading is reactive.** Cost uses the last EWMA, not the immediate state: with very
  short spikes, several requests can pick the same copy before its cost reflects it.

---

## 10. The four-week plan

| Week | Deliverable | Measurable criterion |
| --- | --- | --- |
| **1 · Swarm** | `mesh-discovery` with profile, `plan_swarm` with N pipelines and `redundancy_map`. | 2 concurrent pipelines with 3 nodes; every layer with 2 replicas; deterministic plan. ✅ |
| **2 · Routing and failover** | `route_request` by model, `failover_in_swarm`, orchestrator skeleton. | Killing a node does not stop requests: they are served by the replica of another copy. ✅ |
| **3 · Telomerase** | LoRA, federated merge, gRPC service. | An adapter trained on one node improves another that never saw that data. ✅ |
| **4 · Growth** | `growth_decision` + `apply_growth` + full lifecycle in the orchestrator. | Adding a simulated node produces `Replicate`/`ExtendDepth`/`AddExpert` without restarting; final plan valid. ✅ |

Later milestones: a latency budget in the scheduler, mDNS discovery with automatic
rebalancing, batching in the data plane, loss weighting in the merge, and `io_uring`
transport on Unix.

### What comes next

The four-week plan is complete; what remains lives in [`docs/roadmap.md`](docs/roadmap.md),
which is the **source of truth for numbering**. The current version is **4.22.0** and the next
is **4.23.0**. The gaps, the targets and the three workstreams that follow — peer reputation,
federated adapters wired into the serving path, the hybrid node, and the quality metric that
decides whether any of it helps — are written down, with acceptance criteria, in
[`docs/targets.md`](docs/targets.md).

The known debt that conditions that order —the host guard not wired, the Docker lab not run,
the profiles of the three nodes not measured— is inventoried in
[`docs/audit/residual-2026-10-23.md`](docs/audit/residual-2026-10-23.md).

---

## 11. Artifacts and releases

Every repository *release* ships:

- **NCM checkpoints** (`*.pt`) for `NcmLayerFragment.load()` and `NcmTokenizer.load()`.
- **Example adapters** (`*.adapter`) ready for `apply_to_swarm`.
- **Binaries** of `hecate-node` for Linux/macOS/Windows.
- **Reproducible benchmark results** per
  [`docs/benchmarks/methodology.md`](docs/benchmarks/methodology.md).

Large files are never versioned with the code. This repository's *Releases* section is the
only source of artifacts.

---

## 12. License

MIT — see [`LICENSE`](LICENSE). Copyright (c) 2026 PABLO-BOLADO / HECATE contributors.
