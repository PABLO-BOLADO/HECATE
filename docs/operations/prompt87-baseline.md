# Baseline de la ronda 87

> Fecha: 2026-11-09. Todo lo de este documento se **midió** en `87d0d0c` antes de tocar una línea.
> Las predicciones van al final y se declaran **antes** de la primera medición nueva.

## 1 · El punto de partida

| comprobación | valor medido |
| --- | --- |
| `git rev-parse HEAD` | `87d0d0c1b1591e4b27e3b28b1543f485b1b6b6d6` |
| `git rev-parse 'v4.3.4^{commit}'` | `87d0d0c1b1591e…` — **coincide con HEAD** |
| `git ls-remote origin refs/heads/main` | `87d0d0c1b1591e…` — **coincide** |
| `git status --porcelain` | **0** |
| `git describe --tags` | `v4.3.4` |
| gate de la ronda anterior | **`[93/93]` + TODO EN VERDE** |

El estado es reproducible: se puede empezar.

## 2 · Las cifras de partida

| cifra | valor | fuente |
| --- | --- | --- |
| `compute-capacity.py --quiet` | **70.47** | cálculo |
| `check-capacity-delta.py --json` → `delta_sistema` | **−1,18** | contra `v4.1.0`, umbrales base |
| `check-capacity-delta.py --json` → `delta_definicion` | **+6,91** | no cuenta para R38 |
| `cumple` (R38/R90) | **false** | umbral +2,00 |
| `audit-tickets.py` | 92 cerrado · 10 falsado · 45 eliminado_con_ADR · 4 abierto · **0 huérfano** | inventario de 151 |
| `metrics.json` | versión `4.3.4`, siguiente `4.4.0`, **1 413** Rust, **874** Python, **93** pasos, **614** docs, **134** ADR | generado por `count-tests.sh` |
| último ADR | **0143** → **0144 libre** | `docs/adr/` |

## 3 · Los tres defectos, confirmados con su comando

Los tres se comprobaron **antes** de escribir este documento. No son una lectura del prompt.

### D1 · un eje aporta con su control en contra

```bash
grep -c entra_en_la_formula scripts/compute-capacity.py
```

**Salida: `0`.** La función que construye el ítem lee `estado` y nunca consulta el flag.

| eje | artefacto | estado | peso | aporta | flag | desenlace |
| --- | --- | ---: | ---: | ---: | --- | --- |
| capacidad | `eje-capacidad-v82.json` | 0,444444 | 0,06 | **2,6667** | `true` | `efecto real` |
| cobertura/coste | `eje-cobertura-v86.json` | 0,441031 | 0,04 | **1,7641** | `true` | `efecto real` |
| **coherencia** | `eje-coherencia-v82.json` | 0,375000 | 0,03 | **1,1250** | **`false`** | **`efecto real (negativo)`** |
| versatilidad | `eje-versatilidad-v82.json` | 0,000000 | 0,02 | 0,0000 | `true` | `fragil` |
| | | | | **5,5558** | | |

**Solo un eje tiene el control en contra**, y es coherencia: su señal real (0,375) es **peor que el
azar** (0,5208). Aporta **1,125 puntos** que su propio artefacto dice que no debe aportar.

### D2 · el documento canónico dice 70.38 y el cálculo da 70.47

```bash
grep -oE 'CAPACIDAD: [0-9]+\.[0-9]+' docs/operations/real-progress.md
```

**Salida: `CAPACIDAD: 70.38`.** Deriva de **0,09** respecto al cálculo. El paso 26 de `verify.sh`
compara documento y cálculo con **tolerancia 1,0 punto**, así que pasa. Un gate con una tolerancia
diez veces mayor que la deriva que debería cazar no comprueba nada.

### D3 · el ADR 0141 declara una condición que no se cumple

```bash
ls scripts/measure-banco-creatividad-v86.py
```

**Salida: `No such file or directory`.** El ADR 0141 dice en su campo *condición*: «el script existe
y el banco está sellado — **las dos cosas ciertas hoy**». El banco sí está sellado
(`f5801659…`). El script **no existe**. Se escribió el campo por lo que la propuesta *iba a*
producir, no por lo que había en el árbol.

## 4 · Lo que el prompt no decía, y es importante

`build-ejes-v82.py:100` escribe el flag así:

```python
"entra_en_la_formula": desenlace in {"efecto real", "fragil"},
```

Es decir: **`fragil` sí cuenta** (es un efecto débil pero en la dirección correcta) y
`efecto real (negativo)` **no**. Eso es coherente con el ADR 0122 y con el reparto de cuatro
desenlaces. Pero el texto de R121 en el enunciado lista `fragil` entre los que **no** pueden sumar.

**Se resuelve leyendo el flag**, que es lo que R121 pide en su punto 1 y su punto 3 (*«el flag lo
escribe `build-ejes-v82.py`»*). La discrepancia se documenta en el ADR 0149 y **hoy no cambia la
aritmética**: `versatilidad` vale 0, así que contarla o no da lo mismo. Se deja escrito para que
nadie la descubra cuando valga algo.

## 5 · Las cuatro predicciones, declaradas antes de medir

R12 y R73: una predicción escrita después del resultado no es una predicción.

| # | predicción | criterio de falsación |
| --- | --- | --- |
| **P1** | el eje capacidad se queda en **0,4444 ± 0,0455** (±1 tarea de 9) con el juez corregido | si sale ≤0,3333 o ≥0,5555, **el juez sí era el cuello del eje** |
| **P2** | la capacidad con R121 da **69,35 ± 0,01** (aritmética, no medición) | si no cuadra, hay **otro** eje fuera de control |
| **P3** | con 2 bancos componibles, **≥1 categoría** da `síntesis > selección` | 0 categorías → la composición por pasos se falsa **con banco componible**, y el cuello pasa al pool |
| **P4** | creatividad: el tejido llega a **≥0,60 en 3 ± 3** de 20 tareas | 0 de 20 → el cero **no era del banco** |

**P2 es aritmética pura** y ya está contrastada en este mismo documento: 70,47 − 1,125 = **69,345**.
Si el cálculo con R121 no da eso, hay un eje que se me ha escapado.

**P1 es la que puede cambiar el mapa.** El eje capacidad vale 0,4444 (4 de 9 discordantes) y se midió
con el juez **anterior**. Si con el juez corregido no se mueve, entonces el juez nunca fue el cuello
de ese eje y el cuello está en otra parte — y saberlo vale más que moverlo.

## 6 · Lo que esta ronda se propone mover

| eje | hoy | palanca de la ronda 87 |
| --- | ---: | --- |
| capacidad | 0,4444 | **re-medir con el juez corregido** (R118) |
| cobertura/coste | 0,4410 | re-medir con el mismo juez; el numerador no cambia |
| coherencia | 0,3750 | **nada** — su control dice `negativo`, se retira de la fórmula (R121) |
| versatilidad | 0,0000 | nada — bloqueada por hardware |

Y una cifra que **baja**: la capacidad pasa de 70,47 a **69,35** al respetar el control. Es el mismo
gesto que la ronda 82 con los cuatro ejes (−4,03) y por el mismo motivo.
