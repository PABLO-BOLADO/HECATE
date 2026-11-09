# Cadencia de la ronda 89 · un commit y un push por fase

> **R128** ([ADR 0160](../adr/0160-commit-per-phase.md)) y **R127** ([ADR 0158](../adr/0158-push-cadence.md)).
> **R109** y **R110** intactas: `git push` es la puerta y `EXIT=0` solo cuenta con `[N/N]` verde.

## El coste que se ahorra, medido

| cadencia | commits | pushes | espera de puerta |
| --- | ---: | ---: | --- |
| un push por ticket | 74 | 74 | **74 × 25–45 min = 30–55 h** |
| un push por fase (ronda 88) | 17 | 3 | ~1 h |
| **un commit y un push por fase (ronda 89)** | **6** | **6** | **6 × 25–45 min = 2,5–4,5 h** |

El gate de datos de la ronda 88 costó **249,9 s** (`pytest` 125,3 s, `mypy` 49,3 s) y el gate
completo **≈ 27 min**. La espera de la ronda 89 se mide y se publica contra el criterio de P6
(≤ 8 h).

## Las seis fases

| fase | tickets | trabajo | est. h | sha | preflight (ms) |
| --- | ---: | --- | ---: | --- | ---: |
| **Fase 0** | 12 | baseline, 8 ADR, gate 112, ledger y traspaso probado | 8 | *(se escribe tras el push)* | 9 907 |
| **Fase 1** | 9 | la condición derivada y la errata | 7 | — | — |
| **Fase 2** | 19 | corrección mutua: verificador, contraste, ablaciones | 16 | — | — |
| **Fase 3** | 11 | el pool medido por célula | 8 | — | — |
| **Fase 4** | 11 | la reproducción en los 4 bancos | 8 | — | — |
| **Fase 5** | 12 | re-medición, cierre y release | 9 | — | — |
| **total** | **74** | | **56** | | |

**El `sha` de una fase se escribe DESPUÉS de su push** (R129 obligación 5): un sha escrito antes es
una promesa, no un registro. Consecuencia mecánica y declarada: **la última fase cerrada puede no
tener sha todavía**, y es la única a la que se le admite. Las anteriores no tienen esa excusa porque
su sha ya existía cuando se cerró la siguiente. `check-constancia.py` y `check-rules.py
--solo-commit-fase` implementan exactamente esa excepción, y solo esa.

## El preflight, con sus comandos y sus tiempos

`bash scripts/preflight.sh` — **9 907 ms** en la ronda 88 con el árbol sano (criterio de P1: < 90 s).

| comando | qué caza |
| --- | --- |
| `ruff check` | lint del plano de datos |
| `ruff format --check` | formato, **incluidos los bloques ```python de los `.md`** |
| `cargo fmt --check` | formato del plano de control |
| `check-rules.py` | las reglas no negociables |
| `check_metrics.py` | deriva entre `metrics.json` y la documentación |
| `audit-tickets.py` | huérfanos |

**`HECATE_FAST` está prohibido en el push** y `verify.sh` aborta si va con `VERIFY_HOOK=1`: el paso
que se salta es siempre el que hacía falta.

## La secuencia de cierre, literal

```bash
# 1 · el árbol, antes de nada
python scripts/estado-ronda.py           # donde estoy
bash scripts/preflight.sh                # el árbol esta sano (10 s)

# 2 · cerrar la fase
python scripts/check-constancia.py       # ninguna fase sin artefacto, orden monotono
python scripts/check-fase.py <N>         # cada ticket cerrado tiene su artefacto
bash scripts/preflight.sh                # verde o no se commitea

# 3 · un commit, con pathspec explicito
git commit -F /c/tmp/msg89-f<N>.txt -- <rutas>

# 4 · un push, con el candado y desde el worktree
bash scripts/push-lock.sh -- bash scripts/gate-worktree.sh --push

# 5 · leer el veredicto EN EL LOG, no en el codigo de salida
grep -a "TODO EN VERDE\|FALLIDA\|\[112/112\]\|main -> main" /c/tmp/push-f89-f<N>.log

# 6 · solo entonces, el sha en el ledger
```

**El paso 5 no es opcional.** En la ronda 88 el push devolvió `EXIT=1` y **sí había publicado** el
commit; el `origin/main` local decía `0 1` mintiendo. La verdad la da `git ls-remote`.

## Lo que se pierde

**El bisecado por ticket.** Un rojo en la fase 3 hay que buscarlo entre 11 y 19 tickets. Se compensa
con el preflight (10,5 s, seis comprobaciones) y con `check-fase.py` + `check-constancia.py`: lo que
rompe el 80 % de los commits —formato, lint, métricas, tickets— se caza antes del commit.

## Lo que NO cambia

- **Los pasos suben de 105 a 113.** «Un commit por fase» cambia *cuántos* commits, no *qué* se
  comprueba.
- **El tag sigue exigiendo la puerta completa sobre árbol limpio.** En la ronda 88, la etiqueta de
  `v4.3.6` tuvo que esperar a que se commitearan cinco correcciones documentales.
- **`gate-worktree.sh` sigue verificando el commit, no el árbol de trabajo** (R122).
