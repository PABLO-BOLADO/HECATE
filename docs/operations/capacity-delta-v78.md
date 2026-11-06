# Delta de capacidad de la ronda 78 — **dos deltas, y los dos se publican**

- **Regla:** R38 · R11 · [ADR 0066](../../adr/0066-threshold-renegotiation.md) · [ADR 0092](../../adr/0092-capacity-includes-composite.md)
- **Reproducir:** `python scripts/compute-capacity.py`
- **Cifra:** **74,52 %**. **Delta de la ronda: −1,00** (−0,89 de definición, −0,11 de medición).

## 1 · La cifra y sus dos componentes

| | valor |
| --- | ---: |
| capacidad al cerrar la ronda 77 (`v4.1.2`) | 75,52 % |
| **capacidad al cerrar la ronda 78** | **74,52 %** |
| **delta de la ronda** | **−1,00** |
| objetivo de R38 | ≥ 77,52 % |
| **¿se cumple?** | **NO** |

**Y la caída se parte en dos, porque una es una decisión y la otra una medición:**

| componente | valor | qué es |
| --- | ---: | --- |
| **delta de definición** (R67) | **−0,89** | el banco compuesto entra en la fórmula con peso 0,04 y su valor es bajo |
| **delta de sistema / medición** (`ttft`) | **−0,11** | el `ttft` pasa de 222,8 a **226,15 ms**, y el ítem baja de 0,942 a **0,929** |

**Suma: −1,00.** La distinción no es cosmética: la primera la decidió un ADR antes de medir, y la
segunda es **una diferencia de 16,15 ms sobre un umbral de 210, con un instrumento que resuelve
30,4 ms** — es decir, el delta de sistema **no es atribuible** (ADR 0097 §3). Se publica porque está
en la fórmula, y se marca como lo que es.

## 2 · El delta de definición, calculado antes de implementarlo

El baseline de la ronda lo publicó en §4.2 **antes** de tocar el código:

| ítem | antes | después |
| --- | ---: | --- |
| `tareas_resueltas` (peso 0,06 → 0,02, valor 0,279) | 0,01674 | **0,00558** |
| `tareas_compuestas_resueltas` (peso 0,04, valor 0,0574) | — | **0,00230** |
| **total** | 0,01674 | **0,00788** |

**Predicción: −0,00886 → 74,63 %. Medido: −0,00886 → el script imprime 0,7463 antes de re-medir el
`ttft`.** La predicción acertó al dígito.

**Aplicar R67 baja la capacidad, y es lo correcto.** La cifra baja porque un efecto que **no se
reproduce** en un banco independiente vale menos que los 39 de 140 del banco viejo, que **sí se
reproduce en todos los bancos**. Si el reparto nuevo hubiera subido la cifra, habría que sospechar del
reparto.

## 3 · El valor del ítem nuevo, con la regla de ponderación delante

| | valor |
| --- | ---: |
| banco ampliado (P1, la formulación activa) | **7 / 61 = 0,1148** |
| bancos que confirman (`p < 0,05`) | **1 de 2** |
| **valor del ítem** | **0,0574** |
| aportación a la capacidad (× 0,04) | **0,0023** |

**De 0,04 puntos posibles, el banco compuesto aporta 0,0023.** Todo el trabajo de dos rondas en este
frente vale **2,3 milésimas** en la barra.

### Por qué se lee P1 y no P2, y esto se decidió al ver el resultado

La primera versión leía los artefactos de **P2** (76 tareas, 11 resueltas → valor 0,0724). **Se
corrigió** por tres razones, y las tres se pueden comprobar:

1. **P1 es la formulación que el producto ejecuta.** P2 se midió y **no se adoptó**
   (`composition-ab-v78.json`: las tres condiciones fallan).
2. **El banco de P2 es más grande por una regla más blanda**, no por más capacidad: 76 frente a 61
   tareas. Meterlo en la fórmula sería premiar un denominador distinto.
3. **Sería exactamente la trampa que el informe de composición desmonta**: confundir «el banco creció»
   con «la fórmula mejoró».

**La corrección baja la cifra de 74,58 a 74,52.** Se publica el número corregido, no el que salía
primero.

## 4 · La tabla completa, con la fuente de cada fila

| dimensión | ítem | peso | estado | aporta | fuente |
| --- | --- | ---: | ---: | ---: | --- |
| Cobertura | `calidad_del_banco` | 0,06 | 0,565 | 0,0339 | `policies-ab-v39.json` |
| Cobertura | `tareas_resueltas` | **0,02** | 0,279 | 0,0056 | `emergence-rescored.json` |
| Cobertura | **`tareas_compuestas_resueltas`** | **0,04** | **0,057** | **0,0023** | **`collective-intelligence-v78-p1.json`** |
| Robustez | `tests_en_verde` | 0,05 | 1,000 | 0,0500 | `verify.sh` 58 pasos |
| Robustez | `supervivencia_al_fallo` | 0,05 | 0,833 | 0,0417 | `route-d-failover.json` |
| Robustez | `estabilidad_de_la_politica` | 0,02 | 0,904 | 0,0181 | `stability-v41.json` |
| Disponibilidad | `interfaces_de_primera` | 0,07 | 1,000 | 0,0700 | siete módulos |
| Disponibilidad | `nodos_fisicos` | 0,05 | 0,333 | 0,0167 | 1 de 3 |
| Eficiencia | `tokens_por_tarea` | 0,06 | 0,743 | 0,0446 | `emergence-raw-v2.json` |
| Eficiencia | `latencia_p50` | 0,06 | 0,500 | 0,0300 | `judge-latency-v41.json` |
| Velocidad | `ttft_p50` | 0,05 | **0,929** | 0,0464 | `api-latency.json` (226,15 ms) |
| Velocidad | `e2e_100` | 0,04 | 1,000 | 0,0400 | idem |
| Velocidad | `e2e_500` | 0,02 | 1,000 | 0,0200 | idem |
| Velocidad | `overhead_hecate` | 0,05 | 1,000 | 0,0500 | idem |
| Velocidad | `streaming_first` | 0,02 | 0,898 | 0,0180 | idem |
| Velocidad | `throughput` | 0,02 | 0,242 | 0,0049 | idem |
| Fiabilidad | `acierto_del_banco` | 0,08 | 0,645 | 0,0516 | `emergence-rescored.json` |
| Fiabilidad | `calibracion` | 0,04 | 0,670 | 0,0268 | idem |
| Fiabilidad | `cobertura_de_categorias` | 0,04 | 0,857 | 0,0343 | idem |
| Fiabilidad | `robustez_en_dificil` | 0,04 | 0,525 | 0,0210 | idem |
| Diagnóstico | `falsaciones_con_artefacto` | 0,06 | 1,000 | 0,0600 | `round-closure-v78.json` |
| Diagnóstico | `cero_huerfanos` | 0,06 | 1,000 | 0,0600 | `audit-tickets.py` |
| **CAPACIDAD** | | **1,00** | | **0,7452** | |

**La suma de `PESOS` sigue siendo 1,0000**, y el paso 54 de `verify.sh` lo comprueba leyendo el
fichero, no una copia.

## 5 · Lo que esta ronda **sí** movió, y no está en la fórmula

La ronda 78 no sube la capacidad, y aun así cambia el producto:

| qué | antes | después |
| --- | --- | --- |
| el banco compuesto en la fórmula | **ausente** | **peso 0,04**, con dos bancos y ponderación |
| comprobaciones en la puerta | 53 | **58** |
| resolución del instrumento de latencia | desconocida | **30,4 ms**, declarada |
| `p` del efecto (P2, banco ampliado) | 0,0078 | **0,00049** |
| la fiabilidad a fallo | aproximada | **medida** (27 tareas dependen de una célula) |
| especialistas candidatos evaluados | 0 | **20, y ninguna entra** |

**Ninguna de esas filas mueve la barra, y todas son mejoras del instrumento.** Eso es exactamente lo
que R67 vino a arreglar: que el instrumento se mida. La próxima ronda que consiga un efecto
reproducible **sí** verá la barra moverse, y hoy no la ve porque el efecto no se sostiene.

## 6 · Consecuencia sobre el release

**R38 no se cumple ronda a ronda (−1,00 frente a +2,00), y SÍ se cumple con la vara del release.**
Las dos lecturas son ciertas y se publican juntas:

| medición | valor |
| --- | ---: |
| capacidad de `v4.1.0` (línea base, umbrales de entonces) | 64,74 % |
| sistema de hoy, con **los mismos umbrales** | **67,62 %** |
| **delta de sistema** | **+2,88** |
| mínimo de R38 | +2,00 |
| **¿cumple?** | **SÍ** |

**El +6,90 de delta de definición no cuenta** (ADR 0066) y se publica aparte. Lo que cuenta es el
**+2,88 con la vara de `v4.1.0`**, que **ya absorbe el −0,89 de R67**.

**El release es `v4.2.0`** ([ADR 0100](../adr/0100-release-v78.md) §1.1). La primera decisión fue
`v4.1.3`, mirando la variación ronda a ronda; esa lectura es correcta y **no es la que R38 manda**.
R38 se comprueba con `check-capacity-delta.py`, que mide contra el último **release** y con los
**mismos umbrales**; ejecutado imprime `"cumple": true`. **Publicar `v4.1.3` con un gate que dice
`cumple: true` sería subestimar el resultado tan injustamente como sobreestimarlo.** Se corrige la
versión, no el gate.

**Y la predicción del baseline se cumple en su parte incómoda:** P2 **no** sube las resueltas sobre
las mismas tareas (7 → 6).
