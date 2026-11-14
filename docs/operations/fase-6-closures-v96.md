# Phase 6 · The axes and the capacity — closing record

> **Round 96 · PROMPT 96.** T63–T70. Rules R78, R82, R103, R106, R121, R126, R164, R169.
> **Zero generations** — it reads what phase 2 measured.
>
> Verification: `python scripts/check-fase.py 6`

## 1 · What the phase asked, in one line

Put the four axes in one table with their resolution, recompute Σ minimum steps, and publish the
capacity **with its two deltas** — without claiming a level that did not move.

## 2 · The tickets

| ticket | estado | artefacto | what | figure |
| --- | --- | --- | --- | --- |
| **T63** | cerrado | `examples/resolucion-ejes-v96.json` | the capacity axis with its resolution and its neck | **0,5000 · p 1,0 · neck: the aggregation** |
| **T64** | cerrado | `examples/resolucion-ejes-v96.json` | the four axes in one table | **ninguno paga un minor** |
| **T65** | cerrado | `examples/resolucion-ejes-v96.json` | Σ minimum steps, recomputed | **0,6727 < 2,00** |
| **T66** | cerrado | `examples/resolucion-ejes-v96.json` | capacity and its two deltas (R103) | **69,27 · Δ +0,00 / +0,35** |
| **T67** | cerrado | `examples/resolucion-ejes-v96.json` | the comparison on the intersection | **denominator 20–27, not shared** |
| **T68** | cerrado | `docs/operations/resolucion-ejes-v96.md` | the canonical document | 7 §, 0 tildes |
| **T69** | cerrado | `docs/adr/0221-el-cuello-era-la-agregacion.md` | ADR 0221 · the state of the manifestation | Aceptado |
| **T70** | cerrado | `docs/operations/real-progress.md` | the canonical figure with the round's block | **69,27, Δ +0,00** |

## 3 · The three rounds that named the neck wrong

| round | what it said the neck was | what it measured | was it true? |
| --- | --- | --- | --- |
| 94 | **the bank** — eight paired tasks | 8 tasks, 3–5 split | about the sample, yes |
| 95 | **not the bank** — 11–11 on 140 | 140 tasks, `p = 1,0` | about the sample, yes |
| **96** | **the aggregation** | 5 strategies, **0 of 5 beat the router** | **about the mechanism — and it is fixable by code** |

Each was a true statement. Only the third is a **cause**, because it is the only one that names
something a round can change.

## 4 · T67 · the defect found by writing it down

The five strategies produce different answers, so they disagree with the router on **different
tasks**: the denominator runs from **20 to 27**. **The raw advantage is not comparable between them**,
and ordering by it would have flipped the reading as soon as the denominator moved.

That is round 78's lesson in its smallest form. The document publishes **both columns with the
warning attached**, instead of a table that reads as if the counts were comparable. It was found by
writing the comparison as a computation rather than as a sentence.

## 5 · The sum that does not pay a minor

| axis | weight | step in state | **step in points** | retired |
| --- | ---: | ---: | ---: | :---: |
| capacity | 0,06 | 0,045455 | **0,2727** | no |
| coverage | 0,04 | 0,0 | **0,0** | yes |
| coherence | 0,03 | 0,0 | **0,0** | yes |
| versatility | 0,02 | 0,2 | **0,4** | no |

$$\sum = 0,6727 \;<\; 2,00 = R38$$

**One minimum step in every axis does not pay a minor.** The capacity axis has a ceiling of **3,0000**
— enough on paper — but it requires winning **all 22** discordant tasks, and phase 2 won **none in
five attempts**.

## 6 · The capacity, with both deltas

| what | value |
| --- | ---: |
| capacity at close | **69,27** |
| previous release (`v4.3.13`) | **69,27** |
| **Δ against the release** | **+0,00** |
| base of R38 | **68,92** |
| **Δ against the base** | **+0,35** |
| objective | **70,92** |
| **missing** | **+1,65** |

**Both are published** (R103) because one alone flatters: `+0,35` against the base looks like
progress, and `+0,00` against the release says the truth — **this round did not move the product.**

## 7 · What this round does not claim

- **No axis moved**, and publishing one as if it had would be round 95's error one more time.
- **No global `artefacto` verdict** (R82). The theorem is not refuted: this round measures that the
  implementation **does not realise it**, which is a different statement with a different fix.
- **It does not claim the tissue cannot win.** It claims five named compositions lose to selection on
  this bank, with those figures.
