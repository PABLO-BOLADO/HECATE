# Formato de tarea compuesta — qué hace que una tarea exija un tejido

> Ronda 76, tickets **T24** y **T33**. Regla **R57** del
> [ADR 0079](../adr/0079-composite-bank.md).

## 1 · Los campos, y por qué cada uno existe

| campo | tipo | para qué |
| --- | --- | --- |
| `id` | `"X-002"` | identificador estable; sobrevive a que se reordene el banco |
| `requires` | `["codigo", "conocimiento"]` | las **capacidades** que la tarea necesita, en orden de paso |
| `requires_roles` | `["Specialist(codigo)", "Specialist(conocimiento)"]` | los **roles** que hay que activar, derivados de `requires` con el perfil v4 |
| `pasos` | lista | cada paso con `dimension`, `tarea_de_origen`, `enunciado` y `referencia` |
| `solucion_esperada` | texto | la concatenación de las referencias de cada paso, en orden |
| `célula_sola_puede` | `bool` **medido** | `true` si **alguna** célula individual la resuelve con `score ≥ 0,70` |

**Por qué `célula_sola_puede` es un campo medido y no una declaración:** es la diferencia entre un
banco que mide composición y un banco que mide dificultad. Si una célula sola resuelve la tarea, la
tarea **no es compuesta** y se descarta. En esta ronda se descartaron **16 de 56**.

## 2 · Los criterios de composición, en orden

1. **≥ 2 capacidades distintas.** Una tarea de una sola dimensión es una tarea del banco de 140 con
   otro nombre.
2. **Ninguna célula individual la resuelve con ≥ 0,70.** Se comprueba ejecutando, no estimando.
3. **Los pasos son dependientes en el orden.** El paso 2 usa la salida del paso 1; si se pueden
   resolver en cualquier orden, es una lista y no una composición.
4. **La solución es verificable por el mismo juez.** `EmbeddingJudge` contra la concatenación de las
   referencias. Si el juez no puede puntuarla consistentemente, la tarea no vale.

## 3 · El criterio de «resuelta», y por qué hay dos umbrales

| umbral | nombre | para qué se usa |
| ---: | --- | --- |
| **0,60** | `umbral_veredicto` | cuenta para el **test de signos** de R59, y es el que el ADR 0079 fija |
| **0,70** | `umbral_resuelta` | «cobertura», el mismo del banco de 140 |

**Los dos se publican juntos y eso es deliberado.** Con 0,60 el tejido resuelve 6 de 40; con 0,70,
**0 de 40**. Elegir el que conviene después de ver el resultado sería exactamente el defecto que la
R11 prohíbe, así que la tabla de
[`collective-intelligence-v76.md`](../benchmarks/collective-intelligence-v76.md) §3 lleva las dos
filas.

## 4 · Cómo se construyó el banco de esta ronda

El banco no se inventó: se **emparejó** sobre el banco real de 140 tareas (`judge-tasks.json`), que
tiene 20 tareas por categoría con su referencia.

```text
para cada categoría A en {matematicas, razonamiento, codigo, ...}
    para cada categoría B distinta de A
        emparejar tarea i de A con tarea i de B
        requires       = [A, B]
        requires_roles = [rol_de(ganadora_de(A)), rol_de(ganadora_de(B))]
        solución       = referencia(A_i) + referencia(B_i)
```

**56 candidatas, 40 reales.** Las 16 descartadas lo fueron porque alguna célula individual las
resolvía con ≥ 0,70, casi siempre porque las dos referencias eran cortas y el juez las puntuaba por
parecido superficial.

## 5 · Lo que este formato **no** resuelve

1. **No controla la longitud de la respuesta.** El tejido concatena dos respuestas, así que su texto
   es más largo que el de una célula sola. El juez de embeddings es sensible al contenido semántico y
   no a la longitud per se, pero **no hay control de longitud** en esta ronda. Se declara.
2. **No garantiza que la tarea sea imposible.** Garantiza que **en este pool** ninguna de las seis
   células la resuelve. Con un modelo más capaz, varias dejarían de ser compuestas.
3. **No mide composición real de la salida.** El tejido genera dos respuestas y las concatena; un
   tejido que **usara** la salida del paso 1 como entrada del paso 2 sería otra cosa, y no es lo que
   este banco mide.
