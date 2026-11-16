# ADR 0233 · The language is what is written, not how it is accented

- **Status:** Accepted
- **Date:** 2026-11-16
- **Round:** 98 (phase 4, T39–T46)
- **Rules:** R72, R126, R170, R178
- **Supersedes:** R170 **as the only language check**. R170 is not retired: it is complemented
  (R178.5), because counting accents answers a different question.

## 1 · The defect

R170 counts `[áéíóúüñ¿¡]`. A document written **in Spanish without a single accent** passes in green.
The round-97 handover admits it in its own words: *«R170's red found its own check only looked at
accents»*.

The census had grown from **900 to 911** documents and **+10 991 words** in one round **without the
gate noticing anything**, because the gate was counting diacritics.

This is the same shape as the rule that started the round (R176): an instrument that measures
something adjacent to what it claims to measure. The measurement was never wrong — the reading was.

## 2 · What is measured now

$$\text{ratio} = \frac{\text{Spanish function-word sequences}}{\text{words}}$$

Eighteen sequences that do not appear in English: `de la`, `de los`, `de las`, `que se`, `para que`,
`en el`, `en la`, `con la`, `con el`, `por el`, `por la`, `no se`, `se ha`, `del que`, `lo que`,
`a la`, `al que`, `es que`.

The two instruments disagree, and the disagreement is the finding:

| instrument | counts | result of 992 |
| --- | --- | ---: |
| R170 · accents | `[áéíóúüñ¿¡]` | **942** |
| **R178 · vocabulary** | function-word sequences, prose only | **942** |
| R178 · English | ratio `0,0000` | **50** |
| R178 · no accents at all | the case R170 cannot see | **58** |

**Fifty-eight documents have not a single accent**, and the highest of them sit at ratio
**0,019–0,028**: plain Spanish written without accents, which R170 could not see by construction.

## 3 · The calibration, and the gap that does not exist

| cluster | ratio | documents |
| --- | --- | ---: |
| the repository's own English | **0,0000 exact** | 50 |
| Spanish | **0,0006 → 0,0579** | 942 |

**There is no clean gap between the clusters.** The most compressed Spanish document in the
repository is almost indistinguishable from English by this instrument. The threshold is therefore
fixed at **0,0005** — above every English document and below the most compressed Spanish one — and
declared **narrow**, with its **resolution: one sequence in 2 000 words** (R126). Nothing is claimed
below that.

**And the most uncomfortable datum belongs to this same round.** `docs/operations/fase-2-closures-v98.md`
was written in Spanish, has **0,26 accents per 100 words** and **one single sequence in 1 546 words**.
Both instruments classify it as English. It is a telegraphic, technical register that escapes any
function-word counter. **Publishing that is part of the result**: an instrument that only sees running
prose will miss the register the round itself writes in.

## 4 · The defect the rule found in itself

**The first run went red on the two documents that describe it**: this ADR and the phase-4 act, both
written in English. To say which sequences are counted, this ADR has to **quote** them; eighteen
quoted sequences in running English prose push the ratio to about **0,015**, thirty times over the
threshold. The instrument was counting **quotations as speech**.

That is the same shape as every defect the round has found: an instrument measuring something
adjacent to what it claims to measure. **The fix is not to whitelist the two documents** — that
would pay the debt with the rule that measures it. The fix is to measure **prose**: fenced blocks and
`inline code` are stripped before counting, exactly as R170 already does with `_prosa_sin_codigo`.

The correction moves the census, and it is published as a correction rather than applied silently:

| quantity | counting everything | **counting prose** |
| --- | ---: | ---: |
| documents measured | 990 | **992** |
| English (ratio 0) | 37 | **50** |
| above the threshold | 952 | **942** |
| with no accents | 48 | **58** |
| debt (hours) | 442,2 | **375,8** |

The ten documents that leave the debt are the ones whose Spanish lived inside code blocks: quoted,
not written. **They were never debt**, and counting them was the instrument's error, not theirs.

## 5 · Why the gate does not go red with 942 documents

Read literally, R178 would leave `verify.sh` permanently red on 952 documents. That is **not** a
reason to weaken the rule, and it is not what happens. The translation debt **exists** and is now
measured at **442,2 h** (929 200 words at 2 000 words/hour).

The design keeps all four of R178's conditions and adds none of the escape hatches:

1. **The full census is published** — every document with its ratio and its accents.
2. **The baseline is sealed** with a `sha256` that **recomputes** from the published JSON (R72), so a
   hand edit is visible.
3. **The baseline cannot grow.** A document above the threshold that the baseline does not declare is
   **red** (R178.4). The gate **recomputes** the census with `git ls-files`; it does not trust the
   file.
4. **A worsening baseline document is reported, not blocked.** The instrument's resolution cannot
   tell a new paragraph from a rewrite, and a rule that fires on noise gets switched off.
5. **The debt is published with its price**, never hidden.

**The mandatory red (R178.3)** is a Spanish text with no accents at all, measured with the same
detector: **0,072993 → red**. If it ever turns green, the generator **aborts** instead of publishing a
census from a broken instrument. Seven further reds are demonstrated in `scripts/rojo-reglas-v98.py`,
including the one that matters: **a Spanish document outside the baseline**.

## 6 · The batch, and a prompt that was wrong

The prompt named `0217`, `0218`, `0220` and `0221` as Spanish ADRs to translate. **The census says all
four were already translated in round 97** (ratio 0,0000). Translating them would have produced a
batch report for four English documents.

**The batch was chosen by the census**: `docs/adr/0141-creativity-bank.md`, 353 words, the shortest ADR
still in Spanish. The number multiset is identical before and after — **26 distinct numbers in 41
occurrences** — compared against the `git show HEAD:` original, so translating moved no figure
(R170.3).

The lesson is the round's lesson in miniature: **when the prompt and the tree disagree, the tree
wins**, and the disagreement is documented rather than smoothed over.

## 7 · What this ADR does not say

- **It does not say the repository is in English.** 942 documents are not, and **375,8 h** of debt is
  published.
- **It does not say the instrument detects all Spanish.** It detects running prose, and the round's
  own act proves one register escapes it.
- **It does not retire R170.** Accents remain a signal; they stop being the only one.

**Step 156 of the gate.** The four numbers travel together: **156 / 151 / 149 / 144**.
