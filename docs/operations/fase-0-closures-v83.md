# Cierre de la Fase 0 · ronda 83

- **Reglas**: R51, R55, R89, R97
- **ADR**: [0125](../adr/0125-coherence-vs-random.md) · [0126](../adr/0126-specialist-distinto.md) ·
  [0127](../adr/0127-aggregation-composes.md) · [0128](../adr/0128-judge-correction-vs-agreement.md) ·
  [0129](../adr/0129-diagnose-before-attacking.md)
- **Retractación**: [errata-coherencia-v83.md](../benchmarks/errata-coherencia-v83.md) (R98)

## 1 · Baseline (T1)

| comprobación | valor |
| --- | --- |
| `HEAD` al empezar | `a02f207` · tag `v4.3.1` |
| `origin/main` al empezar | `bd7354f` — **el tag no estaba publicado** |
| acción | `git push origin main` + `git push origin v4.3.1` → `fd5fe7b…` |
| puerta de la ronda 82 | **79/79**, `EXIT=0` |
| árbol antes de tocar | limpio |

**El T1 es bloqueante y lo fue de verdad:** el tag `v4.3.1` existía en local y **no** en `origin`.
Publicarlo fue el primer acto de la ronda, antes de escribir una sola línea.

## 2 · Los diez tickets

| # | ticket | estado | artefacto |
| ---: | --- | --- | --- |
| T1 | baseline físico y los ocho números | `cerrado` | esta tabla |
| T2 | ADR 0125 · R93 coherencia con supervivientes | `cerrado` | `docs/adr/0125-coherence-vs-random.md` |
| T3 | ADR 0126 · R94 `Specialist` distinto | `cerrado` | `docs/adr/0126-specialist-distinto.md` |
| T4 | ADR 0127 · R95 agregación que compone | `cerrado` | `docs/adr/0127-aggregation-composes.md` |
| T5 | ADR 0128 · R96 juez de corrección | `cerrado` | `docs/adr/0128-judge-correction-vs-agreement.md` |
| T6 | ADR 0129 · R97 diagnóstico antes de atacar | `cerrado` | `docs/adr/0129-diagnose-before-attacking.md` |
| T7 | cinco comprobaciones R93–R98 en `check-rules.py` | `cerrado` | seis `--solo-*`, pasos 80–85 |
| T8 | diagnóstico del bug raíz | `cerrado` | `docs/operations/diagnostico-coherencia-v83.md` |
| T9 | experimento controlado de la causa raíz | `cerrado` | `docs/benchmarks/agregacion-v83.md` |
| T10 | consolidación de la Fase 0 | `cerrado` | este documento |

**10 `cerrado`, 0 `falsado`, 0 prohibidos, 0 aplazados.**

## 3 · Lo que la Fase 0 entrega, medido

### 3.1 · La errata (R98)

`v4.3.1` publicó **«coherencia 0,3750 frente a 0,5208: el tejido usa su cómputo peor que el azar»**.
**Era un artefacto.** `usadas / consultadas` cuenta las respuestas **idénticas a la elegida**; como la
elegida es siempre una de las consultadas, el cociente tiene **suelo `1/3`** y **sube cuando el pool es
más redundante**. Su control no barajaba ese estadístico: lo sustituía por `randint(0, 3)`, de media 1,5.

### 3.2 · La métrica nueva (R93)

`supervivientes / consultadas`, suelo **0**, techo 1. Medido sobre los dos bancos ciegos:

| método | ciego-1 | % compone | ciego-2 | % compone |
| --- | ---: | ---: | ---: | ---: |
| `seleccion` | **0,3333** | 0,0 % | **0,3333** | 0,0 % |
| `consenso_numerico` | **0,5500** | 38,8 % | 0,4167 | 21,7 % |
| `consenso_textual` | 0,3833 | 13,8 % | 0,4056 | 20,0 % |
| `union_corroborada` | 0,4833 | 33,8 % | **0,4389** | 30,0 % |

### 3.3 · El control que vale

| control | banco 1 | banco 2 | desenlace |
| --- | ---: | ---: | --- |
| **ablación** | 0,5500 → **0,3333** | 0,4389 → **0,3333** | **`efecto real`** |
| orden barajado | sin cambio | sin cambio | `artefacto` |
| otra tarea | sin cambio | sin cambio | `artefacto` |

**Los dos que fallan, fallan por la misma causa:** la coincidencia entre células es una propiedad **del
par**, no de la tarea ni del orden. **El control que el prompt proponía no funciona y aquí está la cifra.**

### 3.4 · Los cuatro bugs del enunciado

| # | declarado | veredicto | evidencia |
| ---: | --- | --- | --- |
| 1 | la selección prioriza el coste bajo | **`falsado`** | no hay función de coste en la ruta medida |
| 2 | los dos `Specialist` son `qwen2.5-3b` | **`falsado`** | `llama-3.2-3b` (0,7270) y `qwen2.5-3b` (0,6404) |
| 3 | el juez mide acuerdo | **`falsado`** | 100 % verificación factual, 0 % coseno en 140 tareas |
| 4 | la agregación elige y no compone | **`confirmado`** | 1 superviviente de 3 consultadas |

## 4 · Lo que NO se ha conseguido

**R93 no se cumple.** Exige `coherencia ≥ 2/3` en al menos el 50 % de las tareas.

| banco | coherencia | umbral | % que compone | umbral |
| --- | ---: | ---: | ---: | ---: |
| ciego-1 | 0,5500 | 0,6667 | 38,8 % | 50 % |
| ciego-2 | 0,4389 | 0,6667 | 30,0 % | 50 % |

Nivel: **`manifiesta parcial`**. El cuello tiene nombre: **el pool no converge lo suficiente**. Con seis
células que discrepan en la mayoría de las tareas, que dos coincidan es el máximo alcanzable sin una
generación de síntesis.

**Y la cobertura no sube.** `consenso_numerico` da **5,4952** frente a **5,4952** de la selección en el
banco 1 —idéntico— y el tejido sigue en **0,42× y 0,52× la cobertura del router**. Componer corrobora
el error igual que el acierto.

## 5 · Presupuesto de horas (R55)

| ticket | estimado | real | desvío |
| --- | ---: | ---: | ---: |
| T1 | 0,5 | 0,8 | +60 % |
| T2–T6 (cinco ADR) | 2,5 | 3,2 | +28 % |
| T7 (seis comprobaciones + pasos) | 2,0 | 2,6 | +30 % |
| T8 (diagnóstico) | 4,0 | 3,5 | −13 % |
| T9 (experimento) | 4,0 | 4,5 | +13 % |
| T10 (cierre) | 1,0 | 1,0 | 0 % |
| **total** | **14,0** | **15,6** | **+11,4 %** |

**Ningún ticket supera el 2× de R55.** El mayor desvío es el T1 (+60 %), y su causa está identificada:
el tag `v4.3.1` no estaba en `origin` y hubo que publicarlo antes de empezar.

## 6 · Qué habilita esta fase

- **La Fase 1** puede cerrar los tres bugs falsados **con la evidencia de este documento**, sin
  re-medir nada (R14).
- **La Fase 2** arranca con el único bug confirmado y con una métrica que **puede bajar**, que es la
  condición para poder demostrar que la composición funciona.
- **La Fase 5** tiene la errata ya publicada desde el primer commit (R98), no al final.

**Ningún veredicto cierra la línea.**
