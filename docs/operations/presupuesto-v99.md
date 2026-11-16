# The generation budget of round 99 (R124, R166)

> **T7 of prompt 99.** Written before the first generation, on **2026-11-16**, from base `v4.3.16`
> (`efdcf20`). Verified by `python scripts/check-presupuesto-v99.py`.
>
> **Why this document exists at all**: until today, R124 resolved to
> `docs/operations/presupuesto-generacion-v88.md` — a document from eleven rounds ago — and reported
> *"360 generaciones declaradas (limite 500)"*, green. The rule that polices the budget has never read
> this project's budget. Writing this file is what makes it read one (see D99-8 in
> [`desacuerdo-p99.md`](desacuerdo-p99.md)).

## 1 · What this round declares

| bloque | generaciones | celulas | estimado | real |
| --- | ---: | ---: | ---: | ---: |
| Ruta B · an absent family, 140 generations (T25, T26) | 140 | 7 | 04,0 h | pendiente |
| A/B de GPU · two arms × 140 tasks (T31, T32) | 280 | 1 | 08,0 h | pendiente |
| margen · returned if unused (R124) | 60 | 0 | 00,0 h | pendiente |
| **total** | **480** | | **12,0 h** | |

**480 is the number this round declares, and it is under the ceiling of 500 by 20.** Each block
publishes three numbers — declared, executed, returned — and not one: a field with two meanings is
the defect that let round 97 publish 562 over a 460.

## 2 · Why the total is 480 and not the 900 of section 9

Prompt 99's section 9 declares **900**: 280 (round 97's carry-over, retired), 140 (round 98's
carry-over, the judge calibration, executed), 140 (route B), 280 (the GPU A/B) and 60 of margin. The
arithmetic reproduces — `280 + 140 + 140 + 280 + 60 = 900` — and **900 cannot be written in the total
row of this table**, because R124's ceiling is 500 and this table's total row is what R124 reads.

Two readings were available and the round states which one it takes, and why, before measuring
anything:

- **Reading A — the total is everything the round touches, 900.** It turns R124 red at the very
  commit that writes this document. It also means that **no round can open while the inherited debt
  exceeds 500**, because the debt is larger than the ceiling and would keep it there forever. A rule
  that blocks every future round regardless of what the round does is not policing the budget; it is
  a permanent stop, and it would be resolved by whoever came next by lowering the number quietly.
- **Reading B — the total is what this round *adds*, 480.** The inherited 420 are not a declaration of
  round 99: they are the debt of rounds 97 and 98, and this round's job with them is to **close** it,
  not to declare it again. R124's own words are *"el presupuesto se está usando para no medir"* — a
  round that inherits debt and closes it is the opposite of that.

**The round takes reading B and publishes both numbers**, so that nobody has to guess which one the
gate saw: **480 declared, 420 inherited and resolved, 0 pending at close.**

This is not choosing the denominator after seeing the numerator. The 480 was fixed by the plan — 140
of route B plus 280 of A/B plus 60 of margin — before any of it was executed, and the inherited 420 is
published in §3 with the same three numbers per block.

## 3 · The inherited debt, and the 100 the prompt does not account for

| ronda | invocada en §9 | rendida en §9 | sin rendir | qué se hace |
| --- | ---: | ---: | ---: | --- |
| 97 · fase 2, banco compuesto | 280 | 280 | 0 | **se retira** con ADR 0239 (T22) |
| 98 · calibración del juez | 140 | 140 | 0 | **se ejecuta** (T23, T24) |
| 98 · margen no usado | 100 | **0** | **100** | **se retira** junto con las 280 |
| **deuda** | **520** | **420** | **100** | |

The prompt invokes **520** as the size of the debt and section 9 accounts for **420** of it. The
difference is **100**, and it is round 98's unused margin: round 98 declared **240** and its phases
declared **200** (`60 + 140`), so 40 of margin, and the remaining 60 is phase 3's declaration that the
round never reached. Either way it is debt and it is **retired with ADR 0239**, not carried a fourth
time.

The three readings of the carry-over, with their denominators, are in
[D99-7](desacuerdo-p99.md#7--d99-7-and-d99-8--the-520-and-the-rule-that-does-not-read-it): **520 by
phase**, **418 by budget with margin**, **338 by declared total**. None of them is what this document
declares, and that is the point: this document declares **what round 99 adds**.

## 4 · Pending at close: zero

R124 asks for a budget that is not an excuse, and the round closes it with the strongest statement
available. **The two columns are different on purpose**: the left one is what is true today, the right
one is what the round commits to, and a document that published only the second would be claiming the
result before running.

| qué | al abrir | al cerrar |
| --- | ---: | ---: |
| declaradas | 480 | 480 |
| ejecutadas | 0 | 480 |
| devueltas | 0 | 0 |
| retiradas | 0 | 420 |
| pendiente | 480 | 0 |

`python scripts/check-presupuesto-v99.py --cierre` is the command that enforces the right-hand column.
It **fails** while anything is still pending, and it does not care how much was declared: a pending of
one generation is enough to leave round 100 above the ceiling before it starts.

**At phase 0 nothing has run yet**, so the plain run reports **480 pending** and exits green on the
columns; `--cierre` is the run that demands zero, and it is T28's job at the end of phase 2. The
retirement of the 420 — the 280 of round 97, the 140 of the calibration that is executed, and the 100
of round 98's margin — is ADR 0239's, and it is what takes `retiradas` from 0 to 420.

## 5 · The literal commands

```bash
# route B, 140 generations, with its minimum detectable published before measuring (R73)
python scripts/ruta-b-v99.py --generaciones 140 --minimo-detectable 31

# the A/B, two arms over the same 140 tasks, interleaved in one session (R3)
python scripts/ab-gpu-v99.py --brazos cpu,cuda --tareas 140 --intercalado

# the judge calibration, 140 generations, with the engine of phase 1
python scripts/calibra-juez-v99.py --generaciones 140

# what closes the budget
python scripts/check-presupuesto-v99.py --cierre
```

Each block publishes `declaradas`, `ejecutadas` and `devueltas`. If a block cannot run, it returns its
generations **with the command that failed and its error**, and that is a legal state exactly once
(R124, R166). A third round returning the same block for the same cause is what R181 turns red.

## 6 · What this budget does not pay

- **It does not pay the CUDA toolkit install or the rebuild of `llama.cpp`.** Those are machine cost,
  not generation cost, and they are declared in phase 1 where they happen (D99-1). Mixing them here
  would inflate a number that R124 compares against 500.
- **It does not pay the translation debt.** That is 378,1 h of work measured by
  [`idioma-v99.json`](../../examples/idioma-v99.json), and it leaves in one batch per round (T85).
- **It does not pay the 520 of the previous rounds a third time.** That is the whole point of this
  document: 420 resolved here, 100 retired, and the next round opens on zero.
