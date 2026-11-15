# Errata · the handover of round 96 projected 71.19, and the arithmetic gives 70.91

> **T10 of prompt 97.** Written in phase 1, **before** anything in this round measures the axis.
> Round 97 · 14 November 2026 · base `v4.3.14` (`e243854`).
>
> **R11**: the real percentage is recomputed with evidence, and if a figure goes down it is published.
> **R14**: a falsation is not re-measured without reopening the ADR — and this is not a re-measurement,
> it is the arithmetic of a projection that was never executed.

## 1 · What was published

`docs/operations/traspaso-p96.md` §5, verbatim:

> *"software projected (the axis at 17 of 22): 71,19"*

It is the last line of a handover whose purpose is to hand over a **projection**, and it is the only
number in that document that points at a minor. Everything else in the handover is a measurement or a
debt.

## 2 · What the arithmetic gives

The axis pays `(g / 22 − 0.5) × 0.06 × 100 = (g / 22 − 0.5) × 6` points, over **22** discordant tasks
(R126: the axis declares its resolution).

```bash
$ .venv/Scripts/python.exe -c "print('17/22 ->', round(69.27+(17/22-0.5)*6,4)); \
    print('18/22 ->', round(69.27+(18/22-0.5)*6,4)); print('falta para 70.92:', round(70.92-69.27,4))"
17/22 -> 70.9064
18/22 -> 71.1791
falta para 70.92: 1.65
```

| what | figure | crosses 70.92? |
| --- | ---: | :---: |
| capacity at the opening of round 97 | **69.27** | — |
| the axis at **17 of 22** | **+1.6364 → 70.9064** | **no, short by 0.0136** |
| the axis at **18 of 22** | **+1.9091 → 71.1791** | **yes** |
| what the handover published | 71.19 | yes — **and it does not exist** |

**71.19 belongs to 18 of 22.** At 17 of 22 the round lands **0.0136 below the line**.

## 3 · The price, stated in points

`0.0136` points. Round 96's threshold for calling something a measurement was, in the axis it was
measuring, **30.4 ms of latency** ([ADR 0097](../adr/0097-latency-resolution-ceiling.md)) and **n = 8**
for the capacity axis. **0.0136 is four orders of magnitude below anything this instrument can
resolve** (R126).

That is the whole problem with the promise: it was not a big error. It was an error **smaller than the
instrument's resolution**, in the direction that gets forgiven. A round that lands at 70.9064 and says
"we made it, 71.19 was the projection" would have declared a minor on a number it cannot distinguish
from 70.91.

**If the round had crossed at 17, this errata would be the record of a minor declared on a rounding.**
It did not cross, and that is luck; the errata exists so the next round does not depend on luck.

## 4 · How the error was made, exactly

`69.27 + 1.9091 = 71.1791`, which rounds to **71.18**. The handover published **71.19**. The
difference is `0.01`, one unit in the last digit published — the smallest possible transcription
error, and the one nobody re-derives because it looks like a rounding.

**Two independent things went wrong, and only one of them is arithmetic:**

1. **The arithmetic of the projection is `71.18`, not `71.19`.** One digit.
2. **The `g` attached to it is wrong.** 71.19 corresponds to **18 of 22**; the handover wrote
   **17 of 22** next to it. That is not a rounding: it is the wrong task count carrying the right
   number.

**The second is the one that matters**, because it is the one that would have been inherited. A round
that reads *"17 of 22 gives 71.19"* sets its bar at 17 and **never reaches it** — not by 0.01, but by
an entire task it was told it did not need to win.

## 5 · The correction, which is the criterion of the round

**The closing criterion of round 97 is 18 of 22.** Not 17.

It is written in [`rutas-v97.md`](rutas-v97.md) with its **date** (round 97) and its
**`que_pasa_si_falla`** (route D, the hardware), because **R174** says a software route without those
three fields is not a route but a way of postponing a decision.

## 6 · What this changes, and what it does not

**It does not change the round's question.** The round was going to try to win the axis; it now knows
it has to win **18** of the 22 discordant tasks instead of 17, and it knows that the 18th is the one
the handover said was optional.

**It does change one threshold, upward, which is the only direction the project allows** (R38 is not
lowered, the purchase condition is not lowered, and this criterion is not either). The bar went from
17 to 18 because the arithmetic said so.

**And it does not change the projection's meaning.** A projection is a number with a date attached, not
an inheritance. The next handover writes its projections **with the `g` that produces them**, so that
the two cannot drift apart by one task.

---

*Errata · round 97 · T10 · the projection was 71.18 at 18 of 22, and the round's bar is 18.*
