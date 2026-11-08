# ADR 0139 · La composición por pasos en las cinco categorías

- **Estado**: aceptado (la hipótesis se **falsa** con medición)
- **Fecha**: 2026-11-09
- **Ronda**: 86
- **Reglas**: R112, R108

## Contexto

`v4.3.3` midió cero ganancia de la síntesis en `matematicas`, `razonamiento`, `conocimiento`,
`uso_herramientas` y `creatividad`. La hipótesis de esta ronda: la fragmentación no basta ahí y hace
falta **componer por pasos** — sub-ecuaciones, premisas, hechos atómicos.

Antes de implementar cinco descomponedores se midieron los **seis** métodos de agregación existentes,
por categoría, con el juez corregido.

## La medición

| categoría | n | selección | consenso num. | consenso texto | unión | fusión | síntesis |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `codigo` | 20 | 12 | 13 | 12 | 5 | **14** | **14** |
| `depuracion` | 20 | 5 | 5 | 5 | 4 | **8** | **8** |
| `matematicas` | 20 | **19** | 19 | 19 | 19 | 17 | 19 |
| `razonamiento` | 20 | **8** | 8 | 8 | 7 | 3 | 8 |
| `uso_herramientas` | 20 | **9** | 8 | 9 | 8 | 5 | 9 |
| `conocimiento` | 20 | **4** | 4 | 4 | 4 | 3 | 4 |
| `creatividad` | 20 | **1** | 1 | 1 | 0 | 1 | 1 |

**Categorías donde algún método supera la selección: 2 de 7** — y son las dos que ya ganaban.

## La decisión

**No se implementan cinco descomponedores.** La hipótesis se falsa: el límite no es el método de
composición, es que **el banco no trae los pasos**.

Un descomponedor que invente la estructura a partir de texto libre no compone: **adivina**. Añadir
cinco descomponedores para cinco categorías donde ningún método gana sería construir el andamio que
R1 y R49 prohíben.

## La tabla de cierre, que R108 exige

| categoría | hipótesis de R112 | medición | veredicto |
| --- | --- | --- | --- |
| `matematicas` | componer por sub-ecuaciones mejora | 19 con selección, 19 con síntesis, 17 con fusión | **falsado** |
| `razonamiento` | componer premisas→conclusión mejora | 8 con selección, 8 con todos los demás | **falsado** |
| `conocimiento` | componer hechos atómicos mejora | 4 con selección, 3–4 con los demás | **falsado** |
| `uso_herramientas` | componer llamadas mejora | 9 con selección, 5–9 con los demás | **falsado** |
| `creatividad` | requiere banco nuevo | 1 de 20 en todos | **falsado**, y pasa a R114 |

## Condición de reapertura

Se reabre cuando exista un banco cuyas referencias **declaren los pasos**:

1. ≥3 piezas obligatorias por referencia.
2. Los pasos intermedios etiquetados en el artefacto, no inferidos del texto.
3. Sellado con `sha256` antes de medir (R91).

Ese banco es trabajo de datos, no de código. Mientras no exista, la palanca para esas categorías no
está en la agregación.

## Lo que no se sabe

- Si un banco con pasos etiquetados haría ganar a la composición por pasos. **No medido**: no existe
  el banco.
- Si `creatividad` gana con el banco nuevo (R114). Construido y sellado, **sin medir**.
