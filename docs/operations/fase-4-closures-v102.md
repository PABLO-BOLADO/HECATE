# Round 102 · phase 4 · the seven verdicts, the counter, and a patch release

**Phase range:** T57–T68 · 12 tickets · estimated 8 h · **0 generations** · base `v4.3.18`
(`75d7cf2`) · this act · `examples/predicciones-v102-resultado.json` ·
`examples/release-v102.json` · `docs/operations/traspaso-p103.md`.

## 1 · The round in one paragraph

The round set out to publish two rounds that had 19 commits stranded, to re-measure the **0,08 of
weight** that was charged against a judge the project had declared dead, and to measure the review
layer that fires on everything. **All three happened and none of them moved the capacity**, which is
the honest headline: **70,44** at the open and at the close, **0,48** under R38's 70,92. What the round
bought is knowledge it did not have: the two retired-judge items **reproduce** under the live
instrument (`no_separable`, sum **−0,0032**) but the calibration **does not generalise** (holdout ECE
**0,3928** against 0,15), so neither is rewired; the review fires **840 of 840** and sends **zero**
requests, with a waste of **53,45 %**; and the threshold that causes it is not one badly placed number
but **the same number applied to six distributions that are not the same** — percentile **94,29** in
one cell and **60,00** in another. Five rules now guard those findings, the gate runs **181 steps**,
and **7 of 7 reds were demonstrated**. **The release is a patch.**

## 2 · The twelve tickets, one per row (R51, R127)

| ticket | estado | artefacto | what it closes |
| --- | --- | --- | --- |
| **T57** | cerrado | `examples/predicciones-v102-resultado.json` | the seven predictions, one per row, read from their artefact |
| **T58** | cerrado | `STATUS.md` | the ticket counter, generated from the ledger |
| **T59** | cerrado | `examples/release-v102.json` | the closing capacity and the distribution of what was missing |
| **T60** | cerrado | `scripts/check-rules.py` | R28 governed: the release with the backlog read from the artefact |
| **T61** | cerrado | `examples/release-v102.json` | the release decision, with the arithmetic in front |
| **T62** | cerrado | `examples/release-v102.json` | the tag, checked with `git ls-remote` |
| **T63** | cerrado | `docs/operations/traspaso-p103.md` | the handover, with owner, date and criterion |
| **T64** | cerrado | `examples/alcance-idioma-v99.json` | the census **after** the last `.md` |
| **T65** | cerrado | `docs/verify.md` | the four gate numbers, in the same commit |
| **T66** | cerrado | `docs/operations/hoja-ciega-v102.md` | the blind sheet of the human label, delivered |
| **T67** | cerrado | `docs/operations/traspaso-p103.md` | the first sentence of prompt 103, from the ledger |
| **T68** | cerrado | `docs/operations/traspaso-p103.md` | the final push and its confirmation |

**12 cerrado · 0 falsado · 0 propuesta_con_ADR.**

## 3 · The seven predictions, one per row (R12, R73, R75, R185)

Read from their artefacts, each with its instrument and its generations. The verdict lives **outside**
the seal, in `examples/predicciones-v102-resultado.json`, which cites
`7573cdf2020aabdf84b172b3445fb7e81c80dec60d548bff61092ec1fddd71b7`.

| # | prediction | measured | verdict |
| ---: | --- | --- | --- |
| **P1** | `origin/main` is `HEAD` and the log ends `[N/N]` | four pushes confirmed, the remote equal to `HEAD` every time | **cumplida** |
| **P2** | `codebis-101` does **not** enter `main`, its 16 tests classified with an owner | integrados **0** · retenidos **16** · sin costura **5** · 8 reds with `BIS-01`..`BIS-08` and owner 102-BIS | **cumplida** |
| **P3** | the holdout ECE of `calibracion` is ≤ 0,15 | **0,3928** [0,3451, 0,4393] over `n = 70` | **falsada** |
| **P4** | the sign of `Δcalibracion + Δrobustez` is positive | **−0,0032**: −0,0218 and +0,0186 | **falsada** |
| **P5** | the fire rate with the log-probability is < 0,60 | **0,4655** = 391 of 840 | **cumplida** |
| **P6** | the closing capacity is ≥ 70,92 and `v4.4.0` is emitted | **70,44**, which is **0,48** short | **falsada** |
| **P7** | the pending generations close at 0 from 80 | **0** pending, 0 spent, 80 returned with their reason | **cumplida** |

**4 cumplidas · 3 falsadas · 0 indeterminadas.** The three falsations are published with their tables,
which is what R11 asks for and what a round that only counted wins would have hidden.

**P3 and P4 were the same bet with different signs, and the opening said so.** Both came out against
the round's wish, and both are worth more than the decimal: an ECE of 0,3928 means the note is **not a
probability**, and a sum of −0,0032 means the two instruments **do not disagree at this
resolution** — which is what `no_separable` publishes and what "the live judge reproduces round 72"
would have overstated.

## 4 · The release, decided by arithmetic (R38, R103, R171)

| figure | value |
| --- | ---: |
| capacity at the open | 70,44 |
| capacity at the close | **70,44** |
| Δ against `v4.3.18` | **0,00** |
| Δ against R38's base (68,92) | +1,52 |
| **Δ of system against `v4.1.0`** (the one that governs, R103) | **−1,21** |
| objective 70,92 | **missing 0,48** |
| version emitted | **`v4.3.19`** — a patch |

**The threshold does not move.** R38 asks for **+2,00 over 68,92**, the capacity is 70,44, and the
decision to tag a patch is **elevated to the holder** (R171): the purchase condition is not lowered and
the agent does not decide it.

**What is missing, and where it lives — so the next round does not go looking:**

| item | margin | owner | why it is not collected |
| --- | ---: | --- | --- |
| `capacidad_solo_tejido` | 3,00 | **102-BIS** | the confidence has signal (AUC 0,8021) and lacks the wire, which is `crates/` |
| `tareas_compuestas_resueltas` | 3,9836 | a round with a new bank | the composite bank does not exist |
| `calibracion` + `robustez_en_dificil` | 3,2176 | **round 103** | the holdout ECE is 0,3928: rewiring would charge a calibration that does not exist |

## 5 · The gate, and the census after the last document

| number | value |
| --- | ---: |
| steps | **181 / 176 / 174 / 169**, the fourth **derived** (`181 − 5 − 7`) |
| unique flags | **82** (77 + 5) |
| gate runs this round | **5**, published one by one with the two that were rejected |
| runs per push | one (R186), and no push carried `HECATE_FAST` |

**The census is measured after the last `.md`**, which is the order that rejected this round's second
push: **1075 of 1075** tracked documents opened, **940 above the threshold, 0 new in Spanish**. The
divergence of 12 against `docs_count` (**1063**) is the difference between "every tracked `.md`" and
"everything under `docs/`", and it is published, not forced to agree (R176). **Both figures were
counted twice**, and the one reading of 1064 seen once during the release cascade is **not** published:
a number that does not reproduce is not a measurement (R11, R161).

## 6 · What this round does not claim

- It does **not** move the capacity. **70,44** at the open and at the close, and the round says so
  rather than dressing a measurement up as a gain.
- It does **not** merge `codebis-101`. Sixteen tests retained, eight with a ticket and an owner.
- It does **not** rewire the two retired-judge items. The ECE forbids it, and the date is written.
- It does **not** change `UMBRAL_REVISION`. The percentile table is published and passed over.
- It does **not** reopen the retired axis, and it does not redistribute its weight.
- It does **not** translate anything. The 374 hours belong to round 103.

## 7 · The ledger was closing tickets on existence, and existence is not authorship

**A defect found while closing, and it was mine.** `build-ledger-v102.py` decided a ticket was
`cerrado` when its artefact appeared in one frozen list **and the path resolved**. That works for the
files the round creates, and it is wrong for the ones the round *rewrites*: `docs/verify.md`,
`scripts/check-rules.py`, `STATUS.md`, `examples/metrics.json` and `examples/alcance-idioma-v99.json`
all existed before the round opened, so "the path resolves" would have closed a ticket this round may
never have touched -- the false green R159 was written against.

**And it failed in the other direction too, which is what made it visible.** `docs/verify.md` was
**not** in the list at all, so T45, T49 and T65 would have stayed `abierto` forever on a file this
round did edit five rows of. A rule that cannot say yes to real work and cannot say no to old work is
not a rule.

**The fix, and it is two sets plus git:**

| set | closes on | why |
| --- | --- | --- |
| `CREADOS_DE_ESTA_RONDA` | the file exists | the round creates it; nothing else could have |
| `MODIFICADOS_DE_ESTA_RONDA` | the file exists **and** carries this round's authorship | its last commit falls inside `9e29d42..HEAD`, **or** it is dirty in the working tree when the ledger is built |
| neither | never | a file the round only **cites** is evidence for nothing |

**Four tickets had the wrong artefact and are re-pointed to the one that decides them.** The rows
below are written with a plain ticket name and no bold on purpose: `check-fase.py` reads **any** row
that opens with a bold `T` as a ticket row, and this table's second column is "what it used to point
at", not a state.

| ticket | was | now | why the old one proved nothing |
| --- | --- | --- | --- |
| `T24` | `examples/metrics.json` | ADR 0261 | the formula table is in the ADR; the metrics file is a summary of counts |
| `T25` | `docs/operations/real-progress.md` | `examples/release-v102.json` | this round does **not** rewrite that document: the capacity did not move, so the figure it publishes is already the formula's figure and `check_metrics.py` gates it. Adding a row would have been a Spanish edit -- round 103's work |
| `T47` | `scripts/compute-capacity.py` | ADR 0262 | the script was **not** touched this round; the ADR reports the flag and the weight |
| `T53` | `docs/adr/0257-...` | ADR 0262 | ADR 0257 is **cited, not rewritten** (R123); a cited file is proof that the citation exists, not that the ticket was done |

**The state of the 68 is recounted after this fix**, and `python scripts/estado-ronda.py --ronda 102`
is the command that says so. What the fix does **not** do is move a ticket from red to green: it makes
the ledger able to say both.

## 8 · How many times the gate ran (R186), and where that number lives

**Seven times, one per push, and two of them rejected.** The full list, with the commit and the count
that the log's last numbered line carried:

| # | commit / point | steps in the log | outcome | what it taught |
| ---: | --- | ---: | --- | --- |
| 1 | `9e29d42` | `[176/176]` | green | two stranded rounds reach the remote |
| 2 | `6f19c07` | `[176/176]` | **rejected at step 158** | R180 read 1063 documents against 1062 published: a new `.md` without its census |
| 3 | `a17c120` | `[176/176]` | green | the R127 repair, with its red demonstrated |
| 4 | `75d7cf2` | `[181/181]` | **rejected at the prose check** | the table grew to 181 rows and the sentence three lines above still said 176 |
| 5 | `d915930` | `[181/181]` | green | the five rules, the acts and the release in one tree |
| 6 | `1cded66` | `[169/169]` | green, **both planes narrowed** | the push touched one `.md`, so the hook declared `SKIP_RUST=1` and `SKIP_PYTHON=1` and ran the fourth number: the skip is written in the log, not hidden |
| 7 | `6d05721` (the release) | `[174/174]` | green, **data plane narrowed** | `Cargo.toml` changed, so the control plane ran in full; the push touched no `python/`, no `tests/python/`, no `scripts/*.py`, so `SKIP_PYTHON=1` and the third number was in force |

**Three of the four numbers were in force in one round, and every one of them is in its log.** Runs 4
and 5 carry `[181/181]`; run 6 carries `[169/169]` because a one-document push narrowed both planes;
run 7 carries `[174/174]` because a release bump touches `Cargo.toml` but no Python. **The first
version of this table said `[181/181]` for run 7 and it was wrong** -- written from what the release
was expected to do rather than from the log, which is the defect this round keeps finding one level
up. It is corrected here with the log's own last numbered line.

**No run carried `HECATE_FAST`.** The push goes through the hook, so the number of runs per push is
**one**: `git push` with a clean tree, not `gate-worktree.sh --push`, which the header of that script
declares would run the gate twice at ~65 min each for no extra check.

**And a gap that is declared instead of dressed up.** R186 reads its declaration from
`examples/corridas-puerta-v99.json`, whose `ronda` is **99** and whose `corrida_buena` is
`fase-15-push-971d249` at **165 steps**. Re-pointing that reader at a round-102 file would be a sixth
rule change on a round that already adds five, and R123 forbids rewriting a dated artefact in place.
So the artefact keeps saying what round 99 measured and **this table says what round 102 measured**.
The next round that touches R186 moves the reader and closes the gap with its own red; until then the
number lives in this act and the rule keeps passing on its own terms rather than on a figure that was
quietly made to look current.

## 9 · One push for phases 2, 3 and 4, and why that is not the cadence being bent

R127 asks for **one push per phase**. This round publishes **three phases in one push**, and the
reason is mechanical rather than convenient: the phase-3 push was **rejected by the gate**, so
`75d7cf2` never reached the remote. Nothing of this round was published in pieces -- the branch
never left the machine -- so there is no half-published state for a later phase to contradict.

The danger R127 guards against is the opposite one: a remote that claims more than `HEAD`, built by
pushing every ticket separately (25 to 45 hours per round). Here the remote and `HEAD` agree at a
single instant, and the number of gate runs is **one per push** as R186 requires.

**What would have been dishonest** is pushing phases 2 and 3 while saying nothing about the failed
attempt, or leaving the four gate numbers of a 181-step run in a document that still promised 176.
Both are written down: the failed runs are in §8 with the step they died on, and the prose was fixed
in `037d046` rather than the table being trimmed to match it.

## 10 · A defect the gate does not look for, caught by the tag

**The closing commit published this act with three lines of PowerShell inside it.** Appending §8
through a shell heredoc leaked the heredoc's own delimiters into the document:

```text
'
Add-Content -Path "$env:TEMP\fase-4-closures-v102.md" -Encoding utf8 -Value @'
```

**No gate step looks for that.** R178 measures the language by function words and the fragments are
not Spanish; `check_metrics.py` reads numbers; `leer_acta` only parses rows beginning with a bold
ticket. Eleven steps could have seen it and none was written to.

**`tag-release.sh` found it**, and by accident: it refuses to tag when `git status --porcelain` is
not empty, and the tree was dirty because the leak was **still uncommitted in the working copy** when
the push went out. The check was written for a different reason -- a tag must point at exactly what
the gate verified -- and it caught a document defect on the way.

**What that says about the round:** the tag's clean-tree guard is doing work that a document linter
should be doing, and the guard is the reason the leak is fixed rather than shipped. It is written
here instead of quietly amended, because a document that talks about honesty while carrying shell
fragments is the exact failure this round keeps finding one level up.

## 11 · The release is emitted, and the tag is not (R171)

**Emitted: `4.3.19`.** The version is declared **once**, in `[workspace.package] version` of
`Cargo.toml`, and the rest of the tree is propagated from it -- `pyproject.toml` reads it,
`CHANGELOG.md` documents it, `CITATION.cff` and `examples/metrics.json` repeat it, and
`scripts/check_versions.py` fails if any of them lags. That is why the bump is six files changing in
one commit rather than a number written into a closing artefact: **an artefact that claims a version
the tree does not have is the defect R161 exists to catch.**

**Not tagged, and the decision is the holder's.** `scripts/tag-release.sh` derives the tag from
`Cargo.toml`, so it would now create `v4.3.19` and it would pass: the tree is clean, `HEAD` is
`origin/main`, and the gate ran green. R171 is what stops it -- **the decision to tag is not the
agent's** -- and the prompt's §5.5 says so with the same words.

**A drift found while checking, and published rather than fixed in passing:**

| version | in the tree | tagged in git |
| --- | --- | --- |
| `v4.3.17` | yes | **yes**, at `8498536` |
| `v4.3.18` | yes, with its `CHANGELOG` section dated 2026-11-18 | **no** |
| `v4.3.19` | yes, this round | **no** -- and it will not be the agent who decides |

So the last tag on the remote is **`v4.3.17`**, two releases behind the tree. Round 102 does **not**
close that gap by tagging twice at the same commit: a tag names a commit, and two tags on one commit
would claim that two different release states were verified when only one was. The gap is written
here, and the holder tags whichever of the two they consider published.

**The command, for whoever holds the decision:**

```bash
bash scripts/tag-release.sh                 # creates v4.3.19 at the commit that passed the gate
git push origin v4.3.19
git ls-remote --tags origin | grep v4.3.19  # the confirmation, never a pipeline's rc
```

<!-- T58 · INICIO BLOQUE DE CIERRE (prompt-final-v102.py) -->
## 12 · The closing block, generated from the artefacts (T58, R159, R185)

**Nothing here is copied by hand** (R159). Every field is read from the artefact
that decides it, and this table says which one, so any single line can be checked
without trusting the generator:

| field | artefact |
| --- | --- |
| release, capacity, both deltas, what is missing | `examples/release-v102.json` |
| P1 to P7 | `examples/predicciones-v102-resultado.json`, which **cites** the seal |
| ECE fit and holdout, both items, the sum | `examples/retirados-v102.json` |
| the three rates, the waste, the percentile | `examples/umbral-v102.json` |
| the ceiling and the three classes of zero | `examples/techos-v102.json` |
| the five rules, the flag census and the reds | `examples/rojo-reglas-v102.json` |
| the sixteen tests and their classification | `integracion-p102.md` |
| the ticket census | `rounds/v102/ledger.json` |
| the stranded commits | `git rev-list --count 6ee57a6..9e29d42` |
| the first sentence of prompt 103 | `docs/operations/traspaso-p103.md` |

**Three figures are re-executed, not asserted**, and the script aborts if any of
them disagrees with the artefact: the ceiling is the total minus the blocks that
cannot be collected, the flag census must have grown by the five rules the round
adds, and the waste is re-derived from its two integers.

```text
┌──────────────────────────────────────────────────────────────────────────────────────────────┐
│ ROUND 102 · CLOSING                                                                          │
├──────────────────────────────────────────────────────────────────────────────────────────────┤
│ version emitted                  : v4.3.19                                                   │
│ capacity at opening              : 70,44                                                     │
│ capacity at closing              : 70,44                                                     │
│ Δ vs the previous release        : 0,00                                                      │
│ Δ vs the R38 base (68,92)        : +1,52                                                     │
│ Δ SYSTEM vs v4.1.0 (R103)        : -1,21                                                     │
│ objective 70,92 · MISSING        : 0,48                                                      │
│ is a minor emitted?              : no                                                        │
├──────────────────────────────────────────────────────────────────────────────────────────────┤
│ PHASE 0 · PUBLISHING TWO ROUNDS                                                              │
│ commits that were unpublished    : 19                                                        │
│ origin/main after the push       : 67f3f73 = HEAD 67f3f73                                    │
│ gate at the phase-0 push         : [176/176]                                                 │
│ tests in codebis-101             : 16                                                        │
│ green / red / without a seam     : 3 / 8 / 5                                                 │
│ each red has ticket and owner    : si · BIS-01..BIS-08 · owner 102-BIS                       │
│ merged into main                 : 0                                                         │
├──────────────────────────────────────────────────────────────────────────────────────────────┤
│ PHASE 1 · THE TWO ITEMS WITH A RETIRED JUDGE                                                 │
│ calibracion before · margin      : 0,6701 · 1,3196                                           │
│   ECE fit · holdout              : 0,3107 · 0,3928                                           │
│   P3 asks <= 0,15 · n            : falsada · 70                                              │
│   after · Δ                      : 0,6483 · -0,0218                                          │
│   verdict                        : no_separable                                              │
│ robustez_en_dificil before       : 0,5254 · margin 1,898                                     │
│   after · Δ                      : 0,5441 · +0,0186                                          │
│   verdict                        : no_separable                                              │
│ the sum, with its sign           : -0,0032                                                   │
│ rewired?                         : no · date ronda 103 (R174)                                │
├──────────────────────────────────────────────────────────────────────────────────────────────┤
│ PHASE 2 · THE REVIEW THAT FIRES ON EVERYTHING                                                │
│ threshold UMBRAL_REVISION        : 0,70                                                      │
│   percentile of the note         : 75,60 (calibrado)                                         │
│ opportunities                    : 840 of 840                                                │
│ fire rate TODAY                  : 1,000 = 840                                               │
│ fire rate with the node's note   : 0,756 = 635                                               │
│ fire rate with log-prob (P5)     : 0,466 = 391                                               │
│ waste                            : 53,45 % = 449 reviews                                     │
│ requests sent to peer            : 0 · BIS-08                                                │
│ threshold where risk turns       : ninguno en la rejilla -- no point doubles its risk        │
├──────────────────────────────────────────────────────────────────────────────────────────────┤
│ PHASE 3 · THE RULES AND THE RETIRED AXIS                                                     │
│ new rules · new ADRs             : 5 (R199-R203) · 2                                         │
│ unique flags before -> after     : 77 -> 82 (+5)                                             │
│ the reds                         : 7 of 7 · todas muerden True                               │
│ versatilidad in the formula      : false (entra_en_la_formula)                               │
│ sum of weights unchanged         : si · 0,0 x 0,02 = 0                                       │
│ collectable ceiling              : 20,56 = 29,56 - 4,00 - 5,00                               │
│ zeros: constr/retired/classless  : 1 / 2 / 0                                                 │
│ software · hardware ceiling      : 89,6674 · 73,7733                                         │
│ capacidad_solo_tejido            : margin 3,00 · NOT collected · owner 102-bis               │
├──────────────────────────────────────────────────────────────────────────────────────────────┤
│ P1 origin/main == HEAD           : cumplida                                                  │
│ P2 codebis-101 not merged, 16    : cumplida                                                  │
│ P3 ECE holdout <= 0,15           : falsada                                                   │
│ P4 the sum's sign is positive    : falsada                                                   │
│ P5 fire rate log-prob < 0,60     : cumplida                                                  │
│ P6 capacity >= 70,92 -> v4.4.0   : falsada                                                   │
│ P7 pending generations = 0       : cumplida                                                  │
├──────────────────────────────────────────────────────────────────────────────────────────────┤
│ gate steps                       : 181/181 · 181 / 176 / 174 / 169                           │
│ runs of the gate                 : 7 in the round · 1 per push (R186)                        │
│ generations                      : declared 0 · executed 0 · returned 80 · 0 left            │
│ tickets                          : 68 closed / 0 falsified / 0 proposal                      │
├──────────────────────────────────────────────────────────────────────────────────────────────┤
│ DISPARO CUMPLIDO                 : si                                                        │
│ acercó al objetivo               : no · desviación 0,48 puntos                               │
│ PRIMERA FRASE DEL PROMPT 103     : el tejido dispara la revisión en todas las respuestas y   │
│                                    no envía ninguna, y los dos ítems que se cobran con un    │
│                                    juez retirado resultan ser el mismo número dos veces      │
└──────────────────────────────────────────────────────────────────────────────────────────────┘
```

**The block is spliced between two HTML comments** by `scripts/prompt-final-v102.py`,
so running it twice leaves the document identical and no figure can drift out of
date without the artefact moving first.

## 13 · Where the block disagrees with the brief

**The brief's §8 template asks for `zeros: construction / retired / measured : 1 / 2 / 1`.**
The tree publishes **1 / 2 / 0** and the block carries the tree's number, not the
template's.

| zero | class | why it is not collected |
| --- | --- | --- |
| `cobertura_coste` | `por_construccion` | no category has its numerator |
| `coherencia` | `retirado_por_su_control` | ADR 0149: the control inverted |
| `versatilidad` | `retirado_por_su_control` | ADR 0257: real -0,3029, shuffled -0,1904 |

**`capacidad_solo_tejido` is not a zero**, which is why the third slot is 0 and not 1:
the item is at **0,5** with `aporta 0,03` and a margin of **3,00**, and what it lacks is
the wire, not the measurement. Its owner is the 102-BIS and its margin is **not** in the
collectable ceiling (R121, R174). Calling it "measured and zero" would have been the
template's arithmetic, not the formula's.

**The waste is published as a count with its denominator** -- `449 / 840` -- because with
`n = 840` the minimum detectable difference is one review, and a rounded percentage would
claim a resolution the instrument does not have (R73, R195).

<!-- T58 · FIN BLOQUE DE CIERRE -->
