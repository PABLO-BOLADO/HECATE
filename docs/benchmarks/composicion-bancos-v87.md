# Los dos bancos componibles de la ronda 87

> Artefactos: [`banco-matematicas-v87.json`](../../examples/banco-matematicas-v87.json) y
> [`banco-razonamiento-v87.json`](../../examples/banco-razonamiento-v87.json).
> Declaración de medición: [`composicion-bancos-v87.json`](../../examples/composicion-bancos-v87.json).

## Por qué hacían falta

La ronda 86 falsó la composición por pasos con una tabla: 0 de 6 métodos batieron a la selección en
las cinco categorías de valor único. El veredicto se publicó como `artefacto`.

Pero el banco con el que se midió tenía **todas las tareas resolubles por una célula sola**. En un
banco así la composición no puede ganar: si la pieza que falta no existe, no hay nada que componer.
El fallo era del banco, no del método — y ese es el contenido del
[ADR 0144](../adr/0144-composable-banks.md).

## Qué se entrega

| banco | tareas | piezas mínimas | no componibles | sello |
| --- | ---: | ---: | ---: | --- |
| matemáticas | **20** | 3 | **0** | `70886bcdc21ac645…` |
| razonamiento | **20** | 3 | **0** | `f7323aca28503ea8…` |

Las 40 tareas llevan su partición escrita a mano: cada pieza con `paso` contiguo desde 1, su `texto`,
su **`referencia` propia** y sus `keywords`. Nada se deduce del enunciado
([ADR 0145](../adr/0145-no-heuristic-decomposer.md)).

## La condición de componibilidad, y qué decide

Ninguna pieza sola produce la referencia de la tarea. Ejemplo del banco de matemáticas:

| pieza | texto | referencia propia |
| --- | --- | --- |
| 1 | canicas de Ana | **12** |
| 2 | canicas de Bruno: 3 × 12 | **36** |
| 3 | canicas de Carla: 36 − 5 | **31** |
| | **referencia de la tarea** | **79** |

Ninguna de 12, 36 o 31 es 79: hay que componer las tres. Una célula que resuelva solo una pieza
**no resuelve la tarea**, y eso es lo que hace que el banco pueda distinguir un tejido de una célula.

## Lo que el auditor comprueba, y lo que no

| comprueba | no comprueba |
| --- | --- |
| ≥3 piezas por tarea | que una célula sola no resuelva la tarea **empíricamente** |
| pasos contiguos desde 1 | — |
| piezas distintas entre sí | — |
| ninguna pieza sola da la referencia | — |
| `keywords` presentes | — |

La segunda columna es la medición, exige generar respuestas y **no se ha corrido**. El auditor lo
declara en su propia salida para que nadie confunda una puerta estructural con un resultado.

## Lo que falta para cerrar R117

240 generaciones (40 tareas × 6 métodos) y **tres ablaciones**:

| ablación | qué falsa si no degrada |
| --- | --- |
| quitar una pieza | la pieza no se estaba usando |
| quitar una celda | la composición no necesitaba el pool |
| **permutar el orden** | lo que gana es la **longitud**, no la composición |

La tercera es la que decide. Si permutar las piezas no degrada la respuesta, la "composición" es un
efecto de tener más texto, y el veredicto es `artefacto` con el cuello en el método — no en el banco.

Está declarado como `propuesta_con_ADR` con sus cinco campos, no como resultado.
