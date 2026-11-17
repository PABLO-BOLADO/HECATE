---
id: 0262
title: Five rules that bite, and a retired axis that does not come back without a new bank
status: accepted
date: 2026-11-17
round: 102
rules: [R14, R110, R121, R123, R169, R190, R198, R199, R200, R201, R202, R203]
supersedes: null
superseded_by: null
---

# 0262 · Five rules that bite, and a retired axis that does not come back without a new bank

## The mechanism, in the title, because a row without a named cause does not close (R169)

**Five rules were written, each wired to its own gate step, each given a row in `docs/verify.md`, and
each shown to return red on an artefact that breaks it — 7 of 7 demonstrations. The gate grows from
176 to 181 steps and from 77 to 82 unique flags. The axis `versatilidad` stays retired: its weight is
not redistributed, its ADR is cited and not rewritten, and the ceiling it moves is republished with
its non-collectable blocks named by class.**

## The five, and the defect each one closes

| rule | the defect, with its figure | what it demands | its flag |
| --- | --- | --- | --- |
| **R199** | layer 5 fires on **840 of 840** and sends **no** request | the fire rate, **recalculated** from its two integers, and a 100 % needs a contrast | `--solo-tasa-de-disparo` |
| **R200** | `UMBRAL_REVISION = 0.7` at percentile **94,29** in one cell and **60,00** in another | the percentile and a **derived** class; above 90 or below 10 is `mal_calibrado` | `--solo-umbral-contra-su-distribucion` |
| **R201** | an `AUC 0,8021` indistinguishable from a chosen number | interval, positive rate and the threshold **declared before** | `--solo-auc-con-intervalo` |
| **R202** | **16 tests**, **8 reproduce open defects** | the three figures and **each retained test with ticket and owner** | `--solo-integracion-de-tests` |
| **R203** | a retired axis whose real signal was **−0,3029** | a **new bank** whose shuffle cannot produce signal by construction | `--solo-eje-retirado` |

## The seven reds, and the two demonstrations that were wrong before the rule was

Every rule was broken on purpose and returned `EXIT=1`. Two of the demonstrations failed to produce a
red at first, and **both times the rule was right and the test was blind**:

1. The first R202 demonstration changed the **value** of `tests_retenidos` and left the **name**
   published. The rule greps for the name, correctly passed, and the test reported the rule as blind.
2. The second removed **one** of the three mentions of the field in the act. The rule reads the whole
   document, correctly passed again.

That is written down because a demonstration that reports `FALLA` on a correct rule is the same class
of defect it exists to prevent, one level up — and because the fix in both cases was **the test**, not
the threshold.

## The gate, with the fourth number derived

| number | before | now | how |
| --- | ---: | ---: | --- |
| `STEP_TOTAL` | 176 | **181** | five `section "` calls; `count-tests.sh` aborts if the total disagrees |
| `SKIP_RUST=1` | 171 | **176** | `181 − 5` |
| `SKIP_PYTHON=1` | 169 | **174** | `181 − 7` |
| both | 164 | **169** | `181 − 5 − 7`, **derived** at `verify.sh:199-204` |

**A counter that demanded `section` in column zero reported 176 where the gate says 181.** Five steps
live inside an `if`. The published census now admits leading whitespace **and** cross-checks against
`examples/metrics.json`, aborting when the two disagree: an artefact that publishes a different figure
than the gate is the invented number R110 pursues.

## The retired axis, with its weight untouched (R121, R123, R203)

`versatilidad` contributes **0,0 × 0,02 = 0** under either flag, so **the capacity does not move**
(70,44) and only the **ceiling** does. That is why the defect survived a round unnoticed, and it is
published rather than repaired here: `examples/techos-v102.json` carries both readings side by side —
what the ADR decided (`false`, in `versatilidad-v101.json`) and what the formula reads (`true`, from
the literal `eje-versatilidad-v87.json`) — and names the second as the one to wire.

**To come back it needs a new bank**, not a re-measurement:

```
criterio            : un banco nuevo cuyo barajado no pueda producir senal por construccion, y un
                      control demostrado ANTES de medir
fecha               : ronda 103
que_pasa_si_falla   : el eje sigue retirado y los 2,00 siguen fuera del techo cobrable; reabrirlo
                      con el mismo banco es re-medir una falsacion (R14)
coste               : un banco nuevo, no una re-medicion
```

## The ceiling, with the three classes of zero (R190)

| block | points | class |
| --- | ---: | --- |
| `cobertura_coste` | 4,00 | `por_construccion` |
| `coherencia` | 3,00 | `retirado_por_su_control` (ADR 0149) |
| `versatilidad` | 2,00 | `retirado_por_su_control` (ADR 0257) |

$$29{,}56 - 4{,}00 - 3{,}00 - 2{,}00 = \mathbf{20{,}56}$$

**`versatilidad` appeared twice in the live formula** — as an item with margin 2,00 and as an axis with
weight 0,02 — and counting both made the class census say **three** retired where there are **two**.
The duplicate is the defect R123 closes, and the artefact keeps the item row (the one in points) and
cites the axis inside it.

## What this ADR does not move

Capacity **70,44**, system delta **−1,21**, missing for R38 **0,48**. `UMBRAL_REVISION` is not changed:
the rule demands its percentile, and the constant lives in `cableado.rs`, which belongs to the 102-BIS.
Nothing is translated.
