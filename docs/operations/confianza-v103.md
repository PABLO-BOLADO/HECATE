# Does the engine return the confidence? · round 103

> **T42, T43, T44, T45, T46, T47** · artifact `examples/confianza-v103.json`, produced by
> `scripts/sonda-confianza-v103.py`. **3 generations** of the 40 declared.
>
> **Round 103 · 19 November 2026.** This document is the new version **alongside**
> [`traspaso-p104.md`](traspaso-p104.md), which is a dated record and is not rewritten (R123).

## 1 · The question, and only the question

`capacidad_solo_tejido` is worth **3,00 points** of margin and cannot be claimed because the axis is
`medible: false` (`p = 1,0`) and because **nobody had tested whether the engine actually returns the
`confianza`** the contract needs. Round 99's own note said the aggregation only wins when the base is
ordered by a declared `confianza`, and `CompletionResponse` does not carry one.

This round asks **one thing**: on the path the node really uses, does `llama-server` return log
probabilities? Two different answers must give two different confidences, and asking without the
flag must give `null`.

**It does not measure the axis and does not claim the 3,00.**

## 2 · The answer: yes, the field arrives filled

| prompt | confidence | generation |
| --- | ---: | ---: |
| `Name the capital of France in one word.` | **0,738676** | 1 |
| `Write a long sentence about the colour blue.` | **0,531803** | 2 |
| the first prompt, **without** the flag | **`null`** | 3 |

- **Two distinct values** for two distinct answers: the field distinguishes, which is the whole
  point. A constant would have been as useless as a `null`.
- **`null` without the flag**, not a zero: the contract's absence is representable (R190).
- **Identity of the instrument** (R184, R185): `llama-server.exe` at
  `C:/hecate-engines/llama.cpp/build/bin/`, `version: 0.7.0-dev (build 1, commit 19cce69)`,
  `n_gpu_layers = 0` (CPU), `n_probs = 5`, model `qwen2.5-0.5b-instruct-q4_k_m.gguf`.

**Prediction P5 is fulfilled.** It said the probe returns two distinct values and `null`; it does.

## 3 · The defect found on the way, and why it matters more than the answer

**The first run published `falsado`, and it was my bug, not the engine's.** The parser looked for
`completion_probabilities[].probs[].prob` — a shape this build does not produce. The actual shape,
inspected on the raw response, is **one entry per token with `logprob` at the root of the entry** plus
`top_logprobs` beside it; the probability is `exp(logprob)`.

```text
{"id": 358, "token": " I", "logprob": -1.6258082389831543, "top_logprobs": [...]}
```

A red that comes from the instrument's own bug is not a red. Had this gone out, the round would have
closed item 9 as uncollectable **for a reason that was false**, and round 104 would have inherited a
closed door that was never locked. The lesson is the mirror of the round's own: *a green test without
the real judge is not green* — and **a red without the real parser is not red**.

The version string had the same class of defect: `--version` writes to **stderr** and leaves stdout
empty, so the first artifact said `(sin version)`. Fixed; an artifact without its instrument's
identity cannot be audited.

## 4 · What this buys — and what it explicitly does not

**It buys a precondition.** Round 104 can now cable a confidence instead of discovering halfway that
the field is empty. That is worth having and it is worth **zero points today**.

| | value |
| --- | ---: |
| `capacidad_solo_tejido` margin | 3,00 |
| what this round claims | **0,00** |
| capacity before / after | 70,43 / 70,43 |

The route is now a **`proposal_with_ADR`**, filed as [ADR 0271](../adr/0271-the-confidence-route-for-round-104.md),
with its five fields. It says «round 104» in every one of them.

## 5 · The budget, executed and returned

| ticket | declared | executed | returned | reason written |
| --- | ---: | ---: | ---: | --- |
| T43 · confidence probe, real engine | **40** | **3** | **37** | the probe answers with two prompts and a control; the rest was for measuring the *axis* (140 × 2 = 280), which is a round, not a precondition |

`examples/presupuesto-v103.json` publishes it. `pendiente` is **0**, and it is not zero by
construction: each returned row carries its own `devuelta_por`, so a row without a written reason
would count as pending against the ceiling of 500 (R124).

## 6 · What this does not say

It does not say the tissue is better. It does not say the 22 discordant tasks will resolve. The
axis's own resolution table still says **83 of 140** are needed and **11** are achieved: **72 tasks
short**, which is not a matter of 0,8 points.
