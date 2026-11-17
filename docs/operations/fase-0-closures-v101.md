# Phase 0 · Baseline, the budget closed and the predictions — closing record

> **Round 101 · PROMPT 101.** T1–T8. Rules R12, R72, R73, R123, R124, R126, R133, R166, R174,
> R176, R190, R193, R194, R195, R196, R197, R198.
> **Zero generations.**
>
> Verification: `python scripts/check-fase.py 0`

## 1 · What the phase asked, in one line

Reproduce the thirteen figures with their command, write the disagreement between the prompt and
the tree **before** touching a line, reproduce the twelve plan debts against the live formula, name
`versatilidad` inside the software ceiling, settle the 1412 against 1422, close the 980 inherited
generations, seal the seven predictions **before the first generation** and open round 101's book
without rewriting round 100's.

## 2 · The tickets

| ticket | estado | artefacto | what | figure |
| --- | --- | --- | --- | --- |
| **T1** | cerrado | `examples/metrics.json` | the thirteen figures, reproduced one by one | **4.3.17** · **4.4.0** · **10** crates · **1422** Rust · **967** Python · **176** steps · **1036** docs · **247** ADRs · **140** tasks · capacity **70,44** · `delta_sistema` **−1,21** |
| **T2** | cerrado | [`desacuerdo-p101.md`](desacuerdo-p101.md) | the disagreement, class per row, before the first commit | **10 rows**: 4 count · 1 arithmetic · 3 command · 1 concept · **1** premise that holds (ADR 247 / next free 0253) |
| **T3** | cerrado | `examples/plan-v101.json` · [`plan-v101.md`](plan-v101.md) | the twelve debts, margins recomputed against the live formula | `versatilidad` **2,0000 / 8 h = 0,2500**, first · 7 of 12 score · 5 cost hours and put no point |
| **T4** | cerrado | `examples/techos-v101.json` | both ceilings, with `versatilidad` named and classified | collectable **22,56** · software **89,6674** · hardware **73,7733** · with R196 applied **20,56** |
| **T5** | cerrado | `examples/tests-v101.json` | the 1412 against 1422, resolved | **1427** declared · **1422** listed · **1** name escaped by libtest · **1422 is correct** |
| **T6** | cerrado | `examples/presupuesto-v101.json` | the 980, closed | **980** inherited · **40 spent** · **940 returned** · **80 pending** (phases 1 and 5) |
| **T7** | cerrado | `examples/predicciones-v101.json` | the seven predictions, sealed | `sha256` **`f968f308…875e5`** · **7** predictions · verdict outside, in `predicciones-v101-resultado.json` |
| **T8** | cerrado | `rounds/v101/ledger.json` | the book, without touching round 100's | **7 phases · 72 tickets · 80 + 0 generations** · reparto **8+16+10+10+14+6+8** |

## 3 · T1 · the thirteen figures

Reproduced with `python scripts/check_metrics.py`, which compares them against `metrics.json` and
against the five documents that publish them. Eleven match the prompt exactly. Two moved, and both
moved **because of this round**, which is the honest direction:

| figure | prompt (§3.1) | tree | why |
| --- | ---: | ---: | --- |
| steps of the gate | 171 | **176** | the five rules of §4.2 (R194–R198) already carry their step. The prompt says so itself: «pasan a 176/171/169/164» |
| documents | 1035 | **1036** | this round's own `plan-v101.md`, generated |
| last rule | R193 | **R198** | R194–R198 are written, in the gate, and each one was shown red |

The four numbers travel together and the fourth is derived:
**176 / 171 / 169 / 164**, and `count-tests.sh` aborts if `STEP_TOTAL` does not match the number of
`section` invocations. Both sides were checked: `176` sections in the file, `176` declared.

## 4 · T3 · the plan, reproduced and not copied

Round 100 fixed its order before a formula for round 101 existed. `plan-v101.py --reproduce` reads
the live formula item by item and recomputes every margin instead of repeating the table:

```text
 1 versatilidad            2,0000 points /  8 h = 0,2500 /h   <- first
 2 nodos_fisicos           3,3333 points / 16 h = 0,2083 /h
 3 tokens_por_tarea        1,8590 points / 12 h = 0,1549 /h
 4 capacidad_solo_tejido   3,0000 points / 24 h = 0,1250 /h
 5 tareas_compuestas       3,9836 points / 40 h = 0,0996 /h
 6 cobertura_coste         4,0000 points / 60 h = 0,0667 /h
 7 ttft_p50                0,3571 points /  6 h = 0,0595 /h
 8-12 the five that cost hours and put no point (gate, iGPU/NPU, harness, composition, language)
```

The reproduction **found no margin that had moved**: the formula still publishes the same twelve.
What it reorders is the reading — `nodos_fisicos` is second by margin per hour and is the only row
that is blocked by hardware and not by hours (R10).

## 5 · T4 · `versatilidad` is not «unclassified», it is **measured and zero**

`techos-v99.json` published the software ceiling as **87,6674** and left `versatilidad` — a formula
item with a name, a weight of 0,02 and a margin of **2,00** — inside a bucket it called
*"sin clasificar"*. An item nobody classifies is an item nobody pays, so round 99's ceiling was
**2,00 points below its own arithmetic**.

| ceiling | value | how |
| --- | ---: | --- |
| total (100 − capacity) | **29,56** | `100 − 70,44` |
| what is not collectable (R190 class in brackets) | **7,00** | `cobertura_coste` 4,00 (by construction) + `coherencia` 3,00 (retired by its control) |
| **collectable** | **22,56** | 29,56 − 7,00 |
| if the control does not separate (R196) | **20,56** | 22,56 − 2,00, and this is the figure the round can actually pay |
| **software** | **89,6674** | 70,44 + 19,2274, with `versatilidad` inside |
| hardware | **73,7733** | 70,44 + 3,3333 (`nodos_fisicos` only) |

`versatilidad`'s class is **`medido_y_cero`**, and the artefact says why in the item's own words:
H1 measured it twice and lost it twice — 0,6533 against 0,7446 and 0,4431 against 0,5696. It is not
a bookkeeping zero; it is the project's central thesis, measured and lost.

## 6 · T6 · the 980, and the sentence in the prompt that cannot be true

The prompt's T6 says **«220 spent (40 concurrency, 140 `tokens_por_tarea`, 40 new) and 760
returned»**. Its own §9.1 says **«40 spent and 940 returned»**, and its §9.2 totals **80 new + 40
inherited = 120**. The two cannot both hold, and §9.1 wins because it is the section that reasons
block by block and gives each block its reason (row 5 of the disagreement file).

| block | inherited pending | spent | returned | pending | why |
| --- | ---: | ---: | ---: | ---: | --- |
| laboratory A/B, 4 arms × 140 tasks | 560 | 0 | **560** | 0 | the question was answered with 3–8 tasks per arm and the answer is a factor of 3,834 against 1 |
| concurrency, 4 levels × 140 tasks | 280 | **40** | 240 | 0 | 4 levels × 5 repetitions × 2 tasks give the resolution R195 demands; the other 240 measure the same thing with more tasks |
| `tokens_por_tarea`, two contracts × 140 | 140 | 0 | **140** | 0 | its net depends on a scored bank and a short contract, and without the net it is not wired (R164) |
| the specialist in the two banks (own) | — | — | — | **40** | phase 1 |
| the concurrency repetition (own) | — | — | — | **40** | phase 5 |
| **total** | **980** | **40** | **940** | **80** | **P7 measures the 80 reaching 0, not the prompt's 0 at open** |

A block is *returned* only with `devuelta_por` — a reason in words and the command that would have
spent it. A block with neither executions nor a reason stays **pending**, which is what R124 counts.
Round 100's own table computed `returned = declared − executed`, making the pending column zero by
construction; that defect is not repeated here, and it is why this table has **80** where the prompt
promised **0**.

## 7 · T7 · the seal, written before the first generation

```text
sha256(json.dumps(cuerpo, sort_keys=True, separators=(",", ":"), ensure_ascii=False))
  = f968f3082fbe5ff309a1a974d8f236d9d962a3df8f537cb01b23e597ca8875e5
```

With the default separators the hash does not reproduce, and a seal nobody can recompute is not a
seal. `--autoprueba` writes a verdict **inside** the body and shows that the hash changes and that
the detector fires: a seal never seen to break is not known to seal.

Each of the seven carries its `resolucion` — `n`, minimum detectable and why — because R126 forbids
affirming anything below it. P1 asks **1 of 2** as a movement of the score, **not** as significance:
with `n = 2` no two-tailed test separates 1 of 2 from chance, and that is said before measuring.

## 8 · What the phase changed in the tree

1. **Five rules in the gate**, and each one was shown **red**: `scripts/rojo-reglas-v101.py` injects
   one defect per rule and got `EXIT=1` five times, `todas_muerden: true`.
2. **Two defects of round 100's gate, found by running it.** Step 169 (R191) was **red** on
   `3a87168`: `arnes-v100.py --cuello` printed the bottleneck and never wrote it, so the artefact
   the rule reads had neither `cuello` nor `candidato`. The fix is at the writer, not at the rule.
   And five `regla_con_hueco` descriptions carried **backticks**, which bash executed: three
   `command not found` lines nobody had read.
3. **`estado-ronda.py` is read-only**, so round 101's book is opened with `inicia-ledger.py`, whose
   plan for a round is **data, not a script**.

## 9 · What this phase does not do

* It does not move the capacity: **70,44**, and R38 still needs **70,92**, which is **0,48** away.
* It does not spend a generation: the budget of the phase is **0**, and the artefact says so.
* It does not rewrite round 100's book, its ceiling artefact or its acts (R123).
* It does not promise the ceiling: 22,56 is a **bound**, not a plan, and with R196 applied the honest
  bound is 20,56 (R126).
