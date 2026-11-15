# Push cadence · round 97 · one commit and one push per phase

> **R127** ([ADR 0158](../adr/0158-push-cadence.md)) and **R128** ([ADR 0160](../adr/0160-commit-per-phase.md)).
> **R109** and **R110** stay intact: `git push` **is** the gate and `EXIT=0` only counts with the last
> step green.
>
> **Round 97 · 14 November 2026 · base `v4.3.14` (`e243854`).**

## 1 · What the round changes, and what it does not

Round 97 changes **nothing about the cadence**: one commit per ticket (R4), one push per phase, the
gate from a worktree over the commit (R122), and `preflight.sh` before every commit (R127).

**`HECATE_FAST=1` is legitimate locally and `verify.sh` aborts if it runs with `VERIFY_HOOK=1`: the
step it skips is always the one that was needed.**

> **The rule, in the words the gate greps for** (R170.2: a gate literal is not translated — a
> translated search string does not turn a step red, it leaves it **blind**):
>
> **R127 · `HECATE_FAST` prohibido en el push.** `verify.sh` se niega a correr con `VERIFY_HOOK=1` y
> `HECATE_FAST=1` a la vez, así que el atajo no puede colarse en la puerta.

`prohibid` and `hecate_fast` are the two strings step 23 of the gate looks for in this document; they
stay as they are on purpose.

## 2 · The preflight, measured

```text
=== PREFLIGHT (R127) ===
  ✔ ruff check                    153 ms
  ✔ ruff format --check           158 ms
  ✔ cargo fmt --check             769 ms
  ✔ check-rules.py                432 ms
  ✔ check_metrics.py              199 ms
  ✔ audit-tickets.py             1384 ms

preflight en verde en 3465 ms (< 90 s es el criterio de P1)
```

**3.5 s, against a 90 s criterion.** And it was seen failing before it was trusted: a 147-character
line made it red (`PREFLIGHT EN ROJO`), and the tree was restored byte for byte afterwards.

## 3 · The nine phases

| fase | tickets | work | est. h | real h | sha | preflight (ms) |
| --- | ---: | --- | ---: | ---: | --- | ---: |
| **Fase 0** | 8 | baseline, the three facts, the ledger, the rules censused, the seal, the gate tested in red, ADR 0223 | 5 | 0.4 | | 3 465 |
| **Fase 1** | 8 | the axis table, the errata, the closing criterion, `rutas-v97.md`, R174 | 4 | | | |
| **Fase 2** | 12 | the non-destructive composition, the ablation, R172 | 10 | | | |
| **Fase 3** | 10 | the pool with its table, homogeneity, R173 | 8 | | | |
| **Fase 4** | 10 | the two conditions, the blind sheet, the decision elevated | 7 | | | |
| **Fase 5** | 10 | one translation lote, entirely | 9 | | | |
| **Fase 6** | 8 | the four axes, Σ minimum steps, capacity | 5 | | | |
| **Fase 7** | 8 | the cascade, the release decision, the tag | 6 | | | |
| **Fase 8** | 8 | the debt, the rules that govern, the handover | 5 | | | |

**The `sha` of a phase is written AFTER its push** (R129, obligation 5). A sha written before is a sha
invented. The hole has to be **contiguous and at the end**: a phase with no `sha` cannot have a later
phase with one, which is exactly what R128 checks.

**59 estimated hours across the nine headers.** The §7 of the prompt declares 42 h over a factor of
0.20 that does not reproduce from its own headers; both figures are published in the ledger's
`nota_de_horas` rather than choosing the smaller one after seeing the real time.

## 4 · The numbers that travel together

`verify.sh` has **149 steps** at the opening of the round and **152** at the close. The four numbers
are always published as a set, because a step added without renumbering the four is an invented figure
in the output the operator reads:

| | opening | close |
| --- | ---: | ---: |
| local | 149 | **152** |
| with `SKIP_RUST=1` | 144 | **147** |
| with `SKIP_PYTHON=1` | 142 | **145** |
| with both | 137 | **140** |

**The fourth is derived** (`152 − 5 − 7 = 140`) and `count-tests.sh` aborts if `STEP_TOTAL` does not
match the `section` invocations, so the subtraction is no longer written by hand anywhere the gate
reads.

## 5 · What is checked after every push

```bash
bash scripts/gate-worktree.sh --push
```

and then, in the log: **two** occurrences of `HECATE · verificación local`, the last line `[152/152]`,
`TODO EN VERDE`, and `empujando`. Anything else is not a green push, whatever `rc` says — the round
that learned this saw `EXIT_GATE=1` next to a push that had failed.

**Before pushing, always**: `git checkout -- rounds/v97/ledger.json` after confirming the reformat is
whitespace only, and **never a second `git push` while the first is alive** (it doubles the
verification and both write `coverage.xml`).

---

*Round 97 · cadence · one commit per ticket, one push per phase, `HECATE_FAST` forbidden in the push.*
