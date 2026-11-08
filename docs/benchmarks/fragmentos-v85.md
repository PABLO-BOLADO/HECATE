# Síntesis de fragmentos · ronda 85

> Medido sobre los dos bancos ciegos de la ronda 82, con el juez de tres componentes de la ronda 83.
> Ninguna cifra de este documento se copia: todas salen de `scripts/measure-fragmentos-v85.py`, que
> escribe `examples/fragmentos-v85.json`.

## Qué se midió y por qué

La ronda 84 falsó la premisa de la ronda 83: el problema no era que las células se corrompieran al
componer, era que **no había nada que componer**. El 85,4 % de las tareas difíciles tienen **un solo
superviviente** por encima de 0,60, y votar una respuesta entera cuando no hay mayoría no puede ganar.

La pregunta de esta ronda es la única que queda: **¿y si se trocean las respuestas?**

| grupo | tareas | componen | de esas, aciertan |
| --- | ---: | ---: | ---: |
| difíciles (ninguna célula ≥ 0,60) | 41 | 6 (14,6 %) | **0 (0,0 %)** |
| fáciles | 99 | 38 (38,4 %) | 33 (86,8 %) |
| **total** | **140** | **44** | **33 → 75,0 %** |

La composición **no llega a donde no hay acuerdo**, y cuando llega acierta. Eso es exactamente lo que
la síntesis de fragmentos intenta cambiar.

## La primera medición, que falló

Concatenar los fragmentos de todas las células en el orden en que aparecen:

| apoyo exigido | tareas | mejora | iguala | empeora | Δ medio |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 140 | **8** | 50 | **82** | **−0,0965** |
| 2 | 140 | **0** | 21 | **119** | **−0,4037** |

**Empeora.** La causa no es la concatenación en sí: es que el juez de corrección compara la **última**
cifra, y una concatenación larga termina con el número de la última célula consultada.

## La segunda medición, con la conclusión al final

Si el fragmento **más corroborado** se coloca al final, la ruta de verificación lee la conclusión
compuesta. Con apoyo 1:

| variante | resueltas | gana | pierde | cobertura |
| --- | ---: | ---: | ---: | ---: |
| **`sintesis_por_tipo`** | **64** | 7 | 1 | **4,9008** |
| ablación (selección pura) | 58 | 0 | 0 | 4,4414 |
| restricción (fusión en todo) | 51 | 9 | 16 | 3,9054 |
| permutación (tipo rotado) | 54 | 0 | 4 | 4,1351 |

## Por tipo

| tipo | n | selección | síntesis | Δ | gana | pierde |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `codigo` | 20 | 12 | **15** | **+3** | 3 | 0 |
| `depuracion` | 20 | 5 | **8** | **+3** | 4 | 1 |
| `matematicas` | 20 | 19 | 19 | 0 | 0 | 0 |
| `creatividad` | 20 | 1 | 1 | 0 | 0 | 0 |
| `uso_herramientas` | 20 | 9 | 9 | 0 | 0 | 0 |
| `conocimiento` | 20 | 4 | 4 | 0 | 0 | 0 |
| `razonamiento` | 20 | 8 | 8 | 0 | 0 | 0 |

Los cinco tipos con Δ = 0 no son un fracaso de la síntesis: **son el enrutado funcionando**. Delegan
en `seleccion` porque su referencia es **un valor** y trocearla la rompe. La prueba está en la
variante `restriccion`, que los fusiona a todos: 51 resueltas, 16 pérdidas.

## Estabilidad por banco

| banco | n | selección | síntesis | Δ |
| --- | ---: | ---: | ---: | ---: |
| `ciego-1-v82.json` | 80 | 41 | 44 | **+3** |
| `ciego-2-v82.json` | 60 | 17 | 20 | **+3** |

El efecto **no vive en un banco**. Es la condición que R107 exige y la que separa un efecto de una
casualidad de 80 tareas.

## Coherencia, que no sube y se declara

| método | supervivientes | consultadas | coherencia |
| --- | ---: | ---: | ---: |
| `sintesis_por_tipo` | 137 | 420 | 0,3262 |
| `seleccion` | 140 | 420 | 0,3333 |

`supervivientes` cuenta **sólo** las células que aportan un fragmento con apoyo ≥ 2. Con apoyo 1
**todas** las células aportan algo, así que contar aportantes habría dado `supervivientes = consultadas`
y una coherencia de **1,0 regalada**. Sería el error de la ronda 80: una métrica que sube cuando el
pool empeora mide redundancia.

## Veredicto

| criterio | valor | umbral | ¿cumple? |
| --- | --- | --- | --- |
| resueltas sobre la ablación | +6 | > 0 | **sí** |
| restricción frente a la declarada | −13 | < 0 | **sí** |
| permutación frente a la ablación | −4 | < 0 | **sí** |
| delta en ciego-1 | +3 | > 0 | **sí** |
| delta en ciego-2 | +3 | > 0 | **sí** |
| aciertos frente a pérdidas | 7 vs 1 | — | $p = 0{,}0352$, potencia $0{,}989$ |
| cobertura frente al router (13,07) | 4,9008 | ≥ 13,07 | **no** |
| capacidad | +0,12 | ≥ +2,00 | **no** |

**`efecto real` en la palanca; `no manifiesta` en el eje.** Es la primera vez en cinco rondas que una
palanca mueve algo medible, y sigue sin cerrar la brecha con el router. Las dos cosas se publican
juntas o no se publica ninguna.
