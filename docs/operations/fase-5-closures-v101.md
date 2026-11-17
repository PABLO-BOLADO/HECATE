# Round 101 · phase 5 · the concurrency curve declares its own resolution, and it corrects round 100

**Phase range:** T59–T64 · 6 tickets · estimated 6 h · **0 bank generations** · artefact
`examples/concurrencia-v101.json` · rule **R195** demonstrated red, and it bit this phase's own
artefact before it was satisfied.

## 1 · What round 100 could not say

`examples/concurrencia-v100.json` published four levels with **one measurement each** and a headline
of **3,834×** between one and eight requests in flight:

```json
{"nivel": 1, "tokens_s_agregado": 29.593, "p95_ms": 1618.08}
```

One observation per level cannot separate a real difference from the rig's own noise. This phase
repeats **every level five times** and, separately, repeats **the whole curve three times** inside the
same engine session — because a within-run band says nothing about whether a number reproduces.

## 2 · The curve

Backend `cuda`, `n_gpu_layers: 99`, 48 output tokens, `llama-server 0.7.0-dev`, three complete runs.

| level | reps | p50 (ms) | **p95 (ms)** | **aggregate tok/s** | ±p95 (ms) | ±tok/s | factor |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 5 | 1 324,18 | **1 324,18** | 36,22 | 371,72 | 13,67 | 1,00 |
| 2 | 5 | 932,40 | **932,71** | **102,85** | 81,83 | 8,40 | 2,84 |
| 4 | 5 | 1 361,22 | **1 361,89** | **140,87** | 153,79 | 14,62 | **3,89** |
| 8 | 5 | 2 356,79 | **3 115,65** | 123,07 | 402,83 | 15,56 | 3,40 |

## 3 · The between-run table, which is the point

| level | tok/s across the three runs | spread as % of the median |
| ---: | --- | ---: |
| 1 | [36,22 – 52,44] | 39,3 % |
| 2 | [41,79 – 102,85] | **142,3 %** |
| 4 | [113,46 – 142,33] | 20,5 % |
| 8 | [117,72 – 139,81] | 17,9 % |

| comparison | ranges | overlap? | what it means |
| --- | --- | --- | --- |
| 1 → 2 | [36,2 – 52,4] vs [41,8 – 102,8] | **yes** | not assertable: level 2 sometimes hitches |
| 2 → 4 | [41,8 – 102,8] vs [113,5 – 142,3] | no | **asserted** |
| 4 → 8 | [113,5 – 142,3] vs [117,7 – 139,8] | **yes** | **not assertable**: the rates are indistinguishable |

**Level 2 hitches.** In two of the three runs it delivered ~42 tok/s instead of ~103, with p95 at
2 296 ms instead of 877. That single instability is larger than every difference the curve was built to
detect, and it is the honest answer to «does concurrency pay».

## 4 · What the phase concludes, and it corrects round 100

1. **The rate improves from 1 to 4 and stops.** 36,22 → 102,85 → **140,87** tok/s, with only the
   2 → 4 step clearing its between-run ranges.
2. **Level 8 is not faster than level 4.** Their ranges overlap completely, and the aggregate is
   **lower** in this run (123,07 against 140,87) without that difference being assertable either.
3. **Level 8 is measurably worse in the tail: +1 753,8 ms of p95 against a band of 402,8 ms** — 4,35×
   the resolution, and asserted in every run.
4. **Round 100's 3,834× is not reproduced as a claim about level 8.** This measurement puts level 4 at
   **3,89** and level 8 at **3,40**, and neither comparison between them is assertable. What survives
   is the part round 100 also saw at lower levels; what does not survive is asserting a factor at eight
   requests when the runs disagree by more than the difference.

**That is a correction of a previous round's headline, published as a correction** (R11, R14: the
instrument changed, so this is a different measurement and it says so).

## 5 · The instrument bit itself first

R195 was satisfied only on the third attempt, and each rejection was a real defect in **my own**
artefact:

1. **First attempt:** the level published flat `mediana_p95_ms` and a **single global** `delta_minima`.
   R195 rejected it. The rule was right: a global band pooled level 1's 371,7 ms of spread with level
   2's 81,8 ms and described neither. With the global band, the real 2 → 4 improvement
   (+429,2 ms) was **hidden**.
2. **Second attempt:** per-level bands, but the **aggregate's** resolution was never estimated — and the
   aggregate is exactly what the factor is computed from. Two runs gave 140,25 and 110,42 tok/s at
   level 4: wider than the difference the factor presumed.
3. **Third attempt:** level 1 was published as `un_punto` because the base rate is not known when the
   first level is measured, and that made `completo` false and **silenced every comparison in the
   curve**. A control that switches itself off.

A fourth defect was in the bookkeeping: the first run went only into `filas`, so the stability table
was computed from runs 2 and 3 and published `corridas: 2` of three, with a shortened range.

## 6 · The tickets

| ticket | state | artefact | what was done | figure |
| --- | --- | --- | --- | --- |
| **T59** | propuesta_con_ADR | `examples/ruta-confianza-v101.json` | the latency regime change needs a `latencia-v101.json` built from the streaming path, and the lab's probe sends `stream: false`; the route carries R174's four fields instead of faking a `ttft` from a total | 0 of 4 fields measured |
| **T60** | propuesta_con_ADR | `examples/ruta-confianza-v101.json` | the three missing measurements (`ttft`, `streaming_first`, the first-chunk charge) all need the same streaming instrument; named as **one** route, not three | 3 measurements, 1 instrument |
| **T61** | propuesta_con_ADR | `examples/concurrencia-v101.json` | `ttft_p50` against the 150 ms goal cannot be read from `stream: false`; the curve publishes the **whole-request** p50 (932,40 ms at level 2) and says so in `lo_que_esto_no_dice` | 932,40 ms total, not ttft |
| **T62** | propuesta_con_ADR | `examples/concurrencia-v101.json` | `streaming_first` is not charged by any of the 25 items today; published rather than dropped | 0 of 25 items read it |
| **T63** | cerrado | `examples/concurrencia-v101.json` | the curve with five repetitions per level **and three complete runs**, each level with its own `delta_minima` for p95 **and** for the rate, plus a between-run overlap table | 4 levels × 5 reps × 3 runs |
| **T64** | cerrado | `scripts/rojo-reglas-v101.py` | R195 demonstrated red, then satisfied — and it rejected the artefact twice for real reasons before accepting it | 5 of 5 rules bite |

**Totals: 2 `cerrado` · 4 `propuesta_con_ADR` · 0 `falsado` · 0 `abierto` · 0 `prohibido`.**

## 7 · Why four tickets are routes and not measurements

The prompt budgeted **40 generations** for this phase. Not one was needed for the curve: it probes the
engine directly. The four blocked tickets share a single missing thing — **the streaming path is not
instrumented**. The lab's probe sends `stream: false` and reads `usage` at the end, so there is no
first-chunk timestamp to subtract. Deriving a `ttft` from a total and publishing it as a first-token
latency is the ADR 0086 defect with a new name.

The route with its four R174 fields is `examples/ruta-confianza-v101.json`.

## 8 · Budget (R124, R166)

| concept | value |
| --- | ---: |
| generations declared for this phase | 40 |
| generations executed | **0** |
| why zero was enough | it probes the engine; it builds no bank |
| the 40 stay unspent | returned to the round's balance, not carried as if spent |
