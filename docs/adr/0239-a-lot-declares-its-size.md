# ADR 0239 · A lot declares its size before it starts, and does not grow halfway

- **Status:** Accepted
- **Date:** 2026-11-16
- **Round:** 99 (phase 1, plus every lot of phases 2–8)
- **Rules:** R51, R124, R166, R176, R181

## 1 · The decision

**Every translation lot publishes `documentos_declarados` and `palabras_declaradas` before the first
document is touched, and closes with the same four numbers it opened with.** A lot that translates more
documents than it declared is not extended: it **splits in two**, each half with its own
`propuesta_con_ADR` and its literal command. The sum of the lots is the round's declared total, checked
with an integer.

## 2 · Why: the same defect as round 97, with a different unit

Round 97 declared its generations in one phase and executed them in another, and published **562 over
460** — one field with two meanings. The translation has the identical trap: a lot that starts with 12
documents and closes with 31 did not declare its cost, **it discovered it**.

The round applies the same three numbers per lot that R166 demands per generation block — declared,
executed, returned — because a budget nobody declares is a budget that cannot be overspent.

## 3 · The defect this ADR found while being written

The first version of the seven lots used git pathspecs directly, and **every lot overlapped**:

```text
lote1:    4 docs    17462 palabras
lote2:  233 docs   174092 palabras
lote3:  419 docs   298321 palabras
lote4:  311 docs   224236 palabras
lote5: 1008 docs   818030 palabras   <- the whole tree
lote6:  216 docs   474740 palabras
lote7:    3 docs    18247 palabras
total: 2194 documents
```

The repository has about **1 000** tracked `.md`. `docs/*.md` as a git pathspec is **recursive**, so
`lote5` swallowed everything, and every document was counted up to seven times.

And R181's identity **passed anyway** — because `total_declarado` was computed as the sum of the same
wrong set. **A tautology, not a check.** The fix is two things at once: a `filtro` of depth for a glob
whose real depth git ignores, and **the order of the lots matters** — each lot claims only what no
earlier lot claimed.

After the fix, the seven lots are **disjoint by construction**:

```text
lote1:    4 docs    17462 palabras
lote2:  233 docs   174092 palabras
lote3:  419 docs   298321 palabras
lote4:  311 docs   224236 palabras
lote5:   19 docs    67955 palabras
lote6:  216 docs   474740 palabras
lote7:    3 docs    18247 palabras
total: 1205 documents, 1 275 919 words declared
```

And the **21 tracked `.md` that no lot claims** are published too, with their reason: they are dated
documents that R123 forbids rewriting (`docs/audit/`, `docs/incidents/`), indices, and folders no phase
of the round declares. A denominator that is not going to be touched is still a denominator, and leaving
it out of the count without naming it is the defect R176 exists to catch.

## 4 · The proof that it bites

```text
$ python scripts/rojo-reglas-v99.py --solo R181
  . R181: verde -> rojo al romper `documentos_traducidos 9 > declarados 4` -> verde al restaurar
```

## 5 · What it does not do

It does not decide **which** documents each lot contains — that is the round's plan, published in
`examples/lotes-v99.json` with its globs. It does not forbid a lot from being large: it forbids a lot
from being **larger than it said**.
