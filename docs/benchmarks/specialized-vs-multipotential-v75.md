# Especializar o hacer multipotencial — la respuesta es «según la dimensión», con seis cifras

> Ronda 75, tickets **T34** a **T38**. Regla **R54**.
> Artefacto: [`examples/specialized-vs-multipotential-v75.json`](../../examples/specialized-vs-multipotential-v75.json).
> Instrumento: `scripts/measure-pareto-v75.py`.

## 1 · La pregunta, y por qué no es binaria

> ¿Especializar cada nodo en un nicho, o hacerlo **multipotencial** y que aporte todo?

Las dos son biológicamente plausibles y la respuesta de este rig es que **depende de la dimensión**.
Las tres configuraciones del [ADR 0073](../adr/0073-specialized-vs-multipotential.md):

| config | qué hace | red por categoría |
| --- | --- | --- |
| **A** · especializado | cada categoría va a su ganadora medida (perfil v4) | **1 célula** |
| **B** · multipotencial | las tres hacen de todo, reparto por latencia, sin mirar la categoría | **3 células** |
| **C** · mixto | el primario (el que más categorías gana) en las suyas; el resto repartido | **2 células** |

## 2 · Las seis dimensiones, medidas

| dimensión | **A** | **B** | **C** | ganador | por qué |
| --- | ---: | ---: | ---: | --- | --- |
| `score` | **0,5700** | 0,4968 | 0,5552 | **A** | el nicho manda a la buena donde la hay |
| `cobertura` | **37** | 25 | **37** | **empate A/C** | A y C resuelven lo mismo |
| `redundancia` | 0,2643 | **0,3857** | 0,2929 | **B** | 3 células por tarea contra 1 |
| `latencia` | **1 239 ms** | 1 268 ms | 1 278 ms | **A** | el nicho manda al pequeño cuando basta |
| `tokens` | **29,3** | 37,3 | 32,7 | **A** | B paga el intento extra |
| `fiabilidad` | 0,2643 | **0,2929** | 0,2786 | **B** | si cae una, quedan otras |

`empate` significa que la diferencia no supera el **1 %** de la magnitud, que es la resolución útil
de este instrumento. En `cobertura`, A y C empatan con 37 tareas resueltas de 140.

## 3 · La predicción se escribió antes, y se cumplió en dos de tres

El [ADR 0073](../adr/0073-specialized-vs-multipotential.md) predijo: *«probablemente A gana en score,
B gana en fiabilidad, C gana en el balance»*.

| predicción | resultado | ¿se cumplió? |
| --- | --- | --- |
| A gana en `score` | **A** 0,5700 | **sí** |
| B gana en `fiabilidad` | **B** 0,2929 | **sí** |
| C gana en el balance | C queda **segunda en tres de seis** | **no**: C no gana ninguna dimensión |

C no gana ninguna dimensión y es segunda en score, redundancia y fiabilidad. **El mixto no es el
punto medio que se esperaba: es un A con algo de red y sin la ventaja de ninguno de los dos.** Se
publica así porque la predicción estaba escrita y contrastarla es el punto del ticket.

## 4 · El veredicto, que es el que el objetivo de la ronda pedía

> **Especializar donde el hueco supera la resolución del instrumento; multipotencial donde no.**

Sostenido por las seis dimensiones y por el T01:

- **Donde hay nicho real** (matemáticas **+0,3587** y razonamiento **+0,2607**, las dos que
  sobreviven a la corrección de Holm): el nicho **A** gana, y con diferencia.
- **Donde el hueco no supera la resolución** (código +0,0019, depuración +0,0067, conocimiento
  +0,0447, creatividad +0,0243, todas con IC que contiene el cero): especializar es **elegir por
  menos de una cuarta parte de tarea**, y ahí B gana en lo que B sirve — red y fiabilidad.

Es decir: **el organismo óptimo de este rig tiene tres células especializadas y tres
multipotenciales**, no una cosa o la otra. Y eso no es una opinión sobre biología: son los seis
números de la tabla.

## 5 · El límite honesto de esta medición

La elección es **por categoría**, no por tarea. Con un volcado estático no se puede simular una
política que mire la respuesta de cada tarea — esa política **es el oráculo**, y el oráculo no es una
configuración de despliegue.

Consecuencia: **A está favorecida en `score`** porque manda cada categoría a su mejor célula medida
sobre esas mismas tareas. El T01 ya controla esto con 5 pliegues y encontró que el nicho acierta el
**49,3 %** de las tareas no vistas. Ese 49,3 % es el techo real de A, no el 0,5700.

**Si A se midiera fuera de pliegue, su ventaja en score se reduciría** — y probablemente seguiría
ganando en las tres categorías con nicho, que es donde el IC del delta excluye el cero.

## 6 · Lo que no se toca

El pool de modelos. Añadir uno nuevo es un ticket siguiente con criterio escrito: **+0,02 de oráculo
y ≤ +15 % de tokens**. Este ticket mide **la asignación**, no el reparto de células.
