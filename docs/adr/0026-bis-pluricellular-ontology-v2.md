# ADR 0026.bis · Segunda medición del organismo: el fallo está en la cascada, no en la ontología

- **Estado:** el ADR 0026 **sigue aceptado como ontología** y **en observación** como afirmación de
  emergencia. La cascada conformal **se desactiva por defecto**.
- **Fecha:** 2026-10-31
- **Fase:** prompt 48, segunda de las dos oportunidades que el ADR 0026 concede
- **Modifica a:** [ADR 0026](0026-pluricellular-ontology.md), sin sustituirlo
- **No revierte todavía a:** [ADR 0025](0025-ncm-final-decision.md). Queda una medición.

## Contexto

El ADR 0026 dejó la ontología en observación con dos condiciones de reapertura:

1. **«Sin emergencia en tres versiones menores»** → se revierte a la ontología del ADR 0025.
2. **«O antes, si el conjunto rinde peor que la mejor célula sola»** → «no sería un fallo de medición,
   sería evidencia contra la hipótesis».

La primera medición (prompt 47) dio **empate**: A 0,4287 · B 0,4337 · C 0,4337, con **1 de 50** tareas
admitiendo más de una célula candidata. No cumplía el criterio de emergencia, y se atribuyó a cuatro
causas del experimento: modelos demasiado similares, router determinista, banco sin depuración ni
herramientas, y una confianza que no separa.

El prompt 48 cambió esas condiciones: **cinco células de 135 M a 3 B** (descargadas y medidas),
**140 tareas** con las cuatro dimensiones cubiertas, y **exploración ε-greedy** con semilla
reproducible.

## Decisión

### 1. El resultado es negativo, y ahora C es peor que A

| Configuración | Nota | p50 | Tokens | Escaladas | Modelos distintos |
| --- | --- | --- | --- | --- | --- |
| **A** una célula | **0,4267** | 2 201 ms | 33,7 | 0/70 | 1 |
| **B** reparto por carencia | **0,4267** | 2 201 ms | 33,7 | 0/70 | 1 |
| **B+cascada** | 0,4145 | 2 514 ms | 37,0 | **11/70** | 2 |
| **C** organismo completo | 0,4157 | 2 514 ms | 36,8 | **11/70** | 3 |

**Se cumple la segunda condición de reapertura**: C < A. No se puede decir que el organismo funcione
mejor que su mejor célula, y en esta medición **funciona peor**.

### 2. La causa es un órgano concreto, y está medida tarea a tarea

```text
escaladas 11: mejoran 1, empeoran 5, iguales 5, delta medio -0,0773
```

Cuando la célula barata no llega al umbral de confianza, la cascada sube a una más cara y **la más cara
contesta peor en cinco de once casos**. Cada escalada cuesta 7,7 puntos de contención de media.

El reparto elige **una sola célula en las 70 tareas** (B = A exactamente), así que **toda la pérdida de C
viene de la cascada**. La exploración no se disparó y los posteriores por dimensión no cambiaron ninguna
decisión.

### 3. Lo que NO ha fallado

Es la distinción que impide leer esto como «la ontología es falsa»:

| Pieza | Origen | Veredicto en esta medición |
| --- | --- | --- |
| Reparto por carencia | prompt 47 (T2) | Empata con A. No mejora, no empeora |
| Posteriores por dimensión | prompt 47 (T3) | No cambió ninguna decisión (sin observaciones suficientes) |
| Exploración ε-greedy | **prompt 48 (T4)** | No se ejerció. **Cero exploraciones en 10 decisiones** |
| Plan por confianza | **prompt 48 (T5)** | Igual: sin datos que lo pongan a prueba |
| Banco de 140 tareas | **prompt 48 (T6, T7)** | Funciona; reveló que depuración tiene cobertura de **una** célula |
| Tejido | prompt 47 (T10) | Funciona; `AceptarPrimera` en depuración es correcto |
| **Cascada conformal** | prompt 47 (T6) | **Perjudica. −0,0773 por escalada** |

**Ninguna pieza añadida en el prompt 48 ha empeorado nada.** La regresión viene de una pieza del prompt
47 que estaba **habilitada por omisión**.

### 4. La quinta causa, que ningún prompt había identificado

Con cinco células heterogéneas el reparto sigue eligiendo **una**, porque `shortfall_matching` elige *la
más barata que cumple* y con un umbral de 0,40 **medir 0,40 y medir 0,80 son lo mismo a efectos de la
decisión**. El 3B, que dobla la calidad en razonamiento, no se elige ni una vez.

**El umbral colapsa la heterogeneidad.** Con las latencias de hoy, una regla de utilidad por coste sí lo
elegiría (27,9 · 10⁻⁵ frente a 20,0 · 10⁻⁵), así que no es que la heterogeneidad no sirva: es que la
regla no la mira.

## Consecuencias

1. **La cascada conformal se desactiva por defecto.** Es la única pieza con daño medido, y dejarla
   encendida es publicar una regresión conocida. Sigue en el árbol, con su documentación y sus tests,
   para quien tenga una señal de confianza mejor.
2. **El ADR 0026 no se revierte todavía.** Queda **una** medición de las dos que concede. Revertirlo
   ahora sería deshacer la ontología por el fallo de un órgano que se puede apagar.
3. **La condición de reapertura 2 queda registrada como cumplida** en esta versión, y la 3.ª medición
   (prompt 49) decide. Si vuelve a salir negativa **sin** la cascada, se revierte al ADR 0025.
4. **El prompt 49 tiene tres palancas concretas, y ninguna es código nuevo:**
   - **una regla de decisión que mire la brecha de calidad**, no sólo si se cumple el umbral (utilidad
     por coste, o umbral más alto que separe 0,40 de 0,80);
   - **una señal de confianza que separe** acertar de fallar, porque sin ella ninguna cascada puede
     funcionar — es la causa raíz del daño medido;
   - **un banco de depuración con más de una célula candidata**, porque hoy esa dimensión tiene
     cobertura de una.
5. **`v3.7.0` no se publica.** El trabajo queda en `[Unreleased]` sin tag de release, y el número de
   versión sigue siendo `3.4.0` con `next_version` = `3.5.0`.

## Alternativas consideradas

| Alternativa | Por qué no |
| --- | --- |
| Declarar la emergencia porque ahora hay cinco células | No hay emergencia que declarar: C < A |
| Revertir el ADR 0026 ya | La condición 2 se cumplió por **un órgano apagable**, no por la hipótesis. El propio ADR distingue «fallo de medición» de «evidencia contra la hipótesis», y esto es lo primero |
| Subir el umbral de `Requisitos::estimar` hasta que el 3B se elija | Sería elegir el resultado midiendo. Se publica el cálculo y no se toca |
| Afinar `alpha` o el `ε` hasta que C gane | Lo mismo: los parámetros son los de la librería y se declaran |
| Quitar la cascada y volver a medir en el mismo prompt | La cascada ya está documentada como no fiable; medir otra vez con el mismo material daría lo mismo |

## Condición de reapertura (actualizada)

Este ADR se revierte a la ontología del ADR 0025 si la **tercera** medición —con la cascada desactivada
y al menos una de las tres palancas de §4.4 aplicada— vuelve a dar `conjunto ≤ mejor célula` en calidad
sin ahorro de coste. Se reabre antes si una pieza nueva vuelve a producir `C < A` con el daño medido
tarea a tarea, que es el criterio que esta vez ha funcionado para localizar el problema en un órgano y
no en la hipótesis.
