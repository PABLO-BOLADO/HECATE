# Halda: reparto por tiempo frente a reparto uniforme

Este documento mide lo que se puede medir del reparto de capas descrito en el
[ADR 0003](../adr/0003-halda-scheduling.md) y deja explícito lo que es una predicción.

## Qué es medido y qué es predicho

Esta distinción es la razón de que exista el documento, así que va primero.

| Dato | Naturaleza | Cómo se obtiene |
| --- | --- | --- |
| Reparto de capas por nodo | **medido** | ejecutar el planificador; es su salida |
| Tiempo de planificación (µs) | **medido** | reloj de pared alrededor de la llamada |
| Que Halda cubra el modelo sin huecos | **medido** | `HaldaPlan::covers_model`, y `proptest` |
| Que Halda nunca sea peor que uniforme | **demostrado y probado** | ver ADR 0003; `proptest` sobre 96 casos |
| **TPOT** | **predicho** | modelo de coste `ms_per_layer` × capas + cortes |

**El TPOT no se ha medido en hardware.** No hay dos máquinas accesibles, y el proyecto no
inventa latencias: `docs/benchmarks/methodology.md` explica por qué. Lo que sí se mide es la
decisión, y la decisión es lo que esta fase cambia.

## El modelo de coste, en una línea

```text
ms_por_capa(nodo) = 1,5 ms × 8,0 / throughput(nodo)
throughput(nodo)  = max(0,5 ; 4·VRAM_GB + 0,5·NPU_TOPS + 0,05·RAM_GB)
```

El `throughput` es el mismo que usa el reparto de grano fino (`node_throughput`), para que las
dos planificaciones hablen del mismo tiempo. Es un modelo de juguete sobre el perfil
**declarado** del nodo; su imprecisión afecta a los dos planificadores por igual, que es lo que
hace válida la comparación.

## Los tres perfiles

Ejecutado con `--compute-latency-ms 1.5 --jitter-ms 0.2 --rounds 9`. Las rondas son
**intercaladas**: la primera ejecuta uniforme→Halda, la segunda Halda→uniforme, y así, para que
una deriva del equipo no se cargue entera a uno de los dos. El TPOT de la tabla es la mediana de
las nueve.

| Perfil | Nodos | Uniforme | Halda | Mejora | Capas uniforme | Capas Halda |
| --- | --- | --- | --- | --- | --- | --- |
| `halda-homogeneous.json` | 3 × GPU 12 GB | 3,218 ms | **3,218 ms** | **1,00×** | 11 / 11 / 10 | 11 / 11 / 10 |
| `halda-gpu-cpu.json` | RTX 3080 + CPU-only | 60,320 ms | **8,653 ms** | **6,97×** | 16 / 16 | 30 / 2 |
| `halda-heterogeneous.json` | torre + portátil + tablet | 240,640 ms | **24,640 ms** | **9,77×** | 11 / 11 / 10 | 24 / 7 / 1 |

Tres lecturas de la tabla, en orden de importancia:

1. **El caso homogéneo no empeora.** Ratio exactamente 1,00 y plan idéntico capa a capa. Un
   planificador "listo" que estropea el caso fácil es peor que no tenerlo; por eso el test
   `equal_nodes_receive_equal_layers` lo fija.
2. **El nodo sin acelerador deja de arrastrar.** En `gpu-cpu` recibe 2 capas en vez de 16, y el
   TPOT predicho cae a la séptima parte.
3. **La mejora crece con la heterogeneidad**, que es exactamente lo que dice la fórmula: cuanto
   mayor es `c_max / c_min`, más se gana igualando etapas.

Tiempo de planificación medido: **0,6–0,9 µs** por plan en la peor de las nueve rondas. El
reparto no es un cuello de botella; se puede recalcular en cada cambio de topología sin pensarlo.

## Reproducirlo

```bash
cargo run --release -p hecate_node -- halda \
    --topology examples/halda-heterogeneous.json \
    --compute-latency-ms 1.5 --jitter-ms 0.2 --rounds 9
```

La salida es JSON con los dos planes completos, sus pipelines y la mejora. Cada ejecución
imprime `"tpot": "predicho por el modelo de coste, no medido en hardware"` en la propia salida:
un número que viaja solo por un `jq` no debe poder confundirse con una medición.

## Lo que este benchmark no demuestra

- **No demuestra que el TPOT real baje 9,77×.** Demuestra que el plan cambia y que, bajo el
  mismo modelo de coste, el plan nuevo predice menos latencia.
- **No mide el efecto de la red.** `--jitter-ms 0.2` es un valor declarado, no un RTT medido
  entre las tres máquinas. Con red real habría que medir la dispersión por nodo.
- **No sustituye a `plan_fine_grained`.** Halda reparte capas enteras; partir una capa en
  atención y FFN es otro problema, con su propio documento.
