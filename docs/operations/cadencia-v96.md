# Cadencia de la ronda 96 · un commit por fase, un push por bloque

> **R127** ([ADR 0158](../adr/0158-push-cadence.md)) y **R128** ([ADR 0160](../adr/0160-commit-per-phase.md)).
> **R109** y **R110** intactas: `git push` es la puerta y `EXIT=0` solo cuenta con `[N/N]` verde.

## El coste, con lo medido

| cadencia | commits | pushes | espera de puerta |
| --- | ---: | ---: | --- |
| un push por ticket | 86 | 86 | **86 × 25–45 min = 36–65 h** |
| **un commit por fase, un push por bloque (ronda 96)** | **9 + los de corrección** | **5** | **5 × 25–45 min = 2,1–3,8 h** |

La ronda 96 arranca con **145 pasos** y los cierra en **149** (R168 en la fase 1, R169 en la fase 2,
R170 en la fase 4, R171 en la fase 5). Lo que la puerta mide hoy, tras los pasos de R168 y R169:

| número | valor | de dónde sale |
| --- | ---: | --- |
| pasos totales | **147** | `STEP_TOTAL` en `verify.sh` |
| sin Rust | **142** | `147 − STEPS_DE_RUST` (5) |
| sin Python | **140** | `147 − STEPS_DE_PYTHON` (7) |
| con las dos | **135** | **derivado**, `147 − 5 − 7` |

Al cerrar la ronda, los cuatro viajan juntos a **149 / 144 / 142 / 137**.

**El cuarto número se deriva.** Un número escrito a mano al lado de los otros tres se queda atrás en
cuanto uno se mueve, y se queda atrás en la dirección que no se nota: la ronda 90 anunció 107 pasos
cuando ejecutaba 108 y el push abortó en el hook.

## Las nueve fases

| fase | tickets | trabajo | est. h | real h | sha | preflight (ms) |
| --- | ---: | --- | ---: | ---: | --- | ---: |
| **Fase 0** | 8 | la base, la puerta y el contador | 7,0 | 1,5 | `a51226f` | 4 151 |
| **Fase 1** | 8 | H1 · el margen con su unidad (R168) | 6,0 | — | — | — |
| **Fase 2** | 12 | H2 · que el tejido gane (280 gen) | 14,0 | — | — | — |
| **Fase 3** | 12 | las dos fuentes re-medidas (140 gen) | 12,0 | — | — | — |
| **Fase 4** | 12 | la traducción al inglés, por lotes (R170) | 12,0 | — | — | — |
| **Fase 5** | 10 | las dos condiciones y la decisión (R171) | 8,0 | — | — | — |
| **Fase 6** | 8 | los ejes y la capacidad | 6,0 | — | — | — |
| **Fase 7** | 8 | la cascada, el release y la puerta | 7,0 | — | — | — |
| **Fase 8** | 8 | la deuda y el traspaso | 6,0 | — | — | — |

**El guion `—` en `sha` y `real_h` no es un hueco tapado: es una fase que no ha empezado.** Se
rellena al cerrarla, con el sha del commit que la publica y las horas medidas. Y cuando una fase se
cierra sin haberse empujado todavía, el hueco tiene que ser **contiguo y al final** (el arreglo de la
contradicción R128/R129 que costó un push en la ronda 89).

**Son nueve fases y no diez.** El prompt declara diez y escribe nueve; sus rangos van de T1 a T86 y
suman **86**, no 88. La discrepancia está en
[`desacuerdo-p96.md`](desacuerdo-p96.md) §4 y **gana el árbol**.

## Los pushes, y por qué son cinco y no nueve

El prompt 96 planifica nueve pushes, uno por fase. **La ronda hace cinco**, por el mismo motivo
medido en la 94: cada espera de puerta son 10–26 minutos reales en esta máquina, y agrupar fases
que **no comparten generación** no retrasa ninguna medida.

| push | fases que publica | qué lleva | por qué se agrupan |
| ---: | --- | --- | --- |
| **1** | 0 + 1 | la base y H1 | **cero generaciones en las dos.** H1 solo ejecuta una rampa que ya está en disco |
| **2** | 2 | el mecanismo nuevo (280 gen) | es el único cambio de producto: merece su puerta entera |
| **3** | 3 | las dos fuentes re-medidas (140 gen) | comparte motor encendido con la 2 pero **no su veredicto** |
| **4** | 4 + 5 | la traducción y las dos condiciones | **cero generaciones.** La 5 interpreta artefactos que ya existen |
| **5** | 6 + 7 + 8 | los ejes, el release y el traspaso | el release cierra la ronda: su puerta es la definitiva |

**Un push por fase no prohíbe agrupar fases.** Lo que R127 prohíbe es **un push por ticket**, y lo
que R110 prohíbe es dar por verde un log que no acaba en `[N/N]`.

## El preflight, antes de cada commit

`bash scripts/preflight.sh`, **por debajo de 90 s** es el criterio. Medido en la fase 0: **4,15 s**.
Seis comprobaciones: `ruff check`, `ruff format --check`, `cargo fmt --check`, `check-rules.py`,
`check_metrics.py`, `audit-tickets.py`.

**Y se ha visto en rojo dos veces sin provocarlo**, que es la prueba de que no está de adorno:

| rojo | qué cazó |
| --- | --- |
| 1 | `PLR0911` en `inicia-ledger.py`: siete `return` en `main`. Se sacó la validación a `_validar(plan) -> list[str]` |
| 2 | una línea de más de 100 columnas que `ruff format --check` quería partir |

**Y un rojo que no cazó el preflight, y sí la puerta:** el paso 106 (`R128`) tumbó el push de la
fase 0 porque `docs/operations/cadencia-v96.md` no existía y la regla caía al documento de la ronda
89, que declara seis fases y no nueve. **Es la tercera ronda con la misma trampa** (91, 92 y 96): el
documento de cadencia no está en la lista de artefactos del prompt y la puerta lo exige en el paso
106. **Se escribe en la fase 0, no cuando falla el push.**

## `HECATE_FAST`, y por qué está prohibido en el push

`HECATE_FAST=1` es legítimo en local para iterar el preflight, y **`verify.sh` aborta si va con
`VERIFY_HOOK=1`**: el paso que se salta es siempre el que hacía falta. La prohibición es literal:

> **`HECATE_FAST` prohibido en el push.** El push corre `verify.sh` entero, desde el worktree, sobre
> el commit inmóvil (R122).

## El push que falló, y qué se hizo con él

El primer push de la fase 0 salió **`EXIT_GATE=1`** en el paso **106 de 145**:

```text
[106/145] un commit por fase · el libro de obra dice donde esta la ronda (R128)
  x regla 128: el documento de cadencia no tiene una fila por fase
      fases sin fila: 6, 7, 8
```

**No se publicó nada y no se tocó el commit.** El commit `a51226f` quedó intacto, se escribió este
documento, y se volvió a empujar. **Un rojo en el gate del worktree no invalida el commit: lo que
invalida es publicarlo igualmente** (R109, R110).
