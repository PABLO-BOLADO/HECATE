---
id: "0272"
title: Release decision of round 103 — a patch, because the capacity went down 0,01 published
status: accepted
date: 2026-11-19
round: 103
rules: [R11, R38, R171, R211]
supersedes: null
superseded_by: null
---

# 0272 · Release decision of round 103 — a patch

## The mechanism, in the title (R169)

**The capacity is 70,4393 → 70,4265 exact, which publishes as 70,44 → 70,43.** R38 asks for
**+2,00** and this round delivers **−0,0128 `puntos_de_capacidad`**. The version this round can
honestly ship is a **patch**: `4.3.21`.

**The drop is the point of the round, not a failure of it.** The 0,08 of weight behind
`calibracion` and `robustez_en_dificil` was being charged with a judge that R84/R96 retired; from
this round it is charged with the round-102 remeasurement, which comes with an interval and a
verdict. A round that removes a dishonest instrument and reports the fall is worth more than a round
that keeps the number and says nothing ([ADR 0266](0266-a-figure-is-charged-with-the-current-instrument-or-not-charged.md)).

## Why not a minor

`scripts/check-capacity-delta.py --json`:

```json
{"capacidad_vigente": 70.43, "capacidad_con_umbrales_base": 63.52, "linea_base": 64.74,
 "linea_base_de": "v4.1.0 (docs/operations/real-progress.md en 6ca7ba0)",
 "delta_sistema": -1.22, "delta_definicion": 6.91, "minimo": 2.0, "cumple": false}
```

`cumple: false`. The release condition and the purchase condition are two, and both are published
together (R171): the release does not meet R38, and the purchase condition (80 %) is not within
reach either. **No threshold was moved to make this pass.**

## The two conditions, side by side (R171)

| condition | threshold | today | met? |
| --- | ---: | ---: | --- |
| **release** (R38) | capacity ≥ 70,92 | **70,43** | **no** — 0,49 short |
| **purchase** (ADR 0061, condition A) | capacity ≥ 80 % | **70,43 %** | **no** — 9,57 short |

## What this round did buy, and what it did not

| | value |
| --- | ---: |
| capacity | **0,00** net over the round's own start (70,44 opening artifact, 70,43 published) |
| what changed | **five instruments**: the round clock, the axis flag, the retired judge, the machine count, the agent document |
| the confidence probe | the engine **does** return `logprobs`; **P5 fulfilled** |
| the 3,00 of `capacidad_solo_tejido` | **not claimed**; a `proposal_with_ADR` for round 104 ([ADR 0271](0271-the-confidence-route-for-round-104.md)) |

**A round of instrument repair is a legitimate round.** It is the third of this kind (rounds 87, 94,
and now 103) and the pattern is by now a rule of the project: when the figure stops matching the
tree, the figure is the thing to fix, not the tree.

## The predictions, as they closed

| # | prediction | verdict |
| --- | --- | --- |
| **P1** | the round derives to 103, `calidad_del_banco`'s age goes 0 → 9, no state moves | **fulfilled** |
| **P2** | with the explicit flag the capacity is exact and the weights sum to 1,00 | **fulfilled** |
| **P3** | rewiring moves the capacity ≤ 0,001 and downwards | **fulfilled**, sign negative as predicted |
| **P4** | `nodos_fisicos` stays at 1/3 and its source stops naming a missing file | **fulfilled** |
| **P5** | the confidence probe returns two distinct values and `null` | **fulfilled**: 0,738676 / 0,531803 / `null` |
| **P6** | the seven new rules are demonstrated red, 7 of 7 | **fulfilled** |
| **P7** | the gate closes at 197/192/190/185 with 197 rows in `docs/verify.md` | **fulfilled** |

## The one disagreement, published

The prompt's T38 said «43 scripts read the old pools». The prompt's own command gives **18**; the
complete scope gives **45**. Both are published in
[`desacuerdo-p103.md`](../operations/desacuerdo-p103.md) and the census carries its own command.

## Decision

Ship **`4.3.21`**. It is a patch because the capacity did not rise, and the reason it did not rise is
that this round had nothing to add: it had **instrument to fix**, and it fixed five of them.
