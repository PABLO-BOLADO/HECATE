---
id: 0266
title: A figure is charged with the current instrument or not charged
status: accepted
date: 2026-11-19
round: 103
rules: [R11, R121, R126, R135, R201, R214]
supersedes: null
superseded_by: null
---

# 0266 · A figure is charged with the current instrument or not charged

## The mechanism, in the title (R169)

**`calibracion` and `robustez_en_dificil` (0,08 of the formula) were charged with a judge that R84
and R96 retired.** The round-102 remeasurement —three components, interval at 95 %, verdict
`no_separable`— existed in `examples/retirados-v102.json` and no reader consumed it. A figure
produced by an instrument the project has withdrawn is not a measurement of the product; it is a
measurement of a product that no longer exists.

## What changes

### The items

`medida_del_juez_vigente()` reads `examples/retirados-v102.json` and rewires the two items to it,
requiring **value, interval and verdict**. If any of the three is missing it contributes 0 and the
source says which is missing: a remeasurement without an interval is the same problem again (R126).

The source the formula publishes carries all three:

```
examples/retirados-v102.json -> completo.componentes.calibracion = 0,6483 [0,6192; 0,6783]
veredicto no_separable (juez de tres componentes, R214)
```

### The procedures

All four items that once declared the retired judge name their live instrument now: the two rewired
here say round **102**, and `acierto_del_banco` / `cobertura_de_categorias` say round **94**, which
is where their real source (`calidad-banco-v94-analisis.json`, three-component TaskJudge) was
measured. Three items keep a `retirada` field (`latencia_p50` and the two the contract already
owns); `calibracion` and `robustez_en_dificil` no longer do, because their instrument is not retired
any more.

### The gate

**R214** (step 194) recomputes the formula, reads the `juez` of each item's source artifact and
refuses any item whose source declares a retired judge; an item citing `retirados-v102.json` must
publish its interval and its verdict in the source. It recomputes rather than reading
`examples/auditoria-instrumentos-v103.json`, so a stale artifact cannot back a green (R159).

Demonstrated red: setting the remeasurement's own `juez` to the retired one turns step 194 red with
«`calibracion` se cobra con retirados-v102.json, cuyo juez `sentence-transformers/all-MiniLM-L6-v2`
esta retirado (R214)», and the same for `robustez_en_dificil`; green on restore.

## The arithmetic, and the published figure crossing a hundredth

$$\Delta_{puntos} = 100\left[0{,}04\,(0{,}6483-0{,}6701) + 0{,}04\,(0{,}5441-0{,}5255)\right] = \mathbf{-0{,}0128}$$

The capacity goes **70,4393 → 70,4265**, so the delta is **−0,0128 `puntos_de_capacidad`** —
equivalently **−0,000128** as a fraction, because the formula publishes percent. The unit travels
with the figure (R168): publishing «−0,000128» next to a capacity in points is the same defect the
round is chasing, one order of magnitude smaller. The published two-decimal figure goes **70,44 →
70,43** because the raw value crosses a hundredth. This is within the **±0,01 band declared when the
round opened** and is published rather than smoothed (R11). The 2,48-point shortfall to R38 is not
affected in any material way: this is a correction, not a regression.

## The clause this replaces: R135's tablero head

R135 required that **two of the top three** items of the tablero (ordered by margin×age) had a
retired source. That was written when a retired source meant "margin recoverable by re-measuring".
But an item charged with a retired instrument is exactly what R214 forbids, so the clause
**constrained the system to keep the defect alive** to satisfy its own gate.

It is **replaced** by the opposite invariant: **no item in the top three may have a retired
source**. This is not a weakening in intent — it is the invariant R214 implies. It is weaker in
force *today*, because the only remaining retired source (`latencia_p50`, state 1,0, margin 0)
sorts to the bottom of the tablero by construction; it becomes strict the moment an item with a
retired source has positive margin, which is precisely when it must fire.

The generator `scripts/build-tablero-v96.py` mirrors the inverted clause in `_problemas()` and
refuses to write a tablero the gate would reject, so generator and check cannot drift apart. The
document it produced for this round is `docs/operations/tablero-v103.md`, and R135 reads the
tablero of the current round (with a fallback) instead of the hardcoded `tablero-v96.md` snapshot
that had been crossing a round-96 document with a live `PROCEDENCIA` since round 96.

## What did not happen

- The weight is **not** redistributed (R121): 0,08 stays 0,08.
- The remeasurement is **not** re-measured (R14): it is read.
- The 2 items the contract owns are **not** rewired here: their source already changed in round 94.

## The cost

**0 generations.** It reads `emergence-raw-v2.json`'s rescores, already on disk.

## If this decision is wrong

If a later round shows the remeasurement itself used a retired judge, step 194 turns red and names
it; that is the check doing its job. If the two items need a fresh measurement rather than the 102
rescoring, that is a new round with its own ADR, and it starts by reopening this one (R14).
