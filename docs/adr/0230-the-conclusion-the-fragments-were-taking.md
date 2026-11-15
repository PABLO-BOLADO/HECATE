# ADR 0230 · The conclusion the foreign fragments were taking

- **Status:** Accepted
- **Date:** 2026-11-15
- **Round:** 98 (phase 2, T17–T28)
- **Rules:** R95, R106, R138, R164, R169, R172, R175, R176
- **Supersedes:** the figure *"loses 3 of 11"* of round 97's ADR 0228 **as a property of the rule**.
  The measurement was right; what was wrong was the composition, and it is fixed here.

## 1 · What the round was asked to do, and what it found

The prompt asked to lower the destroyed hits from **3 to 2** so that `18 of 22` would cross 70,92.
Phase 1 measured the cost correctly (**54,028 tokens**, not 47,797) and showed that **18 of 22 does
not cross**: `g = 19` is the number. Phase 2 was then asked for something different — and found
that **the destruction is not a cost, it is a placement defect**, and that it can go to **zero**.

| what | before (round 97) | after (this ADR) |
| --- | ---: | ---: |
| destroyed | **3** of 11 | **0** of 11 |
| created (converted from the router) | **9** of 11 | **9** of 11 |
| hits over the 22 | 17 | **20** |
| axis delta | +1,6364 | **+2,4545** |
| tokens, conditional route | 54,028 | **54,103** |
| tokens delta | −0,3081 | **−0,3092** |
| **net** | +1,3283 → 70,5983 | **+2,1453 → 71,4153** |

**And it crosses**: 71,4153 is 0,4953 above 70,92. It is the first figure in eleven rounds that
crosses R38 without buying hardware.

## 2 · The mechanism, named

`preservacion_sin_descarte` places the foreign fragments **before** the base and its own docstring
says it does so *"para que el juez lea su conclusion"* — assuming the judge reads **the last
figure**. The judge does not read the last figure. `correccion.respuesta_final()` reads the last
number **affirmed** (`es`, `son`, `da`, `resulta`, `queda`, `total`, `=`). The foreign fragments are
arithmetic claims of exactly that shape, so **they take the affirmation slot**, and the base's bare
trailing number is never read. Three tasks, with their texts:

| task | the base said | the composition said | the judge read |
| --- | --- | --- | ---: |
| `m02` | `42` | `7 por 6 es 1.17.` · `7 dividido por 6 es 1.1667.` · `42` | **1,1667** |
| `h09` | `56` | `7 por 8 es 0.875.` · `7 ÷ 8 = 0.875` · `56` | **0,875** |
| `r07` | `25` | nine steps up to `64 = 8^2` · `25` | **8** |

**The right answer was still in the text, at the end, and the reader stopped before reaching it.**
That is why the fix deletes nothing: it makes the base's conclusion readable.

## 3 · The rule: `preservacion_con_marcador`

If the base's conclusion stops being the last thing the reader understands, the composition
**declares that conclusion at the end in the form the reader recognises** (`respuesta: <figure>`),
which is the judge's first rule (explicit markers). The figure is extracted from the base's own
text (`respuesta_final(base)`), so the rule **cannot read the reference** and cannot become an
oracle (R96).

Two modes were declared before measuring, and the loser is published:

| mode | what it does | destroyed | created | tokens | capacity |
| --- | --- | ---: | ---: | ---: | ---: |
| `marcar` | declares the base's conclusion | **0** | 9 | 54,103 | **71,4153** |
| `base_sola` | does not compose: returns the base (R175) | **0** | 9 | 53,106 | 71,4309 |
| `sin_descarte` (ablation) | nothing: loses it | 3 | 9 | 54,028 | 70,5983 |
**The tie is broken by mechanism, not by 0,0156 points.** The two rules that preserve differ by
less than one step of the axis (0,2727 points), so the difference is **not resolvable** (R126), and
the one that governs is the one that **keeps composing** (R95, R101): `base_sola` preserves by
*withdrawing* the composition on the three tasks it cannot read, which is a regression in coverage
paid to fix a reading defect.

## 4 · The negative control, which is what makes this a finding

The same rule with a marker the judge **does not** recognise (`conclusion final:`) reproduces the
round 97 numbers **exactly**: 3 destroyed, 9 created, 17 of 22, 70,5966. Verified by the generator,
which **aborts** if it does not. So the gain is not "more text" and not "a longer answer": it is
that the reader can read the conclusion the base already gave.

## 5 · The ablation (R106, R169)

What is switched off is **the rule**, leaving `preservacion_sin_descarte` in place: 17 of 22 and
70,5983. The mechanism is named, so the verdict names it — the conversion does **not** come from
the fragments (they were already there and they were what broke it); it comes from **stating the
conclusion**.

## 6 · What this does not settle

- **It does not wire anything.** R164 wants the whole-bank net in the binary and R151 three
  end-to-end tests; phase 3, 60 generations, with P5 as the gate.
- **It does not claim the axis is measurable.** 20 of 22 with `p = 0,000121` is still a figure
  over the 22 discordant tasks; the resolution of the axis is unchanged and R126 still applies.
- **It does not move R38, condition A, or the criterion of route A′.** 70,92 is 70,92.
- **It does not falsify P4.** The rule still costs **+37,18 %** over the ablation, above the +15 %
  cap, and that is published as falsified. What changed is that the **whole-bank net is positive**
  (+2,1453), which is what R164 makes decisive; the +15 % cap was a per-task figure on a subset —
  the very defect H1 corrected.
- **It does not touch the judge.** The 92,02 % verdict agreement of R111 is the same instrument
  before and after; changing it would change all five readings and the whole bank.

## 7 · Consequences

1. **R175 becomes a gate check** (`--solo-activacion-condicional`, step 154): no composition may
   report itself without saying which cells fired, which contributed, and which were inert.
2. **A composition must state its conclusion.** Placing the base last is not enough when the
   fragments make claims; the output contract now includes the conclusion.
3. **The three destroyed hits are a defect of the writer, not a cost of composing** — and the
   distinction matters: a cost is paid, a defect is fixed.

## 8 · What is reopened if this is wrong

If phase 3 measures a whole-bank net ≤ 0 in the binary, this ADR is **reverted with its table**
(R108) and the 0,4953 of margin is published as an artifact of the 22. The test that prevents
re-wiring without passing P5 stays in the tree (R169).
