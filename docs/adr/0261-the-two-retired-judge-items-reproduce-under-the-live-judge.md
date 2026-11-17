---
id: 0261
title: The two retired-judge items reproduce under the live judge and the calibration does not generalise
status: accepted
date: 2026-11-17
round: 102
rules: [R11, R14, R84, R96, R126, R152, R174, R201]
supersedes: null
superseded_by: null
---

# 0261 · The two retired-judge items reproduce under the live judge and the calibration does not generalise

## The mechanism, in the title, because a row without a named cause does not close (R169)

**Two items of the formula — `calibracion` (weight 0,04) and `robustez_en_dificil` (weight 0,04) —
were charged against a judge this repository retired. Re-measured with the live `TaskJudge`, both
states reproduce inside their bootstrap interval, so the 0,08 of weight stops depending on a dead
instrument without the capacity moving. But the calibration does not generalise: its holdout ECE is
0,3928 against a sealed maximum of 0,15. Both statements are the finding, and the item is not
rewired.**

## What was measured, and with what

`scripts/retirados-v102.py`, on `examples/emergence-raw-v2.json` — **840 answers, 6 cells by 140
tasks**, the same bank and the same three cells round 72 measured (`qwen2.5-3b`, `qwen2.5-0.5b`,
`smollm2-135m`) — re-scored with the live judge and **zero generations**. The retired instrument is
`all-MiniLM-L6-v2`, one component, declared retired under R84/R96.

The two halves are a **declared split**: seed `102`, half fit and half holdout, written before any
ECE was read. The figure that governs is the **holdout**.

## The table R174 asks for

| item | before (round 72) | ECE holdout | after (live judge) | delta |
| --- | ---: | ---: | ---: | ---: |
| `calibracion` | 0,6701 | **0,3928** [0,3451, 0,4393] | 0,6483 | **−0,0218** |
| `robustez_en_dificil` | 0,5255 | — | 0,5441 | **+0,0186** |

**The ECE travels with its sample and its interval (R201):** fit **0,3107** [0,2747, 0,3474] over
`n = 70`, holdout **0,3928** [0,3451, 0,4393] over `n = 70`, resolución **0,0942** on the half that
governs. The declared maximum is **0,15** and the holdout sits **outside** its own interval away from
it — the falsation is not a matter of a digit.

**The sum, with its sign: −0,0032.** Two signs that nearly cancel, which is scenario D of the
round's opening and not a disappointment: the state reproduces, and what had to be published is that
it reproduces.

## Why neither item is rewired this round (R174, four fields)

The ECE is the reason, and it is a measurement, not a preference:

```
criterio            : el ECE de validacion <= 0,15 y las dos mitades por debajo del maximo
fecha               : ronda 103
que_pasa_si_falla   : los dos items siguen cobrados con el juez retirado y su procedencia lo declara;
                      `calibracion` publica ademas que su ECE no generaliza, y el 0,04 no se cobra
                      como si estuviera calibrado
coste               : una ronda; el instrumento ya existe y no gasta generaciones
```

**The distinction that keeps this honest.** `calibracion = 1 − ECE`, so a state of 0,6483 and an ECE
of 0,3928 are the same number twice. The state says *how much* the note is worth; the ECE says *how
far* the declared confidence is from the observed frequency, bucketed in ten. An item whose ECE is
0,39 is an item whose note is not a probability, and wiring it would charge for a calibration that
does not exist.

## Resolution, declared before the verdict (R126)

| component | measured | interval (bootstrap, 2 000) | resolution | round 72's figure | verdict |
| --- | ---: | --- | ---: | ---: | --- |
| `calibracion` | 0,6483 | [0,6192, 0,6783] | 0,0591 | 0,6701 | **`no_separable`** |
| `robustez_en_dificil` | 0,5441 | [0,4712, 0,6098] | 0,1386 | 0,5255 | **`no_separable`** |

Both published figures sit **inside** their interval, so the re-measurement neither confirms nor
refutes them: it says the two instruments do not disagree at this resolution. Writing "the live
judge reproduces round 72" would be a claim the interval does not support; `no_separable` is what it
supports.

## What this measurement cannot claim, said first

The stored answers are **not** round 72's answers. Round 72 published only aggregates
(`examples/intelligence-scaling.json` carries `nota_media` and `resueltas` per cell, no texts), so
the per-task answers were never on disk. What is on disk is a **later run of the same bank with the
same three models**. The difference between the old figure and the new one therefore mixes two
causes — the judge changed *and* the generation run changed — and this ADR does not claim to have
isolated the first.

## A documentation defect found on the way

`scripts/measure-intelligence.py:236` documents the composition rule as *"the first cell that
resolves the task answers it"* and the code computes `mejor_nota[i] = max(...)` over every cell. The
two rules agree on `resueltas` and disagree on `acierto`, `calibracion` and `robustez`. This round
reproduces the **code**, because the code is what produced 0,6701 and 0,5255, and publishes the
disagreement instead of silently picking a side.

## What this ADR does not move

**The capacity stays at 70,44.** Neither item changes its contribution by enough to reach the
published decimal, and the formula keeps reading the retired judge until a later round rewires them
with a calibration that generalises. The collectable ceiling is untouched by this ADR.

## The prediction, and its verdict

**P3 — the holdout ECE is at most 0,15 — is falsified** at **0,3928**, which is **0,2428 above the
declared maximum** and outside its own interval [0,3451, 0,4393]. It was sealed before the
measurement, it is published with its `n` (70 tasks per half) and its interval, and the verdict lives
**outside** the seal in `examples/predicciones-v102-resultado.json`, which cites
`7573cdf2020aabdf84b172b3445fb7e81c80dec60d548bff61092ec1fddd71b7`.
