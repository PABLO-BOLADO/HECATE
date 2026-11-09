# Las cuatro rutas a R38, con su techo calculado

> **Ronda 89, T19.** **R38**, **R126** ([ADR 0157](../adr/0157-axis-resolution.md)) y **R133**
> ([ADR 0165](../adr/0165-condition-derivation.md)).
>
> **Todas las sumas de este documento las produce `scripts/rutas-r38-v89.py`.** Ninguna se ha
> tecleado, y una se corrigió al ejecutarse.

## 1 · La trampa que esta tabla evita

**Sumar los máximos de cada ítem como si fueran simultáneos.** R126 lo dice: la suma de resoluciones
es el **techo detectable**, no lo alcanzable. Y el máximo de un ítem y el de otro **no se pueden
cobrar a la vez** si exigen cambios incompatibles.

$$\Delta\text{capacidad} = \Delta\text{estado} \times \text{peso} \times 100$$

## 2 · Los pesos reales

| ítem | peso | estado hoy |
| --- | ---: | ---: |
| `tareas_compuestas_resueltas` | 0,04 | 0,028689 |
| `versatilidad` | 0,02 | 0,000000 |
| `capacidad_solo_tejido` | 0,06 | 0,375000 |
| `cobertura_coste` | 0,04 | 0,441031 |
| `latencia_p50` | 0,06 | 0,500157 |

Leídos de `compute-capacity.py --json` por el propio script, no de este documento.

## 3 · Las cuatro rutas

`python scripts/rutas-r38-v89.py`, salida literal:

| ruta | qué exige | suma | ¿llega a +2,00? | condición |
| --- | --- | ---: | --- | --- |
| **A** · el ítem del banco compuesto | 3 de 4 bancos confirmando **y** 44/61 tareas (6,29× la base) | **+2,0492** | **sí** | que el efecto se reproduzca en 3 bancos → fase 4 |
| **B** · versatilidad plena | batir 0,7446 en **las dos** categorías | **+2,0000** | **sí** | que la corrección mutua bata al consenso → fase 2 (P2) |
| **C** · mixta | un paso de resolución en cada uno de los tres ejes que cuentan | **+1,7910** | **NO** | le faltan **0,21** de otro ítem |
| **D** · latencia | `latencia_p50` de 0,50 a **0,8335** | **+2,0000** | *aritméticamente sí* | **Δ mínima detectable 30,4 ms** (ADR 0097): **no medible** |

### El desglose de la ruta C, que es la de esta ronda

| movimiento | de | a | puntos |
| --- | ---: | ---: | ---: |
| `versatilidad` | 0,000000 | 0,500000 | **+1,0000** |
| `capacidad_solo_tejido` | 0,375000 | 0,500000 | **+0,7500** |
| `cobertura_coste` | 0,441031 | 0,451288 | **+0,0410** |
| **suma** | | | **+1,7910** |

$$1{,}0000 + 0{,}7500 + 0{,}0410 = \mathbf{1{,}7910} < 2{,}00$$

**La ruta C no llega y hay que decirlo: 1,79 + 0,21.** Es el mismo `Σ = 1,79` del ADR 0157, ahora
desglosado por ítem y no por eje.

## 4 · Los dos errores del prompt 89 que el script encontró

### El primero: la ruta C salía inflada

**La primera ejecución dio `+1,8430` en vez de `+1,7910`.** La causa: la cobertura se calculó con
`Δestado = 1/43`, y **la cobertura es una razón entre dos magnitudes distintas**, así que un paso
mueve `estado/N` y no `1/N`:

$$\Delta\text{estado}_{cobertura} = \frac{0{,}441031}{43} = 0{,}010257 \quad\Rightarrow\quad 0{,}0410 \text{ puntos}$$

$$\text{con } 1/43 = 0{,}023256 \quad\Rightarrow\quad 0{,}0930 \text{ puntos} \quad\text{(inflado)}$$

**Es exactamente el error que la ronda 88 documentó** en `resolucion-ejes-v88.md` («los dos intentos
equivocados subían la suma») y **este script lo reprodujo** antes de que se corrigiera. La lección de
R126 hay que aplicarla al escribir el instrumento, no solo al leerlo.

### El segundo: la latencia no llega con 0,82

El prompt 89 trae `latencia_p50 0,50 → 0,82 | +2,00`. Ejecutado:

$$\Delta = (0{,}82 - 0{,}50) \times 0{,}06 \times 100 = \mathbf{1{,}92} \ne 2{,}00$$

Para `+2,00` hace falta `Δestado = 2,00 / (0,06 × 100) = 0,3333`, es decir **0,8335 y no 0,82**. La
tabla publicada dice **0,8335**. Y en cualquier caso la ruta D está cerrada por resolución: **30,4 ms
de Δ mínima** hacen que ese movimiento no sea medible.

## 5 · La ruta elegida

**C + el ítem del banco compuesto.** El motivo, con las dos mitades:

| mitad | qué se hace | fase |
| --- | --- | --- |
| la corrección mutua | ataca el cuello de 0,1473 y es lo que puede mover `versatilidad` (+1,00) | 2 |
| la reproducción en los bancos | es lo único que sube el ítem de `1/4` a `2/4`, `3/4` | 4 |

**Y lo que se dice antes, no en el bloque de release:**

> **Si P4 falla (1 de 4 bancos), el ítem se queda con techo 0,25 y la ruta C se queda en 1,79:
> R38 tampoco se cumple.** La release sería `v4.3.7`, no `v4.4.0`.

**A y B quedan como objetivo de dos rondas**, no de esta: A exige 6,29× la base del banco compuesto
y B exige batir a la mejor célula en las dos categorías cuando hoy el tejido pierde en las dos.

## 6 · Lo que la tabla no permite concluir

- **No permite decir «R38 está cerca».** 1,79 es el **techo detectable** de un paso en cada eje, no
  lo logrado: en versatilidad lo logrado hoy es **0,0000**.
- **No permite sumar A + B.** Las dos exigen cambios incompatibles en el mismo pool y el mismo
  presupuesto de generación.
- **No permite contar D** aunque su aritmética dé 2,00: su Δ mínima detectable es mayor que el
  movimiento que se le pide.

## Procedencia

| dato | comando |
| --- | --- |
| las cuatro rutas y sus sumas | `python scripts/rutas-r38-v89.py` |
| las mismas, en JSON | `python scripts/rutas-r38-v89.py --json` → `examples/rutas-r38-v89.json` |
| los pesos y los estados | `python scripts/compute-capacity.py --json` |
| la rampa del ítem | `docs/operations/rampa-ticks-v89.md` |
| Δ mínima de latencia | [ADR 0097](../adr/0097-latency-resolution-ceiling.md) |
