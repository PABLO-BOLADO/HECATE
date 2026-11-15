# The language census, and one batch translated — round 97

> **T49–T58 of prompt 97** · **R170** · the census is measured, the batch is compared, and the four
> remaining batches carry their price. **0 generations.**
>
> Artifact: `examples/traduccion-v97.json` · check: `python scripts/traduccion-v97.py`

## 1 · The census, measured and not estimated

| what | figure | command |
| --- | ---: | --- |
| `.md` versioned under `docs/` | **939** | `git ls-files docs` |
| with Spanish characters | **906** | the same listing + `[áéíóúüñ¿¡]` on the content |
| words in those documents | **954 217** | the same |
| hours at 2 000 words per hour | **477,1 h** | the same |

**The census is read from git, not from disk**: counting the working tree would count what is not
published, and the number published has to be the one a reader can reproduce.

> **Errata, added in phase 8 and not rewriting the row above.** The **939** was measured **before the
> last two documents of this phase existed**. `git ls-tree -r 2f10793 -- docs` — the commit that closes
> this phase — counts **941** `.md`. A count taken while the thing counted is still being written is the
> phase-5 form of the round-87 defect. The re-measurement at the close of the round is in
> [`fase-8-closures-v97.md`](fase-8-closures-v97.md) §8: **950 · 911 · 962 117 words · 481,1 h**.

## 2 · The batch: two ADRs, and why not four

Prompt 97 §T51 names *"the four ADRs of rounds 95–96 that are in Spanish (`0217`, `0218`, `0220`,
`0221`)"*. Measured on the tree:

| document | words | Spanish characters |
| --- | ---: | ---: |
| `0217-el-margen-en-estado.md` | 1 198 | **66** |
| `0218-la-etiqueta-era-la-que-mentia.md` | 1 465 | **113** |
| `0220-dos-condiciones.md` | 972 | **0** |
| `0221-el-cuello-era-la-agregacion.md` | 767 | **0** |

**`0220` and `0221` have Spanish filenames and English prose.** Translating them would mean
*renaming*, and prompt 97 §11 forbids renaming in the translation round. **The tree wins: the batch is
`0217` and `0218`, 2 663 words, 1,3 h.** Recorded in
[`desacuerdo-p97.md`](desacuerdo-p97.md) §D6.

## 3 · The numbers, compared and not declared

The rule is one sentence long: **a translation does not change a single figure.**

| document | numbers before | numbers after | multiset |
| --- | ---: | ---: | :---: |
| `0217` | **178** | **178** | **identical** |
| `0218` | **151** | **151** | **identical** |

Checked document by document with `scripts/cuenta-numeros-v96.py --compara <original> <translated>`,
and the original is read **from git**, so the comparison can be repeated a year from now without
depending on anyone having kept a copy.

**Two things the translation had to keep character for character, and both are easy to lose:**

1. **The LaTeX expressions.** `0{,}016393` is not `0.016393` to the extractor: the brace makes it two
   numbers, `0` and `016393`. Rewriting the formula in English decimal notation changes the multiset
   by **eight** numbers, and the first draft of this batch did exactly that. It was caught by the
   comparison, not by reading.
2. **The code blocks.** `grep -n "0,0656" docs/adr/0206-…` is a command that has to run, not prose to
   translate. It stays byte for byte, comma included.

## 4 · What is not translated, and why

| what | why |
| --- | --- |
| `examples/instruccion-sistema.txt` | it is the generation contract, with published `sha256 ee21afed…`. Translating it changes the system (R14, R149, R152) |
| keys of the JSON under `examples/**` | `compute-capacity.py` and the verifiers read them; translating breaks every reader at once |
| the literals the gate greps | `prohibid`, `hecate_fast`, `veredicto:`, `**CAPACIDAD:`, `medido: false`, `entra_en_la_formula`, `superado_por`. Translating them does not turn a check red: it leaves it **blind**, which is worse |
| the filenames of `docs/**` | renaming is forbidden in this round: the names are links in dozens of documents |

## 5 · The checks that look for Spanish, and the red that proves they work

`check-rules.py --solo-idioma-ingles` (step **148**) reads the artifact and **opens the files** the
artifact claims are translated. Two signals, and both are needed:

- **accents**, which catch ordinary prose;
- **twenty-four two-word turns** (`de la`, `en el`, `lo que`, …), which catch the prose written
  **without accents** — that is the one the harness found passing green in round 96.

**The red that matters:** put a sentence in Spanish without accents into a document the artifact
declares translated, and step 148 must go down. That is demonstrated in
[`rojo-reglas-v97.py`](../../scripts/rojo-reglas-v97.py).

## 6 · The batches that remain, with their price

The five batches the round-96 artifact declared still exist; this round closes **one** of them (the
one that was reachable: two documents, not a folder). The rest keep `propuesta_con_ADR` with the five
fields of R51 and their literal command.

**A batch opened "half way" is worse than a batch not opened**: the census does not really drop, and
the next round inherits a document that is half in each language. That is why the surviving batches
are declared **whole**, with their hours, and not sampled.
