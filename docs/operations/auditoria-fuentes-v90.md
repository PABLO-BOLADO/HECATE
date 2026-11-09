# Auditoría de las 25 fuentes de la fórmula (T11)

- **Ronda**: 90 · **Fase**: 1 · **Regla**: R137, R136

**Las 25, sin excepción.** Cada fila dice de qué artefacto sale el ítem, con qué instrumento
se midió, cuántas rondas tiene la fuente y si ese instrumento está retirado. La columna
`ronda de medición` no se teclea: la calcula `compute-capacity.py` desde la tabla
`PROCEDENCIA` y la publica como `rondas_de_antiguedad`.

`rondas_de_antiguedad = 90 − ronda_de_medicion`. Las rondas de cada artefacto se derivaron de
su **último commit** y del tag que lo contiene, no de la memoria:

```bash
git log -1 --format=%h -- examples/<fichero>
git describe --tags --abbrev=0 <commit>
```

## Los siete con la fuente retirada

| ítem | peso | estado | margen | instrumento | antig. | retirada |
| --- | ---: | ---: | ---: | --- | ---: | :---: |
| `calidad_del_banco` | 0.04 | 0.5645 | 1.74 | juez de 1 componente (all-MiniLM-L6-v2, coseno, corte 0,7) | 33 **stale** | **SÍ** |
| `tokens_por_tarea` | 0.03 | 0.7426 | 0.77 | generacion original de la v3.6.0, NO repetida | 39 **stale** | **SÍ** |
| `latencia_p50` | 0.06 | 0.5002 | 3.00 | generacion original de la v3.6.0, NO repetida | 39 **stale** | **SÍ** |
| `acierto_del_banco` | 0.02 | 0.6449 | 0.71 | juez de 1 componente (all-MiniLM-L6-v2) sobre intelligence-scaling.json | 18 **stale** | **SÍ** |
| `calibracion` | 0.04 | 0.6701 | 1.32 | juez de 1 componente (all-MiniLM-L6-v2) sobre intelligence-scaling.json | 18 **stale** | **SÍ** |
| `cobertura_de_categorias` | 0.02 | 0.8571 | 0.29 | juez de 1 componente (all-MiniLM-L6-v2) sobre intelligence-scaling.json | 18 **stale** | **SÍ** |
| `robustez_en_dificil` | 0.04 | 0.5255 | 1.90 | juez de 1 componente (all-MiniLM-L6-v2) sobre intelligence-scaling.json | 18 **stale** | **SÍ** |

**Peso 0.25 · margen +9.73.** El enunciado contaba tres ítems (0,13 de
peso, los de `policies-ab-v39.json`). La auditoría encontró un **segundo artefacto con el
mismo juez** —`intelligence-scaling.json`— y otros cuatro ítems.

## Los otros dieciocho

| ítem | peso | estado | margen | instrumento | antig. | retirada |
| --- | ---: | ---: | ---: | --- | ---: | :---: |
| `tareas_compuestas_resueltas` | 0.04 | 0.0287 | 3.89 | juez de 3 componentes sobre banco compuesto (tejido_resuelve x bancos) | 12 **stale** | no |
| `tests_en_verde` | 0.05 | 1.0000 | 0.00 | scripts/verify.sh, la puerta de esta misma ronda | 0 | no |
| `supervivencia_al_fallo` | 0.05 | 0.8333 | 0.83 | scripts/measure-failover.py (route-d-failover.json) | 18 **stale** | no |
| `estabilidad_de_la_politica` | 0.02 | 0.9038 | 0.19 | cargo test four_metrics metrica_30_estabilidad_del_bandido | 19 **stale** | no |
| `interfaces_de_primera` | 0.07 | 1.0000 | 0.00 | arbol de fuentes: impl TransportStream por interfaz | 0 | no |
| `nodos_fisicos` | 0.05 | 0.3333 | 3.33 | uname -a real documentado por placa (R15) | 0 | no |
| `falsaciones_con_artefacto` | 0.06 | 1.0000 | 0.00 | scripts/audit-tickets.py | 0 | no |
| `cero_huerfanos` | 0.06 | 1.0000 | 0.00 | scripts/audit-tickets.py | 0 | no |
| `ttft_p50` | 0.05 | 0.9286 | 0.36 | scripts/measure-api-latency.py (mediana de 3, api-latency.json) | 13 **stale** | no |
| `e2e_100` | 0.04 | 1.0000 | 0.00 | scripts/measure-api-latency.py (api-latency.json) | 13 **stale** | no |
| `e2e_500` | 0.02 | 1.0000 | 0.00 | scripts/measure-api-latency.py (api-latency.json) | 13 **stale** | no |
| `overhead_hecate` | 0.05 | 1.0000 | 0.00 | scripts/measure-api-latency.py (api-latency.json) | 13 **stale** | no |
| `streaming_first` | 0.02 | 0.8844 | 0.23 | scripts/measure-api-latency.py (api-latency.json) | 13 **stale** | no |
| `throughput` | 0.02 | 0.2350 | 1.53 | scripts/measure-api-latency.py (api-latency.json) | 13 **stale** | no |
| `capacidad_solo_tejido` | 0.06 | 0.3750 | 3.75 | medicion del eje sobre banco ciego sellado (eje-capacidad-v87.json) | 3 | no |
| `cobertura_coste` | 0.04 | 0.4410 | 2.24 | medicion del eje con el numerador recableado a sintesis_por_tipo (R113). El v87 existe y esta `superado_por` el v86 a proposito: solo el v86 lleva el recableado | 4 **stale** | no |
| `coherencia` | 0.03 | 0.0000 | 3.00 | medicion del eje sobre banco ciego sellado (eje-coherencia-v87.json) | 3 | no |
| `versatilidad` | 0.02 | 0.0000 | 2.00 | medicion del eje sobre banco ciego sellado (eje-versatilidad-v87.json). El v89 mide 0,2000 con otro instrumento y NO esta cableado: es cambio de regimen y va con ADR | 3 | no |

**Peso 0.75 · margen +21.35.**

## Totales

| | ítems | peso | margen |
| --- | ---: | ---: | ---: |
| fuente retirada | **7** | **0.25** | **+9.73** |
| fuente vigente | 18 | 0.75 | +21.35 |
| **total** | **25** | **1,00** | **+31.08** |

**17 de 25** tienen la fuente con más de 3 rondas de
antigüedad (`stale`, R137.3). Eso no los invalida: los pone en cabeza del tablero.

## Lo que la auditoría encontró y el enunciado no traía

| # | hallazgo | cifra |
| --- | --- | --- |
| **N1** | la versatilidad 0,2000 de la ronda 89 **no está cableada**: `ARTEFACTOS_DE_EJE`
apunta a `eje-versatilidad-v87.json` (0,0000) | ítem aporta **0,00** donde el enunciado
suponía 0,40 |
| **N2** | `tareas_compuestas_resueltas` lee el artefacto de la **ronda 78**, no el de la 89 |
antigüedad **12** en vez de 2 |
| **N3** | `cobertura_coste` lee `v86` y **es correcto**: es el único con el recableado de R113,
y el `v87` se declara `superado_por` él | no se toca |
| **N4** | `check-capacity-delta.py` **solo separa el cambio de umbral**. Cambiar el
instrumento sube `delta_sistema` igual | el control que existe **no gobierna** esta ronda |

N4 es el grave y se trata en `docs/operations/instrumento-y-r38-v90.md`.
