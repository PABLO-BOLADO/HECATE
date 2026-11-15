# ADR 0217 · The minor's item margin was in state, and the loop has a name

- **Status:** Accepted
- **Date:** 2026-11-14
- **Round:** 96 · phase 0 (T8)
- **Rules:** R98 (formal errata), R123 (one concept, one figure), R133 (the condition is derived by
  executing the formula), R134 (the bottleneck is named with its table), R158 (a conclusion resting
  on a defective instrument is reopened with its price), R168 (new), R171 (new)

## 1 · What was published

`docs/operations/traspaso-p95.md` §3, row 1, and §6:

> | 1 | **The ramp of `tareas_compuestas_resueltas`** | the agent | round 96 | a row of 4 of
> 4 executed; margin **3,9836**, not blocked by R10 |

> `tareas_compuestas_resueltas` · margin **3,9836** · **the only one that can give the missing 1,65
> on its own**

**And ADR 0206 §6 already had the errata written, on the same page:**

> | margin **+3,89** | the **state** margin is 3,99, but the **points** one is **0,0656** |

That is: the document round 95 was citing **contained the warning**, and the round cited half of the
number and not the warning. **It was not a measurement error: it was a misreading of the instrument
itself**, and that is why it comes back.

## 2 · What it actually measures

The item is charged with a ramp of four banks (`base × confirman/4`), weight **0,04**. The formula
executed with the artifact's values:

| confirman | factor | value | contributes (points) |
| ---: | ---: | ---: | ---: |
| **1 (today)** | 0,25 | 0,004098 | **0,016392** |
| 2 | 0,50 | 0,008197 | 0,032784 |
| 3 | 0,75 | 0,012295 | 0,049180 |
| **4 (ceiling)** | 1,00 | 0,016393 | **0,065572** |

$$\text{margen\_puntos} = (0{,}016393 - 0{,}004098) \times 0{,}04 \times 100 = \mathbf{0{,}04918}$$

**The 3,9836 is `margen_estado`:** `(1,00 − 0,004098) × 0,04 × 100`. That is, **what it would
contribute if the item ever reached a state of 1,000**, which **cannot happen**: the item is
`tareas_compuestas_resueltas` over 61 tasks and the tissue resolves **1**, so its maximum reachable
value on the ramp is `16/61 = 0,2623` of state, and the ceiling in points is **0,0656**.

**The item's ceiling is 0,0656 points even if the tissue resolved all 61 tasks.** It cannot pay a
minor **even by being perfect**: R38 asks for +2,00.

## 3 · What the error was worth

| what | figure |
| --- | ---: |
| published margin | **3,9836** |
| real margin (points) | **0,0492** |
| **overvaluation factor** | **81,0×** |
| rounds the 95 handover suggested devoting to this item | 1 (the 96) |
| rounds it actually cost to hold it as "the minor's lever" | **since 88** (eight rounds) |

**The error went in the direction that does not show: it made the item 81 times more promising than
it is.** A `medido: false` would have been a legal state (R124); a margin without its unit **is not a
declared gap, it is a false figure wearing the format of a figure**.

## 4 · What changes

1. **R168 · every margin carries its unit in the field name.** `margen_puntos` or `margen_estado`,
   never a bare `margen`, and `margen_puntos ≤ techo_puntos` always. It is verified in
   `examples/margenes-v96.json` (`item | peso | estado | margen_estado | techo_estado |
   margen_puntos | techo_puntos`) and in `check-rules.py --solo-margen-con-unidad`.
2. **`tareas_compuestas_resueltas` leaves the list for the minor**, closed with a ceiling of
   **0,0656** and the sentence "it cannot pay a minor even by being perfect". It is not removed from
   the calculation: it still contributes its 0,0164, which is what it measures.
3. **The board is reordered by `margen_puntos`** (R135), not by whichever margin each artifact
   happened to publish.

## 5 · The cause of the loop, and the second unit error of the same round

**Prompt 96 brings the same defect to the capacity axis**, and that is why it is corrected here and
not in phase 2. The prompt gives **four** figures for the same lever and **none** of them comes from
executing the formula: `+0,30 to +2,57` (§2.2), `+0,93` and `+1,65` (§5.2), `+2,57` and `+3,00`
(§0.2). Its §5.2 formula, executed on the base case, gives **−2,53** where the prompt writes **0,00**.

**The reason is the same:** the axis **does not compare 140 against 140**, it compares **22
discordant pairs** (`estado = solo_tejido / (solo_tejido + solo_router)`, `1/22 = 0,045455` per
step). Executed:

| k of 22 | state | Δ points | `p` two tails |
| ---: | ---: | ---: | ---: |
| **11 (today)** | 0,5000 | **0,00** | 1,0000 |
| **17** | 0,7727 | **+1,6364** | **0,0169** |
| **22** | 1,0000 | **+3,0000** | 0,0000 |

**The "83 of 140" is correct for `n = 140` and it is not the axis's `n`:** for 22 pairs the
significance threshold is **17 of 22**. Mixing the two `n`s is the same unit error as the margin: a
figure carrying the denominator of another experiment.

**The cause of the loop, with a name and a figure (R134):**

| condition | requires | today | with the purchase | crosses? |
| --- | ---: | ---: | ---: | :---: |
| **release** (R38) | 70,92 | 69,27 | **72,6033** | **yes** (+1,6833) |
| **purchase** (ADR 0061 · A) | 80,00 | 69,27 | 72,6033 | **no** (−7,3967) |

**The project has spent five rounds trying to reach 80 % by software in order to buy something that
would suffice at 72,60.** The condition blocking the purchase **is not** the release condition, and
the two had never been published together. That is what **R171** closes, and **the decision is
elevated to the titular** (condition B of ADR 0061): this round gives them both figures in the same
table and **does not buy, nor recommends not buying**.

## 6 · Which conclusion is reopened (R158)

**Rounds 88, 89, 92, 93 and 94 named `tareas_compuestas_resueltas` as the item that could pay the
minor.** That conclusion is **reopened and closed** with this table: the item cannot, even by being
perfect (0,0656 < 1,65). The five rounds are not withdrawn —they measured what they measured— but the
sentence "it is the minor's lever" is **superseded** and any document repeating it is marked with
`superado_por` pointing at this ADR.

**What does stand from those rounds:** the judge diagnosis (round 94), the latency law (round 92) and
the axis resolution (round 95). Reopening a lever conclusion does not reopen the instrument ones.

## 7 · The lesson, in one line

> **A margin without its unit reads as the number that is needed**, and a project waiting on a
> lever overvalued 81 times is not stuck for lack of effort: it is stuck because of a figure that
> carried no denominator.

## 8 · How it is checked

```bash
# the real margin, executing the ramp
.venv/Scripts/python.exe -c "print(round((0.016393-0.004098)*0.04*100, 5))"   # 0.04918

# the item's ceiling
grep -n "0,0656" docs/adr/0206-condicion-con-rampa.md

# the axis, with its real n
.venv/Scripts/python.exe -c "import json;d=json.load(open('examples/eje-capacidad-v95.json'));print(d['discordantes'],d['solo_tejido'],d['solo_router'])"

# the two conditions, with their figure
.venv/Scripts/python.exe -c "import json;d=json.load(open('examples/hardware-decision-v95.json'));print(d['capacidad_con_el_hardware_comprado'],d['condicion_a_del_adr_0061']['cumple_con_hardware'])"

# the rule counter, before and after R168
.venv/Scripts/python.exe scripts/cuenta-reglas.py
```
