# ADR 0220 · The purchase condition and the release condition are two conditions

- **Estado:** Aceptado
- **Fecha:** 2026-11-14
- **Ronda:** 96 · phase 5 (T53–T62)
- **Reglas:** R38 (no minor below +2,00), R41 (hardware parked by policy), R10 (blocked hardware is
  documented, never simulated), R25 (at most fifteen open items), R123, R147 (the ceiling is
  recomputed), R148 (hardware is decided with this round's figure), R150 (an unwired lever is debt
  with a price), R171 (new)
- **Relacionado:** [0061](0061-hardware-deferred.md) (the two conditions), [0159](0159-release-decision.md)
  (where 68,92 and 70,92 come from), [0215](0215-el-hardware-no-se-compra.md) (round 95 said no),
  [0188](0188-hardware-recheck.md) (the recheck), [0219](0219-publishing-in-english.md) (R170)

## 1 · What this round found, and nobody had written down

The project has spent **five rounds** trying to climb to **80 %** of capacity. That is the first
part of condition A of ADR 0061, and it is the gate for *buying hardware*. But **R38 only asks for
70,92**. The two numbers had never been placed in the same table, so the purchase looked impossible
when in fact:

| condition | asks | today | with the purchase | crosses? |
| --- | ---: | ---: | ---: | :---: |
| **release** (R38) | 70,92 | 69,27 | **72,6033** | **yes**, with 1,6833 of slack |
| **purchase** (ADR 0061 A.1) | 80,00 | 69,27 | **72,6033** | **no**, 7,3967 short |

**The purchase crosses the release and does not cross the purchase condition.** Those are the two
figures, and the sentence has to be written exactly like that (R171.3).

## 2 · Why this is a defect and not a nuance

A single gate cannot answer two different questions. "Is the software ready for a minor?" and "is
the software so optimised that more CPU is the only thing left?" are not the same question, and
using the second as a proxy for the first has a specific cost: it converts a **decision** into a
**wait**.

The wait has a measured price. Five rounds, of which four moved the *instrument* and one moved the
*system* (round 92, +4,77). Meanwhile `nodos_fisicos` sat at **0,3333** worth **3,3333 points for
360 USD**, and the software levers with a valid instrument add up to **0,335** against the **1,65**
that are missing. The software route is not blocked by effort; it is blocked by arithmetic.

## 3 · The decision

**Publish both conditions together and elevate the decision. Do not take it.**

1. **`examples/dos-condiciones-v96.json`** carries both rows, the projected capacity with the
   purchase, the cost per point, and what the purchase does **not** unlock.
2. **The purchase condition is not lowered.** `CONDICION_DE_COMPRA = 80.0` and
   `OBJETIVO_DEL_RELEASE = 70.92` live in `check-rules.py`, not in the artifact being checked, so
   that "making the purchase fit" by moving the post office is a red step and not a quiet edit.
   That is R171.4 and it is the same rule R38 already imposes on the release.
3. **`quien_decide` names the titular.** Condition B of ADR 0061 says the purchase is an explicit act
   of the owner, not of the code. This round gives him the two figures; it does not recommend buying
   or not buying.
4. **What the purchase does not unlock is published with its figure**: ARM64 has never been
   compiled, the Docker lab has never been run, and the 10,73 points to 80 % are software, not
   money.

## 4 · The software route, projected and labelled as projected

If the tissue won the discordant tasks, the axis would pay:

| k of 22 | estado | Δ points | significant |
| ---: | ---: | ---: | :---: |
| **11 (today)** | 0,5000 | **0,00** | no |
| 15 | 0,6818 | +1,0909 | no |
| **17** | 0,7727 | **+1,6362** | **yes** (`p = 0,0169`) |
| 20 | 0,9091 | +2,4545 | yes |
| 22 | 1,0000 | **+3,0000** | yes |

**The axis has 22 discordant tasks, not 140.** It compares the tasks where the tissue and the router
give different answers; today it wins 11 and loses 11. `83 of 140` is the binomial threshold for a
different `n` — the size of the bank, not of the pairs the axis compares. The derivation is in
`docs/operations/desacuerdo-p96.md` §1, written before this phase measured anything.

**And phase 2 falsified the premise.** Five aggregation strategies were measured; none beat the
router (`seleccion` +0, `consenso_numerico` +0, `consenso_textual` +0, `union_corroborada` −11,
`fusion_conclusion` −7). With no positive net the mechanism is not wired (R164), so the axis stays
at **0,5000** and the projection stays a projection.

## 5 · The ceiling

| round | ceiling |
| --- | ---: |
| 95 | 30,73 |
| **96** | **30,73** |
| delta | **+0,00** |

**It does not move, and `+0,00` is not good news.** The capacity opens and closes at 69,27 because
nothing was wired. A ceiling that does not fall is a ceiling that has not been collected.

## 6 · What is not done

- **No hardware is bought.** 360 USD, 108 USD per point.
- **Condition A is not lowered** to make the purchase fit (R171.4).
- **No software lever is wired** without a positive net on the whole bank (R164).
- **The blind sheet of `creatividad` is not filled in.** It is emitted, sealed and left empty; the
  label is a person's (R125).
- **No dated document is rewritten**; `techo-v95.md` is marked `superado_por`.

## 7 · How it is verified

```bash
.venv/Scripts/python.exe scripts/hardware-v96.py          # regenerates the three artifacts
.venv/Scripts/python.exe scripts/check-rules.py --solo-dos-condiciones   # step 149
.venv/Scripts/python.exe scripts/rojo-reglas-v96.py      # the eight reds
```

The reds demonstrated: lowering the purchase condition to 72,60 · publishing only the purchase row ·
removing the sentence with the two figures. All three go red; all three restore.

**The four figures travel together: 149 / 144 / 142 / 137.**
