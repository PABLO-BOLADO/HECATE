# Phase 8 · The debt and the handover — closing record

> **Round 96 · PROMPT 96.** T79–T86. Rules R25, R60, R108, R124, R130, R145, R166, R170, R171.
> **Zero generations.**
>
> Verification: `python scripts/check-fase.py 8`

## 1 · What the phase asked, in one line

Sweep the debt of round 95 one item at a time, measure the language census **again**, and hand over
with the generations declared against the generations executed.

## 2 · The tickets

| ticket | estado | artefacto | what | figure |
| --- | --- | --- | --- | --- |
| **T79** | cerrado | `docs/operations/fase-8-closures-v96.md` | `check-constancia.py` on the round | **9 phases, 86 tickets** |
| **T80** | cerrado | `docs/operations/traspaso-p96.md` | the debt of round 95, one by one | **4 of 8 closed** |
| **T81** | cerrado | `examples/hoja-ciega-creatividad-v95.json` | the human labels still owed (R125) | **20 rows, 0 signed** |
| **T82** | cerrado | `docs/operations/ticket-audit.md` | `audit-tickets.py` → 0 orphans | **0 orphans, 8 open with owner** |
| **T83** | cerrado | `docs/operations/reglas-que-gobiernan-v96.md` | the rules that govern (R145) | **171 declared · 121 checks · 50 govern** |
| **T84** | **falsado** | `docs/operations/traduccion-v96.md` | the language census, again | **899 of 920: it went UP, not down** |
| **T85** | cerrado | `rounds/v96/ledger.json` | the ledger green, with the real hours | **9 of 9 phases** |
| **T86** | cerrado | `docs/operations/traspaso-p96.md` | the handover, with prompt 97's first sentence | 4 items, 9 of 15 |

## 3 · T84 · the census went up, and that is the honest result

| what | figure |
| --- | ---: |
| census at T41 (round 96, phase 4) | **896 of 911** |
| census at T84 (round 96, phase 8) | **899 of 920** |
| documents translated | **1** (`docs/vision.md`) |
| documents **added by the round** | **24**, of which **16 with Spanish** |

**The number did not go down. It went up by three, and the reason has names.** The round added 24
documents; 8 are in English and 16 carry Spanish characters. Split by when they were written, the
rule's effect is visible:

| phases | documents added | Spanish characters | what it means |
| --- | ---: | ---: | --- |
| **0–3** (before R170 existed) | 12 | **899** | the round's own records, written before the rule |
| **4–8** (after R170) | 12 | **13** | and all 13 are **contract vocabulary** |

**The 13 characters from phases 4–8 are not prose**, and each has its reason:

- `estado`, `artefacto` in the ticket table headers: `check-fase.py` parses those columns, and
  `cerrado` / `falsado` / `propuesta_con_ADR` are the vocabulary it accepts — a translated state word
  is a ticket that does not close (R170.2).
- `Política aplicada` in the ADR front-matter: the convention shared by the sixteen ADRs before it.
- One Spanish quote inside ADR 0222, which is a **citation** of what a previous round wrote.

**So the honest reading is: R170 works from the moment it exists, and it did not act retroactively.**
Publishing «896 → 899» as if the translation had failed would be as wrong as publishing «we translated
everything». What happened is that **twelve documents were written before the rule and twelve after it**,
and only the first twelve have prose.

### 3.1 · What was fixed while measuring it

The first measurement found **`prompt96-final.md` at 49 characters and `reglas-que-gobiernan-v96.md` at
40** — two documents the round wrote with the rule already in force. Both were **translated in this
ticket**, keeping the two literals R145 greps for (`declaradas`, `gobiernan`) exactly as R170.2
demands. Then the ticket tables of phases 6 and 7 (`qué`, and the Spanish cell contents) and thirteen
rows of ADR 0222's option table were translated too.

**That is what a census is for**: it found the violations, and they were fixed before the round closed.

## 4 · T83 · the rules, and the defect it found in R145

| what | how many |
| --- | ---: |
| rules declared (R0–R171) | **171** |
| `COMPROBACIONES_*` tuples | **121** |
| `--solo-*` flags | **120** |
| **invocations by the gate** | **50** |
| **green** | **50 of 50** |

**R145 read `reglas-que-gobiernan-v91.md` by name.** The round published its own with 171 rules and 50
governing, and the gate **kept validating round 91's count**: an artifact that exists and is not read
has measured nothing (R159) — and the one not being read was the one from the round that was writing
it. It now picks the newest by round number, exactly as `check-fase.py` does with the phase records, and
`reglas-que-gobiernan-v93.md` is marked `superado_por`.

## 5 · The debt of round 95, one item at a time

| # | what round 95 left open | state | figure |
| ---: | --- | --- | --- |
| 1 | the ramp of `tareas_compuestas_resueltas` | **closed** | margin **0,0492**, not 3,9836 |
| 2 | re-measure `tokens_por_tarea` | **closed** | `fuente_retirada: false`, **1,8590** |
| 3 | re-measure `calidad_del_banco` | **closed** | `fuente_retirada: false`, **1,9672** |
| 4 | the calibration gap | **falsified** | bound **0,8 points**; needs a round, not a wiring |
| 5 | the blind sheet of `creatividad` | **open** | 20 rows, **0 signed** (R125) |
| 6 | the Docker lab | **open** | needs hardware |
| 7 | ARM64 | **open** | never compiled |
| 8 | the hardware purchase (condition B) | **open** | **360 USD**, elevated to the owner |

**Four of eight closed, four still open with their price.** None of the four is closed with «not
applicable».

## 6 · The budget, declared and executed (R166)

| phase | declared | executed | returned |
| --- | ---: | ---: | ---: |
| 2 · the tissue against the router | 280 | **0** | 280 |
| 3 · the two sources | 140 | **0** | 140 |
| margin | 40 | **0** | 40 |
| **total** | **460** | **0** | **460** |

**The round executed no generation, and that is a measurement, not a saving.** Both phases that
declared a budget found the data already on disk. Spending them to re-measure what is measured would
have been buying the same answer twice — and the artifacts say so where the budget is declared, not
afterwards.

## 7 · What this phase does not do

- **It does not close the open items.** They have an owner, a date and a criterion, and they go to
  round 97 (**9 of 15** in the backlog).
- **It does not sign the blind sheet** (R125).
- **It does not claim the census went down.** It went up, and it says by how much and why.
