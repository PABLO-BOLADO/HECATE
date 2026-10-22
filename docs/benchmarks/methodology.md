# Metodología de benchmarks

## 1. Objetivo

Comparar configuraciones de HECATE de forma reproducible y honesta: mismas
activaciones, mismo hardware, mismo código, y siempre contra la línea base de **un solo
nodo ejecutando todas las capas** (que es la referencia a batir en latencia, nunca en
capacidad).

## 2. Métricas

| Métrica | Definición | Cómo se mide |
| --- | --- | --- |
| **TTFT** | Tiempo desde el envío hasta la primera activación de salida. | `time.perf_counter()` antes de `orchestrator.forward()` y en la respuesta. |
| **Latencia total** | Tiempo de una petición completa extremo a extremo. | `header["total_latency_ms"]` de la respuesta del último nodo. |
| **Latencia por etapa** | Tiempo de cómputo de cada nodo. | `health_check()["latency_ms"]` (EWMA) tras calentar. |
| **Throughput** | Peticiones completadas por segundo con concurrencia fija. | N peticiones concurrentes en `ThreadPoolExecutor`, contar `/tiempo`. |
| **Coste de red** | Diferencia entre latencia total y suma de etapas. | `total − Σ etapas`; aísla saltos, serialización y colas. |
| **Tiempo de failover** | Desde matar un nodo hasta `status()["state"]` estable. | Bucle de `monitor_once()` con marca de tiempo; con el monitor real, `health_interval × failure_threshold`. |
| **Cobertura de capas** | Capas ejecutadas / capas totales. | `route` + `trace` de la respuesta. |
| **Fidelidad** | Diferencia frente a ejecución local del mismo pipeline. | `max | distribuida − local | ` con `pytest.approx(rel=1e-5)`. |

## 3. Hardware de referencia

Cualquier resultado debe declarar esta tabla (valores del equipo de desarrollo del
proyecto como ejemplo):

| Rol | Equipo | CPU | RAM | GPU/NPU | Red |
| --- | --- | --- | --- | --- | --- |
| Nodo A (cabeza) | portátil | 16 hilos | 64 GB DDR5 | 6 GB VRAM | 1 GbE |
| Nodo B | mini-PC | 8 hilos | 16 GB | NPU 8 TOPS | 1 GbE |
| Nodo C (cola) | sobremesa | 12 hilos | 64 GB | integrada | 1 GbE |

Registrar también: versión de Python, commit exacto (`git rev-parse HEAD`), sistema
operativo y si el enlace es directo o pasa por switch.

## 4. Procedimiento

```mermaid
flowchart LR
    A[Fijar commit + hardware] --> B[Calentar 10 peticiones]
    B --> C[Línea base: 1 nodo, todas las capas]
    C --> D[Configuración: N nodos, plan X]
    D --> E[Repetir 30 peticiones]
    E --> F[Calcular mediana y p95]
    F --> G[Verificar fidelidad vs local]
    G --> H[Publicar tabla + comando reproducible]
```

1. **Fijar el entorno**: commit, versiones, topología, si hay WiFi (descartar).
2. **Calentar**: 10 peticiones descartadas; los EWMA y las cachés de página engañan.
3. **Línea base**: un worker con todas las capas (`plan` de un solo nodo).
4. **Medir**: 30 repeticiones por configuración, misma entrada (`activations()` de los
   tests, tamaño fijo).
5. **Resumir**: mediana y p95 (no media: la cola importa más que el centro).
6. **Fidelidad**: comparar la salida distribuida con la local; si difiere más de 1e-5, el
   resultado del benchmark no es válido.
7. **Repetir en frío** (reinicio de workers) para detectar efectos de caché.

### Script de referencia

La medición es parte del binario: `hecate-node bench` arranca un clúster real (nodos en
Tokio y, si se le da `--data-plane`, un plano de datos gRPC), calienta, mide y emite JSON.

```bash
# 1. Control aislado: plano de datos simulado en Rust (no hay PyTorch en la medida)
cargo build --release
./target/release/hecate-node bench --mock \
  --nodes 3 --layers 12 --tokens 8 --d-model 24 \
  --requests 400 --concurrency 1,4,8,32 --json

# 2. Pipeline híbrido real: el worker llama por gRPC al plano de datos en Python
python -m hecate.dataplane --listen 127.0.0.1:50051 --layers 0-5,6-9,10-11 &
./target/release/hecate-node bench --data-plane http://127.0.0.1:50051 \
  --nodes 3 --layers 12 --tokens 8 --d-model 24 \
  --requests 400 --concurrency 1,4,8,32 --json

# 3. Estado del plano de datos antes y después (sanity check)
./target/release/hecate-node probe --data-plane http://127.0.0.1:50051
```

El JSON incluye `nodes`, `concurrency`, `requests`, `data_plane`, `p50_ms`, `p95_ms`,
`p99_ms`, `mean_ms`, `throughput_rps` y `errors`. **`errors` debe ser 0**: una medida con
errores no es una medida.

Diferencias metodológicas con un bench en proceso:

- **Calentamiento**: 10 peticiones descartadas.
- **Reparto**: las peticiones se dividen entre `concurrency` tareas Tokio; el reparto es
  exacto (`base + 1` para las primeras).
- **Percentiles**: `p50/p95/p99` por índice redondeado sobre la muestra ordenada.
- **Puertos efímeros**: `DEFAULT_BASE_PORT = 0`, así dos benches pueden convivir.
- **Dos medidas separadas**: `--mock` mide el plano de control puro; `--data-plane` mide
  la suma. Restar la primera de la segunda da el coste del plano de datos. Publicar solo
  una de las dos oculta información.

## 4.bis Medir el enjambre (no solo el pipeline)

Un enjambre tiene dos magnitudes propias que un bench de pipeline no captura: **cuántas
réplicas por capa hay** y **cuánto tarda una decisión de crecimiento**. Ambas se miden sin
red con `swarm-sim`.

```bash
# Réplicas por capa según pipelines objetivo
./target/release/hecate-node swarm --topology examples/swarm.json

# Ciclo de vida completo: caída + llegada, con estado tras cada paso
./target/release/hecate-node swarm-sim \\
  --topology examples/swarm.json --kill gpu --pipelines 2
```

Plantilla de publicación para el enjambre:

```markdown
| Pipelines pedidos | Construidos | Réplicas mínimas | saturado |
|---|---|---|---|
| 1 | 1 | 1 | no |
| 2 | 2 | 2 | no |
| 8 | 3 | 3 | sí (faltan nodos) |
```

Y para el crecimiento:

```markdown
| Nodo | Puntuación FSENNL | Decisión | Motivo |
|---|---|---|---|
| old-tablet | -2.00 | Replicate | no sostiene un tramo nuevo |
| beast | 20.90 | ExtendDepth | capacidad para alargar |
| seer | 49.85 | AddExpert | aporta IA local con telomerasa |
```

Regla: la puntuación publicada debe ser la **recalculada** por el plano de control, no la
que anuncia el nodo. Si difieren, la del nodo está mal medida y hay que investigarlo.
## 5. Qué comparar

| Experimento | Variables | Qué debería mostrar |
| --- | --- | --- |
| **Escalado de capas** | 2, 3, 4 nodos | La latencia total crece con los saltos; la capacidad de modelo también. |
| **Heterogeneidad** | Reparto uniforme vs ponderado | El ponderado reduce la burbuja del nodo lento. |
| **Redundancia** | `replicate_head_ratio` 0 / 0.25 / 0.5 | Más réplica = más memoria usada, menos tiempo de failover. |
| **Failover** | Matar cabeza / cola | Con réplica: `healthy`; sin réplica: `degraded` con `ncm-tiny`. |
| **Carga** | 1, 4, 16, 32 peticiones concurrentes | Dónde aparece la cola y qué plano se satura primero. |
| **Transporte** | loopback vs 1 GbE vs WiFi | Cuantifica el coste de los saltos. |
| **Reparto de coste** | `--mock` vs `--data-plane` | Cuánto del total es control (Tokio) y cuánto es datos (PyTorch). |
| **`max_workers`** | 1, 4, 8, 16 en el plano de datos | Punto donde el servidor gRPC satura antes que la GPU. |

## 6. Presentación de resultados

Plantilla obligatoria para publicar resultados:

```markdown
### Configuración
- commit: <sha>
- rust: <rustc --version>, python: <versión>, OS: <os>
- nodos: <tabla de hardware>
- plan: <total_layers, assignments, head_layers>
- plano de datos: <compartido o por nodo, device, max_workers>
- pesos: <sharding y routing>

### Resultados (400 peticiones por nivel, entrada 8×24)
| Concurrencia | p50 | p95 | p99 | Throughput | Errores |
|---|---|---|---|---|---|
| control (`--mock`) 1 | | | | | 0 |
| control (`--mock`) 8 | | | | | 0 |
| híbrido (`--data-plane`) 1 | | | | | 0 |
| híbrido (`--data-plane`) 8 | | | | | 0 |

### Observaciones
- porcentaje del tiempo atribuible al plano de datos
- ...
### Reproducir
`hecate-node bench ...` (comando exacto, adjunto en la release)
```

## 7. Errores que invalidan una medición

- **Mezclar WiFi y Ethernet** en la misma tabla sin indicarlo.
- **No calentar**: la primera petición incluye importaciones y crecimiento de buffers.
- **Medir con carga de fondo** (compilaciones, sincronización de nube, antivirus).
- **Comparar configuraciones con distinto `total_layers`** o distinto `d_model`.
- **Ocultar la degradación**: un resultado en modo `degraded` debe etiquetarse como tal.
- **Reportar solo la media**: la p95 es la que rompe la experiencia de usuario.
- **Usar `time.time()`** en lugar de `time.perf_counter()` (resolución insuficiente).

## 8. Dónde se publica

Los resultados y los scripts que los generan se adjuntan a la *release* correspondiente del
repositorio. Los datasets grandes no se versionan.


