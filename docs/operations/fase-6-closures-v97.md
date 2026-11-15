# Phase 6 · The four axes, each with its verdict — closing record

> **Round 97 · PROMPT 97.** T59–T66. Rules R78, R82, R103, R121, R123, R126, R133, R164.
> **Zero generations**: this phase executes formulas over levels that phases 2, 3 and 4 measured, and
> that is what R133 asks for — not what R124 charges for.
>
> Verification: `python scripts/check-fase.py 6`

## 1 · What the phase asked, in one line

Publish the **four axes with their declared resolution**, the sum of one minimum step in each, the
capacity with **both** deltas, the intersection comparison and the two ceilings together — and give
every axis a verdict **without** giving one to the tissue (R82).

## 2 · The tickets

| ticket | estado | artefacto | what | figure |
| --- | --- | --- | --- | --- |
| **T59** | cerrado | `examples/resolucion-ejes-v97.json` | the four axes, each with its level | 0,5000 · 0,6714 · 0,3750 · 0,0000 |
| **T60** | cerrado | `examples/resolucion-ejes-v97.json` | the resolution **declared** per axis | `1/22` · `0,671403/43` · `1/8` · `1/2` |
| **T61** | cerrado | `examples/resolucion-ejes-v97.json` | one minimum step in each, **summed** | **1,2727** < 2,00 = R38 |
| **T62** | cerrado | `scripts/check-rules.py` | R126 reads **this round's** artifact | step **23**, `--solo-resolucion-eje` |
| **T63** | cerrado | `examples/resolucion-ejes-v97.json` | capacity with both deltas (R103) | **69,27** · Δ release **+0,00** · Δ base **+0,35** |
| **T64** | cerrado | `docs/operations/resolucion-ejes-v97.md` | the document, generated | **7 sections**, 0 hand-written figures |
| **T65** | cerrado | `docs/adr/0227-the-four-axes-each-with-its-verdict.md` | the ADR of the manifested state | 1 verdict per axis, 0 global |
| **T66** | cerrado | `docs/operations/real-progress.md` | the canonical figure, with source per row | **69.27**, Σ **1,2727** |

## 3 · T59–T61 · the four axes, and the sum that does not pay

| axis | level (measured) | resolution | a step pays | counts? | verdict |
| --- | ---: | ---: | ---: | :---: | --- |
| **capacidad** | 0,5000 (`11` of `22`) | `1/22 = 0,045455` | 0,2727 | yes | **not measurable** at its own level |
| **cobertura** | 0,6714 | `0,671403/43 = 0,015614` | 0,0625 | **no** — withdrawn | `efecto real`, but `entra_en_la_formula: false` |
| **coherencia** | 0,3750 | `1/8 = 0,125000` | 0,0000 | **no** — withdrawn | `efecto real (negativo)` |
| **versatilidad** | 0,0000 | `1/2 = 0,500000` | **1,0000** | yes | `fragil` |

$$\sum \text{resolutions that count} = 0{,}2727 + 1{,}0000 = \mathbf{1{,}2727} \;<\; 2{,}00 = R38$$

**One minimum step in every axis does not pay a minor.** The most profitable step on the board is
versatility at **1,0000 points** — and it has not moved in six rounds: `ganadas = []` of two required
categories.

## 4 · The two corrections this phase had to make, and both are published

### 4.1 · The instrument publishes `0.0` for a withdrawn axis; the artifact publishes what was measured

`compute-capacity.py` returns `estado: 0.0` for `cobertura_coste` and `coherencia` because they no
longer contribute. The measured levels live in their own artifacts: **0,671403** and **0,375**. The
first run of the generator read the instrument and published **0,0000** for both — a figure lowered by
where it is read from, not by what was measured. Fixed by reading the axis artifact and publishing the
`aporta` beside it, so a reader sees the level **and** that it contributes nothing (R121).

### 4.2 · Versatility's resolution is `1/2`, not `1/5`

The axis's formula is `categorias_ganadas / 2 exigidas`. When the denominator of the state is `N`,
`Δ = 1/N`; round 88 published `1/2` and round 96 read `1/5`. With `1/2` a step is worth **1,0000
points**, not `0,4000`. The sum therefore went **from 0,6727 to 1,2727** against round 96 — **up**, and
the rise is published with its cause, because a sum that rises while nothing is measured is exactly
the pattern this project has caught six times. **Nothing was measured better here: the same zero is
read with the denominator the formula declares.**

## 5 · T62 · R126 now reads the artifact of the round

Before this phase, `regla_126_resolucion_eje()` read `docs/operations/resolucion-ejes-v88.md` and the
`-v86`/`-v87` axis artifacts. The artifact of the current round would have been **published and never
read** — the ADR-0149 defect, found three times in round 87.

Three things changed:

1. `_doc_de_la_ronda()` locates the current round's artifact, with the `v88` file as **fallback** — a
   past round stays verifiable with its own document.
2. The sum is **recomputed from the axes that count** and compared with the published one. R121: a
   withdrawn axis contributes 0 and its weight is **not** redistributed.
3. An axis that **counts** and does not declare its resolution is a **red**, not a declared gap.
   `_rama_ausente()` would have returned green, and a green for a missing field is the defect.

The resolution of the capacity axis is also re-derived: `1/n` with `n` published beside it. Without
`n` there is no way to tell a declared resolution from a plausible number.

## 6 · T62 · the four reds, demonstrated and restored

`scripts/rojo-reglas-v97.py` now has a **R126** family, `--solo-resolucion-eje`:

| the break | verdict |
| --- | --- |
| an axis that counts without `resolucion_declarada` | **caught** (`rc=1`) |
| the sum of the steps written by hand | **caught** (`rc=1`) |
| a capacity resolution that is not `1/n` | **caught** (`rc=1`) |
| a withdrawn axis returned to the calculation without touching the sum | **caught** (`rc=1`) |

**28 reds** in total for round 97, all caught and all restored byte for byte.

### One thing found while building the first red

`_rama_ausente()` was annotated `alternativa: str` and called `.strip()` on it, while every caller
passed a list. The **first** check that reached that branch did not fail — it **crashed**, with
`AttributeError: 'list' object has no attribute 'strip'`. A red that crashes is not a red. Fixed by
accepting both and joining the list, which is what the docstring already promised.

## 7 · T63 · the two ceilings, published together

| ceiling | figure | crosses the objective? | reachable? |
| --- | ---: | :---: | :---: |
| the software, with all **71** tasks resolved | **71,5603** | **yes** (+0,6403) | **no** |
| the pool, discordant of 140 | **22** (0,1571) | — | measured |

Both together because one without the other misleads: the software ceiling crosses and **is not
reachable** — the best cell resolves **2 of 71** — and it stays **1,0430 below** the two nodes. Even a
perfect tissue pays less than the hardware, and the hardware is blocked at 0 %.

## 8 · T65 · the ADR forbids what R82 forbids

`docs/adr/0227-the-four-axes-each-with-its-verdict.md` gives **one verdict per axis** and prohibits the
**global `artefacto` verdict**: a round may say *this axis is an artifact*, never *the tissue's
intelligence is an artifact*. It also forbids a fourth verdict (R75), redistributing a withdrawn
axis's weight (R121), quoting `1,7910` as the current sum (R123), and claiming a movement below the
declared resolution (R126).

`docs/operations/resolucion-ejes-v88.md` now carries `superado_por` pointing at the new document. One
concept, one figure.

## 9 · What the phase does **not** do

- **It does not open route C.** The blind sheet stays at **0 of 20 signed**; a label only a person can
  write is not written here (R125).
- **It does not raise the capacity.** 69,27, Δ **+0,00** against the previous release.
- **It does not name a new strategy.** Route A closed `falsado` in phase 2 and route D is in force;
  R174.3 forbids "one more strategy" two rounds running.
- **It does not touch hardware.** The 0 % stays at 0 % (R10).

---

*Round 97 · phase 6 · T59–T66 · 0 generations · capacity 69,27 · Σ 1,2727 < 2,00.*
