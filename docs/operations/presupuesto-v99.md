# The generation budget of round 99 (R124, R166, R181)

> **T7 of the language round.** Written on **2026-11-16** from base `v4.3.16` (`565a790`).
> Verified by `python scripts/check-presupuesto-v99.py`.
>
> **This round declares zero generations.** Translating does not call a model, and R138 requires that
> fact to be declared rather than left implicit. What the round does with the budget is **retire the
> 520 that rounds 97 and 98 promised and did not take**, so that round 100 does not open blocked.
>
> **Why the column names below are Spanish while this document is English.** `generaciones`,
> `celulas`, `estimado` and `real` are **literals R124 greps** (`_problemas` of the rule looks for
> exactly those four words). Section 3.6 of the prompt puts them in the list of things that are not
> translated, next to the generation contract and the JSON keys, because a translated literal leaves
> the check **blind without turning it red**. Translating this table's headers was tried in this
> round and R124 went red within the minute — see **D99-L10** in `desacuerdo-p99.md`.

## 1 · What this round declares

| bloque | generaciones | celulas | estimado | real |
| --- | ---: | ---: | ---: | ---: |
| translating the seven lots (phases 2-8) | **0** | 0 | 0 | 0 |
| census, controls and verifications (phases 0-1, 9) | **0** | 0 | 0 | 0 |
| **total** | **0** | | **0** | **0** |

**Zero is the honest number and it is also the constraint that makes this round possible.** R124's
ceiling is 500 pending; the round opens with **520** inherited and closes with **0**. A round that
declared 140 new generations would be asking the project to measure something while it is trying to
make the thing that measures readable.

## 2 · The 520 that are retired, with their source

The prompt's section 5.2 states the debt; the ledgers agree with it, and the arithmetic is here rather
than quoted:

| round | declared | executed | returned | where from |
| --- | ---: | ---: | ---: | --- |
| 97 | 460 | 282 | **280** | `rounds/v97/ledger.json`, phase 2 returned whole |
| 98 | 240 | **0** | **240** | `rounds/v98/ledger.json`, the whole round returned |
| **deuda** | **520** | **420** | **100** | |

```text
$ python -c "import json;d=json.load(open('rounds/v97/ledger.json'));print(d['presupuesto_declarado'],d['generaciones_ejecutadas_total'])"
460 282
$ python -c "import json;d=json.load(open('rounds/v98/ledger.json'));print(d['presupuesto_declarado'],d['generaciones_ejecutadas_total'])"
240 0
```

**Both rounds returned their budget for the same reason, and it is a legitimate one**: there was no
inference backend. Round 97's phase 2 measured nothing because the composite bank stopped informing
without a wireable base; round 98 executed nothing because the `.pt` files are the NCM and not the
pool. **A third round declaring the same budget for the same reason would be a decision not to measure
dressed as a plan** — which is exactly what R181 exists to forbid.

**The retirement is ADR 0239's (T80)**, with the five fields of R51 and the literal command. This
document declares the numbers; the ADR gives the reason and the date.

## 3 · The three readings of the carry-over, and which one this table uses

The carry-over has three honest readings and they differ because round 97's phase 3 **overran**: it
declared 140 and executed 282.

| reading | 97 | 98 | total | source |
| --- | ---: | ---: | ---: | --- |
| **by phase** (the prompt's) | 280 | 240 | **520** | `fases[].generaciones_declaradas` |
| **by budget with margin** | 460 − 282 = 178 | 240 | **418** | `presupuesto_declarado` |
| **by declared total** | 420 − 282 = 138 | 200 | **338** | `generaciones_declaradas_total` |

**This document uses 520**, because R124's ceiling is about what a round said it would do and did not
do, and by that definition no phase of either round executed its declaration. The other two are
published beside it so that nobody has to guess which one the gate saw (R176). Part I of
[`desacuerdo-p99.md`](desacuerdo-p99.md) records the three readings as **D99-7**.

## 4 · Pending at close: zero

| what | at open | at close |
| --- | ---: | ---: |
| declared | 0 | 0 |
| executed | 0 | 0 |
| returned | 0 | 0 |
| retired | 0 | 520 |
| pendiente | 520 | **0** |

`python scripts/check-presupuesto-v99.py --cierre` is the command that enforces the right-hand column.
It fails while anything is still pending, and it does not care how much was declared: one generation
left pending is enough to leave round 100 above the ceiling before it starts.

**At phase 0 nothing has been retired yet**, so the plain run reports the inherited debt and exits
green on the columns; `--cierre` is T80's run, and it is the one that demands zero.

## 5 · R181 · a lot declares its size before it starts

The translations are this round's equivalent of the generation budget, and the same trap applies: a lot
that starts with 12 documents and closes with 31 did not declare its cost, it discovered it. Every lot
publishes four numbers **before** it begins and the same four at close:

```text
palabras_declaradas    palabras_traducidas
documentos_declarados  documentos_traducidos
```

If `documentos_traducidos > documentos_declarados`, the lot **splits in two**, each half with its own
`propuesta_con_ADR` and its literal command, and the sum of the lots equals the total the round
declared. That identity is checked with an integer, not with prose.

## 6 · The literal commands

```bash
# the retirement (T80)
python scripts/check-presupuesto-v99.py --cierre

# a lot, declared before it starts and closed after (R181)
python scripts/lote-v99.py --declara lote1
python scripts/lote-v99.py --verifica lote1

# the census that establishes how much debt there was to begin with
python scripts/idioma-v99.py --censo
```

## 7 · What this budget does not pay

- **It does not pay the CUDA toolkit install or the `llama.cpp` rebuild.** The engine is still compiled
  without CUDA (`examples/motor-v99.json`: `--list-devices` answers `(none)` with **6 113 MiB** of GPU
  present). That is a software debt with a date, closed as a route under R174 (T8), and it is not a
  generation cost — mixing it here would inflate a number R124 compares against 500.
- **It does not pay the translation itself in generations.** 378,5 hours of work at 2 000 words/hour
  are *human-equivalent* hours, published in §3.2 of the round and in
  [`idioma-v99.json`](../../examples/idioma-v99.json), not machine generations.
- **It does not re-declare the 520 a third time.** That is the whole point: **520 retired, 0 declared,
  0 pending**, and the next round opens on zero.
