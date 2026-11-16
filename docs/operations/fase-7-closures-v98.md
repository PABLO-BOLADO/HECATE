# Phase 7 closures · round 98

> The eight tickets and what each one produced. The figure that governs is
> `examples/resolucion-ejes-v98.json`, produced by `scripts/resolucion-ejes-v98.py`; the explanation
> is `docs/operations/resolucion-ejes-v98.md` and the decision is **ADR 0236**.

## The phase in one sentence

Round 98 moved **none** of the four axes, and the sum of one minimum step in each of them is
**1,2727** against the **2,00** that R38 demands — so no single axis step, and not all of them at once,
pays a minor (R126, ADR 0157).

## The eight tickets

| # | state | artifact | what it is | evidence |
| ---: | --- | --- | --- | --- |
| **T63** | cerrado | `examples/resolucion-ejes-v98.json` | the axis with its resolution | capacity 1/22 = 0,045455, versatility 1/2 = 0,5000 |
| **T64** | cerrado | `examples/resolucion-ejes-v98.json` | the four axes in one table | 0,5000 / 0,671403 / 0,375 / 0,0000 with weight and formula flag |
| **T65** | cerrado | `examples/resolucion-ejes-v98.json` | the sum of minimum steps, recomputed | 0,2727 + 1,0000 = **1,2727**; retired steps published and not added |
| **T66** | cerrado | `examples/resolucion-ejes-v98.json` | capacity with its double delta (R103) | system **−2,38** governs; definition +6,91 and +0,35 are other bases |
| **T67** | cerrado | `examples/resolucion-ejes-v98.json` | the comparison over the intersection | 11 against 11 of the **22 discordant** tasks, not of the 140 of the bank |
| **T68** | cerrado | `docs/operations/resolucion-ejes-v98.md` | the canonical document of the axes | level, weight, formula flag, resolution and step per axis |
| **T69** | cerrado | `docs/adr/0236-the-state-of-the-manifestation.md` | ADR 0236, verdict per axis | capacity partially manifest; the other three not manifest |
| **T70** | cerrado | `docs/operations/real-progress.md` | the figure with its source (R161) | 69,27 unchanged, with both named causes and the −2,38 delta |

## The four axes, and what each one pays

| axis | level | weight | in the formula | resolution of the state | minimum step |
| --- | ---: | ---: | --- | ---: | ---: |
| capacity | 0,5000 | 0,06 | **yes** | 1 / 22 | **0,2727** |
| coverage | 0,671403 | 0,04 | no (R144) | 0,015614 | 0,0625 |
| coherence | 0,375 | 0,03 | no (R121) | 0,125 | 0,0000 |
| versatility | 0,0000 | 0,02 | yes | 1 / 2 | **1,0000** |

The step of a retired axis is published and **not** added: R121 forbids an axis contributing when its
control does not allow it, and forbids redistributing its weight. Publishing the size of what is not
collected, next to the sum and not inside it, is the difference between a ruled-out axis and a hidden
one.

**Versatility's 1,0000 is a coarser ruler, not a higher level**: the grid went from 1-of-5 to 1-of-2
in round 97. The level is still 0,0000.

## What this phase does not claim

- **It does not claim the axes are useless.** It claims a resolution: an axis that cannot tell 11 from
  11 cannot be used to argue that the tissue wins.
- **It does not claim a global verdict.** There is no `artefacto` verdict (R82). There are four
  verdicts, each with its own resolution and its own ceiling.
- **It does not claim round 98 got closer.** Capacity opens and closes at 69,27. The two levers the
  round tried are published as falsified and as worth zero, not as pending.
- **It does not move a threshold.** R38 stays at 2,00 points and the correct threshold at 0,70.
