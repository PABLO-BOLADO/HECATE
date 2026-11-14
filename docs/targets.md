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
| Rust tests | **1420** defined, **1414** run by default, 6 `#[ignore]` |
| Python tests | **949** |
| Verification gates | **145**, all green, local only |
| Control plane | **10** crates, Rust + Tokio |
| Architecture decisions | **206** ADRs under `docs/adr/` |
| Data plane | Python + PyTorch, Protobuf contract |
| Release | `v3.4.0`, MIT |

What the swarm does today, in one paragraph: several nodes each hold a complete model; the
ingress discovers them, picks one by skill, routes the request, skips a peer that has stopped
answering (§2.1), races up to `k` specialists when asked, and can pick between their answers by
length, by score or by vote. Telomerase can extract a LoRA adapter from each node, average the
weights with FedAvg and apply the result back — and since `v3.2.0` it can train that adapter from
what the node itself served, read back out of its own tap. The NCM path can split one model into
fragments across machines and pass activations between them — and `tests/pipeline.rs` now proves it
with three real `hecate-node serve` processes, including that splitting the model does not change
what it computes. Since `v3.3.0` a hop with a declared alternative survives the death of a node
(§2.8), each node publishes its own counters and percentiles (§2.14), and the routing no longer
compares judge scores across prompts (§2.10).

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

### 2.3 There is no quality metric — **closed in `v3.2.0`**

This was the gap that blocked every other quality claim. The project could measure latency,
throughput, bytes and error rates, and could not measure whether one answer was better than
another; the aggregators therefore **chose** — by length, by a heuristic score, or by counting
votes — instead of **improving** ([ADR 0019](adr/0019-peer-verification-and-aggregation.md)).

**Closed for the instrument, and used.** `benchmark_quality.rs` holds 100 tasks in five
categories with reference answers, a Jaccard judge with a per-category breakdown, and a
judge-versus-chance comparison published in [`benchmarks/quality.md`](benchmarks/quality.md).
In `v3.2.0` it stopped being a spare part: [`benchmarks/k-comparison.md`](benchmarks/k-comparison.md)
uses it to measure three aggregation strategies over the same 100 tasks, and that measurement is
what produced `0.2522 → 0.6515` for `quality` against a single node — and the finding that `vote`
can be **worse** than not aggregating at all (§2.11). The instrument also found two real defects
in the judge that was already in the request path: a tautological "the judge won" metric and a
creative score that was pure length.

**What "closed" does not mean.** The task set is the project's own, so the judge still agrees
with itself; there is no correlation with human judgement and no `BLEU`/`BERTScore` against
golden answers. And the request path still scores with `MockEvaluator`, not with the task set —
see §2.10 for the consequence that has.

**Reopening condition:** an external reference to correlate against, or a second judge whose
disagreement with the first can be measured.

### 2.3.bis La métrica de calidad de la NCM: `top1_sin_espacio` — **cerrada en `v3.6.1`, con veredicto negativo**

Añadido en la `v3.5.2`. La pregunta «¿recupera la NCM el texto?» dejó de ser un adjetivo cuando
[`audit/ncm-vs-spec.md`](audit/ncm-vs-spec.md) midió que con tramas de bytes el objetivo **no se
repite** y por tanto no se puede aprender. Con subpalabras el códec deja de perder (decodificar es
una búsqueda en tabla), así que la métrica pasa a ser la precisión de la cabeza — y ahí hay una
trampa: **el 35,44 % de los tokens del corpus son el espacio**, así que un predictor constante de
espacios saca 34,81 % de top-1 sin aprender nada.

**La métrica que se publica es `top1_sin_espacio`**, el top-1 restringido a las posiciones cuyo
objetivo no es un espacio. Medido en la `v3.5.2`:

| Métrica | Valor |
| --- | --- |
| Top-1 bruto | 38,48 % |
| Predicción constante de espacio | 34,81 % |
| **Top-1 sin espacio** | **10,49 %** |
| Línea base unigram sin espacio | 6,27 % |
| Bytes recuperados (22 documentos) | 18,60 % |

**Lo que aquello no decía.** El fragmento transformer estaba **congelado e inicializado por
semilla**: sólo aprendían el *embedding* de entrada y la cabeza. El 10,49 % medía qué saca un
clasificador lineal de una transformación **aleatoria**, no lo que saca la NCM entrenada. Ver
[ADR 0024](adr/0024-ncm-vs-llm.md).

**Cerrado el 2026-10-30 (prompt 45).** Se descongeló y entrenó el fragmento con objetivo causal.
Medido con el mismo instrumento sobre el mismo texto:

| | Congelado | Entrenado 32 dim | Entrenado 64 dim |
| --- | --- | --- | --- |
| **`top1_sin_espacio`** | **10,70 %** | 8,89 % | 10,10 % |
| Pérdida en validación | **3,730** | 3,964 | 3,852 |

**Entrenar el transformer empeora la predicción**: el fragmento tiene capacidad para memorizar el
train y poca para generalizar, y la pérdida de validación empieza a subir en la época 8 mientras la
de train sigue bajando. El control de 64 dimensiones confirma el diagnóstico (más capacidad mejora
de forma monótona, pero tampoco alcanza). Detalle y curvas en
[`benchmarks/ncm-transformer-training.md`](benchmarks/ncm-transformer-training.md).

**cerrado del todo el 2026-10-30 (prompt 46), con veredicto negativo.** Aquel 10,70 % se midió con
un reparto que se recalculaba en vivo y que cambiaba al escribir documentación. Fijado por hash de la
**ruta** del documento ([`research/09-corpus-split.md`](research/09-corpus-split.md)), la referencia
pasa a ser **10,19 %**. Sobre ese manifiesto fijo se probaron las dos palancas que quedaban:

| Corrida | Qué cambia | `top1_sin_espacio` | Δ vs congelado |
| --- | --- | --- | --- |
| **A** congelado, 32 dim, 4 bloques | — | **10,19 %** | — |
| **B** entrenado, igual arquitectura | sólo `requires_grad` | 9,32 % | −0,87 |
| **C** entrenado, 20 dim, 1 bloque, dropout + wd | **arquitectura** | 9,44 % | −0,75 |
| **D** C + 3 MB de corpus externo | **corpus** | **3,72 %** | **−6,47** |

**Ninguna celda se acerca al umbral del 15 %, y el mejor número lo da el fragmento aleatorio.**
Entrenar el fragmento **empeora** —y con el reparto fijo el efecto es mayor que en el prompt 45: la
brecha train-validación sube a **+9,85 puntos**—, recortar arquitectura cuesta tres cuartos de punto
—la regularización reduce la brecha a **+3,23** y aun así el modelo empeora—, y ampliar el corpus con
Wikipedia y código **hunde** la predicción en los documentos del repositorio a un tercio: el modelo
aprende a predecir otro dominio y se **estaciona** ahí durante 30 épocas, con la mejor brecha de la
matriz (+1,64) y la peor precisión. Detalle en
[`benchmarks/ncm-transformer-small.md`](benchmarks/ncm-transformer-small.md) y
[`benchmarks/ncm-transformer-eval-v2.md`](benchmarks/ncm-transformer-eval-v2.md).

**Veredicto:** la NCM **no es viable como generador de lenguaje** dentro de su diseño actual, y no
queda palanca sin medir. Se reclasifica como **compresor de bytes y predictor local de bajo coste**;
HECATE es un orquestador de LLMs. Decisión, alternativas descartadas y condiciones de reapertura en
[ADR 0025](adr/0025-ncm-final-decision.md). Las fases B y C del prompt 45 (cabeza de borrador y
MHA2MLA) quedan **canceladas**: existían para acelerar un modelo que predice.

#### 2.3.bis compresor, abierta y medida: la NCM también pierde aquí

La reclasificación del párrafo anterior descansaba en que la NCM **sí comprime**. Eso no se había
medido contra un compresor de propósito general, y medido sale mal:

| compresor | ratio | comprimir | descomprimir | pérdida |
| --- | --- | --- | --- | --- |
| NCM subpalabras, 12 bits | **1,488** | 154,2 ms | 103,5 ms | 0 B |
| `zstd -19` | **2,324** | 12,6 ms | 0,2 ms | 0 B |
| `gzip -9` | **2,271** | 1,8 ms | 0,3 ms | 0 B |

Diez documentos de `docs/`, con el tokenizador entrenado con **125 documentos distintos** de los
medidos para no publicar un ratio inflado por fuga de datos. La NCM comprime un **36 % menos** que
`zstd`, es **12× más lenta** comprimiendo y **500× más lenta** descomprimiendo, y necesita un
artefacto de vocabulario de **175 852 bytes** para comprimir **84 429**. Detalle en
[`benchmarks/ncm-vs-zstd.md`](benchmarks/ncm-vs-zstd.md).

**La laguna cambia de nombre, no se cierra:** el compresor de bytes que justificaba la NCM como
segunda función **tampoco es competitivo**. No se ha tocado el diseño —la regla de prioridad de la
ronda lo prohíbe y cambiar el códec para que gane sería responder a una medida con otra medida—, así
que lo que queda abierto es decidir qué se hace con una pieza que no gana en ninguna de sus dos
funciones. Eso necesita su propio ADR y no se decide midiendo.

### 2.4 `speculative.rs` is a simulation with no caller in the router — **closed in part in `v3.2.0`**

`mesh-orchestrator/src/speculative.rs` implements the acceptance test over **synthetic
probability vectors**, driven from one CLI path that labels the gain as "predicted". No
reference from `mesh-router`.

**No movement in `v3.2.0` beyond bookkeeping:** the skeleton is still the skeleton, and the
router still does not call it. The row is re-labelled so a reader stops expecting a fix here.

**Target:** a real draft/verify exchange between two nodes over the existing transport, with
a measured accept rate and a measured wall-clock gain against the same target model alone.

### 2.5 Telomerase has no trigger and no consumer — **closed in `v3.2.0`, with one piece named**

The two halves the ticket named are both in place. **Trigger:** `--enable-telomerase` plus
`--telomerase-interval-secs` runs rounds on a schedule without a human typing a flag (since
`v2.4.0`), and `merge_payloads` is reachable two ways — the gRPC `TelomeraseService.Merge` and
`hecate-node swarm-live --merge`. **Consumer of what the node learns:** from `v3.2.0`
`python/hecate/telomerase/tap_adapter.py` turns the node's own tap into a trained LoRA adapter
whose `payload` feeds `merge_payloads` directly, with no conversion step in between
([`benchmarks/tap-to-lora.md`](benchmarks/tap-to-lora.md)).

**Still open, and named so it is not lost:** the *merged* adapter is not applied from the node
loop. `apply_to_swarm` exists and works, and nothing calls it on a schedule — so the swarm can
produce a better adapter and a node still serves the old one until someone asks it to switch.
That is the same sentence as §2.9 used to make, moved one step to the right. It is also what
[ADR 0023](adr/0023-four-modes-disposition.md) refuses to hide behind the word "autonomous".

**Target:** a node that applies a merged adapter without being told, and a measurement that it
answers better after than before.

### 2.6 Different models cannot be combined, only chosen

Text from two different models is not a mixture of experts in the sense of the paper: there
is no gate over hidden states and no shared vocabulary. Concatenation produces something
neither model would have said.

**Target:** a decision. Either a router that **scores** candidates with a second model and
picks the best (selection with a quality signal, not fusion), or a genuine mixture — which
requires models sharing tokenizer and hidden dimension, and is therefore a training
constraint, not a routing feature.

### 2.7 TLS stops at the gossip route — **closed in `v3.2.0`**

The token covered `POST /v1/gossip`. The rest of the ingress routes were unauthenticated and
unencrypted, and the client prompt travelled in clear text on the LAN.

`--tls-cert` and `--tls-key` turn TLS 1.2/1.3 on for the whole ingress, and `/health`
reports `tls_enabled`. `rustls` was already in the tree via `quinn`, so the work was a wrapper,
not a new TLS stack: the HTTP server is generic over the stream, which means the TLS and
plaintext paths share **the same** request code. A client that speaks plain HTTP to a TLS port
gets a `400` in clear text explaining which flag to remove, instead of a closed socket. Decision
and reopening conditions in [ADR 0021](adr/0021-tls-ingress.md).

**Identity, added in `v3.2.0`:** `--tls-client-ca` turns on mutual TLS — the server asks for a
client certificate and rejects anything that does not chain to that CA. Two measured details are
in `SECURITY.md` because they cost a debugging session each: TLS 1.3 lets the client's
`connect()` succeed **before** the server's rejection, so a health check that only tests the
handshake proves nothing; and a leaf certificate passed as `--tls-client-ca` is accepted at load,
because `webpki` does not check `basicConstraints` on a trust anchor.

**Still open:** certificates are read at startup and never reloaded, and mutual TLS gives
**membership, not identity** — every certificate from the same CA is equally valid, and nothing
looks at the subject. Per-client authorisation does not exist.

### 2.8 A pipeline hop is a single point of failure — **closed in `v3.3.0`**

Split a model across three nodes and the chain works: `tests/pipeline.rs` proves a request
crosses all three, and proves the split does not change the answer.

What it used to prove, in the same file, is that killing the middle node **broke the chain**.
The forwarding table held one address per layer, the worker forwarded to whatever it found and
returned an error on timeout with no retry, and `redundancy_map` never reached the data plane.
`failover()` existed and worked, but it lives in the control plane: it repaired the route for the
**next** request and did not rescue the one that hit the dead node. Measured in
[`benchmarks/pipeline-failover.md`](benchmarks/pipeline-failover.md).

**Implemented in `v3.3.0`.** [ADR 0022](adr/0022-pipeline-failover.md) picked option **B2** —the
control plane pushes a **list** of addresses per layer, ordered by declared latency, and the worker
tries them without ever learning what a plan or a redundancy map is— and rejected option A (retry
the same hop N times) **by measurement**: the observed failure is `os error 10061`, so retrying the
same port costs another ~2 s and returns the same error.

What the implementation adds, and the ADR records:

- The type is `RoutingTable = BTreeMap<u32, Vec<SocketAddr>>`; declaration order is attempt order.
- The anti-loop rule needed a **new** header field, `tried`: `trace` carries node names and the
  table is keyed by address, so the old field could not answer "have I already knocked on this
  door?". A node also drops its own address.
- The error changed from `Peer` to `NoRoute { layer, tried }`, which names every address it tried.
  That overrides the ADR's own original wording and the ADR says so rather than pretending it
  always said `NoRoute`.
- `--route` now **accumulates**: repeating a layer declares an alternative.

**What closing it does not mean:** a dead hop is still paid for —its timeout elapses before the
next address is tried—, the plan has to contain replicas (nothing invents them), and **nothing has
been measured on a real LAN**. The test that closes it is
`matar_el_nodo_del_medio_no_rompe_la_cadena_si_hay_alternativa_declarada`, four processes in
loopback.

### 2.9 The knowledge tap exists; the learning does not — **closed in `v3.2.0`**

`--tap <path>` records every consultation of a peer —prompt, answer, judge score, who answered
and when— in a JSONL file that survives the process, and `GET /v1/tap/export` publishes it.
`PeerReliability` measures each peer's average quality and the router orders by it **before**
latency, so what is observed while asking changes who gets asked next. Documented in
[`architecture/v3-ingress-federation.md`](architecture/v3-ingress-federation.md) §10.

**The half that was missing is built.** `python/hecate/telomerase/tap_adapter.py` reads the file,
filters it by score, and trains a LoRA adapter whose `payload` goes straight into
`merge_payloads`. The bridge is short and was hiding in plain sight: `NcmTokenizer.text_to_frames`
turns text into frames with one byte per component, so when `frame_dim == d_model` the frames
**are** activations and the training pairs are `frames[:-1]` → `frames[1:]`. Measured at 24 pairs,
264 frames and a 90,85 % drop in validation error in
[`benchmarks/tap-to-lora.md`](benchmarks/tap-to-lora.md).

**What closing it does not mean, said in the module and in the benchmark:** frames are a **byte
frontend**, not a semantic embedding, so what the adapter learns is to predict the next frame —
not what the user liked; and the substrate is the synthetic `NcmLayerFragment`, so the deltas are
valid for that fragment and no other. The pipe is closed end to end inside the synthetic
substrate, which is exactly as much as can be claimed. See also §2.10: the score that filters
the tap is the one that cannot be compared across prompts, and `PeerReliability` compares it
anyway.

### 2.10 The routed quality compares scores across prompts — **closed in `v3.3.0`**

New in `v3.2.0`, found while documenting what the tap does rather than what it promises.

`quality.rs` says in the trait contract that scores are only comparable **within the same
prompt**: "two answers to different questions scoring 0.8 are not equally good". `medir_calidad`
then called `registrar_calidad(peer, score)` without passing the prompt, and `PeerReliability`
kept a per-peer EWMA that the router used to order peers **before** latency.

So the swarm picked who to ask by comparing exactly the number its own quality module said could
not be compared. A peer that answered twenty easy questions at 0.8 outranked one that answered
twenty hard ones at 0.7, and the second score may have been the better of the two.

**Fixed in `v3.3.0`, by the cheap half.** `registrar_calidad_con_prompt(peer, prompt, score)`
records both axes in one call: the absolute score, and the **ratio** `score / mean_of_that_prompt`
kept as its own EWMA, bounded to `[0.1, 10]`. The router orders by the ratio; the absolute stays in
`/health` as `peer_quality` so the bias the ratio corrects can be seen, and its per-peer accessor is
under `#[cfg(test)]` so nobody can route by it again without noticing. The per-prompt memory is
bounded to 1024 prompts. Documented in
[`architecture/v3-ingress-federation.md`](architecture/v3-ingress-federation.md) §10.5 and
`docs/audit/divergences.md` row 23.

**What closing it does not mean:** the ratio fixes the **scale**, not the **validity**. The judge is
still the `MockEvaluator`, and there is still no external reference — that is §2.3, and it stays
open. A peer can now be ranked fairly among its peers by a number that still does not measure
quality.

### 2.11 Majority vote can be worse than one node

Measured in `v3.2.0` and it is the least intuitive result in the repository. With three
specialists over the 100-task bank ([`benchmarks/k-comparison.md`](benchmarks/k-comparison.md)):

| Aggregation | Specialists disagree | Specialists share filler |
| --- | --- | --- |
| `k = 1` | 0,2522 | 0,2522 |
| `k = 3` `quality` | **0,6515** | **0,6467** |
| `k = 3` `vote` | 0,2522 | **0,0476** |

Two facts, both arithmetic and neither obvious:

1. When specialists **disagree**, `vote` ties on every task and the declared tie-break picks the
   first. Voting is keeping the first answer and paying `k` times the compute.
2. When two unhelpful specialists **share a template**, they form a majority of two against the
   one that knew, and `vote` throws the good answer away — 81 % worse than not aggregating.

**Target:** a decision on `vote`'s default. It is not wrong as a mechanism — two agents that agree
independently is real evidence — but among agents that share a fallback string it measures the
fallback, not the agreement.

### 2.12 The quality bank cannot be reused outside the binary — **closed in `v3.3.0`**

`benchmark_quality.rs` used to be declared `#[cfg(test)] mod benchmark_quality;` inside
`hecate-node`, which declares `[[bin]]` and no `[lib]`. An integration test in `tests/` is a separate
crate and could not see it; including it with `#[path]` would have compiled its twenty unit tests a
second time, and `rust_tests` is counted from `cargo test --list`, so the project's number would have
inflated with duplicates. That is why the `k` measurement lived inside the bank's own module.

**Done in `v3.3.0`.** `quality.rs` and `benchmark_quality.rs` are the crate `mesh-quality`
(`crates/core/mesh-quality/`), `hecate-node` declares a `[lib]` of three `pub use` so no existing
path changed, and `tests/rust/tests/quality_integration.rs` uses
`mesh_quality::benchmark_quality::TAREAS` **from an external crate**. If someone puts the judge back
inside the binary, that file stops compiling.

`normalizar_voto` moved with them (`mesh_quality::voto`) because the bank's `vote` measurement calls
the real rule on purpose; the ingress re-exports it under the same name.

**What closing it does not mean:** `benchmark_quality` used to be under `cfg(test)` so that calling
it from production would not compile. In a library it always compiles. The new guarantee is weaker
and is stated in the crate's `//!`: the binary does not import it anywhere except in its tests.

### 2.13 Nothing has been measured on two machines

Every number in this repository comes from one kernel. `scale-10.md` says it plainly: ten
processes, one hundred requests, loopback, mock backend. The gossip discovery, the ingress
forwarding, the per-peer circuit breaker, TLS and mutual TLS are all proven **in one kernel**.

`v3.2.0` adds [`operations/two-machines-test.md`](operations/two-machines-test.md): the exact
commands, the traps (a `--listen` left on `127.0.0.1` makes discovery work and every forward fail
with `connection refused`), what to measure, and an empty results table. **It has not been
executed**, and the document says so on its first line.

**Target:** run it, and replace the empty table with numbers.

### 2.14 There was no way to ask "is this node healthy right now?" — **closed in `v3.3.0`**

`/health` says **what a node is**: whether it has an engine, which skills it declares, how many peers
it knows, which flags are on. It said nothing about **how it is doing**. An operator watching a node
could see the configuration and not the load, so an ingress that was failing every request looked
exactly like an idle one in the JSON.

`GET /v1/metrics` (JSON, no Prometheus dependency) publishes `requests_total`,
`requests_failed`, `requests_duration_ms` p50/p95/p99, `peers_alive`, `peers_degraded`,
`quality_score_avg` and `in_flight`. Durations are measured on the **whole path** —parse, route,
forward, aggregate— because that is what the client pays. Documented in
[`architecture/v3-ingress-federation.md`](architecture/v3-ingress-federation.md) §10.bis.

**What is still open, and it is the interesting half:** the endpoint speaks about **one** node. There
is no collection, no retention and no cross-node aggregation, so "how many requests per second is the
fleet serving" and "which node is the bottleneck" still require visiting nodes one by one. The window
is 512 samples in process memory and a restart empties it; that is deliberate (a monotonic counter
hides a degradation from ten minutes ago) and it is also why this cannot feed a Prometheus without an
external collector. `divergences.md` row 29 records the two places where the shape differs from what
the ticket asked for.

### 2.15 Sustained load had never been tried — **measured in `v3.3.0`**

The ingress opens one connection per request and keeps three structures that grow with use: the
in-flight registry, the 512 latency samples and the tap file. Before `v3.3.0` the most demanding test
sent a handful of requests, so a descriptor leak would have shown up in production as a node that
works for an hour and then stops accepting connections.

`tests/resource_leak.rs` sends **1000 sequential requests**, checks `in_flight == 0` every 100 and
counts the **server process's** open descriptors at the same time. Result: **167 descriptors before,
167 in all ten samples, 167 at the end** — a flat series, not "almost flat". The test also checks that
`/v1/metrics` says `requests_total = 1000`, which is what proves the samples were taken on the same
path that is being counted. See
[`benchmarks/resource-stability.md`](benchmarks/resource-stability.md).

**What it does not measure:** memory (Tokio's RSS without a retention profile cannot tell a leak from
an allocator that does not return pages), **time** — a thousand requests are three and a half seconds,
not an hour—, a slow leak (one descriptor per million requests would pass), the engine
(`--mock-backend`), or the test client's own sockets.

**Target:** a long-running soak test (hours, real engine) with the RSS trend recorded.

### 2.16 Gossip was tested as registration, not as update — **measured in `v3.3.0`**

A gossip announcement registered a node. It was not tested that a **second life** of the same node —
same `node_id`, different port— **replaced** the old address, which is the case that actually happens:
a rescheduled container, a process restarted with `:0`, a machine that changed IP.

`tests/gossip_recovery.rs` proves it: A learns B only through an announcement, B dies, B′ comes back
with the same `node_id` on new ports, and A routes to B′ again in **20 ms** with a 200 ms announce
interval — the first announcement that arrived, not the second. Because the old port is dead, a
successful response proves the stale entry was replaced. See
[`benchmarks/gossip-recovery.md`](benchmarks/gossip-recovery.md).

Two premises had to be corrected, and both are in the test header: the default gossip interval is
**5000 ms**, not the 30 s the ticket assumed, and the per-peer circuit breaker has to be disabled
(`--peer-failure-threshold 0`) or the test measures the breaker instead of the gossip.

**What is still open:** a real network partition (killing a process is not losing packets), diffusion
beyond one hop, and how long the TTL takes to drop a node that never comes back.

### 2.17 The scale claim now has twenty nodes behind it, and still not a hundred — **measured in `v3.3.0`**

`scale-10.md` measured ten processes where each request **names** a model. The `v3.3.0` test measures
**twenty** processes where the request does not name one: the prompt is classified, the head has
declared `--skill` for each remote model, and `--skill-top-k 3` recruits three distinct specialists
and races them. That is the whole path —classify, select among nineteen, recruit, run, aggregate—
instead of one forward.

| | 10 nodes | 20 nodes, top-k 3 |
| --- | --- | --- |
| Success | 100/100 | **100/100** |
| p50 | 2,93 – 3,41 ms | **3,66 – 4,65 ms** |
| p95 | 8,80 – 9,46 ms | **5,35 – 9,69 ms** |

The `v3.3.0` ticket asked for the break-even point to be documented if p95 exceeded 100 ms. **It does
not**, by an order of magnitude, so there is no break-even point to document and none is invented. The
spread between runs is the same order as the difference between the two sizes, which is why the
document says what can and cannot be claimed: the ingress serves the load without a single failure and
the recruitment **rotates** over more than three models, but twenty processes in loopback say nothing
about scaling like ten. See [`benchmarks/scale-20.md`](benchmarks/scale-20.md).

**Target:** the same test on two machines, then on a real LAN — which is §2.13.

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

## 4. State after `v3.4.0`

What this version closed, what it opened, and what is still waiting on something this repository
does not have.

### 4.1 Closed here

| Gap | How it closed |
| --- | --- |
| `--ingress-seed` could not declare a peer's skill or latency | `skill:valor` and `latencia:ms` in the seed format (§2.13, fila 28) |
| Nothing measured on two machines | Simulated on one host with two processes and different declared latencies — **the physical two-machine run is still open** |
| Swarm metrics required asking node by node (§2.14) | `GET /v1/metrics/aggregate` fans out in parallel and summarises |
| A dead peer in that fan-out was invisible | `peers_metrics_unreachable` in `/health` |
| The default `--skill-aggregate` was never pinned | `first`, moved into a function (`default_skill_aggregate`) and covered by a test |
| Quality had no external reference (§2.3) | `mesh-quality::reference`, lexical similarity against the bank's reference answer |
| `vote` was measured only with the length-based judge | Re-measured with the reference judge (`benchmarks/k-comparison-reference.md`) |

### 4.2 Opened here

- **The reference judge is lexical.** `ReferenceEvaluator` scores token overlap against a stored
  answer. It orders candidates and it is reproducible, but a response that is correct in different
  words scores low. §2.3 stays closed only in the sense of «there is a reference now»; it is not a
  correctness metric and this document does not claim it is.
- **`vote` did not improve with the better judge.** The measurement is in
  `benchmarks/k-comparison-reference.md`; the entry stays in `audit/divergences.md` because the
  behaviour is still there.

### 4.3 Waiting on something we do not have

| Blocked | On what |
| --- | --- |
| Two-machine run with real hardware | A second physical machine. The simulated run covers routing and aggregation, not the network, not heterogeneous hardware, not contention between processes on separate hosts |
| 4-hour soak with the real engine | The `llama.cpp` engine and model loaded, plus a machine that is not going to suspend. The script (`scripts/soak-test.ps1`) and its methodology (`benchmarks/soak-test.md`) are ready; **no results are cited because it has not been run** |
| Metric aggregation exported to a scraper | Prometheus (or equivalent) on the operational side. The endpoint is JSON by design; a scrape format is a different decision |

---

## 5. Corrections to earlier claims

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

## 6. Language policy

The engineering documentation was Spanish by an explicit decision recorded inside the language
gate, which excluded `docs/**` because translating the technical notes would mean the check
dictating the product.

That decision is **reversed**. The policy is now:

| Surface | Language |
| --- | --- |
| `README.md`, `STATUS.md`, `CONTRIBUTING.md`, `SECURITY.md`, `CHANGELOG.md` | English |
| `docs/**` written from now on | English |
| `docs/**` written before this decision | Spanish, migrated in phases (§5.1) |
| Code comments, commit messages | English, from now on |

### 6.1 Migration in phases

96 files and roughly 142 000 words are involved. Translating them in one pass would produce
worse documentation than it finds, so the migration is ordered by who reads what:

1. **Entry points** — `README.md`, `STATUS.md`, `CONTRIBUTING.md`, `SECURITY.md`.
   Done first because they are the front door.
2. **Decisions** — `docs/adr/**`. Small, self-contained, and read by anyone evaluating the
   project.
3. **Architecture and benchmarks** — the documents cited by the README.
4. **Everything else** — audit logs, research notes, incident records. These are historical
   records; translating them risks changing what was recorded.

### 6.2 The gate moves with the policy

Phase 1 adds the entry points to the gate's list, so the front door cannot
drift back. Each later phase adds its own directory to the same list.

---

## 7. What this document does not claim

- It does not claim the swarm is more intelligent than a single node. Today it is **wider**:
  more redundancy, better coverage, better latency under load, and knowledge that accumulates
  through Telomerase. Width and intelligence are different axes and this project has only
  measured the first.
  **The second axis now has a first measurement and it is negative for the organism on this
  hardware**: three local cells score 0,4287 / 0,4337 / 0,4337 in the three configurations of
  [`benchmarks/emergence.md`](benchmarks/emergence.md), with only 1 of 50 tasks admitting more
  than one candidate. That is not evidence against the ontology; it is evidence that one machine
  with three sub-1 B models is not a heterogeneous tissue. See §8.
- It does not claim `k > 1` beats `k = 1`. That comparison needs the metric of §2.3.
- It does not claim a node can be lost in the middle of a pipeline. It cannot (§2.8).
- It does not claim any of the three workstreams is finished. W2 has steps 1–3 running and
  step 4 open; W1 and W3 have not started.

---

## 8. The pluricellular organism as the objective

The ontology changed in [ADR 0026](adr/0026-pluricellular-ontology.md) and this section is what it
means for the targets: **the product is not a router.** A router distributes requests; an organism
is a set of cells that differ by hardware, cover each other, measure each other and learn from each
other. Routing is one of its organs, and calling the whole thing an orchestrator is calling an animal
a lung because it breathes.

### 8.1 What a cell is, and what it is not

A node is not a generic worker. It has:

- **a profile**, four measured dimensions (`razonamiento`, `codigo`, `depuracion`,
  `uso_herramientas`) instead of one `skill` label, and
- **vital signs** (`CellHealth`) reduced to **one** score, which is the **minimum** of the resource
  margins and not the average, because an average hides the one resource that is exhausted.

### 8.1.bis The four metrics that decide, and their current numbers

The ADR 0026 wrote its reopening condition as `set > best cell` in **quality**, and three measurements
(47, 48 and 49) used that to revert the ontology. [ADR 0027](adr/0027-category-error-and-restoration.md)
undid the reversal because **quality (mean score) cannot see any of the four properties the ontology
promises**, and amended the clause: the ontology is reverted only if **all four** fail, robustly, across
three cell configurations.

| Metric | What it asks | Current result | Met? |
| --- | --- | --- | --- |
| **Coverage** | does the set solve what no single cell solves? | union **78** tasks vs best cell **61** → **+17** | **yes** |
| **Redundancy** | does the organism survive losing a cell? | 4 of 6 lost for ≤5 %; the two 3 B cells cover each other | **partial** |
| **Weak-cell contribution** | does the weakest cell add anything? | `smollm2-135m` never chosen: Δ **+0,0000** | **no** |
| **Specialisation** | is the best cell chosen per task? | utility **15,0 %**; always-the-best **37,5 %**; random 16,7 % | **no** |

The striking number is the last one: the routing policy picks the per-task best cell **worse than
random and 22,5 points worse than a constant**. Crossed with coverage it gives the target this section
should carry from now on:

```text
the tissue can solve      78 tasks
the routing captures      54 tasks
lost to choosing badly    24 tasks   <- the next organ to build
```

Any target that claims a routing improvement must move that 54 towards 78 **and** keep the four metrics
in the table above. See [`docs/benchmarks/emergence-four-metrics.md`](benchmarks/emergence-four-metrics.md).

### 8.2 What the set adds, and where the addition is provable

| Alone | What it cannot do | Together |
| --- | --- | --- |
| `ExpertProfile` | does not update: a profile measured once ages | **+ `DimensionPosteriors`**: a cell that degrades at code drops **in code and only in code** |
| `shortfall_matching` | picks a cell and does not know whether it was right this time | **+ `CascadaConformal`**: spend compute on the tasks that need it, with a coverage guarantee |
| `CascadaConformal` | escalates towards a cell that may not exist | **+ `TissueTopology`**: a skill covered by one cell flips escalation to *accept the first* |

### 8.3 The measurement, and the honest status

`benchmarks/emergence.md` is the proof this section asks for, and it came out **negative**. The
acceptance criterion (`C > B >= A` in score, or `C = A` at half the cost) is **not met**, so the ADR
0026 is **under observation** and `v3.7.0` is not published with an emergence claim.

What the measurement *does* establish is where the next attempt has to go, and none of it is "more
code":

1. **A tissue where cells actually differ.** With three sub-1 B models, `Requisitos::estimar`'s
   minimum of 0,40 leaves a **single** candidate in 30 of 50 tasks, and the router picks the same cell
   in 49 of 50. There is no decision to make, so no decision can be shown to be better.
2. **A confidence signal that separates right from wrong.** `exp(mean logprob)` from a 0,5 B model
   scored 0,797 on correct answers against 0,642 on incorrect ones (ticket 6), and 38 of 56
   incorrect answers passed the threshold. A cascade calibrated on that separator barely fires.
3. **A bench with tasks in all four dimensions.** The quality bank has 20 code, 40 short-answer and
   20 creative tasks, and **zero** debugging or tool-use tasks. Two of the four dimensions of a cell
   are therefore unmeasured and untested.

### 8.4 What is rejected

| Temptation | Why not |
| --- | --- |
| Declaring emergence because the pieces exist | The vision is not a result. ADR 0026 says so explicitly |
| Adding a sixth structure to the tissue | Adding pieces does not prove the set is more than the sum. The proof is in the **combination** of the ones that exist |
| Tuning `MARGEN`, `alpha` or the prior weight until C wins | That is choosing the answer. The parameters used are the library's own defaults, and they are declared in the benchmark |
| Publishing `v3.7.0` anyway | The ADR already wrote the condition: no claim, no minor release tag. `v3.6.2` is the honest number |
