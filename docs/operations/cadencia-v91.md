# Cadencia de la ronda 91 · un commit y un push por fase

> **R128** ([ADR 0160](../adr/0160-commit-per-phase.md)) y **R127** ([ADR 0158](../adr/0158-push-cadence.md)).
> **R109** y **R110** intactas: `git push` es la puerta y `EXIT=0` solo cuenta con `[N/N]` verde.

## El coste, con lo medido en esta ronda

| cadencia | commits | pushes | espera de puerta |
| --- | ---: | ---: | --- |
| un push por ticket | 78 | 78 | **78 × 25–45 min = 32–59 h** |
| **un commit y un push por fase (ronda 91)** | **8** | **8** | **8 × 25–45 min = 3,3–6 h** |

El gate de la ronda 90 costó **≈ 26 min** con 120 pasos. La ronda 91 arranca con **127 pasos** (122 con
`SKIP_RUST=1`, 120 con `SKIP_PYTHON=1`, **115** con las dos — el cuarto **derivado**, `127 − 5 − 7`).
Los siete pasos nuevos añaden un `check-rules.py --solo-*` cada uno, que es el paso más rápido de la
puerta: el presupuesto de espera no se mueve.

**Los cuatro números viajan juntos y el cuarto se mide.** `SKIP_RUST=1 SKIP_PYTHON=1 bash
scripts/verify.sh` terminó en **`[115/115]`** con `EXIT=0` antes de escribir esta tabla. El §6 del
prompt decía 114; la resta da 115 y la puerta lo confirmó. Copiar el 114 habría dejado la puerta
mintiendo sobre su propio recuento, que es lo que tumbó el push de la fase 6 de la ronda 90.

## Las ocho fases

| fase | tickets | trabajo | est. h | real h | sha | preflight (ms) |
| --- | ---: | --- | ---: | ---: | --- | ---: |
| **Fase 0** | 10 | baseline, 6 ADR, 7 reglas nuevas, gate 127, ledger y traspaso | 7,0 | 1,0 | `849b4ef` | 4 581 |
| **Fase 1** | 9 | el instrumento de latencia: medir lo que el producto ejecuta | 8,0 | — | — | — |
| **Fase 2** | 13 | cuánto escriben y cuánto necesitan: el formato corto | 10,0 | — | — | — |
| **Fase 3** | 12 | la palanca aplicada y medida, y la curva calidad/tokens | 11,0 | — | — | — |
| **Fase 4** | 10 | las dos reglas que no gobiernan: el eje invertido y R136 | 8,0 | — | — | — |
| **Fase 5** | 9 | re-medición de los cuatro ejes | 7,0 | — | — | — |
| **Fase 6** | 8 | el techo y el hardware, recalculados | 7,0 | — | — | — |
| **Fase 7** | 7 | cierre y release | 6,0 | — | — | — |
| **total** | **78** | **8 commits · 8 pushes** | **64,0** | en curso | | |

**El reparto no es el que declara el prompt, y la suma sí.** El §6 escribe
`10 + 9 + 12 + 12 + 10 + 9 + 8 + 8 = 78` y titula dos fases «T20–T31 — 12 tickets» y «T72–T78 — 8
tickets». La numeración es continua de T1 a T78: **T72–T78 son siete** y la fase 2 enumera **trece**
(T20…T32). Contados uno por uno son **10 + 9 + 13 + 12 + 10 + 9 + 8 + 7 = 78**, la misma suma. Esta
tabla publica la cuenta; la cabecera del prompt queda declarada como discrepancia en el
`nota_de_conteo` del libro.

**El `sha` de una fase se escribe DESPUÉS de su push** (R129 obligación 5): un sha escrito antes es
una promesa, no un registro. El de la fase 0 está porque su push ya se intentó y su puerta corrió
sobre el commit.

**La fase 0 necesitó dos commits, y fue la puerta quien lo exigió.** El primero (`849b4ef`) murió en
el paso 106 porque **R128 pedía una fila por fase en el documento de cadencia** y este documento no
existía: la puerta validaba la tabla de la ronda 90 contra el libro de la 91, que tiene otras ocho
fases. La corrección del control es un commit aparte que se empuja con la misma fase, porque **un
push por fase no significa un commit por fase**. Lo que R128 prohíbe es un push por ticket.

## El preflight, con sus comandos y sus tiempos

```bash
bash scripts/preflight.sh
```

| comprobación | tiempo |
| --- | ---: |
| `ruff check` | 150 ms |
| `ruff format --check` | 228 ms |
| `cargo fmt --check` | 810 ms |
| `check-rules.py` | 428 ms |
| `check_metrics.py` | 205 ms |
| `audit-tickets.py` | 2 384 ms |
| **total** | **4 581 ms** |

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
git commit -F /c/tmp/msg91-fN.txt -- <rutas>

# 4 · un push, con el candado y desde el worktree
bash scripts/push-lock.sh -- bash scripts/gate-worktree.sh --push

# 5 · leer el veredicto EN EL LOG, no en el codigo de salida
grep -E "^\[[0-9]+/" C:/tmp/push91-fN.log | tail -1     # tiene que ser [127/127]
tail -3 C:/tmp/push91-fN.log                            # «push autorizado»

# 6 · solo entonces, el sha en el ledger
```

**El paso 5 no es ceremonia, y la fase 0 lo volvió a demostrar.** `EXIT REAL=1` decía la verdad y el
log decía cuál: el paso 106, R128. Leer solo el código de salida habría dado el mismo veredicto sin
decir qué paso había caído, y con 127 pasos eso es media hora de búsqueda.

## Lo que se pierde

- **Un push por fase significa que un defecto de la puerta cuesta la fase entera.** Pasó en la fase 0:
  el push murió por un documento que la propia puerta pedía y que nadie había escrito en el prompt.
- **La espera se concentra.** 8 esperas de 25–45 min en vez de 78, pero cada una bloquea 10 tickets.

## Lo que NO cambia

- **Un commit atómico por ticket** (R4). El push cambia de cadencia; la atomicidad del commit no.
- **`git push` es la puerta** (R109). No se lanza `verify.sh` a mano y además se empuja.
- **La puerta corre sobre el commit, en un worktree** (R122). El árbol de trabajo puede seguir
  editándose mientras la puerta corre.

## Los tres defectos que esta ronda encontró en su propio libro de obra

La ronda 90 arregló el primero de esta familia —`check-rules.py` resolvía `rounds/v89/ledger.json` a
mano— derivando la ronda de lo que hay en `rounds/`. Al abrir la 91 aparecieron **tres más**, en los
tres sitios donde nadie los había mirado:

| fichero | lo que decía | lo que contestaba |
| --- | --- | --- |
| `scripts/estado-ronda.py` | `LEDGER = rounds/v90/ledger.json` | `RONDA 90 · RONDA COMPLETA`: mandaba a cerrar una ronda cerrada |
| `scripts/check-constancia.py` | `LEDGER = rounds/v90/ledger.json` | `8 fases, cerradas [0..7], siguiente None` sobre el libro anterior |
| `scripts/check-rules.py` (R130) | `docs/operations/traspaso-v89.md` | verde con el traspaso de hace dos rondas |

Los tres daban **verde**. El tercero es el peor: R130 mide si el traspaso se probó, y llevaba dos
rondas leyendo el documento de la ronda 89 mientras el de la 90 estaba en otro fichero con otro
formato. Es exactamente lo que esta ronda codifica como **R145** —*una regla que existe y no gobierna
se ejecuta o se retira*— encontrado en la regla que mide los traspasos.

Los tres se derivan ahora de la ronda más alta. **Ningún documento fechado se reescribe:**
`traspaso-v89.md`, `traspaso-v90.md` y `cadencia-v89.md` se quedan como están. Lo que cambia es qué
documento se lee hoy.
