# ADR 0225 · The pool was the ceiling

- **Date:** 2026-11-15
- **Status:** Accepted
- **Round:** 97 (phase 3)
- **Rules:** R14, R71, R73, R152, R167, R173
- **Related:** [0179](0179-control-corregido-por-su-artefacto.md) (the release condition), [0224](0224-route-a-closes-falsado.md)
  (route A closes `falsado`, route D enters into force), [0104](0104-fragile-or-artifact.md) (a bank
  that knows the answer finds the answer), [0157](0157-axis-resolution.md) (Σ resolutions < 2,00)

## Context

Round 96 closed with a figure that nobody could move: **71 of 140 tasks** are resolved by **no cell**
in the pool. Nineteen of twenty in `creatividad`, fifteen of twenty in `conocimiento`. The capacity
axis can therefore only move over the **22 discordant** tasks, which is **15,7 %** of the bank.

Nobody had ever published **which models** those cells are. The pool was named by cell
(`llama-3.2-3b`) and not by model, which leaves open exactly the case R173.2 forbids: two
quantisations of the same model counted as two distinct cells in order to fake heterogeneity.

The prompt for this round named **route B** — "the pool" — as one of four routes to the minor, with
140 generations and the criterion `modelos_distintos ≥ 2` plus `≥ 1 of the 71` resolved. This ADR
records what the phase measured and why the route closes.

## The decision

> **The pool publishes its table, its homogeneity and its ceiling, and the ceiling is a property of
> the pool and not of the composition. A seventh cell was measured and it does not raise the ceiling,
> so route B closes `propuesta_con_ADR` with a model that is not on disk.**

Five obligations, all checkable (step **152**, `--solo-pool-heterogeneo`):

1. `examples/pool-v97.json` carries the table `celula | modelo | familia | sha256 | bytes`, and the
   `sha256` is **computed by reading the file**, never copied. A hash that cannot be re-derived looks
   like the hardest figure of all and nobody checks it.
2. `modelos_distintos` is **counted from the table** by the rule, not believed from the artefact — the
   round-87 lesson: a field that is published and never read leaves the figure high.
3. **Two rows with the same `modelo` and different `celula` cannot be counted as two models.**
4. `pool_homogeneo` is `true` **if and only if** the table has one model.
5. The axis ceiling `discordantes / tareas` is published **next to the pool**.

## What the table says

**Seven cells, seven distinct models, and no model with two quantisations.**

| cell | model | family | bytes |
| --- | --- | --- | ---: |
| `llama-3.2-3b` | `llama-3.2-3b` | llama-3.2 | 2 019 377 696 |
| `qwen2.5-3b` | `qwen2.5-3b` | qwen2.5 | 2 104 932 768 |
| `qwen2.5-0.5b` | `qwen2.5-0.5b` | qwen2.5 | 491 400 032 |
| `qwen2.5-coder-0.5b` | `qwen2.5-coder-0.5b` | qwen2.5-coder | 491 400 064 |
| `smollm2-360m` | `smollm2-360m` | smollm2 | 270 590 880 |
| `smollm2-135m` | `smollm2-135m` | smollm2 | 105 454 432 |
| `qwen2.5-coder-1.5b` | `qwen2.5-coder-1.5b` | qwen2.5-coder | 1 117 320 768 |

**Two figures are published, not one.** `modelos_distintos` = **3** among the consulted cells is what
R173.2 asks for; but two of the three are **Qwen2.5 at different sizes**, so `familias_distintas` =
**2** is the stricter reading and it travels in the same table. Publishing only the favourable one
would be round 95's defect with a different subject.

**No model on this disk has two quantisations**, so the collapse rule had nothing to collapse. Saying
so is the difference between *"the rule was applied"* and *"the rule was applied and it happened to
change nothing"*.

## The candidate, and the figure that decides

`qwen2.5-coder-1.5b` is the only one of the seven that was **on disk and not in the dump**. It was
measured in round 81 on 50 tasks and failed R71, which is why it never entered the pool. The phase
measured it on the **140** tasks under the **same generation contract** (system message
`ee21afed…`, `max_tokens` 96, `temperature` 0.0, `/v1/chat/completions`, the same judge), verified
field by field before scoring.

| cell | resolved |
| --- | ---: |
| `llama-3.2-3b` | **58/140** |
| `qwen2.5-coder-1.5b` (candidate) | **47/140** |
| `qwen2.5-3b` | 45/140 |
| `qwen2.5-0.5b` | 35/140 |
| `qwen2.5-coder-0.5b` | 34/140 |
| `smollm2-360m` | 27/140 |
| `smollm2-135m` | 6/140 |

Third of seven. And then the only question that matters:

> **Of the 71 tasks no cell resolves, the candidate resolves 2.**

At its own base rate of **0,3357**, chance alone would give **23,8**. The probability of observing
`k ≥ 2` is `P = 1,0000`; the minimum detectable count is **31**, which is impossible for a cell that
resolves 47 of 140. **The candidate does not add a single new task: it resolves a subset of what the
others already resolved.**

### Why this closes the route and does not merely disappoint it

A cell that resolves 47 of 140 and **2** of the unresolved ones is not complementary — it is
**correlated**. That is the definition of a homogeneous pool that happens to have seven names: the
same blind spots. No composition, however clever, can invent what no cell knows, and the seventh
cell knows exactly what the other six know.

**Route B closes `propuesta_con_ADR`**: raising the ceiling needs a model whose *family* differs and
whose *knowledge* differs, and that model is not on disk. The concrete proposal is a 7B-class model
of a family absent from the pool (Mistral or Phi), with its download cost declared.

## The denominator defect the phase caught in its own numbers

**This is the most important paragraph of this ADR.**

The first run appended the candidate's 140 rows to `examples/emergence-raw-v2.json`, which is the
natural thing to do: it is the dump the whole round reads. And the axis **moved**:

| | before | after |
| --- | ---: | ---: |
| discordant tasks | **22** | **20** |
| `solo_router` | 11 | **9** |
| axis state | 0,5000 | **0,5500** |

Nothing in the product changed. What changed is that `qwen2.5-coder-1.5b` carries a round-81 note of
**0,6419**, which puts it in the **top three** and pushes `qwen2.5-0.5b` (**0,6159**) out. The
consulted set is chosen by that note, so **adding a measurement silently changed the instrument**.

That is round 78's error in a new dress — the denominator chosen after seeing the numerator — and it
would have been worth **+0,05 of axis state that nobody earned**. Two consequences, both now built:

1. The candidate's rows live in `examples/candidato-v97-raw.json`, **outside** the published dump,
   and `candidato-v97.py` **aborts** if the candidate appears inside `emergence-raw-v2.json`.
2. The movement is **published** as a figure with its name — `si_entrara_en_el_pool` — explicitly
   labelled `no_es_una_ganancia`, so that the next round cannot mistake it for a gain.

## The budget, executed (R166)

| | generations |
| --- | ---: |
| declared for the phase | 140 |
| executed: rehearsal on a copy, 2 tasks | 2 |
| executed: first real run, **wrong destination** | 140 |
| executed: correct run | 140 |
| **total executed** | **282** |
| returned to the round | 0 |

**Both overruns are published with their cause.** The rehearsal existed to test the `--solo` path
before paying 140 generations, and it was worth it: it found that `--solo` **did not append** but
rewrote the dump with only the new cell, which would have destroyed 840 published answers. The first
real run used the harness's default destination (`emergence-raw.json`, superseded) instead of `-v2`;
the rows were real, the contract identical, but the dump was restored and the run repeated so that no
figure had to be transplanted by hand. `--solo` now **requires** `--json` named explicitly.

## Consequences

- Step 152 checks the pool's table, the counted heterogeneity and the published ceiling.
- The axis ceiling stays at **22/140 = 15,7 %** and route B is closed until a model of another family
  is available.
- **Route D is the only route in force** ([0224](0224-route-a-closes-falsado.md)).
- Round 98 cannot open with "one more cell" (R174.3): the proposal names a family, not a size.
