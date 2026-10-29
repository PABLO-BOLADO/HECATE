# HECATE · Targets and gaps

This document says where the project stands, what is missing, and what "better" would have
to mean for each gap to be considered closed. Every claim here is backed by code in this
repository; where a number is quoted, the document that measured it is named.

It was written after the `v2.3.0` release and it is a plan, not a description. Anything not
built yet is listed as not built. It is revised on every release; the revision dates are the
git history of this file, and the counts in §1 are the ones `scripts/count-tests.sh` prints.

---

## 1. Where the project stands

Measured on one machine, release binary. Method and provenance live in
[`docs/benchmarks/`](benchmarks/hardware-real.md).

| Property | Value |
| --- | --- |
| Rust tests | **883** defined, **877** run by default, 6 `#[ignore]` |
| Python tests | **304**, coverage gate 94 % |
| Verification gates | **22**, all green, local only |
| Control plane | **9** crates, Rust + Tokio |
| Data plane | Python + PyTorch, Protobuf contract |
| Release | `v3.1.0`, MIT |

What the swarm does today, in one paragraph: several nodes each hold a complete model; the
ingress discovers them, picks one by skill, routes the request, skips a peer that has stopped
answering (§2.1), races up to `k` specialists when asked, and can pick between their answers by
length, by score or by vote. Telomerase can extract a LoRA adapter from each node, average the
weights with FedAvg and apply the result back. The NCM path can split one model into fragments
across machines and pass activations between them — and `tests/pipeline.rs` now proves it with
three real `hecate-node serve` processes, including that splitting the model does not change
what it computes.

---

## 2. The gaps

### 2.1 Nobody verifies what a peer actually serves

`v2.3.0` added a `GET /health` probe before forwarding, but only when the request has a
single destination, and it distinguishes a **dead** peer from a **lying** one.

**Closed in part.** A peer that stops answering is now counted: `PeerReliability` in
`ingress.rs` is a per-node circuit breaker — it counts consecutive transport failures and
`5xx` answers, drops the peer from the list of destinations after `--peer-failure-threshold`
of them (`3` by default), and republishes the peer after a `30 s` cooldown so it can come
back. `/health` carries `peer_failure_threshold` and `peers_degraded`. A `4xx` does not count:
the request was wrong, and that is not fixed by retrying or by avoiding the peer.

**Still open:** a peer that answers `/health` while not serving the model it announced is
still trusted until it starts failing. Detecting that needs a proof of what the peer serves —
a challenge the peer has to answer with the model it claims — and it does not exist.

### 2.2 Routing by skill is a word table

`resolve_skill` is `classify_skill` and nothing else. Two attempts to infer the skill from
the model id were reverted, with their tests, in [ADR 0016](adr/0016-skill-classification.md).

**Target:** a classifier with more signal than keywords, or a measured statement that the
word table is enough for the traffic the project actually sees.

### 2.3 There is no quality metric

This is the gap that blocks every other quality claim. The project can measure latency,
throughput, bytes and error rates. It cannot measure whether one answer is better than
another, and the aggregators therefore **choose** — by length, by a heuristic score, or by
counting votes — instead of **improving** ([ADR 0019](adr/0019-peer-verification-and-aggregation.md)).

**Closed in part.** A task set with reference answers now exists: `benchmark_quality.rs` holds
100 tasks in five categories with the judge-versus-chance comparison published in
[`benchmarks/quality.md`](benchmarks/quality.md). It is enough to show that a scoring function
ranks above a random pick on those 100 tasks, and it found two real defects in the instrument
that was already being used — a tautological "the judge won" metric and a creative score that
was pure length.

**Still open:** the task set is the project's own, so the judge agrees with itself. There is
no correlation with human judgement and no `BLEU`/`BERTScore` against golden answers. Until
there is, "the swarm is smarter together" is still an assertion.

**Target:** a correlation measured against an external reference, and a number that can be
compared between two configurations.

### 2.4 `speculative.rs` is a simulation with no caller in the router

`mesh-orchestrator/src/speculative.rs` implements the acceptance test over **synthetic
probability vectors**, driven from one CLI path that labels the gain as "predicted". No
reference from `mesh-router`.

**Target:** a real draft/verify exchange between two nodes over the existing transport, with
a measured accept rate and a measured wall-clock gain against the same target model alone.

### 2.5 Telomerase has no trigger and no consumer

`merge_payloads` is implemented and reachable two ways: the gRPC `TelomeraseService.Merge`
in `python/hecate/telomerase/service.py`, and `hecate-node <cmd> --merge`, which runs **one**
round against a topology and prints the result. Both are manual.

What does not exist: a rule that decides *when* a round is due, a scheduler that runs it, and
any consumer of the merged adapter in the request path.

**Target:** a policy (by elapsed time, by samples accumulated, or by drift), a round that
runs without a human typing a flag, and a measurement that a node serving the merged adapter
answers better than the same node before applying it.

### 2.6 Different models cannot be combined, only chosen

Text from two different models is not a mixture of experts in the sense of the paper: there
is no gate over hidden states and no shared vocabulary. Concatenation produces something
neither model would have said.

**Target:** a decision. Either a router that **scores** candidates with a second model and
picks the best (selection with a quality signal, not fusion), or a genuine mixture — which
requires models sharing tokenizer and hidden dimension, and is therefore a training
constraint, not a routing feature.

### 2.7 TLS stops at the gossip route — **closed in `v3.1.0`**

The token covered `POST /v1/gossip`. The rest of the ingress routes were unauthenticated and
unencrypted, and the client prompt travelled in clear text on the LAN.

`--tls-cert` and `--tls-key` now turn TLS 1.2/1.3 on for the whole ingress, and `/health`
reports `tls_enabled`. `rustls` was already in the tree via `quinn`, so the work was a wrapper,
not a new TLS stack: the HTTP server is generic over the stream, which means the TLS and
plaintext paths share **the same** request code. A client that speaks plain HTTP to a TLS port
gets a `400` in clear text explaining which flag to remove, instead of a closed socket. Decision
and reopening conditions in [ADR 0021](adr/0021-tls-ingress.md).

**Still open:** there is no client authentication, so TLS gives confidentiality but not identity;
and certificates are read at startup and never reloaded.

### 2.8 A pipeline hop is a single point of failure

Split a model across three nodes and the chain works: `tests/pipeline.rs` proves a request
crosses all three, and proves the split does not change the answer.

What it also proves, in the same file, is that killing the middle node **breaks the chain**.
The forwarding table holds one address per layer (`worker.rs:88`), the worker forwards to
whatever it finds and returns an error on timeout with no retry (`worker.rs:727`, `:741`), and
`redundancy_map` never reaches the data plane. `failover()` exists and works, but it lives in
the control plane (`mesh-router/src/route.rs:188`, called from
`mesh-orchestrator/src/lib.rs:677`): it repairs the route for the **next** request and does not
rescue the one that hit the dead node. Measured in
[`benchmarks/pipeline-failover.md`](benchmarks/pipeline-failover.md).

**Target:** decide, in an ADR, between per-hop failover (a forwarding table with alternatives
and a policy for choosing between them) or a written statement that the chain is the unit of
redundancy and a hop is not. Both are defensible; leaving the current behaviour undocumented is
not, because it looks like tolerance and is not.

### 2.9 The knowledge tap exists; the learning does not — **closed in part in `v3.1.0`**

`--tap <path>` records every consultation of a peer —prompt, answer, judge score, who answered
and when— in a JSONL file that survives the process, and `GET /v1/tap/export` publishes it.
`PeerReliability` measures each peer's average quality and the router now orders by it **before**
latency, so what is observed while asking changes who gets asked next. Documented in
[`architecture/v3-ingress-federation.md`](architecture/v3-ingress-federation.md) §10.

**Still open, and it is the half that matters:** the tap does **not** move weights. Turning the
file into an adapter that Telomerase averages and a node applies is `W2` of §3, and it is not
built.

---

## 3. Three workstreams

Each one has a definition of done written so that it can fail.

### W1 · Draft and verify between nodes

Two different uses of the same exchange, and they are **not** the same feature:

| Mode | Who proposes | Who decides | Effect on quality | Effect on latency |
| --- | --- | --- | --- | --- |
| **Speculative** | small node, token by token | large node, accept or reject | **None, by construction** | faster |
| **Best-of-N + verifier** | small nodes, `N` complete answers | large node, scores each one | better, if the verifier is right | slower |

The distinction matters and is worth stating plainly: **speculative decoding cannot improve
quality.** With correct rejection sampling it produces exactly the same distribution as the
target model, only sooner. Quality comes from proposing more candidates and scoring them —
which is the second row.

*Definition of done:* both modes measured on the same hardware. Speculative: accept rate and
wall-clock gain against the target model alone, with the output distribution checked for
equality on a fixed prompt set. Verifier: a scoring function, and a number showing the
selected answer wins more often than a random pick from the same `N`.

### W2 · Federated adapters wired into the serving path

The plumbing exists end to end. What is missing is automation and a consumer.

*Definition of done:*

1. a trigger policy with a name and a documented default;
2. a round that runs on a schedule without a CLI flag;
3. the merged adapter applied automatically to the nodes that contributed;
4. a before/after measurement on the task set from §2.3, showing the applied adapter answers
   better — or a written statement that it does not, and why.

Step 4 is the one that decides whether this pillar is real. Steps 1–3 without it are
plumbing.

### W3 · The hybrid node

A node is not either a local AI or a swarm member. It is both, and the earlier claim that
sharding "contradicts" a complete local model was **wrong** — see §4.

A hybrid node:

- serves its own complete model for its own traffic, with no network dependency;
- advertises, in addition, what it can contribute: a shard of a model too large for one
  machine, or an expert with its own weights;
- keeps contributing when the swarm is unreachable, and rejoins when it is not.

*Definition of done:* one node serving local traffic while participating in a sharded forward
pass, measured with the swarm up and with the swarm down, showing local traffic unaffected in
the second case.

---

## 4. Corrections to earlier claims

Recorded because a plan built on a false premise is worse than no plan.

**Claim:** *"MoE and sharding contradict 'every node holds the whole model'."*

**Status: wrong.** The contradiction does not exist, and the evidence is in this repository:
the NCM path already splits one model across machines (`ncm_transformer/layer_fragment.py`,
`forward_levels`, `ActivationBuffer`, and `Cluster` with `total_layers` and `head_ratio`).
Splitting a model and holding a complete model are two deployment **modes**, and a node can
be in both at once — that is exactly the hybrid node of W3.

What is genuinely missing is narrower, and it is worth stating precisely:

1. **A trained head.** `FrameProjection` is frozen: without an objective for the fragment,
   the input projection cannot be learned and the head predicts on an arbitrary basis.
2. **A shared vocabulary and hidden dimension** for combining *different* models. Sharding
   one model does not need it; mixing two models does.
3. **The quality metric** of §2.3, without which neither can be shown to help.

**Claim:** *"Ticket 2's `async fn verify_peer` belongs in `expert_router.rs`."*

**Status: impossible.** `mesh-router` has no Tokio dependency by design: it is pure and
deterministic. The verification lives in `hecate-node/src/ingress.rs`, which owns the
network. Documented in ADR 0019.

**Claim:** *"Verify the peer before forwarding, always."*

**Status: measured to be worse.** With a 600 ms peer, verifying before a race took 1,03 s
against a ~250 ms budget. The probe runs only when there is a single destination and the race
cannot absorb a dead peer by itself. Documented in ADR 0019.

**Claim:** *"Kill a node in the middle of a pipeline and the others keep serving with less
capacity, through `redundancy_map`."*

**Status: false as written.** The others keep **running** — the processes stay alive and the
tail still computes its own layers — but the chain stops serving, because a hop has one
destination and no fallback. Measured in
[`benchmarks/pipeline-failover.md`](benchmarks/pipeline-failover.md) and promoted to its own
gap in §2.8.

**Claim:** *"The NCM is a differentiator: it transfers knowledge between models."*

**Status: it is a transport for activations, not a knowledge channel.** The measured ceiling
at `K = 2048` with four stages is 25,8 % of exact bytes, and the head is untrained. ADR 0020
renames the scaffold to what it is and postpones training behind three measured reopening
conditions. The Python package keeps its name; renaming it would break links and change
nothing.

---

## 5. Language policy

The site and its toolchain are English, and the gate that fails on Spanish lives with them
in PABLO-BOLADO/HECATE_FORGE_WEB since iteration 15. The engineering documentation was Spanish by an explicit decision recorded inside
that gate, which excluded `docs/**` because translating the technical notes would mean the
check dictating the product.

That decision is **reversed**. The policy is now:

| Surface | Language |
| --- | --- |
| `README.md`, `STATUS.md`, `CONTRIBUTING.md`, `SECURITY.md`, `CHANGELOG.md` | English |
| `docs/**` written from now on | English |
| `docs/**` written before this decision | Spanish, migrated in phases (§5.1) |
| Code comments, commit messages | English, from now on |
| `site/**` (PABLO-BOLADO/HECATE_FORGE_WEB) | English, enforced by that repository |

### 5.1 Migration in phases

96 files and roughly 142 000 words are involved. Translating them in one pass would produce
worse documentation than it finds, so the migration is ordered by who reads what:

1. **Entry points** — `README.md`, `STATUS.md`, `CONTRIBUTING.md`, `SECURITY.md`.
   Done first because they are the front door.
2. **Decisions** — `docs/adr/**`. Small, self-contained, and read by anyone evaluating the
   project.
3. **Architecture and benchmarks** — the documents cited by the README.
4. **Everything else** — audit logs, research notes, incident records. These are historical
   records; translating them risks changing what was recorded.

### 5.2 The gate moves with the policy

`lang-check.mjs` currently scans 3 markdown files plus `docs/site.md` and
the site design notes in PABLO-BOLADO/HECATE_FORGE_WEB. Phase 1 adds the entry points to that list, so the front door cannot
drift back. Each later phase adds its own directory to the same list.

---

## 6. What this document does not claim

- It does not claim the swarm is more intelligent than a single node. Today it is **wider**:
  more redundancy, better coverage, better latency under load, and knowledge that accumulates
  through Telomerase. Width and intelligence are different axes and this project has only
  measured the first.
- It does not claim `k > 1` beats `k = 1`. That comparison needs the metric of §2.3.
- It does not claim a node can be lost in the middle of a pipeline. It cannot (§2.8).
- It does not claim any of the three workstreams is finished. W2 has steps 1–3 running and
  step 4 open; W1 and W3 have not started.
