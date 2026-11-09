# ADR 0177 · La latencia con rango y la consulta adaptativa (R139, R140)

- **Estado**: aceptado
- **Fecha**: 2026-11-09
- **Ronda**: 90
- **Reglas**: R3, R47, R70, R106, R123, R139, R140

## Dos defectos, una misma causa: un número escrito a mano donde debía haber una medición

### D1 · La latencia de un solo número

`latencia_p50` vale **0,500** contra un `p50_ms` de **2 859,1** que viene de la generación de la
`v3.6.0` (`policies-ab-v39.json`: «NO repetida»).

El ADR 0097 ya midió lo que cuesta publicar una sola corrida: **once corridas idénticas** del mismo
binario, mismo modelo y misma máquina dieron **188,8 → 239,6 ms**, un rango del **21,2 %**. Las
primeras del día son las bajas y las últimas las altas: **cada tanda deja la CPU caliente**. Con ese
rango, publicar una corrida es publicar el estado térmico.

Para el `ttft` el ADR 0097 calculó que la **Δ mínima detectable era 30,4 ms** con un rango del
13,45 %. Nadie ha hecho ese cálculo para `p50` sobre `policies-ab-v39`.

### D2 · La consulta está cableada a 3

`scripts/measure-ejes-v82.py` declara **`CONSULTADAS = 3`** como constante de módulo.

**El tejido no decide cuántas células consulta: lo decide un número escrito a mano.** Y el dato de la
ronda 89 dice que ese número está mal:

| pool consultado | selección | consenso | verificación | tokens |
| ---: | ---: | ---: | ---: | ---: |
| 1 célula | 59 | — | — | — |
| **2 células** | **63** | **63** | **63** | **8 615** |
| 3 células | 61 | — | — | — |
| 6 células | 60 | 46 | 53 | 33 854 |

**Consultar 2 acierta más que consultar 3 y que consultar 6.** La constante no solo no está medida:
está equivocada.

## La decisión

### R139 · La latencia se mide con 5 repeticiones y se publica el rango

1. **5 repeticiones como mínimo**; se publica **la mediana y el rango**, nunca la mejor ni la última.
2. **`--warmup 3` obligatorio** (R47).
3. **La Δ mínima detectable se calcula y se publica** con el rango medido: si el rango es del 13 %,
   la Δ mínima de un `p50` de 2 000 ms es **260 ms**.
4. **No se afirma una mejora de latencia por debajo de la Δ mínima detectable.** Se escribe
   **`no medible`**.

### R140 · El tamaño de la consulta lo decide el tejido

1. La política es una **función declarada** (`consulta_adaptativa(tarea) -> k`), no una constante, y
   vive junto a la medición.
2. Declara **su señal** (dificultad estimada, acuerdo entre las dos primeras, longitud del enunciado)
   y **su tabla `k | resueltas | tokens`**.
3. **El pool sigue teniendo 6 células.** Las no consultadas quedan con rol `Reserve` y **siguen
   contando para la suma** (R82): el tejido las contiene, no las consulta.
4. **La ablación decide**: volver a `k = 3` fijo tiene que **degradar**. Si no degrada, la
   adaptatividad no aporta y se falsa con tabla.

## Por qué el pool de 6 no se reduce a 2 en la configuración

Reducir el pool a dos células movería `nodos_fisicos`, `interfaces_de_primera` y la suma que sostiene
la premisa de R82. **Lo que cambia es cuántas se consultan por petición, no cuántas hay.** El pool
conserva las seis con su rol; la consulta adaptativa decide el esfuerzo.

Es la lectura del corolario de §1: **el tejido contiene las seis (suma intacta) y no tiene que
consultarlas todas en cada petición (coordinación).**

## Verificación

- `examples/latencia-v90.json` con `corridas: [5 valores]`, `mediana`, `rango_pct`, `delta_minima_ms`.
- `examples/consulta-adaptativa-v90.json` con la tabla por `k`, la señal y la ablación.
- `check-rules.py --solo-latencia-rango` y `--solo-consulta-adaptativa`.
- **Autoprueba:** un artefacto con una sola corrida, o sin `delta_minima_ms`, pone el check en rojo.

## Lo que este ADR NO decide

No fija **qué señal** usa la consulta adaptativa. Eso es el T41, y se elige **una** antes de medir,
con su porqué escrito. Si la ablación no degrada, este ADR no se enmienda: se falsa R140 con tabla.
