# Phase 4 · The language is measured by what is written (T39–T46) · round 98

> **Phase close.** This document is written **in English** on purpose: R170 says the repository is
> published in English, and R178 says a new Spanish document is new translation debt. An act that
> declares the debt cannot be another entry in it.

## The headline

**A check that only looked at accents could not see the language; one that counted every occurrence
could not tell prose from a quotation.** The second defect was found by the rule's own ADR: the
document that lists the eighteen Spanish sequences went red as Spanish. Both are fixed, the census
is measured on prose, and the debt is **375,8 h**.

## T39 · The census, measured

`992` versioned `.md` documents. Three instruments, deliberately different:

| instrument | what it counts | result of 992 |
| --- | --- | ---: |
| R170 (accents) | `[áéíóúüñ¿¡]` | **942** |
| **R178 (vocabulary)** | Spanish function-word sequences over words, **prose only** | **942** |
| R178 says English | ratio `0,0000` | **50** |
| R178 says nothing at all | not a single accent | **58** |

The 58 documents with no accents are the ones R170 cannot see by construction, and the highest of
them sit at ratio **0,019–0,028**: plain Spanish written without accents.

## T40 · The calibration, and the gap that does not exist

$$\text{ratio} = \frac{\text{Spanish function-word sequences}}{\text{words}}$$

Eighteen sequences (`de la`, `de los`, `de las`, `que se`, `para que`, `en el`, `en la`, `con la`,
`con el`, `por el`, `por la`, `no se`, `se ha`, `del que`, `lo que`, `a la`, `al que`, `es que`).

| cluster | ratio | documents |
| --- | --- | ---: |
| English (the repo's own corpus) | **0,0000 exact** | 50 |
| Spanish | **0,0006 → 0,0579** | 942 |

**There is no clean gap.** The threshold is fixed at **0,0005** — above every English document and
below the most compressed Spanish one — and it is declared **narrow** (R126). Its resolution is
**one sequence in 2 000 words**.

## The defect the rule found in itself, which is the finding of the phase

The first run of the new check went **red on the two documents that describe it**:
`docs/adr/0233-the-language-is-what-is-written.md` and this act, both written in English.

The reason is exact: to say which sequences are counted, **the ADR has to quote them**. Eighteen
quoted sequences in running English prose push the ratio to about 0,015, thirty times over the
threshold. The instrument was counting **quotations as speech**.

**It is the same shape as everything else this round has found**: an instrument that measures
something adjacent to what it claims to measure. The fix is not to whitelist the two documents — that
would be paying the debt with the rule that measures it. The fix is to **measure prose**: fenced
blocks and `inline code` are stripped before counting, exactly as R170 already does with
`_prosa_sin_codigo`.

The correction moves the census, and it is published as a correction:

| quantity | counting everything | **counting prose** |
| --- | ---: | ---: |
| documents measured | 990 | **992** |
| English (ratio 0) | 37 | **50** |
| above the threshold | 952 | **942** |
| with no accents | 48 | **58** |
| debt (hours) | 442,2 | **375,8** |

The ten documents that leave the debt are the ones whose Spanish lived inside code blocks or
backticks: quoted, not written. **They were never debt.**

## Why the gate does not go red with 942 documents

Reading R178 literally — *a document above the threshold is red* — leaves `verify.sh` permanently
red. That is not a defect in the rule: **the translation debt exists and is measured**. The way out
does not weaken anything:

1. The **full census** is published, with each document's ratio and accent count.
2. The **baseline is sealed**: the documents already above, with their ratio, and a `sha256` that
   **recomputes** from the published JSON (R72).
3. **A new document above the threshold is red**, and the baseline **cannot grow** (R178.4). The
   gate **recomputes** the census with `git ls-files`; it does not trust the file.
4. A baseline document that **worsens** is reported, not blocked: the resolution cannot tell a new
   paragraph from a rewrite.
5. The **debt is published with its price**, not hidden.

## T41 · The mandatory red

A Spanish text **with no accents at all** has to fail. The self-test is built in memory, measured
with the same detector, and scores **0,072993 → red**. If it ever turns green, the generator
**aborts** rather than publishing a census from an instrument that does not measure.

## T42 · R178 in the gate, with its reds

`--solo-idioma-vocabulario` is **step 156**. **Seven reds demonstrated** in
`scripts/rojo-reglas-v98.py`, each restored byte for byte:

| injected defect | caught |
| --- | --- |
| the accent-free self-test reports green | yes |
| the self-test carries accents and stops proving the case | yes |
| the baseline has no seal | yes |
| the baseline is edited by hand | yes |
| the baseline is allowed to grow | yes |
| **a Spanish document outside the baseline** | yes |
| the "what is not translated" inventory is emptied | yes |

The sixth is the rule's whole point, and it was exercised **for real** the moment the new ADR was
staged: a document above the threshold that the baseline does not declare turns the gate red.

## T43 · The batch, chosen by the census and not by the prompt

**The prompt is wrong about which ADRs are in Spanish.** It names `0217`, `0218`, `0220` and `0221`;
the census says **all four were already translated in round 97** (ratio 0,0000). Choosing by the
prompt would have "translated" four English documents and reported a batch that never happened.

The batch is `docs/adr/0141-creativity-bank.md`: **353 words**, the shortest ADR still in Spanish.

## T44 · The number multiset, identical

`26` distinct numbers in `41` occurrences, **before and after**, compared with
`scripts/cuenta-numeros-v96.py` against the `git show HEAD:` original. **Translating moves no figure**
(R170.3), and the run is recorded rather than asserted.

## T45 · The checks that grep Spanish literals

Untouched and green. The R170 inventory still names `examples/instruccion-sistema.txt` with its
`sha256`. **The count of checks does not go down** — it goes from 155 to **156**.

## T46 · ADR 0233

`docs/adr/0233-the-language-is-what-is-written.md`, with the calibration, the self-triggering defect
and the cost of the remaining batches.

## The ten tickets

| # | ticket | state | artifact | evidence |
| ---: | --- | --- | --- | --- |
| **T39** | cerrado | `docs/operations/fase-4-closures-v98.md` | the census after the last commit | 992 documents, 942 above, 58 with no accents |
| **T40** | cerrado | `examples/idioma-v98.json` | the vocabulary check and its threshold | threshold 0,0005, resolution one sequence in 2 000 words |
| **T41** | cerrado | `examples/idioma-v98.json` | the mandatory red | self-test at 0,072993 → red |
| **T42** | cerrado | `scripts/check-rules.py` | R178 in the gate | step 156, seven reds in `scripts/rojo-reglas-v98.py` |
| **T43** | cerrado | `examples/traduccion-v98.json` | one batch translated | `0141`, 353 words, chosen by the census |
| **T44** | cerrado | `examples/traduccion-v98.json` | the number multiset | 26 numbers, 41 occurrences, identical |
| **T45** | cerrado | `docs/verify.md` | the checks that grep literals | unchanged, green; 155 → 156 steps |
| **T46** | cerrado | `docs/adr/0233-the-language-is-what-is-written.md` | ADR 0233 | with its row in the index |

## What this phase does not claim

- **It does not translate 942 documents.** That is **375,8 h** at 2 000 words/hour, published as a
  number and not as an excuse.
- **It does not retire R170.** It adds to it (R178.5).
- **It does not claim the instrument detects all Spanish.** It detects running prose. A telegraphic
  register escapes it, and `fase-2-closures-v98.md` — Spanish, 0,26 accents per 100 words, one
  sequence in 1 546 words — is the proof inside this very round.
