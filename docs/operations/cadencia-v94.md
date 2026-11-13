# Cadencia de la ronda 94 · un commit por fase, un push por bloque

> **R127** ([ADR 0158](../adr/0158-push-cadence.md)) y **R128** ([ADR 0160](../adr/0160-commit-per-phase.md)).
> **R109** y **R110** intactas: `git push` es la puerta y `EXIT=0` solo cuenta con `[N/N]` verde.

## El coste, con lo medido

| cadencia | commits | pushes | espera de puerta |
| --- | ---: | ---: | --- |
| un push por ticket | 84 | 84 | **84 × 25–45 min = 35–63 h** |
| **un commit por fase, un push por bloque (ronda 94)** | **10** | **5** | **5 × 25–45 min = 2,1–3,8 h** |

El gate de la ronda 93 costó **≈ 26 min** con 132 pasos. La ronda 94 arranca con **138 pasos**
(**133** con `SKIP_RUST=1`, **131** con `SKIP_PYTHON=1`, **126** con las dos — el cuarto **derivado**,
`138 − 5 − 7`).

**Los cuatro números viajan juntos y el cuarto se deriva.** Comprobación estática: `STEP_TOTAL=138`, y
las parciales salen de `STEPS_DE_RUST=5` y `STEPS_DE_PYTHON=7`, declaradas en el propio script.

**El paso 138 es nuevo y es R161.** Se añadió en la fase 2, cuando la comprobación de la cifra única se
escribió: una regla sin paso en la puerta es un control que existe y no gobierna, que es justo lo que
R161 denuncia. El §10 del prompt 94 dice que los pasos **suben** (137 → 138), no bajan.

## Los pushes, y por qué son cinco y no seis

El prompt 94 planifica seis pushes. **La ronda hace cinco**, y el motivo está medido: la ronda 93
perdió tres ciclos de 30 minutos esperando pushes de fases que no habían gastado una sola generación.

| push | fases que publica | qué lleva | por qué se agrupan |
| ---: | --- | --- | --- |
| **1** | 0 + 1 + 2 + 3 | la base, origin, la cifra única y la función que no medía | **0 generaciones en las cuatro.** Agruparlas no retrasa ninguna medida |
| **2** | 4 | las 140 tareas con el contrato v94 (280 gen) | es la pieza central y merece su propia puerta |
| **3** | 5 + 6 | cablear el contrato y la categoría que falta | la 6 depende de los artefactos de la 4, y la 5 los cablea |
| **4** | 7 | el formato por categoría (80 gen) | palanca independiente, con su propio riesgo |
| **5** | 8 + 9 | la condición, el comparador y el release | el release cierra la ronda: su puerta es la definitiva |

**Un push por fase no prohíbe empujar dos fases cuando ninguna de las dos ha gastado presupuesto.** Lo
que R127 prohíbe es **un push por ticket** y lo que R110 prohíbe es dar por verde un log que no acaba
en `[N/N]`.

## Las diez fases

| fase | tickets | trabajo | est. h | real h | sha | preflight (ms) |
| --- | ---: | --- | ---: | ---: | --- | ---: |
| **Fase 0** | 6 | la puerta y la base: T1 a T6 | 6,0 | 0,5 | `c937557` | 4 077 |
| **Fase 1** | 4 | H4: la base en origin | 1,0 | 0,4 | `77edcd0` | 7 159 |
| **Fase 2** | 4 | H3: una sola cifra en el canónico | 1,0 | 0,6 | ver libro | 7 159 |
| **Fase 3** | 8 | H2: la función que no usaba sus argumentos | 3,0 | — | — | — |
| **Fase 4** | 14 | H1: las 140 tareas con el contrato v94 (280 gen) | 14,0 | — | — | — |
| **Fase 5** | 10 | H1 bis: cablear el contrato en la fórmula | 4,0 | — | — | — |
| **Fase 6** | 8 | `cobertura_de_categorias` y la categoría que falta | 1,5 | — | — | — |
| **Fase 7** | 10 | el formato por categoría · la ruta B (80 gen) | 4,0 | — | — | — |
| **Fase 8** | 12 | H5: la condición imposible y el comparador | 2,5 | — | — | — |
| **Fase 9** | 8 | release, traspaso y cierre | 2,0 | — | — | — |

**El guion `—` en `sha` y `real_h` no es un hueco tapado: es una fase que no ha empezado.** Se rellena
al cerrarla, con el sha del commit que la publica y las horas medidas, y `check-constancia.py` es quien
comprueba que no se copia la estimación (R129).

## El preflight, antes de cada commit

`bash scripts/preflight.sh`, **por debajo de 90 s** es el criterio. Medido en esta ronda: **4,08 s ·
7,16 s · 4,08 s**. El suelo lo pone `cargo fmt --check`, que esta ronda tarda entre 0,9 y 8,3 s según
lo que haya en `target`.

**La cifra de 14 439 ms de la fase 0 no es un error de medida:** es el preflight con la caché de
`cargo fmt` fría tras un push de 30 minutos. El mismo comando, en caliente, tarda 4 s. Se publican las
dos porque las dos ocurrieron.

## `HECATE_FAST` está prohibido en el push

`HECATE_FAST=1` salta los tests de ≥120 s y es legítimo en local. En el push **no**: el paso que se
salta es siempre el que hacía falta. `verify.sh` aborta si detecta `HECATE_FAST=1` junto con
`VERIFY_HOOK=1`, y el hook nunca exporta la variable.

## Lo que la cadencia no arregla, y se dice

- **La espera sigue siendo de 25–45 min por push.** Cinco pushes son **2 a 4 horas** de puerta. No se
  elimina: se reduce.
- **Un fallo en el paso 138 cuesta el bloque entero.** Pasó en la ronda 93 con el paso 4 —un ADR sin
  indexar tumbó el push de la fase 9— y la defensa es el preflight, que **no** ejecuta los 138 pasos.
- **Ese hueco se queda declarado aquí.** El preflight tarda 4 s y la puerta 26 min: la diferencia son
  los tests y los 109 pasos de reglas, y ninguna de las dos cosas cabe en el hueco de un commit.
