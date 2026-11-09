# El banco compuesto con verificación · los cuatro bancos, cero generaciones (fase 4)

> **Veredicto de P4: falsada.** Con el test de signos de la verificación, **0 de 4** bancos confirman.
> El ítem se queda en **1 de 4** confirmaciones y la ruta C no llega a R38 por esta vía.

## 1 · Por qué no hacen falta generaciones nuevas

Los cuatro bancos compuestos declaran sus **piezas**, y las respuestas de esas piezas **ya existen**:

| banco compuesto | tareas del ítem | piezas | volcado de origen | cobertura |
| --- | ---: | ---: | --- | ---: |
| `composite-bank-v78-p1` | 61 | 39 | `emergence-raw-v2.json` | **39/39** |
| `composite-bank-v78-val-p1` | 49 | 35 | `emergence-raw-v2.json` | **35/35** |
| `banco-ciego-1-v79` | 50 | 49 | `emergence-blind-1-v79.json` | **49/49** |
| `banco-ciego-2-v79` | 59 | 49 | `emergence-blind-2-v79.json` | **49/49** |

**El script aborta si falta una pieza.** Sin esa comprobación, una pieza ausente daría la tarea
compuesta por «no resuelta» por el motivo equivocado: el instrumento contaría una ausencia como un
fallo del método.

## 2 · Cómo se compone la respuesta de una célula sin generar nada

Para cada tarea compuesta y cada célula: se toman sus respuestas a las piezas, **en el orden que el
banco declara**, y se concatenan. Eso es lo que la célula «diría» sobre la tarea compuesta, y es
exactamente lo que el banco espera —su `solucion_esperada` también es una concatenación—.

Después se aplica `verificacion_cruzada` sobre esas respuestas compuestas **por célula**. Ese es el
objeto que R95 mide: cuántas células distintas sostienen la respuesta aceptada.

**Una célula que no tiene respuesta para una pieza no responde esa tarea**, y la tarea sale de la
intersección. No se cuenta como fallo suyo.

## 3 · Las tres políticas sobre las mismas tareas

El conjunto se acota a las tareas que **el ítem cuenta**, leídas de su artefacto publicado. El banco
ciego tiene 98 tareas y el `p1` del ítem cuenta 50: medir las 98 y compararlas con un
`tejido_resuelve` de 50 sería comparar dos cosas con el mismo nombre, que es el defecto de la ronda
88 —un número que sube al cambiar de banco—.

| banco | tareas | `seleccion` | `consenso` | **`verificacion`** | con 2+ | tejido publicado |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `v78-p1` | 61 | 6 | 6 | **8** | 4 | 7 |
| `v78-val-p1` | 49 | 1 | 0 | **1** | 0 | 1 |
| `ciego-1` | 50 | 3 | 3 | **4** | 2 | 3 |
| `ciego-2` | 59 | 3 | 1 | **2** | 1 | 1 |
| **total** | **219** | **13** | **10** | **15** | **7** | **12** |

**La verificación gana a la selección en 3 bancos de 4 y pierde en uno** (+2, 0, +1, −1).
**Y gana al consenso en los cuatro.**

## 4 · El test de signos, con el mismo método (T58)

El `p` del banco se calculó con **signos sobre pares discordantes**: de las tareas en que solo una de
las dos políticas resuelve, cuántas caen del lado del tejido (H0: p = 0,5). Se aplica **el mismo
método** a `verificacion` contra `seleccion`:

| banco | a favor | en contra | discordantes | `p` dos colas | ¿confirma? |
| --- | ---: | ---: | ---: | ---: | --- |
| `v78-p1` | 2 | 0 | 2 | **0,5000** | **no** |
| `v78-val-p1` | 0 | 0 | 0 | 1,0000 | no |
| `ciego-1` | 1 | 0 | 1 | **1,0000** | **no** |
| `ciego-2` | 0 | 1 | 1 | **1,0000** | **no** |

**0 de 4 confirman.** Con dos pares discordantes en el mejor caso, `p` bilateral es 0,50: la misma
diferencia que la ronda 88 publicó y **desestimó bien** (ADR 0169).

**Esto es P4 falsada, y se publica como tal.** Que la verificación bata a la selección en 3 bancos de
4 **no es un efecto**: con `n` de 1 o 2 pares discordantes por banco, ninguna diferencia puede
distinguirse del azar. R73 exige declarar la potencia **antes** de concluir, y la potencia aquí es
nula.

**El `p` publicado del banco no se sustituye.** El del banco mide el tejido de la ronda 78 con la nota
del juez; este mide la verificación de la ronda 89 con aciertos. Son dos estadísticos distintos, y se
publican los dos: cambiar el publicado sería reescribir la historia del ítem.

## 5 · El ítem, con su rampa al lado (T60, R133)

| campo | valor |
| --- | ---: |
| base (`resuelve / tareas` en el primer banco) | **8/61 = 0,131148** |
| bancos que confirman | **1 de 4** |
| **valor del ítem hoy** | **0,032787** |
| valor con 2 de 4 | 0,065574 |
| valor con 3 de 4 | 0,098361 |
| valor con 4 de 4 | 0,131148 |

**El valor sube de 0,028689 a 0,032787**, porque la base pasa de 7/61 a 8/61: la verificación resuelve
una tarea más en el banco base. Es un aumento de **+0,0041 en el ítem**, que en puntos de capacidad es
prácticamente nulo.

**Y la rampa dice lo que hay que decir:** para llegar a la condición de 0,53 con **una** confirmación
haría falta una base de **2,12**, que es imposible (`base ≤ 1` siempre). La condición sigue siendo
**imposible con 1 o 2 bancos** (R133, ADR 0165). No se mueve el umbral.

## 6 · P3 y P4, contrastadas

| # | predicción | criterio de falsación | medido | veredicto |
| --- | --- | --- | --- | --- |
| **P3** | `tareas_compuestas_resueltas` 0,029 → **≥ 0,10** | < 0,05 → la verificación no basta | **0,032787** | **no cumplida** |
| **P4** | el efecto se reproduce en **≥2 de 4** bancos | 1 de 4 → R38 por esta vía es imposible | **1 de 4** (0 de 4 con su propio test) | **falsada** |

**Las dos se declaran cumplidas en su forma negativa, que es la que hay.** P4 falla, y con ella la
ruta C: **`1,7910` de techo más un ítem que no se mueve no llega a `+2,00`**. La release de esta ronda
es **`v4.3.7`**, no `v4.4.0`, y se decide en la fase 5 con la tabla delante.

## 7 · Lo que sí cambió, y es real

1. **La verificación bate al consenso en los cuatro bancos** (15 contra 10). Con el pool ancho de los
   bancos compuestos, votar pierde y verificar no.
2. **Bate al tejido publicado en dos bancos** (`v78-p1` 8 contra 7, `ciego-1` 4 contra 3) y empata en
   uno. **En ninguna queda por debajo del tejido de 2026.**
3. **El ítem sube**, poco y de verdad: 0,028689 → 0,032787.

**Lo que no cambió es la conclusión del ítem:** sigue pagando `confirman / 4` y sigue confirmando uno.

## 8 · Reproducir

```bash
.venv/Scripts/python.exe scripts/measure-banco-compuesto-v89.py
```

**Cero generaciones.** Todo sale de volcados que ya estaban en el repositorio.
