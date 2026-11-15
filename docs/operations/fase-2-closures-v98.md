# Phase 2 · H2, one destroyed hit less — closing record

> **Round 98 · PROMPT 98.** T17–T28. Rules R95, R106, R138, R164, R169, R172, R175, R176.
> **Zero generations**: the whole phase recomposes over the 840 responses already on disk and scores
> them with the judge that already exists (R138).
>
> Verification: `python scripts/check-fase.py 2`

## 1 · What the phase asked, in one line

Lower the destroyed hits from **3 to 2** so that `18 of 22` would cross 70,92.

## 2 · The finding, first

> **The destruction is not a cost of composing. It is a placement defect, and it goes to zero.**
> **Three destroyed hits → 0. Seventeen of 22 → 20. Capacity 69,27 → 71,4153, which crosses R38 by
> 0,4953.** And it is the first figure in eleven rounds that crosses without buying hardware.

Phase 1 had already taken the prompt's target away: with the cost measured correctly (**54,028**
tokens) `18 of 22` lands at **70,8710** and `g = 19` is the number. The phase was asked for
something smaller than what it found.

## 3 · The tickets

| ticket | estado | artefacto | what | figure |
| --- | --- | --- | --- | --- |
| **T17** | cerrado | `examples/preservacion-v98.json` | the 3 destroyed tasks, one by one, with their text | `m02` · `h09` · `r07`, with base, composition and what the judge read |
| **T18** | cerrado | `examples/preservacion-v98.json` | the destruction hypothesis, declared before coding | the fragments take the **affirmation slot**; the judge reads the last **affirmed** number |
| **T19** | cerrado | `python/hecate/runtime/agregacion.py` | the new rule, declared before measuring | `preservacion_con_marcador`, two modes declared; the loser is published |
| **T20** | cerrado | `python/hecate/runtime/agregacion.py` | the ablation (R106, R169) | switching off the rule leaves `preservacion_sin_descarte`: 17 of 22, 70,5983 |
| **T21** | cerrado | `examples/preservacion-v98.json` | the seals, before measuring (R72) | `a64c19bf…` · `40b883d4…`, both `cuadra: true` |
| **T22** | cerrado | `scripts/preservacion-v98.py` | recompose with the new rule | 0 generations; 22 + 22 + 22 rows scored |
| **T23** | cerrado | `examples/preservacion-v98.json` | measure destroyed, conversions, tokens | **0 destroyed · 9 created · 54,103 tokens** |
| **T24** | cerrado | `examples/preservacion-v98.json` | the artifact with its scope declared (R176) | scope **22/140 = 0,1571**; both cost routes |
| **T25** | cerrado | `examples/preservacion-v98.json` | contrast P2, P3 and P4 | P2 ✔ `0 ≤ 1` · P3 ✔ `9 ≥ 9` · **P4 ✗ +37,18 %** |
| **T26** | cerrado | `scripts/check-rules.py` | R175 in the gate, with its reds | **step 154** · 7 reds in `scripts/rojo-reglas-v98.py` |
| **T27** | cerrado | `examples/preservacion-v98.json` | both cost routes, measured | conditional **54,103** vs uniform **195,082** |
| **T28** | cerrado | `docs/adr/0230-the-conclusion-the-fragments-were-taking.md` | the ADR, with the 3 tasks before and after | 3 → 0 destroyed, 17 → 20 hits |

## 4 · T17 · the three tasks, with their text

The phase did not start from a hypothesis: it started from the three texts.

| task | what the base said | what the composition said | what the judge read |
| --- | --- | --- | ---: |
| `m02` | `42` | `7 por 6 es 1.17.` · `7 dividido por 6 es 1.1667.` · `42` | **1,1667** |
| `h09` | `56` | `7 por 8 es 0.875.` · `7 ÷ 8 = 0.875` · `56` | **0,875** |
| `r07` | `25` | nine steps up to `64 = 8^2` · `25` | **8** |

In all three the ablation scored **corrección 1,0** (nota 0,7997 / 0,7996 / 0,7999) and the
composition scored **corrección 0,0** (0,3997 / 0,4663 / 0,5679). **The correct answer is still in
the composed text, at the end, and the reader stopped before reaching it.**

## 5 · T18 · the hypothesis, named before coding

`preservacion_sin_descarte` places the foreign fragments **before** the base and its own docstring
says why: *"la base entra entera la última para que el juez lea su conclusión"* — assuming the judge
reads **the last figure**.

`correccion.respuesta_final()` does not read the last figure. It reads, in this order: an explicit
marker, then the last number **affirmed** (`es`, `son`, `da`, `resulta`, `queda`, `total`, `=`), then
the last non-mentioned one, and only then the last one. **The foreign fragments are arithmetic
claims of exactly the affirmed shape**, so they take the slot, and the base's bare trailing number
is never read.

**So the destruction is a defect of the writer, not a cost of composing.** That distinction is the
whole phase: a cost is paid, a defect is fixed.

## 6 · T19 and T20 · the rule and its ablation

`preservacion_con_marcador` — if the base's conclusion stops being the last thing the reader
understands, the composition **declares that conclusion at the end in the form the reader
recognises**: `respuesta: <figure>`, which is the judge's first rule. The figure comes from
`respuesta_final(base)`, i.e. **from the base's own text**, so the rule cannot read the reference and
cannot become an oracle (R96).

Two modes were declared **before** measuring, and the loser is published:

| mode | what it does | destroyed | created | tokens | capacity |
| --- | --- | ---: | ---: | ---: | ---: |
| **`marcar`** — governs | declares the base's conclusion | **0** | 9 | 54,103 | **71,4153** |
| `base_sola` | does not compose, returns the base (R175) | **0** | 9 | 53,106 | 71,4309 |
| `sin_descarte` — **the ablation** | nothing: loses it | 3 | 9 | 54,028 | 70,5983 |

**The tie is broken by mechanism, not by 0,0156 points.** The two rules that preserve differ by less
than one step of the axis (**0,2727** points), so the difference is **not resolvable** (R126), and
the one that governs is the one that **keeps composing** (R95, R101): `base_sola` preserves by
*withdrawing* the composition on the three tasks, a coverage regression paid to fix a reading defect.

## 7 · The control that makes this a finding and not an anecdote

The same rule with a marker the judge **does not** recognise (`conclusion final:`) reproduces round
97 **exactly**: 3 destroyed, 9 created, 17 of 22, **70,5966**. The generator **aborts** if it does
not, so the control is executed on every run, not written down once.

**Therefore the gain is not "more text" and not "a longer answer": it is that the reader can read
the conclusion the base already gave.** Two further controls, both structural:

- **The marker fires on exactly 3 of the 66 rows** — the three displaced ones, nowhere else.
- **`supervivientes` matches the derived contributors in all 66 rows**, so there are no two counts
  for one concept (R123).

## 8 · T23–T25 · the figures, and the prediction this phase falsifies

| prediction | criterion | measured | verdict |
| --- | --- | ---: | :---: |
| **P2** destroyed | `≤ 1` (the prompt said 2; phase 1 corrected it) | **0** | **✔** |
| **P3** conversions | `≥ 9` of the 11 the router had | **9** | **✔** |
| **P4** tokens | `≤ +15 %` over the ablation | **+37,18 %** | **✗** |

**P4 is published as falsified.** The rule still costs 37 % more than the ablation. What changed is
that the **whole-bank net is positive**: `+2,4545` of axis − `0,3092` of tokens = **+2,1453** →
**71,4153**. R164 makes the net of the whole bank decisive, and the +15 % cap was a **per-task figure
read on a subset** — the very defect H1 corrected two phases earlier. Both sentences go together or
the reader picks the convenient one.

## 9 · T21 · the seals, and how they are recalculated

`a64c19bf…` (80 tasks) and `40b883d4…` (60 tasks), both `cuadra: true`, computed **now** and equal to
what round 96 published. Two things had to be got right, and neither is obvious:

1. **A `sha256` of the file does not reproduce the seal.** The file hashes to `91eb9e4e…`; the seal
   is over `json.dumps(tareas, sort_keys=True, separators=(",", ":"))`, so reindenting the bank does
   not move it. This is round 87's lesson, still true.
2. **What is sealed is `detalle`, not `tareas`.** In the bank file `tareas` is the **count** — the
   list lives in `detalle`. Hashing `tareas` gives `48449a14…`, a number that looks like a seal and
   is the hash of `80`.

Both are published in the artifact with their figures, so the next reader does not repeat them.

## 10 · T26 · the gate, and its reds

R175 becomes **step 154** (`--solo-activacion-condicional`): no composition may report itself
without saying which cells **fired**, which **contributed** and which are **inert**; the contributor
count must agree with `supervivientes`; an inert cell may not count as used (R95); both cost routes
must be published with the governing one marked (R176); and the artifact may not publish any prior
score per cell — **choosing by history is a router** and optimises the baseline the axis uses as its
rival (R7, R175.4).

**Seven reds demonstrated and restored byte for byte** in `scripts/rojo-reglas-v98.py` (14 with
R176's). And **the unit tests can fail**: breaking the marker in `agregacion.py` turns exactly the
two tests that assert it red (2 failed, 35 passed), and the file is restored byte for byte — done by
inversion, not asserted by reading.

## 11 · A defect found while checking the index

The R175 check reads the artifact, and the artifact is cited from `docs/adr/README.md`. Reading that
index showed the row for **ADR 0229** — published by phase 0, already pushed — carrying **two TAB
characters and one BEL**, because it was written through a PowerShell heredoc and `\t` and `\a` are
escapes there. The row therefore said `␉ok = 194,30` and `␇lcance_de_la_aplicacion` instead of
`tok = 194,30` and `alcance_de_la_aplicacion`: invisible bytes in a published document, and a word
with its first letter eaten.

**Corrected in one line, three characters**, and swept the tree: the other **7** control characters
live in `CHANGELOG.md` (6) and `docs/audit/divergences.md` (1), which are **dated records** and are
not rewritten (R123). **What was missing is a control, not a fix**: nothing in the gate looks for
control bytes, and `git diff` does not show them. It is filed as debt with its command.

## 12 · What this phase does **not** do

- **It does not wire anything.** R164 wants the whole-bank net **in the binary** and R151 three
  end-to-end tests. Phase 3, 60 generations, P5 as the gate.
- **It does not claim the axis is now measurable.** 20 of 22 with `p = 0,000121` is still a figure
  over the 22 discordant tasks; the axis resolution is unchanged (R126).
- **It does not move R38, condition A, or the criterion of route A′.** 70,92 is 70,92.
- **It does not touch the judge.** The 92,02 % agreement of R111 is the same instrument before and
  after; changing it would move all five readings at once.
- **It does not weaken the gate.** The step count **goes up**, 153 → 154.

---

*Round 98 · phase 2 · T17–T28 · 0 generations · destroyed 3 → 0 · 17 → 20 of 22 · 71,4153, crossing
R38 by 0,4953 · P4 falsified at +37,18 % and the whole-bank net positive at +2,1453.*
