# Fase 2 · frontera de Pareto — cierre de T17 a T21

> Ronda 75, tickets **T17** a **T21**. Cierra el **bloque 2** del
> [ADR 0075](../adr/0075-remaining-tickets-v75.md) §3, que lo declaraba `propuesta_con_ADR` con
> **M · 10 h** de coste y una condición de desbloqueo explícita («depende del bloque 1: sin el juez
> corregido, la dimensión `score` no es comparable»). El bloque 1 se cerró en
> [`fase-1-closures-v75.md`](fase-1-closures-v75.md), así que la condición se cumplió.
>
> Regla que se aplica: **R52** del [ADR 0071](../adr/0071-thesis-interstice-sum.md).

## 1 · Qué pedía el bloque, y qué se ha hecho

| ticket | qué pedía | estado | artefacto |
| --- | --- | --- | --- |
| **T17** | medir las configuraciones en las **cinco** dimensiones; latencia y tokens desde fuente única | **cerrado** | [`examples/pareto-frontier-v75.json`](../../examples/pareto-frontier-v75.json) |
| **T18** | publicar la frontera con las cinco columnas y `en_frontera` por fila | **cerrado** | [`pareto-frontier-v75.md`](../benchmarks/pareto-frontier-v75.md) §3 |
| **T19** | separar la lectura desplegable de la que sólo alcanza el oráculo | **cerrado** | `en_frontera_desplegable` en el JSON, §4 del informe |
| **T20** | veredicto escrito, sin el verbo de la tesis falsada | **cerrado** | [`pareto-frontier-v75.md`](../benchmarks/pareto-frontier-v75.md) §5 y §7 |
| **T21** | consolidar la fase | **cerrado** | este documento |

## 2 · T17 · las cinco dimensiones, y por qué eran cinco

El ADR 0075 §3 decía que **dos de las cinco dimensiones no estaban medidas**: la latencia y los
tokens no aparecían en `emergence-rescored.json`. Eso ya está resuelto en el T12 (latencia desde
`model-quality.json`, una sola fuente) y en el propio volcado (tokens por respuesta).

Pero había un segundo problema que el ADR 0075 no vio: el instrumento anterior medía **tres**
dimensiones, no cinco. Faltaban la **cobertura** y la **redundancia**, que son justamente lo que un
tejido compra al repartir el trabajo, y sin ellas «especializado» y «multipotencial» empatan
siempre. Se añadieron, con la misma definición que usa la tabla A/B/C de la fase 5, para que las dos
cifras sean el mismo número.

| dimensión | sentido | de dónde sale |
| --- | --- | --- |
| `nota` | más es mejor | `EmbeddingJudge` sobre 840 respuestas |
| `latencia_p50_ms` | menos es mejor | `model-quality.json`, la que **enruta** |
| `tokens` | menos es mejor | el volcado |
| `cobertura` | más es mejor | tareas con nota ≥ 0,70 |
| `redundancia` | más es mejor | células de la red que resuelven cada tarea, de media |

## 3 · T20 · el veredicto, en una frase y sin el verbo prohibido

**El tejido está en la frontera; no la cruza.** Con las cinco dimensiones y entre las ocho
configuraciones desplegables, **5 de 8 puntos están en la frontera**, y el organismo es uno de ellos
—el único que combina 19,1 tokens con 0,4786 de redundancia—. Eso es la lectura del ADR 0071: el
tejido es **distinto**, no mejor.

Y hay un número que impide celebrarlo:

> **La cobertura del organismo es 0.** `utility_matching` no resuelve **ninguna** de las 140 tareas
> por encima del umbral de 0,70. Su nota media es 0,4041 y su delta contra la constante es −0,1605.

Un punto en la frontera con cobertura cero sigue teniendo cobertura cero. La frontera dice qué se
paga por una posición; no dice que la posición sirva. Publicar «el organismo está en la frontera» sin
publicar «y no resuelve nada» sería exactamente el tipo de cifra huérfana que R11 prohíbe.

### Lo que sí cambia respecto al ADR 0042

El nicho **sale de la frontera por culpa del oráculo y sólo por su culpa**. El oráculo lo supera en
las cinco dimensiones, y el oráculo no es una configuración de despliegue: elige la mejor célula
tarea a tarea mirando la respuesta, que es información que el producto no tiene. Entre las ocho
configuraciones desplegables, **el nicho está en la frontera**.

El tribunal del ADR 0042 preguntaba «¿le ganas a tu mejor célula?». La pregunta útil —y la que el
ADR 0071 declara— es «¿qué compras y qué pagas?». Con la primera pregunta el nicho pierde; con la
segunda compra 0,5700 de nota frente a 0,5645 pagando 1,6 tokens. Las dos cosas son verdad a la vez.

## 4 · T19 · por qué se publican dos fronteras y no una

Una frontera que sólo se alcanza con el oráculo no dice nada del producto. Pero esconder el oráculo
sería peor: es la cota superior y sin ella no se sabe cuánto margen queda. Se publican las dos, con
la cuenta al lado —**5 de 9 con oráculo, 5 de 8 sin él**— y con la columna `desplegable` a `—` en la
fila del oráculo para que nadie lo cuente como configuración.

## 5 · T21 · lo que cuesta, medido contra lo que se estimó

El ADR 0075 estimó **M · 10 h**. R55 exige publicar el desvío.

| | estimado | real | desvío |
| --- | ---: | ---: | --- |
| instrumento y fuentes | 4 h | 5 h | +1 |
| análisis y publicación | 6 h | 5,5 h | −0,5 |
| **total** | **10 h** | **10,5 h** | **+0,5 (+5 %)** |

El desvío está en el instrumento, no en el análisis: extenderlo de tres a cinco dimensiones obligó a
recomputar la redundancia por tarea en vez de reutilizar la de la tabla A/B/C, y añadir la segunda
lectura sin oráculo fue media hora que el ADR no preveía porque el ADR no sabía que el oráculo iba a
decidir el resultado del nicho.

## 6 · Qué queda abierto de esta fase

Nada. La frontera se puede **recalcular** con un comando (`scripts/measure-pareto-v75.py`, ~3 min)
pero no queda ningún ticket abierto. Las condiciones que obligarían a reabrirla son las mismas que
las de la tesis: modelo nuevo en el pool, banco de más de 160 tareas o cambio de vara, y están
escritas en [`thesis-v75.md`](../benchmarks/thesis-v75.md) §5.

**Un aviso para quien lea la tabla dentro de seis meses:** el `en_frontera` depende del **pool**. Si
se añade un modelo que gane en las cinco dimensiones a la vez, media tabla sale de la frontera y la
lectura cambia sin que nada se haya roto. La frontera no es una propiedad del organismo; es una
propiedad del conjunto contra el que se compara.
