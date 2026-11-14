# ADR 0219 · Publishing in English is not rewriting the numbers

- **Estado:** Aceptado
- **Fecha:** 2026-11-14
- **Ronda:** 96 · phase 4 (T41–T50)
- **Rules:** R1 (no green that compares nothing), R14 (a change of instrument is a different
  system), R51 (a ticket closes closed / falsified / proposed-with-ADR), R123 (one concept, one
  figure), R124 (the generation budget is declared), R149 (the contract has a `sha256`),
  R170 (new)
- **Relacionado:** [0186](0186-rules-must-govern.md) (a rule that does not govern),
  [0218](0218-la-etiqueta-era-la-que-mentia.md) (the same pattern one phase earlier),
  [0040](0040-non-negotiable-rules.md) (the rules carry their command),
  [0113](0113-multi-component-judge.md) (the instrument whose contract is not translated)

> **The front-matter keys of this ADR stay Spanish on purpose** (`Estado`, `Fecha`, `Ronda`,
> `Reglas`, `Relacionado`). They are not prose: they are the keys the ADR index and `docs/verify.md`
> are generated from. Translating them would be R170.2 — a literal the tooling greps for, translated
> and therefore silently unmatched.

## 1 · What was asked

Phase 4 of round 96 asked for the repository to be published in English: 88 tickets over ten
phases, of which four belong to this phase — the census, the untouchable inventory, the number
extractor and the first lote.

## 2 · What came out of measuring it

The census is not an estimate and it is not an opinion: `git ls-files docs` returns **911**
versioned `.md` files, **896** of them containing Spanish characters, **937 949** words. At 2 000
words per hour of reviewed technical translation — the conservative end, because every figure in
these files has to be re-checked against its source — the work is **469.0 hours**.

```
declared for phase 4 ·       12 h
measured by the census ·  469.0 h
ratio ·                     ×39
```

**A figure off by 39× is not an estimate.** R55 already says an estimate off by more than 2× gets a
new estimate with its ADR; here the honest statement is simpler: no round of this project has ever
had 468 hours, so this is not a plan that slipped. It is a plan that was never sized.

The declared generation budget was **0**, and correctly so: translation does not call a model. The
cost is hours, and hours is the resource the round cannot invent.

## 3 · The decision

**Publish in English, in lotes, and pay the first one now.** Concretely:

1. **One document is translated: `docs/vision.md`.** Not a symbolic choice — it is the document that
   states what this project is and what it is not, and it is the one a newcomer reads first. While
   it was Spanish, the only people who could evaluate HECATE's central claim were Spanish speakers.
2. **The other five lotes close as `propuesta_con_ADR`** with the five fields of R51 and their
   literal command. Their price is measured, not guessed: 16.6 h / 189.1 h / 97.5 h / 110.4 h /
   5.5 h.
3. **Four things are never translated**, and this is the part that protects the measurement:
   `examples/instruccion-sistema.txt` (the generation contract, 34 bytes, `sha256` published),
   the JSON keys under `examples/**` (read by `compute-capacity.py` and the verifiers), the literals
   the gate greps for (`veredicto: `, `**CAPACIDAD: `, `medido: false`, `entra_en_la_formula`,
   `superado_por`, `<ruta>`, `NNNN`), and the dated documents of R123.
4. **Everything new is written in English from this phase on**, including this ADR.

## 4 · Why translating does not change a single figure — and how that is proven

A translated document that silently changes `0,0492` into `0.049` would not break the gate. It would
leave it **blind**, which is worse: nobody reads a green step.

`scripts/cuenta-numeros-v96.py` extracts the **multiset of numbers** before and after, normalising
the decimal comma so that a change of separator is not counted as a change of figure. For lote 1:

```
docs/vision.md → English     194 numbers, 194 numbers, multiset IDENTICAL
```

And the gate does not believe the artifact when it says a document is translated: it opens the file
and looks for Spanish prose (step **148**, rule R170).

## 5 · The red this phase produced, and the one it had to fix

The two reds of R170 were demonstrated by breaking and restoring: a lote declaring one number fewer
after translation, and Spanish prose returning to `docs/vision.md`.

**The second one came out green the first time.** The check looked for accented characters and the
sentence written into the test — *«La traduccion no se ha terminado de verdad»* — has none. Spanish
written without accents is common, and it is exactly the state a half-finished translation sits in.
The check now also looks for **two-word Spanish constructions that English does not produce**
(` de la `, ` no se `, ` se ha `, ` que se `, twenty-four of them), with whitespace normalised so a
phrase at the start of a line still counts, and with **code blocks and inline code excluded** so a
translated document can still quote a Spanish output line without going red.

That is the lesson of round 87 again, one level down: **a control that exists and does not govern is
not a control**, and the thing that found it was the harness, not the review.

## 6 · What this phase does not move

**Capacity: +0.00.** The traceability table of the prompt says it in its own row: the translation
moves nothing, it is hygiene declared with its cost in hours. Publishing it as progress would be the
error of round 95 with a different subject — a label where a number should be.

**The seven categories, the margins and the retired sources are untouched.** No threshold moves. No
item changes its value.

## 7 · What is left open, with its price

| lote | hours | state |
| --- | ---: | --- |
| architecture | 16.6 | `propuesta_con_ADR` |
| operations | 189.1 | `propuesta_con_ADR` |
| adr | 97.5 | `propuesta_con_ADR` |
| benchmarks | 110.4 | `propuesta_con_ADR` |
| data-architecture, performance, deep-research | 5.5 | `propuesta_con_ADR` |

**Condition for reopening:** a round whose hour budget covers a whole lote. Translating by halves
leaves the debt without a number, and a debt without a number is what R124 forbids.

## 8 · How it is verified

```bash
python scripts/traduccion-v96.py                                  # regenerates the census
python scripts/cuenta-numeros-v96.py --compara docs/vision.md <translation>
python scripts/check-rules.py --solo-idioma-ingles                # step 148
python scripts/rojo-reglas-v96.py                                 # the reds, including the unaccented one
```

**The four figures travel together: 148 / 143 / 141 / 136.**
