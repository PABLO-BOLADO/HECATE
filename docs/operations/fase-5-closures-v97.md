# Phase 5 · The translation: one batch, whole — closing record

> **Round 97 · PROMPT 97.** T49–T58. Rules R123, R124, R149, R170, R51.
> **Zero generations**: this phase translates and compares, it does not generate.
>
> Verification: `python scripts/check-fase.py 5`

## 1 · What the phase asked, in one line

Translate **one batch completely** rather than five badly, prove the translation **does not change a
single figure**, and leave the remaining batches declared with their price instead of sampled.

## 2 · The tickets

| ticket | estado | artefacto | what | figure |
| --- | --- | --- | --- | --- |
| **T49** | cerrado | `examples/traduccion-v97.json` | the census, updated | **906 of 939** · **954 217** words |
| **T50** | cerrado | `examples/traduccion-v97.json` | the real cost of what remains | **440,3 h** across 6 batches |
| **T51** | cerrado | `docs/operations/traduccion-v97.md` | the batch, chosen by value | **2 documents**, not 4 (§3) |
| **T52** | cerrado | `scripts/cuenta-numeros-v96.py` | the number extractor, before translating | **178** and **151** numbers |
| **T53** | cerrado | `docs/adr/0217-el-margen-en-estado.md` | translated, document by document | **178 → 178**, multiset identical |
| **T54** | cerrado | `docs/adr/0218-la-etiqueta-era-la-que-mentia.md` | translated, document by document | **151 → 151**, multiset identical |
| **T55** | cerrado | `examples/traduccion-v97.json` | the total, compared | **329 → 329** |
| **T56** | cerrado | `scripts/rojo-reglas-v97.py` | the checks that grep Spanish, proven red | **6 new reds** |
| **T57** | cerrado | `scripts/check-rules.py` | the check count, before and after | **53 → 53 flags**, none removed |
| **T58** | cerrado | `docs/operations/traduccion-v97.md` | ADR of the measured translation | 1 batch closed, 6 declared |

## 3 · T51 · the batch is two ADRs, and the tree says so

Prompt 97 §T51 names *"the four ADRs of rounds 95–96 that are in Spanish (`0217`, `0218`, `0220`,
`0221`)"*. Measured:

| document | words | Spanish characters |
| --- | ---: | ---: |
| `0217-el-margen-en-estado.md` | 1 198 | **66** |
| `0218-la-etiqueta-era-la-que-mentia.md` | 1 465 | **113** |
| `0220-dos-condiciones.md` | 972 | **0** |
| `0221-el-cuello-era-la-agregacion.md` | 767 | **0** |

**`0220` and `0221` are already in English.** What is Spanish is their **filename**, and translating a
filename is renaming — forbidden by prompt 97 §11 in the translation round. **The tree wins: the batch
is `0217` and `0218`, 2 663 words, 1,3 h.** Recorded in [`desacuerdo-p97.md`](desacuerdo-p97.md) §D6.

## 4 · T52–T55 · the numbers, compared and not declared

The rule is one sentence: **a translation does not change a single figure.**

| document | before | after | multiset |
| --- | ---: | ---: | :---: |
| `0217` | **178** | **178** | **identical** |
| `0218` | **151** | **151** | **identical** |
| **total** | **329** | **329** | **identical** |

The original is read **from git** (`git show <commit>:<path>`), so the comparison can be repeated a
year from now without depending on anyone having kept a copy.

### Two things that had to survive character for character

**1 · The LaTeX expressions.** `0{,}016393` is **two** numbers to the extractor: `0` and `016393`.
Rewriting the formula in English decimal notation — `0.016393`, which looks like the obvious
translation — changes the multiset by **eight** numbers. The **first draft of this batch did exactly
that**, and the comparison caught it: 178 → 159. It was not caught by reading.

**2 · The code blocks.** `grep -n "0,0656" docs/adr/0206-…` is a command that has to **run**. It stays
byte for byte, comma included.

## 5 · T56 · the reds, and one of them found itself

`check-rules.py --solo-idioma-ingles` (step **148**) now reads the **current round's** artifact
(`examples/traduccion-v97.json`) instead of `-v96` hardcoded — the same defect R171 had and the same
fix: an artifact published and read by nobody is the pattern of ADR 0149.

**Six new reds**, demonstrated and restored:

| red | what it breaks |
| --- | --- |
| a batch that loses a figure | `numeros_despues = numeros_antes - 1` |
| a batch with matching totals and a different multiset | `multiconjunto_identico: false` |
| a census with no command | `censo.comando = ""` |
| the inventory without the generation contract | removes `instruccion-sistema.txt` |
| **Spanish prose with accents** in a translated document | appends a Spanish sentence |
| **Spanish prose without accents** in a translated document | appends `La traduccion no se ha terminado…` |

**The fifth red did not fire on the first try, and the reason is the whole point of the round.** The
sentence I chose as the "with accents" probe was *«El mar es el ojo del mundo»* — which has **no
accents**. The check was right and the test was wrong: a red written carelessly passes green and takes
the rule's credibility with it. Rewritten as *«La traducción está mal escrita aquí»* it fires.

**That is why the last two reds are different from the other four.** The other four break a JSON; these
two break **the document**. A rule that only looks at the artifact believes what the artifact says
about itself, and R170 exists precisely because believing that is how round 96 published 895 Spanish
documents under an English repository.

## 6 · T57 · the count did not go down

**53 rule flags before, 53 after.** The phase adds reds and moves the reading of an artifact; it does
not delete a check. A translation round that removes checks is a round that makes the gate **blind**,
which the review of round 96 called *worse than red*.

## 7 · The census went up, and it is published

| | round 96 | round 97 |
| --- | ---: | ---: |
| versioned `.md` | 923 | **939** |
| with Spanish characters | 900 | **906** |
| words | 943 226 | **954 217** |
| hours at 2 000 words/h | 471,6 | **477,1** |

**The census went UP.** The batch removed 2 documents and the round wrote **18 new ones**, all of them
in Spanish. Publishing only the batch would have been the round-80 error —*the denominator chosen after
seeing the numerator*— with a census instead of a quotient.

**What this says about the project, with its figure:** translating by hand at 2 000 words per hour
costs **477,1 h** today and the round produces new Spanish faster than a batch removes it. **That is
not a translation problem, it is a production problem**, and it is why the remaining six batches keep
`propuesta_con_ADR` with their price instead of another symbolic batch.

## 8 · What the phase leaves

**One batch closed whole** (2 documents, 329 numbers, identical multiset), **six declared with their
price**, and **the census published going up** rather than only down.

The figure that matters for round 98: **440,3 h of pending translation**, and a project that adds
Spanish faster than it removes it. The honest consequence is not "translate faster" — it is written in
`docs/operations/traduccion-v97.md` §6: either new documents are born in English, or the census will
keep climbing no matter how many batches close.

---

*Round 97 · phase 5 · 10 tickets · R170 at step 148 · 0 generations.*
