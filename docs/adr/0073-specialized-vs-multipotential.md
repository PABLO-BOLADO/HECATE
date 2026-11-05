# ADR 0073 · R54: ¿especializar los nodos o hacerlos multipotenciales? Se mide

- **Estado:** aceptado
- **Fecha:** 2026-11-05
- **Evidencia:** `docs/benchmarks/specialized-vs-multipotential-v75.md`
- **Predicción escrita ANTES de medir**, en este documento, y contrastada después.

## 1 · La pregunta

Es la pregunta de diseño central de un organismo pluricelular y **no se ha medido en seis rondas**:

> ¿Cada nodo debe estar **especializado** en un nicho, o deben ser **multipotenciales** y capaces de
> hacerlo todo?

En biología la respuesta es «depende del tejido». Aquí no vale el «depende»: se mide.

## 2 · Las tres configuraciones

Tres nodos en las tres, con los mismos tres modelos. Cambia **quién hace qué**.

| config | `qwen2.5-3b` | `llama-3.2-3b` | `smollm2-360m` | especialización |
| --- | --- | --- | --- | --- |
| **A** | razonamiento | herramientas | código | **total, por nicho** |
| **B** | todo | todo | todo | **ninguna** |
| **C** | primario (recibe todo) | todo | todo | **mixta** |

## 3 · Las seis métricas

| métrica | de dónde |
| --- | --- |
| `score` | nota media del `EmbeddingJudge` corregido (ADR 0072) |
| `cobertura` | tareas del banco con al menos una célula que las resuelve |
| `redundancia` | células que resuelven cada tarea (media de las 140) |
| `latencia_p50` | `model-quality.json`, no el perfil |
| `tokens` | `cascada-frontera.json` |
| `fiabilidad` | `R(3)` con la config ganadora, y supervivencia al fallo |

## 4 · La predicción, escrita aquí y ahora

Antes de medir, se declara qué se espera. Si el resultado la contradice, se publica la
contradicción — una predicción sin contraste es un adorno.

| dimensión | predicción | por qué |
| --- | --- | --- |
| `score` | **gana A** | un modelo pequeño escribiendo código pierde contra uno especializado |
| `fiabilidad` | **gana B** | si todos saben todo, la caída de uno no deja un nicho vacío |
| `redundancia` | **gana B** | por definición: tres células hacen las 140 tareas |
| `tokens` | **gana A** | el nicho manda la tarea al modelo más pequeño que la resuelve |
| `latencia` | **gana A** | ídem: `smollm2-360m` es más rápido que `qwen2.5-3b` |
| balance | **gana C** | el primario concentra la calidad y los otros dan la red |

**La predicción que este ADR se juega:** *si B gana en todo, la especialización no aporta y el
tejido debe ser multipotencial.* Es la falsación que hay que poder encontrar.

## 5 · Cómo se cierra el ticket

`docs/benchmarks/specialized-vs-multipotential-v75.md` con la tabla
`config | score | cobertura | redundancia | latencia | tokens | fiabilidad` y una sección
**veredicto** que declara el ganador **por dimensión**, no un ganador absoluto si no lo hay.

`python scripts/check-rules.py --solo-especializacion` (paso 39) falla si el informe no declara el
ganador de cada una de las seis dimensiones.

## 6 · Lo que este ADR **no** hace

- **No** asume que especializar sea mejor: por eso A y B están las dos.
- **No** promete un ganador único. Si A gana en calidad y B en fiabilidad, **el tejido tiene que ser
  híbrido**, y esa es una conclusión, no un empate.
