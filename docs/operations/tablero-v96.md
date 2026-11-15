# El tablero ordenado por margen × antigüedad · versión de la ronda 96

- **Ronda**: 96 · **Regla**: R135 · **Sustituye a**: `tablero-v90.md` (`superado_por`)
- **`superado_por`**: [`tablero-v97.md`](tablero-v97.md) — R123: un concepto, una cifra. Este tablero
  se conserva como registro de la ronda 96 y **deja de leerse** para decidir el orden de ataque.

**El orden de ataque es el producto, no el margen.** Un ítem con margen 0 no sube por
viejo, y un ítem viejo con margen enorme no es recuperable si nadie lo ha vuelto a medir.
El producto exige **las dos cosas**.

**La cabeza por estado no es la cabeza por puntos, y este tablero no las iguala.** El primer puesto por `margen × antigüedad` es `tareas_compuestas_resueltas`, con 3.9836 de estado; en puntos aporta **0.0492**, y su techo son 0,0656: no paga un minor ni siendo perfecto (ADR 0217). El primero **con su margen reclamable** es `nodos_fisicos`, con **3.3333 puntos**. Atacar el primero de esta tabla porque está arriba es el error de lectura que costó cinco rondas.

**Este tablero ordena; no decide.** La condición de cada ítem —comprar hardware, una firma humana, un control negativo que lo retira— vive en `examples/margenes-v96.json`, con su `disponible` y su `motivo`.

**La unidad se declara, porque las dos columnas de margen no son la misma magnitud.**
La columna `margen (estado)` es la que publica la fórmula, en unidades de estado. La
columna `margen (puntos)` es `margen_estado × peso × 100`, y es la que dice
cuánto sube la capacidad **en puntos**. Confundirlas fue el defecto del ADR 0217: el ítem
del minor tenía **3,9836 de estado** y **0,0492 de puntos**, 81 veces menos. Esta tabla
ordena por la primera —lo que la fórmula dice— y publica la segunda para que la
diferencia se lea.

| ítem | peso | estado | margen (estado) | antig. | margen × antigüedad | margen (puntos) | fuente |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `tareas_compuestas_resueltas` | 0.04 | 0.0041 | 3.9836 | 16 | **63.7** | 0.0492 | `examples/comparador-semantico-v94.json` |
| `robustez_en_dificil` | 0.04 | 0.5255 | 1.8980 | 22 | **41.8** | 1.8980 | `examples/intelligence-scaling.json` |
| `calibracion` | 0.04 | 0.6701 | 1.3196 | 22 | **29.0** | 1.3196 | `examples/intelligence-scaling.json` |
| `acierto_del_banco` | 0.02 | 0.3500 | 1.3000 | 22 | **28.6** | 1.3000 | `examples/calidad-banco-v94-analisis.json` |
| `capacidad_solo_tejido` | 0.06 | 0.5000 | 3.0000 | 7 | **21.0** | 3.0000 | `examples/eje-capacidad-v95.json [sin flag: cuenta como true] · cobertura 140 de 140 tareas del banco sellado (R167)` |
| `coherencia` | 0.03 | 0.0000 | 3.0000 | 7 | **21.0** | 3.0000 | `examples/eje-coherencia-v87.json` |
| `throughput` | 0.02 | 0.4136 | 1.1728 | 17 | **19.9** | 1.1728 | `examples/calidad-banco-v94-analisis.json` |
| `supervivencia_al_fallo` | 0.05 | 0.8333 | 0.8333 | 22 | **18.3** | 0.8333 | `examples/route-d-failover.json` |
| `cobertura_coste` | 0.04 | 0.0000 | 4.0000 | 4 | **16.0** | 4.0000 | `examples/eje-cobertura-v91.json` |
| `versatilidad` | 0.02 | 0.0000 | 2.0000 | 7 | **14.0** | 2.0000 | `examples/eje-versatilidad-v87.json` |
| `nodos_fisicos` | 0.05 | 0.3333 | 3.3333 | 4 | **13.3** | 3.3333 | `docs/operations/jetson-formateado.md + laptop-formateado.md (uname -a real)` |
| `cobertura_de_categorias` | 0.02 | 0.8571 | 0.2858 | 22 | **6.3** | 0.2858 | `examples/calidad-banco-v94-analisis.json` |
| `ttft_p50` | 0.05 | 0.9286 | 0.3571 | 17 | **6.1** | 0.3571 | `examples/api-latency.json` |
| `estabilidad_de_la_politica` | 0.02 | 0.9038 | 0.1925 | 23 | **4.4** | 0.1925 | `examples/stability-v41.json` |
| `streaming_first` | 0.02 | 0.8844 | 0.2313 | 17 | **3.9** | 0.2313 | `examples/api-latency.json` |
| `latencia_p50` | 0.06 | 1.0000 | 0.0000 | 43 | **0.0** | 0.0000 | `examples/calidad-banco-v94-analisis.json` |
| `e2e_100` | 0.04 | 1.0000 | 0.0000 | 17 | **0.0** | 0.0000 | `examples/api-latency.json` |
| `e2e_500` | 0.02 | 1.0000 | 0.0000 | 17 | **0.0** | 0.0000 | `examples/api-latency.json` |
| `overhead_hecate` | 0.05 | 1.0000 | 0.0000 | 17 | **0.0** | 0.0000 | `examples/api-latency.json` |
| `cero_huerfanos` | 0.06 | 1.0000 | 0.0000 | 4 | **0.0** | 0.0000 | `scripts/audit-tickets.py` |
| `falsaciones_con_artefacto` | 0.06 | 1.0000 | 0.0000 | 4 | **0.0** | 0.0000 | `scripts/audit-tickets.py` |
| `interfaces_de_primera` | 0.07 | 1.0000 | 0.0000 | 4 | **0.0** | 0.0000 | `crates/core/mesh-worker-net/src/` |
| `tests_en_verde` | 0.05 | 1.0000 | 0.0000 | 4 | **0.0** | 0.0000 | `bash scripts/verify.sh (si falla, el paso 26 ni se ejecuta)` |
| `calidad_del_banco` | 0.04 | 0.5082 | 1.9672 | 0 | **0.0** | 1.9672 | `examples/calidad-banco-v94-analisis.json` |
| `tokens_por_tarea` | 0.03 | 0.3803 | 1.8590 | 0 | **0.0** | 1.8590 | `examples/calidad-banco-v94-analisis.json` |

## La cabecera, comprobada

- **Producto estrictamente decreciente en los tres primeros**: `tareas_compuestas_resueltas` 63.7, `robustez_en_dificil` 41.8, `calibracion` 29.0.
- **Ninguno de los tres primeros es una fuente fresca** (antigüedad mayor o igual a 3): `tareas_compuestas_resueltas` 16, `robustez_en_dificil` 22, `calibracion` 22.
- **Dos de los tres primeros tienen la fuente retirada**, que es lo que dice que su
  margen es recuperable sin comprar nada: `robustez_en_dificil`, `calibracion`.

## Cómo se regenera

```bash
.venv/Scripts/python.exe scripts/build-tablero-v96.py
python scripts/check-rules.py --solo-tablero-ordenado
```

El generador **se niega a escribir** un tablero que la puerta rechazaría: comprueba
el orden, la antigüedad de la cabeza y las fuentes retiradas antes de tocar el
fichero. Un artefacto que se escribe y luego se rechaza cuesta una corrida de la
puerta entera.

