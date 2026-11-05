# La tesis, con el instrumento corregido: **sigue falsada, y ahora se sabe por qué**

> Ronda 75, tickets **T14** y **T15**. Cierra la pregunta que el
> [ADR 0072](../adr/0072-profile-correction.md) dejó abierta: *¿la falsación del ADR 0042 era del
> instrumento?*
>
> Artefactos: [`examples/tesis-v75.json`](../../examples/tesis-v75.json),
> [`examples/negative-control-v75.json`](../../examples/negative-control-v75.json) y
> [`examples/router-latency-source.json`](../../examples/router-latency-source.json).
> Instrumento: `cargo test -p hecate_node --test four_metrics metrica_28` y `metrica_29`.

## 1 · Los tres defectos, cerrados

| defecto | estado | cómo |
| --- | --- | --- |
| 1 · juez distinto | **cerrado** | perfil y resultado con `EmbeddingJudge`, 840 respuestas, 20 tareas por categoría |
| 2 · latencia distinta | **cerrado y cuantificado** | una sola fuente (`model-quality.json`); **60 de 140 decisiones cambian** |
| 3 · sin control de fuga | **cerrado** | 5 pliegues en el ajuste del perfil (T01) y 5 pliegues + bootstrap en la evaluación |

## 2 · El veredicto

| política | score | tokens | p50 | desvíos |
| --- | ---: | ---: | ---: | ---: |
| constante (`qwen2.5-3b`) | **0,5645** | **11,8** | 2 859,1 ms | 0 |
| organismo (`utility_matching`, perfil v4) | 0,4041 | 19,1 | **2 042,2 ms** | **140** |

| pliegue | 0 | 1 | 2 | 3 | 4 |
| --- | ---: | ---: | ---: | ---: | ---: |
| delta organismo − constante | −0,1591 | −0,1675 | −0,1435 | −0,1612 | −0,1711 |

- **delta medio: −0,1605**
- **IC95 (bootstrap 2 000): [−0,1993, −0,1251]** — el intervalo entero está por debajo de cero
- **veredicto: `pierde`**
- por tarea: **103 peor**, 36 mejor, mediana −0,0917

**Los cinco pliegues son negativos y el intervalo no roza el cero.** No es un empate: es una derrota
medida.

## 3 · La causa, y no es el instrumento

El ADR 0042 falsó la tesis con un perfil medido de otra forma, y esta ronda existía para comprobar
si el instrumento era el culpable. **No lo era.** Con el perfil corregido el organismo pierde más,
no menos: −0,1605 frente al −6,4 % que se publicó entonces.

Y la razón se ve en una tabla:

| célula | media de las 7 categorías | tareas resueltas (≥ 0,7) |
| --- | ---: | ---: |
| **`qwen2.5-3b`** | **0,5645** | **39 de 140** |
| `llama-3.2-3b` | 0,4578 | 11 |
| `qwen2.5-coder-0.5b` | 0,4109 | 7 |
| `qwen2.5-0.5b` | 0,4015 | 5 |
| `smollm2-360m` | 0,3748 | 4 |
| `smollm2-135m` | 0,2860 | 1 |

**`qwen2.5-3b` gana en las siete categorías.** No hay nicho que explotar: la mejora posible por
especializar es de 0,045 en conocimiento, 0,024 en creatividad, 0,007 en depuración y 0,002 en
código — todas dentro del intervalo que contiene el cero. **La política que se desvía de la constante
solo puede perder, y por eso pierde en las 140 tareas.**

Esto es lo que el [ADR 0042](../adr/0042-thesis-v39.md) llamó «margen fuera del alcance de cualquier
señal previa a la respuesta», ahora medido con el instrumento correcto y con una explicación
mecánica: **el pool no tiene diversidad que el enrutado pueda aprovechar.**

## 4 · El control negativo: la ganancia sí viene de la categoría

| | delta |
| --- | ---: |
| etiquetas **verdaderas** | **+0,0054** |
| 200 barajados de la categoría | **+0,0002** (sd 0,0006) |
| veredicto | **control válido** |

La ganancia de mandar cada tarea a la ganadora de su categoría **cae a cero** al destruir la
información de categoría. El instrumento mide la categoría y no otra cosa — pero el tamaño de esa
ganancia, **+0,0054**, es dos milésimas por encima de cero. Es decir: la categoría **sí** informa, y
lo que informa es casi nada.

Un control que no cae invalidaría el T02; éste cae, así que el T02 vale.

## 5 · El defecto 2, cuantificado: **60 decisiones invertidas**

El [ADR 0072](../adr/0072-profile-correction.md) sabía que había un factor 5,8× entre la latencia
del perfil y la de la evaluación, pero **no cuántas decisiones cambiaba**. Ahora se sabe:

| | valor |
| --- | ---: |
| factor peor medido | **11,93×** (5 691 ms del perfil frente a 477 ms medidos) |
| decisiones que cambian | **60 de 140** |
| categorías afectadas | código, depuración y uso de herramientas (las tres completas: 20+20+20) |

**El término de coste estaba invirtiendo el 43 % del reparto.** Y no en cualquier sitio: en las tres
categorías donde el perfil v4 dice que **no hay nicho**. Con la latencia del perfil, la célula
«barata» parecía cara y el reparto se iba a otra; con la latencia medida, la barata es barata de
verdad.

Esto **no rescata la tesis**: el T02 ya usa la fuente correcta y sigue perdiendo. Lo que hace es
explicar por qué las mediciones anteriores del organismo eran erráticas — estaban midiendo un
término de coste que no era el del producto.

## 6 · Lo que este documento cierra y lo que no

**Cierra:** la duda del ADR 0072. **La causa de la falsación no era el instrumento**, y eso se puede
afirmar porque los tres defectos están cerrados y el veredicto sigue siendo negativo con un intervalo
que no toca el cero.

**No cierra:** la pregunta de diseño. Que el tejido no gane en **nota** no dice que no sirva; el
organismo **es el más barato en tokens de los nueve puntos de la frontera** (19,1 frente a 20,2 de la
constante y 28,5 del oráculo) y es **1 400 ms más rápido que la constante**. Eso es
[`pareto-frontier-v75.md`](pareto-frontier-v75.md), y es otra pregunta.

**Y no autoriza a cambiar el tribunal.** El veredicto es `pierde` contra la métrica de la tesis. Que
exista una lectura en la que el organismo está en la frontera no lo convierte en ganador: son dos
preguntas distintas y se publican por separado.
