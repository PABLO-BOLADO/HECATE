# Phase 4 · Publishing in English — closing record

> **Round 96 · PROMPT 96.** T41–T52. Rules R1, R14, R51, R123, R124, R149, **R170** (new).
> **Zero generations executed** — this phase reads the tree; its cost is hours.
>
> Verification: `python scripts/check-fase.py 4`
>
> **This document is in English** because R170.1 says everything new is written in English from this
> phase on, and the phase record is the first thing a new reader checks against the tickets.

## 1 · What the phase asked, in one line

Publish the repository in English without changing a single figure, and say what it costs.

## 2 · The census, before anything else

| what | figure | how |
| --- | ---: | --- |
| `.md` files versioned under `docs/` | **911** | `git ls-files docs` |
| of those, with Spanish characters | **896** | regex over the content |
| words | **937 949** | on the same set |
| hours at 2 000 words/hour | **469.0** | measured, not estimated |

**Declared for the phase: 12 h. Ratio: ×39.** A figure off by 39× is not a plan that slipped; it is
a plan that was never sized. That is stated here with the number in front because the alternative —
declaring the phase "closed" — is the pattern round 95 was closed for.

## 3 · The tickets

| ticket | estado | artefacto | what | figure |
| --- | --- | --- | --- | --- |
| **T41** | cerrado | `examples/traduccion-v96.json` | the census of Spanish documents, measured and not estimated (R170.1) | **896 of 911 · 937 949 words · 469.0 h** |
| **T42** | cerrado | `examples/traduccion-v96.json` | the inventory of what is **never** translated, with its `sha256` (R170.2) | contract of 34 B + 7 literals |
| **T43** | cerrado | `scripts/cuenta-numeros-v96.py` | the number extractor, with the decimal comma normalised (R170.3) | **194 / 194, multiset identical** |
| **T44** | **falsado** | `docs/vision.md` | lote 1 · vision **and** architecture | vision done; architecture **16.6 h** of 12 declared |
| **T45** | **falsado** | `docs/operations/traduccion-v96.md` | lote 2 · operations and ceiling | **189.1 h** |
| **T46** | **falsado** | `docs/operations/traduccion-v96.md` | lote 3 · ADRs of rounds 86-90 | **97.5 h** |
| **T47** | **falsado** | `docs/operations/traduccion-v96.md` | lote 4 · ADRs of rounds 91-96 | *inside the same 97.5 h* |
| **T48** | **falsado** | `docs/operations/traduccion-v96.md` | lote 5 · benchmarks and paper | **110.4 h** (+ 5.5) |
| **T49** | cerrado | `scripts/check-rules.py` | the checks that grep Spanish literals, updated and red | **12 literals, 0 updated, and why** |
| **T50** | cerrado | `scripts/check-rules.py` | `--solo-idioma-ingles`, with its red | **step 148** |
| **T51** | cerrado | `scripts/check-rules.py` | the check count, before and after | **48 → 49** flags · **64 → 66** functions · steps **147 → 148** |
| **T52** | cerrado | `docs/adr/0219-publishing-in-english.md` | ADR 0219 · publishing in English is not rewriting the numbers | Aceptado |

**The `estado` column speaks Spanish because a parser reads it** (`check-fase.py` matches
`cerrado` / `falsado` / `propuesta_con_ADR` and nothing else). It is the R170.2 case: a machine-read
vocabulary is contract, not language. The rest of the row is English.


**T44–T48 are falsified, not postponed.** Each one carries its measured price and nothing else. The
hypothesis was that the lotes fit in a phase of 12 hours; the census says 468. A ticket that closes
`cerrado` after not doing the work is the round-95 error with another subject.

### 3.1 · T49, the ticket that could have been a formality and was not

The phase assumed that translating would break the checks that grep for Spanish literals, and that
they would have to be updated in the same commit. **Measured: twelve literals with accents inside
`check-rules.py`, and none of them had to change.** The reason is the one the inventory had already
written down: every one of the twelve is either an error message shown to the operator or a string
read from a **generated artifact** (`bloqueado_decisión`, `Ronda de esta revisión: NN`,
`Veredicto: sí/no`, the `configuración | score | cobertura | fiabilidad | ¿gana?` header, and the five
`CAMPOS_DE_PROPUESTA` of R51), never prose from a translated document.

That is worth naming because it is fragile in a specific way: **the day a translated document *is*
read for its Spanish headings, the check does not break loudly — it silently stops matching.** Which
is exactly what R170.2 forbids: the five R51 headings, `medido: false`, `entra_en_la_formula` and
`superado_por` are **contract**, not language, and stay Spanish in an English document.


## 4 · What was translated, and what proves it

**One document: `docs/vision.md`.** It is the canonical statement of what this project is and what it
is not, and while it was Spanish the only people able to evaluate HECATE's central claim were Spanish
speakers. Translating it is not a gesture; it is the difference between a claim and a claim anyone
can check.

The proof is a multiset of numbers, before and after:

```
python scripts/cuenta-numeros-v96.py --compara docs/vision.md <the translation>
  . vision.md y vision-en.md: 194 numeros, multiconjunto IDENTICO
```

194 numbers, 73 distinct, **multiset identical**, and **0** accented characters left in the file. The
decimal comma is normalised to a dot before comparing, so a change of separator is not counted as a
change of figure — a control that fires on formatting stops being read.

## 5 · The defect the red found, in the check that was supposed to catch it

The harness wrote a Spanish sentence into `docs/vision.md` and the gate stayed **green**:

```
docs/vision.md con una frase SIN tildes    VERDE  <-- el check se cree el campo del artefacto
```

The check looked for accented characters, and *«La traduccion no se ha terminado de verdad»* has
none. Spanish written without accents is common, and it is exactly the state a half-finished
translation sits in — so the check was green precisely where the defect lives.

It now also looks for **twenty-four two-word Spanish constructions English does not produce**
(` de la `, ` no se `, ` se ha `, ` que se `, ...), with whitespace normalised so a phrase at the
start of a line still counts, and with **code blocks and inline code excluded** so a translated
document can still quote a Spanish output line without going red. Both reds now go red:

```
docs/vision.md con una frase CON tildes    ROJO
docs/vision.md con una frase SIN tildes    ROJO
lote 1: numeros_despues = antes - 1        ROJO
```

**A label is not a measurement, and a check that trusts a label is a label.** That is ADR 0186 and
ADR 0218 again, one level down.

## 6 · What does not move

**Capacity: +0.00.** Phase 4 moves neither what the binary answers nor any figure the formula reads.
It is hygiene, declared with its cost in hours. The seven categories, the twenty-five margins and the
retired sources are untouched; no threshold moves; no item changes its value.

## 7 · The debt, with its price

| lote | files | words | hours | state |
| --- | ---: | ---: | ---: | --- |
| architecture | 23 | 33 145 | 16.6 | `propuesta_con_ADR` |
| operations | 359 | 378 228 | 189.1 | `propuesta_con_ADR` |
| adr | 210 | 194 979 | 97.5 | `propuesta_con_ADR` |
| benchmarks | 253 | 220 721 | 110.4 | `propuesta_con_ADR` |
| data-architecture, performance, deep-research | 9 | 11 096 | 5.5 | `propuesta_con_ADR` |
| **total owed** | **854** | **837 169** | **419.1** | 5 of 6 lotes |

**Condition for reopening:** a round whose hour budget covers a whole lote. Translating by halves
leaves the debt without a number.

## 8 · Two loose ends declared on purpose

1. **The verify table stays Spanish.** `docs/verify.md` gains its row 148 in Spanish, like the 147
   above it. One English row inside a Spanish table would make the table worse, not the repository
   more English. It is translated when lote 2 is paid.
2. **The figures in this record are the artifact's at the moment of measuring.** Adding documents to
   `docs/` changes the denominator by one; the denominator that matters — 896 files with Spanish
   prose — only moves when a document is actually translated.
