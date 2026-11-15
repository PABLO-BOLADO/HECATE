# ADR 0229 · The scope of a cost, and the articulation of round 98

- **Status:** Accepted
- **Date:** 2026-11-15
- **Round:** 98 (phase 0, T8)
- **Rules:** R133, R142, R158, R161, R164, R176
- **Supersedes:** nothing. **Amends:** the conclusion *"the composition works and does not pay"* of
  round 97's ADR 0228.

## 1 · What round 97 published

`v4.3.15` published that `preservacion_sin_descarte` — the composition that does not discard — **does
convert** (9 of the 11 tasks only the router got, `p = 0,0169`) and that **it does not pay**:

| what | figure |
| --- | ---: |
| converts from the router | **9** of 11 |
| loses from the tissue | **3** of 11 |
| resulting state over the 22 discordant | **0,7727** |
| axis delta | **+1,6364 points** |
| tokens, as a factor | **×4,9262** on the 22 |
| tokens delta in the formula | **−0,9094 points** |
| **net** | **+0,7270** → capacity **69,9970** |

**The figure that closed route A was 69,9970, and it is 0,9230 short of 70,92.** The round emitted a
patch and closed the software route `falsado` with its table.

## 2 · What that calculation assumed

The tokens delta is computed by the formula

$$\Delta_{\text{tok}} = \left(\frac{15}{\text{tok}} - 0{,}380325\right) \times 3$$

and `tok` was computed as

```text
tok = 39,44 × 4,9262 = 194,30
```

**`39,44` is the mean tokens per task of the whole bank of 140.** `4,9262` is the factor measured
**on the 22 discordant tasks** (298 → 1 468). Multiplying one by the other assumes that **the
composition runs on all 140 tasks**.

**It does not and it cannot.** The composition only has something to compose where the cells
**disagree**; on the other 118 tasks there is nothing to reconcile and the product returns the best
single answer at the cost it always had. The round applied a factor measured on a **subset** to a
mean over the **whole**, and did not declare it.

## 3 · What is correct

If the mechanism fires only where the cells disagree, the cost of running the product is

$$\text{tok}_{\text{condicional}} = \frac{118 \times 44{,}27 + 1\,468}{140} = \frac{5\,223{,}6 + 1\,468}{140} = \mathbf{47{,}797}$$

and the delta becomes **−0,1995** instead of **−0,9094**.

| configuration | `tok` | Δ tokens | `g = 17` | `g = 18` |
| --- | ---: | ---: | ---: | ---: |
| uniform (what 97 published) | 194,30 | −0,9094 | 69,9970 | 70,2697 |
| **conditional (what the product runs)** | **47,797** | **−0,1995** | **70,7069** | **70,9796** |

**17 still does not cross. 18 crosses, by 0,0596.** The threshold the conditional has to respect is
`tok ≤ 51,03`, and 47,797 leaves **3,23 tokens** of margin.

## 4 · How much the error is worth

$$0{,}9094 - 0{,}1995 = \mathbf{0{,}7099 \text{ points}}$$

**Seven tenths of a point**, which is the difference between a figure that does not cross and a
figure that does — once one more hit is saved. It is the largest single error found in an instrument
since round 87 found three in one week, and **it is the mirror of the round-78 defect**: there the
denominator was chosen after seeing the numerator; here the **scope** was chosen — silently, by
default — after measuring a rate on a subset.

**R176 exists so that it cannot happen again**: every cost factor declares
`alcance_de_la_aplicacion` with its numerator and its denominator, and the `tok` used in the formula
has to be derived from that declared scope.

## 5 · What is reopened (R158)

**Round 97's conclusion is amended, not deleted.** `preservacion_sin_descarte` does not pay **the way
it was measured**; with the cost charged over the tasks it actually runs on, it pays **+1,4369** at 17
of 22 and **+1,7096** at 18 of 22.

The conclusion *"convertir paga; pagarlo arrastrando tres células se lo cobra a sí mismo"* survives in
part and changes in part:

| what 97 said | what stands after this ADR |
| --- | --- |
| it converts 9 of 11 | **stands** — reproduced, same bank, same 22 |
| ×4,93 tokens | **stands on the 22**; it was never the cost of the bank |
| it does not pay | **reopened** — the cost was charged over 140 where only 22 run |
| route A closes `falsado` | **reopened** — it closes `falsado` **if P2 or P5 fail**, not because of the tokens |

**A reopened conclusion is not a re-measurement of a falsation** (R14): the bank, the seal, the 22
tasks and the 9 conversions are the same artefacts. What changed is **where the cost is charged**, and
that is declared here.

## 6 · What this ADR does not do

- **It does not lower R38.** 70,92 is 70,92, and 18 of 22 gives 70,9796 — a margin of 0,0596, not a
  comfortable one.
- **It does not wire anything.** R164 still requires the whole-bank net **and its sign**, and R151
  still requires three end-to-end tests of the binary. Wiring is phase 3.
- **It does not reopen the pool's route.** Route B closed on a figure that does not depend on tokens:
  **2 of 71** with `p = 1,0000`.
- **It does not publish a figure the tree cannot reproduce.** Every number here is derived by
  `scripts/coste-con-alcance-v98.py` (phase 1, T11) from `examples/preservacion-v97.json`.

## 7 · The articulation of the round, in one line per phase

| phase | what it does | generations |
| ---: | --- | ---: |
| 0 | the base, the three facts, the seal and this ADR | 0 |
| 1 | **H1** · the cost with its scope, and the erratum of 69,9970 | 0 |
| 2 | **H2** · one destroyed hit fewer: 3 → ≤ 2, which is `g = 18` | 0 |
| 3 | the conditional activation **in the binary**, with P5 as the gate | 60 |
| 4 | **H3** · the language by vocabulary, and a batch translated | 0 |
| 5 | `creatividad`: a human signature, or retirement **without raising the coverage** | 0 |
| 6 | the three routes and the judge's calibration | 140 |
| 7 | the four axes and the capacity | 0 |
| 8 | the cascade and the release | 0 |
| 9 | the debt and the handover | 0 |

**Total declared: 240 generations** of a ceiling of 500, with **40** of margin and the order of
sacrifice declared before measuring (R157.3): **phase 6 is cut first, phase 3 never**.

---

*ADR 0229 · round 98 · the scope of a cost is part of the cost · 0,7099 points · R176.*
