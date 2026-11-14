# Phase 5 · The hardware decision — closing record

> **Round 96 · PROMPT 96.** T53–T62. Rules R25, R38, R41, R123, R125, R147, R148, R150, R151,
> **R171** (new). **Zero generations** — this phase reads what phase 2 measured.
>
> Verification: `python scripts/check-fase.py 5`

## 1 · What the phase asked, in one line

Put the purchase condition and the release condition in the same table, with their figures, and
**elevate the decision instead of taking it**.

## 2 · The table, which is the whole phase

| condition | asks | today | with the purchase | crosses? |
| --- | ---: | ---: | ---: | :---: |
| **release** (R38) | 70,92 | 69,27 | **72,6033** | **yes**, 1,6833 of slack |
| **purchase** (ADR 0061 A.1) | 80,00 | 69,27 | **72,6033** | **no**, 7,3967 short |

**The purchase crosses the release and not the purchase condition.** That sentence, with those two
figures, is what five rounds of waiting were missing: the project was optimising towards 80 % in
order to buy something that 72,60 already pays for.

## 3 · The tickets

| ticket | estado | artefacto | qué | cifra |
| --- | --- | --- | --- | --- |
| **T53** | cerrado | `examples/dos-condiciones-v96.json` | las dos condiciones en la misma tabla (R171.1) | **72,6033** cruza release, no compra |
| **T54** | cerrado | `examples/dos-condiciones-v96.json` | el coste y la holgura por punto | **360 USD · 108 USD/punto · 1,6833** |
| **T55** | cerrado | `examples/dos-condiciones-v96.json` | lo que la compra **no** desbloquea | ARM64 · Docker · los 10,73 · `versatilidad` |
| **T56** | cerrado | `examples/hoja-ciega-creatividad-v95.json` | la hoja ciega, emitida y sellada y **vacía** | **20 filas sin etiqueta** (R125) |
| **T57** | cerrado | `examples/dos-condiciones-v96.json` | la opción de software, **proyectada** | **+1,6362** a 17 de 22 |
| **T58** | cerrado | `scripts/check-rules.py` | R171 con su rojo | **paso 149 · 3 rojos** |
| **T59** | cerrado | `docs/operations/techo-v96.md` | el techo recalculado (R147) | **30,73 · Δ +0,00** |
| **T60** | cerrado | `docs/adr/0220-dos-condiciones.md` | ADR 0220 · la decisión que se eleva | Aceptado |
| **T61** | cerrado | `examples/palancas-v96.json` | cada palanca con sus tres piezas (R150/R151) | **3 palancas, 0 cableadas** |
| **T62** | cerrado | `docs/operations/backlog.md` | el backlog, con quince abiertos como máximo | **9 de 15** |

## 4 · T56 · the blind sheet is re-emitted and left empty

The `creatividad` sheet is the one lever in this round that **a machine cannot pull**. It was
emitted in round 95 with `sha256 a1ff3099…`, and this phase re-checks it rather than refilling it:

| what it must be | is it? |
| --- | --- |
| blind (no judge score, no correction or reasoning component) | **yes** |
| sealed (its rows hash reproducible with `separators=(",", ":")`) | **yes** |
| **empty** (`etiqueta`, `motivo`, `persona` blank on all 20) | **yes** |

**The system does not label it, and does not fill it in "to close the ticket".** R125 is literal, and
a filled-in sheet would be the round-95 error with a person's name on it.

## 5 · T57 · the projection, and why it is not the prompt's

The prompt gives four different figures for the same lever (§0.2, §2.2, §5.1, §5.2), and none of them
comes from executing the artifact's formula. The base case of its own table falsifies itself:
`(11/140 − 0,5) × 6 = −2,53`, not `0,00`.

**The axis does not compare 140 tasks against 140.** It compares the **22 discordant** ones — where
the tissue and the router answer differently — and today it wins 11 and loses 11. So
`estado = k/22`, and the significance threshold is **17 of 22** (`p = 0,0169`), not 83 of 140. That
was written down in `docs/operations/desacuerdo-p96.md` §1 **before** this phase measured anything.

| k of 22 | estado | Δ points |
| ---: | ---: | ---: |
| **11 (today)** | 0,5000 | **0,00** |
| **17 (significant)** | 0,7727 | **+1,6362** |
| 22 (all) | 1,0000 | **+3,0000** |

**And phase 2 falsified the premise of the whole route.** Five strategies, none beating the router:
`seleccion` +0 · `consenso_numerico` +0 · `consenso_textual` +0 · `union_corroborada` −11 ·
`fusion_conclusion` −7. With no positive net the mechanism is not wired (R164), so the axis stays at
**0,5000** and this projection stays labelled **projected** — not measured, not promised.

## 6 · What this phase does not move

**Capacity: +0.00.** No lever is wired, no threshold moves, no item changes value. The ceiling stays
at **30,73** and that is *not* good news: a ceiling that does not fall is a ceiling that has not been
collected.

## 7 · The decision this phase leaves to the titular

> **The purchase crosses R38 (72,6033 ≥ 70,92) and does not cross the purchase condition
> (72,6033 < 80,00). The decision is the owner's (condition B of ADR 0061); this round gives him both
> figures and takes neither.**

Three columns, no adjectives:

| route | what it needs | where it lands | cost | who pays |
| --- | --- | ---: | --- | --- |
| software, measured with a valid instrument | `tareas_compuestas_resueltas` + `cobertura_de_categorias` | **69,60** | 0 USD, needs a person for the sheet | the agent and the owner |
| software, **projected** | the axis winning 17 of 22 | **70,91** (eje solo) · **71,19** (con firma) | 280 generations | the agent |
| hardware | two nodes | **72,6033** | **360 USD** | the owner, as a decision |

## 8 · Two things declared on purpose

1. **The projection is not a promise.** Phase 2 measured five strategies and all five failed;
   publishing the projection as a plan would be publishing the table that the round just falsified.
2. **Condition A is not lowered.** `80,0` and `70,92` live in `check-rules.py`, not in the artifact,
   so "making the purchase fit" is a red step. Three reds demonstrate it.
