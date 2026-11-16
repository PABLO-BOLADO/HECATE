# ADR 0237 · The release decision, with the seven predictions on their own row

- **Status:** Accepted
- **Date:** 2026-11-16
- **Round:** 98 (phase 8, T71–T78)
- **Rules:** R38, R87, R103, R108, R110, R133, R147, R161, R166

> The prompt names ADR 0236 for this phase. ADR 0236 was consumed by phase 7
> (`0236-the-state-of-the-manifestation.md`), so the number here is **0237**.

## 1 · The decision, and what it is not

**Capacity opens at 69,27 and closes at 69,27. R38 asks for 70,92. `v4.3.16` is emitted: a patch.**

| what | value |
| --- | ---: |
| capacity at opening | **69,27** |
| capacity at closing | **69,27** |
| Δ against the previous release (`v4.3.15`) | **+0,00** |
| Δ against the base of R38 (68,92) | **+0,35** |
| **Δ of system vs `v4.1.0`** (the one that counts) | **−2,38** |
| Δ of definition | +6,91 |
| objective 70,92 | **MISSING 1,65** |
| is a minor emitted? | **NO** (R38) |

**The three deltas are published and only one governs** (R103). The +6,91 comes from a different
definition of the same formula and the +0,35 compares against the base written in R38; neither is a
capacity gain of the binary, and publishing the largest of the three would be the round-91 defect
with the sign flipped.

**It is not a decision made after seeing the figure.** The figure was decided by phase 5 — worth 0
without a human signature — and phase 3 — falsified with its table — before this phase opened. What
this phase does is publish it with its arithmetic and emit the version the arithmetic names.

## 2 · The seven predictions, one per row, with the figure that measured them

Sealed in phase 0 before the first generation (R12, R72) and read **from their artifacts** here
instead of copied by hand (R159).

| # | prediction | criteria for falsification | measured | verdict |
| --- | --- | --- | --- | --- |
| **P1** | the conditional cost is 47,80 ± 1,5 tok and Δtok = −0,1995 ± 0,02 | outside the band → the fraction that pays is not 22/140 and H1 is retired | **54,028 tok / Δtok −0,3081** (incremental reading) | **falsified** |
| **P2** | destroyed hits fall from 3 to ≤ 2 | still 3 → there is no 18 of 22 | **0 destroyed** | complied |
| **P3** | conversions hold at ≥ 9 of 11 | < 8 → preservation was bought with conversion | **9 of 11** | complied |
| **P4** | the conditional costs ≤ +15 % over the ablation | > +100 % → it wins by writing more | **×3,9463** | **falsified** |
| **P5** | in the binary, the net of the whole bank is > 0 and ≥ 18 of 22 | ≤ 0 or < 18 → reverted and published | **15 of 22** against a threshold of **19** | **falsified** |
| **P6** | capacity closes < 70,92 and no `v4.4.0` is emitted | ≥ 70,92 → there is a minor | **69,27** | complied |
| **P7** | the language check fails with a document without a single accent | it passes → R177 is not implemented | self-test **0,072993 → red** | complied |

**Four of seven complied, three falsified — and the three falsified are the three that could have
moved the figure.** That sentence is the round: the levers were tested, they did not deliver, and
the round says so with a table instead of a paragraph (R108).

## 3 · Why P1 falsified, and why that is not the mechanism's fault

P1 predicted the conditional cost would land at **47,797**. It lands at **54,028**, and the
difference is not the composition: it is that the predicted figure subtracts **298 words** from
**5 521,6 tokens** and adds **1 468 words** to the result — two different units, partly cancelling.

The artifact publishes **four readings** of the same measurement so the choice is not made after
seeing the numerator:

| reading | tok | Δtok | capacity at 18 of 22 | crosses 70,92? |
| --- | ---: | ---: | ---: | --- |
| uniform, round 97 | 194,289 | −0,9094 | 70,2697 | no |
| **incremental over the instrument (governs)** | **54,028** | **−0,3081** | **70,8710** | **no** |
| consistent by words | 51,546 | −0,2680 | 70,9111 | no |
| consistent by cells | 59,925 | −0,3900 | 70,7891 | no |

**What the round did establish, and it is the part that survives:** the **scope** of the cost is
**22 of 140**. Round 97 measured the factor over 22 tasks and applied it to the mean of all 140; that
over-penalisation is a real defect and it is corrected (R176). What the correction does **not** buy is
the crossing: the token threshold with 18 of 22 is **51,03** and the reading that governs gives
**54,028**, three tokens above. And 18 of 22 was never reached either — the best wireable base gets
**15** (ADR 0232).

**Two independent gaps, of different sizes:** 0,87 points because the base cannot be wired, and 0,05
points because the cost, correctly scoped, still exceeds the threshold. Either alone would have been
enough to miss; both together is why the round closes flat rather than close.

## 4 · The four routes, with no adjectives

| route | what it needs | capacity | crosses R38? | verdict |
| --- | --- | ---: | --- | --- |
| software as measured | nothing | **69,27** | no | this round |
| software, best wireable base | a per-answer confidence the contract does not carry | **70,0492** | no, **0,87 short** | falsified (ADR 0232) |
| software, ceiling | the 71 tasks nobody solves, solved by the tissue | **71,5603** | **yes, by +0,6403** | not reachable |
| hardware, two nodes | **360 USD** | **72,6033** | **yes, by +1,6833** | decision of the holder |

**And the sentence that travels with any minor: winning it does not win the comparison.** The
software ceiling is **1,0430 below** the hardware. A minor emitted on the strength of the ceiling
would be a number moving without the system moving.

## 5 · The generations: returned, not spent (R166)

| what | declared | executed | returned |
| --- | ---: | ---: | ---: |
| the calibration of the judge (T58) | **140** | **0** | **140** |
| the conditional activation in the binary (T32) | **60** | **0** | **60** |
| margin | 40 | **0** | 40 |
| **total** | **240** | **0** | **240** |

**Zero of 240 executed, and the cause is not the budget.** The calibration needs an inference backend
listening and the pool models on disk; the `.pt` files in the repository are the **NCM** — the
compressor, not the pool. The binary measurement needs the same backend. Both close
`propuesta_con_ADR` with their literal command, and the round says it in the same document instead of
quietly omitting the line (R124, R150).

**A round that returns its whole budget and still publishes the figure is worth more than a round
that spends it on a number it cannot check.** The previous round returned 178 of 460 for the same
reason; two rounds in a row is a pattern, and the pattern is named in the handover.

## 6 · What this ADR does not claim

- **It does not claim the composition is worthless.** It claims it costs more than the threshold
  allows once the cost is scoped correctly, and that the base it needs cannot be wired (R142).
- **It does not claim the figure is final.** It claims it is what the instrument reads today, with the
  instrument's own resolution declared (R126) and the axis unable to distinguish 11 from 11.
- **It does not claim a threshold moved.** R38 is 70,92; condition A of ADR 0061 is 80,00; the correct
  threshold is 0,70. None of the three moved, and the purchase is still 7,3967 short of its own
  condition.
- **It does not emit `v4.4.0`.** The version follows the figure, not the other way round.
