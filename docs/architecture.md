# Arquitectura de HECATE

## 0. The tissue: what a node does today when it is asked

*Written 2026-11-19. Sections 1 to 9 below describe the layer pipeline of October 2026 —the
worker plane, which is still in the tree— in the words and the paths of that date. This section
is the architecture of the product as it runs now. The objective it serves is in
[`vision.md`](vision.md); the state of each milestone in
[ADR 0273](adr/0273-the-project-is-measured-by-what-the-binary-does.md).*

### 0.1 The pieces

| piece | what it is | where |
| --- | --- | --- |
| **cell** | one `hecate-node` process and the engine it speaks to. `hecate-node up` reads the machine, picks a model that fits, starts the engine and serves | `crates/core/hecate-node/src/up.rs` |
| **engine** | what runs the model: `llama-server` for a text or a vision model, the handlers sidecar (Python) for a segmentation, concept or action model, an HTTPS API for a remote cell. The node speaks HTTP to all three through one trait | `crates/core/mesh-worker-net/src/backend/` |
| **door** | the ingress of a node: the standard chat API (`/v1/chat/completions`, `/v1/models`), the contract between nodes (`/v1/completions`), `/health`, `/v1/gossip` | `crates/core/hecate-node/src/ingress.rs`, `chat.rs` |
| **rules of the tissue** | pure functions: who is recruited, when two answers are the same, when an answer is settled, who composes, who is deferred to | `crates/core/mesh-router/src/tissue.rs` |
| **tissue path** | the part that needs the network: asks the cells, applies the rules, writes the report, keeps the ledger | `crates/core/hecate-node/src/ingress/tissue_path.rs` |
| **registry** | the cells this node knows: seeds, announcements (gossip, mDNS) | `crates/core/mesh-discovery/` |
| **terminal** | `ask`, `tissue`: a client of the door | `crates/core/hecate-node/src/ask.rs` |

There is no central node. Every cell has the same door and runs the same path; the cell that
receives a question is the one that recruits for it.

### 0.2 What a cell says of itself

A cell declares four things, and they travel in its announcement and in its `/health`:

- its **name** and its **model** —a seed is an address, and the cell at it is asked for both—;
- its **role**: `multipotential`, `specialist:<niche>` or `reserve`;
- what it **reads** besides text (`vision`) and what it **answers** when that is not text
  (`mask`, `vector`, `action`). A handler cell declares these by the type of its model.

What the tissue *learns* of a cell is separate from what the cell declares: a request that
carries the right answer (`referencia`) is compared with what each cell proposed, per node,
model and niche. Nothing else moves a cell's competence. It is kept between runs, and it travels:
every cell reads what the cells it can reach have learnt and keeps the better-informed record,
so the tissue knows its cells whichever door it is asked through.

### 0.3 A request, step by step

```mermaid
flowchart TD
    Q["question at any node<br/>(model: hecate)"] --> R{"recruit<br/>role · reads · answers · floor"}
    R -->|"busy: one cell, in turn"| ONE["one cell proposes"]
    R -->|"otherwise"| ALL["every recruited cell proposes, at once"]
    ONE -->|"its engine doubts"| ALL
    ONE -->|"sure"| A
    ALL --> F{"a cell failed?"}
    F -->|yes| RES["reserve replaces it"] --> G
    F -->|no| G{"same answer?"}
    G -->|"all"| A["answer + report"]
    G -->|"two model families behind one, fewer behind any other"| A
    G -->|"not settled"| RV["reserve is called, once"] --> C{"mode"}
    C -->|choose| CH["defer to the cell that was right most often"] --> A
    C -->|synthesize| SY["best-placed cell works it out with every proposal in front of it"] --> A
```

1. **Recruit.** Cells that cannot read what the request carries, or do not produce the kind of
   answer it wants, are left out first. Then roles: a specialist proposes inside its niche, a
   multipotential cell anywhere, a reserve cell waits. Nothing caps the number; `--tissue-width`
   is a budget.
2. **Propose.** The recruited cells are asked at once, each for its own answer. A forwarded
   request carries a hop count, so a cell that is asked does not start a tissue of its own.
   The tissue stops waiting when the cells still to answer could not change which answer is
   taken: it answers at the pace of the cells that decide, not of the slowest.
3. **Agree.** Two answers are the same when they reduce to the same words, conclude with the same
   number, or one is found whole in the other. An answer backed by two model families, with fewer
   behind any other, is taken as it is.
4. **Settle what is not agreed.** The reserve is called, once. Then the tissue defers to the cell
   with the best checked record (`choose`) or lets the best-placed cell compose with every
   working in front of it (`synthesize`). A mask or a vector is never composed.
5. **Report.** The reply says who proposed, how the answers grouped, how many independent voices
   stand behind each, who was left out and why, and what it cost in generations.

A request that names a model instead of `hecate` skips all of this: it is served by a cell that
has that model, wherever it is.

### 0.4 The contract between nodes

JSON over HTTP, versioned by what a request carries: version 1 is text, 2 adds `images`, 3 adds
`wants` (the kind of answer). A node refuses a version above its own, and lists the fields it did
not know in a request of a version it speaks. A request of an older shape is byte for byte what
it was: each new field is absent unless used.

Cells keep the connection between them open and reuse it: a request to a peer that answered
in the last seconds goes straight out on a connection that is already there.

A tissue has one token. Every route asks for it except a `/health` that says only `alive`; every
cell presents it to its peers. TLS between cells is available and off by default.

### 0.5 What is outside this picture

- **The worker plane** (sections 1 to 9): layer pipelines over raw TCP and gRPC, growth,
  telomerase. Built in earlier phases, tested, not on the path of a question asked today.
- **The cell bus** (`cableado.rs`) counts five coordination layers inside one process and does
  not travel between nodes. What does travel is what the tissue path itself needs: proposals,
  the announcement of each cell, and what was learnt of the cells.
- **The judge** scores an answer without a reference outside its own bank. The tissue does not
  read that score; the single-model router still does.
- **Token streaming across cells**: a cell that generates for its own caller sends each piece
  as the engine writes it. An answer that another cell serves, or that several cells proposed,
  arrives whole.
- Nothing here has run across two machines.

---

Documento de referencia del enjambre: qué vive en Rust, qué vive en Python, dónde está la
frontera y qué garantías ofrece cada capa.

HECATE es un **enjambre neuronal**: varias copias completas del modelo conviven a la vez
(Pilar A), el hardware nuevo se integra sin reiniciar (Pilar B) y las IAs locales ceden su
conocimiento mediante adaptadores fusionados (Pilar C).

| Pilar | Documento |
| --- | --- |
| A · Multi-pipeline y redundancia | [`swarm-routing.md`](swarm-routing.md) |
| B · Crecimiento por hardware | [`growth-protocol.md`](growth-protocol.md) |
| C · Telomerasa | [`telomerase.md`](telomerase.md) |

## 1. Vista de componentes

```mermaid
flowchart TD
    subgraph Control["Plano de control · Rust + Tokio (crates/)"]
        D[mesh-discovery<br/>mDNS + NodeProfile] --> S[mesh-scheduler<br/>plan_swarm + growth_decision]
        S --> RT[mesh-router<br/>route_request + failover_in_swarm]
        RT --> O[mesh-orchestrator<br/>Swarm + telomerase_round]
        O --> W[mesh-worker-net<br/>PeerPool + clientes gRPC]
        N[hecate-node CLI] -.-> O
        N -.-> W
    end

    subgraph Proto["Contrato · proto/hecate.proto"]
        PB[["DataPlane: Describe · Health · Forward · Profile<br/>Telomerase: Extract · Merge · Apply · Stats"]]
    end

    subgraph Data["Plano de datos · Python + PyTorch (python/hecate/)"]
        T[ncm_tokenizer<br/>VQ-VAE residual] --> SVC[dataplane.service]
        F[ncm_transformer<br/>NcmLayerFragment] --> SVC
        L[telomerase<br/>LoRA + FedAvg] --> SVC
        SVC --> GRPC[dataplane.server<br/>grpc.server + workers]
    end

    W ==>|"Forward"| PB
    O ==>|"Extract/Merge/Apply"| PB
    PB ==> GRPC
    GRPC -.->|"Profile al descubrir"| O
```

- **Plano de control**: no mueve activaciones por sí mismo; decide *quién* ejecuta *qué*,
  mantiene el pool de sockets y reenvía. Rust con Tokio, sin `unsafe`.
- **Contrato**: un `.proto` genera los stubs de ambos lados. Única fuente de verdad.
- **Plano de datos**: solo hace matemáticas de tensor. No conoce la topología del enjambre.

## 2. Flujo de una petición

```mermaid
sequenceDiagram
    participant C as Cliente
    participant R as mesh-router
    participant A as worker A (copia 0)
    participant PA as DataPlane A
    participant B as worker B (copia 0)
    participant PB as DataPlane B

    C->>R: petición(model="ncm-base")
    R->>R: route_request → copia más barata
    R-->>C: ruta ncm-base#0 = [A, B]
    C->>A: forward(activaciones, next_layer=0)
    activate A
    A->>PA: Forward(layer_start=0, bytes)
    PA-->>A: ForwardResponse(layer_end=5, bytes)
    A->>B: forward(activaciones, next_layer=6)
    activate B
    B->>PB: Forward(layer_start=6, bytes)
    PB-->>B: ForwardResponse(layer_end=11, bytes)
    B-->>A: forward_result
    deactivate B
    A-->>C: forward_result (trace=[A,B])
    deactivate A
```

El resultado se propaga **sin transformación**: el último nodo responde y los intermedios
devuelven la misma cabecera añadiendo su latencia. `trace` acumula el recorrido, lo que hace
trivial verificar en los tests qué nodos han participado.

## 3. Mapa de módulos

### Plano de control (Rust)

| Crate | Símbolos públicos | Notas |
| --- | --- | --- |
| `crates/mesh-proto` | `v1::{DataPlaneClient, TelomeraseClient, ForwardRequest, NodeProfile, AdapterPayload}`, `ActivationBuffer`, `encode_activations` | Generado desde el `.proto` + validación de activaciones. |
| `crates/mesh-scheduler` | `NodeProfile`, `ExtensionWeights`, `plan_swarm`, `SwarmPlan`, `Pipeline`, `growth_decision`, `GrowthAction`, `apply_growth`, `merge_expert` | Puro: sin E/S. Determinista. |
| `crates/mesh-router` | `SwarmState`, `route_request`, `failover_in_swarm`, `pipeline_cost`, `degraded_route` | Elige copia por coste; failover por redundancia. |
| `crates/mesh-discovery` | `DiscoveredNode`, `NodeRegistry`, `MdnsDiscovery`, `to_profile` | Anuncia capacidades **y** telomerasa. |
| `crates/mesh-worker-net` | `Worker`, `PeerPool`, `DataPlane`, `Telomerase`, `WorkerClient` | Bucle de red + clientes gRPC. |
| `crates/mesh-orchestrator` | `Swarm`, `SwarmConfig`, `SwarmStatus`, `telomerase_round`, `TelomeraseLink`, `MergeReport` | Ciclo de vida completo. |
| `crates/mesh-quality` | `QualityEvaluator`, `MockEvaluator`, `benchmark_quality::{TAREAS, TaskSetEvaluator}`, `voto::normalizar` | El juez y su banco. **No** mide calidad: ordena candidatos. |
| `crates/hecate-node` | CLI | `serve`, `orchestrate`, `plan`, `swarm`, `swarm-sim`, `swarm-live`, `probe`, `bench`. |

### Plano de datos (Python)

| Ruta | Símbolos públicos | Notas |
| --- | --- | --- |
| `python/hecate/ncm_transformer/layer_fragment.py` | `FragmentConfig`, `NcmLayerFragment`, `NcmBlock`, `RMSNorm` | PyTorch real: SDPA causal, SwiGLU. Parámetros congelados. |
| `python/hecate/ncm_tokenizer/tokenizer_wrapper.py` | `TokenizerConfig`, `VectorQuantizer`, `NcmTokenizer` | Cuantización residual, entrenamiento EMA. |
| `python/hecate/telomerase/adapter.py` | `TelomeraseAdapter`, `LoraConfig`, `LoraLinear`, `ApplyReport` | LoRA entrenable sobre el fragmento congelado. |
| `python/hecate/telomerase/federated.py` | `merge_payloads`, `merge_messages`, `federated_average` | FedAvg ponderado por muestras. |
| `python/hecate/telomerase/codec.py` | `encode_tensor`, `decode_tensor`, `validate_payload` | f32 LE, el mismo códec que las activaciones. |
| `python/hecate/telomerase/service.py` | `TelomeraseService` | `Extract`/`Merge`/`Apply`/`Stats`. |
| `python/hecate/dataplane/service.py` | `DataPlaneService`, `PlaneSettings`, `HardwareProfile` | Implementa los cuatro RPC del plano de datos. |

## 4. Protocolo de red

Hay **dos** protocolos, deliberadamente distintos.

### 4.1 Salto worker → worker (TCP crudo, Rust)

```text
+----------------+----------------+------------------+---------------------+
| uint32 BE      | uint32 BE      | JSON (UTF-8)     | payload binario     |
| longitud total | longitud cabec. | cabecera        | float32 LE          |
+----------------+----------------+------------------+---------------------+
       4 B              4 B            variable            rows*cols*4 B
```

Cabecera de petición:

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

Decisiones:

- **JSON para la cabecera**: legible con `tcpdump`/Wireshark y versionable (`protocol`).
  Cuesta unos 60 bytes y evita el *codegen* de un segundo contrato binario.
- **Binario para las activaciones**: `float32` little-endian, el mismo orden que usa el
  contrato gRPC; no hay *byte swap* en la frontera con Rust ni con NumPy.
- **Límite de 64 MiB por trama y 8 KiB de cabecera**: corta mensajes corruptos antes de
  reservar memoria.
- **`next_layer`**: imprescindible cuando un nodo tiene varios fragmentos.

### 4.2 Worker → DataPlane y orquestador → Telomerase (gRPC/HTTP-2)

- `activations` es `bytes` `f32` LE crudo, no `repeated float`: el varint de protobuf
  triplicaría el tamaño en la red.
- `ForwardRequest.layer_start` debe ser el inicio exacto de un fragmento.
- `Describe`/`Health`/`Profile` quedan fuera de la ruta crítica.
- `Telomerase` se registra **en el mismo puerto** que `DataPlane`: un nodo no necesita dos
  servicios escuchando.
- `AdapterPayload` reutiliza el códec de activaciones (f32 LE), de modo que no hay una
  segunda convención de extremidad que se rompa en otra arquitectura.

## 5. Concurrencia

### 5.1 Plano de control (Tokio)

- Cada nodo es un `Worker` que escucha con `TcpListener` y lanza **una tarea Tokio por
  conexión**: no hay hilo por cliente ni bloqueo.
- El `PeerPool` guarda hasta 32 conexiones ociosas por par, con `TCP_NODELAY`.
- El contador de peticiones en vuelo y el EWMA viven bajo un `Mutex` pequeño; la medición no
  toma el lock durante el trabajo.
- `Swarm` es síncrono y puro: plan y telemetría se actualizan sin await. Solo
  `telomerase_round` es asíncrono, y está fuera de la ruta crítica.
- El `Cluster` arranca workers con `DEFAULT_BASE_PORT = 0` (puertos efímeros): dos clústeres
  conviven y los tests son deterministas.

### 5.2 Plano de datos (Python)

- `grpc.server` con `ThreadPoolExecutor(max_workers=8)`.
- Contadores protegidos por `threading.Lock`; el EWMA usa `EWMA_ALPHA = 0.3`.
- `Forward` decodifica con `torch.frombuffer` y ejecuta bajo `@torch.no_grad()`.
- El entrenamiento del adaptador **sí** necesita gradiente, así que recorre los bloques
  directamente (`_forward_trainable`) en lugar del `forward` decorado.

## 6. Despliegue

```mermaid
flowchart LR
    subgraph Host1["portátil · worker :17010"]
        W1[worker Rust] --> P1[dataplane :50251 + telomerase]
    end
    subgraph Host2["mini-PC · worker :17011"]
        W2[worker Rust] --> P2[dataplane :50252 + telomerase]
    end
    subgraph Host3["sobremesa · worker :17012"]
        W3[worker Rust] --> P3[dataplane :50253]
    end
    W1 --> W2 --> W3
    O[orchestrator] -.-> W1
    O -.-> W2
    O -.-> W3
    O -.->|"Extract / Apply"| P1
    O -.->|"Extract / Apply"| P2
```

| Configuración | Cuándo | Cómo |
| --- | --- | --- |
| **Plano de datos compartido** | Validar el control con un único PyTorch. | `shared_data_plane: "http://host:50251"`. |
| **Plano de datos por nodo** | Despliegue real, cada nodo con su GPU. | `data_plane: {"gpu": "http://...", "mini": "http://..."}`. |

## 7. Modos de fallo

| Fallo | Detección | Respuesta |
| --- | --- | --- |
| Nodo caído con réplica | `Health` falla `failure_threshold` veces | `failover_in_swarm` reencamina a la réplica de otra copia. |
| Nodo caído sin réplica completa | Igual | Empalme por capa; si falta alguna, degradación a `ncm-tiny`. |
| Todos los nodos caídos | Igual | `state = failed`; la ruta devuelve `NoAliveNodes`. |
| Plano de datos de un nodo caído | `describe()`/`forward()` fallan con `Transport` | El nodo se marca no saludable y el monitor lo trata como caído. |
| Activaciones con dimensión errónea | `ActivationBuffer::validate` (Rust) y `decode_activations` (Python) | `INVALID_ARGUMENT` antes de tocar un tensor. |
| `layer_start` que no es inicio de fragmento | `DataPlaneService.Forward` | `FAILED_PRECONDITION` con la lista de inicios disponibles. |
| Nodo sin telomerasa | `Extract`/`Apply` responden `FAILED_PRECONDITION` | La ronda lo anota como fallo y sigue con los demás. |
| Adaptador incompatible (modelo, rango, formas) | Validación en Python | `INVALID_ARGUMENT`; el nodo conserva su adaptador. |
| Fusión con un solo payload | Regla de la ronda | No se viaja al fusionador: sería una identidad. |
| Nodo saturado | `Health.load` | El router lo evita si hay alternativa más barata. |

## 8. Puntos de extensión

- **Contrato**: añadir un RPC es editar el `.proto` y regenerar; `verify.sh` detecta si
  alguien olvida regenerar.
- **Transporte**: sustituir el framing TCP por QUIC o `io_uring` sin tocar scheduler, router
  ni plano de datos: la frontera es `Frame` + `HopHeader`.
- **Modelo**: cambiar `NcmLayerFragment` por un transformer real manteniendo
  `forward(activaciones) -> activaciones`; el worker no se entera.
- **Crecimiento**: añadir una cuarta `GrowthAction` (por ejemplo, dividir un tramo para
  paralelismo de tensor) solo requiere extender `apply_growth`.
- **Fusión**: sustituir FedAvg por ponderación por pérdida sin tocar el servicio gRPC.
- **Descubrimiento**: cambiar mDNS por Consul; el `NodeRegistry` es la única superficie.

## 9. Qué no hace (y por qué)

- No entrena el modelo base: es un plano de ejecución. La telomerasa ajusta adaptadores,
  que es barato y local.
- No balancea con colas reales: `load` es una aproximación para el router, no un *load
  balancer*.
- No garantiza orden entre peticiones concurrentes: cada una lleva `request_id` y su tarea.
- No persiste estado en el plano de control: el plan se recalcula al arrancar y en cada
  rewire.
- No verifica la calidad de un adaptador: solo su forma y su compatibilidad.
