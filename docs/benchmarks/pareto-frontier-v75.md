# La frontera de Pareto — cinco dimensiones, y el oráculo no es una configuración

> Ronda 75, tickets **T17** a **T20**. Regla **R52** del
> [ADR 0071](../adr/0071-thesis-interstice-sum.md).
> Instrumento: `scripts/measure-pareto-v75.py` → `examples/pareto-frontier-v75.json`.
>
> Este documento **no usa el verbo «domina»**: es el vocabulario de la tesis que el
> [ADR 0042](../adr/0042-thesis-v39.md) falsó, y describir con él un resultado nuevo sería volver
> al tribunal que se acaba de retirar. `check-rules.py --solo-pareto` lo comprueba.

## 1 · Por qué cambia el tribunal

El ADR 0042 falsó «el organismo supera a su mejor célula» con un tribunal de tres condiciones
**simultáneas**: nota mayor, tokens no mayores, latencia no mayor. Ese tribunal es más duro de lo
que el producto declara y es lo que produjo el veredicto «empata».

El ADR 0071 propone la lectura correcta: **el tejido vive a la vez en el intersticio y en la suma, y
es distinto de la célula, no mejor.** La métrica que corresponde a «distinto, no mejor» es la
frontera de Pareto:

> Un punto está en la frontera si **ninguna otra configuración lo supera en las cinco dimensiones a
> la vez**. Estar en la frontera no es ganar: es que no se puede mejorar en un eje sin empeorar otro.

Esto no es maquillaje: es el mismo número leído contra el objetivo que el producto declara. Lo que
se retira es un tribunal que exigía ganar en todo, y ese tribunal no lo cumple ninguna configuración
real de este rig.

## 2 · Las cinco dimensiones, cada una con su fuente

El T17 pide **cinco**, no tres. Con tres ejes fuera quedaban la disponibilidad y la redundancia, que
son justo lo que un tejido compra al repartir trabajo entre varias células; sin ellas,
«multipotencial» y «especializado» empatan siempre.

| dimensión | sentido | fuente |
| --- | --- | --- |
| `nota` | más es mejor | `EmbeddingJudge` sobre las 840 respuestas de `emergence-raw-v2.json` |
| `latencia_p50_ms` | menos es mejor | `examples/model-quality.json` — la latencia que **enruta**, una sola fuente (T12) |
| `tokens` | menos es mejor | los `tokens` por respuesta del propio volcado |
| `cobertura` | más es mejor | tareas con nota ≥ 0,70 servidas por la configuración |
| `redundancia` | más es mejor | media por tarea de cuántas células de la red resuelven esa tarea |

Ninguna se estima. La `redundancia` usa **la misma definición** que la columna `redundancia` de la
tabla A/B/C de la fase 5, para que las dos cifras sean el mismo número y no dos parecidos.

**Más dimensiones hacen la frontera más grande, no más pequeña.** Por eso este documento no publica
un ganador: publica una posición. Y por eso publica dos lecturas (§4).

## 3 · La tabla

Se genera ejecutando el instrumento; la que se publica está en
[`examples/pareto-frontier-v75.json`](../../examples/pareto-frontier-v75.json), que es la fuente y no
una copia.

| configuración | nota | latencia p50 | tokens | cobertura | redundancia | frontera | desplegable |
| --- | ---: | ---: | ---: | ---: | ---: | --- | --- |
| `llama-3.2-3b` | 0,4578 | 1 392,1 ms | 41,3 | 11 | 0,0786 | no | no |
| `qwen2.5-0.5b` | 0,4015 | **477,0 ms** | 31,7 | 5 | 0,0357 | **sí** | **sí** |
| `qwen2.5-3b` | **0,5645** | 1 308,2 ms | **20,2** | 39 | 0,2786 | **sí** | **sí** |
| `qwen2.5-coder-0.5b` | 0,4109 | 655,4 ms | 30,7 | 7 | 0,0500 | **sí** | **sí** |
| `smollm2-135m` | 0,2860 | 2 213,1 ms | 75,8 | 1 | 0,0071 | no | no |
| `smollm2-360m` | 0,3748 | 1 158,9 ms | 42,0 | 4 | 0,0286 | no | no |
| `oráculo (mejor célula por tarea)` | **0,6154** | 1 177,9 ms | 28,5 | **42** | **0,4786** | **sí** | — |
| `nicho (ganadora de la categoría, perfil v4)` | 0,5700 | 1 238,9 ms | 29,3 | 37 | 0,4071 | no | **sí** |
| `organismo (utility_matching, perfil v4)` | 0,4041 | 2 042,2 ms | **19,1** | **0** | **0,4786** | **sí** | **sí** |

**5 de 9 con oráculo · 5 de 8 sin él.**

## 4 · Las dos lecturas, y por qué hacen falta las dos

El oráculo elige la mejor célula **tarea a tarea mirando la respuesta**. No es una configuración de
despliegue: nadie sabe de antemano cuál contesta mejor. Se publica porque es la cota superior, pero
una frontera que sólo se alcanza con el oráculo no dice nada del producto.

Y resulta que la diferencia no es cosmética. **El nicho sale de la frontera por culpa del oráculo y
sólo por su culpa:** el oráculo lo supera en las cinco dimensiones (0,6154 > 0,5700 de nota,
1 177,9 < 1 238,9 ms, 28,5 < 29,3 tokens, 42 > 37 de cobertura, 0,4786 > 0,4071 de redundancia).
Entre las ocho configuraciones que se pueden desplegar, **el nicho está en la frontera**.

Eso es exactamente lo que el ADR 0042 no podía ver: el tribunal de tres condiciones preguntaba «¿le
ganas a tu mejor célula?» y la pregunta útil es **«¿qué compras y qué pagas?»**.

## 5 · Lo que dice cada posición

- **`qwen2.5-0.5b` compra latencia.** 477 ms, 2,7× más rápido que `qwen2.5-3b`, y paga 16,3 puntos
  de nota y 11,5 tokens. Es la posición de «contesta ya».
- **`qwen2.5-3b` compra nota por token.** La mejor nota de las células y el menor gasto de tokens
  del banco; paga 1 308 ms. Es la posición de «contesta bien y barato, con calma».
- **El nicho compra nota sin comprar latencia.** 0,5700 frente a 0,5645 de la constante, con
  cobertura 37. Cuesta 1,6 tokens más por respuesta. Ese es el intersticio que el ADR 0071 describe.
- **El organismo compra redundancia y paga todo lo demás.** Está en la frontera con la **peor nota
  (0,4041), la peor latencia (2 042,2 ms) y la cobertura más baja de todas: cero**. Es el único
  punto que combina 0,4786 de redundancia con 19,1 tokens, y por eso no se le puede superar en los
  cinco ejes a la vez. Pero **una cobertura de cero no es una posición, es un aviso**: la política
  `utility_matching` no resuelve **ninguna** de las 140 tareas por encima de 0,70. Ver §7.

## 6 · Lo que este ticket **no** dice

- **No dice que el organismo gane.** Dice dónde está en la frontera, que es otra cosa.
- **No revisa el ADR 0042.** Se añade una lectura nueva con fecha nueva; el documento fechado no se
  reescribe.
- **No sustituye a T14.** La tesis se decide contra el IC95 del delta (−0,1605, IC95
  [−0,1993, −0,1251]); la frontera dice **qué se paga** por cada posición, no quién gana.
- **No convierte una cobertura de cero en un empate.** Un punto en la frontera con cobertura 0 sigue
  teniendo cobertura 0.

## 7 · El hallazgo que hay que publicar aunque no sea el que se buscaba

**El organismo no resuelve ninguna tarea.** Con el umbral de resolución en 0,70, las 140 tareas de
`utility_matching` quedan por debajo. Su nota media es 0,4041 y su delta contra la constante es
−0,1605. Está en la frontera de Pareto por una razón legítima —tokens y redundancia— y por ninguna
razón de calidad.

Escrito sin adornos: **la posición del organismo en la frontera no lo salva.** Un producto que no
resuelve ninguna tarea no es un producto; es una configuración eficiente de una cosa que no
funciona. La frontera de Pareto es el tribunal correcto para decidir **qué configuración desplegar**
entre las que funcionan, y el organismo, hoy, no está en ese conjunto.

Esto es lo que el T18 tenía que medir y lo que el T20 deja escrito. El veredicto está en
[`fase-2-closures-v75.md`](../operations/fase-2-closures-v75.md) §3.
