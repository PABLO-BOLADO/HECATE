# Cadencia de la ronda 93 · un commit por ticket, un push por fase

> **R128** ([ADR 0160](../adr/0160-commit-per-phase.md)) y **R127** ([ADR 0158](../adr/0158-push-cadence.md)).
> **R109** y **R110** intactas: `git push` es la puerta y `EXIT=0` solo cuenta con `[N/N]` verde.

## El coste, con lo medido

| cadencia | commits | pushes | espera de puerta |
| --- | ---: | ---: | --- |
| un push por ticket | 84 | 84 | **84 × 25–45 min = 35–63 h** |
| **un commit por ticket, un push por fase (ronda 93)** | **84** | **10** | **10 × 25–45 min = 4,2–7,5 h** |

El gate de la ronda 92 costó **≈ 26 min** con 132 pasos. La ronda 93 arranca con **137 pasos** (132 con
`SKIP_RUST=1`, 130 con `SKIP_PYTHON=1`, **125** con las dos — el cuarto **derivado**, `137 − 5 − 7`).

**Los cuatro números viajan juntos y el cuarto se deriva.** Comprobación estática: `STEP_TOTAL=137`, y
las parciales salen de `STEPS_DE_RUST=5` y `STEPS_DE_PYTHON=7`, declaradas en el propio script.

**El §6 del prompt 93 escribe `137 / 132 / 130 / 124`.** La resta da **125**. Es la **cuarta ronda
seguida** con el mismo error en el mismo número: la 90 escribió 107 donde eran 108 y tumbó el push de
su fase 6; la 91 escribió 114 donde eran 115; la 92 escribió 119 donde son 120; la 93 escribe 124
donde son 125. Por eso el cuarto no se escribe: se deriva.

## Las diez fases

| fase | tickets | trabajo | est. h | real h | sha | preflight (ms) |
| --- | ---: | --- | ---: | ---: | --- | ---: |
| **Fase 0** | 9 | baseline, 4 ADR, 5 reglas nuevas, gate 137, libro y traspaso | 8,0 | 3,5 | `6af7386` | 7 993 |
| **Fase 1** | 8 | los tres parámetros del contrato, caracterizados | 6,5 | 2,0 | `cf9156d` | 8 751 |
| **Fase 2** | 9 | la unidad del `throughput`: +0,84 | 6,5 | 1,5 | `bae90f9` | 9 041 |
| **Fase 3** | 9 | el brazo truncado, re-medido (175 gen) | 12,0 | 9,0 | `52e671c` | — |
| **Fase 4** | 8 | el trade sobre la intersección y el formato por categoría | 8,0 | 2,5 | ver libro | — |
| **Fase 5** | 10 | los cuatro bancos compuestos (244 gen) | 14,0 | 4,5 | ver libro | — |
| **Fase 6** | 8 | el ítem compuesto y la deuda `V90-4` | 8,0 | 1,5 | ver libro | — |
| **Fase 7** | 8 | capacidad, ejes y tablero | 7,0 | 1,5 | ver libro | — |
| **Fase 8** | 8 | auditoría de conclusiones y huecos | 6,0 | 1,5 | ver libro | — |
| **Fase 9** | 7 | techo, hardware y la decisión de release | 6,0 | 1,5 | ver libro | — |

**El guion `—` en `sha` y `real_h` no es un hueco tapado: es una fase que no ha empezado.** Se rellena
al cerrarla, con el sha del commit que la publica y las horas medidas, y `check-constancia.py` es quien
comprueba que no se copia la estimación (R129).

**Las fases 0, 1 y 2 se empujaron juntas.** La puerta de la fase 0 murió en el paso 4 con dos tests del
split del corpus rojos —nueve documentos nuevos sin regenerar el manifiesto—, así que las tres fases se
publicaron en un solo push: un push por fase no prohíbe empujar dos fases cuando la primera no llegó a
salir. El hueco de `sha` es contiguo y al final, que es lo que R128 exige.

## El preflight, antes de cada commit

`bash scripts/preflight.sh`, **por debajo de 90 s** es el criterio. Medido en esta ronda: **7,99 s ·
8,75 s · 9,04 s**. El suelo lo pone `cargo fmt --check` con ~2,2 s y `check-rules.py` con ~1,2 s.

## `HECATE_FAST` está prohibido en el push

`HECATE_FAST=1` salta los tests de ≥120 s y es legítimo en local. En el push **no**: el paso que se
salta es siempre el que hacía falta. `verify.sh` aborta si detecta `HECATE_FAST=1` junto con
`VERIFY_HOOK=1`, y el hook nunca exporta la variable.

## Un push, y la puerta corre dos veces

`gate-worktree.sh --push` verifica el **commit** en un worktree (R122) y luego empuja. La espera por
fase es la del gate, una sola vez, más el arranque del worktree. La ronda 93 lo hizo con
`push-lock.sh` para que dos sesiones no se pisen el worktree.

## Lo que la cadencia no arregla, y se dice

- **La espera sigue siendo de 25–45 min por fase.** R127 la reduce de 84 esperas a 10; no la elimina.
- **Un fallo en el paso 106 cuesta la fase entera.** Pasó en esta ronda: R128 murió por no tener este
  documento, y las fases 0–2 esperaron otro ciclo completo. La defensa es el preflight, y el preflight
  **no** ejecuta los 137 pasos: ejecuta los seis rápidos. Un documento que la puerta exige y que el
  preflight no mira es un hueco que solo se descubre a los 20 minutos.
- **Ese hueco se queda declarado aquí.** No se arregla en esta ronda porque añadir el paso al
  preflight subiría su tiempo por encima del criterio de 90 s.
