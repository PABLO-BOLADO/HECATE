# Round 98 · the closing block, with every figure and its source

> **PROMPT 98 · «the composition converts and must only fire where the cells disagree».**
> Base `v4.3.15` (`2a3e7ef`) · capacity at opening **69,27** · R38 target **70,92**.
> Release emitted: **`4.3.16`** (patch). **0 generations executed** of
> 240 declared, all of them returned (R166).
>
> **Every integer below is read from `rounds/v98/ledger.json` and
> `examples/release-v98.json` by `scripts/prompt-final-v98.py`.** None is typed by hand: round 97
> published «74 closed · 4 falsified» against a ledger of 82, and the four-and-four were routes.

## 1 · The closing block

```text
┌──────────────────────────────────────────────────────────────────────────────────┐
│ ROUND 98 · CLOSING                                                               │
├──────────────────────────────────────────────────────────────────────────────────┤
│ version emitted            : 4.3.16                                          │
│ capacity at opening        : 69,27                                              │
│ capacity at closing        : 69.27                                        │
│ Δ against the previous release (v4.3.15) : 0.0                         │
│ Δ against the R38 base (68,92)           : +0.35                            │
│ Δ of SYSTEM vs v4.1.0 (the one that counts) : -2.38                       │
│ objective 70,92            : MISSING 1.65                                    │
│ is a minor emitted?        : NO  (R38)                                 │
├──────────────────────────────────────────────────────────────────────────────────┤
│ H1 the scope of the cost   : CLOSED (22 of 140, no longer extrapolated)         │
│ H2 one destroyed hit less  : CLOSED (0 destroyed, 9 converted, 9 of 11)         │
│ H3 the language and the denominator : CLOSED (vocabulary check · 0,8571 kept)   │
├──────────────────────────────────────────────────────────────────────────────────┤
│ P1 conditional 47,80 ± 1,5     : ✗ falsified (54,028 tok · threshold 51,03)     │
│ P2 destroyed ≤ 2               : ✔ 0                                            │
│ P3 conversions ≥ 9 of 11       : ✔ 9 of 11                                      │
│ P4 tokens ≤ +15 %              : ✗ falsified (3,9463x)                         │
│ P5 the net in the binary ≥ 18  : ✗ falsified (15 of 22 · threshold 19)          │
│ P6 closes < 70,92              : ✔ 69.27                                     │
│ P7 the check fails without accents : ✔ self-test 0,072993 → red                 │
├──────────────────────────────────────────────────────────────────────────────────┤
│ tissue vs router        : 11 / 22 · p = 1,0000 · not wired (base not in contract)│
│ tokens conditional      : 54,028 tok (threshold 51,03) · margin -3,00           │

│ language                : 992 documents · 942 above threshold · 375,8 h debt    │
│ creatividad             : signed 0 / 20 · not withdrawn · coverage 0,8571       │
│ the four routes         : 69,27 · 70,0492 · 71,5603 · 72,6033                   │
│ gate steps              : 157/157 · 157 / 152 / 150 / 145                       │
│ generations             : declared 240 · executed 0             │
│ tickets                 : 76 closed / 5 falsified / 3 proposal     │
│ new ADRs                : 0200 … 0237                                      │
├──────────────────────────────────────────────────────────────────────────────────┤
│ DISPARO CUMPLIDO: no · ¿acercó al objetivo? no · desviación: 0,00 puntos        │
│ PRIMERA FRASE DEL PROMPT 99: ________________________________________________    │
└──────────────────────────────────────────────────────────────────────────────────┘
```

## 2 · What the round established, and what it did not

**It established:** the scope of the composition's cost is **22 of 140**, not 140. Round 97 measured
the factor over 22 tasks and applied it to the mean of the whole bank; the over-penalisation is a
real defect and it is corrected (R176, ADR 0236). And the composition **stopped destroying
hits**: 3 → **0**.

**It did not establish** that the correction pays for a minor. Two independent gaps, of different
sizes: **0,87 points** because the base the composition needs cannot be wired (ADR 0232), and
**0,05 points** because the cost, correctly scoped, still exceeds the threshold — **54,028** against
**51,03**. Either alone would have been enough to miss.

## 3 · The four routes, with no adjectives

| route | needs | capacity | crosses R38? |
| --- | --- | ---: | --- |
| software as measured | nothing | **69,27** | no |
| software, best wireable base | a confidence the contract lacks | **70,0492** | no, 0,87 short |
| software, ceiling | the 71 tasks nobody solves | **71,5603** | yes, by +0,6403 |
| hardware, two nodes | **360 USD** | **72,6033** | yes, by +1,6833 |

**The sentence that travels with any minor: winning it does not win the comparison.** The software
ceiling is **1,0430 below** the hardware.

## 4 · The count, read from the book

| what | figure |
| --- | ---: |
| tickets declared | **84** |
| `cerrado` | **76** |
| `falsado` | **5** |
| `propuesta_con_ADR` | **3** |
| phases | **10** |
| ADRs | **0200 … 0237** |
| generations declared / executed | **240 / 0** |

## 5 · What this round does not do

- **It does not move a threshold.** R38 stays 70,92, condition A stays 80,00, the correct threshold
  stays 0,70.
- **It does not buy hardware.** 360 USD, 108 USD/point; crosses R38 and not condition A.
- **It does not fill the blind sheet.** 0 of 20, fourth round (R125).
- **It does not spend the budget.** 0 of 240 executed; all returned with their cause.
- **It does not weaken the gate.** The steps went **up**, from 153 to **157**.
