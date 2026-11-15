# The disagreement between prompt 98 and the tree

> Header of prompt 98, verbatim: *"No asumas nada de lo que sigue. Cada cifra lleva su fuente y su
> comando de comprobación. Si una cifra de este prompt no cuadra con el árbol, **gana el árbol**: se
> para y se documenta el desacuerdo en `docs/operations/desacuerdo-p98.md` antes de tocar una sola
> línea."*
>
> **This document is written before a single line of code is touched.** Date: **2026-11-15**.
> Base: `v4.3.15`, `HEAD == origin/main` = **`2a3e7ef`**, clean tree (0 files), capacity **69,27**,
> `verify_steps` **152**, `adr_count` **218**, `docs_count` **950**.
>
> **Language:** in English (R170). The quoted prompt lines stay Spanish inside code blocks, where the
> R170 check does not look.

## 0 · Summary

**Eight disagreements: two of count, two of arithmetic, three of command, one of concept — and one
defect of the previous round that the prompt inherits without seeing it.**

**The three facts of §0 are confirmed**, two of them exactly and one of them **for the wrong reason**:
H1 and H2 reproduce to the fourth decimal when the numbers are **derived** from the artifacts instead
of quoted; H3's mechanism is real but its stated cause is **not** the one the tree shows.

| # | what | the prompt says | the tree says | class |
| ---: | --- | --- | --- | --- |
| **D1** | estimated hours | **52 h** (§7 header) | **61 h** — the sum of the ten phase headers | arithmetic |
| **D2** | the ledger generator | `estado-ronda.py --iniciar 98 --fases 10 --tickets 84` | the script is **read-only**: only `--ronda` and `--json` | command |
| **D3** | the last phase index | `check-fase.py 10` (T76) | there are **10 phases**: 0–9, so `check-fase.py 9` | command |
| **D4** | H3's cause | *"the check only looks at accents"* | it has **two signals already** (accents **and** 24 turns); what it lacks is **scope** | concept |
| **D5** | "71 of 140 no cell resolves" | **70 + 71** in the same table | the union resolves **70**; **71** is *"neither tissue nor router"* — they overlap in **one** task (`r05`) | arithmetic |
| **D6** | `versatilidad` | *"0 de 5 in seven rounds"* (§3.3) | **1 of 2 required** — the artifact already publishes `1/2`, resolution **0,5** | count |
| **D7** | the census that rose | *"12 documents raised it"* | **correct**: 27 added, **12** with Spanish. The error was **round 97's**, which published +5 | count |
| **D8** | the release tag | *"the tag, after the gate is green … on the commit"* | `v4.3.15` points at **`f22eac7`** (phase 7), not at the round's last commit **`2a3e7ef`** (phase 8) | command |

**None of the eight changes the product question of the round.** D5 changes a denominator nobody
divides by (the pool's ceiling is 22, not 71); D6 changes nothing because both readings give
`ganadas = []`; D1, D2, D3 and D8 are commands and figures that name something that does not exist or
is one early; and D4 makes the round's own rule **more** necessary, not less, because a check whose
scope is "the documents the artifact declares" cannot see the 948 it does not declare.

## 1 · H1, confirmed by derivation and not by quotation

The prompt prints the three numbers. They are reproduced here **computing them** from
`examples/preservacion-v97.json` and the bank of 140 tasks:

```text
ablación del banco entero : 5 521,6 tok   (39,44 × 140)
  de los cuales, las 22   :     298 tok
  de los cuales, las 118  :   5 223,6 tok  (44,27 cada una)
uniforme    = 39,44 × 4,9262        = 194,29 tok  →  Δtok = −0,9094
condicional = (5 223,6 + 1 468)/140 =  47,797 tok  →  Δtok = −0,1995
diferencia                          =             +0,7099
```

**The two deltas are the round's whole argument, and they move the figure as promised**:

| `g` | Δ eje | neto con 194,30 | capacity | neto con 47,797 | capacity |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 17 | +1,6364 | +0,7270 | 69,9970 | **+1,4369** | **70,7069** |
| 18 | +1,9091 | +0,9997 | 70,2697 | **+1,7096** | **70,9796** |

**17 does not cross with either cost; 18 crosses only with the conditional one.** H2 is confirmed,
including its warning: the margin is **0,0596 points**.

## 2 · H3, confirmed in effect and wrong in its cause

The prompt says the R170 check *"only looks at accents"*, quoting the handover of round 97. **The tree
says otherwise**, and it says it in the code:

```python
# scripts/check-rules.py, _problemas_de_la_prosa()
# Dos señales, y hacen falta las dos. Las tildes cazan la prosa normal. Los giros cazan la
# que se escribe sin tildes, que es la que el arnés encontró pasando verde.
```

`FRASES_DE_ESPANOL` holds **24 two-word turns** (`de la`, `en el`, `lo que`, …) and `_idioma_ingles()`
runs both signals since round 97. **The gap is not the signal, it is the scope**: the check opens only
the documents the artifact **declares translated** — **2** of them today. The other **948** are never
read.

**So the prompt's remedy is the right one and its diagnosis is not**, and the difference matters:

| what the prompt says | what the tree shows |
| --- | --- |
| the check "only looks at accents" | it looks at accents **and** turns |
| a Spanish document without accents passes | it passes **only if it is not declared translated**, which is 948 of 950 |
| R177 must add vocabulary | R177 must add **vocabulary and scope** — and the scope is the half that is missing |

**This does not weaken R177. It makes it bigger than the prompt asked**: a check that adds turns but
keeps opening two files leaves the same 948 blind. Recorded as D4.

## 3 · D5 · seventy and seventy-one are not a partition

§3.6 puts both numbers in the same table:

| qué | valor |
| --- | ---: |
| aciertos del pool | **70 de 140** |
| nadie resuelve | **71** |

**70 + 71 = 141 over 140 tasks.** Measured by executing the bank through
`scripts/preservacion-v97.py`'s own functions:

```text
union de las consultadas resuelve  : 70
tejido (seleccion) resuelve        : 58
router resuelve                    : 58
tejido O router resuelven          : 69
  -> 'nadie' medido como (tejido O router) : 71
  -> 'nadie' medido como (union del pool)  : 70
solo una celda no elegida          : ['r05']
```

**The one task that reconciles them is `r05`**: a cell that is **not** chosen by either the tissue or
the router resolves it, so it counts as a pool hit and **not** as a tissue-or-router hit. The two
figures are:

- **70** = tasks **some consulted cell** resolves;
- **71** = tasks that **neither the tissue nor the router** resolves.

They do not partition the bank: **69 + 71 = 140** is the partition, and 70 counts `r05` twice against
71. **This is R161 — one concept, one figure — on two concepts sharing a number.**

**What it changes and what it does not.** Nothing the round divides by: the axis's ceiling is the
**22** discordant tasks, and the pool's ceiling is `22/140`, both of which are confirmed. What it
changes is a sentence: *"71 tasks no cell resolves"* is **false by one**, and the handover of round 97
repeats it. Published here, and the phrase is corrected in round 98's documents.

## 4 · D1 and D6 · the two counts

**D1 · hours.** §7 announces **52 h** "with the factor applied". The ten phase headers sum:

```text
5 + 6 + 8 + 10 + 6 + 5 + 6 + 5 + 6 + 4 = 61
```

**Neither 52 nor 61 comes from the measured factor**: 84 tickets × 0,21 = **17,6 h**. The 52 is not
the sum of anything, and the 61 is. **The tree wins: 61**, published beside the measured hours at the
close, exactly as round 97 did with its own 42-versus-59.

**D6 · `versatilidad`.** §3.3 says *"0 de 5 in seven rounds"* and §3.4 says *"1 of 2 required"*. The
artifact of round 97 (`examples/resolucion-ejes-v97.json`) publishes **1/2** with resolution **0,5**,
and ADR 0227 records why: the formula is `ganadas / 2 exigidas`, and the `1/5` was a misreading. **The
tree wins: 1 of 2.** The level is `0,0000` either way, so no figure moves — but the *step* is worth
**1,0000** and not 0,4000, and that is the number the round's sum uses.

## 5 · D2, D3 and D8 · the three commands

**D2 · the ledger generator.** T3 asks for
`estado-ronda.py --iniciar 98 --fases 10 --tickets 84`. The script's own docstring:

> *"No escribe. No cierra fases. No decide. Es de solo lectura"*

and its only arguments are `--json` and `--ronda`. **This is the fifth round in a row** (94, 95, 96,
97, 98) that the prompt asks a read-only script to write. The tree already carries the generic
generator round 96 left behind, `scripts/inicia-ledger.py`, and it takes the plan as data. Used.

**D3 · the last phase index.** T76 asks for `check-fase.py 10`. The round declares **10 phases** and
they are numbered **0 to 9**, so the last one is `check-fase.py 9`. Round 97 had the same defect with
`check-fase.py 10` over nine phases, and the phase-8 acta of round 97 records it.

**D8 · the release tag points one commit early.** Round 97's tag `v4.3.15` points at **`f22eac7`**,
the closing commit of **phase 7**. The round's last commit is **`2a3e7ef`**, the closing of phase 8,
and it carries the three documents the round's own handover cites: `reglas-que-gobiernan-v97.md`,
`traspaso-p97.md` and `round-closure-v97.json`.

| round | tag | points at | is that the round's last commit? |
| ---: | --- | --- | :---: |
| 96 | `v4.3.14` | `e243854` — *"libro(v96-f8)"* | **yes** |
| 97 | `v4.3.15` | `f22eac7` — *"fase 7 (arreglo)"* | **no**, one early |

**The tag is not moved.** `tag-guard.sh` exists precisely so a published tag cannot be re-pointed, and
moving it would need a force-push that the guard is built to refuse. **It is published as an errata**
and round 98 tags at the commit that closes phase 9 — the last one — so the series does not repeat it.

## 6 · What is confirmed without a caveat

| claim of the prompt | figure | command |
| --- | ---: | --- |
| capacity at `v4.3.15` | **69,27** | `compute-capacity.py --json` |
| `delta_sistema` against `v4.1.0` | **−2,38** | `check-capacity-delta.py --json` |
| gate steps and the four numbers | **152 / 147 / 145 / 140** | `examples/metrics.json` |
| documents and ADRs | **950 · 218** | idem |
| the last rule and the free ADR | **R174** · **0229** | `grep -oE 'R1[0-9][0-9]'` · `ls docs/adr/02*.md` |
| the ticket split | **8+8+12+10+8+8+8+8+8+6 = 84** | §7, added |
| the generation budget | **140 + 60 + 40 = 240**, ceiling 500 | §7.10 |
| the four numbers after four steps | **156 / 151 / 149 / 144** | 152+4 · 147+4 · 145+4 · 140+4 |
| the rules after R175–R178 | **174 → 178** | §4 |
| the pool | **7 cells · 3 distinct models consulted · 2 families** | `examples/pool-v97.json` |
| the ceiling of the software | **71,5603**, 1,0430 below the hardware | `examples/dos-condiciones-v97.json` |
| the census | **950 · 911 · 962 167 words · 481,1 h** | `examples/traduccion-v97.json` |

**The ticket split is exact this round** — 84 is the sum of the ten headers, unlike round 97 where 86
was declared over nine written phases. **The generation budget is exact too**: 140 + 60 + 40 = 240.

## 7 · The erratum round 97 owes, which the prompt inherits

Round 97's phase-8 acta published, in its §8:

> *"the round adds **9** documents, so the net is **+5 documents and +7 891 words**"*

Measured with `git diff --diff-filter=A e243854..2a3e7ef -- docs`:

| figure | round 97 said | the tree says |
| --- | ---: | ---: |
| `.md` added by the round | 9 | **27** |
| of those, with Spanish | — | **12** |
| `.md` in `docs/` at the base | 923 | **923** |
| `.md` in `docs/` at the close | 950 | **950** |
| net | **+5** | **+27** |

**950 − 923 = 27**, and the phase-5 census of the same round had already reported **939** and **941**
for intermediate commits. The `+5` is not a rounding: it is a figure **typed into a closing document**
instead of derived, which is the same defect that same acta was publishing two sections earlier.

**And the prompt's own figure survives it**: of the 27 added, **12** carry Spanish, which is exactly
what §3.7 says.

## 8 · What this document does not do

- **It does not stop the round.** Seven of the eight disagreements are a command, a count or a
  concept; the eighth is an erratum of the previous round. None of them changes what the round
  measures.
- **It does not touch the statement of §0.** H1 and H2 are the round's two hypotheses and both are
  confirmed **by deriving them**, not by quoting them.
- **It does not move R38, condition A, or the criteria of the routes.**
- **It does not re-point the published tag.** D8 is published as an erratum and corrected forwards.

---

*Disagreements · round 98 · 8 found, 0 blocking · base `v4.3.15` (`2a3e7ef`) · capacity 69,27.*
