# Cierre de la fase 4 · los cuatro ejes con la arquitectura completa

> **Reglas:** R78, R79, R80, R81, R86, R87 · [ADR 0115](../adr/0115-capacity-with-full-architecture.md)
> · **Tickets:** T45 a T56 · **Artefactos:** `examples/manifestacion-v81.json`,
> `examples/eje-capacidad-v81.json`

## Las cuatro cifras

| eje | cifra | nivel | cuello |
| --- | --- | --- | --- |
| capacidad | **4** / **12** · `p = 0,0768` | `manifiesta parcial` | agregación |
| cobertura/coste | **10,483** vs 10,898 | `manifiesta parcial` | coste del consenso |
| coherencia | **0,5000** vs 0,1667 | `manifiesta parcial` | reparto |
| versatilidad | **0** de 2 | `no manifiesta` | pool |

## Los cuatro errores que se encontraron antes de publicar

**Esta tabla es el resultado metodológico de la fase, y vale más que las cifras.**

| # | error | cómo se detectó |
| --- | --- | --- |
| 1 | **la medición era un oráculo**: el tejido elegía con la nota del juez sobre la tarea medida, y dio `6 / 0` con nivel `manifiesta` | **por la firma del resultado**: `solo_router = 0` es imposible en un banco real, porque una selección que ve la respuesta nunca puede ser peor |
| 2 | **la prueba binomial miraba la cola equivocada**: `p = 1,0` donde el valor es `0,0768` | **reproduciendo una cifra ya publicada**: con `k = 0`, `n = 22` da `4,77e-07`, el número de la ronda 80 |
| 3 | **`state_sync` no contaba sin pares**, y la capa aparecía en cero | **el test de extremo a extremo**, en su primera ejecución |
| 4 | **el script del pool ocultaba un nicho** al filtrar a dos candidatas | **leyendo el detalle por categoría** |

**Ninguno llegó a publicarse como cifra buena.** Los tres primeros se detectaron por comprobaciones
cruzadas; el cuarto, por no conformarse con el resumen.

## El eje que obligó a publicar tres denominadores

La coherencia da **el mismo número** para los dos sistemas si se lee el ADR al pie de la letra
(`usadas / disponible` = `1/6` en ambos): el eje no separaría nada. Hay tres lecturas y **el signo
cambia con cada una**:

| lectura | tejido | router |
| --- | ---: | ---: |
| consultadas / disponible (la de la ronda 80) | **0,5000** | 0,1667 |
| usadas / disponible (literal del ADR) | 0,1667 | 0,1667 |
| usadas / consultadas (aprovechamiento) | 0,3333 | **1,0000** |

**Se publican las tres.** Elegir una sola sería elegir el denominador después de ver el numerador, que
es la trampa que ya invirtió una conclusión dos veces en este proyecto.

## Lo que la fase **no** hizo

- **No re-midió la tesis del banco de 140.** Ese banco ya dio lo que tenía que dar.
- **No rebajó ningún umbral.** Ni el 0,70 de resuelta ni el 0,05 de significación.
- **No declaró capacidad global nueva.** La fórmula sigue en 74,41 %.
- **No declaró `artefacto`.** R82 y R87 lo prohíben, y hay cuatro cifras accionables.

## El cuello, en una frase

**La coordinación consulta bien y compone mal.** Los cuatro cuellos —agregación, coste del consenso,
reparto y pool— son el mismo problema visto desde cuatro ejes, y por eso el plan de la ronda 82 es uno
solo: **composición por pasos**.
