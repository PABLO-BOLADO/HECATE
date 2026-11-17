# Round 101 · phase 3 · the mean log-probability is the confidence, and it costs nothing

**Phase range:** T35–T44 · 10 tickets · estimated 8 h · **0 generations spent** · base `v4.3.17`
(`3a87168`) · artefact `examples/logprob-v101.json` · ADR
[0259](../adr/0259-the-mean-log-probability-separates-resolved-answers.md).

## 1 · The phase in four lines

The formula carries two items whose judge was retired in round 72 — `calibracion` (weight 0,04,
margin **1,3196**) and `robustez_en_dificil` (0,04, margin 1,8980). Re-scoring the stored answers
with the live judge costs **zero generations**, and the dump already carries `confianza =
exp(mean logprob)`. So phase 3 asked the only question the round could afford: **does that confidence
separate the answers the judge calls resolved from the ones it does not?** It does, at **AUC
0,8021**, and the answer's length **anti-predicts** it at **0,3822**.

## 2 · The arithmetic of the lever (R133)

| quantity | value | source |
| --- | ---: | --- |
| `calibracion` margin | **1,3196** | `compute-capacity.py --json` item 14 |
| `robustez_en_dificil` margin | 1,8980 | idem, item 15 |
| missing for R38 at `70,44` | **0,48** | `70,92 − 70,44` |
| generations this phase cost | **0** | `logprob-v101.json` → `generaciones` |

The margin is not paid here. Section 6 says why, and it is not a formality: the AUC measures the
**ordering** and `calibracion` reads an **ECE**, which measures the **values**.

## 3 · The measurement

Executed with:

```bash
.venv/Scripts/python.exe scripts/logprob-v101.py --escribe
```

| candidate | AUC | 95 % interval | reading |
| --- | ---: | --- | --- |
| **mean log-probability** | **0,8021** | [0,7683, 0,8361] | carries real information |
| the judge's own note | 1,0000 | [1,0, 1,0] | tautology, published to be seen as one |
| the answer's length | **0,3822** | [0,3312, 0,4311] | **anti-predictive** |

**840 rows · 205 resolved (0,2440) · 6 cells × 140 tasks · bootstrap over rows, 2 000 replicas,
seed 101.**

The risk-coverage curve, monotone in both directions:

| coverage | rows | minimum confidence | accuracy | lift |
| ---: | ---: | ---: | ---: | ---: |
| 10 % | 84 | 0,9826 | **0,7262** | **2,98×** |
| 20 % | 168 | 0,9440 | 0,5952 | 2,44× |
| 30 % | 252 | 0,8907 | 0,5159 | 2,11× |
| 50 % | 420 | 0,7344 | 0,3976 | 1,63× |
| 70 % | 588 | 0,4932 | 0,3282 | 1,35× |
| 100 % | 840 | 0,0002 | 0,2440 | 1,00× |

## 4 · The tickets

| ticket | state | artefact | what was done | figure |
| --- | --- | --- | --- | --- |
| **T35** | cerrado | `docs/adr/0259-the-mean-log-probability-separates-resolved-answers.md` | traced the lever from the round's trigger to the item: `n_probs` → `calibracion` → margin 1,3196 → and named that the product carries `CONFIANZA_DESCONOCIDA = 0.5` today | margin 1,3196 against a gap of 0,48 |
| **T36** | propuesta_con_ADR | `examples/ruta-confianza-v101.json` | verified that the engine already returns `logprobs` when asked (`measure-emergence.py:272` sends `logprobs: true`), and that the product's body does **not** (`llama_cpp.rs:71-79`); carrying it needs `confianza: Option<f32>` in `CompletionResponse`, which is a contract change | 0 of the 5 body fields carry `n_probs` |
| **T37** | cerrado | `examples/logprob-v101.json` | read the mean log-probability of all 840 stored rows and re-scored each with the live `TaskJudge` (three components) | 840 rows, 0 errors, 0 generations |
| **T38** | cerrado | `examples/logprob-v101.json` | measured the AUC against `resuelta` with a sealed threshold of 0,65 and a bootstrap interval | **0,8021** [0,7683, 0,8361] |
| **T39** | cerrado | `examples/logprob-v101.json` | published the risk-coverage curve at six coverages, with the minimum confidence each retains | 10 % → 0,7262 acierto, 2,98× |
| **T40** | cerrado | `examples/logprob-v101.json` | named and measured the two candidates that had to be discarded: length (**0,3822**, anti-predictive) and the judge's note (1,0000 **by construction**) | length AUC 0,3822 < 0,5 |
| **T41** | cerrado | `docs/adr/0259-the-mean-log-probability-separates-resolved-answers.md` | verdict with its named mechanism: the signal **exists**; the item `calibracion` is **not** paid, because an ECE is not an AUC | P4 cumulative: `p4_cumple: true` |
| **T42** | cerrado | `examples/ruta-confianza-v101.json` | wrote what round 102 needs, with its four R174 fields | 4 fields, owner and date |
| **T43** | cerrado | `examples/logprob-v101.json` | the artefact declares its origin, its judge, its model set and its threshold | `emergence-raw-v2.json`, `TaskJudge`, 6 cells |
| **T44** | falsado | `scripts/rojo-reglas-v101.py` | tried to demonstrate a rule red over this artefact and found **no rule reads `examples/logprob-v101.json`**: the five rules of the round govern utilisation, concurrency, versatility, prediction quotients and a hung judge, and none governs an AUC | 0 rules over 1 artefact |

**Totals: 8 `cerrado` · 1 `falsado` · 1 `propuesta_con_ADR` · 0 `abierto` · 0 `prohibido`.**

## 5 · T44, which is a finding and not a chore

The instruction was to demonstrate R197 red. Reading `check-rules.py` first, **R197 does not read
this artefact** — it reads `examples/predicciones-v101.json` and governs quotients that must declare
`modelo`, `longitud_respuesta` and `backend` per term. An AUC is not a quotient. Forcing a red here
would have been the defect the round-88 closure named: *a control that exists and does not govern is
not a control.*

So T44 closes **`falsado` with this table**, and the gap is written into round 102's route: an
`examples/logprob-v101.json` that publishes an AUC must be governed by a rule that demands the
**interval**, the **positive rate** and the **threshold declared before measuring**. Today nothing
demands them, and a round that publishes 0,8021 without its interval is indistinguishable from one
that publishes a number it liked.

## 6 · What the phase does not claim (R11, R75)

1. **`calibracion` is not paid.** The AUC is 0,8021; the item reads an **ECE**. At 20 % coverage the
   confidence is 0,9440 and the observed accuracy is 0,5952 — a gap of **0,35** that a fit would have
   to close before the item moves. The 1,3196 stays where it is and capacity stays at **70,44**.
2. **The product still carries 0,5.** Nothing on the request path changed. `llama_cpp.rs` sends five
   fields and `n_probs` is not one of them.
3. **The 840 rows are one configuration.** One model set, one sampler. The AUC is a property of that
   pair and does not transfer without re-measuring.

## 7 · Budget (R124, R166)

| concept | value |
| --- | ---: |
| generations declared for this phase | 0 |
| generations executed | **0** |
| cumulative executed in the round | 40 of 80 |
| the reason zero was enough | `examples/emergence-raw-v2.json` already holds the confidence |

## 8 · Closing checks

- `examples/logprob-v101.json` exists, parses, and publishes `generaciones: 0` with
  `por_que_cero_generaciones` written out.
- Every ticket row cites a real relative path (`check-fase.py` rejects `idem` and bare script names).
- The measurement is reproducible: fixed seed 101, 2 000 bootstrap replicas, no wall-clock input.
- Capacity unchanged: **70,44**. Ceiling cobrable unchanged: **20,56**.
