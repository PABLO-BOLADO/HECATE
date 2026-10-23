# ADR 0003 · Reparto de capas por tiempo (Halda) en lugar de por capacidad

- **Estado:** aceptado
- **Fecha:** 2026-10-23
- **Fase:** 1 del roadmap (`v0.9.0`)
- **Reemplaza a:** nada. Convive con `assign_layers`, que sigue siendo el reparto por
  capacidad para clústeres homogéneos.

## Contexto

`assign_layers` reparte las capas en proporción a una puntuación de capacidad que pondera
VRAM, NPU y RAM. Funciona cuando los nodos se parecen. En un enjambre real no se parecen: la
tabla de portabilidad del proyecto incluye una torre con dos RTX 3080 y un ThinkPad sin
acelerador, y el modelo de coste dice que el segundo tarda **veinte veces más por capa**.

El TPOT de un pipeline no es la media de sus etapas ni su suma: es **la etapa más lenta**, más
los cortes. Repartir por capacidad da al nodo lento una fracción grande, y esa fracción pasa a
gobernar la latencia de todo el sistema. El reparto era correcto para el criterio equivocado.

## Decisión

Se añade un segundo planificador, `assign_layers_halda`, que reparte **por tiempo**:

$$L_i = T \cdot \frac{1/c_i}{\sum_j 1/c_j}$$

donde `c_i` es el coste de una capa en el nodo `i` y `T` el número de capas. Con ese reparto,
todas las etapas tardan exactamente `T / Σ(1/c_j)`.

No es una heurística: es el óptimo de `min max_i (L_i · c_i)` sujeto a `Σ L_i = T`. Igualar las
etapas es la única forma de que ninguna pueda bajar sin que otra suba.

De ahí sale la propiedad que el módulo garantiza y los tests fijan:

> **El TPOT de Halda nunca es peor que el de un reparto uniforme**, para cualquier conjunto de
> nodos.

El reparto uniforme da `(T/N) · c_max`; como `Σ(1/c_j) ≥ N/c_max`, se cumple
`N/Σ(1/c_j) ≤ c_max`. Se comprueba con `proptest` sobre conjuntos aleatorios de hasta cinco
nodos, no con tres ejemplos elegidos a mano.

### Qué NO se decide aquí

- **No se sustituye `assign_layers`.** El reparto por capacidad sigue siendo el bueno cuando lo
  que se optimiza es el ajuste a memoria (variantes del *model zoo*) y no la latencia. Los dos
  planificadores coexisten y el llamador elige.
- **No se cambia el modelo de coste.** `ms_per_layer` sigue siendo
  [`MS_PER_LAYER`](../../crates/core/mesh-scheduler/src/partition.rs) escalado por
  `node_throughput`, que es un modelo de juguete sobre el perfil declarado. Halda decide
  **mejor con la misma información imperfecta**; no la vuelve exacta. Cuando haya *tokens* por
  segundo medidos por nodo, el único sitio que hay que cambiar es esa función.
- **No se parte ninguna capa.** El grano fino —atención y FFN por separado— es
  `plan_fine_grained`, y su problema es distinto: allí lo que se reparte son sub-bloques con
  coste desigual, y la restricción es la estabilidad de Lyapunov.

## Consecuencias

**Buenas.**

- Un nodo sin acelerador deja de arrastrar el pipeline: en el perfil heterogéneo de
  `docs/benchmarks/halda.md` el TPOT predicho pasa de 240,64 ms a 24,64 ms.
- En un clúster homogéneo el plan es **idéntico** al uniforme (ratio 1,00). La política no
  empeora el caso en el que no había nada que mejorar, que es la trampa habitual de los
  planificadores "listos".
- La garantía es demostrable y está probada, no observada en tres ejemplos.

**Malas.**

- El reparto depende por completo de `node_throughput`. Un perfil mal declarado produce un
  plan malo **con más confianza** que antes, porque el planificador se lo cree. La mitigación
  es `hecate-node profile`, y el riesgo queda escrito aquí.
- Con `network_jitter_ms = 0` el planificador ignora la dispersión de red. No hay medición de
  RTT por nodo en el repositorio todavía: el parámetro existe y su valor por defecto es
  honesto (cero), pero un enjambre real sobre red móvil necesitaría medirlo.

## Verificación

- `crates/core/mesh-scheduler/src/halda.rs`: 9 tests, dos de ellos de propiedades
  (`the_plan_is_feasible`, `halda_is_never_slower_than_uniform`).
- `hecate-node halda --topology <json>`: comparación A/B **intercalada** entre los dos
  planificadores, con el TPOT etiquetado como predicción.
- Números en `docs/benchmarks/halda.md`, separando lo medido (reparto y tiempo de
  planificación) de lo predicho (TPOT).
