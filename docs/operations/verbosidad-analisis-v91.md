# Cuánto escriben y cuánto necesitan (v91 · T21–T25)

**Cinco medidas sobre el banco y sobre el volcado, sin gastar una generación.** Y un hallazgo que
cambia lo que la ronda puede afirmar: **el juez vigente premia escribir, y la corrección cae cuando se
escribe más.**

Cifras de `scripts/analiza-verbosidad-v91.py` y `scripts/juzga-verbosidad-v91.py`. Ninguna escrita a
mano.

---

## 1 · T21 · La referencia mide 3,25 tokens

| | caracteres | tokens estimados |
| --- | ---: | ---: |
| media | 13,48 | 3,37 |
| mediana | **13,00** | **3,25** |
| p90 | 28,00 | 7,00 |
| mínimo | — | — |
| máximo | — | — |

**La respuesta esperada de una tarea cabe en tres tokens.** El banco no pide ensayos: pide un número, un
identificador, una palabra.

> **Este es el suelo de la comparación.** Con `META_TOKENS = 15,0`, el ítem de tokens da 1,0 cuando la
> célula escribe 15 tokens o menos: **cuatro veces la longitud de la referencia**. El margen ya era
> generoso; lo que la fase 1 midió es que el producto escribe **62,12**, quince veces la referencia.

**La estimación es `caracteres / 4,0` y se declara como estimación**: el banco guarda texto, no ids de
token, y no hay tokenizador del modelo en este script. Sirve para el orden de magnitud, que es lo que
T21 necesita.

## 2 · T22 · La longitud de las respuestas, por célula y por categoría

### 2.1 Por célula (140 respuestas cada una)

| célula | n | media | p50 | p90 |
| --- | ---: | ---: | ---: | ---: |
| `llama-3.2-3b` | 140 | 41,33 | 29,0 | **96,0** |
| `qwen2.5-0.5b` | 140 | 31,74 | 20,5 | 84,3 |
| **`qwen2.5-3b`** | 140 | **20,21** | **14,0** | 47,0 |
| `qwen2.5-coder-0.5b` | 140 | 30,67 | 17,5 | **96,0** |
| `smollm2-135m` | 140 | 75,84 | **96,0** | **96,0** |
| `smollm2-360m` | 140 | 42,02 | 26,0 | **96,0** |

**`qwen2.5-3b` es la más breve de las seis por mediana (14 tokens)** y la única que no toca el p90 de
96. Eso no la hace correcta: es la que menos escribe, y el punto entero de la ronda es que escribir poco
no es lo mismo que acertar.

### 2.2 Por categoría (120 respuestas: seis células × 20 tareas)

| categoría | n | media | p50 | p90 |
| --- | ---: | ---: | ---: | ---: |
| `codigo` | 120 | **69,35** | 91,0 | 96,0 |
| `depuracion` | 120 | **69,26** | 77,5 | 96,0 |
| `uso_herramientas` | 120 | 37,73 | 25,5 | 96,0 |
| `creatividad` | 120 | 30,77 | 19,5 | 96,0 |
| `razonamiento` | 120 | 29,23 | 18,0 | 96,0 |
| `matematicas` | 120 | 22,99 | 14,0 | 59,1 |
| `conocimiento` | 120 | 22,78 | 15,0 | 43,0 |

**Las dos categorías de código escriben el triple que las de conocimiento**, y las dos tocan el p90 de
96. No es casualidad: son las que se prestan a pegar bloques, listas y pasos numerados.

## 3 · T23 · Dónde está la cifra: en el 76,7 % de las respuestas **no está**

Se busca la referencia, palabra por palabra, en una ventana de **15 tokens** al principio y al final.

| dónde | respuestas | % |
| --- | ---: | ---: |
| en los primeros 15 tokens | 177 | 21,1 % |
| **en los últimos 15 tokens** | **16** | **1,9 %** |
| en medio | 3 | 0,4 % |
| **no aparece** | **644** | **76,7 %** |

**El criterio del prompt —«si la cifra está al final en >80 %, la verbosidad no es decoración»— NO se
cumple: está al final en el 1,9 %.** Y la lectura que se desprende es peor que la que el prompt
esperaba:

> **Tres de cada cuatro respuestas del volcado no contienen la referencia en ninguna parte.** No es que
> la cifra esté enterrada al final de un ensayo: es que **el ensayo no lleva la cifra**.

Eso desmonta la hipótesis de que la verbosidad sea «la estructura que el juez lee» en el sentido de que
la respuesta correcta esté envuelta en relleno. Lo que hay es **relleno sin respuesta** en la mayoría de
los casos, y el juez puntúa ese relleno.

**Cuidado con la conclusión fácil:** que la referencia no aparezca **no** prueba que la respuesta esté
mal. `qwen2.5-3b` puede responder `4` donde la referencia es `2 + 2 = 4` y la búsqueda literal no casa.
Por eso T25 se mide con el juez completo y no con esta búsqueda.

## 4 · T24 · El coste de la verbosidad, por categoría

Tokens que sobran sobre la longitud estimada de la referencia:

| categoría | tokens medios | referencia | **sobrante medio** |
| --- | ---: | ---: | ---: |
| `codigo` | 69,35 | 4,60 | **64,75** |
| `depuracion` | 69,26 | 5,38 | **63,88** |
| `uso_herramientas` | 37,73 | 5,39 | 32,35 |
| `razonamiento` | 29,23 | 1,66 | 27,57 |
| `creatividad` | 30,77 | 4,33 | 26,44 |
| `matematicas` | 22,99 | 0,49 | 22,50 |
| `conocimiento` | 22,78 | 1,75 | 21,03 |

**La categoría más cara escribe 64,75 tokens de más sobre una referencia de 4,60.** Y la más barata
—`conocimiento`— sigue escribiendo **doce veces** la referencia.

## 5 · T25 · La correlación, y el hallazgo que cambia la ronda

### 5.1 Con la cobertura de la referencia (solo la componente de corrección)

| | |
| --- | ---: |
| n | 840 |
| Pearson(tokens, cobertura) | **+0,0288** |
| t | 0,84 |
| p | **0,404** |
| ¿significativo al 5 %? | **no** |

**Con la corrección sola, escribir más no premia nada.** Es la primera señal de que el premio a la
longitud no está en acertar.

### 5.2 Con el juez vigente de tres componentes (el que decide, R138)

| magnitud | Pearson vs tokens | t | p | ¿significativo? |
| --- | ---: | ---: | ---: | --- |
| **nota** | **+0,1082** | 3,15 | 0,0016 | **sí** |
| **corrección** | **−0,1305** | −3,81 | 0,0001 | **sí, y NEGATIVA** |
| **razonamiento** | **+0,5118** | 17,24 | ~0 | **sí, y enorme** |

> **El hallazgo.** La nota sube con los tokens (+0,11), pero **la corrección baja** (−0,13) y **el
> razonamiento sube** (+0,51). El premio a la longitud **no es que las respuestas largas acierten más**:
> es que el componente de razonamiento mide estructura —pasos declarados, resultado al final— y eso se
> compra escribiendo.

**Es el sesgo que la ronda 86 creyó haber cerrado.** El ADR 0113 puso el razonamiento con peso 0,40
precisamente para no juzgar solo por acuerdo. Y lo que se comprueba hoy es que ese 0,40 **premia la
longitud con una correlación de +0,51**, mientras la corrección **castiga** la longitud con −0,13.

### 5.3 La explicación completa del pool de 2, que la ronda 90 no tenía

La ronda 90 midió que el pool de 2 sube la nota **+0,475** y cuesta **−1,031** en tokens, con un neto de
**−0,555**, y concluyó que «las respuestas largas puntúan más». Con estas cifras se puede decir **por
qué**:

| componente | peso | cómo responde a más tokens |
| --- | ---: | --- |
| corrección | 0,40 | **baja** (−0,13) |
| razonamiento | 0,40 | **sube** (+0,51) |
| calibración | 0,20 | repartida entre las dos al no haber confianzas |

$$0{,}40 \times (-0{,}13) + 0{,}40 \times (+0{,}51) = -0{,}052 + 0{,}204 = +0{,}152\ \text{por unidad}$$

**El signo de la nota lo decide el componente de razonamiento, y va en contra de la corrección.** El
pool de 2 compró nota comprando estructura, no aciertos.

### 5.4 Lo que esto obliga a cambiar en la fase 3

**La nota va a bajar cuando se acorte, y eso no es una pérdida de calidad.** La predicción de P2
—«la nota no baja más de 0,02»— se escribió suponiendo que la nota mide calidad. Medido lo que mide,
hay que decirlo antes de medir la fase 3:

> **Si la variante corta baja la nota, hay que separar los dos componentes antes de concluir nada.** Una
> caída de nota causada por el componente de razonamiento **no** es una pérdida de corrección: es el
> juez cobrando el peaje de haber dejado de escribir pasos. Y una subida de corrección con caída de nota
> sería **una mejora del sistema con una bajada de la métrica**, que es el defecto que la ronda 80 pagó
> caro.

Eso se mide en la fase 3 (T39), con los tres componentes publicados por separado. **Aquí se declara que
la nota sola no sirve para decidir el trade**, y se hace antes de ver el resultado de la fase 3.

## 6 · Lo que esta fase NO puede afirmar

- **No afirma que la nota del volcado sea la del producto.** El volcado lleva un mensaje de sistema de
  brevedad que el producto no manda (`docs/operations/configuracion-del-producto-v91.md`). Lo que se
  mide aquí es **la estructura del juez**, que es la misma para los dos.
- **No afirma que las respuestas largas estén mal.** La búsqueda literal de T23 no distingue `4` de
  `2 + 2 = 4`, y por eso T25 usa el juez completo.
- **No afirma que el sesgo se pueda quitar sin mover el umbral.** Quitarlo es cambiar el juez, y eso es
  un ADR con su propia aritmética — no una decisión de esta fase.
- **No re-mide el pool de 2** (R14). Se **explica** con las componentes, que es otra cosa.

## 7 · Los artefactos

| ticket | artefacto |
| --- | --- |
| T21, T22, T23, T24 | `examples/verbosidad-analisis-v91.json` |
| T25 | `examples/juez-verbosidad-v91.json` |
| T20 (presupuesto) | `docs/operations/presupuesto-generacion-v91.md` |

## 8 · Verificación

```bash
.venv/Scripts/python.exe scripts/analiza-verbosidad-v91.py   # T21-T25 con la cobertura
.venv/Scripts/python.exe scripts/juzga-verbosidad-v91.py     # T25 con el juez de tres componentes
```

Las dos correlaciones de §5.2 salen de la segunda orden. Si este documento y el artefacto discrepan,
manda el artefacto.
