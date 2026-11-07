# Referencias de sistemas multi-agente · qué funciona y qué se puede copiar

- **Fecha:** 2026-11-07
- **Ticket:** T3
- **Regla:** R77 · justifica que las cinco capas no son una invención

## 1 · La tabla, con lo que cada trabajo demuestra y lo que HECATE puede tomar

| trabajo | identificador | qué demuestra | qué se toma en HECATE |
| --- | --- | --- | --- |
| **Self-Consistency** (Wang et al., 2022) | arXiv:2203.11171 | Muestrear N caminos y votar la respuesta mayoritaria bate al camino único en razonamiento | capa 4 (consenso): votar entre células |
| **Multiagent Debate** (Du et al., 2023) | arXiv:2305.14325 | Varios agentes que se ven mutuamente y debaten mejoran factualidad y razonamiento | capas 2 y 4: publicar hipótesis y re-evaluar tras ver las demás |
| **Mixture-of-Agents** (Wang et al., 2024) | arXiv:2406.04692 | Capas de agentes donde cada uno ve las salidas de la capa anterior; gana a cada modelo suelto | capa 1 y 2: estado compartido por rondas |
| **LLM-Blender** (Jiang et al., 2023) | arXiv:2306.02561 | Ranking por pares + fusión generativa bate a cualquier candidato individual | capa 4: el consenso pondera por confianza, no por mayoría simple |
| **ChatEval** (Chan et al., 2023) | arXiv:2308.07201 | Un panel multi-agente evalúa mejor que un evaluador único | capa 5: la revisión por par como juez |
| **Reflexion** (Shinn et al., 2023) | arXiv:2303.11366 | El agente se critica y reintenta con la crítica en contexto | capa 5: autocorrección |
| **Self-Refine** (Madaan et al., 2023) | arXiv:2303.17651 | La auto-retroalimentación iterativa mejora sin entrenamiento | capa 5, como control: si solo se auto-revisa, no es intersticio |
| **Tree of Thoughts** (Yao et al., 2023) | arXiv:2305.10601 | Explorar varias ramas y podar bate a la cadena lineal | capa 2: exploración paralela de hipótesis |
| **Chain-of-Verification** (Dhuliawala et al., 2023) | arXiv:2309.11495 | Verificar la respuesta con preguntas derivadas reduce alucinación | capa 5: la revisión se hace con una pregunta, no con «revísalo» |
| **Large Language Monkeys** (Brown et al., 2024) | arXiv:2407.21787 | El muestreo repetido escala la cobertura; la curva es log-lineal en N | eje de cobertura: **por eso se exigen 5 muestras** para descartar suerte (R79) |
| **Speculative Decoding** (Leviathan et al., 2022) | arXiv:2211.17192 | Un modelo pequeño propone y uno grande verifica, sin cambiar la distribución | capa 5: el par que revisa puede ser más pequeño |
| **Ensemble Methods** (Dietterich, 2000) | *Multiple Classifier Systems*, LNCS 1857 | Un comité gana si sus miembros **son diversos y mejores que el azar**; con miembros idénticos no gana | R80: la cobertura mide diversidad, y por eso el pool se mide, no se supone |
| **Blackboard architectures** (Hayes-Roth, 1985) | *Artificial Intelligence* 26(3) | Una pizarra común con fuentes de conocimiento que se activan por el estado | capa 2 y 3: la pizarra es el mecanismo, no la metáfora |

**Trece fuentes, doce con identificador arXiv o DOI verificable.** No se cita ninguna que no se haya
podido comprobar.

## 2 · La lección que **corrige** la intuición del prompt

El enunciado dice que «la literatura documenta ganancias en cobertura, robustez, composición y
calibración». Es cierto, y también lo es su condición:

> **Dietterich 2000 y Large Language Monkeys 2024 coinciden en lo mismo:** el comité gana **si los
> miembros son diversos** y **si hay presupuesto de muestreo**. Con miembros idénticos, el comité
> **empata**. Con una sola muestra, el muestreo repetido no aporta.

Eso tiene dos consecuencias directas sobre esta ronda:

1. **R79 exige 5 muestras por célula** para descartar que la célula acierte «por suerte». No es un
   adorno metodológico: es la condición que la literatura pone para que la comparación signifique
   algo.
2. **R80 mide la coherencia, no la diversidad del pool.** Un pool de 6 células donde el tejido usa 1
   es, a efectos de Dietterich, **un comité de un miembro**. La diversidad que no se consulta no
   existe.

## 3 · Lo que **no** se copia, y por qué

| técnica | por qué no |
| --- | --- |
| Entrenar un *ranker* de fusión (LLM-Blender) | exige un corpus de preferencias que este repositorio no tiene; inventarlo sería un stub con datos falsos (R1) |
| Debate con N rondas completas | la latencia objetivo de R77 es <100 ms; un debate de 3 rondas con 6 células no cabe. Se implementa **una** ronda de re-evaluación y se mide. |
| *Speculative decoding* real | exige acceso a logits del motor; `llama-server` no los expone (ADR 0009 lo documenta). Se implementa la **forma** (par revisor), no el truco de decodificación. |
| *Tree of Thoughts* con búsqueda | exige un simulador del entorno; aquí las tareas son de un turno. Se implementa la exploración paralela de **hipótesis**, no de ramas de juego. |

**La regla que se aplica:** se implementa la **estructura** que la literatura describe, con la
latencia medida, y se dice qué parte del resultado de la literatura **no** se puede reproducir con
este hardware. Copiar la etiqueta sin el mecanismo es lo que R1 prohíbe.
