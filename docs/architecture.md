# Arquitectura de HECATE

Este documento describe cómo encajan las piezas, qué garantías ofrece cada capa y dónde
están los límites del diseño.

## 1. Vista de componentes

```mermaid
flowchart TD
    subgraph Control["Plano de control"]
        D[Discovery mDNS] --> R[NodeRegistry]
        R --> S[Scheduler ponderado]
        S --> P[ShardingPlan]
        P --> O[ClusterOrchestrator]
        RT[Cost-aware router] --> O
        O --> RW[Rewire + failover]
    end

    subgraph Data["Plano de datos"]
        W1[NodeWorker A] -->|float32 big-endian| W2[NodeWorker B]
        W2 -->|float32 big-endian| W3[NodeWorker C]
    end

    P --> W1
    RW --> W2
    RW --> W3
```

- **Plano de control**: no mueve activaciones. Calcula el plan, decide rutas y recompone
  la cadena ante fallos. Todo el control es Python puro, sin dependencias externas.
- **Plano de datos**: solo mueve números. Cada worker conoce sus fragmentos, su siguiente
  salto y nada más.

Separar ambos planos permite razonar y probar el reparto (semana 1) sin levantar un solo
socket, y probar el transporte (semana 2) sin volver a tocar el reparto.

## 2. Flujo de una petición

```mermaid
sequenceDiagram
    participant C as Cliente
    participant A as Nodo A (capas 0-6)
    participant B as Nodo B (capas 7-9)
    participant N as Nodo C (capas 10-11)
    participant O as Orquestador

    C->>A: forward(activaciones, next_layer=0)
    activate A
    A->>A: fragmento(0-6).forward(x)
    A->>B: forward(activaciones, next_layer=7)
    activate B
    B->>B: fragmento(7-9).forward(x)
    B->>N: forward(activaciones, next_layer=10)
    activate N
    N->>N: fragmento(10-11).forward(x)
    N-->>B: forward_result
    deactivate N
    B-->>A: forward_result
    deactivate B
    A-->>C: forward_result (trace=[A,B,C])
    deactivate A
    O->>A: health (cada health_interval)
    O->>B: health
    O->>N: health
```

El resultado se propaga **sin transformación**: el último nodo responde y los intermedios
devuelven la misma cabecera, añadiendo su latencia total. El campo `trace` acumula el
recorrido, lo que hace trivial verificar en los tests qué nodos han participado.

## 3. Mapa de módulos

| Ruta | Símbolos públicos | Notas |
|---|---|---|
| `src/hecate/scheduler/weighted_sharding.py` | `NodeCapacity`, `capacity_score`, `assign_layers`, `ShardingPlan`, `rebalance`, `merge_ranges` | Funciones puras; sin E/S. |
| `src/hecate/router/cost_aware_router.py` | `NodeState`, `RoutingRequest`, `Route`, `score_route`, `failover`, `route_cost` | Determinista: mismos estados → misma ruta. |
| `src/hecate/ncm_transformer/layer_fragment.py` | `FragmentConfig`, `NcmLayerFragment`, `encode_activations`, `decode_activations` | Transformer mínimo real (RMSNorm, atención causal, SwiGLU). |
| `src/hecate/ncm_tokenizer/tokenizer_wrapper.py` | `TokenizerConfig`, `VectorQuantizer`, `NcmTokenizer` | Cuantización residual de varias etapas. |
| `src/hecate/worker/node_worker.py` | `NodeWorker`, `send_message`, `recv_message`, `request` | TCP, hilo de aceptación + un hilo por conexión. |
| `src/hecate/discovery/mdns_discovery.py` | `MdnsDiscovery`, `NodeRegistry`, `DiscoveredNode` | `zeroconf` opcional; semillas estáticas como alternativa. |
| `src/hecate/orchestrator/cluster_orchestrator.py` | `ClusterOrchestrator`, `ClusterEvent` | Une scheduler + router + workers. |

## 4. Protocolo de red

Cada mensaje ocupa una trama:

```text
+----------------+----------------+------------------+---------------------+
| uint32 BE      | uint32 BE      | JSON (UTF-8)     | payload binario     |
| longitud total | longitud cabec. | cabecera        | float32 BE          |
+----------------+----------------+------------------+---------------------+
       4 B              4 B            variable            rows*cols*4 B
```

Cabecera de una petición de inferencia:

```json
{
  "op": "forward",
  "protocol": 1,
  "request_id": "abc-123",
  "rows": 8,
  "cols": 24,
  "next_layer": 7,
  "trace": ["nodo-a"]
}
```

Cabecera de respuesta:

```json
{
  "op": "forward_result",
  "protocol": 1,
  "node_id": "nodo-c",
  "rows": 8,
  "cols": 24,
  "layers": [[10, 11]],
  "last_layer": 11,
  "trace": ["nodo-a", "nodo-b", "nodo-c"],
  "load": 0.0421,
  "latency_ms": 3.117,
  "total_latency_ms": 9.884
}
```

Decisiones y motivos:

- **JSON para la cabecera**: legible con `tcpdump`/Wireshark y versionable (`protocol`).
- **Binario para las activaciones**: `float32` big-endian evita ambigüedad de extremidad y
  es el formato que cualquier tensor library convierte sin copia conceptual.
- **Límite de 64 MiB por trama**: corta mensajes corruptos antes de reservar memoria.
- **`next_layer`**: imprescindible cuando un nodo tiene varios fragmentos (tramo primario
  + réplica de cabeza); sin él, la réplica no sabría qué bloque ejecutar.

## 5. Concurrencia

- El worker abre un socket de escucha y lanza un hilo demonio por conexión.
- Un `threading.Lock` protege el contador de peticiones en vuelo y el EWMA de latencia.
- La carga reportada combina concurrencia y latencia relativa:

  `load = min(1, 0.5 · (in_flight / max_concurrent) + 0.5 · (ewma / target_latency_ms))`

- `stop()` cierra el socket, lo que desbloquea `accept()` con `OSError`, y espera a los
  hilos de conexión con *timeout*.
- El reenvío abre una conexión nueva al siguiente salto: sin estado compartido entre
  peticiones, sin HOL blocking entre clientes distintos.
- El destino del reenvío se resuelve con una **tabla por capa**
  (`set_routing_table({capa_siguiente: (host, puerto)})`). Un `next hop` único no basta
  cuando un nodo aparece dos veces en la cadena (cabeza replicada + cola).

## 6. Despliegue

```mermaid
flowchart LR
    subgraph Host1["portátil · 127.0.0.1:7010"]
        W1[NodeWorker A]
    end
    subgraph Host2["mini-PC · 127.0.0.1:7011"]
        W2[NodeWorker B]
    end
    subgraph Host3["sobremesa · 127.0.0.1:7012"]
        W3[NodeWorker C]
    end
    W1 --> W2 --> W3
```

En una LAN real cada host ejecuta su worker con su propia IP; el orquestador corre en
cualquiera de ellos (o en un cuarto equipo) y solo necesita alcanzar los puertos de los
workers. `NodeCapacity.host/port` permite fijar la dirección anunciada y usada.

## 7. Modos de fallo

| Fallo | Detección | Respuesta |
|---|---|---|
| Nodo caído con réplica de sus capas | `remote_health()` falla `failure_threshold` veces | `failover()` empalma la réplica en la ruta y se reescribe el *next hop*. |
| Nodo caído sin réplica | Igual | Redistribución entre supervivientes + modelo `ncm-tiny` (`state="degraded"`). |
| Todos los nodos caídos | Igual | `state="failed"`; `forward()` lanza `ClusterError`. |
| Activaciones con dimensión errónea | El worker valida `cols == d_model` | Respuesta `op="error"` → el cliente recibe `WorkerError`. |
| Mensaje corrupto o gigante | Validación de trama | Conexión cerrada con `op="error"`. |
| Nodo saturado (carga alta) | `health_check()` | El router lo evita si hay alternativa más barata. |

## 8. Puntos de extensión

- **Transporte**: sustituir `request()`/`_serve_connection()` por ZeroMQ o QUIC sin tocar
  scheduler ni router (el protocolo es una frontera clara).
- **Modelo**: implementar `forward()` sobre tensores reales (PyTorch/MLX) manteniendo la
  interfaz `NcmLayerFragment`; el resto del sistema no cambia.
- **Redundancia**: replicar tramos intermedios en lugar de solo la cabeza (el mapa ya es
  `layer → [nodos]`, no está limitado a la cabeza).
- **Descubrimiento**: sustituir mDNS por un registro estático, un fichero YAML o Consul.

## 9. Qué no hace (y por qué)

- No entrena modelos: es un plano de ejecución. El tokenizador sí entrena su libro de
  códigos por EMA, que es barato y local.
- No balancea por peticiones concurrentes con colas reales: `max_concurrent` es una
  aproximación para el cálculo de carga.
- No garantiza orden entre peticiones concurrentes: cada una lleva su `request_id` y su
  propia conexión.
