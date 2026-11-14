# ADR 0222 · Release decision: `v4.3.14`, not `v4.4.0`

- **Estado:** Aceptado
- **Fecha:** 2026-11-14
- **Ronda:** 96 · phase 7 (T71–T78)
- **Reglas:** R38, R28, R11, R87, R103, R108, R122, R127, R166
- **Política aplicada:** [ADR 0069](0069-release-policy.md) · las tres condiciones C1, C2 y C3

## 1 · The figure, with nobody interpreting it

```text
capacidad frente al release anterior · Regla 38
  linea base                 64.74 %  <- v4.1.0
  hoy, mismos umbrales       62.36 %
  hoy, umbrales del ADR 0066 69.27 %

  delta del SISTEMA          -2.38 puntos  (minimo 2.00)
  delta de DEFINICION        +6.91 puntos  (no cuenta para R38)

capacidad al abrir (v4.3.13)  69.27 %
capacidad al cerrar           69.27 %
  delta frente al release     +0.00
  delta frente a la base       +0.35
  falta para 70.92             +1.65
```

| condición del ADR 0069 | exigido | medido | ¿cumple? |
| --- | --- | --- | :---: |
| **C1** · capacidad de sistema ≥ 70 % | 70,00 | **62,36** | **no** |
| C2 · `interfaces_de_primera` ≥ 0,60 | 0,60 | **1,000** | sí |
| C3 · `ttft` < 150 ms y cascada ≤ 25 tok | — | cumple | sí |

**There is no reading of the rule that turns −2,38 into +2,00.** R38 requires **+2,00 of system**
per release or the release is **not** emitted as a minor.

## 2 · Why this round does not move the figure, which is the whole point

The round opened with a trigger that can be read without adjectives:

> *«that the tissue beats the router on at least 60 of 140 tasks — or that it be published with a
> table that it cannot».*

**The second happened.** Phase 2 measured five aggregation strategies against their ablation and
**none beat the router**: `seleccion` +0, `consenso_numerico` +0, `consenso_textual` +0,
`union_corroborada` −11, `fusion_conclusion` −7. Nothing is wired, because there is no positive net
to wire (R164).

**A release whose product did not change is a patch.** Not a minor with a long explanation.

## 3 · The seven predictions, one per row (R108)

| # | predicción | medido | veredicto |
| --- | --- | --- | --- |
| **P1** | margen de puntos 0,0492 ± 0,002 | **0,04918** | **cumplida** |
| **P2** | el tejido gana ≥ 17 de 22 discordantes | **11 de 22** (la mejor: `seleccion`, `consenso_textual`) | **falsada** |
| **P3** | los tokens suben ≤ +15 % | `fusion_conclusion` **+214,5 %** · `union_corroborada` −20,6 % | **falsada** |
| **P4** | la ablación nombra la causa y el delta ≥ 0,10 | causa **`composicion`** nombrada; delta **−11 / −7** (negativo) | **falsada** |
| **P5** | las dos fuentes con `fuente_retirada: false` y una ≥ 1,0 | **las dos**, con **1,9672** y **1,8590** | **cumplida** |
| **P6** | cierra < 70,92 y no se emite `v4.4.0` | **69,27** | **cumplida** |
| **P7** | censo medido y **≥ 40** lotes posibles | **896 de 911 · 937 949 palabras · 469,0 h**; **6 lotes** | **cumplida en la cifra, falsada en el número de lotes** |

**Three fulfilled, three falsified, one half.** And the three falsified are the three that mattered:
P2 and P3 are *the proof of the product*, and P4 is *the name of the cause*. A round that falsifies
its own proof and publishes it is doing the only thing it can do; a round that published P2 as met
would be the round-95 error with a new subject.

### 3.1 · The falsified ones, with their table and not with prose (R108)

| estrategia | compone | tejido | router | ventaja | `p` | tokens | veredicto |
| --- | :---: | ---: | ---: | ---: | ---: | ---: | --- |
| `seleccion` (ablación) | no | 11 | 11 | **+0** | 1,0 | 2 366 | empata |
| `consenso_numerico` | sí | 10 | 10 | **+0** | 1,0 | 2 459 (+3,9 %) | empata |
| `consenso_textual` | sí | 11 | 11 | **+0** | 1,0 | 2 381 (+0,6 %) | empata |
| `union_corroborada` | sí | 8 | 19 | **−11** | 0,0522 | 1 879 (−20,6 %) | **pierde** |
| `fusion_conclusion` | sí | 7 | 14 | **−7** | 0,1892 | 7 442 (**+214,5 %**) | **pierde** |

**P2 falsified:** the best result is 11 of 22, which is the ablation's own result. **P3 falsified:** the
documented lever costs **+214,5 %** of tokens, which is round 95's lesson again — winning by writing
more is the `MockEvaluator` of round 56 with another name. **P4 falsified:** the mechanism *does*
produce a difference, and it is **negative**.

## 4 · Options considered

| opción | motivo del descarte |
| --- | --- |
| **A** · `v4.4.0` porque la ronda midió cinco estrategias | medirlas es valioso y **no es capacidad**: la cifra abre y cierra en 69,27, delta **+0,00** |
| **B** · `v4.4.0` porque el cuello quedó nombrado | nombrarlo es el resultado científico de la ronda y **no es capacidad**. Es exactamente la opción B del ADR 0216, que se descartó allí por el mismo motivo |
| **C** · `v4.4.0` porque el margen del minor está corregido | corregir una etiqueta **no es un punto**: Δ **+0,00** (ADR 0218) |
| **D** · no emitir release | el trabajo está hecho, publicado y medido; R28 pide emitir con el backlog gestionado |
| **E** · emitir `v4.3.14` (parche) con lo medido y lo falsado | **elegida** |

**Option B is the trap this round exists to close.** Three consecutive rounds said *«el eje se midió
mejor»* and called it progress; this round measures the mechanism and finds the tissue **loses**, so
calling that a minor would be counting the diagnosis as the cure.

## 5 · The decision

**Emit `v4.3.14`.** Patch. The capacity does not move, the product does not move, and the round says so
with both deltas published (R103) because one alone flatters.

**What the round does deliver, and it is not capacity:**

1. **The neck is named**: `composicion`, with five strategies and their figures (ADR 0221).
2. **The margin has its unit**: 0,0492 points, not 3,9836 (ADR 0217, R168).
3. **The two conditions are one table**: 72,6033 crosses the release and not the purchase condition
   (ADR 0220, R171).
4. **The translation is measured**: 469,0 h, one document done, five lotes with their price (ADR 0219,
   R170).

## 6 · The budget, declared and executed (R166)

| fase | declarado | ejecutado | devuelto |
| --- | ---: | ---: | ---: |
| 2 · el tejido contra el router | 280 | **0** | 280 |
| 3 · las dos fuentes | 140 | **0** | 140 |
| margen | 40 | **0** | 40 |
| **total** | **460** | **0** | **460** |

**Zero generations, and not by accident.** The two phases that declared generations found that the
data was already on disk: `emergence-raw-v2.json` carried the 840 rows and `calidad-banco-v94.json`
carried the 140 tasks. **Spending 420 generations to re-measure what is already measured would have
been the error of buying the same answer twice** — and the artifact says so where the budget is
declared, not after the fact.

## 7 · What this release does not do

- **It does not buy hardware** (360 USD, 108 USD/point): the decision is the owner's (R171.3).
- **It does not lower condition A** of ADR 0061 to make the purchase fit (R171.4).
- **It does not wire the mechanism** (R164).
- **It does not fill in the blind sheet** of `creatividad` (R125).
- **It does not move R38**: 70,92 is 70,92.

## 8 · How it is verified

```bash
.venv/Scripts/python.exe scripts/check-capacity-delta.py --json     # -2.38 de sistema
.venv/Scripts/python.exe scripts/release-v96.py                     # regenera examples/release-v96.json
.venv/Scripts/python.exe scripts/check_versions.py                  # la version se declara una vez
bash scripts/verify.sh                                              # [149/149]
```
