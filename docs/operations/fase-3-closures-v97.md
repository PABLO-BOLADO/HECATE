# Phase 3 · H3, the pool with its table — closing record

> **Round 97 · PROMPT 97.** T29–T38. Rules R14, R71, R73, R152, R166, R167, R173.
> **282 generations executed against 140 declared**, and both overruns travel with their cause (§8).
>
> Verification: `python scripts/check-fase.py 3`

## 1 · What the phase asked, in one line

Publish the pool with its table for the first time — **which models**, not just which cells — and
find out whether a seventh cell could resolve tasks that no cell resolves, because that is the only
thing that can lift the axis above its 22-task ceiling.

## 2 · The tickets

| ticket | estado | artefacto | what | figure |
| --- | --- | --- | --- | --- |
| **T29** | cerrado | `examples/pool-v97.json` | the inventory with its table | **7 cells · 7 distinct models · 0 re-quantised** |
| **T30** | cerrado | `examples/pool-v97.json` | is it homogeneous? | **no: 3 models, 2 families** among the consulted |
| **T31** | cerrado | `examples/pool-v97.json` | the axis ceiling, next to the pool | **22/140 = 15,7 %** |
| **T32** | cerrado | `examples/pool-v97.json` | which model would add heterogeneity | `qwen2.5-coder-1.5b`, **1 117 320 768 B**, on disk |
| **T33** | cerrado | `examples/candidato-v97-raw.json` | measure the candidate on the 140 | **140 generations · 47/140** |
| **T34** | cerrado | `examples/candidato-v97.json` | does it resolve what nobody resolves? | **2 of 71 · p = 1,0000** |
| **T35** | cerrado | `examples/pool-v97.json` | P5 | `modelos_distintos` **3 ≥ 2** → **cumplida** |
| **T36** | cerrado | `examples/pool-v97.json` | the R173 artifact | 7 rows, all required fields |
| **T37** | cerrado | `scripts/check-rules.py` | R173 with its red | step **152** · `--solo-pool-heterogeneo` · **5 reds** |
| **T38** | cerrado | `docs/operations/fase-3-closures-v97.md` | the phase's budget, executed (R166) | 140 declared · **282 executed** · **0 returned** |

## 3 · T29 and T30 · seven cells, seven models, and none is a re-quantisation

**This is the first time the pool is named by model.** Until now it was named by cell
(`llama-3.2-3b`), and that leaves open exactly the case R173.2 forbids: two quantisations of the
same model counted as two distinct cells in order to fake heterogeneity.

```bash
$ .venv/Scripts/python.exe scripts/pool-v97.py
  celula                 modelo               familia            bytes  consultada
  llama-3.2-3b           llama-3.2-3b         llama-3.2    2,019,377,696         si
  qwen2.5-3b             qwen2.5-3b           qwen2.5      2,104,932,768         si
  qwen2.5-0.5b           qwen2.5-0.5b         qwen2.5        491,400,032         si
  qwen2.5-coder-0.5b     qwen2.5-coder-0.5b   qwen2.5-coder  491,400,064         no
  smollm2-360m           smollm2-360m         smollm2        270,590,880         no
  smollm2-135m           smollm2-135m         smollm2        105,454,432         no
  qwen2.5-coder-1.5b     qwen2.5-coder-1.5b   qwen2.5-coder 1,117,320,768        no

  modelos distintos (consultadas): 3
  familias distintas (consultadas): 2
  pool homogeneo: False
  techo del eje: 22/140 = 15.7% del banco puede moverse
```

**`sha256` is computed by reading the file, never copied.** If the model directory were absent, the
artifact would publish `null` with its reason and `medido: false` — a hash that is invented is the
worst class of figure, because it looks like the hardest one and nobody re-derives it. All seven were
found on disk, so `medido` is `true`.

**Two figures are published, not one.** `modelos_distintos` = **3** is what R173.2 asks for; but two
of the three consulted cells are **Qwen2.5 at different sizes**, so `familias_distintas` = **2** is
the stricter reading and it travels in the same table. Publishing only the favourable one would be
round 95's defect with a different subject.

**No model on this disk has two quantisations**, so R173.2's collapse rule had nothing to collapse.
Saying so is the difference between *"the rule was applied"* and *"the rule was applied and it
happened to change nothing"*.

## 4 · T31 · the ceiling, in the same table as the pool

**22 of 140 tasks can move** — **15,7 %**. The other **71** no cell resolves, and **47** all three
resolve. **The axis ceiling is a property of the pool, not of the composition.**

No aggregation strategy, however clever, can invent what no cell knows. That is why the phase spent
its generations on a **cell** and not on another strategy.

## 5 · T32, T33 and T34 · the candidate, and the figure that decides

`qwen2.5-coder-1.5b` is the only one of the seven models that was **on disk and not in the dump**. It
was measured in round 81 on 50 tasks and **failed R71** (`delta −0.0852`, `p = 0.7773`, `×3.0491`
tokens), which is why it never entered the pool.

**T33 measured it on the 140**, under the same contract as the other six cells, verified field by
field **before** scoring:

| field | value |
| --- | --- |
| endpoint | `/v1/chat/completions` |
| system message | `examples/instruccion-sistema.txt`, `sha256 ee21afed…` |
| `max_tokens` | 96 |
| `temperature` | 0.0 |
| bank | `benchmark_quality.rs`, 140 tasks |
| judge | `mesh_quality::benchmark_quality::TaskSetEvaluator` |

| cell | resolved | fraction |
| --- | ---: | ---: |
| `llama-3.2-3b` | **58/140** | 0,4143 |
| `qwen2.5-coder-1.5b` ← candidate | **47/140** | 0,3357 |
| `qwen2.5-3b` | 45/140 | 0,3214 |
| `qwen2.5-0.5b` | 35/140 | 0,2500 |
| `qwen2.5-coder-0.5b` | 34/140 | 0,2429 |
| `smollm2-360m` | 27/140 | 0,1929 |
| `smollm2-135m` | 6/140 | 0,0429 |

Third of seven. And the only question that matters:

> **Of the 71 tasks no cell resolves, the candidate resolves 2.**

At its own base rate of **0,3357**, chance alone would give **23,8**. `P(X ≥ 2 | 71, p0 = 0,3357) =
1,0000`, and the minimum detectable count is **31** — impossible for a cell that resolves 47 of 140.

**The candidate does not add a single new task: it resolves a subset of what the others already
resolved.** A cell that resolves 47 of 140 and 2 of the unresolved ones is not complementary, it is
**correlated** — the same blind spots with a different name. No composition can fix that, and this is
why the phase measured a cell and not a strategy.

### The verdict is governed by power, not by sign

The first version of the artefact said *"route B opens"* because `2 > 0`. That is exactly the error
R73 exists to prevent: **the figure crosses and the evidence does not**. The rule now requires
`p < 0,05`, and the artefact publishes `esperadas_por_azar`, `p` and `minimo_detectable` next to the
count, so the reader cannot see the 2 without seeing the 23,8.

## 6 · T35 · P5, with its figure

**`modelos_distintos` = 3 ≥ 2 → P5 cumplida.**

**And the prediction was the weaker question.** P5 asked whether the pool is homogeneous; it is not.
But homogeneity was never the real problem: **the 71 tasks nobody resolves are**, and that is what
T34 measured. A pool can be heterogeneous and still not know how to invent.

## 7 · T37 · R173, and what it catches

Step **152**, `--solo-pool-heterogeneo`. Five checks: the table carries `celula | modelo | bytes`
(and `sha256`); **`modelos_distintos` is counted from the table**, not believed from the artefact;
two rows sharing a model cannot be counted as two; `pool_homogeneo` is `true` exactly when there is
one model; the axis ceiling is published next to the pool.

**Five reds demonstrated and restored** in `scripts/rojo-reglas-v97.py`, each one failing **for its
own reason** (verified line by line, not just by exit code):

| red | message it must produce |
| --- | --- |
| two quantisations counted as two | `modelos con mas de una celula … (R173.2)` |
| `modelos_distintos` written by hand | `publica 9 modelos … la tabla tiene 7` |
| homogeneous declared with seven models | `pool_homogeneo es True y la tabla tiene 7 modelo(s)` |
| no ceiling | `no publica el techo del eje junto al pool (R173.4)` |
| cell without `modelo` | `llama-3.2-3b: no publica \`modelo\` (R173.1)` |

## 8 · T38 · the budget, executed (R166)

| | generations |
| --- | ---: |
| declared for the phase | **140** |
| rehearsal on a copy, 2 tasks | 2 |
| first real run, **wrong destination** | 140 |
| correct run | 140 |
| **total executed** | **282** |
| returned to the round | **0** |

**Both overruns are published with their cause.**

The **rehearsal** existed to exercise the `--solo` path before paying 140 generations, and it earned
its two. It found that `--solo` **did not append**: the flag's own help promised *"mide solo esta
celula y ANIADE sus filas al volcado que ya existe"*, and the code rewrote the dump with only the new
cell's rows. Had the run gone straight ahead, **840 published answers would have been replaced by
140**. The path is fixed (`--solo` now implies `--reanudar`, `_volcar` preserves the dated notes, and
the dead `componer_volcado` — a second implementation nobody ran — is gone).

The **first real run** then used the harness's default destination, `examples/emergence-raw.json`,
which is the superseded prompt-47 dump rather than `-v2`. The rows were real and the contract
identical, but no figure was transplanted by hand: the dump was restored from git and the run
repeated. `--solo` now **requires** `--json` to be named explicitly, with that exact reason in the
error message.

## 9 · The denominator defect the phase caught in its own numbers

**This is the most important paragraph of the phase.**

The first thing the harness does naturally is append the candidate's rows to
`examples/emergence-raw-v2.json`, the dump the whole round reads. Doing that **moved the axis**:

| | with 6 cells | with 7 cells |
| --- | ---: | ---: |
| discordant tasks | **22** | **20** |
| `solo_router` | 11 | **9** |
| axis state | 0,5000 | **0,5500** |

Nothing in the product changed. What changed is that `qwen2.5-coder-1.5b` carries a round-81 note of
**0,6419**, which puts it in the **top three** and pushes `qwen2.5-0.5b` (**0,6159**) out. The
consulted set is chosen by that note, so **adding a measurement silently changed the instrument**, and
it would have been worth **+0,05 of axis state that nobody earned**.

That is round 78's error in a new dress. Three things were built in response:

1. The candidate's rows live in `examples/candidato-v97-raw.json`, **outside** the published dump.
2. `candidato-v97.py` **aborts** if the candidate appears inside `emergence-raw-v2.json`, and also if
   the recomputed baseline is not exactly **71** and **22** (R14).
3. The movement is **published as a figure with its name** — `si_entrara_en_el_pool` — explicitly
   labelled `no_es_una_ganancia`, so that round 98 cannot mistake it for a gain.

**The published instrument did not move: `measure-eje-v95.py` still gives 11-11 and 22** after the
phase, because the dump was restored byte for byte.

## 10 · What the phase leaves

**The pool has a table, a ceiling and a price.** The ceiling is **22 tasks**; the candidate that *is*
on disk resolves **2 of the 71** where chance predicts 23,8, so **route B closes
`propuesta_con_ADR`** with a model of a **family absent from the pool** (7B Mistral or Phi) and its
download cost declared.

**Route D is the only route in force** (`docs/adr/0224-route-a-closes-falsado.md`). Round 98 cannot
open with "one more cell" (R174.3): the proposal names a family, not a size.

---

*Round 97 · phase 3 · 10 tickets · R173 at step 152 · ADR 0225.*
