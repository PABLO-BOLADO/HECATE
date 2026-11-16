# The rules, and how many actually govern · round 98

> Ticket **T82** of prompt 98 (**R145**: a rule that does not govern is executed or retired).
> **Round 98 · 16 November 2026 · `v4.3.16`.** Every number below is produced by a command; none is
> written by hand. That is round 87's lesson, where a field that was published and never read left the
> figure high.

> **Two words stay Spanish on purpose: `declaradas` and `gobiernan`.** They are not prose — R145 greps
> for them, and a translated search string does not turn the step red, it leaves it **blind** (R170.2).

## 1 · The count

| what | round 97 | **round 98** | where it comes from |
| --- | ---: | ---: | --- |
| ceiling of the numbering | 174 | **179** | `R[0-9]+` in `.github/copilot-instructions.md` |
| rules **named** for an agent | 50 | **50** | distinct `R<number>` in the same file |
| `^COMPROBACIONES_*` tuples implemented | 124 | **129** | `Select-String '^COMPROBACIONES' scripts/check-rules.py` |
| `"--solo-` strings in the file | 123 | **128** | `Select-String '"--solo-' scripts/check-rules.py` |
| gate invocations through `regla_con_hueco` | 53 | **58** | `Select-String 'regla_con_hueco ' scripts/verify.sh` |
| rules named **and** traced in `check-rules.py` | — | **43 of 50** | grep each identifier |

**The five rules added this round (R175–R179) are not declared, they govern**: each has its flag, its
step in the gate and its demonstrated red. `R175` → step 154, `R176` → 153, `R178` → 156,
`R179` → 157, and `R177` → 155.

**And the check count and the rule count measure different things.** 129 implemented checks against
50 named rules is not 79 ungoverned rules: several rules carry more than one check, and several
checks govern a rule that is expressed once. Adding the two numbers and calling the difference a gap
would be the arithmetic error this project publishes errata for (R98).

## 2 · The seven rules without a literal trace, one by one

43 of the 50 identifiers appear in `check-rules.py` by name. The other seven are **not** ungoverned;
six of them are governed somewhere the grep for the number does not reach, and **one is governed
nowhere**:

| rule | governed by | how it was verified |
| --- | --- | --- |
| **R25** · at most fifteen open | `COMPROBACIONES_BACKLOG` (`reglas 25-27 · backlog gestionado`) | the block reads the backlog file and fails above 15 |
| **R26** · a ticket without an owner does not exist | the same block | fails on open rows without owner, date or criteria |
| **R27** · what is abandoned is documented with an ADR | the same block | fails on removed tickets without an ADR |
| **R29** · zero orphans | `COMPROBACIONES_HUERFANOS` (`regla 29 · cero tickets huerfanos`) | runs `scripts/audit-tickets.py` over the inventory |
| **R110** · `EXIT=0` only counts with the last step green | `scripts/verify.sh` | the gate refuses to end green if the step count does not match |
| **R109** · `git push` is the gate | the `pre-push` hook installed by `scripts/install-hooks.sh` | the hook runs `verify.sh` and aborts the push if it fails |
| **R28** · the release is emitted with the backlog managed | **nothing** | `git grep -n 'R28\b' -- scripts tests crates python` returns **0** |

## 3 · R28, which existed and did not govern

**`R28` is a rule that an agent reads and no check enforces.** It is the rule that stops a release
being emitted with a broken backlog — and until this round the only thing enforcing it was that
nobody had tried.

Per **R145** it is executed or retired. **It is executed**, for a reason that is not convenience: it
is the only rule that ties the **release decision** to the **backlog state**, and a release decision
that does not cite the backlog is exactly the "74 closed · 4 falsified" error of round 97, where the
closing block and the ledger disagreed and nothing went red.

The check requires the round's decision artifact to publish the backlog state — open tickets with an
owner, orphans and the ceiling — and fails when the artifact is silent or when there are orphans. The
artifact published by `scripts/decision-v98.py` already carries `backlog`; what was missing is a rule
that **reads** it (R159: an artifact that exists and is not read has measured nothing).

## 4 · What this document does not claim

- **It does not claim 179 rules govern.** 179 is the ceiling of a numbering that has holes on
  purpose (`0030`, `0038`, `0039` and `0041` were reserved and never used).
- **It does not claim a rule is a check.** The mapping is many-to-many and the table in §2 is the
  whole of what was verified: seven identifiers, one by one.
- **It does not retire anything.** R28 could have been retired; retiring it would have deleted the
  only sentence that connects a release to its backlog, which is cheaper than implementing it and is
  precisely the move R145 exists to make visible.
