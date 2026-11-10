# Fase 0 · cierre (ronda 91, T1–T10)

**Esta fase no movió la cifra y no era su trabajo.** Su trabajo era dejar escritas, antes de tocar
código, las tres comprobaciones de la ronda y las siete reglas nuevas; y dejar el libro de obra y la
puerta en condiciones de que un agente nuevo pueda seguir sin contexto.

## 1 · Los diez tickets

| # | qué se pidió | qué hay | estado |
| --- | --- | --- | --- |
| T1 | baseline físico y las doce cifras | `docs/operations/prompt91-baseline.md` | cerrado |
| T2 | ADR 0183 — R142 | `docs/adr/0183-instrument-matches-product.md` | cerrado |
| T3 | ADR 0184 — R143 | `docs/adr/0184-verbosity-lever.md` | cerrado |
| T4 | ADR 0185 — R144 | `docs/adr/0185-inverted-axis.md` | cerrado |
| T5 | ADR 0186 — R145 | `docs/adr/0186-rules-must-govern.md` | cerrado |
| T6 | ADR 0187 — R146 y R147 | `docs/adr/0187-curve-and-ceiling.md` | cerrado |
| T7 | ADR 0188 — R148 | `docs/adr/0188-hardware-recheck.md` | cerrado |
| T8 | `check-rules.py` R142–R148 y `verify.sh` 120 → 127 | `scripts/check-rules.py`, `scripts/verify.sh` | cerrado |
| T9 | `rounds/v91/ledger.json` + `estado-ronda.py` | `rounds/v91/ledger.json`, `scripts/estado-ronda.py` | cerrado |
| T10 | la prueba de traspaso (R130) | `docs/operations/traspaso-v91.md` | cerrado |

## 2 · Las cifras que la fase deja puestas

| cifra | valor | dónde se comprueba |
| --- | ---: | --- |
| pasos de la puerta | **127** | `bash scripts/verify.sh` |
| con `SKIP_RUST=1` | **122** | derivado |
| con `SKIP_PYTHON=1` | **120** | derivado |
| con los dos | **115** | derivado (`127 − 5 − 7`) |
| tickets del libro | **78** | `estado-ronda.py --json` |
| fases | **8** | ídem |
| la regla más alta nombrada | **R148** | `grep -oE "regla 1[0-9][0-9]" scripts/check-rules.py` |
| números de regla distintos que el fichero nombra | **110** | `grep -oE "regla [0-9]+" scripts/check-rules.py \| sort -u \| wc -l` |
| flags `--solo-*` distintas | **98** | `grep -oE "\-\-solo-[a-z0-9-]+" scripts/check-rules.py \| sort -u \| wc -l` |
| capacidad | **69,85** | no se toca en esta fase |

**El cuarto número está medido, no copiado.** `SKIP_RUST=1 SKIP_PYTHON=1 bash scripts/verify.sh`
terminó en `[115/115]` con `EXIT=0` y los siete pasos nuevos en 109–115.

## 3 · El cuarto número: 115, no 114

El §6 del prompt 91 dice que las cuatro constantes pasan a **`127 / 122 / 120 / 114`**. La resta que
las gobierna da **115** (`127 − 5 − 7`). No se eligió el número bonito: se ejecutó la puerta con los
dos planos saltados y su guardián anunció `[115/115]`.

Es el mismo defecto que en la ronda 90 tumbó el push de la fase 6 —anunciar 107 y ejecutar 108—, dos
rondas después, en el mismo número y por la misma causa: una cifra escrita a mano al lado de una
derivada. La diferencia es que esta vez se comprobó antes de publicar, y por eso el prompt queda
corregido en `docs/verify.md` y en `.github/copilot-instructions.md` con el número medido.

## 4 · El reparto de los 78 tickets no cuadra en el prompt

El §6 declara `10 + 9 + 12 + 12 + 10 + 9 + 8 + 8 = 78` y titula sus fases «FASE 2 · T20–T31 — 12
tickets» y «FASE 7 · T72–T78 — 8 tickets». Las dos cosas no pueden ser ciertas a la vez:

- la numeración es **continua** de T1 a T78;
- **T72–T78 son siete** tickets, no ocho;
- la fase 2 enumera **T20…T32**, que son **trece**.

El reparto que se cuenta uno por uno es **10 + 9 + 13 + 12 + 10 + 9 + 8 + 7 = 78**. La suma también
da 78, así que R132 se cumple igual y el prompt no pierde tickets: lo que falla es el reparto escrito
a mano. El libro publica la cuenta, no la cabecera, y la discrepancia queda declarada en su
`nota_de_conteo` para que nadie la "arregle" volviendo a la cabecera.

## 5 · Dos defectos que la fase encontró y arregló

### 5.1 · `estado-ronda.py` llevaba la ronda escrita dentro

`LEDGER = rounds/v90/ledger.json`. Al empezar la ronda 91 el script contestaba **`RONDA 90 · RONDA
COMPLETA`**: mandaba a cerrar una ronda ya cerrada. Se deriva del `rounds/v<N>/ledger.json` más alto, y
`--ronda 90` sigue respondiendo para poder consultar la anterior.

### 5.2 · R130 gobernaba el traspaso de la ronda 89

La comprobación leía `docs/operations/traspaso-v89.md`, escrito a mano. En la ronda 90 el traspaso se
hizo y se publicó en `traspaso-v90.md`, y el check siguió leyendo el de la 89: **verde dos veces sin
mirar el documento de la ronda**. Es el caso que esta misma fase codifica como R145. Se deriva de la
ronda más alta, y `traspaso-v90.md` **no se reescribe**: se queda fechado como está.

Que no era un verde inocente se ve en que el documento de la 90 no usa los nombres canónicos
(`fases_repetidas`, `fases_saltadas`, `tickets_reabiertos`): habría dado **rojo** si alguien lo hubiera
apuntado.

## 6 · Lo que la fase NO hace

- **No mueve la capacidad.** 69,85 antes y después. La base de R38 no se toca aquí (R38, ADR 0181).
- **No adopta las proyecciones del §0.1 del prompt.** El baseline §3 demuestra que
  `ms_por_token = p50/tokens` —es un cociente— y que el término de 330 ms sobra (predice 10 046,8 ms
  donde el artefacto mide 9 717,2). Las tres proyecciones caen dentro de una Δ mínima detectable de
  461,8 ms, así que **no distinguen sus propias variantes**: pasan a ser hipótesis que se miden en la
  fase 1, no cifras que se publican.
- **No re-mide ninguna falsación** (R14). Lo que la fase corrige son **instrumentos y libros**, no
  resultados.

## 7 · Verificación

```bash
python scripts/estado-ronda.py                 # RONDA 91 · SIGUIENTE FASE: 0, después 1
python scripts/check-rules.py --solo-traspaso  # 0 repetidas, 0 saltadas, 0 reabiertos, 1 comando
bash scripts/verify.sh                         # 127 pasos
SKIP_RUST=1 SKIP_PYTHON=1 bash scripts/verify.sh   # [115/115]
python scripts/check-constancia.py             # 8 fases, 78 tickets
```
