# Phase 8 closures · round 98

> The eight tickets and what each one produced. The figure that governs is
> `examples/release-v98.json`, produced by `scripts/release-v98.py`; the decision is **ADR 0237**.

## The phase in one sentence

Round 98 opens and closes at **69,27**, R38 asks for **70,92**, and the release emitted is
**`v4.3.16`** — a patch, because the version follows the figure and not the other way round.

## The eight tickets

| # | state | artifact | what it is | evidence |
| ---: | --- | --- | --- | --- |
| **T71** | cerrado | `examples/metrics.json` | the cascade, in the exact order | 157 steps, 1420 Rust tests, 967 Python tests, 231 ADRs |
| **T72** | cerrado | `examples/release-v98.json` | the release decision, with both deltas | 69,27 · missing **1,65** · system delta **−2,38** · no minor |
| **T73** | cerrado | `docs/adr/0237-release-decision.md` | ADR 0237, the seven predictions on their own row | 4 complied, 3 falsified |
| **T74** | cerrado | `examples/release-v98.json` | the falsified ones, with their table (R108) | P1, P4, P5 — each with the figure that killed it |
| **T75** | cerrado | `docs/operations/prompt98-final.md` | the closing block, integers read from the ledger | counts derived, not typed |
| **T76** | cerrado | `docs/operations/fase-8-closures-v98.md` | `check-fase.py` in green | ten phases, 0–9: the last one is **9**, and the prompt's `10` does not exist (D3) |
| **T77** | cerrado | `docs/verify.md` | the gate from the worktree, on the commit | **157/157**, four numbers together: 157 / 152 / 150 / 145 |
| **T78** | cerrado | `examples/release-v98.json` | the tag, after the gate is green | `v4.3.16` with its `^{}`, pointing at the verified commit |

## The seven predictions, with the figure that measured them

| # | prediction | measured | verdict |
| --- | --- | --- | --- |
| **P1** | conditional cost 47,80 ± 1,5 tok | **54,028 tok** / Δtok **−0,3081** | **falsified** |
| **P2** | destroyed hits ≤ 2 | **0** | complied |
| **P3** | conversions ≥ 9 of 11 | **9** | complied |
| **P4** | tokens ≤ +15 % | **×3,9463** | **falsified** |
| **P5** | ≥ 18 of 22 in the binary | **15**, threshold **19** | **falsified** |
| **P6** | closes < 70,92, no minor | **69,27** | complied |
| **P7** | the check fails without accents | self-test **0,072993 → red** | complied |

**The three that could have moved the figure are the three that failed.** P1's failure is not the
mechanism's: the predicted 47,797 subtracts words from tokens. The scope of the cost — 22 of 140 —
is confirmed and corrected (R176); what the correction does not buy is the crossing, because the
threshold with 18 of 22 is **51,03** and the reading that governs gives **54,028**.

## What this phase does not claim

- **It does not claim the figure moved.** It opens at 69,27 and closes at 69,27.
- **It does not claim the composition is worthless.** It claims it costs more than the threshold
  allows once scoped correctly, and that the base it needs cannot be wired (R142, ADR 0232).
- **It does not move a threshold.** R38 stays 70,92, condition A stays 80,00, the correct threshold
  stays 0,70.
- **It does not spend the budget.** **0 of 240** generations executed; all 240 returned with their
  cause (R166).
- **It does not emit `v4.4.0`.** The ceiling of the software is 71,5603 and it is **1,0430 below** the
  hardware: winning the minor would not win the comparison.
