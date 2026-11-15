# Phase 1 · H1, the cost with its scope — closing record

> **Round 98 · PROMPT 98.** T9–T16. Rules R133, R142, R158, R161, R163, R176.
> **Zero generations**: everything here is derived from two artifacts that were already on disk.
>
> Verification: `python scripts/check-fase.py 1`

## 1 · What the phase asked, in one line

Republish the cost of composing with the **scope** it actually runs on — 22 tasks, not 140 — and see
whether 18 of 22 then crosses 70,92.

## 2 · The finding, first

> **The scope is real and it is worth 0,7099 points. The unit is also broken, and it takes the
> crossing away. `g = 19` is the number, not 18.**

The prompt corrects the **scope** — a factor measured on 22 tasks applied to the mean of 140. The tree
shows a second defect the prompt did not see: **the factor is a ratio of words and the mean is a mean
of tokens.** Correcting the scope alone leaves the arithmetic mixing units, and it mixes them **in the
direction that flatters the composition**.

## 3 · The tickets

| ticket | estado | artefacto | what | figure |
| --- | --- | --- | --- | --- |
| **T9** | cerrado | `examples/coste-con-alcance-v98.json` | the tokens, task by task, in both routes | 22 → **298 words** ablation, **1 468 words** composed, **2 458 tokens** the six cells |
| **T10** | cerrado | `examples/coste-con-alcance-v98.json` | the two accounts, executed | uniform **194,289** · prompt **47,797** · governing **54,028** |
| **T11** | cerrado | `examples/coste-con-alcance-v98.json` | `alcance_de_la_aplicacion` in the artifact (R176) | **22/140 = 0,1571** |
| **T12** | cerrado | `scripts/check-rules.py` | the check `--solo-coste-con-alcance` and its red | step **153** · 5 reds |
| **T13** | cerrado | `docs/operations/errata-alcance-v98.md` | the erratum | **0,3081 points** of cost · the crossing gone |
| **T14** | cerrado | `examples/coste-con-alcance-v98.json` | the table from 11 to 22 victories | **g = 19** is the first that crosses |
| **T15** | cerrado | `examples/coste-con-alcance-v98.json` | the threshold `tok ≤ 51,03` and its margin | measured **54,028** → margin **−3,00 tokens** |
| **T16** | cerrado | `examples/margenes-v98.json` | the 25 items with their margin and availability | 4 available, 3 saturated, 3 withdrawn |

## 4 · T9 · the unit, measured

`scripts/preservacion-v97.py`, `_mide_estrategia()` counts `len(texto.split())`. Executed against the
bank, the artifact's two numbers are reproduced **exactly**, and they are words:

| what | the artifact | measured | unit |
| --- | ---: | ---: | --- |
| ablation on the 22 | 298 | **298** | words |
| composition on the 22 | 1 468 | **1 468** | words |
| the same 22, the six cells | — | **2 458** | tokens |
| the 118 remaining | — | **10 601** | tokens |

And the calibration the dump makes possible — **1,7456 tokens per word** over the 840 rows — lets a
word count become a token count without importing a constant.

## 5 · T10 and T14 · five readings, and four of them say no

| reading | `tok` | Δ tokens | `g = 17` | `g = 18` | crosses? |
| --- | ---: | ---: | ---: | ---: | :---: |
| uniform, round 97 | 194,289 | −0,9094 | 69,9970 | 70,2697 | no |
| **the prompt's**, mixed units | 47,797 | −0,1995 | 70,7069 | **70,9796** | **yes** |
| **incremental** — governs | **54,028** | −0,3081 | 70,5983 | **70,8710** | **no**, short **0,0490** |
| consistent, by words | 51,546 | −0,2680 | 70,6384 | 70,9111 | no, short **0,0089** |
| consistent, by the three cells | 59,925 | −0,3900 | 70,5163 | 70,7891 | no |

**The prompt's 47,797 is reproduced exactly** by `(5 521,6 − 298 + 1 468)/140`, which is how it was
computed: it subtracts **298 words** from **5 521,6 tokens** and adds **1 468 words** back. Two unit
errors that partly cancel.

**The governing reading is the incremental one**, for three reasons: it keeps the baseline the formula
is built on (`0,380325 = 15/39,44`), it charges only what the composition adds, and **it does not
extrapolate the cost of composing to the 118 tasks where nothing is composed** — the whole of R176.

## 6 · T15 · the threshold, and its sign

`tok ≤ 51,03` is **correct arithmetic** and the prompt got it right. What changes is the measured cost:
**54,028**, so the margin is **−3,00 tokens**, not +3,23. **The item is over its threshold before the
round starts attempting anything**, and that is said now and not at the close.

**And the number that pays moves with it**: `g ≥ 18,18` at 54,028 tokens, so **19 of 22**. Reducing
the destroyed hits from **3 to 1** — not to 2 — is what crosses.

## 7 · T12 · the check, and its reds

`check-rules.py --solo-coste-con-alcance`, **step 153**. Five reds demonstrated and restored:

| red | what it breaks |
| --- | --- |
| remove `alcance_de_la_aplicacion` | a factor with no declared scope |
| declare `fraccion: 1,0` | a "conditional" mechanism that runs on the whole bank |
| remove `delta_que_gobierna` | no reading is marked as the one that governs |
| leave `por_que` empty | the governing reading does not say why |
| remove the calibration's source | a word→token conversion with no provenance |

**And the four gate numbers travel together: 152 → 153 / 148 / 146 / 141.**

## 8 · T16 · the items, by real availability

| item | weight | state | margin | available? |
| --- | ---: | ---: | ---: | --- |
| `nodos_fisicos` | 0,05 | 0,3333 | **3,3333** | the holder's, 360 USD |
| `capacidad_solo_tejido` | 0,06 | 0,5000 | **3,0000** | **only at 19 of 22**, not 18 |
| `calidad_del_banco` | 0,04 | 0,5082 | 1,9672 | yes |
| `tokens_por_tarea` | 0,03 | 0,3803 | **1,8590** | **the item is the obstacle, not the lever** |
| `versatilidad` | 0,02 | 0,0000 | 2,0000 | no: 0 of 2, eight rounds |
| `cobertura_de_categorias` | 0,02 | 0,8571 | 0,2858 | a person's signature (R125) |
| `tareas_compuestas_resueltas` | 0,04 | 0,004098 | 0,0492 | ceiling 0,0656 (R168) |
| `latencia_p50` | 0,06 | 1,0000 | 0,0000 | saturated |
| `cobertura_coste` | 0,04 | 0,0000 | — | out of the formula (R144) |
| `coherencia` | 0,03 | 0,0000 | — | out of the formula (R121) |

## 9 · What this phase does to the round's plan

| the prompt's plan | what stands after T9–T16 |
| --- | --- |
| H1 is confirmed and worth +0,7099 | **the scope is confirmed**; the unit is also broken |
| 17 → 70,7069 (short 0,21) | **70,5983** (short **0,3217**) |
| **18 → 70,9796, crosses by 0,06** | **70,8710, short by 0,0490** |
| the real objective is 19 of 22 | **yes, and for a stronger reason**: `g ≥ 18,18` |
| phase 2 lowers destroyed from 3 to 2 | **it has to reach 1**, which is a different ticket |
| phase 3 measures the binary | **now it is the only thing that can settle the cost** |

**The round's premise does not survive its own instrument, and the phase says so before phase 2
measures anything.** That is the value of T13: an erratum published at the cost of the ticket that
would have benefited from not publishing it.

## 10 · What the phase does **not** do

- **It does not wire anything.** R164 wants the whole-bank net and its sign; R151 wants three
  end-to-end tests. Phase 3.
- **It does not claim that composing is expensive.** It claims that **nobody has measured how
  expensive**, because the only figure that exists is a word count wearing a token's name.
- **It does not move R38, condition A, or the criterion of route A′.**
- **It does not weaken the gate.** The step count **goes up**, 152 → 153.

## 11 · The defect the audit found in this very phase

Adding step 153 left `docs/verify.md` **lying in three places at once**, and nothing in the gate
noticed:

| where | it said | it should have said |
| --- | ---: | ---: |
| the prose that opens the table | `Ciento cincuenta y un pasos` | **153 pasos** |
| the number of rows in the table | 152 | 153 |
| the row numbered 152 | `R173` (pool) | the gate's step 152 **was** R173… but only because R176 had been squeezed in **before** it, so the row described a different rule than the step |

The cause is not carelessness with numbers, it is **placement**: the R176 section was inserted
*before* R173 instead of appended after it, so every row from 152 down was describing the step
before it. Moving the section to the end restores rows 1–152 untouched and makes **153** mean R176.

**What was missing is a control, not a fix.** No step counted the table's rows, so a document that
claims to say *what each step checks* could fall one step behind in the direction nobody checks —
the operator reads one step fewer than the gate runs. `verify.sh` now compares, at the end, the
number of rows (and the prose) against the frozen total:

```text
DIE: la puerta corre 153 pasos y docs/verify.md documenta 152
```

**Both clauses were seen failing** before being trusted (R1): the row was removed, the guard
aborted, the file was restored byte for byte — twice, once per clause.

---

*Round 98 · phase 1 · T9–T16 · 0 generations · the scope is 0,7099 points and the unit is −0,3081 · `g = 19`.*
