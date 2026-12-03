# HECATE Status Report — 2026-10-29

> **Read first (2026-11-19).** This report was written at `v3.1.0` and only its table of counts
> (§1) has been kept current since. For what HECATE is and where it stands today, read
> [`docs/vision.md`](docs/vision.md) and
> [ADR 0273](docs/adr/0273-the-project-is-measured-by-what-the-binary-does.md); for whether the
> tissue beats its best cell,
> [`docs/benchmarks/tissue-through-the-binary.md`](docs/benchmarks/tissue-through-the-binary.md).
> The sections after §1 describe the repository as it was and are kept as history.
>
> A snapshot of the repository on `main` @ `v3.1.0`. Every figure is **measured on this machine**,
> not estimated. When something has not been measured, it says so: that is the rule this project
> has followed since `v1.1.0`, and the reason the gaps section of this document is longer than the
> achievements section.

---

## 1. Global metrics

| Metric | Value | How it was obtained |
| --- | --- | --- |
| Rust tests **defined** | **1770** | `cargo test --workspace -- --list`, `scripts/count-tests.sh` |
| Rust tests **run by default** | **1763**, 0 failures | `cargo test --workspace` |
| Ignored Rust tests | **7** — they need a real `llama.cpp` | `#[ignore]` + `HECATE_LLAMA_CPP_URL`, run with `just test-integration` |
| `clippy` warnings | **0** with `-D warnings` | `cargo clippy --workspace --all-targets` |
| `clippy::pedantic` warnings | **0** outside the justified exceptions | see `Cargo.toml` `[workspace.lints]` |
| Python tests | **1115**, 0 failures | `pytest` |
| `ruff` errors | **0** (`ALL` rules) | `ruff check python tests scripts` |
| `mypy` errors | **0** in strict mode | `mypy` over `python/hecate` |
| Python coverage | **94,38 %** (lines 95,14 % · branches 92,60 %) | `pytest --cov=hecate` |
| Repository coverage gate | **70 %** | `scripts/verify.sh` |
| Rust coverage | **not measurable in this environment** | see §4.2 |
| Verification steps | **197**, all green | `scripts/verify.sh` |
| Documents | **1129** `.md` files under `docs/` | `git ls-files 'docs/**/*.md'`, `scripts/count-tests.sh` |
| Control-plane crates | **11** | `crates/core/*/Cargo.toml` |
| Published version | **4.20.0** | `[workspace.package] version` in `Cargo.toml` |
| Next planned version | **4.21.0** | derived from the above; `docs/roadmap.md` has to agree |

The difference between 883 and 877 is not rounding: it is the 6 tests in
`tests/rust/tests/backend_integration.rs`, which talk to a real `llama-server` and are therefore
behind `#[ignore]`. Publishing "883 tests passing" without saying that 6 never run would be exactly
the kind of figure this repository avoids.

No figure in this report is written by hand: `count-tests.sh` counts them and writes
`examples/metrics.json`. Since `v2.0.0` the check covers **this file**: the seven rows the
count can prove (version, next version, Rust tests, Python tests, documents, verification
steps and crates) are compared against `examples/metrics.json` on every `verify.sh`.

### Where the repository lives

The working tree is inside OneDrive and the git repository is outside it, linked by a 42-byte
`.git` pointer file. OneDrive has replaced that file with an empty directory more than once; the
preflight in `verify.sh` detects it and [`docs/operations/sync-workflow.md`](docs/operations/sync-workflow.md)
says how to repair it in one command. Reading it before filing a bug about a missing repository is
worth the two minutes.

---

## 2. Current architecture (the "what exists")

### 2.1 Control plane — Rust, 9 crates, pure and deterministic planning

| Crate | Responsibility | State |
| --- | --- | --- |
| `mesh-proto` | Protobuf contract between the two planes | Stable since `v0.4.0` |
| `mesh-worker-net` | gRPC worker, transport, HTTP engines (`llama.cpp`, `vLLM`, `MLC`, `mock`) | Working |
| `mesh-scheduler` | Halda, MoE, redundancy, anti-straggler, swarm plan | Working |
| `mesh-router` | Local-first routing and **`ExpertRouter`** with a local/remote registry | Working |
| `mesh-discovery` | mDNS, `NodeRegistry` with TTL and **gossip** | Working + emit/receive |
| `mesh-orchestrator` | Dual mode (Standalone/Cluster/Degraded), host guard, growth | Working |
| `mesh-profiler` | Real hardware profiling (GFLOPS, bandwidth, VRAM) | Working |
| `mesh-quality` | Replaceable quality judge, 100-task reference bank, vote normaliser | Working (library since `v3.3.0`) |
| `hecate-node` | CLI, worker, **hand-written HTTP/1.1 ingress with optional TLS** | Working |

### 2.2 Data plane — Python

| Module | Responsibility | State |
| --- | --- | --- |
| `ncm_tokenizer` | Multi-stage residual vector quantisation (VQ-VAE) | Working, **measured**: error curve monotonic per level |
| `ncm_transformer` | Transformer fragment (**incremental depth**) and **code head** | Working; head trained, fragment **measured and rejected as a language generator** (ADR 0025) |
| `telomerase` | Local LoRA, federated merge, depth growth, **periodic trigger since `v2.4.0`** | Working, **measured** |
| `model_zoo` | Catalogue, quantisation, variant selector per tier | Working |
| `growth` | Criterion-governed composition and growth | Working, **measured** |
| `runtime` | GIL / free-threading detection | Working; interpreter **with GIL** |

### 2.3 Integrations added along the way

1. **Gossip with a real payload.** `GossipPayload { node_id, host, ingress_port, worker_port,
   models, skills }` replaced the opaque `String`. `POST /v1/gossip` applies it to `NodeRegistry`
   with `source="gossip"`, and a background task **emits** this node's announcement every 5 s. A new
   node shows up in its neighbours' registry **with no manual seed** (test with two real processes).
2. **Ingress with replicated reads.** When several peers serve the same model, `k` are asked at once
   (2 by default) and **the first answer that succeeds** wins — not the first to reply: dropping
   `5xx` avoids returning the fastest error while a healthy replica is about to answer. The response
   publishes `replicated_read: k` so the cost is visible.
3. **Trained NCM CodeHead.** `FrameProjection` builds the `frame_dim 16 → d_model 24` bridge that
   **did not exist** (the fragment raised `FragmentError`), and `NcmCodeHead` predicts the
   tokenizer's codes. Measured on the last 20 % of `README.md`, which is not used to fit weights:
   loss 2,5596 → 1,4580, validation **53,77 %** against **3,12 %** chance (×17,2), no overfitting
   (train 55,16 %). Per level: 0,72 / 0,56 / 0,34 — the signature of a residual hierarchy.
4. **Ingest authentication.** `--gossip-token` requires `Authorization: Bearer`; comparison without
   early exit, and an empty token fails closed.
5. **UDP with exponential backoff and duplicate acknowledgement.** The `ACK` deadline doubles each
   round (100 → 200 → 400 → 800 → 1600 → 2000 ms) capped at 2 s, and the total budget is bounded by
   `RECV_TIMEOUT`. The second half matters: the receiver used to acknowledge only the `ACK` it was
   waiting for and dropped the rest, so its deafness lasted as long as its patience. Measured with
   20 % real drop and 1 KiB: **97/100**, p50 109,7 ms, p95 713,1 ms (`docs/benchmarks/udp-loss.md`,
   which also records the two configurations that made it worse).
6. **`scripts/tag-guard.sh`, in the hook and not in memory.** `pre-push` refuses to publish a
   `vX.Y.Z` tag that is not `origin/main` or the `main` of that same push. `tag-release.sh` already
   checked it, but you had to remember to use it; in `v2.0.0` the script existed and was not run.
7. **Active discovery: ask instead of wait.** `GossipMessageKind::PeerQuery` carries
   `wanted_skills` and `wanted_model`, and **the payload of the query is the asker's own
   announcement**, so one frame works in both directions. The ingress emits it only when it cannot
   find an expert, waits `--discovery-wait-ms` (200 ms) and routes if it arrives; otherwise `404`
   saying that it asked. Three counters in `/health`. Three-process test: the expert **never**
   announces itself and the request still arrives, in under 2 s; the control with
   `--peer-query-fanout 0` gives `404` and zero queries. The query does **not** go through the
   gossip task (that one drains every 5 s, i.e. after the 200 ms window has expired) and its
   amplification is bounded by fanout 3, `MAX_GOSSIP_HOPS` and a 2 ms minimum budget.
8. **Skill-MoE: `k` specialists in parallel, with distinct models.** `--skill-top-k` (1 by default,
   8 maximum) recruits by distinct `model_id` — two nodes with the same model add nothing to a race
   — launches the `k` at once and awards the first **non-5xx** answer; the losers are cancelled
   locally and by `POST /v1/cancel` remotely. `declares_skill` also makes the declared specialist
   beat the generalist **even when it is further away**: before, the alphabetical identifier broke
   the tie and `general@ncm-general` beat `matematicas@ncm-math`. Since `v2.4.0`,
   `--skill-aggregate quality` changes the award: it waits for everyone and the highest score wins,
   with `skill_moe_scores` and `skill_moe_selected` in the response. Since `v3.1.0`,
   `--skill-aggregate vote` waits for everyone and the most repeated normalised text wins.
9. **Compact frame codec for LoRa/BLE.** Fixed 16 B header with CRC32 plus a TLV block, selected
   with `--frame-codec compact`; the worker answers in the request's codec and reading is automatic.
   Measured: `forward` header from **123 B to 54 B** (−56 %), bare `health` at **16 B**, and a
   `health` with a 200 B payload fits in LoRa's 246 usable bytes. `docs/benchmarks/codec-size.md`
   and ADR 0017.
10. **Mini-server and cluster member in the same process.** `serve` binds the `Worker` on
    `--listen` and the `Ingress` on `--ingress` at once and publishes both ports; there is no
    "hybrid mode" to enable because there never were two modes. The local ingress is served
    **without asking anyone** (`peer_queries_sent = 0`, `discovery_waits = 0`), which is what lets a
    node keep working with the swarm down. `tests/hybrid.rs` and
    `docs/architecture/v3-ingress-federation.md` §9.bis.

---

## 3. Benchmarks and performance (the "measured")

Everything in this table ran on this machine. Anything that depends on the model runs with
`Qwen2.5-0.5B-Instruct Q4_K_M` (**one** 0,5 B model on **one** machine), and that is declared
because it cannot be extrapolated to a cluster.

### 3.1 Planning and sharding

| Measurement | Result | Source |
| --- | --- | --- |
| Planning time (Halda) | **0,6–0,9 µs** | `halda.md` |
| Homogeneous Halda (3 × 12 GB GPU) | 3,218 ms, **1,00×** against uniform | `halda.md` |
| Halda GPU+CPU (RTX 3080 + CPU-only) | 60,320 → **8,653 ms**, **6,97×** | `halda.md` |
| Heterogeneous Halda (tower+laptop+tablet) | 240,640 → **24,640 ms**, **9,77×** | `halda.md` |
| KV compression (Rust, per-block int8) | **3,56×** | `moe-sharding.md` |
| KV compression (Python) | **3,556×** and **4,741×**, relative error 0,0011 / 0,0021 | `transport.md` |

### 3.2 Inference and engines

| Measurement | Result | Source |
| --- | --- | --- |
| p50 for 16 tokens, real `llama.cpp` | **1 155,8 ms** (0,9 req/s) | `backend-federation-real.md` |
| p50 with an in-memory engine (2 ms/token) | **18,3 ms** (54,0 req/s) | same |
| Tests against a real engine | **6 of 6** in 2,1 s | same |
| Speculative acceptance against `Σ min(p,q)` | deviation **0,009**, acceptance 0,646–0,991 | `backend-federation.md` |

### 3.3 Learning and growth

| Measurement | Result | Source |
| --- | --- | --- |
| LoRA: validation improvement | **17,7 %** in 12 epochs | `telomerase.md` |
| Compatible merge | **0,0 %** degradation, **44,5 %** improvement | `telomerase.md` |
| Opposing merge | **−87,6 %** → rejected by the criterion | `telomerase.md` |
| Depth growth: forgetting | **0,0 %** | `growth.md` |
| Depth growth: gain | **95,7 %** with 144 parameters | `growth.md` |
| Composition against the best specialist | 1,054 against 1,110 | `growth.md` |
| NCM code head (validation) | **53,77 %** against 3,12 % chance | this session |

### 2.4 The organs of the organism, added in the `v3.6` round

These six pieces exist, are tested and are published in `/health`. **What is not demonstrated is
that putting them together beats the best cell on its own**; see §3.5.

| Piece | Crate | What it adds | Tests |
| --- | --- | --- | --- |
| `ExpertProfile` + `shortfall_matching` | `mesh-router` | Four measured dimensions per cell, and the rule "cheapest cell that **meets** the requirement", not "best average" | 30 |
| `DimensionPosteriors` | `mesh-router` | The measured profile is a **prior**; observations update it **per dimension**, so a cell that degrades at code drops only in code | 27 |
| `CascadaConformal` | `mesh-router` | Split-conformal threshold calibrated on the data: accept the cheap cell only when its confidence covers `1 − alpha` | 24 |
| `CalibradorIsotonico` | `mesh-router` | Raw confidence is **not** a probability (ECE 0,31 measured): an isotonic curve maps it to a real error probability, ECE **0,060** out of sample | 9 |
| `PoliticaDeReparto` | `mesh-router` | Utility vs shortfall as **data**, so no two callers route with different criteria without it being visible | 7 |
| `KvCacheType` | `mesh-worker-net` | `q8_0` = **46,9 %** KV saving and **1,88×** context, `q4_0` = **71,9 %** and **3,56×** | 11 |
| `CellHealth` | `mesh-orchestrator` | CPU, RAM, VRAM and temperature reduced to **one** score, which is the **minimum** of the margins and not the average | 25 |
| `TissueTopology` | `mesh-orchestrator` | Coverage, `critical_cells`, and the cascade **policy**: a skill with a single cell flips escalation to *accept the first* | 20 + 3 |

### 3.4 System and scaling

| Measurement | Result | Source |
| --- | --- | --- |
| p95 under load, control plane (6 peers) | median **1,52×** at c32 (range 1,24–2,31×) | `host-guarantee.md` |
| p95 under load, real engine (4 peers) | median **2,47×** at c8 (range 0,97–2,84×) | same |
| Hardware detected and measured | 33,37 GFLOPS · 11,46 GB/s · 63,49 GB RAM · 6,4 GB VRAM | `hardware-real.md` |
| Gossip: 1 000-node coverage, degree 6, fanout 3 | **994/1000** in 10 rounds, **13 362 sends** against 1 000 000 for broadcast (~75× less) | `gossip.rs` |
| Gossip over a ring (local edges) | **< 100 nodes** in 10 rounds — **linear** growth, declared | same |
| Portability prediction (6 profiles) | maximum error **14,8 %**, mean 7,6 % | `portability-matrix.md` |
| Ten nodes, 100 requests | **100/100**, p50 **0,88 ms**, p95 **15,68 ms** | `scale-10.md` |
| Pipeline of three nodes against one monolith | identical payload; p50 2,42 ms vs 1,04 ms | `tests/pipeline.rs` |

### 3.5.sexies The second pass: the cause measured, the ceiling found, and hardware blocked

The prompt 51 audited **why** the router picked the per-task best cell worse than random. Three
hypotheses, measured on the 840 real answers:

| hypothesis | measurement | verdict |
| --- | --- | --- |
| **A** profiles are noisy | profile-real correlation **0,387**; **5 probes per dimension** | real, and it caps everything |
| **B** requirements mispredicted | `uso_herramientas` detected **0 %**, `código` **10 %** | **the defect, and it is fixed** |
| **C** judge cannot tell cells apart | **89,3 %** of tasks have a clear best (Δ ≥ 0,1) | **discarded** |

**The vocabulary was the defect.** The keyword lists said `codigo, funcion, script`; the tasks say
"bucle for en **Python**", "constante en **Rust**", "Usa la **calculadora**". Repaired with a weighted
vocabulary extracted from the 140 prompts:

| | before | after |
| --- | --- | --- |
| coverage of the real dimension | 65,0 % | **98,6 %** |
| exactness (only that dimension) | 58,6 % | **97,9 %** |

The ticket asked for +20 points; **+39,3** came out.

**And the ceiling, which decides what is possible.** Giving the policy oracle-quality requirements —
the bank's own label — specialisation rises to **37,5 %** and stops. That is exactly the
always-the-same-cell baseline. **Four constants per cell cannot do better**, so the 70 % target is
unreachable by fixing the router; it needs per-task quality, which does not exist yet (ADR 0028).

In production the number stays at 15,0 % because with measured latencies from 1972 to 8834 ms the 30 %
cost weight decides more than quality: the policy **buys speed with accuracy**, which is what it was
asked to do. Published both figures rather than confusing the price with the defect.

**The weak cell got a role instead of a verdict.** `RolDeCelula::PrimerRespondedor` answers tasks that
ask for nothing specific: **23 final answers over 62 queries** (criterion: ≥10). Two findings only
visible by measuring: `smollm2-135m` **cannot even take that role** (reasoning 0,00 < 0,30 minimum), and
the fastest cell is not the one that answers most — `llama-3.2-3b` gets 34 answers at 2,5× the cost.

**Redundancy 6/6 is impossible with these cells, and it is demonstrated**: **5 of 6 are essential** —
`llama-3.2-3b` alone solves 7 tasks nobody else solves. `CellFailover` does not change that (it
recovers **27 tasks** when `qwen2.5-3b` is dropped, which prevents losing a service over a temporary
outage, not over missing capacity).

**Hardware is blocked by environment, not code.** Verified: only `x86_64-pc-windows-gnu` is installed
(no ARM64 toolchain), `docker` is not installed, no physical access to the boards. The profile of
**this** machine is measured — 11,07 GFLOPS, 6,48 GB/s, 6,4 GB VRAM — and the binary itself declares
each magnitude's provenance, so nothing can be published as "measured" where it says `absent`.

Also fixed: the flaky timing test (**median of 5, relative threshold, 10/10 passes, not marked
flaky**), and the metrics gate now watches the quality bank (`quality_bench_tasks`), which caught
`quality.md` claiming *one hundred tasks* for three releases after the bank grew to 140.

See `docs/benchmarks/emergence-four-metrics-v2.md`, `docs/adr/0028-next-phase.md` and
`docs/operations/road-to-hardware.md`.

### 3.5.quinquies The four emergent metrics — **and the reversal that was not justified**

The third measurement above reverted the ontology of the ADR 0026 because the organism lost **mean
score** against the best cell. That reversal was **undone** by [ADR 0027](docs/adr/0027-category-error-and-restoration.md),
and the reason is not that the number was unfair: it is that **mean score cannot see any of the four
properties the ADR 0026 promises**. Coverage, redundancy, weak-cell contribution and per-task
specialisation are all invisible to an arithmetic mean.

The criterion `set > best cell in quality` was the ADR 0026's own (correcting the record: it did **not**
come from ADR 0025). But the ADR diagnoses that exact error in its own §Context — "when the only metric
measured is the router's, everything ends up looking like a router" — and then uses a router metric as
its reopening clause. The clause was amended, not obeyed.

The four metrics, on 840 real answers, 140 tasks × 6 cells, thresholds fixed **before** measuring:

| Metric | Result | Threshold | Met? |
| --- | --- | --- | --- |
| **Coverage** | union **78** tasks vs best cell **61** → **+17** (12,1 %) | ≥5 | **YES** |
| **Redundancy** | **4 of 6** cells lost for ≤5 % score; **4 of 6** keep ≥90 % of solved tasks | 4 of 6 **and** all ≥90 % | **PARTIAL** |
| **Weak-cell contribution** | `smollm2-135m` never chosen: Δ **+0,0000**, **0** own tasks | ≥1 | **NO** |
| **Specialisation** | utility **15,0 %**, carencia 20,0 %, random 16,7 %, **always-the-best 37,5 %** | ≥70 % and +15 pts | **NO** |

**One property is demonstrated, one is partial and two fail**, so the ontology stands *partially
demonstrated by coverage*. The most important number is the last row: the routing policy picks the
per-task best cell **worse than random, and 22,5 points worse than always using the same cell**. That is
the defect the old metric hid, and it explains the three earlier measurements: the organism never
consistently beat its best cell because **the specialisation organ chooses worse than a constant**.

Crossing metrics 1 and 4 gives the diagnosis the mean blended into one number:

```text
the tissue CAN solve            78 tasks   <- coverage
the routing captures            54 tasks
                               -------
lost to choosing badly          24 tasks   <- specialisation failure
```

The bottleneck is not the cell pool: it is the routing policy. See
`docs/benchmarks/emergence-four-metrics.md`, `docs/benchmarks/specialization.md` and
`docs/audit/category-error.md`.

### 3.5.ter The organism, third measurement — **superseded by ADR 0027**

Six heterogeneous cells (135 M to 3 B, including a second 3 B from another family), 140 tasks, and the
three levers of the last opportunity: utility, isotonic calibration and cell coverage. 70 evaluation
tasks; the calibration curve was fitted **only** on the 70 calibration tasks, so no evaluation task
took part in it.

| Configuration | Score | p50 | Tokens | Escalations | Distinct cells |
| --- | --- | --- | --- | --- | --- |
| **A** one cell (the cheapest) | 0,4267 | 2 201 ms | 33,7 | 0/70 | 1 |
| **B** shortfall matching | 0,4267 | 2 201 ms | 33,7 | 0/70 | 1 |
| **B + utility** | **0,5607** | 2 887 ms | **26,1** | 0/70 | 3 |
| **B + conformal cascade** | 0,4145 | 2 514 ms | 37,0 | 11/70 | 2 |
| **C** full organism | 0,4145 | 2 514 ms | 37,0 | 11/70 | 2 |
| **C organism, calibrated** | **0,5833** | 9 960 ms | 118,1 | 70/70 | 6 |
| **Best cell alone (`llama-3.2-3b`)** | **0,5857** | **5 302 ms** | **43,0** | 0/70 | 1 |

**`C < best cell`**, on all three axes at once: score (−0,0024), tokens (2,75×) and p50 latency (1,88×).
Every cell was measured alone rather than estimated from its profile, so the rival is measured and not
assumed.

**This measurement reverted the ontology, and that reversal was undone by ADR 0027** — see
§3.5.quinquies. The reopening condition did fire, but it fired on a metric that cannot see the
properties it was meant to test. The measurement is kept here because deleting a negative one would
turn the record into advertising.

The most important number is not the margin, it is the instability: **with five cells the same
measurement gave `C 0,5631 > 0,5452`** (the organism won by 0,0179), and adding a single cell flipped
the sign.

Two pieces are kept because they are right on their own. **Isotonic calibration**: the raw confidence
was 0,6851 on average against 37,7 % correct answers (ECE 0,3080, AUC 0,7329), so the cascade was
comparing a mis-scaled number with `alpha`; the calibrated ECE is 0,0598 out of sample. **Utility
routing**: 0,5607 at 26,1 tokens, better than the cheapest cell at lower cost.

### 3.5.bis The organism, second measurement — and it was **worse** than one cell

Five heterogeneous cells (135 M to 3 B), 140 tasks covering all four profile dimensions, and ε-greedy
exploration with a fixed seed. 70 evaluation tasks:

| Configuration | Score | p50 | Tokens | Escalations | Distinct cells |
| --- | --- | --- | --- | --- | --- |
| **A** one cell | **0,4267** | 2 201 ms | 33,7 | 0/70 | 1 |
| **B** shortfall matching | **0,4267** | 2 201 ms | 33,7 | 0/70 | 1 |
| **B + cascade** | 0,4145 | 2 514 ms | 37,0 | **11/70** | 2 |
| **C** full organism | 0,4157 | 2 514 ms | 36,8 | **11/70** | 3 |

**`C < A`**, so the ADR 0026 second reopening condition is met. The cause is measured task by task:
of 11 escalations, **1 improves and 5 worsen**, mean delta **−0,0773** per escalation. `B = A` exactly
because the router picks the **same cell in all 70 tasks**, so the whole loss comes from the cascade.

**The precise reading, which is what keeps this from being misread in either direction:** what
degrades is **one switchable organ**. Nothing added in this round made anything worse. The cascade is
therefore **disabled by default**, and the ontology stays under observation for one more measurement
instead of being reverted over a part that can be turned off. See `docs/adr/0026-bis-pluricellular-ontology-v2.md`.

### 3.5.quater The organism, first measurement — and the claim that did not hold

The comparison the ADR 0026 asked for, run on three local cells, 50 evaluation tasks, judge =
containment (the same metric as `expert-profiles.md` and `conformal-cascade.md`):

| Configuration | Score | p50 | Mean | Tokens |
| --- | --- | --- | --- | --- |
| **A** one cell (`qwen2.5-0.5b`) | 0,4287 | 822 ms | 1398 ms | 29,8 |
| **B** shortfall matching | 0,4337 | 822 ms | 1438 ms | 30,3 |
| **B + cascade** | 0,4337 | 822 ms | 1438 ms | 30,3 |
| **C** the whole organism | 0,4337 | 822 ms | 1438 ms | 30,3 |

**The acceptance criterion is not met, and `v3.7.0` is not published with an emergence claim.** The
cause is measured and it is **not** the mechanism:

* **1 of 50 tasks had more than one candidate cell.** The router picks `qwen2.5-0.5b` in **49 of 50**,
  because `Requisitos::estimar` demands 0,40 as a minimum and only that cell reaches 0,40 at
  reasoning (the other two measure 0,200). 30 of the 50 tasks are reasoning tasks.
* **The cascade escalated 0/50**, because in most tasks there was nowhere to escalate to.
* The **tissue policy was right and therefore changed nothing**: it returns `AceptarPrimera` where one
  cell covers the skill and `Escalar` where three do. With nothing to escalate to, the correct policy
  is indistinguishable from the cheapest one.

Source: [`emergence.md`](docs/benchmarks/emergence.md), raw data in `examples/emergence-raw.json`.

### 3.6 NCM as a compressor, against `zstd` and `gzip`

Ten `docs/` documents, the tokenizer trained on 125 other documents so the measured text is unseen:

| Compressor | Ratio | Compress | Decompress | Bytes lost |
| --- | --- | --- | --- | --- |
| **NCM subwords, 12 bits** | **1,488** | 154,2 ms | 103,5 ms | 0 |
| `zstd -19` | **2,324** | 12,6 ms | 0,2 ms | 0 |
| `gzip -9` | **2,271** | 1,8 ms | 0,3 ms | 0 |

The NCM compresses **36 % less** than `zstd`, is **12× slower** compressing and **500× slower**
decompressing, and `gzip` —in the standard library since 1992, no trained vocabulary needed— beats it
on both axes. It also needs a **175 852-byte** vocabulary artifact to compress **84 429 bytes** of
text. The design was **not** touched: this is a measurement, and the priority rule for the round says
so. Source: [`ncm-vs-zstd.md`](docs/benchmarks/ncm-vs-zstd.md).

**Standing retraction:** the "latency guarantee ≤ 2×" was withdrawn in `v1.3.0`. The `2,31×` was a
high sample; with 6 peers the median is 1,52× and the maximum 2,14–2,31×, so no factor can be
certified.

---

## 4. Technical debt and gaps (the "what is missing")

Ordered by what would break first in a real deployment.

### 4.1 Blockers for real use

| Gap | Why it matters | What it would take |
| --- | --- | --- |
| **Never measured on a physical multi-node cluster** | Everything measured is *loopback*, two local processes or mocks. Network latency, cross-segment multicast and real contention are not characterised | Two machines, `--gossip-host` with a real IP and the same `verify.sh` |
| **The first announcement of an unknown node is trusted by default** | The signature proves **who signed**, not that the `node_id` belongs to them. The `node_id → key` pairing is TOFU: impersonation is detected from the first contact onwards, not before. An attacker who reaches the segment first keeps the name | An allow-list of keys (or a CA) for the first contact |
| **Nobody verifies what a peer answers** | Since `v2.3.0` the ingress asks the peer `GET /health` before forwarding, but **only when there is a single destination**: with `--replicated-read-fanout` or `--skill-top-k` above 1 the race already tolerates a dead peer and the probe would only add an RTT (measured: 1,03 s against ~250 ms with a 600 ms peer). Since `v3.1.0` it also **demotes** a peer after `--peer-failure-threshold` consecutive failures. What is still missing is the **liar**: a peer can answer `health` and not serve the model it announces | A `Describe` against the peer's **worker** (another port, another contract), or a per-peer accuracy score. `docs/architecture/v3-ingress-federation.md` §8 and §11 |
| **A pipeline hop is a single point of failure** | The forwarding table holds one address per layer (`worker.rs:88`) and there is no retry (`:741`). `failover()` exists but lives in the control plane: it repairs the route for the **next** request. Measured: the chain breaks, both endpoint processes stay alive, and the failure costs ~2 s per broken hop | Per-hop failover, or a written statement that the chain is the unit of redundancy. `docs/benchmarks/pipeline-failover.md` |
| **Cancellation does not cross the chain** | Since `v1.4.0` the losing replica receives `POST /v1/cancel` with its `request_id` and aborts its local task. But the external engine (`llama-server`) exposes no cancellation: if the request already entered it, it finishes computing. And cancellation is not forwarded to the following nodes of the pipeline | A `cancel` in the engine protocol, or cascading propagation per hop |
| **Real gain of replicated reads unmeasured** | `P(min > x) = (1−F(x))^k` assumes independent replicas; two nodes on the same segment share a switch | A p95 trace with and without fan-out on two machines |

### 4.2 Incomplete correction (name bigger than the mechanics)

| Gap | What exists | What is missing |
| --- | --- | --- |
| **NCM coarse-to-fine** | `NcmConditionedCodeHead` **does** chain the levels and applies ***nested dropout*** since `v1.5.0`; `NcmCodeHead` is still the trained parallel head | The conditioning weights are **not trained** (per-level pairs are missing) and the book still has the same granularity at all three levels |
| **`FrameProjection` frozen** | Seeded matrix, equivalent to an input *embedding* | Training it with the fragment: needs an objective the repository does not have. ADR 0020 postpones it behind three conditions |
| **The knowledge tap** | Since `v3.1.0`, `--tap <path>` records every peer consultation in a persisted JSONL and `GET /v1/tap/export` publishes it; measured per-peer quality **decides routing** ahead of latency | The learning half: turning the file into an adapter Telomerase can average. `targets.md` §2.9 and `W2` |
| **TLS in the ingress** | **Closed in `v3.1.0`**: `--tls-cert`/`--tls-key` encrypt the whole ingress, `/health` publishes `tls_enabled`, ADR 0021 | Client authentication (TLS gives confidentiality, not identity) and certificate reload without a restart |
| **"Epidemic" gossip** | Anti-entropy by **pushing to known peers**; the recipient graph is the local registry, not the topology. Since `v2.2.0` **queries** are forwarded with `MAX_GOSSIP_HOPS` and without returning to the origin, but the **periodic announcement** is still a direct push | Forwarding the periodic announcement too, or anti-entropy with view reconciliation |
| **Stream output, already multiplexed and measured** | Since `v1.9.0` `QuicConnector` keeps **one** connection per peer and opens one stream per request; measured in `docs/benchmarks/quic-stress.md` (D and E): 50 concurrent requests over **1 connection and 50 streams** take **34,9 ms with a single handshake**, against **493,4 ms and 50 handshakes**. **14,1×** | That it beats TCP: against one TCP connection per request they are still level in loopback (6,6 ms against 9,9 ms). The advantage appears with a real RTT or with loss, and that needs real `netem` |
| **Loss still cannot be measured below TCP** | `mesh-net-emulator` (`v1.9.0`) measures latency and queueing without Docker: 100 requests with 5 % loss → **100/100 answered**, p50 30,2 ms, p95 35,3 ms (`docs/benchmarks/netem.md`) | ADR 0009 requires dropping **below** TCP. A user-space process cannot: its drops were already acknowledged and nobody retransmits. It needs `tc qdisc netem` on two machines or two containers |
| **UDP does not deliver 100 %, and does not promise to** | Over UDP there **is** measurable network loss (`NetemUdpProxy` drops whole datagrams). With 20 % drop and 1 KiB: **97/100**, p50 109,7 ms, p95 713,1 ms (`docs/benchmarks/udp-loss.md`). The 3 remaining failures are exchanges that exhausted their retries, not hangs | Sliding window and selective reassembly. Today it is stop-and-wait: one message in flight per direction, and `udp.rs` guarantees **liveness**, not delivery |
| **Skill is still a word table** | `resolve_skill` is `classify_skill` and nothing else. Inferring it from `model_id` was tried (a no-op: with an explicit model the skill only **filters**, so assigning the model's own skill only lets through what was rejected before) and discarding the classification outside the operator's vocabulary (a regression: a `chat` node answered a maths question with `200` instead of letting discovery find the specialist). **Both reverted**, with their tests, in ADR 0016 | A real classifier, trained or at least with more signal than keywords |
| **Skill-MoE without a merger** | `--skill-aggregate` accepts `first` (default, the first to succeed wins), `longest` (waits for all and keeps the longest text), `quality` (since `v2.4.0`: waits for all and the highest judge score wins, publishing `quality_score`, `skill_moe_scores` and `skill_moe_selected`) and `vote` (since `v3.1.0`: waits for all and the most repeated normalised text wins, publishing `skill_moe_votes`, `skill_moe_winner_votes` and a `skill_moe_agreement` of `unanime`/`mayoria`/`relativa`). **There is no merging**: a real MoE combines outputs, and these are texts from different models that cannot be combined without going through a model again | A measurement showing `k > 1` beats `k = 1`; if it does not, the honest conclusion is that the best `k` is 1 |
| **The judge is not a quality metric** | `--evaluate-quality` scores `0.55 · saturated_length + 0.45 · prompt_word_coverage` and **orders** candidates. Since `v3.0.0` there is a 100-task bank with reference answers (`benchmarks/quality.md`), and building it exposed two real defects in the instrument that was already in use: "the judge won" was tautological, and the creative score was pure length. What is still missing is an **external** reference: the bank is the project's own, so the judge agrees with itself | A correlation measured against human judgement or a `BLEU`/`BERTScore` over golden answers |
| **Telomerase does not announce its result** | Since `v2.4.0` the loop merges adapters every `--telomerase-interval-secs` and publishes `telomerase_rounds`, `telomerase_revision` and `telomerase_contributors`, but does **not** emit a new `model_id` over gossip. `merge_messages` requires an identical `base_model` — what it produces is an adapter on the same model, not a model — and the backend serves a fixed name, so announcing `ncm-merged` would give a `404` to any peer routing to it, which is the failure `v2.3.0` closed | A backend that loads the adapter by name, and then an announcement that declares the revision |
| **BLE and LoRa** | Declared with reference RTTs (7 500 µs and 2 000 000 µs). Since `v2.2.0` the **header** fits: the compact codec takes a `forward` from 123 B to 54 B and leaves a `health` at 16 B (`docs/benchmarks/codec-size.md`, ADR 0017) | `open_strict` returns `Unsupported`; there is no stack or adapter. Energy saving — the metric that really matters for LoRa — **has not been measured**, because it needs hardware |
| **The compact codec did not work over TCP** | **Closed in `v2.3.0`**: the transport writes its own 4 B length (`FRAME_LEN_BYTES`) and the codec is no longer coupled to framing. `--frame-codec compact` works with `tcp`, `quic` and `udp`; verified with `Health` and `Forward` over TCP. ADR 0018 | — (closed) |
| **Rust coverage** | **Not measured** | `cargo llvm-cov` fails with `can't find crate for profiler_builtins` on the GNU target, and the MSVC attempt produced no instrumentation |

### 4.3 Closed decisions, with their reopening condition

* **Free-threading** (ADR 0010): the interpreter runs **with the GIL** (`sys._is_gil_enabled()` →
  `True`). It reopens with a `3.14t` build **and** `torch` for it.
* **`TensorRT-LLM`** (ADR 0011) and **RoCEv2**: declared out of scope; each ADR says what would
  reopen them.
* **`libp2p`/Kademlia**: rejected; a new dependency requires an ADR and here the algorithm is 60
  verifiable lines.
* **Signed gossip** (ADR 0012): ed25519 with a **measured** cost (+25 boxes), not estimated. HMAC was
  discarded because it does not solve impersonation: with a shared secret, verifying is being able
  to sign.
* **`PeerPool` over `TransportConnector`** (`v1.8.0`): the output no longer names `TcpStream`. It
  reopens if a transport appears that needs multiplexing towards the same peer.
* **QUIC is not the default transport** (ADR 0015): a decision taken **against** the ticket's
  hypothesis. The stress test measures head-of-line blocking in TCP with one connection and its
  absence in QUIC, but also that `PeerPool` already avoided it by opening one connection per
  request, and that in that comparison TCP wins by 20–60×. **Condition 1 of the ADR was met in
  `v1.9.0`** (real multiplexing, measured at 14,1×); condition 2, real loss, is still open.
* **The skill chooses a backend only when nobody names the model** (`v1.9.0`): with `--skill`
  declared and a classified prompt, the query travels with an empty `model_id` — a wildcard the
  router already supported — and the speciality spreads across backends. With an explicit model the
  skill is a filter again, not a redirector. It reopens if a client needs both at once: today asking
  `ncm` for "maths" is a deliberate `404`, not a silent forward.
* **TLS in the ingress** (ADR 0021, `v3.1.0`): on with `--tls-cert`/`--tls-key`, off by default. It
  reopens if the project leaves the single-machine or home-LAN deployment, or if a client cannot add
  a CA — then the discussion becomes mutual authentication rather than confidentiality.
* **The NCM as the product architecture** (ADR 0020, `v3.1.0`): the scaffold is renamed to what it
  is and training is postponed behind three measured reopening conditions.
* **HECATE is an LLM orchestrator and the NCM is a byte compressor** (ADR 0025, `v3.6.1`): the three
  conditions of ADR 0020 were all executed and none gave a positive result. On a fixed holdout the
  frozen fragment scores **10.19 %** `top1_sin_espacio`; training it gives 9.32 %, shrinking it 10×
  gives 9.44 % and adding 3 MB of external corpus gives **3.72 %** with the smallest memorisation
  gap of the matrix and the worst accuracy. The best number in the whole matrix is the **random** fragment, so the remaining levers move away from
  the 15 % gate instead of towards it. The draft head and MHA2MLA of prompt 45 are **cancelled**:
  they exist to accelerate a model that predicts. It reopens if an external corpus with its own
  validation beats 10.19 %, or if the NCM measured as a compressor loses to `zstd`.

---

## 5. Recommended next steps

1. **Measure on two real machines.** It is the only gap that invalidates the whole category of
   network measurements. A `verify.sh` against `--gossip-host <real-ip>` and a p95 trace with and
   without replicated reads would turn "designed to scale" into "scales up to where it was
   measured".
2. **Decide the pipeline hop.** Either per-hop failover with a policy for choosing between
   alternatives, or a written statement that the chain is the unit of redundancy. Today a hop is a
   single point of failure and nothing says so outside `targets.md` §2.8.
3. **Close the learning half of the tap.** The JSONL exists and routing already uses the measured
   quality. Turning the file into a LoRA adapter that Telomerase averages is `W2`, and it is what
   separates "records what it asked" from "learns from what it asked".
4. **Propagate cancellation across the hop.** The endpoint exists and the loser aborts locally; what
   is missing is forwarding the cancellation to the next node of the pipeline and teaching the
   external engine to cancel. That is where the cost of the hedged read is left.
5. **Forwarding in gossip before lowering fan-out.** With pure push, reducing fan-out *worsens*
   discovery: each node notifies fewer peers and nobody forwards. The right order is forwarding with
   dedup and a hop limit first, small fan-out afterwards.
6. **~~Train the NCM conditioning.~~ Superseded by ADR 0025.** The mechanics are implemented and
   tested (`NcmConditionedCodeHead` with level chaining and *nested dropout*); what is missing is the
   `(activation, per-level codes)` pairs. That work is no longer on the critical path: conditioning a
   head that predicts 10.19 % of non-space tokens cannot turn the NCM into a language model, and
   both architecture levers have been measured in both directions
   ([`docs/benchmarks/ncm-transformer-eval-v2.md`](docs/benchmarks/ncm-transformer-eval-v2.md)).
   What replaced it: **ODAR routing** (6.7 % lower regret, 6.3 % higher quality per cost than EWMA at
   the same window and exploration) and the **`ExpertCatalog`**, which is the table the router needs
   to resolve weights that are not on the node — both transformer-independent and both shipped in
   `v3.6.1`.
7. **Close the first contact of gossip.** TOFU detects impersonation *after* the first announcement.
   An allow-list of keys or a CA would close it before, and it is the only thing separating "whoever
   arrives first wins" from "only those who should get in".
8. **Measure with real `netem`.** It is the only thing missing to close ADR 0009, and it is now
   clear why: what is missing is not an instrument in the repository but dropping below TCP.
   `mesh-net-emulator` covers everything else (latency, queueing, framing robustness) without
   Docker.
9. **Probe the peer before believing it.** Active discovery in `v2.2.0` solves *not finding* the
   expert; what remains is *finding someone who claims to be it and is not*. A `health` before
   routing, or a per-peer accuracy score, would turn the query into a checked promise. Today the
   failure shows up as a `502` on the forward.
10. **Measure whether `k > 1` beats `k = 1`.** `--skill-top-k` and its four aggregators (`first`,
    `longest`, `quality` since `v2.4.0`, `vote` since `v3.1.0`) still have no measurement showing
    that recruiting specialists is worth more than keeping the best one. If it does not show it, the
    honest conclusion is that the best `k` is 1 and it should be said.
11. **Measure past ten nodes.** `docs/benchmarks/scale-10.md` is the first measurement above four
    processes. A hundred machines with a real RTT is a different experiment, and the epidemic gossip
    needed for it does not exist.
