# AUC de la autoconfianza, por categoría

> **Este documento mide si la confianza sirve para enrutar en nuestro banco.**
> `arXiv:2610.23249` (*Who Pays for Efficient Inference?*, 42 288 predicciones) encuentra que la
> autoconfianza separa aciertos de fallos en comprensión (AUC 0,61–0,71) pero es **azar en
> conocimiento y razonamiento (0,510)**, porque «los modelos pequeños siguen estando muy confiados
> mientras se equivocan».
>
> Medido con `cargo test -p hecate_node --test four_metrics metrica_6 -- --nocapture`.
> Confianza = `exp(media logprob)` de los tokens generados, devuelta por `llama-server` con
> `logprobs: true` y guardada en `examples/emergence-raw-v2.json`. Acierto = puntuación ≥ 0,7.

---

## El dato que el instrumento anterior no usaba

El volcado tenía **`confianza` en las 840 filas** desde el prompt 49, pero `struct Fila` sólo
deserializaba `respuesta` y `ms`. **El dato estaba y el instrumento no lo miraba** — el mismo patrón
que el gate de comentarios del prompt 51.

---

## AUC por categoría

| Categoría | n | lado menor | resueltas | confianza media si resuelve | **AUC** | Veredicto |
| --- | --- | --- | --- | --- | --- | --- |
| matemáticas | 120 | 35 | 85 | 0,889 | **0,912** | SIRVE |
| conocimiento | 120 | 40 | 40 | 0,876 | **0,787** | SIRVE |
| razonamiento | 120 | 42 | 42 | 0,859 | **0,782** | SIRVE |
| código | 120 | 43 | 43 | 0,781 | **0,646** | SIRVE |
| depuración | 120 | 12 | 12 | 0,602 | **0,436** | NO SIRVE |
| creatividad | 120 | **1** | 1 | 0,721 | 0,849 | **no fiable** |
| uso de herramientas | 120 | **2** | 2 | 0,713 | 0,487 | **no fiable** |
| **agregado** | **840** | — | — | — | **0,812** | — |

La columna **lado menor** es `min(aciertos, fallos)`. Un AUC con 1 positivo y 119 negativos no mide
capacidad discriminante: mide dónde cayó ese único punto. Por eso `creatividad` (1 acierto) y
`uso_herramientas` (2) **no son comparables** con matemáticas (85 aciertos), y el veredicto las marca
como no fiables en lugar de sumarlas.

---

## El confound que el AUC agregado esconde, y la medición que lo resuelve

El AUC de la tabla se calcula sobre pares `(tarea, célula)` **mezclados**. Eso mide, en buena parte,
**dificultad de la tarea**: una tarea fácil hace que la célula esté confiada y acierte; una difícil,
que esté insegura y falle. Un AUC alto puede salir **sin que la confianza sepa distinguir dos células
de la misma tarea**, que es justo lo que necesita un router.

Por eso se mide también el **AUC intra-tarea**: dentro de cada tarea se comparan sus seis células
entre sí, y se promedia sobre las tareas donde hay aciertos y fallos.

| Categoría | tareas comparables | AUC intra-tarea |
| --- | --- | --- |
| matemáticas | 18 | **0,936** |
| razonamiento | 16 | **0,779** |
| conocimiento | 18 | **0,778** |
| código | 16 | **0,669** |
| depuración | 5 | 0,144 |
| creatividad | 1 | (1,000, no fiable) |
| uso de herramientas | 1 | (1,000, no fiable) |
| **media** | **75** | **0,757** |

## Conclusión obligatoria

**El AUC intra-tarea es 0,757: la confianza SÍ distingue células dentro de una misma tarea.**

Esto **contradice** el 0,510 que `arXiv:2610.23249` mide para razonamiento, y hay que decirlo así en
lugar de citar el paper como si nos diera la razón. Nuestra cifra es 0,779 en razonamiento con 16
tareas comparables.

Las explicaciones posibles, y no se puede elegir entre ellas con este instrumento:

1. **El banco es pequeño y homogéneo.** 20 tareas por categoría, todas cortas y con referencia
   canónica. El paper usa MMLU-ProX-Lite, multilingüe y mucho más amplio.
2. **El juez es contención de palabras clave.** Una respuesta más larga y más fluida contiene más
   palabras clave → sube la puntuación *y* sube la confianza. Parte del AUC podría estar midiendo
   «respuestas largas», no «respuestas correctas». **No se puede descartar con este juez.**
3. La confianza de un modelo de 0,5–3 B cuantizado a Q4_K_M puede comportarse distinto de la de los
   modelos del paper.

**La consecuencia práctica:** la confianza **es una señal con poder de ordenación** (0,757
intra-tarea), pero **su valor real está acotado por el juez**. Antes de desplegar un router por
confianza hay que sustituir el juez de palabras clave por uno que no premie la verborrea. Eso es
trabajo de v3.7.0, no de este ciclo.

## Estado de los umbrales del ticket

| Umbral | Resultado |
| --- | --- |
| ≥ 0,60 en al menos una categoría | **CUMPLE** (5 categorías, 4 de ellas fiables) |
| ≤ 0,55 significa «la palanca se cae» | **NO** en las categorías fiables; sí en depuración (0,436) |

**La palanca existe en cuatro categorías de siete.** El ticket 5 queda habilitado a medir; ver
`confidence-router.md` para lo que la medición de la política decidió.
