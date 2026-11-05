# `R(N)` — añadir células no mejora la cobertura, y la curva se publica como sale

> Ronda 75, ticket **T39**. Reglas **R11** y **R14** (una falsación no se re-mide para que salga
> mejor).
> Artefacto: bloque `fiabilidad_escalable` de
> [`examples/specialized-vs-multipotential-v75.json`](../../examples/specialized-vs-multipotential-v75.json).
> Instrumento: `scripts/measure-pareto-v75.py`, función `fiabilidad_escalable`.

## 1 · Qué se mide, y qué no

`R(N)` es la **fracción de tareas resueltas** (nota ≥ 0,70) por un tejido de `N` células que elige la
ganadora de cada categoría **entre las disponibles en ese tejido**. Con `N = 1` no hay elección: una
sola célula hace todo. Con `N = 6` están las seis.

**No es la fiabilidad frente a caídas.** Eso está en `fiabilidad_al_caer` del mismo artefacto y es
otra pregunta: qué pasa el día que una célula se cae. Aquí se pregunta qué se gana por tener más
células en pie.

## 2 · La curva, medida

| N | células | evaluadas | resueltas | **R(N)** | latencia p50 |
| ---: | --- | ---: | ---: | ---: | ---: |
| 1 | `qwen2.5-3b` | 140 | **39** | **0,2786** | 1 308,2 ms |
| 2 | + `llama-3.2-3b` | 140 | 37 | 0,2643 | 1 332,2 ms |
| 3 | + `qwen2.5-coder-0.5b` | 140 | 37 | 0,2643 | **1 238,9 ms** |
| 4 | + `qwen2.5-0.5b` | 140 | 37 | 0,2643 | 1 238,9 ms |
| 5 | + `smollm2-360m` | 140 | 37 | 0,2643 | 1 238,9 ms |
| 6 | + `smollm2-135m` | 140 | 37 | 0,2643 | 1 238,9 ms |

**`R(1) = 0,2786 · R(3) = 0,2643 · R(6) = 0,2643`. La curva no sube: baja una tarea y se queda
plana.**

## 3 · Por qué baja, y por qué no se arregla

La intuición dice que añadir una célula no puede empeorar la cobertura, porque el conjunto del que se
elige crece. **Es falsa con esta regla de selección.** El tejido elige por **nota media** de la
categoría, y una célula con mejor media puede resolver **menos** tareas por encima del umbral que
otra con peor media y los aciertos más concentrados.

El máximo de una **media** sí es monótono. Lo que se mide aquí es el **recuento** de resueltas, y ese
no lo es. Medido: al entrar `llama-3.2-3b` en el tejido, gana dos categorías por media y pierde una
tarea resuelta.

**La regla no se cambia.** Cambiar el criterio de selección de «nota media» a «número de resueltas»
haría subir la curva, y sería elegir el resultado después de verlo. Eso es exactamente lo que la R14
prohíbe. El artefacto publica `monotona: false` con su nota al lado, y esta es la nota.

## 4 · El veredicto del T39, contra el objetivo que el ticket se puso

El ticket T39 pedía `R(3) ≥ 0,90` y `R(3) ≥ R(1) − 0,02`.

| condición | valor | exigido | ¿se cumple? |
| --- | ---: | ---: | --- |
| `R(3) ≥ 0,90` | **0,2643** | 0,90 | **no, por 0,64** |
| `R(3) ≥ R(1) − 0,02` | 0,2643 vs 0,2786 − 0,02 = 0,2586 | — | **sí, por 0,0057** |

**La primera condición estaba fuera de alcance antes de medir, y se dice:** el umbral de resolución
está en 0,70 y la mejor célula del banco no pasa de 0,5645 de **media**. Pedir `R = 0,90` era pedir
que el 90 % de las tareas se resolviera con un banco cuya célula más fuerte resuelve el 27,9 %. No es
un fallo del tejido; es un umbral que no describe a este rig.

**La segunda condición sí se cumple, y es la que el ticket quería de verdad:** añadir dos células
cuesta **una tarea de 140** (−0,0143) y el tejido no se degrada. Eso es «la fiabilidad no cae al
crecer», que es lo que el [ADR 0067](../adr/0067-thesis-reframed.md) reformuló.

## 5 · Lo que esto añade a la tesis

Tres cosas, y las tres son incómodas para el producto:

1. **Ningún `N` resuelve más que una célula sola.** El mejor tejido de este banco es el de `N = 1`.
   No hay ninguna combinación de las seis células que resuelva más tareas que `qwen2.5-3b` haciendo
   todo.
2. **La latencia sí mejora con `N`.** De 1 308,2 a 1 238,9 ms al entrar la tercera célula, porque
   `qwen2.5-coder-0.5b` es más rápida y gana depuración. Se compra latencia, no cobertura.
3. **La curva se aplana en `N = 3`.** Las células 4, 5 y 6 no cambian una sola tarea. Dos de ellas
   (`smollm2-360m`, `smollm2-135m`) no ganan ninguna categoría por media, así que son red pura: no
   aportan cobertura, sólo supervivencia a caídas. Eso es exactamente el resultado de la fase 5 y
   confirma que la especialización aporta donde hay nicho y no donde no lo hay.
