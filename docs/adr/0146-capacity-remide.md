# ADR 0146 · Los cuatro ejes se re-miden con el juez corregido, y la comparación es sobre la intersección

- **Estado**: aceptado
- **Fecha**: 2026-11-09
- **Ronda**: 87
- **Reglas**: R118, R11, R75

## Contexto

El juez cambió en la ronda 86: dejó de leer el último número de la respuesta y empezó a leer la
respuesta final con marcadores. Ese cambio **mueve los cuatro ejes**, porque los cuatro puntúan
respuestas con el mismo juez.

Los ejes se midieron con el juez anterior. Comparar un eje medido con el juez viejo contra otro
medido con el nuevo es comparar dos instrumentos, no dos configuraciones.

## Opciones consideradas

| opción | motivo del descarte |
| --- | --- |
| **A** · dejar los ejes como están y anotar «juez anterior» | el 0,4444 del eje capacidad no se puede auditar hoy |
| **B** · re-medir solo el eje que se mueve | no hay forma de saber cuál se mueve sin medirlos |
| **C** · re-medir los cuatro con el mismo juez y el mismo banco | **elegida** |

## La decisión

Se re-ejecuta `scripts/measure-ejes-v82.py` con el juez corregido, con **los parámetros congelados**
del original:

| parámetro | valor | por qué congelado |
| --- | --- | --- |
| `seed` | **82** | el mismo banco, las mismas réplicas |
| `UMBRAL_RESUELTA` | **0.70** | si cambia, cambia qué cuenta como resuelta |
| `CONSULTADAS` | **3** | la coordinación del tejido se midió consultando 3 |

Cambiar cualquiera de los tres convertiría la re-medición en una medición nueva, y no se podría
restar.

El artefacto nuevo es `examples/ejes-ciegos-v87.json` y **no sustituye** a `ejes-ciegos-v82.json`:
conviven, y el documento dice qué juez produjo cada uno. Un artefacto fechado no se reescribe.

### La comparación

- La comparación **entre rondas** es sobre la **intersección** de tareas resueltas por al menos una
  configuración, no sobre el total. Si la ronda nueva resuelve 3 tareas más y se compara el total, la
  diferencia mide el banco, no el juez (ronda 78: el banco crecía).
- La comparación **dentro de la ronda** es A/B sobre las mismas 840 respuestas, intercalado (R3).
- El delta se publica con su `p` y con el desenlace de R75: `efecto real`, `fragil` o `artefacto`.

## Consecuencias

- `docs/operations/capacity-remide-v87.md` lleva la tabla de los cuatro ejes antes y después, con el
  juez declarado en cada columna.
- **La re-medición puede empeorar un eje y se publica igual.** Si `capacidad` baja de 0,4444, el
  juez corregido es más duro y eso es el instrumento mejorando, no el sistema empeorando.
- No se tira el artefacto viejo: la serie histórica es la prueba de que el instrumento cambió.
