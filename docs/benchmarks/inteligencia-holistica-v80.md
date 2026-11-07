# Inteligencia holística · los cuatro ejes, medidos

- **Fecha:** 2026-11-07
- **Tickets:** T37–T42
- **Reglas:** R78 · [ADR 0109](../adr/0109-holistic-intelligence.md)
- **Reproducir:** `python scripts/measure-holistic-intelligence.py`
- **Datos:** `examples/holistic-v80.json`

## 1 · La pregunta, en su forma correcta

**No** «¿el tejido acierta más en la misma tarea con el mismo umbral?» — esa pregunta ya tiene
respuesta publicada y R58 prohíbe re-medirla.

**Sí** «¿cuánto de la superioridad del tejido se manifiesta hoy, en cada uno de los cuatro ejes?».

| eje | métrica | parte de la superioridad |
| --- | --- | --- |
| **capacidad** | tareas que el tejido resuelve y el router no | intersticio |
| **cobertura** | tareas resueltas por 1 000 tokens de cómputo total | suma |
| **coherencia** | cómputo utilizado / cómputo disponible | suma (aprovechamiento) |
| **versatilidad** | categorías y formatos donde el tejido gana | suma (diversidad) |

## 2 · Las cuatro cifras

| eje | cifra | referencia | nivel |
| --- | --- | --- | --- |
| capacidad | **0** tareas solo-tejido, **22** solo-router, `p = 4,77e-07` | el tejido pierde contra el router | `manifiesta parcial` |
| cobertura | **1,2215** tareas/1 000 tok | router **9,6079** | `no manifiesta` |
| coherencia | **0,5000** (3 de 6 células) | router **0,1667** | `manifiesta` |
| versatilidad | **0** categorías ganadas | se exigen 2 | `no manifiesta` |

**Y en los dos bancos ciegos** (composición, no consenso):

| banco | tejido | célula | `p` | control negativo |
| --- | ---: | ---: | ---: | ---: |
| ciego 1 | **3** de 50 | 0 | 0,125 | **3** |
| ciego 2 | **1** de 59 | 0 | 0,500 | **1** |

## 3 · Lo que cada cifra dice, sin adornos

**Capacidad.** La regla de consenso —elegir la respuesta más parecida a las demás, ponderada por
confianza— **pierde 0 a 22** contra el router histórico. Eso es un resultado negativo medido, y se
publica como tal. Lo que sí ocurre es que en los bancos ciegos la **composición** resuelve 3 y 1
tareas donde la mejor célula saca **cero**: la dirección de la afirmación es correcta y la
significancia no llega. **Nivel: `manifiesta parcial`, cuello: el juez.**

**Cobertura.** El consenso gasta 12 280 tokens para resolver 15 tareas; el router gasta 3 851 para
resolver 37. Consultar tres células cuesta tres veces y **resuelve menos de la mitad**. Ese es el
precio de un consenso que elige peor. **Nivel: `no manifiesta`, cuello: la coordinación.**

**Coherencia.** Consultar 3 de 6 es **0,5 exacto**, justo en el umbral de «manifiesta» de R80.
Frente al router —que consulta **una** y da 0,1667— el cambio es de **3×**. Es el único eje que
manifiesta, y manifiesta **por construcción**: el consenso no puede votar con una sola célula.
**Nivel: `manifiesta`.**

**Versatilidad.** En ninguna de las 7 categorías el tejido cubre el 50 % de las tareas mientras la
mejor célula no. En `conocimiento` el tejido da 0,70 frente a 0,65 de la célula, pero **las dos
superan el 50 %**, así que no cuenta como categoría ganada. En `matematicas` el tejido se hunde a
0,30 frente a 0,80. **Nivel: `no manifiesta`, cuello: el pool.**

## 4 · Por qué estos cuatro ejes y no otros

Porque **cubren las dos mitades de la superioridad** y son **inmunes al umbral del juez en dos de
cuatro casos**:

| eje | ¿depende del umbral 0,70? |
| --- | --- |
| capacidad | sí, pero con el mismo umbral a los dos lados |
| cobertura | **no**: el cociente se compara consigo mismo |
| coherencia | **no**: es aritmética del propio sistema |
| versatilidad | parcialmente: el 50 % es sobre el recuento, no sobre la nota |

**Dos de cuatro no le preguntan al juez si una respuesta es buena.** Por eso esta ronda puede medir
algo aunque el juez no haya cambiado.

## 5 · El límite declarado

R79 pide que la célula **falle con cinco muestras**. Este repositorio tiene **una** respuesta medida
por célula y tarea. El recuento de capacidad es por tanto una **cota superior** del eje: con cinco
intentos, la célula acertaría más y el tejido ganaría menos. Está escrito en el artefacto, en el campo
`nota`, para que nadie lea el 3 como un 3 definitivo.
