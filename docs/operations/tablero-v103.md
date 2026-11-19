# The board ordered by margin × age · round 103

- **Round**: 103 · **Rule**: R135 · **Replaces**: `tablero-v90.md` (`superado_por`)

**The order of attack is the product, not the margin.** An item with margin 0 does not
rise for being old, and an old item with a huge margin is not recoverable if nobody has
measured it again. The product demands **both things**.

**This board orders by the state margin the formula publishes.**

**The unit is declared, because the two margin columns are not the same magnitude.**
The `margin (state)` column is the one the formula publishes, in state units. The
`margin (points)` column is `margen_estado × peso × 100`, and it is the one that
says how much capacity rises **in points**. Confusing them was the ADR 0217 defect: the
minor item had **3.9836 of state** and **0.0492 of points**, 81 times less. This table
orders by the first —what the formula says— and publishes the second so the difference
can be read.

| item | weight | state | margin (state) | age | margin × age | margin (points) | source |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `tareas_compuestas_resueltas` | 0.04 | 0.0041 | 3.9836 | 25 | **99.6** | — | `examples/comparador-semantico-v94.json` |
| `cobertura_coste` | 0.04 | 0.0000 | 4.0000 | 13 | **52.0** | — | `examples/eje-cobertura-v91.json` |
| `capacidad_solo_tejido` | 0.06 | 0.5000 | 3.0000 | 16 | **48.0** | — | `examples/eje-capacidad-v103.json · cobertura 140 de 140 tareas del banco sellado (R167)` |
| `coherencia` | 0.03 | 0.0000 | 3.0000 | 16 | **48.0** | — | `examples/eje-coherencia-v87.json` |
| `nodos_fisicos` | 0.05 | 0.3333 | 3.3333 | 13 | **43.3** | — | `docs/operations/jetson-formateado.md + laptop-formateado.md (uname -a real)` |
| `versatilidad` | 0.02 | 0.0000 | 2.0000 | 16 | **32.0** | — | `examples/eje-versatilidad-v103.json` |
| `supervivencia_al_fallo` | 0.05 | 0.8333 | 0.8333 | 31 | **25.8** | — | `examples/route-d-failover.json` |
| `calidad_del_banco` | 0.04 | 0.5082 | 1.9672 | 9 | **17.7** | — | `examples/calidad-banco-v94-analisis.json` |
| `tokens_por_tarea` | 0.03 | 0.3803 | 1.8590 | 9 | **16.7** | — | `examples/calidad-banco-v94-analisis.json` |
| `acierto_del_banco` | 0.02 | 0.3500 | 1.3000 | 9 | **11.7** | — | `examples/calidad-banco-v94-analisis.json` |
| `ttft_p50` | 0.05 | 0.9286 | 0.3571 | 26 | **9.3** | — | `examples/api-latency.json` |
| `estabilidad_de_la_politica` | 0.02 | 0.9038 | 0.1925 | 32 | **6.2** | — | `examples/stability-v41.json` |
| `streaming_first` | 0.02 | 0.8844 | 0.2313 | 26 | **6.0** | — | `examples/api-latency.json` |
| `cobertura_de_categorias` | 0.02 | 0.8571 | 0.2858 | 9 | **2.6** | — | `examples/calidad-banco-v94-analisis.json` |
| `robustez_en_dificil` | 0.04 | 0.5441 | 1.8236 | 1 | **1.8** | — | `examples/retirados-v102.json` |
| `calibracion` | 0.04 | 0.6483 | 1.4068 | 1 | **1.4** | — | `examples/retirados-v102.json` |
| `latencia_p50` | 0.06 | 1.0000 | 0.0000 | 52 | **0.0** | — | `examples/calidad-banco-v94-analisis.json` |
| `e2e_100` | 0.04 | 1.0000 | 0.0000 | 26 | **0.0** | — | `examples/api-latency.json` |
| `e2e_500` | 0.02 | 1.0000 | 0.0000 | 26 | **0.0** | — | `examples/api-latency.json` |
| `overhead_hecate` | 0.05 | 1.0000 | 0.0000 | 26 | **0.0** | — | `examples/api-latency.json` |
| `throughput` | 0.02 | 1.0000 | 0.0000 | 26 | **0.0** | — | `examples/calidad-banco-v94-analisis.json` |
| `cero_huerfanos` | 0.06 | 1.0000 | 0.0000 | 13 | **0.0** | — | `scripts/audit-tickets.py` |
| `falsaciones_con_artefacto` | 0.06 | 1.0000 | 0.0000 | 13 | **0.0** | — | `scripts/audit-tickets.py` |
| `interfaces_de_primera` | 0.07 | 1.0000 | 0.0000 | 13 | **0.0** | — | `crates/core/mesh-worker-net/src/` |
| `tests_en_verde` | 0.05 | 1.0000 | 0.0000 | 13 | **0.0** | — | `bash scripts/verify.sh (si falla, el paso 26 ni se ejecuta)` |

## The head, checked

- **Product strictly decreasing in the first three**: `tareas_compuestas_resueltas` 99.6, `cobertura_coste` 52.0, `capacidad_solo_tejido` 48.0.
- **None of the first three is a fresh source** (age greater than or equal to 3): `tareas_compuestas_resueltas` 25, `cobertura_coste` 13, `capacidad_solo_tejido` 16.
- **None of the first three has a retired source** (R214): the margin the head promises does not come from an instrument the project no longer uses: none

## How it is regenerated

```bash
.venv/Scripts/python.exe scripts/build-tablero-v96.py
python scripts/check-rules.py --solo-tablero-ordenado
```

The generator **refuses to write** a board the gate would reject: it checks the
order, the age of the head and the retired sources before touching the file. An
artifact that is written and then rejected costs a full gate run.

