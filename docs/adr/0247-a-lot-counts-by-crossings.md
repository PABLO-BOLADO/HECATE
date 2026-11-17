# ADR 0247 · A translation lot is counted by documents that crossed, not by documents written

- **Status:** Accepted
- **Date:** 2026-11-17
- **Round:** 100 (phase 1)
- **Rules:** R189, R118, R170

## 1 · The decision

**A closed lot publishes `por_encima_antes`, `por_encima_despues` and `documentos_que_cruzaron`,
and its figure is the third one.** A document that is still above the language threshold when the lot
closes does not count, however many words were touched.

## 2 · The defect it closes

It is possible to work through a document and leave its ratio where it was: translate the headings,
keep the terms in Spanish, and the counter does not move. Round 99 declared **7 lots** and published
**0 translated** while the census stayed at 942 documents above the threshold.

**A lot that does not move the census has reviewed a document, not translated it.**

## 3 · What it obliges

- `documentos_que_cruzaron ≤ documentos_traducidos`: you cannot cross more than you touched.
- A lot with crossings publishes that the census **went down**; a lot with crossings and a flat census
  cannot close.
- `documentos_traducidos ≥ documentos_declarados`: a lot that declared more than it translated does
  not close either (`R181`).

## 4 · Verification

`python scripts/check-rules.py --solo-cruce-del-umbral` and
`python scripts/lote-v100.py --verifica <lot>`. In round 100 the first closed lot (`lote1`) reported
**2 of 2 crossed** and a census from **943 to 940**, and the rules caught three defects in their own
reading while doing it.

## 5 · What it does not decide

It does not say how many lots a round may close. It says that a lot which closes must have **moved
the number it exists to move**.
