# Cadencia de la ronda 95 · un commit por fase, un push por bloque

> **R127** ([ADR 0158](../adr/0158-push-cadence.md)) y **R128** ([ADR 0160](../adr/0160-commit-per-phase.md)).
> **R109** y **R110** intactas: `git push` es la puerta y `EXIT=0` solo cuenta con `[N/N]` verde.

## El coste, con lo medido

| cadencia | commits | pushes | espera de puerta |
| --- | ---: | ---: | --- |
| un push por ticket | 86 | 86 | **86 × 25–45 min = 36–65 h** |
| **un commit por fase, un push por bloque (ronda 95)** | **10 + los de corrección** | **4** | **4 × 25–45 min = 1,7–3,0 h** |

La ronda 95 arranca con **141 pasos** y los cierra en **143** (`R163` en la fase 1 y `R165` en la
fase 2). Lo que la puerta mide hoy:

| número | valor | de dónde sale |
| --- | ---: | --- |
| pasos totales | **143** | `STEP_TOTAL` en `verify.sh` |
| sin Rust | **138** | `143 − STEPS_DE_RUST` (5) |
| sin Python | **136** | `143 − STEPS_DE_PYTHON` (7) |
| con las dos | **131** | **derivado**, `143 − 5 − 7` |

**Los cuatro números viajan juntos y el cuarto se deriva.** Un número escrito a mano al lado de los
otros tres se queda atrás en cuanto uno se mueve, y se queda atrás en la dirección que no se nota.

## Las diez fases

| fase | tickets | trabajo | est. h | real h | sha | preflight (ms) |
| --- | ---: | --- | ---: | ---: | --- | ---: |
| **Fase 0** | 8 | la base, la puerta y el contador | 7,0 | 1,2 | `ad8ac4c` | 3 324 |
| **Fase 1** | 8 | H1 · dónde se van los tokens (0 gen) | 6,0 | 2,5 | `b95ce70` | 3 173 |
| **Fase 2** | 8 | H3 · la fórmula efectiva y las dos categorías ilegibles | 5,0 | 2,0 | `ee9ebba` | 3 195 |
| **Fase 3** | 10 | H2 · el eje de capacidad sobre 140 tareas (140 gen) | 10,0 | — | — | — |
| **Fase 4** | 12 | los tres formatos × 2 categorías (120 gen) | 12,0 | — | — | — |
| **Fase 5** | 10 | el ganador sobre el banco entero (140 gen) | 12,0 | — | — | — |
| **Fase 6** | 10 | la manifestación de los cuatro ejes | 8,0 | — | — | — |
| **Fase 7** | 10 | la deuda del traspaso | 6,0 | — | — | — |
| **Fase 8** | 4 | techo, hardware y la decisión | 5,0 | — | — | — |
| **Fase 9** | 6 | release, puerta y traspaso | 6,0 | — | — | — |

**El guion `—` en `sha` y `real_h` no es un hueco tapado: es una fase que no ha empezado.** Se
rellena al cerrarla, con el sha del commit que la publica y las horas medidas.

## Los pushes, y por qué son cuatro y no diez

El prompt 95 planifica diez pushes. **La ronda hace cuatro**, y el motivo está medido en la 94: se
perdieron tres ciclos de 30 minutos esperando pushes de fases que no habían gastado una sola
generación.

| push | fases que publica | qué lleva | por qué se agrupan |
| ---: | --- | --- | --- |
| **1** | 0 + 1 + 2 | la base, H1 y H3 | **cero generaciones en las tres.** Agruparlas no retrasa ninguna medida |
| **2** | 3 + 4 | el eje sobre 140 y los tres formatos (260 gen) | las dos son generación y comparten motor encendido |
| **3** | 5 + 6 | el ganador sobre el banco y la manifestación de los ejes | la 6 interpreta los artefactos de la 3 y la 5 |
| **4** | 7 + 8 + 9 | la deuda, el techo y el release | el release cierra la ronda: su puerta es la definitiva |

**Un push por fase no prohíbe agrupar fases.** Lo que R127 prohíbe es **un push por ticket**, y lo
que R110 prohíbe es dar por verde un log que no acaba en `[N/N]`.

## El preflight, antes de cada commit

`bash scripts/preflight.sh`, **por debajo de 90 s** es el criterio. Medido en esta ronda: **3,32 s** en
la fase 0, **3,17 s** en la 1 y **3,20 s** en la 2. Cinco comprobaciones: `ruff check`,
`ruff format --check`, `cargo fmt --check`, `check-rules.py`, `check_metrics.py`, `audit-tickets.py`.

**Y se ha visto en rojo seis veces sin provocarlo**, que es la prueba de que no está de adorno:

| rojo | qué cazó |
| --- | --- |
| 1 | un script nuevo sin formatear (`ruff format --check`) |
| 2 | `B905 zip() without an explicit strict=` |
| 3 | `F841` una variable asignada y no usada ×2 |
| 4 | `E501` líneas de 101 caracteres, cuatro veces |
| 5 | `ISC004` concatenación implícita sin paréntesis |
| 6 | `check_metrics.py`: `docs_count` y `adr_count` desfasados tras crear el ADR |

## `HECATE_FAST` está prohibido en el push

`HECATE_FAST=1` salta los tests de ≥120 s y es legítimo en local. En el push **no**: el paso que se
salta es siempre el que hacía falta. `verify.sh` aborta si detecta `HECATE_FAST=1` junto con
`VERIFY_HOOK=1`, y el lanzador de esta ronda (`/c/tmp/lanzar-puerta-v95-p1.sh`) hace `unset` de las
dos antes de llamar a la puerta.

## Lo que esta ronda aprendió sobre la puerta, y cuesta una hora si se descubre a la mitad

1. **La cascada de cifras son cuatro pasos, siempre los cuatro.** En la fase 2 se ejecutaron tres y
   se saltó `build-corpus-split.py`; la puerta abortó en el paso 4 con dos tests del plano de datos
   (`874 != 878`) y hubo que rehacer la corrida entera. Ninguno de los otros tres pasos mira el
   corpus.
2. **`--push` cuesta dos corridas completas** (`gate-worktree.sh` verifica, y el hook `pre-push`
   vuelve a verificar porque R109 pide que la puerta sea el push). Es lo que el propio script
   documenta: *«Son dos corridas completas: 2 x 27-45 min»*.
3. **Una regla nueva sin su artefacto de ronda rompe la puerta y no el preflight.** `R128` lee
   `docs/operations/cadencia-v{r}.md` y, si no existe, **cae al de la ronda 89** —que tiene seis
   fases— y compara contra el libro de la 95, que tiene diez. El preflight no lo ve porque
   `check-rules.py` solo ejecuta el grupo por omisión. **Este documento es la respuesta a ese rojo.**
4. **El árbol de trabajo y el worktree no son el mismo árbol.** La puerta verifica el commit en el
   worktree (R122), pero el hook `pre-push` exige `git status --porcelain` vacío en el árbol
   principal: un fichero reindentado por el formateador externo tumba el push después de 26 minutos.
