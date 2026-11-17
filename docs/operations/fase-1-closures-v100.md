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

**Twenty-three tickets remain open in this phase**, and they are all translation except T28–T30. They
are not closed here and the phase is not closed either: a batch that touches documents and leaves the
census where it was has reviewed, not translated (R189).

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

- It did not translate a single document. The seven batches are declared and the instrument is sealed;
  the words are still Spanish.
- It did not touch `README.md` or `STATUS.md`, because they are not above the threshold.
- It did not open lote1, because translating `docs/targets.md` and `docs/roadmap.md` requires changing
  the literal patterns in `check_metrics.py` and `sync_metrics.py` **in the same commit** (R182), and a
  half-translated gate document is worse than an untranslated one.
