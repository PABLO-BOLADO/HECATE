# Phase 8 · The debt, the census and the handover — closing record

> **Round 97 · PROMPT 97.** T75–T82. Rules R25, R51, R55, R125, R129, R131, R145, R159, R161, R166,
> R170, R174.
> **Zero generations**: this phase publishes what phases 0–7 measured, and closes the ledger.
>
> Verification: `python scripts/check-fase.py 8`

## 1 · What the phase asked, in one line

Close the round's book of works, take the nine debts of the previous handover **one by one**, count the
human labels that are still missing, audit the tickets, census the rules and the language again, and
write the handover — with the generations declared and the ones actually spent.

## 2 · The tickets

| ticket | estado | artefacto | what | figure |
| --- | --- | --- | --- | --- |
| **T75** | cerrado | `docs/operations/fase-8-closures-v97.md` | `check-constancia.py` over the round | **red with 6 phases without `sha`** → fixed, green |
| **T76** | cerrado | `docs/operations/fase-8-closures-v97.md` | the nine debts of the 96 handover, one by one | **1 `falsado` · 1 part-paid · 7 open** |
| **T77** | cerrado | `examples/hoja-ciega-creatividad-v97.json` | the human labels that remain (R125) | **0 of 20 signed** · seal `a1ff3099…` verified |
| **T78** | cerrado | `docs/operations/ticket-audit.md` | `audit-tickets.py` with zero orphans | **155 tickets · 0 huérfano** |
| **T79** | cerrado | `docs/operations/reglas-que-gobiernan-v97.md` | how many of the 174 govern (R145) | **174 · 121 flags · 133 checks · 53/53 green** |
| **T80** | cerrado | `examples/traduccion-v97.json` | the language census, again | **950 · 911 · 962 117 words · 481,1 h** — it **went up** |
| **T81** | cerrado | `examples/round-closure-v97.json` | the book in green and the real hours | **82 tickets · 12,48 h real against 59 h est.** |
| **T82** | cerrado | `docs/operations/traspaso-p97.md` | the handover, with generations (R166) | **460 declared · 282 executed · 178 returned** |

## 3 · T75 · the book of works said `cerrado` without saying over what

`python scripts/check-constancia.py` came back **red, and it was right**:

```text
CONSTANCIA EN ROJO À 6 problema(s)
  - fase 1: cerrada sin `sha` y no es la ultima cerrada
  ... fases 2, 3, 4, 5, 6
```

A phase that says `cerrado` without a `sha` cannot be checked against git: **there is no object to check
it against.** Six phases, and a seventh defect the same line hides: **the eight tickets of phase 7 were
still `abierto` in a ledger whose phase 7 had been `cerrado` for two commits.**

Both are derived now, not typed:

```bash
.venv/Scripts/python.exe scripts/cierre-v97.py
  fase 0: sha b2a1305  est  5 h · real   3.0 h
  fase 1: sha ba8a7c6  est  4 h · real   3.0 h
  ...
  fase 7: sha f22eac7  est  6 h · real  2.27 h
```

The `sha` comes from the **subject of the commit** (`v97-f<N>` for phases 0–5, `fase <N>` for 6–7) and
the **last** commit of a phase is the one the gate verified. Phase 7 has three commits — two of content
and one that fixes R160 — and the published `sha` is `f22eac7`, the one that was pushed with the tag.

**The generator refuses to write a closure with open tickets**, and it was demonstrated: with phase 8
still `abierto` it printed *«el libro tiene 8 tickets fuera de R51»* and exited 1. A guard that has not
been seen refusing is not a guard.

## 4 · T76 · the nine debts, one by one

| # | debt inherited from round 96 | price | what happened in 97 | state |
| ---: | --- | ---: | --- | --- |
| 1 | a sixth aggregation strategy winning 17 of 22 with `p < 0,05`, axis leaves 0,5000 | 280 gen | `preservacion_sin_descarte` converts **9 of 11** (`p = 0,0327`) and loses **3**; **×4,9262 tokens** → net **+0,7270**, not wired → the axis stays at **0,5000** | **`falsado`** |
| 2 | the five translation lotes | 419,1 h | **one whole lote** done (`0217`, `0218`: **329 → 329** numbers); the price of what is left is now **443,2 h** | **1 of 5 paid** |
| 3 | the blind sheet of `creatividad` (R125) | 15 min of a person | sheet emitted and sealed, **0 of 20 signed** | **open** — a person's |
| 4 | the Docker lab | hardware | not executed, not simulated (R10) | **open** — no date |
| 5 | ARM64 | hardware | not executed, not simulated (R10) | **open** — no date |
| 6 | the hardware purchase (condition B) | 360 USD | **72,6033** crosses R38 and not condition A (**80,00**, short by 7,3967) | **open** — the holder's |
| 7 | `versatilidad` | — | **0 of 2** required categories; the most profitable step on the board (**1,0000**) unclaimed for seven rounds | **open** |
| 8 | the calibration of the judge | 140 gen | **0 of 140 executed** | **open** |
| 9 | the `creatividad` category, note above 0,2190 with a human label | — | blocked by #3 | **open** |

**Nine open of the fifteen allowed** (R25) — nine of them were nine before the round and one of them is
**`falsado` with its table**, which is the only state a debt can reach this round without the hardware
and without a person. **Two of the nine are not the agent's to close** (#4, #5 need a second machine, #6
is the holder's), and **one is only a person's** (#3).

### The debt that closed `falsado`, and why it is not «one more strategy»

R174.3 forbids naming the same route two rounds running **without a new criterion**. Round 96 measured
five strategies against their ablation; round 97 measured a sixth **with a different criterion
declared before coding**: not "win", but **"cannot lose what the base already had"**. That is a new
criterion, so the route could be measured — and it was, and it **converted** for the first time in five
rounds (**9 of 11**, `p = 0,0327`) and **still does not count**, because it destroys 3 and costs nearly
five times the tokens. **Route A is closed `falsado` in phase 2 and route D is in force** (ADR 0224).

## 5 · T77 · the human labels, and the number that did not move

| what | figure |
| --- | ---: |
| rows in the blind sheet | **20** |
| rows signed by a person | **0** |
| `sha256` of the rows, recomputed before writing | **`a1ff3099…`** — verified |
| what the route pays while it is unsigned | **0,0000 points** |

**The system does not fill it** (R125): not `etiqueta`, not `motivo`, not `persona`. The gap is
published as a gap, and this is the **third** round it travels with the same excuse — which R124 says is
one round too many. **The debt is elevated in the handover with a date and a consequence**: if it is not
signed in round 98, the `creatividad` category is retired with its ADR instead of being carried again.

## 6 · T78 · the tickets, audited by running their verifiers

```text
auditoria de 155 tickets
  cerrado               92
  falsado               10
  eliminado_con_ADR     45
  abierto_con_dueno      8
  huerfano               0
```

**Zero orphans.** The audit does not grep for a word: it **executes** each ticket's verifier, because a
string can be written and `test -e <ruta>` cannot.

## 7 · T79 · the rules: 174 declared, 121 flags, 133 checks, 53 govern

Published in full in [`reglas-que-gobiernan-v97.md`](reglas-que-gobiernan-v97.md). The two defects it
found are worth naming here because both were **green**:

1. **`.github/copilot-instructions.md` stopped at R171.** R172–R174 governed in the gate and did not
   exist for an agent — the exact thing ADR 0040 exists to prevent, and `grep -c copilot-instructions
   scripts/check-rules.py` returned **0**. Fixed in this phase; the gap is published because it can
   reopen.
2. **R51 and R55 had been reading round 82's closure for fifteen rounds.** `--solo-cierre` answered
   *«60 tickets, 58 cerrados»* and the round had not written one of them. Fixed by emitting
   `examples/round-closure-v97.json`; the two rules needed **no change**, because they already pick by
   number. Now: **82 tickets, 82 cerrados**.

## 8 · T80 · the census went up, again, and this time it can say why

| what | round 96 | phase 5 | **close** |
| --- | ---: | ---: | ---: |
| `.md` versioned under `docs/` | 923 | 939 | **950** |
| with Spanish characters | 900 | 906 | **911** |
| words | 943 226 | 954 217 | **962 117** |
| hours at 2 000 words per hour | 471,6 | 477,1 | **481,1** |

**It rises because this round writes documents, and it writes them in Spanish.** The lote translated
this round lowers it by 2 and the round adds 9 documents, so the net is **+5 documents and +7 891
words**. Published as a rise, not as a tie.

**The census counts the document you are reading**, so re-running it after editing this paragraph moves
it by a handful of words — which is why the figure published is the one measured **immediately before
the commit that closes the round**, and why the command travels beside it:
`python scripts/traduccion-v97.py`.

### The errata this re-measurement found

Phase 5 published **939** `.md`. `git ls-tree -r 2f10793 -- docs` says **941**: the census was measured
**before the last two documents of its own phase existed**. A count taken while the thing counted is
still being written is the defect of §2.1 of the round-87 lessons, in its smallest form. The phase-5
document keeps its figure and carries the correction beside it.

## 9 · T81 · the book in green, and the hours measured in git

There is no stopwatch per ticket, and an invented stopwatch is worse than none. What there is, is git.

| figure | value | how |
| --- | ---: | --- |
| estimated hours (`est_h`, sum of the nine headers) | **59,0 h** | the ledger |
| real hours, **capped at 3 h per interval** | **12,48 h** | `scripts/cierre-v97.py` |
| real hours, **raw elapsed** | **24,94 h** | the same, published beside it |
| deviation against the estimate | **−78,8 %** | derived |

**The cap is declared and uniform**: the two `verify.sh` runs of a gate are ~1,5 h, so an interval
longer than 3 h contains a pause and counting it whole would be counting the night. **Both figures are
published** so nobody has to take the convenient one.

And the prompt's own figure does not survive the tree: it announces **42 h** where its nine phase
headers sum **59 h**. **The 42 never came from the headers** — recorded as D2 in
[`desacuerdo-p97.md`](desacuerdo-p97.md), and the comparison is made against 59.

## 10 · The third defect: one field, two meanings (R161)

The ledger had a single `generaciones` field per phase. Phase 2 held **280** —its **declared** budget,
with zero executed— and phase 3 held **282** —its **executed** count, against 140 declared. Summing
them gave **562 over a budget of 460**, which is the signature of two magnitudes in one column.

Split into `generaciones_declaradas` and `generaciones_ejecutadas`:

| | figure |
| --- | ---: |
| declared in the phases | **420** |
| declared margin | **40** |
| **declared total** | **460** |
| **executed** | **282** |
| **returned** | **178** |
| who overran | **phase 3: 140 → 282**, with its cause in its own acta |

## 11 · What the phase does **not** do

- **It does not fill the blind sheet.** 0 of 20, and the system does not write the label (R125).
- **It does not buy hardware.** Route D crosses R38 and not condition A; the decision is the holder's.
- **It does not lower condition A** of ADR 0061, nor move R38.
- **It does not name «one more strategy».** Route A closed `falsado`; R174.3.
- **It does not weaken the gate.** The steps went **up**, 149 → **152**.
- **It does not rewrite a dated document.** The phase-5 census and the closing block carry their
  correction **beside** them.

---

*Round 97 · phase 8 · T75–T82 · 0 generations · capacity 69,27 · release `v4.3.15` · 152/152.*
