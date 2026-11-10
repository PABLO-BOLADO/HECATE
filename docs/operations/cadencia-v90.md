# Cadencia de la ronda 90 · un commit y un push por fase

> **R128** ([ADR 0160](../adr/0160-commit-per-phase.md)) y **R127** ([ADR 0158](../adr/0158-push-cadence.md)).
> **R109** y **R110** intactas: `git push` es la puerta y `EXIT=0` solo cuenta con `[N/N]` verde.

## El coste, con lo medido en esta ronda

| cadencia | commits | pushes | espera de puerta |
| --- | ---: | ---: | --- |
| un push por ticket | 78 | 78 | **78 × 25–45 min = 32–59 h** |
| **un commit y un push por fase (ronda 90)** | **8** | **8** | **8 × 25–45 min = 3,3–6 h** |

El gate completo de la ronda 89 costó **≈ 27 min** y la ronda 90 arranca con **120 pasos** (115 con
`SKIP_RUST=1`, 113 con `SKIP_PYTHON=1`, **108** con las dos). El preflight de esta ronda se midió en
**6,4 s** y en **4,2 s**: el criterio de P6 (≤ 8 h de espera total) se cumple con holgura.

**La ronda 90 empuja 8 veces, no 78.** Es la diferencia entre caber en una sesión y no caber.

## Las ocho fases

| fase | tickets | trabajo | est. h | real h | sha | preflight (ms) |
| --- | ---: | --- | ---: | ---: | --- | ---: |
| **Fase 0** | 10 | baseline, 5 ADR, 7 reglas nuevas, gate 120, ledger y traspaso | 7,25 | 2,5 | `6bed948` | 6 403 |
| **Fase 1** | 8 | la auditoría de 25 fuentes y el tablero por producto | 5,25 | 1,5 | `3f96fca` | 4 160 |
| **Fase 2** | 10 | `calidad_del_banco` con el juez vigente: P1 falsada | 7,0 | 2,0 | — | — |
| **Fase 3** | 10 | latencia y tokens con rango: P2 y P3 | 7,75 | — | — | — |
| **Fase 4** | 12 | la consulta adaptativa y su ablación | 10,0 | — | — | — |
| **Fase 5** | 8 | el pool, la versatilidad y el techo | 7,0 | — | — | — |
| **Fase 6** | 10 | el banco ciego y la etiqueta humana | 8,0 | — | — | — |
| **Fase 7** | 10 | re-medición, cierre y release | 8,0 | — | — | — |
| **total** | **78** | **8 commits · 8 pushes** | **60,25** | en curso | | |

**El `sha` de una fase se escribe DESPUÉS de su push** (R129 obligación 5): un sha escrito antes es
una promesa, no un registro.

**La fase 1 necesitó dos commits, y fue la puerta quien lo exigió.** El primero (`f46fd74`) murió en
el paso 114 porque R135 pedía tres puestos del tablero en el mismo fichero y el tablero real da dos.
La corrección del control es un commit aparte (`3f96fca`) que se empuja con la misma fase, porque
**un push por fase no significa un commit por fase**: la fase no estaba publicada y el arreglo
pertenece a ella. Lo que R128 prohíbe es un push por ticket.

## El preflight, con sus comandos y sus tiempos

```bash
bash scripts/preflight.sh
```

| comprobación | tiempo |
| --- | ---: |
| `ruff check` | 220 ms |
| `ruff format --check` | 163 ms |
| `cargo fmt --check` | 771 ms |
| `check-rules.py` | 478 ms |
| `check_metrics.py` | 211 ms |
| `audit-tickets.py` | 1 889 ms |
| **total** | **4 160 ms** |

El criterio es **< 90 s**. Se cumple por un factor de veinte.

**`HECATE_FAST` está prohibido en el push** y `verify.sh` aborta si va con `VERIFY_HOOK=1`: el paso
que se salta es siempre el que hacía falta.

## La secuencia de cierre, literal

```bash
# 1 · el árbol, antes de nada
git status --porcelain          # tiene que estar vacío salvo lo de esta fase

# 2 · cerrar la fase: el ledger y el acta, y la cascada DESPUÉS del último .md
git add -A
bash scripts/count-tests.sh
python scripts/build-corpus-split.py
python scripts/sync_metrics.py
python scripts/check_metrics.py

# 3 · un commit, con pathspec explicito (nunca `git add -A` en el commit)
bash scripts/preflight.sh
git commit -F /c/tmp/msg90-fN.txt -- <rutas>

# 4 · un push, con el candado y desde el worktree
bash scripts/push-lock.sh -- bash scripts/gate-worktree.sh --push

# 5 · leer el veredicto EN EL LOG, no en el codigo de salida
grep -E "^\[[0-9]+/" C:/tmp/push90-fN.log | tail -1     # tiene que ser [120/120]
tail -3 C:/tmp/push90-fN.log                             # «push autorizado»

# 6 · solo entonces, el sha en el ledger
```

**El paso 5 no es ceremonia.** En la fase 1 de esta ronda, `EXIT REAL=1` decía la verdad y el log lo
explicaba: el paso 114 en rojo. Leer solo el código de salida habría dado el mismo veredicto sin decir
cuál de los 120 pasos había caído.

## Lo que se pierde

- **Un push por fase significa que un defecto de la puerta cuesta la fase entera.** Pasó: la fase 1
  no se publicó hasta corregir R135. Con un push por ticket, el ticket se habría quedado atrás solo.
- **La espera se concentra.** 8 esperas de 25–45 min en vez de 78, pero cada una bloquea 10 tickets.

## Lo que NO cambia

- **Un commit atómico por ticket** (R4). El push cambia de cadencia; la atomicidad del commit no.
- **`git push` es la puerta** (R109). No se lanza `verify.sh` a mano y además se empuja.
- **La puerta corre sobre el commit, en un worktree** (R122). El árbol de trabajo puede seguir
  editándose mientras la puerta corre, y es lo que permite preparar la fase siguiente sin esperar.

## El defecto que esta ronda encontró en su propia cadencia

`check-rules.py` resolvía el ledger con una ruta fija: `rounds/v89/ledger.json`. Al abrir la ronda 90
con su propio ledger, **la puerta seguía validando el libro de la ronda anterior**, que estaba
cerrado y verde. Los pasos 127 a 132 daban luz verde sobre trabajo que no comprobaban.

Lo mismo con `presupuesto-generacion-v88.md` (R124) y `cadencia-v89.md` (R127, R128).

Se corrige derivando el número de ronda de lo que hay en `rounds/` y resolviendo cada artefacto por
ronda con retroceso al histórico: **un control que existe y no gobierna la ronda en curso es
exactamente el defecto que R136 y R137 persiguen, pero sobre el propio libro de obra.**
