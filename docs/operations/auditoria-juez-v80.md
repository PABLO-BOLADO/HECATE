# Auditoría del juez · qué mide `EmbeddingJudge` y dónde se queda corto

- **Fecha:** 2026-11-07
- **Ticket:** T4
- **Reglas:** R57, R78 · relacionado con [ADR 0104](../../adr/0104-fragile-or-artifact.md)

## 1 · El juez, en una línea

`EmbeddingJudge` compara la respuesta con la referencia **por coseno de embeddings**
(`sentence-transformers/all-MiniLM-L6-v2`, 384 dimensiones). No compara texto, compara **significado
aproximado**.

## 2 · Lo que mide bien

| propiedad | evidencia |
| --- | --- |
| ordena respuestas por cercanía semántica a la referencia | `judge-agreement.md`: κ 0,6805 contra `GradedJudge` |
| no premia la longitud | `judge-length-bias.md`: el sesgo de longitud del `MockEvaluator` (R² 0,9076) desaparece |
| es determinista y barato | 384 dim, CPU, sin API |

## 3 · Lo que **no** mide, y es lo que corta la comparación

| límite | consecuencia medida |
| --- | --- |
| **No distingue «correcto» de «parecido»** | una respuesta que repite el enunciado con sinónimos puntúa alto sin resolver nada |
| **No puntúa multi-paso** | dos respuestas concatenadas se comparan contra dos referencias concatenadas; el coseno **promedia**, no compone |
| **Techo en 1,0 exacto contra sí misma** | la referencia contra sí misma da coseno 1,0 y la respuesta vacía 0,0 (documentado en `embedding_judge.py:113-119`) |
| **Umbral único y arbitrario** | 0,70 para «resuelta», 0,60 para el veredicto; la ronda 79 midió que el efecto del banco ampliado vive en una **ventana de 0,05** (0,600–0,625) |

## 4 · El hallazgo de la ronda 79, aplicado a esta ronda

La ronda 79 demostró que con **este juez** y **este umbral**, el barajado del control negativo empata
con la señal (3 = 3, 1 = 1). R82 dice que eso **no invalida la premisa**: dice que el juez no
distingue lo que el tejido aporta.

**Por eso R78 no usa un umbral.** Los cuatro ejes se miden con métricas que **no dependen del umbral
0,70**:

| eje | métrica | ¿depende del umbral? |
| --- | --- | --- |
| capacidad | tareas resueltas por el tejido y **no** por ninguna célula en 5 muestras | **sí**, pero con el mismo umbral a los dos lados |
| cobertura/coste | tareas resueltas / cómputo total | **no**: el cociente se compara consigo mismo |
| coherencia | tokens utilizados / tokens disponibles | **no**: es aritmética del propio sistema |
| versatilidad | categorías donde tejido ≥50 % y célula <50 % | parcial: 50 % es un umbral sobre el **recuento**, no sobre la nota |

**Dos de cuatro ejes son inmunes al umbral del juez.** Eso es lo que hace que esta ronda pueda
medir algo aunque el juez no haya cambiado: la coherencia y la cobertura/coste **no le preguntan al
juez si una respuesta es buena**, le preguntan al sistema cuánto de lo que tiene ha usado.

## 5 · Lo que se propone y **no** se implementa en esta ronda

Cambiar el juez (por ejemplo, a uno con verificación por pasos) es **la condición de reapertura del
ADR 0104** y merece su propia ronda con su propio banco ciego. Meterlo a la vez que la comunicación
haría imposible atribuir el cambio. Se deja escrito como el cuello identificado del eje de capacidad.
