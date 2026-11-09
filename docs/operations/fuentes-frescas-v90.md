# Lo que NO está retirado, con su antigüedad (T17)

- **Ronda**: 90 · **Fase**: 1 · **Regla**: R136, R137

Los otros **dieciocho** ítems. Se publican con su antigüedad y su instrumento por la misma
razón que los retirados: **una fuente vieja que nadie declara es la que se queda cuatro rondas
sin que nadie la mire.**

| ítem | peso | estado | margen | instrumento | antig. | retirada |
| --- | ---: | ---: | ---: | --- | ---: | :---: |
| `estabilidad_de_la_politica` | 0.02 | 0.9038 | 0.19 | cargo test four_metrics metrica_30_estabilidad_del_bandido | 19 **stale** | no |
| `supervivencia_al_fallo` | 0.05 | 0.8333 | 0.83 | scripts/measure-failover.py (route-d-failover.json) | 18 **stale** | no |
| `ttft_p50` | 0.05 | 0.9286 | 0.36 | scripts/measure-api-latency.py (mediana de 3, api-latency.json) | 13 **stale** | no |
| `e2e_100` | 0.04 | 1.0000 | 0.00 | scripts/measure-api-latency.py (api-latency.json) | 13 **stale** | no |
| `e2e_500` | 0.02 | 1.0000 | 0.00 | scripts/measure-api-latency.py (api-latency.json) | 13 **stale** | no |
| `overhead_hecate` | 0.05 | 1.0000 | 0.00 | scripts/measure-api-latency.py (api-latency.json) | 13 **stale** | no |
| `streaming_first` | 0.02 | 0.8844 | 0.23 | scripts/measure-api-latency.py (api-latency.json) | 13 **stale** | no |
| `throughput` | 0.02 | 0.2350 | 1.53 | scripts/measure-api-latency.py (api-latency.json) | 13 **stale** | no |
| `tareas_compuestas_resueltas` | 0.04 | 0.0287 | 3.89 | juez de 3 componentes sobre banco compuesto (tejido_resuelve x bancos) | 12 **stale** | no |
| `cobertura_coste` | 0.04 | 0.4410 | 2.24 | medicion del eje con el numerador recableado a sintesis_por_tipo (R113). El v87 existe y esta `superado_por` el v86 a proposito: solo el v86 lleva el recableado | 4 **stale** | no |
| `capacidad_solo_tejido` | 0.06 | 0.3750 | 3.75 | medicion del eje sobre banco ciego sellado (eje-capacidad-v87.json) | 3 | no |
| `coherencia` | 0.03 | 0.0000 | 3.00 | medicion del eje sobre banco ciego sellado (eje-coherencia-v87.json) | 3 | no |
| `versatilidad` | 0.02 | 0.0000 | 2.00 | medicion del eje sobre banco ciego sellado (eje-versatilidad-v87.json). El v89 mide 0,2000 con otro instrumento y NO esta cableado: es cambio de regimen y va con ADR | 3 | no |
| `tests_en_verde` | 0.05 | 1.0000 | 0.00 | scripts/verify.sh, la puerta de esta misma ronda | 0 | no |
| `interfaces_de_primera` | 0.07 | 1.0000 | 0.00 | arbol de fuentes: impl TransportStream por interfaz | 0 | no |
| `nodos_fisicos` | 0.05 | 0.3333 | 3.33 | uname -a real documentado por placa (R15) | 0 | no |
| `falsaciones_con_artefacto` | 0.06 | 1.0000 | 0.00 | scripts/audit-tickets.py | 0 | no |
| `cero_huerfanos` | 0.06 | 1.0000 | 0.00 | scripts/audit-tickets.py | 0 | no |

**Peso 0.75 · margen +21.35.**

## Los cuatro con más antigüedad, y por qué NO se re-miden esta ronda

| ítem | antig. | margen | por qué no se ataca |
| --- | ---: | ---: | --- |
| `estabilidad_de_la_politica` | 19 | 0,19 | el margen es 0,19 puntos: re-medir cuesta más que lo que da |
| `supervivencia_al_fallo` | 18 | 0,83 | mide un fallo real de nodo; sin segunda máquina el margen no se puede ganar (R41) |
| `throughput` | 13 | 1,53 | el ADR 0097 midió que el rig tiene un rango del 21,2 %: **por debajo de la Δ mínima**, y R139 lo prohíbe |
| `api-latency` (6 ítems) | 13 | 0,59 en total | misma razón que `throughput`; cuatro de los seis valen ya 1,000 |

**Decirlo es el trabajo de este documento.** Un ítem que no se ataca por una razón medida no es
un ítem olvidado.

## Y uno que sí se ataca, aunque no sea el primero

`tareas_compuestas_resueltas` · antigüedad **12** · margen **3,89** · producto 46,6. Su
instrumento **no** está retirado (juez de 3 componentes), así que no entra en el bloque 2. Pero
tiene margen grande y una fuente que la ronda 89 ya midió y no llegó a cablear (**N2**).
Es un candidato de la fase 5, no de la 2.
