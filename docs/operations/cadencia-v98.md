# Push cadence · round 98 · one commit and one push per phase

> **R127** ([ADR 0158](../adr/0158-push-cadence.md)) and **R128** ([ADR 0160](../adr/0160-commit-per-phase.md)).
> **R109** and **R110** stay intact: `git push` **is** the gate and `EXIT=0` only counts with the last
> step green.
>
> **Round 98 · 15 November 2026 · base `v4.3.15` (`2a3e7ef`).**

## 1 · What the round changes, and what it does not

Round 98 changes **nothing about the cadence**: one commit per ticket (R4), one push per phase, the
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
  ✔ ruff check                    157 ms
  ✔ ruff format --check           175 ms
  ✔ cargo fmt --check             829 ms
  ✔ check-rules.py                538 ms
  ✔ check_metrics.py              213 ms
  ✔ audit-tickets.py             1777 ms

preflight en verde en 4085 ms (< 90 s es el criterio de P1)
```

**4,1 s, against a 90 s criterion.** And it was seen failing before it was trusted: **twice**. The
first red was `ruff format` on the two generators of phase 0; the second was the same check after a
`replace` that reformatted a docstring. The tree was restored and `preflight` went green in 4,7 s.

## 3 · The ten phases

| fase | tickets | work | est. h | real h | sha | preflight (ms) |
| --- | ---: | --- | ---: | ---: | --- | ---: |
| **Fase 0** | 8 | baseline, the three facts derived, the ledger, the rules censused, the seal broken on purpose, the counter tested, ADR 0229 | 5 | 0.48 | `d4648f8` | 4 085 |
| **Fase 1** | 8 | H1 · the cost with its scope **and its unit**, the erratum, `margenes-v98.json`, R176 at step 153 | 6 | | | |
| **Fase 2** | 12 | H2 · from 3 destroyed to ≤1, the new preservation rule, R175 | 8 | | | |
| **Fase 3** | 10 | the conditional activation in the binary, three end-to-end tests, 60 generations | 10 | | | |
| **Fase 4** | 8 | H3 · the language by vocabulary, its threshold, one lote | 6 | | | |
| **Fase 5** | 8 | `creatividad` · a person's signature or retirement **without raising the coverage**, R178 | 5 | | | |
| **Fase 6** | 8 | the routes and the judge's calibration, 140 generations | 6 | | | |
| **Fase 7** | 8 | the four axes and the capacity | 5 | | | |
| **Fase 8** | 8 | the cascade, the release decision, the tag | 6 | | | |
| **Fase 9** | 6 | the debt, the rules that govern, the handover | 4 | | | |

**The `sha` of a phase is written AFTER its push** (R129, obligation 5). A sha written before is a sha
invented. The hole has to be **contiguous and at the end**: a phase with no `sha` cannot have a later
phase with one, which is exactly what R128 checks.

## 4 · What round 97's cadence taught, and round 98 inherits

| what happened in 97 | what round 98 does |
| --- | --- |
| six phases closed with no `sha` in the ledger, and `check-constancia.py` said so | `scripts/cierra-fase-v98.py` **derives** the sha from the commit subject (`v98-f<N>`) and the hours from git's clock |
| the eight tickets of phase 7 stayed `abierto` inside a phase already `cerrado` | the closer **reads the acta** and marks the tickets, and **refuses** to close a phase whose acta is missing |
| `git push` goes from the **main tree** while `gate-worktree.sh --verify` runs in the worktree | **nothing is written while the gate runs**: the pre-push hook verifies the main tree, and writing during it corrupts the green |
| the tag went on the **phase-7** commit, one before the round's last | round 98 tags at the commit that closes **phase 9**, and `tag-guard.sh` keeps the published one where it is |

## 5 · The gate, in the numbers it has to keep

| what | round 97 closed at | round 98 opens at | round 98 closes at |
| --- | ---: | ---: | ---: |
| `verify_steps` | **152** | **152** | **156** |
| without Rust | 147 | 147 | **151** |
| without Python | 145 | 145 | **149** |
| with neither | 140 | 140 | **144** |

**The four travel together.** Adding a step without renumbering all four is a figure invented in the
output the operator reads, and `count-tests.sh` aborts if `STEP_TOTAL` does not match the `section`
invocations.

**Round 98 adds four steps, one per new rule**: R175 (step **153**), R176 (**154**), R177 (**155**),
R178 (**156**). None is added to check a step; each has its flag, its red and its artifact.

---

*Cadence · round 98 · 15 November 2026 · 10 phases · 152 → 156 · `HECATE_FAST` prohibido en el push.*
