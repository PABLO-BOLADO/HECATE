# Cobertura: lo que el conjunto resuelve y ninguna célula resuelve sola

> **Nota de coherencia (v3.9.0)**
> Este documento cita cifras medidas con el juez anterior (ADR 0033), que premiaba la
> longitud: un loro que repite el enunciado ganaba a la respuesta correcta en 140 de 140
> tareas. El ADR 0035 revisa el diagnóstico. **La cifra se conserva como se publicó** —no se
> borra— pero está superada en:
>
> - la **cobertura de +17 tareas** (12,1 %). Con el juez nuevo son **+3 tareas (2,1 %)**; ver `docs/benchmarks/emergence-four-metrics-v4.md`.
>
> `docs/benchmarks/coverage.md`


> Métrica 1 del [ADR 0027](../adr/0027-category-error-and-restoration.md). Instrumento:
> `crates/core/hecate-node/tests/four_metrics.rs` (`metrica_1_cobertura_del_conjunto`). Datos:
> `examples/emergence-raw-v2.json`, 840 respuestas reales, 140 tareas × 6 células. Juez: contención de
> palabras clave. Umbral de «resuelta»: **≥ 0,7**.

## El resultado

| célula | tareas resueltas | % del banco |
| --- | --- | --- |
| `llama-3.2-3b` | **61** | 43,6 % |
| `qwen2.5-3b` | 53 | 37,9 % |
| `qwen2.5-0.5b` | 38 | 27,1 % |
| `qwen2.5-coder-0.5b` | 36 | 25,7 % |
| `smollm2-360m` | 30 | 21,4 % |
| `smollm2-135m` | 7 | 5,0 % |
| **Unión de las seis** | **78** | 55,7 % |
| **La mejor célula sola** | **61** | 43,6 % |

```text
cobertura del conjunto = 78 − 61 = 17 tareas  (12,1 % del banco)
criterio del ticket    = ≥ 5 tareas            ->  CUMPLE
tareas que no resuelve nadie = 62
```

**Diecisiete tareas del banco sólo se resuelven gracias a que hay más de una célula.** Ésa es la
propiedad que `mean_score` no podía ver: el conjunto cubre un 27,9 % más de tareas que la mejor célula
(78 contra 61), y aun así su puntuación media es 0,0024 **inferior**, porque en las tareas donde todas
fallan la media no distingue y en las que la mejor célula gana por goleada el reparto a veces elige otra.

## La versión literal de la métrica vale cero por construcción

El ticket pedía «tareas donde el conjunto resuelve y **ninguna** célula sola resuelve». Esa cifra es
**siempre 0**, y no por falta de cobertura:

> HECATE **enruta**, no fusiona. La respuesta del conjunto es literalmente la respuesta de la célula
> elegida. Si el conjunto resuelve una tarea, la célula que eligió también la resuelve.

Publicar ese 0 como resultado habría sido una conclusión falsa con apariencia de medición. Por eso se
mide la versión que sí distingue: **la unión cubre más que la mejor célula**. La diferencia es la misma
que hay entre «el equipo gana porque tiene al mejor jugador» y «el equipo gana porque entre todos
cubren el campo»; la primera se comprueba comparando al mejor jugador con el equipo, que es lo que se
hace aquí.

La única forma de que la versión literal sea mayor que cero es un órgano que **combine** respuestas
—voto, concatenación, elección por juez— en vez de enrutar. HECATE no lo tiene, y su propio código lo
declara: `skill_moe_forward` devuelve la primera respuesta correcta y cancela el resto porque «un
agregador exigiría un criterio de calidad que este repositorio no tiene ni puede medir».

## Lo que esto demuestra y lo que no

**Demuestra** que la heterogeneidad del tejido es real y aprovechable: hay 17 tareas que exigen una
célula distinta de la mejor. Sin el conjunto, se perderían.

**No demuestra** que el organismo las aproveche. De hecho **no las aprovecha todas**: el enrutado
resuelve 54 de esas 78 (ver
[`specialization.md`](specialization.md)). La cobertura es del **tejido**, no del **enrutado**, y
confundirlas sería exactamente el error que este ADR corrige.

## Reproducir

```bash
cargo test -p hecate_node --test four_metrics metrica_1 -- --nocapture
```
