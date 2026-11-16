# ADR 0236 · The state of the manifestation, with a verdict per axis

- **Status:** Accepted
- **Date:** 2026-11-16
- **Round:** 98 (phase 7, T63–T70)
- **Rules:** R78, R82, R103, R121, R126, R144, R161, R172

> The prompt named ADR 0235 for this phase. ADR 0235 was consumed by phase 6
> (`0235-the-decision-that-is-elevated-again.md`), so the number here is **0236**. The content is the
> one the phase names: the state of the manifestation, with a verdict per axis.

## 1 · The question this ADR answers

R82 says the superiority of the tissue is a theorem by construction and forbids the global verdict
`artefacto`. What is measured, then, is **how much of it shows today**, axis by axis. This ADR
records that state for round 98 and the resolution at which each axis can be read (R126).

Round 98 moved **none** of the four levels. Capacity opens and closes at **69,27**; the two software
levers it tried are published as falsified (phase 3) and as worth zero without a signature (phase 5).

## 2 · The four axes, with their resolution and their minimum step

| axis | item | level | weight | in the formula | resolution of the state | minimum step |
| --- | --- | ---: | ---: | --- | ---: | ---: |
| capacity | `capacidad_solo_tejido` | 0,5000 | 0,06 | **yes** | 1 / 22 | **0,2727** |
| coverage | `cobertura_coste` | 0,671403 | 0,04 | no (R144) | 0,015614 | 0,0625 |
| coherence | `coherencia` | 0,375 | 0,03 | no (R121) | 0,125 | 0,0000 |
| versatility | `versatilidad` | 0,0000 | 0,02 | yes | 1 / 2 | **1,0000** |

**Σ of the axes that count = 1,2727**, against the **2,00** that R38 demands.

The two retired axes publish their step and it is **not** added: R121 forbids an axis contributing
when its control does not allow it and forbids redistributing its weight. Publishing the size of what
is not collected, next to the sum instead of inside it, is the difference between a ruled-out axis and
a hidden one.

## 3 · The sum does not pay a minor

**1,2727 < 2,00.** A minimum step in *each* axis, all at once, **does not pay a minor**: one minor
needs two steps of the axis that does pay, or an item that is not an axis at all (ADR 0157). The item
named to reach 70,92 is `tareas_compuestas_resueltas`, and it is not blocked by hardware.

This is the figure that, published alone, would have been read as an excuse. Published with its
resolution — one step in capacity is 0,2727 because there are 22 discordant tasks — it says something
else: to pay a minor the tissue would have to win **eight** discordant tasks, and the best strategy
measured wins 9 of 11 and loses 3 while spending ×4,93 tokens inside the same formula (ADR 0224).

## 4 · Verdict per axis, and what each one can distinguish

| axis | verdict | why |
| --- | --- | --- |
| capacity | **partially manifest** | 11 against 11 over 22 discordants, `p = 1,0000`: **not measurable** at this resolution |
| coverage | **not manifest** | retired: it rewards getting fewer answers right (R144) |
| coherence | **not manifest** | retired: its negative control reproduces the same signal (R121) |
| versatility | **not manifest** | `creatividad` at 0 of 20, ceiling 0,6000 against threshold 0,7000, no human signature (R125) |

An axis that cannot distinguish 11 from 11 cannot be used to argue that the tissue wins. Saying so is
the opposite of a global verdict: it is four verdicts, each with its own resolution and its own
ceiling.

## 5 · The double delta, and which one governs

| delta | value | compares against |
| --- | ---: | --- |
| **system** | **−2,38** | the base R38 names, with the thresholds in force |
| definition | +6,91 | a different definition of the same formula |
| against R38's base | +0,35 | the 68,92 written in R38 |

**The system delta is the one that counts for R38 (R103), and it is negative.** The round publishes it
instead of choosing, out of three, the one that looks best.

## 6 · The comparison is made over the intersection

`solo_tejido` 11 against `solo_router` 11 **over the 22 discordant tasks**, not over the 140 of the
quality bank. The denominator is declared before the comparison and travels with it (R172): a
denominator chosen after seeing the numerator has already given this project the opposite answer twice
(rounds 78 and 80), and the defense is to write it down first.

## 7 · What is forbidden here

The global verdict `artefacto` (R82). The superiority is a theorem by construction; what is measured
is **how much it shows today**, axis by axis, at a declared resolution. And no axis is stated below
its resolution: a `medido: false` is a legal state here, and it is preferred over a figure that would
only look like a measurement (R126, R11).

## 8 · Consequences

1. `docs/operations/resolucion-ejes-v98.md` becomes the canonical document for the four axes of this
   round, and `examples/resolucion-ejes-v98.json` the figure that governs, produced by
   `scripts/resolucion-ejes-v98.py`.
2. The next round does not reopen these levels without a measurement that moves one of them by at
   least its step (R14, R126).
3. `docs/operations/real-progress.md` carries 69,27 as the capacity and the system delta of **−2,38**
   as the delta that governs (R161).
