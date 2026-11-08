# Diagnóstico del juez · ronda 86

> Medido sobre las 176 respuestas con referencia numérica de los dos bancos ciegos, sin llamar a
> ningún modelo. Artefactos: `examples/juez-final-v86.json`.

## El defecto, confirmado en el código

```python
numeros_respuesta = numeros_de(respuesta)
if numeros_respuesta and numeros_respuesta[-1] == numeros_esperados[0]:
```

`[-1]` es el **último** número del texto. El comentario del código lo justificaba así: «una cadena de
pasos deja el resultado al final». El razonamiento es correcto para una cadena de pasos y **falso**
para todo lo demás.

## Cuánto cuesta, medido

| concepto | valor |
| --- | ---: |
| respuestas con referencia numérica | **176** |
| el último número ya era el correcto | 140 |
| el dato está en el texto pero **no** al final | **22** |
| de esas, el coste real del defecto | **15** |
| respuestas sin ningún número | 14 |

## Los dos defectos que la premisa mezclaba

La premisa decía «el juez lee el último número». Medido, son **dos** cosas distintas y se arreglan
distinto:

### D1 · la rama numérica entra en referencias que no son un número

Con el criterio laxo («la referencia tiene algún número»), la rama numérica se aplicaba a **39
respuestas** cuya referencia es **código**:

| tarea | referencia | último número | qué comparaba |
| --- | --- | ---: | --- |
| `c01` | `for i in range(10):` | 9 | el `10` del `range` contra el `9` del texto |
| `c05` | `let v: Vec<i32> = Vec::new();` | 5 | el **`32` de `i32`** contra el último número |

`c05` es el caso más claro: una respuesta que declaraba `Vec<i32>` y `Vec::new()` **acertaba por
casualidad**, porque el último número de su texto era 32 y el `32` de `i32` también lo es. Ese 1,00
era un falso positivo del instrumento.

### D2 · entre las referencias que sí son un número, se compara el último

15 respuestas traen el número correcto sin estar al final. Y **una trampa**: el arreglo ingenuo
—«aceptar cualquier número de la respuesta»— gana las 15 y además aprueba `m05`, cuya respuesta dice

> «El dividido entre 3 y 5 es **3**»

cuando la referencia es **5**. Un falso positivo fabricado por el arreglo.

## La causa raíz

**La posición no es la conclusión.** Una respuesta afirma su resultado con un verbo (`es`, `da`,
`=`), lo declara con un marcador (`\boxed{}`, `respuesta:`) o simplemente lo escribe al final. Lo
que no hace nunca es garantizar que el último número que menciona sea el que sostiene.

## Qué se hizo

1. `referencia_es_numero()`: la rama numérica **sólo** entra si la referencia es un número con, como
   mucho, dos palabras de etiqueta (`calculator 12` sí, `for i in range 10` no).
2. `respuesta_final()`: detecta la conclusión por **marcador**, luego por **número afirmado**, luego
   descartando los **mencionados** (`línea 42`, fechas) y sólo al final por posición.
3. La contención pasa a aplicarse **sólo** a referencias no numéricas: como prueba de subcadena,
   `12` aparece dentro de `12.5` — medido, daba 1,0 a `12.5 6.25 3.125` frente a una referencia `12`.

## El resultado

| concepto | valor |
| --- | ---: |
| respuestas numéricas | 263 |
| veredicto correcto con el juez nuevo | **242** |
| porcentaje | **92,02 %** |
| umbral R111 | 80 % → **cumple** |
| **recuperadas** de las 18 donde el dato no está al final | **0** |
| regresiones | 3 |

**La detección por número afirmado no recupera ninguna de las 18**, y eso es lo correcto: en `m05`,
`h02` y `k10` el número correcto aparece como **dato de entrada** de una respuesta que afirma otro.
Un detector que las diera por buenas sería un generador de falsos positivos. Lo que arregló el
cambio fue **D1**: la rama numérica dejó de entrar en referencias de código. El balance completo y
los once veredictos que cambian están en `docs/benchmarks/juez-respuesta-final-v86.md`.

Y el efecto sobre la puntuación **no es un regalo**: las resueltas del banco bajan de **98 a 97**.
El juez corregido es **más estricto**, porque retira los aciertos accidentales sobre referencias de
código. Un arreglo que subiera la nota habría que mirarlo con desconfianza.
