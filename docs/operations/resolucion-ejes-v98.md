# Resolution of the four axes · round 98

> The figure that governs is `examples/resolucion-ejes-v98.json`, produced by
> `scripts/resolucion-ejes-v98.py`. This document explains what a minimum step in each axis is
> worth and why the sum of all four **does not pay a minor** (R126, ADR 0157).

The superiority of the tissue is a theorem, not a hypothesis (R82): sum plus interstice. What is
measured here is **how much of it shows** in each axis, and every axis declares the resolution at
which it can be read. Below that resolution nothing is claimed.

## One minimum step per axis, in points

| axis | item | level | weight | in the formula | resolution of the state | minimum step |
| --- | --- | ---: | ---: | --- | ---: | ---: |
| capacity | `capacidad_solo_tejido` | 0,5000 | 0,06 | **yes** | 1 / 22 | **0,2727** |
| coverage | `cobertura_coste` | 0,671403 | 0,04 | no (R144) | 0,015614 | 0,0625 |
| coherence | `coherencia` | 0,375 | 0,03 | no (R121) | 0,125 | 0,0000 |
| versatility | `versatilidad` | 0,0000 | 0,02 | yes | 1 / 2 | **1,0000** |

**Σ of the axes that count = 0,2727 + 1,0000 = 1,2727**, against the **2,00** that R38 demands.

The two retired axes publish their step and it is **not** added: R121 forbids an axis contributing
when its control does not allow it, and forbids redistributing its weight. The size of what is not
collected is a datum, so it travels next to the sum instead of disappearing.

## Why the sum does not pay a minor

**1,2727 < 2,00.** A minimum step in *each* axis, all at once, **does not pay a minor**: one minor
needs two steps of the axis that does pay, or an item that is not an axis at all (ADR 0157). The item
named to reach 70,92 is `tareas_compuestas_resueltas`, and it is not blocked by hardware.

## What each axis can and cannot distinguish

### Capacity · step 0,2727, resolution 1/22

With 22 discordant tasks, one task moving from one side to the other is the smallest change the axis
can register. `p < 0,05` needs **83 of 140** quality-bank tasks and today there are 11, so the axis
cannot tell its level from zero on this bank: `11` against `11`, `p = 1,0000`, `medible: false`
(R126). The ceiling of the axis is 3,0000 with all 22 won, so a minor **fits in theory and not in
practice**: the best strategy converts 9 of 11 and loses 3, and its ×4,93 tokens eat the gain inside
the same formula (ADR 0224).

### Coverage · step 0,0625, retired

It rewards getting **fewer** answers right: the quotient moves when the tissue **fails more**. Its
negative control reproduces the same signal, so the formula does not pay it (R121, R144). The level
did not move this round, and the figure is carried from round 97 rather than re-invented (R14).

### Coherence · step 0,0000, retired

Its negative control equals it: shuffling how many consulted answers are used gives the same signal,
so what it measures is not the signal (R121). Its weight is **not** redistributed, so it pays 0,0 by
arithmetic and not by omission.

### Versatility · step 1,0000, resolution 1/2

The step is 1,0000 because the grid went from **1 of 5** to **1 of 2** in round 97: that is a
**coarser grid, not a higher level**. The level is 0,0000 and `creatividad` stays at 0 of 20 with a
ceiling of 0,6000 against a threshold of 0,7000, so the category cannot pass and its human signature
is still missing (R125). Reading the 1,0000 as an achievement would be reading the ruler as the
object.

## The double delta

Two deltas are published and only one governs (R103):

| delta | value | what it compares against |
| --- | ---: | --- |
| system | **−2,38** | the base R38 names, with the thresholds that are in force |
| definition | +6,91 | a different definition of the formula |
| against the base of R38 | +0,35 | the 68,92 written in R38 |

**The system delta is the one that counts for R38**, and it is **negative**. Capacity opens and closes
this round at **69,27**: the round did not move it, and this document says so instead of picking the
one of the three numbers that looks best.

## What this document is not

- It is not a claim that the axes are useless. It is a claim about **resolution**: an axis that cannot
  distinguish 11 from 11 cannot be used to argue that the tissue wins.
- It is not a claim that 1,2727 is the ceiling of the software. It is what one minimum step in each
  axis pays, and the ceiling is a different figure, published in
  `examples/dos-condiciones-v98.json`.
- It is not a verdict. There is no global `artefacto` verdict here (R82): each axis has its own, with
  its own resolution, and the ones that cannot be measured say so.
