# Phase 5 · `creatividad`: signature or withdrawal without raising the coverage (T47–T54) · round 98

> **Phase close.** Written in English on purpose: R170 says the repository is published in English and
> R178 counts a new Spanish document as new debt. An act that declares the debt cannot add to it.

## The headline

**The category cannot pass with this instrument, and removing it from the denominator would have
paid 0,2858 points for knowing nothing.** It stays where it is: coverage **0,8571**, item untouched,
effect on the figure **0,0000**.

## T47 · The blind sheet, emitted and sealed

`examples/hoja-ciega-creatividad-v97.json`:

| field | value |
| --- | --- |
| `estado` | **`emitida y sin firmar`** |
| `filas_selladas` | **20** |
| `filas_etiquetadas_por_una_persona` | **0** |
| `filas_firmadas` | **0** |
| `sello_verificado` | **`true`** |
| `sha256_de_las_filas` | `a1ff3099…` |

Twenty rows, zero labels, **fourth round**. `0,26` accents per 100 words of the act that declares it,
and that is not a detail: it is the same repository that phase 4 measured.

## T48 · The ingestor refuses, and it was demonstrated

The refusals were **exercised**, on copies in `%TEMP%`, with the repository untouched:

| injected defect | ingestor's answer | `rc` |
| --- | --- | ---: |
| labels written with the old seal | `el sello no reproduce: la hoja dice a1ff3099… y da cd6fb106…` | 1 |
| valid labels, no `persona` | `20 fila(s) sin persona … la etiqueta humana no la pone el sistema (R125)` | 1 |

**And the first run was a false positive.** It reported both as refused while they were dying of a
`SyntaxError` in the copied script — a stray `import pathlib` placed before the module docstring. The
exit code was `1` in both cases, which is exactly what a broken demonstration looks like when nobody
reads the output. **A red that fails for the wrong reason is not a red**, and this is the third time
this round that an instrument has measured something adjacent to what it claimed to measure.

## T49 and T53 · The decision, and its three zeros

**It is not withdrawn.** Reading R179 literally: a withdrawn category counts as not covered and stays
in the denominator, so the item does not move.

| case | coverage | points |
| --- | ---: | ---: |
| left as it is (`no_cubierta`) | **0,8571** | **0,0000** |
| withdrawn and counted as not covered | **0,8571** | **0,0000** |
| signed by a person | 0,8571 until signed | 0,0000 until signed |

**What undoes the zero is named, not promised**: fifteen minutes of a person on the 20 rows. With
labels in place the category could be covered and the item would be worth **+0,2858**. Without a
signature it is worth zero, and the repository publishes that instead of filling the gap itself.

## T50 · R179 in the gate, with its reds

`--solo-cobertura-denominador` is **step 157**. **Seven reds demonstrated** in
`scripts/rojo-reglas-v98.py`, each restored byte for byte:

| injected defect | caught |
| --- | --- |
| lowering the denominator when withdrawing | yes |
| withdrawing without an ADR | yes |
| withdrawing without the three figures | yes |
| a withdrawal that raises the coverage | yes |
| withdrawing in the round that measures | yes |
| a coverage that does not reconcile with covered/total | yes |
| a blind sheet filled in by the system | yes |

## T51 · The coverage with the right denominator

| reading | coverage |
| --- | ---: |
| 6 of 7, as it is | **0,8571** |
| 6 of 6, **if withdrawn** (forbidden) | 1,0000 → **+0,2858 apparent** |
| 6 of 7, withdrawn and counted as not covered | **0,8571** — the same |

**The two legitimate readings give the same number.** That is what R179 buys: the temptation stops
existing because withdrawing no longer pays.

## T52 · The score, and the ceiling that decides it

| `creatividad` | value |
| --- | ---: |
| score with the six methods | **0,2190** |
| correct out of 20 | **0** |
| instrument ceiling | **0,6000** |
| threshold for "correct" | **0,7000** |
| `legible` | **false** |

**The ceiling is below the threshold: no answer can be correct, not even the reference answer.**
The category cannot pass with this instrument, and the artifact says so with its consequence instead
of hiding it behind the score.

## T54 · ADR 0234

`docs/adr/0234-withdrawing-a-category-is-not-fixing-it.md`, with the three figures of the category,
the instrument's ceiling and the coverage before and after — identical.

## The eight tickets

| # | ticket | state | artifact | evidence |
| ---: | --- | --- | --- | --- |
| **T47** | cerrado | `examples/cobertura-denominador-v98.json` | the blind sheet, emitted and sealed | 20 rows sealed, 0 labelled, seal verified |
| **T48** | cerrado | `docs/operations/fase-5-closures-v98.md` | the ingestor that refuses | two refusals exercised, `rc=1`, and the false positive published |
| **T49** | cerrado | `examples/cobertura-denominador-v98.json` | withdrawal with an ADR and without raising the coverage | denominator stays 7, coverage 0,8571 unchanged |
| **T50** | cerrado | `scripts/check-rules.py` | R179 in the gate | step 157, seven reds |
| **T51** | cerrado | `examples/cobertura-denominador-v98.json` | the coverage with the right denominator | 0,8571 by both legitimate readings |
| **T52** | cerrado | `examples/cobertura-denominador-v98.json` | the score with its ceiling | 0,2190 with ceiling 0,6000 against threshold 0,7000 |
| **T53** | cerrado | `docs/adr/0234-withdrawing-a-category-is-not-fixing-it.md` | the declared decision | 0 points in all three cases |
| **T54** | cerrado | `docs/adr/0234-withdrawing-a-category-is-not-fixing-it.md` | ADR 0234 | with its row in the index |

## What this phase does not claim

- **It does not claim the category is well measured.** The opposite: the ceiling is 0,6000 against a
  threshold of 0,7000, so the instrument cannot certify it either way.
- **It does not close the gap.** The gap closes with a person, a pen and fifteen minutes.
- **It does not forbid withdrawing `creatividad` forever.** It says withdrawing it **does not pay**,
  so if a future round withdraws it, the coverage will still read **0,8571**.
