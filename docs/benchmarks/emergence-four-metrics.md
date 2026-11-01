# Las cuatro métricas emergentes, en una tabla

> **Nota de coherencia (v3.9.0)**
> Este documento cita cifras medidas con el juez anterior (ADR 0033), que premiaba la
> longitud: un loro que repite el enunciado ganaba a la respuesta correcta en 140 de 140
> tareas. El ADR 0035 revisa el diagnóstico. **La cifra se conserva como se publicó** —no se
> borra— pero está superada en:
>
> - la **cobertura de +17 tareas** (12,1 %). Con el juez nuevo son **+3 tareas (2,1 %)**; ver `docs/benchmarks/emergence-four-metrics-v4.md`.
> - la **«célula débil»** (`smollm2-135m` nunca elegida). Con el juez nuevo **ninguna célula es débil**, aunque su nota media (0,2860) sigue siendo la peor; ver `docs/benchmarks/emergence-four-metrics-v4.md`.
>
> `docs/benchmarks/emergence-four-metrics.md`


> Cierre de la fase B del prompt 50. Instrumento único:
> `crates/core/hecate-node/tests/four_metrics.rs`. Datos: `examples/emergence-raw-v2.json` — 840
> respuestas reales de `llama-server`, **140 tareas × 6 células**. Juez: contención de palabras clave,
> el mismo de todas las mediciones anteriores.

## La tabla

| # | Métrica | Resultado | Criterio fijado antes de medir | ¿Cumple? |
| --- | --- | --- | --- | --- |
| 1 | **Cobertura** | la unión resuelve **78** tareas; la mejor célula sola, 61 → **+17** (12,1 %) | ≥5 tareas | **SÍ** |
| 2 | **Redundancia** | **4 de 6** células se quitan con ≤5 % de caída de nota; **4 de 6** conservan ≥90 % de las tareas resueltas | ≥4 de 6 **y** todas ≥90 % | **PARCIAL** |
| 3 | **Célula débil** | `smollm2-135m`: Δ nota **+0,0000**, **0** tareas donde sea necesaria | ≥1 tarea | **NO** |
| 4 | **Especialización** | utilidad **15,0 %**; carencia 20,0 %; azar 16,7 %; siempre la mejor **37,5 %** | ≥70 % y +15 pts sobre carencia | **NO** |

## La conclusión, con las cuatro a la vez

**El organismo está parcialmente demostrado.** Una de las cuatro propiedades se cumple con holgura, una
se cumple a medias y dos fallan. Por la regla que el propio encargo fijó —«si **alguna** se cumple, el
organismo está parcialmente demostrado y la ontología se mantiene con esa propiedad como base»— la
ontología del [ADR 0026](../adr/0026-pluricellular-ontology.md) **se restaura**, y así queda en el
[ADR 0027](../adr/0027-category-error-and-restoration.md).

Pero la restauración no puede leerse como una victoria, y este documento existe para que no se lea así:

- **La cobertura es real y es del tejido.** 17 tareas que ninguna célula sola resuelve. Es la primera
  medición de esta serie que demuestra una propiedad emergente, y no es un artefacto: sale de contar
  tareas, no de promediar notas.
- **La redundancia es buena entre las células pequeñas y de grado 2 en capacidad.** Cuatro células se
  pierden gratis; las dos fuertes se cubren entre sí, pero quitando una se pierden 23 tareas. Ninguna
  es irreemplazable.
- **La célula débil no aporta nada.** El ADR 0026 promete que cada célula aporta; con `smollm2-135m` no
  es cierto, y se dice.
- **La especialización no sólo no se cumple: resta.** El reparto acierta el 15 % donde el azar acierta
  el 16,7 % y una constante acierta el 37,5 %. Es el defecto más grave que ha encontrado esta serie de
  prompts.

## Lo que las cuatro métricas juntas revelan, y `mean_score` no podía

```text
el tejido PUEDE resolver         78 tareas   <- cobertura (métrica 1)
el enrutado resuelve              54 tareas   <- lo que el organismo aprovecha
                              -------------
se pierden por elegir mal         24 tareas   <- el fallo de especialización (métrica 4)
```

El cuello de botella **no es tener células**: es elegir. Las métricas 1 y 4 miden lo mismo desde los dos
lados y dan el diagnóstico completo, que la puntuación media mezclaba en un solo número.

## Por qué esto no es una tercera medición de `mean_score`

La regla 7 del encargo lo prohíbe y es correcta. Estas cuatro métricas **no promedian nada**:

- La cobertura **cuenta tareas**, y una tarea cuenta si alguien la resuelve. No hay media que oculte
  nada.
- La redundancia **quita células** y vuelve a contar. El banco fijo no puede hacer eso.
- La contribución de la célula débil **compara dos conjuntos** de células, no dos notas.
- La especialización **compara decisiones tarea a tarea** contra la mejor opción real de cada tarea,
  con dos líneas base independientes.

`mean_score` sigue publicado y sigue siendo cierto (el organismo no supera a la mejor célula en media).
Lo que cambia es que **deja de ser el tribunal**: es un dato, no el veredicto.

## Condición de reapertura (la que sustituye a la del ADR 0026)

La ontología se revierte sólo si **las cuatro métricas fallan** y el fallo es robusto en al menos
**tres configuraciones distintas de células**. Hoy: una cumple, una es parcial y dos fallan, en **una**
configuración. No se cumple la condición, ni de lejos.

Y hay una condición de reapertura **por el otro lado**, que este documento añade porque el resultado la
pide: si un cambio en la política de reparto sube la especialización por encima del **37,5 %** de la
línea base constante, hay que volver a medir las cuatro, porque el organismo habrá cambiado de régimen.

## Reproducir las cuatro

```bash
cargo test -p hecate_node --test four_metrics -- --nocapture --test-threads=1
```

Cada una se puede correr sola: `-- metrica_1`, `-- metrica_2`, `-- metrica_3`, `-- metrica_4`.

## Documentos de detalle

- [`coverage.md`](coverage.md) — 78 contra 61, y por qué la versión literal vale 0 por construcción
- [`redundancy.md`](redundancy.md) — la tabla de las seis eliminaciones
- [`weak-contribution.md`](weak-contribution.md) — A contra B con y sin la célula débil
- [`specialization.md`](specialization.md) — 15 % contra 37,5 %, y el diagnóstico
