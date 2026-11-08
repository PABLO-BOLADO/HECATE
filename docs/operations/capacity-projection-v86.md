# Capacidad con `cobertura_coste` recableado · R113

> La ronda 85 declaró una proyección de **+0,12 puntos** de capacidad sin verificarla. Esta ronda la
> verifica. Artefactos: `examples/eje-cobertura-v86.json`.

## Qué se recableó y qué no

| pieza del eje | antes | ahora | motivo |
| --- | --- | --- | --- |
| numerador (resueltas) | `seleccion` | **`sintesis_por_tipo`** | es la palanca que se mide |
| denominador (tokens) | 7 461 | **7 461** | la síntesis no llama a ningún modelo |
| referencia (router) | 13,0678 | **13,0678** | no cambia: es la misma medición |

**Mover sólo el numerador es el punto entero del ejercicio.** Si se hubieran movido los dos, la cifra
no diría cuál de los dos la movió — que es el defecto del cociente con denominador elegido después,
ya documentado en el ADR 0040.

## La medición

| concepto | selección | síntesis | Δ |
| --- | ---: | ---: | ---: |
| resueltas (banco 1) | 41 | **43** | **+2** |
| tokens (banco 1) | 7 461 | 7 461 | 0 |
| tejido (tareas/1 000 tok) | 5,4952 | **5,7633** | **+0,2681** |
| router | 13,0678 | 13,0678 | 0 |
| estado `min(1, tejido/router)` | 0,4205 | **0,4410** | **+0,0205** |

Con peso **0,04** sobre el ítem:

$$\Delta\text{capacidad} = 0{,}0205 \times 0{,}04 \times 100 = \mathbf{+0{,}0821}\ \text{puntos}$$

## El contraste con la proyección

| concepto | valor |
| --- | ---: |
| proyección declarada en `v4.3.3` | **+0,12** |
| medido | **+0,0821** |
| desvío | **−0,0379** |
| ¿cumple? | **NO** |

## Por qué la proyección era optimista, con la causa

La proyección contaba **44 resueltas**, que es lo que daba la síntesis con el juez anterior. Con el
juez corregido (R111) son **43**.

Ese acierto de diferencia era `c05/qwen2.5-0.5b`, cuya nota de 1,00 venía de que el último número de
su texto (32) coincidía con el `32` de `i32` en la referencia `let v: Vec<i32> = Vec::new();`. **Un
falso positivo del instrumento, no una tarea resuelta.**

Es decir: **el desvío de la proyección es exactamente el acierto que el juez corregido retira.** Las
dos cosas no son coincidencias separadas; son la misma. Eso es lo que hace que el error de la
proyección sea informativo y no un descuido.

## La capacidad resultante

| concepto | valor |
| --- | ---: |
| capacidad de `v4.3.3` | 70,38 |
| capacidad con el eje recableado | **70,47** |
| Δ | **+0,09** |
| R38 exige | +2,00 |
| ¿cumple R38? | **no** |

## Lo que este recableado **no** hace

No mueve R38. Sube una décima de punto de las doscientas que faltan. Lo que sí hace es **cerrar el
hueco metodológico**: la palanca está ahora en la fórmula, medida con el mismo instrumento con el que
se mide todo lo demás, y la proyección está comprobada en vez de declarada.

El release es **`v4.3.4`**, no `v4.4.0`.
