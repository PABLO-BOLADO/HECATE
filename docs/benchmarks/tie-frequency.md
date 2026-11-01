# La frecuencia real de empates: el 49,7 % era del juez, y no es la causa del 0 %

> Ticket 2 del prompt 59. **La premisa del prompt es falsa por medición.** El fallback no desvía
> porque **ninguna alternativa gana lo suficiente**, no porque el empate se cuente como derrota.
> Los pares que más cerca están del umbral tienen **cero empates**.

## Qué se midió

Para cada par `(tarea, célula alternativa)` del volcado de 840 respuestas, contra la célula por
defecto, se clasifica el enfrentamiento en **victoria estricta**, **empate** o **derrota estricta**,
agrupado por la **dimensión dominante** de la tarea —que es la clave con la que la política decide—.
Se hace con los dos jueces, porque el prompt 58 razonó sobre uno y la política usa el otro.

## La tabla que el ticket pedía

### `EmbeddingJudge` — el juez que la política usa

Defecto: `qwen2.5-3b`.

| Dimensión | Victorias | Empates | Derrotas | % empates |
| --- | ---: | ---: | ---: | ---: |
| razonamiento | 63 | 15 | 322 | 3,8 % |
| código | 32 | 1 | 62 | 1,1 % |
| depuración | 48 | **0** | 52 | **0,0 %** |
| uso_herramientas | 15 | **0** | 90 | **0,0 %** |
| **TOTAL** | **158** | **16** | **526** | **2,3 %** |

### `MockEvaluator` — el juez con el que se razonó en el prompt 58

Defecto: `llama-3.2-3b`.

| Dimensión | Victorias | Empates | Derrotas | % empates |
| --- | ---: | ---: | ---: | ---: |
| razonamiento | 27 | 208 | 165 | 52,0 % |
| código | 12 | 43 | 40 | 45,3 % |
| depuración | 21 | 46 | 33 | 46,0 % |
| uso_herramientas | 5 | 51 | 49 | 48,6 % |
| **TOTAL** | **65** | **348** | **287** | **49,7 %** |

**El 49,7 % es real y era del juez viejo.** `MockEvaluator` puntúa por longitud y cobertura de
palabras del enunciado, que son valores enteros repetidos: dos respuestas de células distintas a la
misma pregunta sacan el mismo número con muchísima frecuencia. `EmbeddingJudge` compara embeddings
de 384 dimensiones y da **2,3 %**.

## La cifra que decide, y que no estaba en el ticket

La tasa global agrega las seis alternativas y **oculta lo único que importa**: la política razona
por par `(dimensión, alternativa)`, no por promedio. Ordenados por probabilidad de ganar con la
regla vigente:

| Dimensión | Alternativa | Vic | Emp | Der | `P(gana)` vigente | `P(gana)` con empate = ½ |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| depuración | `smollm2-360m` | 12 | **0** | 8 | 0,8083 | 0,8083 |
| código | `qwen2.5-coder-0.5b` | 11 | **0** | 8 | 0,7483 | 0,7483 |
| depuración | `qwen2.5-0.5b` | 11 | **0** | 9 | 0,6682 | 0,6682 |
| depuración | `qwen2.5-coder-0.5b` | 10 | **0** | 10 | 0,5000 | 0,5000 |

**Los cuatro mejores pares tienen cero empates, y por eso las dos columnas son idénticas.**

- Pares que superan el umbral de 0,90: **0 de 20**.
- Pares donde el fix del empate cambiaría el resultado: **0 de 20**.

## El veredicto

**El fallback no desvía porque ninguna alternativa gana lo suficiente.** El mejor par gana 12 veces y
pierde 8, que da `P(gana) = 0,8083`. El umbral exige 0,90, y con el prior uniforme eso son **8
victorias sin ninguna derrota** — que en 20 tareas de una dimensión es prácticamente imposible: basta
una derrota para que haga falta compensarla.

Tratar el empate como media victoria es **estadísticamente correcto** y **mediblemente inerte**. Se
implementa igual (ticket 3) porque el estimador actual descarta información real —2,3 % de las
comparaciones— y porque un contador que mezcla «no hay información» con «hay información en contra»
está mal por construcción, no porque hoy mueva la aguja.

Pero **no se puede atribuir el 0 % al empate**, y el prompt lo atribuía. La causa medida es:

```text
el espacio de alternativas no contiene una célula que bata a la constante
en ninguna dimensión con la consistencia que el umbral exige
```

## Lo que esto cambia en el camino crítico

El prompt 59 pedía cerrar «el hallazgo que bloquea la captura de margen» con un fix del empate. El
fix **no desbloquea nada**: se puede implementar y el resultado será el mismo 0 % de desvíos.

Lo que sí queda claro es **dónde está el margen**: en elegir bien la constante, que es exactamente lo
que midió `metrica_19` —**+49,9 %** del margen con la matriz de referencia frente a 0,0 % con la
ciega—. El mecanismo de desvío no aporta y no ha aportado nunca en ningún escenario medido.

**Consecuencia honesta para el veredicto de release:** el release no se decide por un fallback que
empieza a desviar, porque eso no ha ocurrido. Se decide por la NCM y por lo que se pueda medir de los
papers e inventos.

## Reproducir

```bash
cargo test -p hecate_node --test four_metrics metrica_20 -- --nocapture
```
