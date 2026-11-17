# Phase 15 · The composition wired: 15 of 22, with its ablation — closing record

> **Round 99 · the silicon half.** T127–T134. Rules R172 (a composition does not lose what its
> cells already get right), R175 (a cell that contributes nothing is not dispatched) and R176 (a
> cost is published with the scope of its application).
> **Zero generations**: the 840 answers have been in `examples/emergence-raw-v2.json` since round
> 79. What changes here is the **arithmetic**, not the bank.
>
> Verification: `python scripts/check-fase.py 15` · `python scripts/check-rules.py
> --solo-composicion-preserva`

## 1 · What the phase asked, in one line

Take the five aggregation strategies that were measured in round 98, put them next to their
ablation, and decide — with the figures — whether any of them can be wired into the binary. The
answer is **no**, and this phase is the reason written down as arithmetic instead of as a
preference.

## 2 · The three defects found while closing it, and what each one was worth

The eight tickets were already marked in the ledger when this phase opened, and **the artefact they
cited could not be reproduced**: `scripts/composicion-v99.py` did not exist. Writing it turned up
three real defects, all three in the direction that makes the round **look better than it is**.

| # | the defect | what it was worth | where it is closed |
| ---: | --- | --- | --- |
| 1 | `una_celula[First]` — **the ablation arm** — kept its round-98 capacity while the other four got the silicon's +1,17 | **inflated the gain of composing by 1,17 points** | §3, `R172.4` |
| 2 | `cruza_el_objetivo` was only published on two arms; with the silicon in, **four of five cross R38** | understated how many ways the objective is reachable, and hid that three of them are wirable | §4 |
| 3 | T132 cited `celulas_disparadas` / `celulas_que_aportaron` and the artefact **did not have them** | R175 had no measurement behind the ticket | §5 |

**The first one is the serious one, and it is the round-78 defect in additive form.** The law is

```text
capacidad(brazo) = capacidad_con_el_silicio + neto(brazo)
```

and it holds for **four** arms and fails for **one**. The one it fails for is the baseline. A
baseline that stays still while every other arm moves is a denominator chosen to make the numerator
look big — exactly the shape of the defect the project already paid for twice, once in round 78 and
once in round 80.

**How it was caught matters**: not by a reviewer, and not by a hunch. The ledger's own reason for
T133 said *"la capacidad con cada estrategia: **70,29** a 72,59"*, and the artefact said the floor
was **69,1229**. The two numbers in the same repository disagreed, and recomputing the law settled
which one was stale. **The book was right and the artefact was wrong**, which is worth writing down
because the opposite is the usual case.

## 3 · The five arms, with the law executed

| regla | victorias / 22 | destruidos | creados | preserva | neto | **capacidad** | cruza 70,92 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | :---: |
| `una_celula[First]` — **the ablation** | 11 | 11 | 11 | **0,0000** | −0,1471 | **70,2929** | no |
| `corroborada+marcador` | 15 | 7 | 11 | 0,3636 | +0,7792 | **71,2192** | **sí** (+0,2992) |
| `reclutamiento+marcador` | 14 | 8 | 11 | 0,2727 | +0,5065 | **70,9465** | **sí** (+0,0265) |
| `mas_larga+marcador` | 14 | 8 | 11 | 0,2727 | +0,5065 | **70,9465** | **sí** (+0,0265) |
| `confianza+marcador` | **20** | **0** | 9 | **1,0000** | +2,1453 | **72,5853** | **sí** (+1,6653) |

```text
$ python scripts/composicion-v99.py --capacidad
regla                             neto     capacidad margen_puntos  cruza_el_objetivo
una_celula[First]              -0.1471       70.2929       -0.6271               False
corroborada+marcador            0.7792       71.2192        0.2992                True
reclutamiento+marcador          0.5065       70.9465        0.0265                True
mas_larga+marcador              0.5065       70.9465        0.0265                True
confianza+marcador              2.1453       72.5853        1.6653                True
cruzan el objetivo: 4 de 5
```

**`capacidad_de_partida` 69,27 + silicio 1,17 = 70,44, y falta 0,48 para R38.** Every arm is that
base plus its own net, and the ablation is not exempt: the silicon is an item of the formula
(`throughput` from 0,4136 to 1,0000), not a property of composing.

## 4 · Four roads cross the objective and none of them can be walked

This is the finding that defect #2 was hiding.

| road | capacity | crosses | why it cannot be wired |
| --- | ---: | :---: | --- |
| `corroborada+marcador` | 71,2192 | sí | **R172**: destroys 7 of the 11 the cells already got right |
| `reclutamiento+marcador` | 70,9465 | sí | **R172**: destroys 8 of 11 |
| `mas_larga+marcador` | 70,9465 | sí | **R172**: destroys 8 of 11, identical to the one above |
| `confianza+marcador` | 72,5853 | sí | **the contract**: `CompletionResponse` does not carry the confidence |

```text
$ python scripts/composicion-v99.py --veredicto
veredicto: fragil
  cruzan el objetivo: 4 de 5
  cableables que cruzan y preservan: []
```

**`cableables que cruzan y preservan: []` — the empty set is the phase's result.** Three roads pay
R38 and break R172; the fourth keeps every gain and needs a field the generation contract does not
have. **The objective does not buy the rule**, which is R172's own sentence, and this is the round
where that sentence costs something concrete: 1,6653 points of margin in the best arm.

**The verdict is `fragil`, named after its mechanism — `composicion`.** Not `artefacto`: the
composition does compose, and four of five arms beat the bar. What does not hold is that any of them
may be wired.

## 5 · `celulas_disparadas` against `celulas_que_aportaron` (R175)

R175 says a cell that contributes nothing is not dispatched, and that its not-contributing is
measured. The previous artefact had **no such field**; T132 was `cerrado` citing a measurement that
did not exist.

Measured over the 140 tasks of the bank, 3 cells per task, using the five methods of
`agregacion.py` — **the only ones that return `supervivientes`**:

| método | disparadas | aportaron | ratio | inertes/tarea |
| --- | ---: | ---: | ---: | ---: |
| `seleccion` | 420 | 140 | 0,3333 | 2,00 |
| `consenso_numerico` | 420 | 207 | 0,4929 | 1,52 |
| `consenso_textual` | 420 | 165 | 0,3929 | 1,82 |
| `union_corroborada` | 420 | 195 | 0,4643 | 1,61 |
| `fusion_conclusion` | 420 | **89** | **0,2119** | **2,36** |

**`fusion_conclusion` dispatches 420 cells and 331 of them leave no trace in the answer**; on
average 2,36 of the 3 cells consulted per task are inert. The method that composes the most is the
one that uses the least.

**And the scope is declared because it is narrow (R176):** this measures **attribution, not
correctness**. It says nothing about whether the answers were right; that is the judge's job and
lives in the R98 counts. The five `base + marcador` arms of round 98 return the final text and not
the number of surviving contributions, so their attribution is published as **`no_medible`** rather
than deduced from the string.

## 6 · What the control now does, and the demonstration that it does it

`scripts/check-rules.py --solo-composicion-preserva` used to read only
`examples/preservacion-v97.json`. **A new artefact with `preserva_los_aciertos` that no check reads
is a control that exists and does not govern** — the defect the round-87 post-mortem named. The
check now also recomputes the law over `examples/composicion-v99.json`.

It was made to fail on purpose before being trusted:

```text
$ # the ablation arm put back on the round-98 scale
$ python scripts/check-rules.py --solo-composicion-preserva
  x regla 172: una composicion pierde aciertos que ya estaban
      composicion-v99 · una_celula[First]: capacidad 69.1229 no es 70.44 + -0.1471 = 70.2929:
      el brazo esta medido en otra vara que los demas (R172.4)
  EXIT=1
```

**Green on the real artefact, red on the defect, and the message names the arm and both numbers.**
The artefact also declares the law in `la_ley_de_la_capacidad`; the check **executes** it. Without
that, the file would be a seal nobody can recompute, and a seal like that does not seal.

## 7 · The denominator, declared before measuring

**22 of 140.** The numerator is the number of tasks where the cells disagree — the only place a
composition has anything to decide — and it is read from
`examples/ablacion-tejido-v96.json`, where round 96 declared it **before** measuring.

The artefact publishes it as `22 de 140` and **does not extrapolate the factor to the whole bank**
(R176). A composition only runs on the tasks where the router hesitates; applying its gain to 140
would be the multiplicative form of round 78's defect.

**The 19-victory threshold from round 98 is published and declared non-governing.** It was set for
the conditional cost, and the condition that actually blocks the wiring is preservation (R172),
which no victory count lifts. Winning 15 of 22 while destroying 7 of the 11 already won is
**trading hits for other hits, not adding**.

## 8 · What this phase does not claim

- **It does not claim the composition was wired.** Nothing was wired: `R83` says a bus wired in
  `ingress` or it does not count, and none is.
- **It does not claim capacity moved.** Capacity is **70,44** at the opening and at the closing of
  this phase. The composition is measured, not installed; `presupuesto_dispositivo` and
  `composicion` are not items of the 25-item formula until they are wired.
- **It does not re-measure the ablation.** R14: a falsification is not re-measured without reopening
  the ADR, and the 840 answers have not changed since round 79.
- **It does not touch the generation contract.** Adding `confianza: Option<f32>` is a round, not a
  ticket, and this record says so instead of starting it halfway.
- **It does not claim `no_medible` is a failure.** The attribution of the five `base + marcador` arms
  is published as not measurable; inventing the number would be worse than the gap.

## 9 · The eight tickets

| ticket | estado | artefacto | what it settled, with its figure |
| --- | --- | --- | --- |
| **T127** | cerrado | examples/composicion-v99.json | the six cells read as they are on disk, three consulted by pool score: **llama-3.2-3b 0,727 · qwen2.5-3b 0,6404 · qwen2.5-0.5b 0,6159** |
| **T128** | cerrado | examples/composicion-v99.json | the denominator declared before measuring: **22 of 140**, from round 96, and **not** extrapolated (R176) |
| **T129** | falsado | examples/composicion-v99.json | the composition **is not wired**, and the figure says why: **`cableables que cruzan y preservan: []`** |
| **T130** | cerrado | examples/composicion-v99.json | the ablation against the four that compose: **11 → 15 / 14 / 14 / 20** of 22, with the ablation's net **−0,1471** |
| **T131** | cerrado | examples/composicion-v99.json | `preserva_los_aciertos` **0,3636 / 0,2727 / 0,2727 / 1,0000** over **11** hits that already existed |
| **T132** | cerrado | examples/composicion-v99.json | dispatched vs contributed: **420 → 140 / 207 / 165 / 195 / 89**; `fusion_conclusion` leaves **331 of 420** inert |
| **T133** | cerrado | examples/composicion-v99.json | capacity per arm with the law executed: **70,2929 → 72,5853**, and **4 of 5 cross R38** |
| **T134** | cerrado | examples/composicion-v99.json | the verdict **`fragil`**, cause **`composicion`**, carried by `check-rules.py --solo-composicion-preserva` |

**T129 closes `falsado` and that is the honest state.** The ticket asked for the composition to be
wired in `ingress`; the measurement says wiring it would break R172 three times and the contract
once. R51 allows a ticket to close falsified with its table, and the table is §3 and §4.
