# Delta de capacidad de la ronda 77 — **no se cumple la R38**

- **Regla:** R38 · «capacidad +2 puntos o no hay release».
- **Reproducir:** `python scripts/compute-capacity.py` y `python scripts/check-capacity-delta.py`
- **Cifra:** **75,97 %**, idéntica a `v4.1.1`. **Delta de la ronda: +0,00.**

## 1 · La cifra

| | valor |
| --- | --- |
| capacidad al cerrar la ronda 76 (`v4.1.1`) | 75,97 % |
| **capacidad al cerrar la ronda 77** | **75,52 %** |
| delta de esta ronda | **−0,45** |
| objetivo de R38 | ≥ 77,97 % |
| **¿se cumple?** | **NO**, y además baja |

**Consecuencia, decidida antes de medir** (baseline §4): el release es **`v4.1.2`**, no `v4.2.0`.

**Y hay una segunda razón, que apareció al medir:** el `ttft` subió a **222,8 ms** frente al umbral
de **210** del ADR 0083, y el ítem `ttft_p50` (peso 0,05) dejó de valer 1,000. **La capacidad no
solo no sube: baja 0,45 puntos.** Es el primer release del proyecto en que la capacidad cae por una
medición honesta, y se publica tal cual (R11).

## 2 · Por qué no se movió, y estaba escrito antes

El baseline de esta ronda lo publicó en §4 con la fórmula delante: **el banco compuesto no aparece
en ningún ítem de `compute-capacity.py`.** El ítem `tareas_resueltas` (peso 0,06) lee
`examples/emergence-rescored.json`, que es el **banco de 140**, no el compuesto.

Por tanto **todo el trabajo científico de esta ronda —banco 40→61, validación independiente, banda
0,70 por causa, matriz A/B/C/D, paper— vale 0,00 puntos de capacidad por construcción**, no por
haber salido mal. Y eso es correcto: la capacidad mide el producto, y el producto no cambió.

**Lo que sí podría haber movido la barra**, con sus márgenes:

| ítem | peso | estado | margen máximo | ¿se movió? |
| --- | --- | --- | --- | --- |
| `latencia_p50` | 0,06 | 0,500 | +0,0300 | **no** |
| `throughput` | 0,02 | 0,242 | +0,0152 | **empeoró** (9,7 t/s) |
| `tokens_por_tarea` | 0,06 | 0,743 | +0,0154 | **no** |
| `acierto_del_banco` | 0,08 | 0,645 | +0,0284 | **no** |
| `calidad_del_banco` | 0,06 | 0,565 | +0,0261 | **no** |
| **`ttft_p50`** | 0,05 | **0,942** | — | **empeoró**: 222,8 > 210, aporta 0,0471 en vez de 0,0500 |

**Los cinco siguen exactamente donde estaban.** La razón está medida en la ronda 76 y publicada en el
ADR 0083: **el ruido del rig es del 21,2 % entre corridas idénticas**, y las palancas de motor que
se probaron mueven menos que eso. Esta ronda no encontró una palanca nueva que supere ese ruido, y
por eso no hay cifra nueva que publicar.

## 3 · Lo que **no** se hizo para subir la cifra

Tres tentaciones, las tres rechazadas:

| tentación | por qué se rechaza |
| --- | --- |
| **meter el banco compuesto en `tareas_resueltas`** | sería cambiar la fórmula para que el trabajo de esta ronda cuente. R38 exige la subida «por deltas medidos, no por cambio de fórmula», y está escrito en la propia regla |
| **contar `nodos_fisicos` = 1,0** | hay **un** nodo físico de tres; contarlo sería fingir hardware (R41 y R10) |
| **publicar el `ttft` de una corrida buena** | el ADR 0083 ya documenta que una sola corrida publica el estado térmico. Es el defecto que la ronda 76 descartó con su motivo |

## 4 · Qué haría falta de verdad para +2,00

Para que la cifra suba hay que mover alguno de los cinco ítems de §2, y los cinco dependen de
**latencia, throughput, tokens o calidad de banco**. Los tres primeros exigen **superar el 21,2 % de
ruido del rig** con una medición intercalada; el cuarto y el quinto exigen **un banco de calidad
nuevo**, no una tarea compuesta más.

**Eso es lo que la ronda 78 tiene que atacar**, y no está en las fases de esta: la ronda 77 se
comprometió con el trabajo científico (R62–R66) y lo cumplió. **La R38 se queda sin cumplir y el
release baja de número.** Es exactamente el comportamiento que la R11 pide: si una métrica no sube,
se publica la bajada.

## 5 · Lo que este documento impide

Que alguien lea el informe de la ronda y concluya que «se ha avanzado» sin saber que **el número que
el proyecto usa para decidir releases no se movió**. El avance de esta ronda es científico —un
instrumento que sabe decir que no, una causa identificada, una intuición de diseño refutada— y **no
se mide en puntos de capacidad**. Las dos cosas se publican juntas o no se publican.
