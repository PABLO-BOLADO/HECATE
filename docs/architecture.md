# Arquitectura de HECATE

Documento de referencia del diseño híbrido: qué vive en Rust, qué vive en Python, dónde
está la frontera y qué garantías ofrece cada capa.

HECATE es un **enjambre neuronal**: varias copias completas del modelo conviven a la vez
(Pilar A), el hardware nuevo se integra sin reiniciar (Pilar B) y las IAs locales ceden su
conocimiento mediante adaptadores fusionados (Pilar C). El protocolo de crecimiento se
detalla en [`growth-protocol.md`](growth-protocol.md).


## 1. Vista de componentes

```mermaid
flowchart TD
    subgraph Control["Plano de control · Rust + Tokio (`crates/`)"]
        D[mesh-discovery<br/>mDNS + NodeRegistry] --> S[mesh-scheduler<br/>CapacityWeights + ShardingPlan]
        S --> RT[mesh-router<br/>best_chain + failover]
        RT --> O[mesh-orchestrator<br/>Cluster::start/monitor/rewire]
        O --> W[mesh-worker<br/>PeerPool + handle_forward]
        N[hecate-node CLI] -.-> O
        N -.-> W
    end

    subgraph Proto["Contrato · proto/hecate/mesh/v1/dataplane.proto"]
        PB[["service DataPlane<br/>Describe · Health · Forward"]]
    end

    subgraph Data["Plano de datos · Python + PyTorch (`src/hecate/`)"]
        T[ncm_tokenizer<br/>VQ-VAE residual] --> SVC[dataplane.service<br/>DataPlaneService]
        F[ncm_transformer<br/>NcmLayerFragment] --> SVC
        SVC --> GRPC[dataplane.server<br/>grpc.server + workers]
    end

    W ==>|"gRPC Forward"| PB
    PB ==> GRPC
    GRPC -.->|"Describe al arrancar"| W
```

- **Plano de control**: no mueve activaciones por sí mismo; decide *quién* ejecuta *qué*,
  mantiene el pool de sockets y reenvía. Escrito en Rust con Tokio, sin `unsafe`.
- **Contrato**: un `.proto` genera los stubs de ambos lados. Es la única fuente de verdad
  de los mensajes; ningún stub se edita a mano.
- **Plano de datos**: solo hace matemáticas de tensor. No conoce la topología del clúster
  ni el estado de salud de nadie.

Separar así permite probar el reparto (Rust, sin sockets) y el transporte (Rust, con
`--mock`) sin tocar PyTorch, y probar el modelo (Python, sin red) sin levantar un clúster.

## 2. Flujo de una petición

```mermaid
sequenceDiagram
    participant C as Cliente
    participant A as worker Rust A (capas 0-6)
    participant PA as DataPlane A (gRPC)
    participant B as worker Rust B (capas 7-9)
    participant PB as DataPlane B (gRPC)
    participant N as worker Rust N (capas 10-11)
    participant O as Orchestrator

    C->>A: forward(activaciones, next_layer=0)
    activate A
    A->>PA: Forward(layer_start=0, bytes)
    PA-->>A: ForwardResponse(layer_end=6, bytes, compute_ms)
    A->>B: forward(activaciones, next_layer=7)
    activate B
    B->>PB: Forward(layer_start=7, bytes)
    PB-->>B: ForwardResponse(layer_end=9, bytes)
    B->>N: forward(activaciones, next_layer=10)
    activate N
    N-->>B: forward_result(trace=[...])
    deactivate N
    B-->>A: forward_result
    deactivate B
    A-->>C: forward_result (trace=[A,B,N])
    deactivate A
    O->>A: Health (cada health_interval)
    O->>B: Health
    O->>N: Health
```

El resultado se propaga **sin transformación**: el último nodo responde y los intermedios
devuelven la misma cabecera añadiendo su latencia. `trace` acumula el recorrido, lo que
hace trivial verificar en los tests qué nodos han participado.

## 3. Mapa de módulos

### Plano de control (Rust)

| Crate | Símbolos públicos | Notas |
| --- | --- | --- |
| `crates/mesh-proto` | `v1::{DataPlaneClient, DataPlaneServer, ForwardRequest, ...}`, `ActivationBuffer`, `encode_activations`, `deterministic_activations` | Generado desde el `.proto` + helpers de validación de activaciones. |
| `crates/mesh-scheduler` | `CapacityWeights`, `NodeCapacity`, `LayerRange`, `ShardingPlan`, `PlanSummary`, `AssignOptions`, `assign_layers`, `merge_ranges`, `rebalance` | Funciones puras; sin E/S. |
| `crates/mesh-router` | `NodeState`, `NodeStates`, `RoutingRequest`, `Route`, `RouteWeights`, `score_route`, `failover`, `RoutingTrace` | Determinista: mismos estados → misma ruta. DP sobre fronteras de fragmento. |
| `crates/mesh-discovery` | `DiscoveredNode`, `NodeRegistry`, `MdnsDiscovery`, `node_from_service` | `mdns-sd` 0.21; semillas estáticas como alternativa. |
| `crates/mesh-worker` | `Worker`, `WorkerConfig`, `WorkerState`, `WorkerClient`, `PeerPool`, `DataPlane`, `HopHeader`, `Frame` | Bucle de red + conversión a gRPC. |
| `crates/mesh-orchestrator` | `Cluster`, `ClusterConfig`, `ClusterStatus`, `ClusterEvent`, `ClusterError` | Despliegue, monitor, failover, `monitor_loop`. |
| `crates/hecate-node` | CLI | `serve`, `orchestrate`, `plan`, `probe`, `bench`. |

### Plano de datos (Python)

| Ruta | Símbolos públicos | Notas |
| --- | --- | --- |
| `src/hecate/ncm_transformer/layer_fragment.py` | `FragmentConfig`, `NcmLayerFragment`, `NcmBlock`, `RMSNorm` | Transformer real en PyTorch: SDPA causal, SwiGLU, RMSNorm. Parámetros congelados. |
| `src/hecate/ncm_tokenizer/tokenizer_wrapper.py` | `TokenizerConfig`, `VectorQuantizer`, `NcmTokenizer` | Cuantización residual de varias etapas, entrenamiento por EMA. |
| `src/hecate/dataplane/service.py` | `DataPlaneService`, `PlaneSettings`, `decode_activations`, `encode_activations`, `build_fragments` | Implementa los tres RPC del contrato. |
| `src/hecate/dataplane/server.py` | `serve`, `serve_in_background`, `build_server`, `parse_layers`, `main` | `grpc.server` con límites de mensaje y keepalive. |
| `src/hecate/mesh/v1/` | Stubs generados | Regenerados por `scripts/gen-proto.sh`. |

## 4. Protocolo de red

Hay **dos** protocolos en juego, deliberadamente distintos.

### 4.1 Salto worker → worker (TCP crudo, Rust)

Cada mensaje ocupa una trama:

```text
+----------------+----------------+------------------+---------------------+
| uint32 BE      | uint32 BE      | JSON (UTF-8)     | payload binario     |
| longitud total | longitud cabec. | cabecera        | float32 LE          |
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
  Cuesta ~60 bytes y evita el *codegen* de un segundo contrato binario.
- **Binario para las activaciones**: `float32` little-endian, el mismo orden que usa el
  contrato gRPC; no hay byte-swap en la frontera con Rust ni con NumPy.
- **Límite de 64 MiB por trama y 8 KiB de cabecera**: corta mensajes corruptos antes de
  reservar memoria.
- **`next_layer`**: imprescindible cuando un nodo tiene varios fragmentos (tramo primario
  - réplica de cabeza); sin él, la réplica no sabría qué bloque ejecutar.

### 4.2 Worker → DataPlane (gRPC/HTTP-2)

Los detalles están en `proto/hecate/mesh/v1/dataplane.proto`:

- `activations` es `bytes` `f32` LE crudo, no `repeated float`: el varint de protobuf
  triplicaría el tamaño en la red.
- `ForwardRequest.layer_start` debe ser el inicio exacto de un fragmento: un fragmento se
  ejecuta completo (`FAILED_PRECONDITION` en caso contrario).
- `ForwardResponse.layer_end` dice al worker por dónde continuar.
- `Describe` y `Health` quedan fuera de la ruta crítica.

## 5. Concurrencia

### 5.1 Plano de control (Tokio)

- Cada nodo es un `Worker` que escucha con `TcpListener` y lanza **una tarea Tokio por
  conexión**; no hay hilo por cliente ni bloqueo.
- El `PeerPool` guarda hasta 32 conexiones ociosas **por par**, con `TCP_NODELAY`.
- El contador de peticiones en vuelo y el EWMA de latencia viven bajo un `Mutex` pequeño;
  la medición no toma el lock durante el trabajo.
- `serve_with_shutdown` permite parar el nodo con una señal sin matar el proceso.
- El `Cluster` del orquestador arranca todos los workers con `DEFAULT_BASE_PORT = 0`
  (puertos efímeros): dos clústeres pueden convivir y los tests son deterministas.

La carga reportada combina concurrencia y latencia relativa:

```text
load = min(1, in_flight / max_concurrent)          (worker)
load = EWMA de la duración del Forward              (plano de datos)
```

### 5.2 Plano de datos (Python)

- `grpc.server` con `ThreadPoolExecutor(max_workers=8)`.
- Contadores protegidos por `threading.Lock`; el EWMA usa `EWMA_ALPHA = 0.3`.
- `Forward` decodifica con `torch.frombuffer` (sin copia) y ejecuta el fragmento bajo
  `@torch.no_grad()`.
- `max_workers` es el techo de paralelismo del proceso: con tensores densos la cola crece
  antes que el throughput (ver README §3.2). El límite real de un despliegue con GPU lo
  pone la GPU, no el servidor gRPC.

## 6. Despliegue

```mermaid
flowchart LR
    subgraph Host1["portátil · worker :17010"]
        W1[worker Rust] --> P1[dataplane :50051]
    end
    subgraph Host2["mini-PC · worker :17011"]
        W2[worker Rust] --> P2[dataplane :50052]
    end
    subgraph Host3["sobremesa · worker :17012"]
        W3[worker Rust] --> P3[dataplane :50053]
    end
    W1 --> W2 --> W3
    O[orchestrator] -.-> W1
    O -.-> W2
    O -.-> W3
```

Dos configuraciones válidas:

| Configuración | Cuándo | Cómo |
| --- | --- | --- |
| **Plano de datos compartido** | Validar el control con un único PyTorch. | `shared_data_plane: "http://host:50051"` en la topología. |
| **Plano de datos por nodo** | Despliegue real, cada nodo con su GPU. | `data_plane: {"gpu": "http://...", "mini": "http://..."}`. |

El orquestador solo necesita alcanzar los puertos de los workers; los workers necesitan
alcanzar su propio plano de datos.

## 7. Modos de fallo

| Fallo | Detección | Respuesta |
| --- | --- | --- |
| Nodo caído con réplica de sus capas | `Health` falla `failure_threshold` veces (`monitor_once`) | `failover()` empalma la réplica y se reescribe la tabla `{next_layer: addr}`. |
| Nodo caído sin réplica | Igual | Redistribución entre supervivientes + modelo `ncm-tiny` (`state = degraded`). |
| Todos los nodos caídos | Igual | `state = failed`; `Cluster::forward` devuelve `ClusterError`. |
| Plano de datos de un nodo caído | `describe()`/`forward()` fallan con `Transport` | El nodo se marca no saludable y el monitor lo trata como caído. |
| Activaciones con dimensión errónea | `ActivationBuffer::validate` (Rust) y `decode_activations` (Python) | `INVALID_ARGUMENT` antes de tocar un tensor. |
| `layer_start` que no es inicio de fragmento | `DataPlaneService.Forward` | `FAILED_PRECONDITION` con la lista de inicios disponibles. |
| Mensaje corrupto o gigante | Validación de trama | Conexión cerrada con `op="error"`; el cliente recibe `WorkerError::Header`/`FrameTooLarge`. |
| Nodo saturado (carga alta) | `Health.load` | El router lo evita si hay alternativa más barata. |

## 8. Puntos de extensión

- **Contrato**: añadir un RPC (`BatchForward`, `Tokenize`) es editar el `.proto` y
  regenerar; `verify.sh` detecta si alguien olvida regenerar.
- **Transporte control**: sustituir el framing TCP por QUIC o `io_uring` sin tocar
  scheduler, router ni plano de datos: la frontera es `Frame` + `HopHeader`.
- **Modelo**: cambiar `NcmLayerFragment` por un transformer real de Hugging Face manteniendo
  `forward(activaciones) -> activaciones`; el worker no se entera.
- **Redundancia**: replicar tramos intermedios, no solo la cabeza (el mapa ya es
  `layer → [nodos]`).
- **Descubrimiento**: sustituir mDNS por un registro estático, YAML o Consul; el
  `NodeRegistry` es la única superficie.

## 9. Qué no hace (y por qué)

- No entrena modelos: es un plano de ejecución. El tokenizador sí ajusta su libro de
  códigos por EMA, que es barato y local.
- No balancea con colas reales: `max_concurrent` y `load` son aproximaciones para el
  router, no un *load balancer*.
- No garantiza orden entre peticiones concurrentes: cada una lleva `request_id` y su
  propia tarea.
- No persiste estado en el plano de control: el plan se recalcula al arrancar y en cada
  `rewire`.