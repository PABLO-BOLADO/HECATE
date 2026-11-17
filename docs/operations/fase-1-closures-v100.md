# Phase 1 · closure record — the language of the repository, changed in batches

> Round 100. Verification: `python scripts/check-fase.py 1`.
> Instrument: `scripts/idioma-v100.py` (the round-98 counter, reused — not a second one).
> Declaration: `examples/lotes-v100.json`.

## 1 · The number this phase exists to move, and where it really stands

Round 99 closed with **942 documents and 754 357 words** above the language threshold. Round 100
measures the same thing with the same instrument and gets:

| figure | round 99 | round 100 at opening |
| --- | ---: | ---: |
| tracked `.md` measured | 1 013 | **1 032** |
| documents above the threshold | 942 | **943** |
| words above the threshold | 754 357 | **757 461** |
| price at 2 000 words/hour | 377,2 h | **378,7 h** |

The debt did not fall. It **grew by 3 104 words**, and the reason is honest: the audit of phase 2 is
itself Spanish prose. A round that audits while writing in the language it is auditing pays for the
audit in the currency it is trying to save, and that is worth knowing before the first batch opens.

## 2 · The seven batches, declared before translating

**943 documents and 757 461 words, zero unassigned.** Every document of every batch is read from the
sealed baseline; none is guessed from an envelope.

| batch | documents | words | risk |
| --- | ---: | ---: | --- |
| lote1 · the four the gate reads | 2 | 8 489 | **high** |
| lote2 · the 238 ADRs | 216 | 160 711 | — |
| lote3 · the operations records | 379 | 262 758 | — |
| lote4 · the six technical folders | 308 | 222 933 | — |
| lote5 · the catch-all | 37 | 94 756 | — |
| lote6 · code comments | 0 measured | 0 | — |
| lote7 · operator messages | 1 | 7 814 | **high** |
| **total** | **943** | **757 461** | |

The total reconciles with the seal **exactly**, which is the only thing that makes the debt a
measurable quantity instead of a slogan. An earlier declaration double-counted it at 1 656 285 words
because `docs/` in the catch-all swallowed three other batches; assignment is now exclusive and the
catch-all runs last.

## 3 · Two findings that came from declaring instead of assuming

**`README.md` and `STATUS.md` are not above the threshold.** Two of the four documents the gate reads
are already English. lote1 is `docs/targets.md` and `docs/roadmap.md`, 8 489 words — four documents
became two, and the envelope said four.

**The band this round promised is 7–12 % of the debt.** The opening declared **50 000–90 000 words**
of 754 357, which is 6,6 %–11,9 %. With the corrected denominator it is 6,6 %–11,9 % of 757 461. The
band was not chosen from the work; it was chosen from what a round can hold. Saying so is cheaper
than discovering it in round 101.

## 4 · The tickets

| ticket | state | artefact | what it left behind |
| --- | --- | --- | --- |
| **T1** | cerrado | scripts/check_metrics.py | the thirteen figures reproduced; **11 checks, 0 contradictions**, exit 0 |
| **T2** | cerrado | scripts/preflight.sh | the disagreement between prompt and tree, measured in **6 856 ms** |
| **T3** | cerrado | examples/predicciones-v100.json | seven predictions sealed, `f51cb4e3…`, verdict outside the seal |
| **T4** | cerrado | rounds/v100/ledger.json | the round-100 book: 3 phases, 88 tickets, round 99 untouched |
| **T5** | cerrado | examples/idioma-v100-censo.json | 1 032 documents, **943 above the threshold**, two denominators published |
| **T6** | cerrado | examples/idioma-v100-baseline.json | the baseline sealed, `sha256 89f23d79…`, **and demonstrably red** |
| **T7** | cerrado | examples/lotes-v100.json | seven batches, 943 documents, **757 461 words, zero unassigned** |
| **T8** | **falsado** | docs/operations/lote1-closures-v100.md | `README.md`: 3 898 words, ratio **0,000000**. There was nothing to translate |
| **T9** | **falsado** | docs/operations/lote1-closures-v100.md | `STATUS.md`: 5 075 words, ratio **0,000000**. The second of the two no-shows |
| **T10** | cerrado | docs/operations/lote1-closures-v100.md | `docs/targets.md` §2.3.bis translated, **0,004327 → 0,000000**; §1's five literal rows untouched |
| **T11** | cerrado | docs/operations/lote1-closures-v100.md | `docs/roadmap.md` translated, **0,027123 → 0,000000**, both gate rows kept and **demonstrated red** |
| **T12** | cerrado | examples/lotes-v100.json | lote1 closed: 2 of 2 crossed, census **942 → 940**, multiset identical (143 / 893) |

**Eighteen tickets remain open in this phase**, and they are all translation except T28–T30. They
are not closed here and the phase is not closed either: a batch that touches documents and leaves the
census where it was has reviewed, not translated (R189).

## 4.bis lote1, the first batch that paid

`docs/operations/lote1-closures-v100.md` carries the whole record. The four figures that matter:

| | |
| --- | ---: |
| declared before starting (R181) | 2 documents / 8 489 words |
| translated | 2 / 8 489 |
| crossed the threshold (R189) | **2 of 2** |
| census | **943 → 940** documents above the threshold, **757 461 → 747 978** words |

**The census falls by three and the batch owns two.** The third crossing is
`docs/operations/auditoria-v100.md`, translated in the commit before this one: 8 489 words of this
batch plus 994 of that audit make the 9 483 the census measures. Both figures live in
`examples/lotes-v100.json` under `lotes[lote1].censos`.

**A correction to §1 of this record.** Closing the batch found two figures that name the same thing
and do not come from the same place. `scripts/lote-v100.py --declara` fills `por_encima_antes` with
the size of the **sealed baseline** — 943 documents — and not with the count above the threshold,
which the census also publishes as 943. The two agree **by coincidence today**: the moment a document
joins the seal without being Spanish, the field starts measuring the seal and calling itself a count.
The declaration now says which of its figures is which, and the census is the authority for both.

And R178 had the mirror-image defect: it recomputes the documents to find new debt but printed the
census stored in `examples/idioma-v98.json`, which says **942** — a round-98 snapshot. The live
figure was 943 before this batch and 940 after, and the line the operator reads said 942 either way.
Both are printed now, labelled.

## 4.ter Four rules of this round that did not govern what they were written for

Closing the first batch exercised R181, R182, R183 and R178 with real data. Four of them failed, and
none of the four could have been found by reading the rule:

1. **R181, R182 and R183 read `examples/lotes-v99.json`** — the previous round's artefact. After
   `lote1` closed, R183 published *0 batch(es) closed* and went green: a green with nothing counted
   inside it, which is the exact defect this round exists to chase. The constant now points at
   `examples/lotes-v100.json`; the round-99 artefact stays and stops being read (R123).
2. **R181 then went red, and was right**: the round-100 artefact never published `total_declarado`.
   `scripts/lote-v100.py` now writes `total_declarado` (943) and `total_de_palabras` (757 461).
3. **`declara()` erased the evidence of a closure.** It rebuilt every row from the template and
   dropped `cifras` (the multiset R183 reads) and `censos`. Re-announcing a batch would have deleted
   the proof that it was ever closed. Both keys are carried over now.
4. **R178 published a stored census while measuring a live one.** It recomputes the documents to find
   new debt, but it printed the census saved in `examples/idioma-v98.json`: after translating, the
   live count was 940 and the line still said 942. Both are printed now, labelled — the round-98
   snapshot and the figure measured now.

## 5 · The seal, and the defect its first version had

The baseline is a **sealed list**, not a total. A document leaving the list is progress; a document
joining it is red even if the total went down. That is R178, and it is the only version of the rule
that a round cannot satisfy by writing faster.

Its first version sealed all 943 documents under the key `ruta`, and the instrument publishes the path
under `documento`. Every document was sealed as the empty string, the set collapsed to one element,
and `--verifica` reported «salieron 0, entraron 0» over a set of size one. **The seal recomputed
perfectly and the comparison compared nothing** — the same shape as R188's missing check and as the
flag that passed when misspelled. The key is now named once, a document without a path is a hard
error, and an empty seal is red by itself.

**Demonstrated red, end to end:** a Spanish document is written into the repository, registered in the
index, and the real verifier is run. It exits **1** and names the file. The document is then removed
and the tree is left clean.

## 6 · What this phase did not do

- It did not finish the translation: **938 documents and 747 978 words** are still above the
  threshold. lote1 paid **8 489 of 757 461 words, 1,1 % of the debt**, and saying so is the point.
- It did not touch `README.md` or `STATUS.md`, because they are not above the threshold: T8 and T9
  closed **falsado**, with their two measurements.
- It did not open lote2. **216 ADRs and 160 711 words** are the next batch, and they are the most
  cited documents in the repository.
