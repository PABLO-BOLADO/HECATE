# ADR 0227 · The four axes, each with its verdict and none of them global

- **Date:** 2026-11-16
- **Status:** Accepted
- **Round:** 97 (phase 6)
- **Rules:** R78, R82, R103, R121, R126, R133, R164
- **Related:** [0157](0157-axis-resolution.md) (Σ resolutions < 2,00), [0185](0185-the-axis-that-rewarded-consulting-less.md)
  (why `cobertura_coste` is withdrawn), [0104](0104-fragile-or-artifact.md) (`fragil` or `artefacto`,
  never a fourth verdict), [0224](0224-route-a-closes-falsado.md) (route A closes `falsado`),
  [0226](0226-the-decision-with-a-date.md) (the decision with a date)

## Context

Round 88 published the four axes and the sum of their resolutions: **Σ = 1,7910 < 2,00 = R38**, the
sentence that ordered three rounds. That document measured against the instruments of round 87 and
named the capacity axis at `n = 8` with **3 victories**, worth `p = 0,7266` — not measurable at its
own level.

Two rounds later the instruments moved. The capacity axis now has **22 discordant** tasks, not 8. The
coverage axis was withdrawn by its own control in round 91 and again by R144. The coherence axis was
withdrawn by a negative control that **improved** when shuffled — 0,375 against 0,520833. And the
versatility axis has stayed at zero, `ganadas = []`, for six rounds.

The round-88 document still reads correctly for its round, but **the sum it published is no longer
the sum of the axes that count today**. Publishing a fresh table beside it and leaving the old one
unmarked is how a reader ends up quoting `1,7910` as if it were current, and `1,7910` is the higher
of the two.

## The decision

> **The four axes are published with their declared resolution, their level as measured, and their
> verdict — one verdict per axis. The global `artefacto` verdict is prohibited (R82): the round may
> not conclude that the tissue's intelligence is an artifact, only that a named axis is, is `fragil`,
> or is not measurable.**

Seven obligations, all checkable (step **23**, `--solo-resolucion-eje`, 4 demonstrated reds):

1. **Every axis inside the formula declares `resolucion_declarada`.** An axis that counts and does not
   declare it is a **red**, not a declared gap: returning green for a missing field is the defect round
   87 paid for three times in one week.
2. **The resolution follows the round-88 rule, not a shortcut.** When the denominator of the state is
   `N`, `Δ = 1/N`. When the state is a **ratio between two different magnitudes**, `Δ = estado/N`.
   Applying `1/N` to coverage inflated the sum to `1,84` and `1,80` — both higher than the truth.
3. **The published sum is the sum of the axes that count.** A withdrawn axis contributes 0 and its
   weight is **not** redistributed (R121). Redistributing it would hand the survivors a raise nobody
   measured.
4. **The level published is the one measured, not the one the instrument reports.** For a withdrawn
   axis the instrument publishes `estado: 0.0` because it no longer contributes, while the artefact
   of that axis publishes the measured `0.671403`. Reading the first would lower a figure by where it
   is read from, not by what was measured.
5. **The capacity axis publishes `n` beside its resolution**, and the rule recomputes `1/n`. Without
   `n` there is no way to tell a declared resolution from a plausible number.
6. **Each axis carries its verdict**, named after its mechanism. No axis may be given a verdict that
   a control of another axis produced.
7. **The sum is published next to the objective, and if it does not pay, the document says so in the
   sentence the rule greps.** A sum of `1,2727` in a document that does not say «does not pay a
   minor» would read as a plan.
8. **The resolution of an axis is derived from the formula of that axis, never chosen.** Versatility
   is `categorias_ganadas / 2 exigidas`, so its step is `1/2` and not `1/5`: a denominator that is
   not the one the formula divides by turns 0,4000 into 1,0000 without anything being measured.
   Round 96 read `1/5`; round 88 had already read `1/2`; this ADR settles it on the formula.

## The four axes, today

| axis | level | resolution | a step pays | verdict |
| --- | ---: | ---: | ---: | --- |
| **capacidad** | 0,5000 (`11` of `22`) | `1/22 = 0,045455` | 0,2727 | **not measurable** at its own level: `p < 0,05` asks for 17 victories and there are 11 (R126) |
| **cobertura** | 0,6714 (measured) | `0,671403/43 = 0,015614` | 0,0625 | **withdrawn** by R144 and ADR 0185 — `entra_en_la_formula: false` |
| **coherencia** | 0,3750 (measured) | `1/8 = 0,125000` | 0,0000 | **withdrawn** by its own control: shuffling the use makes the signal **rise** to 0,520833 |
| **versatilidad** | 0,0000 | `1/2 = 0,500000` | **1,0000** | **`fragil`** — shuffling the category gives the same 0 against 0 |

$$\sum \text{resolutions that count} = 0{,}2727 + 1{,}0000 = \mathbf{1{,}2727} \;<\; 2{,}00 = R38$$

**One minimum step in every axis does not pay a minor.** It takes two steps, or an item that is not an
axis (ADR 0157). The most profitable step on the board is versatility at **1,0000 points** — and it has
not moved: `ganadas = []` of two required categories, six rounds without a single one.

## Why the sum changed, and in which direction

Three documents publish a Σ of the four axes, and the three are different. Saying only the newest
would hide that **one of the corrections goes up**, and a sum that rises when the instrument is fixed
is the pattern this project has caught six times.

| round | Σ | capacity | coverage | coherence | versatility | what moved it |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| 88 | **1,7910** | 0,7500 (`1/8`) | 0,0410 | — withdrawn | 1,0000 | the axes of its round, with `n = 8` |
| 96 | **0,6727** | 0,2727 (`1/22`) | 0,0000 | 0,0000 | 0,4000 (`1/5`) | `n` went from 8 to 22, and versatility was read as `1/5` |
| **97** | **1,2727** | 0,2727 (`1/22`) | 0,0000 | 0,0000 | **1,0000 (`1/2`)** | versatility goes back to `1/2` |

Two things have to be said plainly, because both could be used to argue the opposite:

1. **Against round 88 the sum went down, and that is the honest direction.** The capacity axis had
   `1/8` and now has `1/22`; coverage and coherence stopped counting because their own controls
   withdrew them. The drop is not a regression of the tissue: it is four corrections in a row, three
   of them withdrawals that a reader could have used to claim the opposite.

2. **Against round 96 the sum went up, and that rise is a correction too.** Round 96 read versatility
   as `1/5` — five categories — when the axis's own formula is `categorias_ganadas / 2 exigidas` and
   round 88 had already published `1/2`. With `1/2` a step is worth **1,0000 points**, not `0,4000`.
   The 0,6000 points that appear are **not a product change**: they are the same zero, read with the
   denominator the formula declares. Versatility is still `ganadas = []` and its control is still
   `fragil`.

The sum that mattered was never the one that flattered the plan. It went down when the instruments
were corrected one way and up when another correction was undone — and both directions travel with
the figure that produced them, which is the only defence that has ever worked here.

## What this ADR forbids from now on

- **The global verdict `artefacto`.** R82: the superiority of the tissue is a theorem by construction
  — sum plus interstice — and what is measured is **how much it manifests**, axis by axis. A round may
  say «this axis is an artifact». A round may not say «the tissue's intelligence is an artifact».
- **A fourth verdict.** R75: `efecto real`, or `fragil`, or `artefacto`. Not «inconclusive», not «needs
  more data», not a dash.
- **Redistributing the weight of a withdrawn axis.** R121.
- **Quoting `1,7910` as the current sum.** `resolucion-ejes-v88.md` carries `superado_por` pointing
  here (R123); one concept, one figure.
- **Claiming a movement below the declared resolution.** R126. The capacity axis moved 0,42 points
  between rounds and cannot tell that from zero with `n = 22`.

## Consequences

- `examples/resolucion-ejes-v97.json` and `docs/operations/resolucion-ejes-v97.md` are generated by
  `scripts/ejes-v97.py`, **0 generations**, from artefacts that already existed.
- `scripts/check-rules.py` **now reads the artifact of the current round** instead of the `v88` file.
  Reading only the old one was the ADR-0149 defect: a figure published and never read.
- `scripts/rojo-reglas-v97.py` demonstrates **4 reds** for R126 and restores the file byte for byte.
- The route that pays a minor is unchanged and is not an axis: `tareas_compuestas_resueltas`,
  **0,04918 points** against a ceiling of **0,065572**, and it is not blocked by hardware.
