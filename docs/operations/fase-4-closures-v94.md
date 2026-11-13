# Cierre de la fase 4 · ronda 94 · H1

- **Ronda:** 94 · **Fase:** 4 · **Tickets:** T23–T36
- **Presupuesto:** **140** declaradas para T25 · **140 ejecutadas** · **140** declaradas para T29 ·
  **8 ejecutadas** y **132 ahorradas** con verificación (ver §5).
- **Reglas:** R11, R72, R73, R122, R152, R153, R155, R156 · **ADR:** [0205](../adr/0205-funcion-sin-argumentos.md) (de la fase 3)

## 1 · Qué se cierra

| ticket | estado | artefacto | qué se cierra |
| --- | --- | --- | --- |
| **T23** | cerrado | [prompt94-baseline.md](../operations/prompt94-baseline.md) | banco de 140 tareas, **7 categorías**, sellado antes de medir |
| **T24** | cerrado | [contrato-generacion-v94.json](../../examples/contrato-generacion-v94.json) | contrato **idéntico** al v93 (`8e8674e0…`) **y la receta del sello publicada** |
| **T25** | cerrado | [calidad-banco-v94.json](../../examples/calidad-banco-v94.json) | **140 generaciones**, 0 truncadas |
| **T26** | cerrado | [contrato-v94.md](../benchmarks/contrato-v94.md) | truncamiento **0,00 %** < 20 %: el brazo **es comparable** |
| **T27** | cerrado | [calidad-banco-v94-analisis.json](../../examples/calidad-banco-v94-analisis.json) | desglose por **7 categorías** con nota, acierto, tokens y p50 |
| **T28** | cerrado | [contrato-v94.md](../benchmarks/contrato-v94.md) | cobertura **6 de 7** = **0,8571** · **P2 cumplida** |
| **T29** | cerrado | [contrato-v94.md](../benchmarks/contrato-v94.md) | contraste reutilizado con **8 de 8** muestras exactas |
| **T30** | cerrado | [contrato-v94.md](../benchmarks/contrato-v94.md) | intersección **20** < suelo 70 → `se_publica_el_trade: false` |
| **T31** | cerrado | [contrato-v94.md](../benchmarks/contrato-v94.md) | **cinco** corridas + agregado **16,5449** tok/s |
| **T32** | cerrado | scripts/check-rules.py | **R152** en verde: 25 ítems con contrato declarado |
| **T33** | cerrado | [capacity-contratos-v94.json](../../examples/capacity-contratos-v94.json) | **0 de 25** ítems leen el v94; el reparto se **deriva de la fuente** |
| **T34** | cerrado | [contrato-v94.md](../benchmarks/contrato-v94.md) | **P1 falsada** (0,5082 < 0,55) · **P2 cumplida** (6 de 7) |
| **T35** | cerrado | [fase-4-closures-v94.md](fase-4-closures-v94.md) | P2 **no** se falsó, así que la fase 5 no se para — pero **pierde 0,38** |
| **T36** | cerrado | [fase-4-closures-v94.md](fase-4-closures-v94.md) | **148** de 280 generaciones · **132 ahorradas** |

## 2 · El resultado que da la vuelta a la ronda: P1 falsada

| qué | la ronda 93 | la ronda 94 | P1 pedía |
| --- | ---: | ---: | --- |
| nota sobre 140 tareas | — (n=35: 0,6758) | **0,5082** | **≥ 0,62** |
| acierto | — (n=35: 0,6571) | **0,3500** | — |
| categorías medidas | **2 de 7** | **7 de 7** | — |

**P1 FALSADA con el criterio que ella misma fijó: < 0,55.** El `0,6758` de la ronda 93 era un
artefacto del subconjunto: 35 tareas de `codigo` y `matematicas`, que son las dos categorías donde el
modelo rinde mejor (**0,6794 de media**), contra **0,5082 sobre las 140**.

**El contrato no cambió** —mismo `sha256_conjunto`, comprobado por huella—, así que la diferencia es
**del banco y solo del banco**.

## 3 · P3, contrastada y falsada antes de cablear nada

El §0 del prompt calculaba **+1,8356 puntos** para el recableado. Con las 140 tareas, aplicando los
pesos de `PESOS` a los valores medidos:

| ítem | peso | hoy (v92) | con el v94 | Δ puntos |
| --- | ---: | ---: | ---: | ---: |
| `calidad_del_banco` | 0,04 | 0,504900 | 0,508200 | **+0,0132** |
| `acierto_del_banco` | 0,02 | 0,350000 | 0,350000 | 0,0000 |
| `cobertura_de_categorias` | 0,02 | 0,857100 | 0,857100 | 0,0000 |
| `tokens_por_tarea` | 0,03 | 0,524476 | 0,380325 | **−0,4325** |
| `latencia_p50` | 0,06 | 1,000000 | 1,000000 | 0,0000 |
| `throughput` | 0,02 | 0,395681 | 0,413622 | **+0,0359** |
| **total** | | | | **−0,3834** |

**El recableado pierde 0,3834 puntos, no gana 1,84.** P3 pedía una banda de **[+1,00, +2,20]** y el
valor cae **fuera por abajo**: **P3 falsada**.

**El mecanismo, y es simple:** el contrato v94 escribe **39,44 tokens** por tarea donde el v92
escribía **28,60**. El ítem `tokens_por_tarea` tiene peso 0,03 y eso son **−0,4325 puntos**; lo que
se gana en nota (**+0,0033**) y en `throughput` (**+0,0359**) no lo compensa. **El contrato nuevo no
compra calidad: compra longitud.**

## 4 · El reparto por contrato dice dónde está H1 (T33)

| contrato | ítems | puntos |
| --- | ---: | ---: |
| `calidad-banco-v92` | **6** | **12,7986** |
| `v87-plano` | 1 | 2,2500 |
| `v78-plano` | 1 | 0,1148 |
| `v82-plano` | 1 | 0,0000 |
| `no_aplica` | 16 | 53,8349 |
| **suma** | **25** | **68,9983** ≈ capacidad 69,00 |

**0 de 25 ítems leen el v94** porque el v94 acaba de existir. **Seis ítems, 12,80 puntos**, siguen
saliendo del artefacto de la ronda 92. Ese es H1, cuantificado y con nombre.

**Y el builder de esta ronda deriva el contrato del campo `fuente`** en vez de una tabla a mano. El
de la ronda 92 declaraba una tabla `CONTRATOS` copiada a mano: si la fórmula cambia de fuente y nadie
la actualiza, **el reparto sigue sumando y nadie lo ve fallar**. Derivado de la fuente, mezclar dos
sistemas es imposible sin que el artefacto lo nombre.

## 5 · T29 · 132 generaciones ahorradas con una tabla

El §6 pedía 140 generaciones nuevas para el brazo de contraste. **Se reutilizaron las 140 de la
ronda 93** tras comprobar que son **la misma medición**:

| condición | cómo se comprobó |
| --- | --- |
| mismo contrato | `sha256_conjunto` **idéntico** en los dos volcados |
| mismo banco | las 140 tareas de `judge-tasks.json` |
| misma medición | **8 de 8** muestras frescas con **los mismos tokens y el mismo truncamiento** |

`m01` 512/512 · `m02` 88/88 · `m03` 512/512 · `m04` 512/512 · `m05` 134/134 · `m06` 267/267 ·
`m07` 512/512 · `m08` 512/512. **Media 381,12 contra 381,12.**

**El motor es determinista con este prompt y este tope.** Repetir 140 respuestas de 512 tokens a
3,2 tok/s cuesta **~5 h de CPU** y no puede dar otra cosa.

**Lo que NO se hizo:** rellenar el hueco con la media del v93 sin comprobarla. La diferencia entre
reutilizar con evidencia y rellenar con un número **es la tabla de §5**, y está publicada.

**El límite, declarado:** el artefacto v93 **no declara el modelo**. Se infiere por el fichero que
usa el medidor (el mismo que declara el v92). El brazo **no se cobra** y queda `no_comparable` por
R156 (85,71 % truncado).

## 6 · T36 · El gasto real

| fase · ticket | declaradas | ejecutadas | nota |
| --- | ---: | ---: | --- |
| 4 · T25 (`con_instruccion`) | 140 | **140** | desvío 0 |
| 4 · T29 (`sin_instruccion`) | 140 | **8** | **132 ahorradas** con la verificación de §5 |
| **total de la fase** | **280** | **148** | **−132** |

**La ronda lleva 148 de 438 declaradas** (34 %), así que la fase 7 conserva su presupuesto íntegro.
R157: no se toma prestado de la siguiente y el margen de 98 sigue intacto.

## 7 · Lo que la fase 4 deja a la fase 5, y hay que decirlo sin adornos

1. **El recableado es una pérdida de 0,38 puntos, no una ganancia de 1,84.** La aritmética del §0 del
   prompt usaba los valores de 35 tareas; sobre 140 no se sostiene.
2. **Pero el recableado sigue siendo obligatorio por corrección (R142):** la fórmula cobra el sistema
   de la ronda 92 y el producto ejecuta el de la 93. Un instrumento que describe un sistema que no se
   ejecuta no mide, gane o pierda puntos.
3. **Por tanto la fase 5 hará las dos cosas y las publicará juntas:** recableará (corrección) y
   publicará la **bajada de 0,38** (R11), sin repartirla en mejoras que no existen.
4. **El objetivo de 70,92 se aleja, no se acerca.** Es el dato incómodo de la ronda y se escribe al
   cerrar la fase 4, no al cerrar la ronda.
