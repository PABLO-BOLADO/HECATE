# El tablero ordenado por margen × antigüedad (T12)

- **Ronda**: 90 · **Fase**: 1 · **Regla**: R135
- **superado_por**: [`tablero-v96.md`](tablero-v96.md)

> **Este documento es el snapshot de la ronda 90 y no se reescribe** (R123). Lo que lo supera, y
> el motivo, está en `tablero-v96.md`: cuando la ronda 96 corrigió la procedencia de
> `calidad_del_banco` y `tokens_por_tarea` (ADR 0218), sus antigüedades pasaron de 33 y 39 a 0 y
> esta tabla dejó de ser la de hoy. **La lección no es que la tabla estuviera mal: es que nadie la
> regeneraba, y R135 la cruzaba con el `PROCEDENCIA` vivo.**

**El orden de ataque es el producto, no el margen.** Tres rondas seguidas atacaron los ítems
con más margen y no movieron la cifra, porque los tres primeros por margen eran
`capacidad_solo_tejido` (banco sin resolución), `nodos_fisicos` (bloqueado) y `coherencia`
(retirada). **Ninguno de los tres se podía mover.**

El producto exige **las dos cosas**: margen disponible y fuente vieja. Un ítem con margen 0 no
sube por viejo.

| ítem | peso | estado | margen | antig. | margen × antigüedad | fuente |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| `latencia_p50` | 0.06 | 0.5002 | 3.00 | 39 | **117.0** | `examples/policies-ab-v39.json` |
| `calidad_del_banco` | 0.04 | 0.5645 | 1.74 | 33 | **57.5** | `examples/policies-ab-v39.json` |
| `tareas_compuestas_resueltas` | 0.04 | 0.0287 | 3.89 | 12 | **46.6** | `examples/collective-intelligence-v78-p1.json` |
| `robustez_en_dificil` | 0.04 | 0.5255 | 1.90 | 18 | **34.2** | `examples/intelligence-scaling.json` |
| `tokens_por_tarea` | 0.03 | 0.7426 | 0.77 | 39 | **30.1** | `examples/policies-ab-v39.json` |
| `calibracion` | 0.04 | 0.6701 | 1.32 | 18 | **23.8** | `examples/intelligence-scaling.json` |
| `throughput` | 0.02 | 0.2350 | 1.53 | 13 | **19.9** | `examples/api-latency.json` |
| `supervivencia_al_fallo` | 0.05 | 0.8333 | 0.83 | 18 | **15.0** | `examples/route-d-failover.json` |
| `acierto_del_banco` | 0.02 | 0.6449 | 0.71 | 18 | **12.8** | `examples/intelligence-scaling.json` |
| `capacidad_solo_tejido` | 0.06 | 0.3750 | 3.75 | 3 | **11.2** | `examples/eje-capacidad-v87.json` |
| `coherencia` | 0.03 | 0.0000 | 3.00 | — | — | **congelado** (R121): su control lo retiró de la fórmula |
| `cobertura_coste` | 0.04 | 0.4410 | 2.24 | 4 | **8.9** | `examples/eje-cobertura-v86.json` |
| `versatilidad` | 0.02 | 0.0000 | 2.00 | 3 | **6.0** | `examples/eje-versatilidad-v87.json` |
| `cobertura_de_categorias` | 0.02 | 0.8571 | 0.29 | 18 | **5.1** | `examples/intelligence-scaling.json` |
| `ttft_p50` | 0.05 | 0.9286 | 0.36 | 13 | **4.6** | `examples/api-latency.json` |
| `estabilidad_de_la_politica` | 0.02 | 0.9038 | 0.19 | 19 | **3.7** | `examples/stability-v41.json` |
| `streaming_first` | 0.02 | 0.8844 | 0.23 | 13 | **3.0** | `examples/api-latency.json` |
| `tests_en_verde` | 0.05 | 1.0000 | 0.00 | 0 | **0.0** | `bash scripts/verify.sh` |
| `interfaces_de_primera` | 0.07 | 1.0000 | 0.00 | 0 | **0.0** | `crates/core/mesh-worker-net/src/` |
| `nodos_fisicos` | 0.05 | 0.3333 | 3.33 | — | — | **bloqueado** (R41/R10): no hay segunda máquina |
| `falsaciones_con_artefacto` | 0.06 | 1.0000 | 0.00 | 0 | **0.0** | `scripts/audit-tickets.py` |
| `cero_huerfanos` | 0.06 | 1.0000 | 0.00 | 0 | **0.0** | `scripts/audit-tickets.py` |
| `e2e_100` | 0.04 | 1.0000 | 0.00 | 13 | **0.0** | `examples/api-latency.json` |
| `e2e_500` | 0.02 | 1.0000 | 0.00 | 13 | **0.0** | `examples/api-latency.json` |
| `overhead_hecate` | 0.05 | 1.0000 | 0.00 | 13 | **0.0** | `examples/api-latency.json` |

## La cabecera, con su cifra

| puesto | ítem | producto | fuente | ¿retirada? |
| ---: | --- | ---: | --- | :---: |
| 1 | `latencia_p50` | **117.0** | `examples/policies-ab-v39.json` | **SÍ** |
| 2 | `calidad_del_banco` | **57.5** | `examples/policies-ab-v39.json` | **SÍ** |
| 3 | `tareas_compuestas_resueltas` | **46.6** | `examples/collective-intelligence-v78-p1.json` | no |
| 4 | `robustez_en_dificil` | **34.2** | `examples/intelligence-scaling.json` | **SÍ** |
| 5 | `tokens_por_tarea` | **30.1** | `examples/policies-ab-v39.json` | **SÍ** |
| 6 | `calibracion` | **23.8** | `examples/intelligence-scaling.json` | **SÍ** |
| 7 | `throughput` | **19.9** | `examples/api-latency.json` | no |
| 8 | `supervivencia_al_fallo` | **15.0** | `examples/route-d-failover.json` | no |

**5 de los 6 primeros puestos tienen la fuente retirada.** Eso es lo que tres rondas
no vieron: el orden por margen ponía en cabeza lo que no se mueve, y el orden por producto
pone en cabeza lo que se mueve **y estaba mal medido**.

## Corrección al enunciado, publicada

El §4.1 del prompt dice que **los tres primeros puestos son el mismo fichero**. Con las
antigüedades reales son **los dos primeros** (`latencia_p50` y `calidad_del_banco`, los dos de
`policies-ab-v39.json`); el tercero es `tareas_compuestas_resueltas`, de otro artefacto.

| | enunciado | medido | por qué |
| --- | --- | --- | --- |
| `tareas_compuestas_resueltas` | antigüedad 2 · producto 7,8 | antigüedad **12** · producto
**46,6** | lee el artefacto de la **ronda 78**, no el de la 89 (**N2**) |

**La discrepancia es una prueba más del hallazgo N2**: si el ítem leyera su artefacto de la
ronda 89, su antigüedad sería 2 y el enunciado acertaría. No lo lee. El tablero publica lo
medido y la corrección queda dicha aquí.
