# Round 102 · the cadence: one commit per ticket, one push per phase

**Why this document exists, and why it is created before the last phase and not after.** `R128` reads
the cadence document of the **current round**, falling back to `cadencia-v89.md` only when the current
one does not exist. The fallback is not a kindness: in round 101 the document was missing, the gate
fell back to round 89's six rows, the round had **seven** phases, and step 106 refused the push. The
missing row was phase 6. This file exists so that the fallback is never used again.

**The `**Fase N**` labels are kept in Spanish on purpose.** `check-rules.py` greps the lowered text for
`| **fase {id}` to find one row per phase. Translating the label to `**Phase N**` would leave the step
**blind** while still printing green — the defect R159 exists to catch. The labels are data, not prose,
and R170 does not translate the keys a gate reads.

## The seven phases, with their times

| phase | tickets | work | est. h | real h | sha | preflight (ms) |
| --- | ---: | --- | ---: | ---: | --- | ---: |
| **Fase 0** | 14 | publish two rounds, publish the branch state, the baseline and the sealed predictions | 12,0 | — | pending | 5 515 |
| **Fase 1** | 16 | the 0,08 of weight with a retired judge, re-measured live | 16,0 | — | pending | — |
| **Fase 2** | 14 | the fire rate and the threshold, with the curve | 14,0 | — | pending | — |
| **Fase 3** | 12 | the five rules with their red, and the retired axis | 8,0 | — | pending | — |
| **Fase 4** | 12 | the close and the release decided by arithmetic | 8,0 | — | pending | — |

**A dash is not a zero.** `real h` is empty until the phase closes, and `sha` is `pending` until its
push is confirmed with `git ls-remote`. R128 tolerates a closed phase without a sha only when the gap
is **contiguous and at the end**, which is the case here while the round is open.

## The five phases and what each one owes the next

| phase | closes when | hands to the next |
| --- | --- | --- |
| 0 | `git ls-remote origin main` returns the same hash as `HEAD`, and the log ends at `[176/176]` | a published `main`, a measured branch and a sealed set of predictions |
| 1 | the ECE of the holdout is published with its `n` and its interval, and the sign of the sum is published whatever it is | the decision to rewire the two items, or not, with a date |
| 2 | the three fire rates and the waste exist with their denominators, and the curve is a table | the threshold proposal, with its four fields, to the 102-BIS |
| 3 | the five flags exist, the five reds are demonstrated and the ceiling is republished | `docs/verify.md` with five new rows and the four numbers renumbered in one commit |
| 4 | the release is decided by the arithmetic and the handover has an owner per row | the first sentence of prompt 103, generated from the ledger |

## The preflight, with its command and its figure

`bash scripts/preflight.sh` — **5 515 ms** on round 102's clean tree, against the criterion of **under
90 seconds** that P1 of the baseline fixes. It runs seven checks: `ruff check`,
`ruff format --check`, `cargo fmt --check`, `check-rules.py`, `check_metrics.py`,
`audit-tickets.py` and the constancy of the second book.

## The rule that changes the cadence, not the content

Round 88 split the rhythm in two (R127, ADR 0158): **one commit per ticket, one push per phase.** The
commit stays atomic because a ticket that is two commits cannot be reverted as one. The push is per
phase because the gate costs 35 to 40 minutes and running it once per ticket is 25 to 45 hours per
round.

**`HECATE_FAST` is prohibited in the push.** `HECATE_FAST=1` is legitimate locally, and `verify.sh`
aborts when it is combined with `VERIFY_HOOK=1`, because the step it skips is always the one that was
needed. R127 is the rule; the prohibition is not a preference.

`hecate_fast` and `prohibid` are the two tokens this document has to carry for step 106, and they sit
in this sentence on purpose: `check-rules.py` greps the lowered text for them, and a document that
proves the point in good English without the tokens would leave the step **blind while printing
green**. The Spanish `prohibid` is kept as a token, not as prose — R170 translates the repository, and
it does not translate the literals a gate reads.

## The two things this round adds to the cadence

1. **The tree must be clean for the hook to run at all.** The `pre-push` hook verifies the **working
   tree**, so any file written while `verify.sh` is running makes the gate verify content that does
   not travel in the push. In this round that meant reading only for forty minutes rather than writing
   during the gate — and it is the reason the census for a new `.md` is measured **after** the last
   document and **before** the push, not before the document exists.
2. **A new `.md` needs its census in the same commit.** `R180` counts with `git ls-files`, so a
   document that enters the repository without `scripts/alcance-idioma-v99.py --mide` turns step 158
   red — which is what rejected this round's first push and cost a full gate run.
