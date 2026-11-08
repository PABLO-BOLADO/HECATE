# El juez detecta la respuesta final · R111

> Medido con `scripts/measure-juez-final-v86.py` sobre las respuestas con referencia numérica de los
> dos bancos ciegos. Artefacto: `examples/juez-final-v86.json`.

## La métrica

Tres cosas a la vez, porque una cobertura sin las otras dos se puede inflar aceptando cualquier
número:

| # | qué mide |
| --- | --- |
| 1 | **recuperación** — de las respuestas donde el dato está pero no al final, cuántas salva el detector |
| 2 | **regresiones** — de las que ya acertaban por posición, cuántas estropea |
| 3 | **falsos positivos** — respuestas que afirman un número distinto y el detector aprueba |

Publicada: `veredicto correcto / total`, umbral **80 %**.

## El resultado, sin redondear a favor

| concepto | valor |
| --- | ---: |
| respuestas con referencia numérica | **263** |
| el último número ya era el correcto | 135 |
| el dato está en el texto pero no al final | **18** |
| **recuperadas por el detector** | **0** |
| regresiones | **3** |
| falsos positivos | **0** |
| veredicto correcto | **242 de 263 = 92,02 %** |
| umbral | 80 % → **cumple** |

## Lo que esto significa, y es incómodo

**La detección por número afirmado no recupera ninguna de las 18.** El 92 % no viene del detector
nuevo: viene de las 135 que ya acertaban y de que el detector **no las estropea** salvo 3.

Las 18 «recuperables» lo son sólo por una definición débil: el número correcto **aparece** en el
texto. Pero en casi todas el texto **afirma otro**:

| caso | texto | referencia | qué afirma el texto |
| --- | --- | ---: | --- |
| `m05` | «El dividido entre 3 y 5 es **3**» | 5 | 3 |
| `h02` | «144 dividido 12 es **112**» | 12 | 112 |
| `k10` | «Fue el 12 de julio de **1969**» | 1969 | una fecha |

En `m05` y `h02` el número correcto está en el texto **como dato de entrada**. Un detector que las
diera por buenas sería un generador de falsos positivos. **Que no las recupere es lo correcto.**

## Entonces qué arregló el cambio

El defecto real **no era el último número**: era que la rama numérica entraba en referencias que
**no son números**. Medido, 39 respuestas con referencias de código:

| tarea | referencia | qué comparaba |
| --- | --- | --- |
| `c01` | `for i in range(10):` | el 10 del `range` contra el 9 del texto |
| `c05` | `let v: Vec<i32> = Vec::new();` | el **32 de `i32`** contra el último número |

En `c05` una respuesta que declaraba correctamente `Vec<i32>` y `Vec::new()` **acertaba por
casualidad** porque su último número era 32. Ese 1,00 era un falso positivo del instrumento.

Con `referencia_es_numero()` y la contención reordenada, esa misma respuesta se puntúa por palabras
clave: **1,00 → 0,60**. Y `c01`, que contenía la referencia literal en un bloque de código, sube de
0,00 a **1,00**.

## El balance completo del cambio de juez

| concepto | valor |
| --- | ---: |
| veredictos que cambian | **11** |
| suben | 7 |
| bajan | 4 |
| resueltas del banco | 98 → **97** |
| falsos positivos fabricados por el arreglo ingenuo | 1 (evitado) |

**El juez corregido es más estricto.** Retira los aciertos accidentales. Un instrumento que subiera
la nota al arreglarlo habría que mirarlo con desconfianza.

## Lo que esta métrica **no** dice

- No dice que acierte a detectar la conclusión en respuestas abiertas: sólo en las numéricas.
- **0 de 176** respuestas de los bancos declaran su respuesta con un marcador (`\boxed{}`,
  `respuesta:`), así que la primera regla del detector **no se activa nunca** en estos datos.
- El 92,02 % **no mide la calidad del detector**: mide cuántos veredictos coinciden con la
  referencia. Un detector que devolviera siempre el último número también daría una cifra alta.
