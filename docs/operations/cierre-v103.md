# Closing block · prompt 103

> **Round 103 · 19 November 2026 · base `v4.3.20` (`e0cefc6`) → release `4.3.21`.**
> Every figure below is measured on the tree at close, not copied from the prompt.

## The block

```text
┌──────────────────────────────────────────────────────────────────────────────────────┐
│ PROMPT 103 · HECATE · cierre                                                         │
├──────────────────────────────────────────────────────────────────────────────────────┤
│ versión              v4.3.21  (parche: R38 pide +2,00 y esta ronda da −0,0128 puntos) │
│ capacidad            70,44 → 70,43   Δ = −0,0128 puntos   (suma de pesos = 1,00)      │
│ delta de sistema     −1,22 (R103)    delta de definición  6,91 (no cuenta)            │
│ puerta               197 / 192 / 190 / 185      último paso: [197/197] R217           │
│ tests                1487 Rust · 1038 Python · 1097 docs · 263 ADR                   │
│ reglas               R1–R217; nuevas R211–R217; 7 de 7 demostradas en rojo            │
│ presupuesto          40 declaradas · 3 ejecutadas · 37 devueltas · 0 pendientes        │
│ tickets              52/52   cerrado 52 · falsado 0 · propuesta_con_ADR 1 (ADR 0271)  │
├──────────────────────────────────────────────────────────────────────────────────────┤
│ PREDICCIONES, UNA POR FILA                                                           │
│  P1 ronda 103 y edad 0→9 sin mover estados ......... CUMPLIDA                         │
│  P2 capacidad exacta con el flag explícito ......... CUMPLIDA      (70,4393 → 70,4265)│
│  P3 recablear mueve ≤0,001 y negativo .............. CUMPLIDA      (−0,0128 puntos)    │
│  P4 nodos_fisicos sigue 1/3 y la fuente no miente... CUMPLIDA      (1/3 → 1/3)         │
│  P5 dos confianzas distintas y null sin logprobs ... CUMPLIDA      (0,738676/0,531803)│
│  P6 las 7 reglas en rojo, 7 de 7 ................... CUMPLIDA      (211–217)           │
│  P7 puerta 197/192/190/185 con 197 filas ........... CUMPLIDA      (197 secciones)     │
├──────────────────────────────────────────────────────────────────────────────────────┤
│ DISPARO CUMPLIDO: sí · ¿acercó al objetivo? NO (corrección de instrumento, R167.5)    │
│ desviación: ─────────────────────────────────────────────────────────────────────────│
│   la unidad del delta: la ronda publicó −0,000128 y son −0,0128 PUNTOS; el propio     │
│   artefacto de T20 lo delató y se corrigió en ADR 0266, real-progress y el artefacto. │
│   Y el «43 scripts» de T38 no se reproduce: su comando da 18, el ámbito completo 45.  │
│ PRIMERA FRASE DEL PROMPT 104: ───────────────────────────────────────────────────────│
│   «La ronda que cablea la confianza y descubre si el tejido gana las 72 tareas que    │
│   le faltan: los 3,00 de `capacidad_solo_tejido` medidos, no prometidos.»             │
└──────────────────────────────────────────────────────────────────────────────────────┘
```

## The seven rules of the round, and how each was shown red

| rule | step | demonstrated red by |
| --- | ---: | --- |
| R211 | 191 | a `ronda-vigente.json` with `ronda: 40`, which names the item and its computed age |
| R212 | 192 | an axis artifact with the flag removed, which names the file |
| R213 | 193 | a retired axis still saying `entra_en_la_formula: true` |
| R214 | 194 | setting the remeasurement's own `juez` back to the retired judge |
| R215 | 195 | making `nodos_fisicos()` return `documentos + 1` |
| R216 | 196 | `70.45` for capacity and `R215` for the last rule |
| R217 | 197 | putting the `(sin motivo escrito)` sentinel back |

**P6 said 7 of 7 and it is 7 of 7.** Each red was produced by injecting the defect the rule
targets, and each was restored to green afterwards.

## What is honest to say about the capacity

**It went down, and the round says so in its own title.** The 0,08 of weight behind `calibracion`
and `robustez_en_dificil` was being charged with a judge that R84/R96 retired. From this round it is
charged with the round-102 remeasurement, which carries an interval and a verdict. The raw sum is
**70,4393 → 70,4265**, and the published figure crosses a hundredth at the same time.

**`no_separable` is a verdict, not a zero**: the round-72 value sits inside the remeasurement's
interval, so the two do not distinguish at this resolution. Charging the remeasurement is a choice
about *which instrument is live*, not a claim that one number is better.

## What the round bought, item by item

| | before | after |
| --- | --- | --- |
| the formula's round | `RONDA_ACTUAL = 94` (a constant) | **derived from the tree**, ADR 0265 |
| an axis without `entra_en_la_formula` | charged **3,00 points** | contributes **0** and turns step 192 red |
| `versatilidad` after its ADR retired it | still declared `true` | declares **`false`** in the artifact read |
| the 0,08 with a retired judge | charged anyway | **charges the remeasurement**, ADR 0266 |
| `nodos_fisicos` | counted **documents** | counts **machines**, ADR 0268 |
| the agent document | `4.3.6` / 68,92 / R179 | **checked against the tree**, ADR 0269 |
| a superseded artifact | `(sin motivo escrito)` | **says why**, ADR 0270 |
| the confidence contract | untested | **the engine returns it**, ADR 0271 |

**None of those eight moves the capacity up.** That is the round: eight instruments fixed, 0,00 points
claimed, and one drop published because the truth changed.

## The four things that were learned the expensive way

1. **A red without the real parser is not red.** The confidence probe first published `falsado` from
   my own bug — it looked for `completion_probabilities[].probs[].prob`, and this build returns a
   per-token `logprob`. Had it shipped, item 9 would have closed as uncollectable for a false reason.
2. **A harness that breaks nothing checks nothing.** R215's first version copied
   `jetson-formateado.md`, which carries no valid `uname -a`; copying it changed nothing, so the
   check stayed green on the defect it targets. A fixture in a temp directory made it measurable.
3. **R182 has three sides, not two.** Changing the check and the document is not enough: the
   **fixture** in `test_metrics_gate.py` must move in the same commit. It did not, and the phase-6
   push died at step 4 with `9 failed, 1029 passed in 519.51s`.
4. **A unit travels with its figure.** The delta was published as −0,000128 beside a capacity in
   points; it is **−0,0128 `puntos_de_capacidad`**. The artifact written to prove T20 is what caught
   it, and R168 exists for exactly that.

## The budget

**40 declared · 3 executed · 37 returned · 0 pending.** Each returned row carries its own
`devuelta_por` in `examples/presupuesto-v103.json`, so «returned» is not `declared − executed` by
construction: a row without a written reason would count as pending against the ceiling of 500.

## The nine open items

**Nine at the opening, nine at the close.** This round touched **one** of them — item 9, the
confidence contract — and closed **none**: it measured a precondition, which is not the same thing.
[`reparto-v103.md`](reparto-v103.md) has the table with owner, round and criterion for each.
