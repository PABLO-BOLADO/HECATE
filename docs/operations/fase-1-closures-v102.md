# Round 102 · phase 1 · the 0,08 of weight that read a retired judge

**Phase range:** T15–T30 · 16 tickets · estimated 16 h · **0 generations** · base `v4.3.18`
(`1298027`) · this act · `examples/retirados-v102.json` ·
`docs/adr/0261-the-two-retired-judge-items-reproduce-under-the-live-judge.md`.

## 1 · The phase in one paragraph

Two items of the formula carried **0,04 each** and both read `Procedencia(ronda=72,
instrumento="juez de 1 componente (all-MiniLM-L6-v2)")` — a judge this repository retired under
R84/R96. Re-scored with the live `TaskJudge` over the 840 stored answers and **zero generations**,
both states **reproduce inside their bootstrap interval**: `calibracion` 0,6483 against a published
0,6701, and `robustez_en_dificil` 0,5441 against 0,5255. The sum of the two deltas is **−0,0032**.
But the calibration does not generalise: its **holdout ECE is 0,3928** against a sealed maximum of
**0,15**, so **P3 is falsified** and neither item is rewired. **Capacity does not move: 70,44.**
The phase found more by refusing to overclaim than by claiming: `no_separable` is the verdict, and
publishing it is worth more than a decimal.

## 2 · The sixteen tickets, one per row (R51, R127)

| ticket | estado | artefacto | what it closes |
| --- | --- | --- | --- |
| **T15** | cerrado | `examples/retirados-v102.json` | the two states, reproduced from the live formula |
| **T16** | cerrado | `examples/retirados-v102.json` | the census of the 840 rows and their fields |
| **T17** | cerrado | `examples/retirados-v102.json` | the fit/holdout split, declared before any ECE |
| **T18** | cerrado | `examples/retirados-v102.json` | the fit-half ECE with its `n` and its interval |
| **T19** | cerrado | `examples/retirados-v102.json` | the holdout ECE, which is the one that governs |
| **T20** | cerrado | `examples/retirados-v102.json` | the reliability curve, ten buckets, as a table |
| **T21** | cerrado | `examples/retirados-v102.json` | `robustez_en_dificil` with the same judge and split |
| **T22** | cerrado | `examples/retirados-v102.json` | the sum, with its sign, published whatever it is |
| **T23** | cerrado | `docs/adr/0261-the-two-retired-judge-items-reproduce-under-the-live-judge.md` | the decision: **not rewired**, with a date and a criterion |
| **T24** | cerrado | `docs/adr/0261-the-two-retired-judge-items-reproduce-under-the-live-judge.md` | the formula, unchanged: 70,44 |
| **T25** | cerrado | `examples/release-v102.json` | one canonical capacity, and no fall published |
| **T26** | cerrado | `docs/adr/0261-the-two-retired-judge-items-reproduce-under-the-live-judge.md` | the ADR with the mechanism in the title and its table |
| **T27** | cerrado | `examples/retirados-v102.json` | the artefact carries no `auc`, so R201 has nothing to demand of it |
| **T28** | cerrado | `scripts/check-rules.py` | the red of R201, demonstrated — see §5 on the reordering |
| **T29** | cerrado | `scripts/check-rules.py` | the red of R200, demonstrated — see §5 on the reordering |
| **T30** | cerrado | `docs/adr/0261-the-two-retired-judge-items-reproduce-under-the-live-judge.md` | the four fields of R174 with the date |

**16 cerrado · 0 falsado · 0 propuesta_con_ADR.** Nothing here is a proposal: the measurement exists,
the decision follows from it, and the date is written where the round that must act will find it.

## 3 · The two items, with resolution before verdict (R126, R201)

| item | before (round 72) | measured | interval (bootstrap, 2 000) | resolution | verdict |
| --- | ---: | ---: | --- | ---: | --- |
| `calibracion` | 0,6701 | **0,6483** | [0,6192, 0,6783] | 0,0591 | **`no_separable`** |
| `robustez_en_dificil` | 0,5255 | **0,5441** | [0,4712, 0,6098] | 0,1386 | **`no_separable`** |

**Both published figures sit inside their interval.** The re-measurement therefore neither confirms
nor refutes them: it says the two instruments **do not disagree at this resolution**. Writing "the
live judge reproduces round 72" would be a claim the interval does not support. `no_separable` is
what it supports, and it is a verdict, not a failure.

**The sum: −0,0032.** Scenario D of the round's opening — two signs that nearly cancel — and the
opening said in advance that it was possible and that it was not a failure.

## 4 · The calibration, and why 0,6483 is not good news

`calibracion = 1 − ECE`, so the state and the error are the same number twice. The ECE publishes
**where** the note fails, and it fails badly:

| half | `n` | ECE | interval | resolution |
| --- | ---: | ---: | --- | ---: |
| fit | 70 | **0,3107** | [0,2747, 0,3474] | 0,0726 |
| **holdout** | 70 | **0,3928** | [0,3451, 0,4393] | **0,0942** |

**P3 asked for ≤ 0,15 and the answer is 0,3928**, which is 0,2428 above the maximum and outside its
own interval away from it. The falsation is not a matter of a digit.

Note also the direction: the **holdout is worse than the fit**, which is what an instrument that
overfits its own half looks like. A state of 0,6483 charged as "calibrated" would be a 0,04 weight
collecting for a calibration that does not exist — and that is exactly what R174 prevents by
demanding a date.

## 5 · The reordering, declared (R51, R125)

**T28, T29 and T42 ask for the red of R201, R200 and R199 to be demonstrated — and those rules are
written by T45, in phase 3.** A check that does not exist cannot be shown to bite.

The plan's order is a plan, not a law, so this round **writes the five rules before the tickets that
demonstrate them** and says so here. The alternative — closing T28, T29 and T42 as
`propuesta_con_ADR` blocked on phase 3 — would leave the round's own checks **undemonstrated**, which
is the defect R198 and every negative control in this repository exist to catch.

**Consequence, and it is the correction the brief already carries:** `STEP_TOTAL` goes **176 → 181**
and the four numbers become **181 / 176 / 174 / 169**, the fourth derived by `verify.sh:199-204`
(`181 − 5 − 7`), with `docs/verify.md` growing five rows **in the same commit**.

## 6 · What this measurement cannot claim, said before the number

The stored answers are **not** round 72's answers. Round 72 published only aggregates
(`examples/intelligence-scaling.json` carries `nota_media` and `resueltas` per cell, no texts), so the
per-task answers were never on disk. What is on disk is a **later run of the same bank with the same
three models** (`qwen2.5-3b`, `qwen2.5-0.5b`, `smollm2-135m`). The difference between the old figure
and the new one therefore **mixes two causes** — the judge changed *and* the generation run changed —
and this phase does not claim to have isolated the first. It is written in the artefact itself, under
`banco.que_cambia`.

## 7 · A documentation defect found on the way

`scripts/measure-intelligence.py:236` documents the composition rule as *"the first cell that
resolves the task answers it"* and the code computes `mejor_nota[i] = max(...)` over **every** cell.
The two rules agree on `resueltas` and **disagree** on `acierto`, `calibracion` and `robustez`. This
phase reproduces the **code**, because the code is what produced 0,6701 and 0,5255, and publishes the
disagreement instead of silently picking a side.

## 8 · The budget

**0 generations.** The 840 answers and their `confianza` exist since round 79. Re-scoring them is
re-punctuating a dump, not generating: `por_que_cero_generaciones` says it in the artefact, as R138
asks.

## 9 · What this phase does not claim

- It does **not** move the capacity. **70,44** at the open and at the close.
- It does **not** rewire the two items. The ECE forbids it, and the date for doing it properly is
  **round 103**.
- It does **not** revert anything to round 72. A retired instrument does not come back because its
  numbers were friendlier (R11).
- It does **not** touch `crates/`, `proto/` or `tests/`.
- It does **not** remeasure anything round 101 closed (R14).
