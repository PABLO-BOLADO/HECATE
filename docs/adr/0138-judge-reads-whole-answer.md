# ADR 0138 · El juez lee la respuesta final, no el último número

- **Estado**: aceptado
- **Fecha**: 2026-11-09
- **Ronda**: 86
- **Reglas**: R111

## Contexto

`correccion.py` comparaba `numeros_de(respuesta)[-1]` con el primer número de la referencia. Medido
sobre 176 respuestas con referencia numérica de los dos bancos ciegos:

| concepto | valor |
| --- | ---: |
| el último número ya era el correcto | 140 |
| el dato está en el texto pero no al final | **22** |
| coste real del defecto | **15** |
| rama numérica aplicada a referencias que son **código** | **39** |

El segundo número es el que no estaba en la premisa: la rama numérica entraba en tareas cuya
referencia era `for i in range(10):` o `let v: Vec<i32> = Vec::new();`. En la segunda, una respuesta
**acertaba por casualidad** porque el último número de su texto era 32 y el `32` de `i32` también.

## Opciones consideradas

| opción | motivo del descarte |
| --- | --- |
| **A** · aceptar cualquier número de la respuesta | gana las 15 y **fabrica un falso positivo**: aprueba `m05` («El dividido entre 3 y 5 es **3**», referencia **5**) |
| **B** · exigir que la referencia sea sólo dígitos | rompe `uso_herramientas`: `calculator 12` deja de ser numérica y 9 tareas caen de 1,00 a 0,50 |
| **C** · detectar la conclusión por estructura y contexto | **elegida** |
| **D** · no tocar el juez y aceptar que la síntesis mide orden | deja la síntesis dependiendo de la posición, que es lo que R111 prohíbe |

## Decisión

Tres piezas, en este orden:

1. **`referencia_es_numero()`** — un número y **como mucho dos palabras** de etiqueta. `calculator 12`
   → sí; `for i in range 10` → no.
2. **`respuesta_final()`** — marcador (`\boxed{}`, `respuesta:`, `por tanto`) → número **afirmado**
   (`es`, `da`, `=`) → descartando **mencionados** (`línea 42`, fechas) → último número.
3. **La contención se aplica sólo a referencias no numéricas.** Como prueba de subcadena, `12`
   aparece dentro de `12.5`: medido, daba 1,0 a `12.5 6.25 3.125` frente a una referencia `12`.

Los patrones se aplican sobre `plano_con_signos()` y **no** sobre `normalizar()`: medido, al borrar
la puntuación el `=` desaparece y `4 * 5 = 20` se leía como `es 4`, lo que **empeoró 5 tareas de
matemáticas** que antes acertaban.

## Consecuencias

| métrica | valor |
| --- | ---: |
| veredicto correcto sobre respuestas numéricas | **242 de 263 = 92,02 %** |
| umbral | 80 % → **cumple** |
| **recuperadas** de las 18 con el dato fuera de posición | **0** |
| regresiones | 3, auditadas una a una |
| falsos positivos fabricados | **0** |
| resueltas del banco | 98 → **97** |

**El juez corregido es más estricto.** Retira los aciertos accidentales sobre referencias de código.
Un arreglo que hubiera subido la nota habría que mirarlo con desconfianza.

# Lo que la medición obligó a corregir de este ADR

La primera versión de este documento afirmaba que el detector **recuperaba 8** de las 18 respuestas
con el dato fuera de posición. **Era falso**: el artefacto dice `recuperadas: 0`. Lo que se arregló
fue **D1** —la rama numérica sobre referencias de código—, no D2. Un detector que diera por buenas
las 18 sería un generador de falsos positivos, porque en `m05` el número correcto aparece como
divisor de una respuesta que afirma otro. Se deja escrito el error porque un ADR que sólo cuenta el
acierto no se puede auditar.

## Lo que no se sabe

- **0 de 176** respuestas de los bancos declaran su respuesta con un marcador. La regla 1 existe para
  el caso general y aquí **no se activa nunca**: no está validada por estos datos.
- El 8 % de fallos restante no es del detector: es que el texto no dice cuál es la conclusión.
- La corrección de respuestas abiertas sigue fuera de alcance; esto mide **detección**, no corrección.
