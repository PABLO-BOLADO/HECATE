# Vision

> A short, stable document. It says **what this is, what it is not, and where it is going**. It
> publishes no new figures: it cites them together with the document that measures them, and if a
> figure has not been measured here, it says so.
>
> If this document contradicts a benchmark report, the report wins and this one must be corrected.

Starting state, checkable: `37.56 %` real progress, with 79 % of the weight on items that have a
command behind them ([`docs/operations/real-progress.md`](operations/real-progress.md)).
Version `3.9.1`, 10 crates, 1288 Rust tests, 771 Python tests, 22 local verification gates
(`examples/metrics.json`).

---

## 1. What HECATE is

A **swarm of self-sufficient cells**. Every node holds a complete copy of the model; the topology
grows while it runs; every cell can hand over what it learned as an adapter without handing over its
data.

This is not a loose metaphor: it lives in [ADR 0026](adr/0026-pluricellular-ontology.md) and it has
verifiable consequences. The orchestrator is an **organ** —it routes, and routing is real work— but
it is not the product.

| piece | language | what it does |
| --- | --- | --- |
| control plane | Rust + Tokio | discovery, placement, routing, fallback, counters |
| data plane | Python + PyTorch | inference, judges, telomerase, growth |
| contract | Protobuf | what both sides promise |

**What is measured today**, without decoration:

| promise of the ontology | result | verdict |
| --- | --- | --- |
| coverage: the ensemble solves what no single cell does | union 78 vs best cell 61 → **+17** | **met** |
| redundancy: removing a cell does not break the tissue | **5 of 6** removable without losing > 5 % | **met** |
| weak cell that contributes | `smollm2-135m` wins **5** tasks out of 140 | **met** |
| specialisation: the best cell per task is chosen | **+0.00 %** | **not met** |

And the sentence that sums up the state: **measured as a mean score, the organism ties with its best
cell** —0.5645 against 0.5645 with the active judge—. The central thesis is demonstrated in coverage
and in redundancy, and **not** in specialisation. That is what there is.

## 2. What HECATE is not

This section exists because each of these confusions has already cost a release.

- **It is not an «LLM orchestrator».** That is calling an animal a lung because it breathes
  ([ADR 0026](adr/0026-pluricellular-ontology.md)). Routing is an organ, not the product.
- **It is not a distributed training framework.** Telomerase merges adapters; it does not retrain
  the base model.
- **It is not a model.** It trains nothing from scratch.
- **It is not a compressor.** The NCM was closed as a byte compressor: **2.717 bits/byte**,
  **+22.2 %** over `bz2`, measured on the 16 documents of
  `examples/ncm-test-manifest.txt` ([`docs/benchmarks/ncm-entropy-final.md`](benchmarks/ncm-entropy-final.md)).
  Five hypotheses about larger uses were falsified and are published.
- **It does not promise that the swarm beats its best cell.** Today it ties. The remaining distance
  is not an impression: it is the margin between the constant and the oracle, **+0.0509**
  ([`docs/operations/real-progress.md`](operations/real-progress.md)).
- **It is not a cloud service.** There is no cloud CI; verification is local and it is 22 steps.
- **It does not give a maximum-latency guarantee.** There is a measured factor under load (2.47× on
  the engine) and there is **no** commitment to a maximum. That has been written this way since
  ADR 0002.
- **It is not ready for «beta hardware».** ARM64 has never been compiled, the Docker lab is checked
  statically and not executed, and there is no second physical machine.

## 3. Short vision · `v4.0` — beta hardware

**`v4.0` adds no capability.** It is the same software, running on machines that are not this one.
Its only job is to turn «it works on my laptop» into «it works».

Exit criterion, and every point is falsifiable:

- [ ] **ARM64 compiles and the tests pass.** Native or cross-compiled, but executed, not declared.
- [ ] **The Docker lab runs.** Today step 17 checks static coherence; in `v4.0` it brings up
      containers and measures.
- [ ] **Two physical machines, with real failover.** The hop with a declared alternative already
      survives the death of a node in simulation; doing it across two boards is still missing.
- [ ] **The latency guarantee is reformulated** with a measured maximum factor, or it is rejected in
      writing. Both are worth something; promising without measuring is not.
- [ ] **The percentage is recomputed with evidence** and the rise is published. Phase 2 (hardware)
      carries 35 % of the weight and today sits at **0.0 %**; it is the only one that can move the
      needle in one go.

**What `v4.0` does not mean:** it does not mean the swarm starts beating its best cell. That is
`v5.0`, and it depends on a datum, not on a deployment.

## 4. Long vision · `v5.0` — the swarm beats its best cell

**The sentence one wants to be able to say, with today's yardstick:**

> on 140 tasks, the ensemble is right more often than the best single cell, and routing is the
> reason.

Today it cannot be said. The exact distance:

| | value | who measures it |
| --- | ---: | --- |
| constant (always `qwen2.5-3b`) | 0.5645 | `metrica_26` |
| oracle (the best cell per task) | 0.6154 | `metrica_26` |
| **available margin** | **+0.0509** | `metrica_26` |
| captured by the active policy | **+0.00 %** | `metrica_23` |

`v5.0` exit requirement: **specialisation > 0 with the active judge**, that is, capturing part of
those 0.0509 and proving it with the same harness that today says +0.00 %.

### 4.1 · Objective v3: what is measured since round 78

Since round 78 the sentence above is replaced by a **smaller and more falsifiable** one
([ADR 0091](adr/0091-objective-v3.md)):

> **`T = n_tejido / total`** over a composite bank: two-step tasks in which **the tissue is right and
> the best single cell is wrong**.

The difference is not editorial. The previous sentence measured an **absence of loss** («it does not
get worse when scaling»); rounds 74 and 77 falsified that formulation with figures —`I(3) − I(2) =
0.0034`, and the effect of the 0.60 band appeared in one bank and **did not reproduce** in another
(`7/61 p = 0.0078` against `1/49 p = 0.50`)—. An absence that does not hold is not a product. The new
sentence measures a **presence** and can be falsified with a number.

Three conditions, all three mandatory, for `T` to count as capability:

1. `p < 0.05` in the enlarged bank;
2. `p < 0.05` in an **independent bank** built before seeing the result
   ([ADR 0093](adr/0093-independent-validation-bank.md));
3. the **shuffled negative control does not reach** the real value.

If 2 fails, `T` **is weighted by the fraction of banks that confirm** and that subtracts capability
([ADR 0092](adr/0092-capacity-includes-composite.md)). An effect that does not reproduce **is worth
less**, and since round 78 the formula says so.

**Why it is hard, said plainly.** The ceiling is not the code: it is the data. Each cell's profile is
four constants measured with five probes each. With a profile of that resolution, the policy cannot
distinguish any better than a constant, and with oracle-quality requirements it stops at 37.5 % and
goes no further. Moving this needs **more information per cell**, not another placement algorithm.

**And what has to be fixed first, because otherwise the number lies:** the judge. The previous judge
rewarded length and a parrot won 140 of 140 tasks ([ADR 0033](adr/0033-judge-length-bias.md)). That
judge no longer runs: on the request path sits the embedding judge, which moved the score
**+10.68 points** and cut tokens by **51.3 %** (`metrica_24`). Without that change, any measure of
specialisation would have been a measure of verbosity.

**And the second thing that had to be fixed, measured in round 78:** the latency instrument. Its
noise floor across ten identical runs is **13.45 %** —**30.4 ms** of resolution— so no speed lever
below that is measurable ([ADR 0097](adr/0097-latency-resolution-ceiling.md)). Before promising
speed one has to know whether the stopwatch tells it apart from zero.

## 5. What the long vision does NOT require

This is the list that keeps `v5.0` from becoming an excuse to rewrite everything. Every point is here
because someone proposed it and it is not needed.

| does not require | because |
| --- | --- |
| **a bigger model** | the 0.0509 margin is among the six current cells; a new model changes the yardstick, not the capture |
| **GPU** | the six cells run on CPU and so does the oracle; what is missing is profile, not FLOPS |
| **cloud** | the harness is local and so are the 22 gates; moving the measurement to the cloud would change the instrument |
| **QUIC** | it has been blocked since Phase 6 and it does not touch specialisation; routing does not wait for the transport |
| **distributed training** | telomerase merges already-trained adapters; `v5.0` measures choice, not training |
| **the NCM** | closed as a compressor; reopening it moves not one point of specialisation |
| **maximum-latency guarantee** | it is a promise of `v4.0` and of ADR 0002, not of `v5.0` |
| **multi-judge consensus** | a better judge yes; three judges voting add failure surface without adding information |
| **rewriting the scheduler** | Halda placement already meets its criterion; the problem is in what is known about each cell |

The list is as important as the vision: **`v5.0` is achieved with better information about the cells
that already exist**, not with a new architecture.

## 6. Milestones

Ordered by what they move, not by how they look. The percentage in the last column is the one
`scripts/compute-progress.py` will recompute once the milestone is done.

| milestone | version | what it moves | figure that closes it |
| --- | --- | --- | --- |
| map before the kilometre | `3.9.0-rc2` | nothing: it makes what already exists measurable | `37.56 %` checked by step 22 |
| non-negotiable rules in the code | `4.0.0` | nothing: it prevents going backwards | 6 `doc(alias = "regla_X")` and a gate that looks for them |
| **finite and checked backlog** | `4.0.0` | nothing for the product: it keeps debt from growing | **≤15 open** with owner and date, step 24 ([ADR 0045](../adr/0045-backlog-is-finite.md)) |
| **executable inventory** | `4.0.1` | nothing for the product: every ticket with its evidence | **151 checkers, 0 orphans**, step 25 ([ADR 0055](../adr/0055-no-orphan-tickets.md)) |
| ARM64 compiled | `4.0.1` | Phase 2: unblocks route C in software | a **7 247 808 B** binary, `e_machine = 0xb7` ([ADR 0054](../adr/0054-route-c-nature-changed.md)) |
| ARM64 tested on a board | `v5.0` | Phase 2 hardware | `uname -a` from the board running that binary |
| Docker lab executed | `v5.0` | Phase 2 hardware | step 17 stops being static |
| two machines, real failover | `v5.0` | Phase 2 hardware | a node dies and the request survives |
| cell profile with more than 5 probes | `v5.0` | Phase 1 routing | specialisation **> 0** with the active judge |
| organism > best cell | `v5.0` | the thesis | constant 0.5645 → ensemble > 0.5645 |

The four hardware milestones are deployment. The `v5.0` ones are measurement. **None of the six is a
new capability**, and that is deliberate: the project is not short of ideas, it is short of evidence
about the ones it already has.

## 7. How what is missing is managed

A project that measures itself also has to measure **its own task list**, and for five prompts it did
not: 121 tickets were opened and 63 were closed, and every session repeated the same work with a
different number. `v4.0.0` replaces the ticket counter with a limit, with four rules
([ADR 0045](../adr/0045-backlog-is-finite.md)):

1. **At most fifteen open** ([`backlog.md`](operations/backlog.md)). If one is opened, another is
   closed. It is not a goal: it is a constraint applied at opening time.
2. **Each one with an owner (file), a date, a closing criterion and a removal criterion.** A ticket
   without an owner does not exist.
3. **What is abandoned is documented with an ADR**, with what was tried and when it would be
   reopened. It does not disappear.
4. **The release is issued with the backlog managed, not with the backlog at zero.** Tying the
   publication of the project's state to a research experiment is what left three prompts unpublished
   and a backlog growing.

And a gate checks it: step 24 of `verify.sh` fails if there are sixteen open, if a row declares no
owner or no date, or if a removed ticket cites an ADR that does not exist. **A rule without a command
is not followed**; that lesson was already learned for the eleven code rules and was still missing for
the list.

## 8. How a ticket is closed

Step 24 controls **how many** tickets are open. `v4.0.1` added what was missing: controlling whether
the others **are truly closed** ([ADR 0055](../adr/0055-no-orphan-tickets.md)).

Each of the 151 rows of the inventory declares one of four states and a shell command that backs it:
`test -e <ruta>`, `ls docs/adr/NNNN-*.md`, `git cat-file -e <commit>` or a row of `backlog.md`.
`scripts/audit-tickets.py` **executes them all** and publishes the result. A row whose checker fails is
not closed: it is an **orphan**, and with a single one there is no release.

Two details that keep this from being decoration:

1. **The generator refuses to invent a checker.** If a row cites no path, no ADR, no commit and no
   metric, `build-ticket-inventory.py` **fails** instead of writing a `true` that would always pass.
   Seven rows fell into that case and were declared by hand, with their reason written in the code.
2. **The negative control is tested.** Four rows with impossible checkers —path, ADR, commit and
   backlog row that do not exist— come out `huerfano`, and a fifth good one comes out `cerrado`.

Prompt 70 asked for «158 tickets». Counted from the titles of the five source prompts they are
**151** (121 inherited plus 30 from prompt 69, which had thirty and not thirty-two). The inventory
publishes 151 and the statement is corrected, which is exactly what the gate exists to do.
