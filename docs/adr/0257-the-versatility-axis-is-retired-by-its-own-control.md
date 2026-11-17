---
id: 0257
title: The versatility axis is retired by its own control, and its weight is not redistributed
status: accepted
date: 2026-11-18
round: 101
rules: [R11, R75, R121, R126, R190, R196]
supersedes: null
superseded_by: null
---

# 0257 · The versatility axis is retired by its own control, and its weight is not redistributed

## The mechanism, in the title, because a row without a named cause does not close (R169)

**The tissue loses to a single cell in both categories, and its negative control says the deficit is
partly an artefact of the pairing, not a property of the composition.** R121 therefore retires the
axis. It contributes zero and **its weight is not redistributed**.

## What was measured, and with what

`scripts/versatilidad-v101.py`, on the two banks round 88 sealed (`banco-matematicas-v87.json`,
`banco-razonamiento-v87.json`, 20 tasks each), scoring with the three-component judge
(`hecate.runtime.task_judge.TaskJudge`, ADR 0113: 0,40 correction + 0,40 reasoning + 0,20
calibration), and composing with round 82's self-consistency rule — reproduced, not improved,
because a different composition rule would make the comparison one between rules instead of
between pools.

The six existing cells' answers are round 88's dump, **re-scored and not re-generated**: 0
generations for the ablation, 40 for the new cell. Generating them again would have made the
comparison one between generations.

## The table

| category | best cell | note | tissue without the new cell | tissue with it | Δ without | Δ with | wins |
| --- | --- | ---: | ---: | ---: | ---: | ---: | :---: |
| `matematicas` | `llama-3.2-3b` | 0,7157 | 0,5190 | 0,3160 | **−0,1967** | **−0,3997** | no |
| `razonamiento` | `llama-3.2-3b` | 0,5057 | 0,3153 | 0,2995 | **−0,1903** | **−0,2062** | no |

**`ganadas` = `[]`, state `0 / 2` = 0,0000.** The item's margin is 2,00 points and the round collects
**zero** of it.

## The bar did not rise, and that is the one thing that went right

The trap declared at open was that adding a cell **also improves the best cell**, so a win could be
bought by lifting the bar. It did not happen: the new cell is 1,5B against the bar's 3B, and
`llama-3.2-3b` stays at **0,7157** and **0,5057** with the pool at seven. The composition got
**worse**, not the bar better.

Why worse: the composition rule is self-consistency, and a seventh voter with a different answer
distribution breaks majorities that six voters used to reach. A cell that cannot win on its own can
still **dilute** a majority. That is a real property of the composition and it is published instead
of hidden.

## The negative control, exercised for the first time

Round 88 published `senal_real: 0.0`, `senal_con_barajado: 0.0`, `caida: 0.0` with
`entra_en_la_formula: true`. With 0 of 2 there was no signal to shuffle, so the control had never
run. It ran this time:

| quantity | value |
| --- | ---: |
| real signal (mean Δ over the two categories) | **−0,3029** |
| shuffled signal (median of **50** replicas, task labels shuffled) | **−0,1904** |
| drop | **−0,1125** |
| outcome | **`artefacto`** |

The shuffled signal is **less negative** than the real one. Losing the answer–task pairing improves
the tissue's relative position, which means part of the deficit is a property of **the pairing the
bank imposes** and not of the composition. That is a statement about the instrument, and R75 has
three verdicts and no fourth: `efecto_real`, `fragil`, `artefacto`. This is `artefacto`.

Shuffling the **task label** does not validate composition (R106) — composition is validated by
ablation. It validates the **axis's signal**, which is the question R121 asks.

## The decision

```
decision              : retirado_por_su_control
entra_en_la_formula   : false
peso                  : 0,02
el_peso_no_se_redistribuye : true
```

R121 literally: an axis adds only if its control allows it; if `entra_en_la_formula: false` it
contributes 0 and **the weight is not moved**. Redistributing it would raise the capacity by
measuring nothing, which is the defect the rule exists to catch.

The capacity does **not** move: `versatilidad` already contributed `0,0000 × 0,02`, so retiring it
leaves **70,44** where it was. What moves is the ceiling: the collectable bound drops from **22,56**
to **20,56**, and `examples/techos-v101.json` published that second number **before this control
ran**, under `techo_cobrable_si_el_control_no_separa`. The instrument predicted its own brake.

## The two predictions, and why they are two rows

| prediction | verdict | what it means |
| --- | --- | --- |
| **P1** the tissue wins ≥ 1 of 2 categories | **falsified** | 0 of 2, with both deltas published and both below their resolution |
| **P2** the control separates: real > 0 and shuffled = 0 | **falsified** | real −0,3029, shuffled −0,1904: it separates **the wrong way** |

They were sealed as separate rows precisely for this case. Winning without a control would have paid
nothing; losing with a control that says `artefacto` means the axis **never measured what it
claimed**. That is worth more than the two points it promised, and it is the round's most useful
result.

## The resolution, declared before comparing (R126)

With 20 tasks per category, the minimum detectable delta from the observed spread of the judge's
notes is **0,1995** (`matematicas`) and **0,2003** (`razonamiento`), computed as
`1,96 · sqrt(2 · sd² / n)`.

Round 88's published deltas — **−0,0912** and **−0,1265** — are **below** their own resolution. This
ADR therefore says something round 88 could not: its deltas were **not distinguishable from zero**,
and the loss it published was a loss of point estimate, not a measured loss. The direction held; the
magnitude never did.

## The instrument moved, and it is declared (R14)

The judge that runs today is the three-component one (ADR 0113); the one that produced round 88's
figures was not. Re-scoring round 88's own answers with today's judge gives:

| category | best cell: published → re-scored | tissue: published → re-scored |
| --- | --- | --- |
| `matematicas` | 0,7446 → **0,7157** (−0,0289) | 0,6533 → **0,5190** (−0,1343) |
| `razonamiento` | 0,5696 → **0,5057** (−0,0639) | 0,4431 → **0,3153** (−0,1278) |

**The ranking is preserved and the absolute notes are not.** That is a change of instrument, and
R14 forbids re-measuring a falsification without reopening its ADR. Round 88's ADR is not reopened:
its conclusion — the tissue loses — **holds and strengthens**. What is added is that its magnitude
was overstated and its control was vacuous.

## What this ADR does not say

* It does not say the tissue cannot win. It says it does not win **with this pool, this composition
  rule and this bank**, and it names which of the three the control blames: the pairing.
* It does not retire `capacidad_solo_tejido` (3,00 points). That is a different item with a different
  instrument, and it is not touched by this control.
* It does not redistribute the 0,02. R121 forbids it and the capacity does not move.

## What would reopen it

A **new bank** whose answer–task pairing cannot be broken by shuffling the label — that is, tasks
whose score does not depend on which task the answer is attributed to. On such a bank the shuffled
signal would collapse to zero by construction and the real signal would be readable. Until then,
the axis stays retired and its 2,00 points stay outside the collectable ceiling.
