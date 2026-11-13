# ADR 0209 · El coste está en dos categorías, y la nota después de la primera frase no es coste puro

- **Estado**: aceptado
- **Fecha**: 2026-11-13
- **Ronda**: 95
- **Reglas**: R134 (el cuello se nombra con su tabla), R143 (la verbosidad es una palanca con
  control), R146 (con dos puntos no hay curva), R163 (la cola se publica), R164 (el neto se mide en
  el banco entero), R60 (la estimación declara su fuente)
- **Enmienda a**: [ADR 0208](0208-la-nota-se-paga-en-estructura.md) en un punto: **el recorte no es
  gratis en nota**, y la medición lo cuantifica.

## Contexto

El [ADR 0208](0208-la-nota-se-paga-en-estructura.md) dejó la tesis: la nota se paga en estructura y
el token marginal no la compra. Esta fase la mide **sobre las 140 respuestas que ya están en disco**
(`examples/calidad-banco-v94.json`, 280 generaciones del contrato v94), **sin gastar una sola
generación**. Todo lo que sigue sale de ahí, y el método de cada cifra está declarado en
`examples/formatos-v95.json` → `metodo_de_los_repartos`.

## Decisión

### 1 · El reparto del gasto (T9)

| categoría | n | tokens/tarea | tokens totales | cuota | nota | **nota por token** |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `depuracion` | 20 | **112,00** | 2 240,0 | **40,57 %** | 0,6415 | 0,00573 |
| `codigo` | 20 | **91,35** | 1 827,0 | **33,09 %** | 0,6465 | 0,00708 |
| `uso_herramientas` | 20 | 22,45 | 449,0 | 8,13 % | 0,4359 | 0,01942 |
| `creatividad` | 20 | 15,25 | 305,0 | 5,52 % | 0,2190 | 0,01436 |
| `matematicas` | 20 | 14,20 | 284,0 | 5,14 % | **0,7122** | **0,05015** |
| `conocimiento` | 20 | 12,85 | 257,0 | 4,65 % | 0,4475 | 0,03482 |
| `razonamiento` | 20 | 7,95 | 159,0 | 2,88 % | 0,4546 | 0,05718 |
| **total** | **140** | **39,44** | **5 521,0** | 100 % | **0,5082** | — |

$$\text{cuota de } \texttt{codigo} + \texttt{depuracion} = \frac{2\,240 + 1\,827}{5\,521} = \mathbf{0{,}7366}$$

**P1 cumplida** (criterio ≥ 0,70; medido **0,7366**). **El 73,66 % del gasto vive en 40 de 140
tareas**, y la ratio de nota por token entre la más barata y la más cara es
`0,05015 / 0,00573 =` **8,75×**.

### 2 · Dónde exactamente, dentro de la respuesta (T10)

Reparto proporcional sobre caracteres (método declarado, no es un conteo de tokens):

| categoría | preámbulo | código | repetición | útiles |
| --- | ---: | ---: | ---: | ---: |
| `codigo` | 33,6 | **620,1** | 85,0 | 1 088,3 |
| `depuracion` | 84,3 | **460,2** | 76,6 | 1 618,9 |
| `uso_herramientas` | 22,5 | 91,4 | 8,0 | 327,1 |
| `matematicas` | 1,2 | 8,2 | 4,8 | 269,8 |
| `creatividad` | 9,4 | 0,0 | 1,5 | 294,1 |
| `conocimiento` | 5,4 | 9,8 | 3,0 | 238,8 |
| `razonamiento` | 1,3 | 0,0 | 2,0 | 155,7 |
| **total** | **157,7 (2,9 %)** | **1 189,7 (21,5 %)** | **180,9 (3,3 %)** | **3 992,7 (72,3 %)** |

**El preámbulo y la repetición del enunciado suman 6,2 %: no son el problema.** Lo que se come el
gasto es **el bloque de código (21,5 %) y el texto útil largo (72,3 %)**, y los dos están en las dos
categorías caras. **No hay un «relleno» que quitar: hay demasiado texto que sí sirve.**

### 3 · La nota después de la primera frase (T11) — **el hallazgo de la fase**

Re-puntuando con el juez, **sin generar nada**:

| variante | nota | Δ frente a completa |
| --- | ---: | ---: |
| primera frase | **0,4068** | **−0,1014** |
| dos primeras frases | **0,4670** | **−0,0412** |
| completa (hoy) | **0,5082** | — |

$$\text{nota que vive después de la primera frase} = 0{,}5082 - 0{,}4068 = \mathbf{+0{,}1014}$$

**El resto del texto no es coste puro: aporta el 20 % de la nota.** Esto **contradice la intuición
del ADR 0208** —donde se escribió que un formato corto podía pagar el ítem— y **acota la ronda**:

| corte | Δ puntos de `tokens_por_tarea` | Δ nota admisible para que el neto no reste |
| ---: | ---: | ---: |
| 35 % | +0,397 | **≥ −0,0993** |
| 50 % | +0,666 | ≥ −0,1665 |
| 70 % | +1,215 | ≥ −0,3038 |

**Un corte a una frase cuesta 0,1014 de nota y solo paga si ahorra ≥ 35 %.** Lo que se mide en la
fase 4 es si un formato **estructurado** (no truncado) consigue el corte **sin** pagar esa nota. Si
no, **el formato no se cablea** y se publica con su signo (R164).

**Advertencia sobre el instrumento, y va en el ADR:** truncar a la primera frase **no es** el
formato `solo-resultado`. El modelo regeneraría con otra instrucción y podría decir lo mismo en
menos tokens **sin** perder el paso que decide. T11 mide una **cota inferior del coste**, no el
coste del formato. Se usa como cota y se declara como cota (R60).

### 4 · La cola que el `latencia_p50` esconde (T12) — R163

| categoría | n | p50 | **p95** | ratio p95/meta | etiqueta |
| --- | ---: | ---: | ---: | ---: | --- |
| `codigo` | 20 | 4 270,1 | **13 168,1** | **9,21** | `no_cobrado_por_el_item` |
| `depuracion` | 20 | 5 294,2 | **12 404,0** | **8,67** | `no_cobrado_por_el_item` |
| `uso_herramientas` | 20 | 941,3 | 3 735,9 | 2,61 | `no_cobrado_por_el_item` |
| `matematicas` | 20 | 250,6 | 3 513,0 | 2,46 | `no_cobrado_por_el_item` |
| `creatividad` | 20 | 899,0 | 1 642,5 | 1,15 | `no_cobrado_por_el_item` |
| `conocimiento` | 20 | 801,7 | 1 208,9 | 0,85 | `bajo_la_meta` |
| `razonamiento` | 20 | 470,7 | 1 312,2 | 0,92 | `bajo_la_meta` |

**El ítem `latencia_p50` está saturado en 1,0000 con 940,4 ms de mediana, y la mediana esconde una
cola de 13,2 segundos en `codigo`.** El ítem **mide lo que su nombre dice** y no se cambia (R163
punto 4); lo que cambia es lo que el lector sabe: `examples/latencia-cola-v95.json` publica el p95
por categoría con la etiqueta `no_cobrado_por_el_item`.

**Y hay una consecuencia para las fases 3–5:** 140 generaciones con p95 de 13 s en dos categorías
es una ronda de generación **lenta**; el presupuesto de tiempo no es solo de generaciones.

## Consecuencias

- **El cuello es el formato de las dos categorías caras, no un relleno global.** Quitar preámbulo y
  repetición da **6,2 %**; hace falta **35 %**.
- **La nota del recorte se paga, y se sabe cuánto:** `−0,1014` por truncar a una frase. Cualquier
  formato que corte más del 35 % tiene que **demostrar** que no paga eso.
- **P1 cumplida con 0,7366.** P2, P3 y P4 se contrastan en la fase 4 con generación real.
- **La ronda gana su primera regla demostrada con datos:** R163, la cola que el p50 esconde, con
  cinco de siete categorías por encima de la meta en p95 y dos de ellas **nueve veces** por encima.
