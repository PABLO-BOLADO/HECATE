# La síntesis con el juez corregido · ronda 86

> `v4.3.3` midió la síntesis con un juez que leía el último número. R14 exige **no re-medir lo
> mismo**: esto es un sistema distinto. Artefactos: `examples/fragmentos-v86.json`.

## Por qué hay que volver a medir

La ronda 85 encontró que la síntesis funcionaba **porque el fragmento más corroborado se coloca al
final**. Es decir: la palanca podía ser el **orden** y no la **composición**. Si eso fuera cierto, la
síntesis estaba midiendo la alineación entre el orden y la posición donde el juez mira, no la
calidad de lo compuesto.

Con el juez corregido (R111) la pregunta cambia de forma: **¿aguanta la síntesis cuando el juez lee
la conclusión y no la posición?**

## Los cuatro controles, igual que en la ronda 85

| variante | resueltas | gana | pierde | cobertura |
| --- | ---: | ---: | ---: | ---: |
| **`sintesis_por_tipo`** | **63** | 6 | 1 | **4,8243** |
| ablación (selección pura) | 58 | 0 | 0 | 4,4414 |
| restricción (fusión sin enrutar) | 51 | 8 | 15 | 3,9054 |
| permutación (tipo rotado) | 54 | 0 | 4 | 4,1351 |

Efecto sobre la ablación: **+5**. Los tres controles siguen discriminando: la restricción queda 7 por
debajo y la permutación 4 por debajo.

## Qué cambió respecto a la ronda 85

| concepto | v4.3.3 (juez viejo) | v4.8.6 (juez corregido) | Δ |
| --- | ---: | ---: | ---: |
| `sintesis_por_tipo` | 64 | **63** | −1 |
| ablación | 58 | 58 | 0 |
| efecto | **+6** | **+5** | −1 |
| ciego-1 | +3 | +2 | −1 |
| ciego-2 | +3 | +3 | 0 |
| `codigo` | 12 → 15 | 12 → 14 | −1 |
| `depuracion` | 5 → 8 | 5 → 8 | 0 |

**El efecto pierde un acierto y sigue siendo real.** Ese acierto era `c05/qwen2.5-0.5b`, cuya
puntuación de 1,00 venía de que el último número de su texto (32) coincidía con el `32` de `i32` en
la referencia. Con el juez corregido se puntúa por palabras clave y baja a 0,60.

## La respuesta a la pregunta de la ronda

**La composición aguanta, y el orden sigue importando.** Las dos cosas son ciertas:

- Si la palanca fuera sólo el orden, corregir el juez habría hecho **desaparecer** el efecto. Pasó de
  +6 a +5: se fue **un** acierto de seis.
- La ganancia sigue concentrada en las dos categorías donde la referencia tiene varias piezas, que es
  lo que una explicación puramente posicional no predice: si sólo importara el orden, `matematicas`
  debería ganar también, y da **cero**.

## Estabilidad por banco

| banco | n | ablación | síntesis | Δ |
| --- | ---: | ---: | ---: | ---: |
| `ciego-1-v82.json` | 80 | 41 | 43 | **+2** |
| `ciego-2-v82.json` | 60 | 17 | 20 | **+3** |

El efecto no vive en un banco. R107 sigue cumpliéndose.

## Lo que no cambia

La coherencia sigue en **0,3262**, por debajo del 0,3333 de la selección. La síntesis no converge: no
hay mayoría que encontrar. Se publica igual que en la ronda 85, sin contar como supervivientes los
fragmentos de apoyo 1.
