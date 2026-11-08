# Composición por pasos en las cinco categorías · R112

> Medido con los **seis** métodos de agregación que ya existen, por categoría, con el juez corregido.
> 140 tareas, dos bancos ciegos.

## La hipótesis que había que probar

`v4.3.3` midió cero ganancia en `matematicas`, `razonamiento`, `conocimiento`, `uso_herramientas` y
`creatividad`. La hipótesis de esta ronda era que **la fragmentación no basta** en esas categorías y
hace falta **componer por pasos**: descomponer en sub-ecuaciones, premisas o hechos atómicos.

Antes de implementar cinco descomponedores distintos se mide si **algún** método existente gana ahí.
Un descomponedor nuevo sólo tiene sentido si el banco admite que se le componga.

## Resultado: resueltas por categoría y método

| categoría | n | selección | consenso num. | consenso texto | unión corrob. | fusión conclusión | síntesis por tipo |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `codigo` | 20 | 12 | 13 | 12 | 5 | **14** | **14** |
| `depuracion` | 20 | 5 | 5 | 5 | 4 | **8** | **8** |
| `matematicas` | 20 | **19** | 19 | 19 | 19 | 17 | 19 |
| `razonamiento` | 20 | **8** | 8 | 8 | 7 | 3 | 8 |
| `uso_herramientas` | 20 | **9** | 8 | 9 | 8 | 5 | 9 |
| `conocimiento` | 20 | **4** | 4 | 4 | 4 | 3 | 4 |
| `creatividad` | 20 | **1** | 1 | 1 | 0 | 1 | 1 |

## El veredicto: la hipótesis se falsa

| categoría | mejor método | valor | Δ sobre selección | veredicto |
| --- | --- | ---: | ---: | --- |
| `codigo` | fusión / síntesis | 14 | **+2** | **gana** |
| `depuracion` | fusión / síntesis | 8 | **+3** | **gana** |
| `matematicas` | selección | 19 | 0 | empata |
| `razonamiento` | selección | 8 | 0 | empata |
| `uso_herramientas` | selección | 9 | 0 | empata |
| `conocimiento` | selección | 4 | 0 | empata |
| `creatividad` | selección | 1 | 0 | empata |

**Categorías donde algún método supera la selección: 2 de 7** — y son exactamente las dos que ya
ganaban en `v4.3.3`.

## Por qué, y no es una excusa

Los seis métodos disponibles operan sobre el **texto de las respuestas**. En `codigo` y `depuracion`
la referencia tiene varias piezas (el fallo, la línea, el arreglo) y trocear el texto las alinea. En
`matematicas` la referencia es **un valor**: trocear produce cifras intermedias que no son la
respuesta, y el mejor método es no tocar nada.

Para componer por pasos haría falta que **el banco traiga los pasos**: sub-ecuaciones etiquetadas,
premisas intermedias, hechos atómicos. **No los trae.** Un descomponedor que invente la estructura a
partir del texto libre no compone: adivina.

## Lo que esta medición **no** dice

No dice que la composición por pasos sea imposible. Dice que **en estos bancos** no hay nada que
componer en esas cinco categorías, con los seis métodos medidos. La condición de reapertura es
concreta y está en el ADR 0139: un banco cuyas referencias declaren los pasos, con ≥3 piezas
obligatorias y sellado antes de medir.

## La tabla de decisión de la ronda

| categoría | ¿qué la arregla? | estado |
| --- | --- | --- |
| `codigo` | la síntesis de fragmentos | **funciona** (+2) |
| `depuracion` | la síntesis de fragmentos | **funciona** (+3) |
| `matematicas` | nada — la selección ya da 19/20 | se queda |
| `razonamiento` | banco con premisas etiquetadas | `propuesta_con_ADR` |
| `conocimiento` | banco con hechos atómicos | `propuesta_con_ADR` |
| `uso_herramientas` | banco con llamadas encadenadas | `propuesta_con_ADR` |
| `creatividad` | **banco nuevo** (R114) | construido y sellado |
