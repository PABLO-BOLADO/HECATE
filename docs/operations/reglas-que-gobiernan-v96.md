# The rules, and how many actually govern · round 96

> Ticket T83 of prompt 96 (**R145**: a rule that does not govern is executed or retired).
> **Round 96 · 14 November 2026.** Every number in this table is counted by a command, none is written
> by hand: that is round 87's lesson, where a field that was published and never read left the figure
> high.

> **Two words stay Spanish on purpose: `declaradas` and `gobiernan`.** They are not prose — R145 greps
> for them, and a translated search string does not turn the step red, it leaves it **blind** (R170.2).
> The same reason keeps the five R51 headings in Spanish inside an English ADR.

## 1 · The count

| what | how many | where it comes from |
| --- | ---: | --- |
| rules **declaradas** (R0–**R171**) | **171** | §4 of prompt 96 and `.github/copilot-instructions.md` |
| `COMPROBACIONES_*` tuples implemented | **121** | `grep -cE "^COMPROBACIONES" scripts/check-rules.py` |
| `--solo-*` flags, runnable one at a time | **120** | `grep -cE '"--solo-' scripts/check-rules.py` |
| **gate invocations** (`regla_con_hueco`) | **50** | `grep -c "regla_con_hueco " scripts/verify.sh` |
| **green today** | **50 of 50** | `python scripts/todas-las-reglas-v96.py` |

**50 rules govern for real**: they have a check the gate executes and that knows how to fail.

## 2 · What round 96 adds, and it runs

The four new rules **are not declared: they govern**. Each has its flag, its step in the gate and its
demonstrated red.

| rule | step | flag | red that demonstrates it |
| --- | ---: | --- | --- |
| **R168** · a margin carries its unit | **146** | `--solo-margen-con-unidad` | `tareas_compuestas_resueltas.margen_puntos = 3,9836` |
| **R169** · the ablation names the mechanism | **147** | `--solo-ablacion-nombrada` | `causa_nombrada = 'no aplica'` · and lowering the threshold to 0,60 |
| **R170** · the repo in English, without changing figures | **148** | `--solo-idioma-ingles` | Spanish prose **with** accents and **without** them · a lote with 193 where there were 194 |
| **R171** · the two conditions, together | **149** | `--solo-dos-condiciones` | lowering the purchase to 72,60 · publishing only one row · removing the sentence |

**Eight reds demonstrated and restored** in `scripts/rojo-reglas-v96.py`. A check that has not been
seen failing is not a check (R1), and this round applied that to the checks it wrote itself: **R170's
red found that the check only looked at accents**, so a Spanish sentence written without them passed
green — which is exactly the state a half-finished translation sits in.

## 3 · The ones that do not govern, and it is not a defect

Of the 171 declared, **121 have an implementation and 50 are executed by the gate**. The rest are not
rules left undone: they are **prose rules**, satisfied by construction or impossible to automate
without a person.

| class | example | why it is not automated |
| --- | --- | --- |
| **declarative** | R0 (objective set in fire), R82 (superiority is by construction) | they are a definition, not a check: they are read |
| **human criterion** | R125 (the system does not set the human label) | checking it would require setting it, which is what it forbids |
| **arithmetic already executed** | R133 (the condition is derived by running the formula) | the artifact runs it, not a `grep` |
| **a cap the gate already imposes** | R25 (at most fifteen open) | `--solo-backlog` checks it, at 9 of 15 |

## 4 · The counter, tested in both directions

Step **23** of the gate (`check-rules.py` with no flag) runs the twelve basic checks, and the 50 flags
are dispatched one at a time. Both were tested this round:

1. **Adding a check raises the number.** R168–R171 were added one at a time and the count went from
   **46** to **50** invocations and from **147** to **149** steps.
2. **The number cannot rise without the gate.** `count-tests.sh` aborts if `STEP_TOTAL` does not match
   the `section` invocations, so a new flag without its `section` does not compile the figure: it
   breaks it.

**The four figures travel together: 149 / 144 / 142 / 137.**

## 5 · The defect this document found in R145 itself

R145 read `docs/operations/reglas-que-gobiernan-v91.md` **by name**. Round 96 published its own —
this file — with 171 rules and 50 governing, and **the gate kept validating round 91's count**: an
artifact that exists and is not read has measured nothing (R159), and the one not being read was the
one from the round that was writing it. It now picks the **newest** by round number, which is what
`check-fase.py` already does with the phase records, and `reglas-que-gobiernan-v93.md` is marked
`superado_por`.

## 6 · How it is reproduced

```bash
grep -cE "^COMPROBACIONES" scripts/check-rules.py     # 121
grep -cE '"--solo-' scripts/check-rules.py            # 120
grep -c "regla_con_hueco " scripts/verify.sh          # 50
python scripts/todas-las-reglas-v96.py                # 50/50 green
python scripts/rojo-reglas-v96.py                     # the 8 reds
```
