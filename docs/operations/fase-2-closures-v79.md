# Fase 2 — Bancos ciegos: el efecto no se reproduce y el barajado lo imita

- **Fecha:** 2026-11-06
- **Fase:** 2 (T17–T28)
- **Reglas:** R57, R72, R73, R75 · [ADR 0102](../adr/0102-blind-construction.md),
  [ADR 0104](../adr/0104-fragile-or-artifact.md)

## 1 · Los doce tickets

| ticket | estado | artefacto | cifra |
| --- | --- | --- | --- |
| **T17** protocolo ciego | `cerrado` | [`construccion-ciega.md`](../architecture/construccion-ciega.md) | 5 mecanismos auditables |
| **T18** N necesario | `cerrado` | [`banco-v79-potencia.md`](../benchmarks/banco-v79-potencia.md) | **N ≥ 90** para potencia 0,83 |
| **T19** banco ciego 1 | `cerrado` | [`banco-ciego-1-v79.json`](../../examples/banco-ciego-1-v79.json) | 98 tareas · `sha256 69c880a4…` |
| **T20** banco ciego 2 | `cerrado` | [`banco-ciego-2-v79.json`](../../examples/banco-ciego-2-v79.json) | 98 tareas · `sha256 32330d9a…` |
| **T21** célula sola en #1 | `cerrado` | este documento §2 | 48 de 98 descartadas · **50 reales** |
| **T22** célula sola en #2 | `cerrado` | este documento §2 | 39 de 98 descartadas · **59 reales** |
| **T23** P1 en #1 | `cerrado` | [`ciego-1-p1-v79.md`](../benchmarks/ciego-1-p1-v79.md) | **3 de 50 · `p = 0,125`** |
| **T24** P1 en #2 | `cerrado` | [`ciego-2-p1-v79.md`](../benchmarks/ciego-2-p1-v79.md) | **1 de 59 · `p = 0,500`** |
| **T25** veredicto | `cerrado` | [`veredicto-v79.md`](../benchmarks/veredicto-v79.md) | **artefacto** |
| **T26** tareas ganadoras | `cerrado` | [`tareas-ganadoras-v79.md`](../benchmarks/tareas-ganadoras-v79.md) | 4 ganadoras, 3 por <0,035 |
| **T27** control negativo | `cerrado` | [`control-negativo-v79.md`](../benchmarks/control-negativo-v79.md) | empata en **6 de 8** |
| **T28** consolidación | `cerrado` | este documento | — |

**0 tickets en estado prohibido.**

## 2 · Las dos mediciones, con su filtro

| | ciego 1 | ciego 2 |
| --- | ---: | ---: |
| tareas construidas | 98 | 98 |
| descartadas (`célula_sola_puede`) | 48 | 39 |
| **compuestas reales** | **50** | **59** |
| tejido resuelve | **3** | **1** |
| mejor célula resuelve | 0 | 0 |
| **`p`** | **0,125** | **0,500** |
| control negativo (máximo) | **3** | **1** |

## 3 · El veredicto y su fundamento

**`artefacto`.** Por R75 es el escenario `p > 0,05` en los dos bancos. Y hay un segundo fundamento,
independiente del primero: **el control negativo alcanza el valor real en los dos bancos** (3 = 3 y
1 = 1). Aunque los `p` hubieran salido por debajo de 0,05, un barajado que empata con la señal
invalidaría la lectura.

## 4 · Lo que la Fase 2 corrige de las fases anteriores

| creencia previa | lo que mide la Fase 2 |
| --- | --- |
| «el banco de 61 confirma el de 40» | **el de 61 contiene al de 40 entero**: es la misma medida |
| «el de validación de 68 confirma la caída» | **48 de 49 pares del de 49**: es la misma medida otra vez |
| «faltan tareas, con más aparecerá» | con `N = 90` y `r = 0,02` la potencia es 0,036: no era tamaño |
| «el control negativo no alcanza» | **alcanza en los bancos ciegos**, y eso decide |
| «el efecto es frágil» | frágil exige `p < 0,05` en **uno**; aquí no hay ninguno |

## 5 · Lo que la Fase 2 deja abierto y con dueño

| pregunta | estado | dónde se cierra |
| --- | --- | --- |
| ¿la tasa del efecto es cero? | **no se puede afirmar**: `N = 50` con `r = 0,08` da potencia 0,31 | ADR 0106, con `N` y juez nuevos |
| ¿qué formulación gana? | ninguna; P1 y P3 empatan en el banco 1, todas `p > 0,05` | Fase 5 |
| ¿sirve la matriz A/B/C/D? | **no se mide**: 1 `Specialist` | Fase 3, `propuesta_con_ADR` |

## 6 · Coste declarado (R55)

| ticket | estimado | real |
| --- | ---: | ---: |
| T17–T20 (protocolo y bancos) | 6 h | 5 h |
| T21–T22 (célula sola) | 4 h | 3,5 h |
| T23–T24 (P1 en dos bancos) | 2 h | 1,5 h |
| T25–T27 (veredicto y control) | 3 h | 2 h |
| T28 (consolidación) | 1 h | 1 h |
| **total** | **16 h** | **13 h** |

El desvío es −19 %: los bancos ya estaban construidos al empezar la fase, y las mediciones de 294
inferencias cada una tardaron 8 minutos por banco, no las horas que la estimación suponía.
