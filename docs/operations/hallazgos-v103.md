# Hallazgos v103 — the three facts, reproduced

Round 103, base `v4.3.20`, commit `e0cefc6`. Every fact below was reproduced **before** any
production edit, with the command that proves it and the literal output.

## H1 · The formula does not know which round it lives in

`scripts/compute-capacity.py:302` says `RONDA_ACTUAL = 94` while the tree is at `v4.3.20`, round
103. That constant decides the **age of the 25 items** (`max(0, RONDA_ACTUAL − ronda_de_medicion)`)
and **picks two artifacts by name**: `examples/calidad-banco-v94-analisis.json` and
`examples/throughput-v94.json`.

```
$ grep -nE 'RONDA_ACTUAL\s*=\s*[0-9]' scripts/compute-capacity.py
302: RONDA_ACTUAL = 94

$ python scripts/compute-capacity.py --json | (read capacidad and ronda_actual)
capacidad=70.44  ronda_actual=94
```

Measured consequence: `calidad_del_banco` publishes `rondas_de_antiguedad: 0` for a round-94
measurement — **nine rounds short** — and anything measured in round 104 is invisible to the
formula until someone edits a constant by hand.

## H2 · An axis declared not-measurable enters the formula because it does not say otherwise

`examples/eje-capacidad-v95.json` publishes `estado: 0.5`, `medible: false`, `p: 1.0`,
`solo_tejido: 11`, `solo_router: 11`, and **has no `entra_en_la_formula` field**. The reader prints
`[sin flag: cuenta como true]` and charges it: $0{,}06 \times 0{,}5000 = 0{,}0300$, **3,00 points**,
6,25× the 0,48 missing for R38.

```
$ python -c "read examples/eje-capacidad-v95.json"
estado = 0.5
medible = False
p = 1.0
solo_tejido = 11
solo_router = 11
entra_en_la_formula = AUSENTE
desenlace = AUSENTE
```

Its sibling `examples/eje-versatilidad-v87.json` still declares `entra_en_la_formula: true` with
`desenlace: "fragil"` **after** round 101 retired it by its own control (ADR 0257):

```
$ python -c "read examples/eje-versatilidad-v87.json"
entra_en_la_formula = True
desenlace = fragil
```

The reader at lines 1187–1230 of `compute-capacity.py` has three branches:

```python
retirado_por_flag = datos.get("entra_en_la_formula") is False
retirado_por_desenlace = str(datos.get("desenlace") or "") in DESENLACES_QUE_RETIRAN
if retirado_por_flag or retirado_por_desenlace:
    resultado[clave] = fuente_retirada_por_control(fichero, datos)
    continue
...
if "entra_en_la_formula" not in datos:
    fuente += " [sin flag: cuenta como true]"
```

`fragil` is **not** in `DESENLACES_QUE_RETIRAN` by design, so `versatilidad` is not retired by its
desenlace and its `true` flag would charge it — it only escapes because its `state` is already
`0,0000`. R203 does not catch this: it checks that a retired axis does not come back with a new
control, not that the live artifact contradicts the verdict.

## H3 · The item that counts machines counts documents, and its source names a file that does not exist

`nodos_fisicos` is **0,3333 (1 of 3)**, margin **3,3333** points. `scripts/compute-capacity.py:1282`
returns `1 + number of operations documents containing the literal`uname -a`line`:

```python
def nodos_fisicos() -> int:
    nodos = 1  # esta maquina, donde corre la puerta
    patron = re.compile(r"^\s*Linux \S+ \S+ .*(aarch64|x86_64)", re.MULTILINE)
    for nombre in ("jetson-formateado.md", "laptop-formateado.md"):
        ruta = OPERACIONES / nombre
        if ruta.is_file() and patron.search(ruta.read_text(encoding="utf-8")):
            nodos += 1
    return nodos
```

```
$ ls docs/operations/laptop-formateado.md
NO EXISTE docs/operations/laptop-formateado.md

$ grep -nE '^\s*Linux \S+ \S+ .*(aarch64|x86_64)' docs/operations/jetson-formateado.md
0 coincidencias de uname -a en jetson-formateado.md
```

Its published `fuente` is `docs/operations/jetson-formateado.md + laptop-formateado.md (uname -a
real)`, and **`laptop-formateado.md` is not in the tree**. Copying the `uname -a` line into a second
document would raise the figure without buying a board: R10 through the back door.

## The other five defects named in §5.1, verified at opening

| finding | figure | where | verified |
| --- | --- | --- | --- |
| 0,08 of weight with a retired judge | 0,6701 and 0,5255 from round 72 | `examples/intelligence-scaling.json` | yes — both items cite it; `calibracion` and `robustez_en_dificil` read it |
| the agent document describes another tree | `4.3.6` / `68,92` / `R179` / «171» | `.github/copilot-instructions.md` | yes — saw `4.3.6` (line 8), `4.3.6` in line 11, `68,92` (lines 10, 116), `R179` (line 166), `171` (line 36) |
| a superseded artifact without a reason | `(sin motivo escrito)` | `examples/eje-cobertura-*.json` | to be located in phase 6 (T37); the literal is not in the current `eje-cobertura-v91.json` |
| the round ledger disappeared | `rounds/` stops at `v99` | `rounds/` | yes — last directory is `v99` |
| the auditor's own instrument is not governed | `RETIRADA_JUEZ` vs `Procedencia` | `compute-capacity.py:334`, `:351` | yes — the retired-judge list exists but no rule crosses it with each item's `fuente` |

## What the round does, and what it does not

It does **not** measure capacity. It measures whether the formula charges what it says it charges:
the clock with which an item ages, the declaration an axis enters with, the instrument a state is
charged with, and the source a count is published with. And it measures **one** new thing against
the real engine: whether `confianza` arrives filled (phase 7).

Promised capacity: **−0,000128** (a correction, R167.5), not a minor.
