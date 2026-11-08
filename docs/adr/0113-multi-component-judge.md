# ADR 0113 · R84 · El juez distingue acuerdo de corrección

- **Estado:** aceptado, **vinculante**
- **Fecha:** 2026-11-07
- **Cumple:** R84 · relacionado con [ADR 0109](0109-holistic-intelligence.md),
  [ADR 0115](0115-capacity-with-full-architecture.md)

## 1 · El defecto que mide este ADR

El juez del proyecto es **coseno contra la referencia** (`EmbeddingJudge`) o una combinación de
coseno, nota graduada y castigo por longitud (`MultiCriteriaJudge`). Los dos miden **parecido**, y
parecido no es corrección.

Dos respuestas pueden tener el **mismo coseno** contra la referencia y ser una correcta y la otra
no. Los tres casos que se ven en el banco:

| caso | qué pasa | qué mide el coseno |
| --- | --- | --- |
| respuesta larga que repite palabras de la referencia | cubre mucho vocabulario, razona mal | **alto** |
| respuesta corta y exacta (`17`) | acierta y no explica | **depende de la longitud de la referencia** |
| respuesta que llega al número por un camino inválido | coincide sin justificar | **alto** |

**El eje de capacidad de la ronda 80 midió con este instrumento** y dio 0 solo-tejido / 22
solo-router. Ese cero **puede ser del sistema o puede ser del juez**, y con un juez de una sola
componente **no se puede distinguir**. Eso es lo que R84 arregla: si el juez no distingue, el eje no
mide lo que dice medir.

## 2 · Los tres componentes y sus pesos

**Juez final = 0,40 · corrección + 0,40 · razonamiento + 0,20 · calibración.**

| componente | peso | qué responde | cómo se calcula cuando la tarea lo permite |
| --- | --- | --- | --- |
| **corrección** | 0,40 | ¿el resultado es el correcto? | comparación **exacta** normalizada contra la referencia (número, identificador, salida de código); si la tarea no es verificable, cae al coseno y **se declara** |
| **razonamiento** | 0,40 | ¿el proceso lleva al resultado? | extracción de pasos, coherencia entre pasos y presencia del resultado final en el último paso |
| **calibración** | 0,20 | ¿la confianza declarada coincide con el acierto? | `1 − ECE` sobre la confianza que la célula declara |

**Los pesos son 40/40/20 y no se ajustan después de ver el resultado.** Se calibran sobre 25 tareas
de entrenamiento y se validan sobre 25 de reserva; si el ajuste mueve un peso más de 0,10, se
publica el antes y el después. Es la lección del denominador: **el criterio se declara en este ADR
antes de medir**.

## 3 · Por qué tres y no dos ni cinco

- **Corrección sola** es lo que ya había: coseno. Repetirla con otro nombre no arregla nada.
- **Razonamiento solo** premia explicaciones largas, que es el sesgo contrario y también se mide mal.
- **Calibración sola** premia decir «no estoy seguro» siempre.
- **Las tres juntas** separan los tres casos de la tabla del punto 1: la respuesta larga pierde en
  razonamiento, la corta y exacta gana en corrección, y la que acierta por casualidad pierde en
  calibración.

Cinco componentes no caben: cada uno añade una forma de fallar y el banco no tiene tareas para
calibrarlos todos sin sobreajustar.

## 4 · El criterio de aceptación, que es comparativo

**No basta con que el juez nuevo puntúe.** R84 exige comparar los dos sobre **las mismas 50 tareas**:

- Si el **ranking de células cambia** → el juez anterior era **insensible** a algo que importa, y se
  documenta qué.
- Si el **ranking no cambia** → el juez anterior bastaba **para este banco**, y se dice así, sin
  fingir que el nuevo es mejor por ser nuevo.

Las dos salidas son un resultado. Lo que no se admite es publicar el juez nuevo sin la comparación.

## 5 · Dónde vive

`python/hecate/runtime/task_judge.py` con los tres componentes en un módulo cada uno
(`correccion.py`, `razonamiento.py`, `calibracion.py`) y el combinador en `TaskJudge`. El artefacto
`examples/judge-v81.json` publica la puntuación **por componente** de las 50 tareas, no solo la
final: sin el desglose no se puede auditar cuál de los tres decidió.

## 6 · Lo que este ADR no promete

No promete que el eje de capacidad vaya a manifestarse. Promete que **si no se manifiesta, se sabrá
si es el sistema o el instrumento**, que es la única pregunta que la ronda 80 no pudo contestar.
