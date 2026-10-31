# Redundancia: qué cuesta quitar una célula

> Métrica 2 del [ADR 0027](../adr/0027-category-error-and-restoration.md). Instrumento:
> `crates/core/hecate-node/tests/four_metrics.rs` (`metrica_2_redundancia`). Datos:
> `examples/emergence-raw-v2.json`, 140 tareas × 6 células. Política del reparto: utilidad.

## El resultado

Con las seis células el organismo hace **nota 0,5178** y resuelve **54 de 140** tareas (≥ 0,7).

| célula quitada | nota | Δ nota | resuelve | conserva |
| --- | --- | --- | --- | --- |
| `qwen2.5-0.5b` | 0,5204 | **+0,51 %** | 54 | 98,1 % |
| `qwen2.5-coder-0.5b` | 0,5178 | **+0,00 %** | 54 | 100,0 % |
| `smollm2-360m` | 0,5221 | **+0,82 %** | 53 | 98,1 % |
| `qwen2.5-3b` | 0,4159 | **−19,68 %** | 38 | 57,4 % |
| `smollm2-135m` | 0,5178 | **+0,00 %** | 54 | 100,0 % |
| `llama-3.2-3b` | 0,4159 | **−19,68 %** | 38 | 57,4 % |

| criterio del ticket | resultado |
| --- | --- |
| ≥4 de 6 células se pueden quitar con ≤5 % de caída de nota | **CUMPLE** (4 de 6) |
| todas conservan ≥90 % de las tareas resueltas | **NO CUMPLE** (4 de 6) |

## Cómo se lee esto

### Las cuatro células pequeñas son redundantes de verdad

Quitar `qwen2.5-0.5b`, `qwen2.5-coder-0.5b`, `smollm2-360m` o `smollm2-135m` **no cuesta nada**: la
nota sube entre +0,00 % y +0,82 % y se conservan entre el 98,1 % y el 100 % de las tareas. Es el mejor
resultado posible de una métrica de redundancia, y tiene una explicación que no es halagüeña: el
reparto **casi nunca las elige**. Su redundancia no viene de que el tejido las use como relevo, sino de
que el tejido tiene otras células que hacen su trabajo.

### Las dos células de 3 B son redundantes **entre sí**, y eso sí es tejido

Quitar `qwen2.5-3b` cuesta exactamente lo mismo que quitar `llama-3.2-3b`: **−19,68 %** y 38 tareas
resueltas en los dos casos, cifra idéntica hasta el segundo decimal.

Eso no es casualidad, y es el hallazgo interesante: al quitar una, la otra queda como única célula
fuerte y el reparto la usa; el resultado es el mismo porque **cubren el mismo hueco**. Es redundancia
mutua —un relevo real— y es la única redundancia de este tejido que funciona como el ADR 0026 describe.

Corolario: **ninguna célula es irreemplazable**. La peor pérdida posible es caer al nivel de la otra
célula fuerte, no perder la capacidad de responder.

### El 57,4 % es el precio de que dos tercios del banco necesiten 3 B

De las 54 tareas que el organismo resuelve, se pierden 23 si falta un 3 B. Son las tareas que **sólo**
un modelo de 3 B resuelve — de las 62 que no resuelve nadie, ninguna; de las 78 que resuelve el tejido,
las que dependen de la capacidad bruta.

Eso no es un fallo de redundancia del tejido: es que el tejido **no tiene un segundo repuesto** de
capacidad. Con un solo par de células fuertes, la redundancia de capacidad es de grado 2. Añadir una
tercera célula fuerte la subiría a grado 3 y esta fila mejoraría sin tocar el código.

## Lo que esto demuestra y lo que no

**Demuestra** que el organismo tolera la pérdida de cualquiera de sus células sin quedarse sin
respuesta, y que cuatro de seis se pierden **gratis**.

**No demuestra** que la redundancia sea barata: cuesta 23 tareas si la que cae es una de las fuertes.
La redundancia de capacidad es de grado 2 y ése es el número que hay que subir.

## Nota sobre el nombre

`docs/redundancy.md` (sin `benchmarks/`) mide **otra cosa**: el reparto de capas de un modelo partido
entre nodos, con la puntuación de capacidad de cada nodo. Este documento mide la tolerancia del
organismo a la pérdida de una célula **en el banco de calidad**. Son propiedades distintas con el mismo
nombre, y conviene no confundirlas al citarlas.

## Reproducir

```bash
cargo test -p hecate_node --test four_metrics metrica_2 -- --nocapture
```
