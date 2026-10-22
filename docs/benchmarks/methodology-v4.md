# Metodología de medida v4: qué comparar y cómo no engañarse

> Esta metodología describe **cómo medir** la mejora de v4 sobre v3. Las cifras que
> aparecen como **[medido]** son reproducibles hoy; las que aparecen como **[pendiente]**
> requieren hardware o campañas que no se han ejecutado. La distinción no es retórica: un
> documento de benchmarks que mezcla ambas es un documento de marketing.

## 1. Qué se mide

| Magnitud | Unidad | Por qué importa |
| --- | --- | --- |
| Latencia p50 / p95 / p99 por token | ms | p50 engaña: el clúster se juzga por la cola |
| Throughput sostenible | tok/s | lo que aguanta sin divergir |
| Tiempo de failover | ms | cuánto se degrada el servicio cuando cae un nodo |
| Tráfico entre nodos por token | bytes | distingue MoE (0) de pipeline (>0) |
| Utilización por etapa | ρ | si alguna etapa supera 1.0, la latencia diverge |
| Memoria por nodo | bytes | el coste real de replicar el tronco |

**La regla que ordena todo:** un benchmark que sólo publica p50 no está midiendo un
clúster, está midiendo una máquina. La cola es donde aparece el comportamiento distribuido.

## 2. v3 frente a v4, magnitud a magnitud

### 2.1 Latencia de red

| | v3 | v4 | Cómo se mide |
| --- | --- | --- | --- |
| Transporte | gRPC sobre HTTP/2 | `TransportEngine` con TCP + sonda RDMA | `transport::tests` (loopback) |
| Framing | Protobuf por mensaje | `u32` BE + payload crudo | `round_trip_preserves_bytes` |
| Coste por salto en el planificador | no modelado | `PlanOptions::hop_ms` | `network_hops_cost_proportionally` |

**[medido]** el framing: ida y vuelta de 1 KiB en loopback, con contadores de bytes y
tramas. **[pendiente]** el RTT real LAN y la comparación con gRPC: requiere dos máquinas y
un arnés de captura.

Lo que **no** se puede afirmar: que v4 tenga menos latencia de red que v3 en producción. El
motor TCP es más ligero que gRPC por mensaje, pero el plano de datos sigue hablando gRPC.
La mejora está en el *planificador* (modela el coste de red) y en la *abstracción* (cambiar
de transporte no toca la lógica), no en un número de milisegundos medido.

### 2.2 Partición

| | v3 | v4 |
| --- | --- | --- |
| Unidad | capa completa | capa, cabeza de atención o sub-bloque FFN |
| Selección | reparto ponderado fijo | mínimo coste entre 3 granularidades |
| Estabilidad | no comprobada | `lyapunov_stability_check` con margen 0.95 |

**[medido]** con la topología de ejemplo (12 capas, 3 nodos de 7.32 / 2.76 / 0.96
capas-equivalentes de capacidad):

| Granularidad | Capas colocadas | Desbordamiento | Latencia estimada |
| --- | --- | --- | --- |
| `layer` | 9.0 | 3.0 capas → 120 ms | ~165 ms |
| `attention` | 11.04 | ~1.0 capa → 40 ms | ~44 ms |

La relación 165/44 ≈ **3.7×** sale del modelo de coste, no de una medición de reloj. Es una
predicción del planificador, y debe contrastarse con `cargo run -p hecate_node -- bench`
antes de publicarla como mejora real.

**[pendiente]** la comparación de extremo a extremo con un modelo real (LLaMA-7B) en dos
nodos físicos. Es el criterio de aceptación de la semana 2 del plan y **no está cumplido**:
falta hardware con capacidad para el modelo.

### 2.3 MoE

**[medido]** OLMoE sobre la topología de ejemplo:

```text
covered_experts: 1024/1024     balanced: true (342/341/341)
per_token_cross_node_traffic_bytes: 0
session_histogram: {gpu: 67, laptop: 68, mini: 65} de 200
peak_memory_utilization: 0.17
```

**[medido]** Mixtral en dos nodos domésticos: rechazado por capacidad, con el motivo
(`384 GB de expertos`). Un planificador que dice "no cabe" es más útil que uno que genera
un plan que revienta.

**[pendiente]** cargar un MoE real en dos nodos y verificar con captura de red que no hay
tráfico de inferencia. Hoy el cero es una invariante del plan, no una observación de red.

### 2.4 Crecimiento

**[medido]** `grow_depth` sobre un sustrato congelado: la pérdida baja, el 90 %+ de los
parámetros no se entrena, y el test verifica que **sólo** la capa nueva conserva
`requires_grad`.

**[medido]** `merge_with_nash` con pérdidas 0.05 y 5.0: el resultado queda más cerca del
adaptador bueno que del punto medio que daría FedAvg.

**[pendiente]** la mejora en una tarea de razonamiento real, que es el criterio de la semana
5. La tarea sintética demuestra el mecanismo, no la utilidad.

### 2.5 Decisión (JEV)

**[medido]** contra un servidor local: elección válida respetada, opción inexistente
descartada, timeout < 350 ms con `timeout = 50 ms`, endpoint inalcanzable degradado.

**[pendiente]** todo lo que implique el servicio real: precisión de ruta, latencia p50/p95
de decisión, y comparación con el router determinista.

## 3. Plantilla de publicación

```markdown
## Entorno
CPU: <modelo> (<n> hilos)   GPU: <modelo> (<n> GB)   Red: <tipo>
Rust: <versión>   Python: <versión>   Modelo: <nombre> <cuantización>

## Latencia por token (n = 1000 peticiones)
| Etapas | p50 | p95 | p99 | tok/s |
|---|---|---|---|---|
| 2 | | | | |
| 3 | | | | |

## Failover
| Escenario | Tiempo hasta primera respuesta correcta |
|---|---|
| caída del nodo de cola | |
| caída del nodo de cabeza | |

## Tráfico entre nodos
| Paradigma | bytes/token (captura) |
|---|---|
| pipeline denso | |
| MoE replicado | 0 (esperado) |
```

## 4. Cómo no engañarse

1. **Tres repeticiones como mínimo, y publicar la dispersión.** Un número sin varianza no
   es un resultado, es una anécdota.
2. **Calentar antes de medir.** El primer token paga compilación de kernels, apertura de
   conexiones y carga de pesos.
3. **Separar control y datos.** `bench --mock` mide el plano de control; `--data-plane`
   incluye el salto real. Mezclarlos atribuye al diseño lo que es coste de serialización.
4. **No comparar con una configuración por defecto distinta.** Si v3 usaba 16 hilos y v4
   seis, la mejora es del cambio de hilos.
5. **Publicar los rechazos.** "Mixtral no cabe en dos nodos" es un resultado. Ocultarlo
   convierte el benchmark en un folleto.

## 5. Estado real de la campaña

| Semana | Entregable | Estado |
| --- | --- | --- |
| 1 | Transporte con abstracción | ✅ TCP completo + sonda RDMA · ❌ motor RoCEv2 |
| 2 | Partición de grano fino | ✅ planificador · ❌ medida end-to-end con LLaMA-7B |
| 3 | MoE sin tráfico entre nodos | ✅ planificador · ❌ captura de red |
| 4 | JEV como orquestador | ✅ cliente + degradación · ❌ contraste con el servicio real |
| 5 | Crecimiento modular | ✅ mecanismo medido en tarea sintética · ❌ tarea de razonamiento |
| 6 | Benchmarks v3–v4 | ❌ no iniciada (depende de las anteriores) |

Esta tabla es la parte más importante del documento. Un plan de seis semanas con seis
semanas verdes sería la señal de que no se está midiendo nada.
