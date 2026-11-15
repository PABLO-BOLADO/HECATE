# ADR 0228 · Release decision: `v4.3.15`, not `v4.4.0`

- **Estado:** Aceptado
- **Fecha:** 2026-11-15
- **Ronda:** 97 · phase 7 (T67–T74)
- **Reglas:** R38, R28, R11, R87, R103, R108, R122, R127, R166, R171
- **Política aplicada:** [ADR 0069](0069-release-policy.md) · las tres condiciones C1, C2 y C3

## 1 · The figure, with nobody interpreting it

```text
capacidad frente al release anterior · Regla 38
  linea base                 64.74 %  <- v4.1.0
  hoy, mismos umbrales       62.36 %
  hoy, umbrales del ADR 0066 69.27 %

  delta del SISTEMA          -2.38 puntos  (minimo 2.00)
  delta de DEFINICION        +6.91 puntos  (no cuenta para R38)

capacidad al abrir (v4.3.14)  69.27 %
capacidad al cerrar           69.27 %
  delta frente al release     +0.00
  delta frente a la base      +0.35
  falta para 70.92            +1.65
```

| condition of ADR 0069 | required | measured | met? |
| --- | --- | --- | :---: |
| **C1** · capacidad de sistema ≥ 70 % | 70,00 | **62,36** | **no** |
| C2 · `interfaces_de_primera` ≥ 0,60 | 0,60 | **1,000** | yes |
| C3 · `ttft` < 150 ms y cascada ≤ 25 tok | — | met | yes |

**There is no reading of the rule that turns −2,38 into +2,00.** R38 requires **+2,00 of system**
per release or the release is **not** emitted as a minor. The round emits a **patch**.

## 2 · Why this round does not move the figure, and why that is the honest result

The round opened with a trigger that can be read without adjectives:

> *«that composing stops destroying the hits its cells already have — and that the pool stops being
> homogeneous; if neither happens, the software route closes with its table and the hardware remains
> the only one».*

**Phase 2 built the composition that does not destroy, and it converted.** `preservacion_sin_descarte`
takes the base whole and from the others only the phrase it does not say. On the 22 discordant tasks,
with the denominator declared before measuring: **it converts 9 of the 11** the router alone gets and
**loses 3** → **17 of 22 = 0,7727 → +1,6364 points → 70,9064**, exactly the figure the round-96
handover errata announced for 17 of 22.

**And then the same formula charged it for the tokens.** `tokens_por_tarea` state is `15/tok`, the
composition multiplies tokens by **4,9262**, so it subtracts **−0,9094 points** in the same formula.
The net **+0,7270** leaves the capacity at **69,9970** — below 70,92. **Converting pays; paying for it
by carrying three cells' content cancels the gain.**

Nothing is wired: R164 requires the net of the whole bank with its sign, and the sign of the wired
lever is negative once tokens enter; R143 makes verbosity a lever with a control, and ×4,93 is far
above the +15 % ceiling.

## 3 · The seven predictions, one per row (R108)

The seal was applied **before** measuring (`examples/predicciones-v97.json`,
`sello_sha256 = 909256ed…d0ab`, recomputable with
`python scripts/predicciones-v97.py --verifica`). The verdicts live **beside** it, in
`examples/predicciones-v97-resultado.json`, and the reason is in §4.

| # | prediction | measured | verdict |
| --- | --- | --- | --- |
| **P1** | the axis gives +1,636 with 17 of 22 and +1,909 with 18 | **70,9064** and **71,1791** | **cumplida** |
| **P2** | a non-destructive composition preserves **≥ 90 %** of the pool hits | **0,7273** (loses 3 of 11) | **falsada** |
| **P3** | that composition converts **≥ 7** of the router's 11 | **9 de 11**, `p = 0,0327` | **cumplida** |
| **P4** | its tokens rise **≤ +15 %** | **×4,9262** | **falsada** |
| **P5** | the pool has `modelos_distintos ≥ 2` | **3** (7 cells, 7 models, 0 re-quantised) | **cumplida** |
| **P6** | capacity closes **< 70,92** and `v4.4.0` is not emitted | **69,27** | **cumplida** |
| **P7** | one translation lote with an **identical multiset of numbers** | **329 → 329** (178→178, 151→151) | **cumplida** |

**Five met, two falsified — and the two that failed are the two that decide.** P2 says the mechanism
**still destroys** three hits; P4 says it **pays for them in tokens**. A round that met P2 and not P3
would have had to say so, and this one met P3 and not P2 — which is the same lesson from the other
side: **the mechanism now converts, and the price is what blocks it.**

### The power of P3, computed before concluding (R73)

The baseline declared, before measuring, that a coin converts 7 of 11 **27,44 %** of the time, so `≥ 7`
is a bar and not evidence. What was measured is **9 of 11**, and `P(X ≥ 9 | 11, p₀ = 0,5) = 3,27 %`.
**That is the first conversion in five rounds that a coin does not explain.**

## 4 · The seal covered more than its docstring said, and both are published

`scripts/predicciones-v97.py` documented that the seal did **not** cover `medido`, `veredicto` and
`donde`. It does: `_sello()` serialises the whole `predicciones` list. Measured, not read:

```text
sello publicado             : 909256ed…d0ab
sello recalculado tal cual  : 909256ed…d0ab   <- matches
sello sin los tres campos   : ef44b2a7…        <- different
sello con P1 rellenada      : 2dc3f0a4…        <- different
```

Filling the verdict in after measuring **breaks the seal**, and re-sealing after seeing the result is
exactly what R72 forbids. So the verdict lives in a separate artefact that **cites** the seal it derives
from, the sealed file stays exactly as it was sealed, and `regla_72_construccion_ciega()` **now reads
it** — until this round it was an artefact that existed and nobody read (R159).

## 5 · What this release publishes

- **The composition converts** (`preservacion_sin_descarte`, 9 of 11, `p = 0,0327`) **and loses 3**
  (`preserva_los_aciertos = 0,7273`), at **×4,93 tokens**. Route A closed `falsado` in phase 2 with its
  table and route D entered into force.
- **The pool is not homogeneous**: 7 cells, **7 distinct models**, 0 re-quantised, 3 consulted,
  `familias_distintas` **2**. Its ceiling is **22/140 = 15,7 %**.
- **The seventh cell does not raise the ceiling**: `qwen2.5-coder-1.5b` resolves **2 of the 71** that
  nobody resolves where chance predicts **23,8** (`p = 1,0000`). No new task.
- **The software ceiling is 71,5603**: it crosses the release by +0,6403 and stays **1,0430 below the
  two nodes**, and it is **not reachable**. Even a perfect tissue pays less than the hardware.
- **The sum of the axis resolutions is 1,2727 < 2,00 = R38**, and the axis that could pay it alone
  (versatility, 1,0000 points per step) has been at zero for six rounds.
- **The four gate numbers are 152 / 147 / 145 / 140**, and now the two documents that publish them are
  governed: `check_metrics.py` fails if anyone writes a different figure.
- **The seal of the seven predictions is read by the gate** and cannot be rewritten after the fact.

## 6 · What this release does not do

- It does not buy hardware. 360 USD, **108 USD/point**; the purchase crosses R38 (72,6033) and **not**
  condition A (80,00), falling **7,3967** short. The decision is elevated to the holder (R171).
- It does not lower condition A of ADR 0061 so the purchase fits. That is the moving threshold R38
  forbids under another name.
- It does not move R38. 70,92 is 70,92.
- It does not fill the blind sheet. **0 of 20** signed; only a person writes that label (R125).
- It does not name «one more strategy». Route A closed `falsado`; R174.3.
- It does not weaken the gate. The steps **went up**, 149 → **152**.

## 7 · The deviation, published (R55, R60)

The round declared **42 h** with the 0,20 factor applied over 82 h, on the basis of round 96
(78 estimated, 15,7 real). The real figure travels in `rounds/v97/ledger.json` per phase and in the
handover, with the same rule the previous rounds used: **the deviation is published, not smoothed.**

---

*Round 97 · release decision · 2026-11-15 · capacity 69,27 · `v4.3.15`.*
