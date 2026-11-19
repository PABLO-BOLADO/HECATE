---
id: 0267
title: An axis declares whether it enters the formula, and a retired axis says so in its artifact
status: accepted
date: 2026-11-19
round: 103
rules: [R11, R121, R123, R203, R212, R213]
supersedes: null
superseded_by: null
---

# 0267 · An axis declares whether it enters the formula, and a retired axis says so in its artifact

## The two defects, in the title (R169)

**R212.** `examples/eje-capacidad-v95.json` published `estado: 0.5`, `medible: false`, `p: 1.0`,
`solo_tejido: 11`, `solo_router: 11` and **had no `entra_en_la_formula` field**. The reader printed
`[sin flag: cuenta como true]` and charged it: $0{,}06 \times 0{,}5000 = 0{,}0300$ — **3,00 points**,
6,25× the 0,48 missing for R38. An omission is not a declaration.

**R213.** `examples/eje-versatilidad-v87.json` still declared `entra_en_la_formula: true` with
`desenlace: "fragil"` **after** ADR 0257 retired the axis by its own control. R203 does not catch
this: it checks that a retired axis does not come back with a new control, not that the live artifact
contradicts the verdict.

## What changes

### The reader

`medida_de_manifestacion` no longer fills an absent flag with `true`. The per-file decision moves to
`estado_de_un_eje(clave, fichero, datos)`, and its first branch is:

```python
if "entra_en_la_formula" not in datos:
    return 0.0, f"examples/{fichero} no declara entra_en_la_formula: aporta 0 (R212)"
```

So an absent flag **contributes 0** and the source is an error that names the file. The gate turns
red too (step 192); belt and braces, because a number nobody checks is a number that can be wrong.

### The clause this repeals, and why it is safe now

R121 clause (c) said «flag absent counts and says so». That was written when artifacts predated the
flag, and it protected the historical series. **Today no artifact is older than the flag**: the four
axis artifacts the formula reads all declare it. A compatibility clause that no longer protects
anyone is an open door — and it was open on the one axis that charged 3,00 points.

The test that fixed the old behaviour,
`test_un_artefacto_sin_flag_cuenta_como_true_y_lo_dice`, is **replaced in the same commit** by
`test_un_artefacto_sin_flag_no_suma_y_lo_dice_nombrando_el_fichero`, which asserts `estado == 0.0`
and that the source names the file. A new test, `test_los_tres_casos_del_flag_en_una_sola_funcion`,
covers `true`+1,0 → 1,0, `false`+1,0 → 0,0 and absent → 0,0 naming the file, so no single branch can
satisfy the whole by returning a constant.

### The artifacts

Neither dated file is rewritten (R123). Two new artifacts carry every field of their origin and add
the declaration, citing the origin in `origen`:

- `examples/eje-capacidad-v103.json`: the v95 fields, `entra_en_la_formula: true`, and
  `motivo_del_flag` citing **ADR 0211 §4** — the axis is charged with the **level** of the sealed
  bank (140 tasks), not with the significance of the difference. That is why a `medible: false` axis
  with `p = 1.0` still enters: what it measures is a figure of the product.
- `examples/eje-versatilidad-v103.json`: the v87 fields, `entra_en_la_formula: false`, and
  `retirada: {adr: "0257", real: -0.3029, barajado: -0.1904}`.

Both are written by `scripts/ejes-v103.py`, a declared generator: re-running it reproduces the two
files from their originals, so they are derived and not hand-copied.

`ARTEFACTOS_DE_EJE` points to the two new files.

## The gate

- **R212** (step 192): every artifact `ARTEFECTOS_DE_EJE` reads declares the flag as a boolean —
  absence is red, naming the file — and a `true` carries a `control_negativo` with `senal_real`,
  `senal_con_barajado`, `caida` and a `desenlace` other than `artefacto`.
- **R213** (step 193): an artifact that declares `retirada` names its ADR, the ADR exists in
  `docs/adr/`, and the flag is `false`.

Both demonstrated red before committing: removing the flag from `eje-coherencia-v87.json` turns 192
red with «examples/eje-coherencia-v87.json no declara entra_en_la_formula: el eje `coherencia`
entraria por omision (R212)»; forcing `true` on the retired versatility turns 193 red with
«... declara retirada (ADR 0257) y sigue con entra_en_la_formula=True ... (R213)».

## What did not move, and the arithmetic

Capacity **70,44 → 70,44**, weight sum **1,00** (`examples/capacidad-v103-fase2.json`). Every axis
keeps its state: `capacidad_solo_tejido` 0,5000 → 0,0300 contributed before and after, because the
flag it now declares is `true`; `versatilidad` was already 0,0000.

So the 3,00 the axis charges are **not** removed by this round. What is removed is the possibility of
charging them **by saying nothing**: the next artifact that wants those 3,00 has to declare it and
carry its control.

## The cost

**0 generations.** Instrumentation.

## If this decision is wrong

If a future measurement retires `capacidad_solo_tejido`, its artifact declares `retirada` and sets
the flag to `false`; R213 then holds it there. If a new axis is added, its first artifact must
declare the flag or the gate refuses to publish — which is the point.
