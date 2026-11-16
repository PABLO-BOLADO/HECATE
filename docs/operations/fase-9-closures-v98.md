# Phase 9 closures · round 98

> The six tickets and what each one produced. The book is `rounds/v98/ledger.json`; the handover is
> `docs/operations/traspaso-p98.md`.

## The six tickets

| # | state | artifact | what it is | evidence |
| ---: | --- | --- | --- | --- |
| **T79** | cerrado | `rounds/v98/ledger.json` | `check-constancia.py` over the round | 10 phases, 84 tickets, every closed phase with its artifact and verifier |
| **T80** | cerrado | `docs/operations/traspaso-p98.md` | the four agent items of the 97 handover, one by one | 1 closed, 1 falsified, 2 `propuesta_con_ADR` |
| **T81** | cerrado | `docs/operations/ticket-audit.md` | `audit-tickets.py` with zero orphans | every ticket with its evidence, 0 orphans |
| **T82** | cerrado | `docs/operations/reglas-que-gobiernan-v98.md` | how many of the rules govern (R145) | 179 ceiling · 50 named · 129 checks · **R28 was governed by nothing** |
| **T83** | cerrado | `rounds/v98/ledger.json` | the book in green and the real hours | **26 tickets were `abierto` under a closed phase 2** → aligned from the acts |
| **T84** | cerrado | `docs/operations/traspaso-p98.md` | the handover, with generations (R166) | **240 declared · 0 executed · 240 returned** |

## The two defects the book had, and how they were found

**1. A closed phase with twelve open tickets.** `rounds/v98/ledger.json` marked phase 2 `cerrado`
while **T17–T28 were still `abierto`**. `check-fase.py 2` passed green — it reads the act, and the act
said `cerrado` — and `check-constancia.py` did not cross the two, because it only checks that a closed
phase has an artifact and a verifier. **Both tools said the round was fine and the book was wrong.**
The state is now derived from each act instead of remembered.

**2. Two verifiers that disagree on the spelling of a legal state.** `scripts/cierra-fase-v98.py` lowercases
the state from the act and compares it against `("cerrado", "falsado", "propuesta_con_ADR")`, so **no phase
containing a `propuesta_con_ADR` can be closed with the tool that exists to close it** — phases 3 (T30)
and 6 (T58, T59). `check-fase.py` declares the opposite spelling. **Neither spelling served both**, and the
canonical one is R51's, which is what the ledger now carries.

## T80 · the four agent items of the 97 handover

| # | item | state | figure |
| ---: | --- | --- | --- |
| 1 | **the translation lotes** | **open, one more done** | 4 remaining → 3; 992 documents measured, 942 above threshold, debt **375,8 h** |
| 3 | **`versatilidad`** | **falsified again** | still **0 of 2**; `creatividad` scores 0,2190 against a ceiling of 0,6000 |
| 4 | **the calibration of the judge** | **`propuesta_con_ADR`** | **0 of 140** executed; no backend listening (ADR 0237 §5) |
| 5 | **route B · a model of another family** | **`propuesta_con_ADR`** | not reopened; the minimum detectable is 31 tasks and one cell does not reach it (R14) |

**Three of the four moved closer to a verdict and none of them moved the figure**, which is the honest
summary of a round that returned its whole budget.

## What this phase does not claim

- **It does not claim the translation is done.** It claims three lotes remain and the debt is measured.
- **It does not claim `versatilidad` is impossible.** It claims seven rounds have scored 0 of 2 and that
  the round does not promise it.
- **It does not fill the blind sheet.** 0 of 20 signed, fourth round (R125).
- **It does not spend the budget.** 0 of 240 generations executed; all returned with their cause (R166).
