# ADR 0096 · Un especialista entra con criterio, no con entusiasmo

- **Estado:** aceptado, **vinculante**
- **Fecha:** 2026-11-06
- **Cumple:** R71

## 1 · El hecho que obliga

La matriz de la ronda 77 midió las cuatro configuraciones del tejido:

| configuración | score | tareas resueltas | redundancia |
| --- | ---: | ---: | ---: |
| **A** · solo especialistas | **0,0000** | **0** | — |
| **B** · solo multipotenciales | 0,4190 | — | — |
| **C** · híbrido | **0,4590** | **7** | — |
| **D** · solo reserva | **0,0000** | **0** | **0,0000** |

**La configuración A vale cero, y la causa está medida:** el pool tiene **un solo especialista**
(`qwen2.5-3b`, nichos: matemáticas y razonamiento). Un tejido hecho solo de especialistas con un
especialista no es un tejido: es un nodo.

Al mismo tiempo, el ADR 0067 ya había falsado que añadir nodos dé inteligencia (`I(3) − I(2) =
0,0034`). Es decir: **añadir células no basta y añadir especialistas sin más tampoco.** Hacía falta
un criterio.

## 2 · La decisión

**Una célula nueva —especialista o no— entra en el pool si y solo si cumple las tres condiciones,
medidas en A/B intercalado (R3):**

| | condición | umbral | por qué ese umbral |
| --- | --- | --- | --- |
| **A** | sube el `score` del tejido | **≥ +0,02** | por debajo de 0,02 el efecto cabe en la variación entre tandas |
| **B** | baja el `p` de la binomial | **estrictamente** | una capacidad que no mueve la significación no es una capacidad |
| **C** | no encarece en tokens | **≤ +15 %** | pagar más del 15 % por menos de 0,02 de score es cambiar dinero por ruido |

**Las tres, no dos.** Una célula que sube el score y dispara los tokens es una regresión disfrazada.
Una que baja el `p` sin subir el score está moviendo la varianza, no la media.

**Si no hay ninguna candidata que cumpla las tres, no se añade ninguna** y se publica el análisis del
pool con los números que lo justifican. **No añadir es un resultado válido**; añadir para tener algo
que contar, no.

## 3 · Lo que cuenta como «especialista»

Del perfil de experto (`examples/expert-profiles-v4.json`) y no de la intuición: una célula es
especialista en una categoría si gana en ella con **Holm corregido** y un margen **Δ ≥ 0,10** sobre
la segunda. Hoy eso da **3 categorías con nicho** y **4 sin nicho**, y un solo especialista.

**Esto es también una respuesta a la pregunta de la ronda 77:** el techo de la configuración C
(0,4590) no es el techo de la arquitectura, es el techo de **un pool con un especialista**. Y la
forma de saberlo es añadir el segundo y volver a medir, no argumentar que con más sería mejor.

## 4 · Lo que este ADR prohíbe

- **Prohibido añadir una célula porque el pool «está desequilibrado».** Se añade si cumple A, B y C.
- **Prohibido contar como especialista una célula que gana por margen < 0,10.** Eso es ruido con
  nombre.
- **Prohibido medir el antes y el después en sesiones distintas** (R3). Las dos variantes en la misma
  sesión o no hay medición.
- **Prohibido retirar células del pool para que la matriz salga mejor.** El pool no se poda para
  lucir.

## Verificación

`python scripts/check-rules.py --solo-especialistas`, paso 58 de `verify.sh`: exige que todo
especialista añadido tenga las tres condiciones medidas en el informe, que el A/B sea intercalado, y
que si no se añadió ninguno el análisis del pool esté publicado con sus cifras.
