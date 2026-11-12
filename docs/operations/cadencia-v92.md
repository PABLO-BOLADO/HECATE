# Cadencia de la ronda 92 · un commit y un push por fase

> **R128** ([ADR 0160](../adr/0160-commit-per-phase.md)) y **R127** ([ADR 0158](../adr/0158-push-cadence.md)).
> **R109** y **R110** intactas: `git push` es la puerta y `EXIT=0` solo cuenta con `[N/N]` verde.

## El coste, con lo medido en esta ronda

| cadencia | commits | pushes | espera de puerta |
| --- | ---: | ---: | --- |
| un push por ticket | 84 | 84 | **84 × 25–45 min = 35–63 h** |
| **un commit y un push por fase (ronda 92)** | **10** | **10** | **10 × 25–45 min = 4,2–7,5 h** |

El gate de la ronda 91 costó **≈ 26 min** con 127 pasos. La ronda 92 arranca con **132 pasos** (127 con
`SKIP_RUST=1`, 125 con `SKIP_PYTHON=1`, **120** con las dos — el cuarto **derivado**, `132 − 5 − 7`).
Los cinco pasos nuevos añaden un `check-rules.py --solo-*` cada uno, que es el paso más rápido de la
puerta: el presupuesto de espera no se mueve.

**Los cuatro números viajan juntos y el cuarto se deriva.** Comprobación estática, sin correr la
puerta: `grep -cE '^\s*section "' scripts/verify.sh` → **132**, y `STEP_TOTAL=132`. Las parciales salen
de `STEPS_DE_RUST=5` y `STEPS_DE_PYTHON=7`, declaradas en el propio script.

**El §6 del prompt 92 escribe `132 / 127 / 125 / 119`.** La resta da **120**. Es la **tercera ronda
seguida** con el mismo error en el mismo número: la 90 escribió 107 donde eran 108 y tumbó el push de
su fase 6; la 91 escribió 114 donde eran 115; la 92 escribe 119 donde son 120. Por eso el cuarto no se
escribe: se deriva.

## Las diez fases

| fase | tickets | trabajo | est. h | real h | sha | preflight (ms) |
| --- | ---: | --- | ---: | ---: | --- | ---: |
| **Fase 0** | 9 | baseline, 4 ADR, 5 reglas nuevas, gate 132, ledger y traspaso | 7,0 | 2,0 | `d065aaa` | 7 121 |
| **Fase 1** | 8 | los tres contratos de generación, caracterizados | 6,0 | 1,5 | `5f1514d` | 2 940 |
| **Fase 2** | 9 | el cableado de la instrucción en Rust y sus tests | 10,0 | 3,5 | `21ccb0c` | 2 971 |
| **Fase 3** | 8 | extremo a extremo con 40 generaciones | 8,0 | 1,5 | `7bd5f5e` | 2 971 |
| **Fase 4** | 9 | latencia y tokens desde el binario | 9,0 | 1,0 | `3bf1b68` | 2 971 |
| **Fase 5** | 8 | el `throughput` con el protocolo de la latencia | 7,0 | 1,0 | — | — |
| **Fase 6** | 9 | la curva desde el binario, 83 generaciones | 9,0 | 0,6 | — | 516 |
| **Fase 7** | 8 | los seis items del contrato, re-medidos juntos | 8,0 | 0,5 | — | 409 |
| **Fase 8** | 8 | los ejes, la capacidad y el tablero | 7,0 | 0,4 | — | 170 |
| **Fase 9** | 8 | techo, hardware y release `v4.3.10` | 7,0 | 0,5 | — | 130 |
| **total** | **84** | **10 commits · 10 pushes** | **78,0** | en curso | | |

**El reparto lo cuenta el generador, no la cabecera.** `9 + 8 + 9 + 8 + 9 + 8 + 9 + 8 + 8 + 8 = 84`, y
el generador del libro **aborta** si el total o el reparto no cuadran con lo declarado. Las cabeceras de
fase del §6 coinciden una por una con los rangos `T1–T9`, `T10–T17`, `T18–T26`, `T27–T34`, `T35–T43`,
`T44–T51`, `T52–T60`, `T61–T68`, `T69–T76`, `T77–T84`: aquí no hay discrepancia que declarar, y por eso
la ronda declara que **no** la hay en lugar de callarse.

**El `sha` de una fase se escribe DESPUÉS de su push** (R129 obligación 5): un sha escrito antes es una
promesa, no un registro.

**La fase 0 pasó su puerta por los 105 primeros pasos y murió en el 106, exactamente igual que la fase
0 de la ronda 91.** El motivo es el mismo: **R128 exige una fila por fase y este documento no existía**.
La puerta validaba la tabla de otra ronda contra el libro de la 92, que tiene diez fases y no ocho. Es
la segunda ronda seguida en que este paso tumba la primera fase, y por eso queda escrito aquí: **la
fase 0 de una ronda no puede cerrarse sin su `cadencia-v<N>.md`**, y ese fichero no aparece en la lista
de artefactos del prompt. Se añade a la fase 0 en el mismo commit que lo crea.

## El preflight, con sus comandos y sus tiempos

```bash
bash scripts/preflight.sh
```

| comprobación | tiempo (ms) | qué caza |
| --- | ---: | --- |
| `ruff check` | 377 | `E501`, `PLR0912` y el resto de la selección `ALL` |
| `ruff format --check` | 336 | el formato que `ruff check` no ve |
| `cargo fmt --check` | 1 810 | el formato de Rust, incluidos los bloques ```python de los `.md` |
| `check-rules.py` | 944 | las 12 reglas básicas del ADR 0040 |
| `check_metrics.py` | 434 | la deriva entre documentos y `metrics.json` |
| `audit-tickets.py` | 2 538 | los huérfanos y el censo de tickets |
| **total** | **7 121** | **verde** (< 90 s es el criterio de P1) |

**El preflight no corre las reglas `--solo-*`.** Un árbol puede salir verde aquí y morir en el push:
pasó en esta misma ronda con cuatro documentos de la ronda 91 cuyos separadores de tabla estaban en la
forma estándar `| --- |`, que **R141** y **R147** no cuentan porque buscan `startswith("|---")`. La
puerta tarda 25–45 min en decirlo; el preflight, 7 s en no verlo.

> **Actualización (ADR 0196).** Los dos contadores se arreglaron: `_es_separador_de_tabla` acepta las
> dos formas y mantiene el umbral. El formateador externo ya no puede tumbar el push.

## El candado del push, y su falso positivo

`push-lock.sh` toma `.push-lock/` con su `pid` y comprueba si el dueño vive con `kill -0`. **Bajo MSYS,
`kill -0 <pid>` da por vivo un pid de Windows reciclado**: un candado huérfano de un push interrumpido
bloquea el siguiente indefinidamente (`otro push en curso (pid 175): esperando…` en bucle, con `origin`
sin mover y **cero** procesos `git`). Lo correcto es verificar a mano —`git ls-remote` sin mover, cero
procesos `git`, `python` y `cargo`— y retirar el directorio. **No se toca el script a mitad de ronda**:
el defecto es de la comprobación de liveness en este sistema de ficheros, no del candado.
**`HECATE_FAST` está prohibido en el push** y `verify.sh` aborta si va con `VERIFY_HOOK=1`: el paso que
se salta es siempre el que hacía falta. En local es legítimo para no esperar 25 min; en el push que
publica, no. Lo que prohibe el atajo es el **push**, no el trabajo: `HECATE_FAST=1` sobre un árbol que
no se va a empujar ahorra tiempo sin publicar nada, y el candado del hook lo detecta si alguien lo
intenta.
Y una segunda trampa, medida en esta ronda: **matar el proceso padre deja vivos a sus hijos**. Un
`Start-Process` interrumpido dejó **cuatro `verify.sh` y cuatro `python` (pytest y mypy) huérfanos**
corriendo sobre el mismo worktree. Dos suites a la vez doblan el muro (18:40 → 41:58) y se pisan. Antes
de relanzar: contar procesos por línea de comandos, no por nombre.
