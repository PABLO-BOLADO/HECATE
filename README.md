# HECATE

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Rust 1.88+](https://img.shields.io/badge/rust-1.88%2B%20(%2A--windows--gnu)-000000.svg?logo=rust)](Cargo.toml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B%20%7C%20PyTorch-3776AB.svg?logo=python)](pyproject.toml)
![Verificación local](docs/badges/local-verify.svg)

**Clúster doméstico de NCM distribuida: plano de control en Rust + Tokio, plano de datos
en Python + PyTorch, contrato Protobuf entre ambos.**

Forja oficial: **[HECATE FORGE COMPARADO](https://hecate-forge-comparado.example)**

---

## 1. Qué es HECATE

HECATE reparte un modelo **NCM** (Neural Codebook Model) entre varios equipos de una red
local y los hace trabajar como un único pipeline. Cada nodo ejecuta un *fragmento*
contiguo de capas; las activaciones viajan de nodo en nodo hasta la salida.

El problema que resuelve es muy concreto: **no cabe**. Un modelo NCM interesante no entra
en la VRAM de un portátil ni en la de un mini-PC, pero sí se puede trocear entre un
portátil con 6 GB de VRAM, un mini-PC con NPU y un sobremesa con 64 GB de RAM.

HECATE no inventa un transformer nuevo. Aporta tres cosas:

1. Un **plano de control** (`crates/`) que decide quién ejecuta qué, en qué orden y qué
   hacer cuando alguien muere. Escrito en **Rust con Tokio**.
2. Un **plano de datos** (`src/hecate/`) que hace las matemáticas de tensor con
   **PyTorch**. Expuesto como servicio **gRPC**.
3. Un **contrato** (`proto/`) que fija la frontera entre los dos: mensajes Protobuf y un
   único RPC en la ruta crítica (`Forward`).

La separación no es estética. La sección 3 la justifica con medidas.

### Diferenciador frente a Exo, Petals y DistLLM

| Proyecto | Enfoque | Lo que HECATE añade |
| --- | --- | --- |
| **Exo** | Particiona transformers por capas entre dispositivos homogéneos con descubrimiento automático. | **Redundancia de capas desde el diseño**: la cabeza se replica en los nodos más ligeros y el plan se recompone sin reiniciar el clúster. |
| **Petals** | Inferencia colaborativa *entre Internet*, nodos anónimos, tolerancia por consenso. | **Clúster de confianza en la LAN**: sin coordinación global, sin *swarm*; latencias de milisegundos, no de cientos. |
| **DistLLM** | Enruta peticiones completas a workers que sirven modelos completos. | **Paralelismo por capas real** (no réplica de modelos) y un **router que pondera latencia, carga y capacidad**, con degradación controlada. |
| Cualquiera con CI en la nube | La calidad se delega a GitHub Actions/CircleCI. | **Cero dependencia de CI en la nube**: `scripts/verify.sh` + hook `pre-push`, cubriendo Rust y Python. |

---

## 2. Arquitectura: dos planos y un contrato

```mermaid
flowchart TB
    subgraph CTRL["Plano de control · Rust + Tokio (`crates/`)"]
        direction LR
        DISC["mesh-discovery<br/>mDNS `_hecate._tcp`"]
        SCHED["mesh-scheduler<br/>reparto ponderado<br/>+ réplica de cabeza"]
        ROUTER["mesh-router<br/>DP sobre fronteras<br/>de fragmento + failover"]
        ORCH["mesh-orchestrator<br/>despliegue, monitor, rewire"]
        WORKER["mesh-worker<br/>TCP + pool + bucle de red<br/>1 tarea Tokio por petición"]
        NODE["hecate-node<br/>CLI: serve · orchestrate · plan · probe · bench"]
        DISC --> SCHED --> ROUTER --> ORCH --> WORKER
        NODE -.-> ORCH
        NODE -.-> WORKER
    end

    subgraph CONTRACT["Contrato · `proto/hecate/mesh/v1/dataplane.proto`"]
        PB["service DataPlane<br/>Describe · Health · Forward<br/>activaciones = bytes f32 LE"]
    end

    subgraph DATA["Plano de datos · Python + PyTorch (`src/hecate/`)"]
        direction LR
        TOK["ncm_tokenizer<br/>VQ-VAE residual (EMA)"]
        FRAG["ncm_transformer<br/>RMSNorm + SDPA causal + SwiGLU"]
        SRV["dataplane<br/>servicio gRPC"]
        TOK --> SRV
        FRAG --> SRV
    end

    WORKER ==>|"gRPC · HTTP/2<br/>solo `Forward` en ruta crítica"| PB
    PB ==> SRV
    SRV -.->|"Describe al arrancar<br/>Health desde el monitor"| WORKER
```

### 2.1 Reparto de responsabilidades

| Capa | Lenguaje | Qué hace | Qué **no** hace |
| --- | --- | --- | --- |
| `crates/mesh-discovery` | Rust | Anuncio/descubrimiento mDNS, registro de nodos con TTL. | No abre sockets de datos. |
| `crates/mesh-scheduler` | Rust | Puntúa capacidad, reparte capas por resto mayor, elige réplicas de cabeza. | No conoce direcciones de red. |
| `crates/mesh-router` | Rust | Programación dinámica de coste mínimo sobre fronteras de fragmento, failover, degradación a `ncm-tiny`. | No mueve bytes de activación. |
| `crates/mesh-orchestrator` | Rust | Arranca nodos, vigila salud, recompone la ruta, expone `status()`. | No ejecuta capas. |
| `crates/mesh-worker` | Rust | Enmarca peticiones, mantiene el pool de conexiones, reenvía al siguiente salto, llama al plano de datos por gRPC. | **Nunca** hace matemáticas de tensor. |
| `crates/hecate-node` | Rust | Binario único: `serve`, `orchestrate`, `plan`, `probe`, `bench`. | — |
| `proto/` | Protobuf | Fuente única de verdad del contrato. De aquí se generan `tonic` y `grpcio`. | No contiene lógica. |
| `src/hecate/ncm_transformer` | Python | Fragmento ejecutable: RMSNorm, atención causal con `scaled_dot_product_attention`, SwiGLU. | No sabe nada del clúster. |
| `src/hecate/ncm_tokenizer` | Python | Tokenizador VQ-VAE residual: texto → tramas → códigos → texto; entrenamiento por EMA. | No abre sockets. |
| `src/hecate/dataplane` | Python | Implementa `DataPlane` sobre gRPC, decodifica `bytes` → tensor y viceversa. | No decide rutas ni salud del clúster. |

**Regla de oro:** el código de clúster en Python es un error de diseño. Si algo necesita
saber *quién* ejecuta *qué*, vive en Rust. Si algo necesita saber *cuánto mide un tensor*,
vive en Python.

---

## 3. Por qué híbrido: la justificación con datos

### 3.1 El argumento

Un bucle de red por nodo hace, por petición, algo así como *leer cabecera → mirar tabla de
ruta → conectar o reutilizar socket → escribir → leer respuesta → actualizar métricas →
soltar*. Ese trabajo es **I/O puro**: no hay cómputo que justifique un intérprete, pero sí
miles de peticiones concurrentes que justifican un runtime asíncrono. Rust + Tokio lo hace
con tareas de ~2 KiB y sin GIL.

El cómputo de un fragmento es lo contrario: multiplicaciones de matrices densas que solo
tienen sentido sobre BLAS, autograd y kernels escritos a mano. Reimplementar RMSNorm o
SDPA en Rust sería reescribir PyTorch peor.

La conclusión es una frontera física: **el tensor cruza una vez por salto**, serializado,
y todo lo demás se queda de cada lado.

### 3.2 Medidas reales

Todas las cifras de esta sección están producidas por `hecate-node bench` en un
portátil Intel Core Ultra 7 255H (16 núcleos, 64 GB DDR5-5600) con el plano de datos en
el mismo equipo. `--nodes 3 --layers 12 --tokens 8 --d-model 24`, 400 peticiones por
nivel, 10 de calentamiento descartadas.

**Plano de control aislado** (`--mock`: plano de datos simulado en Rust, mide solo el
bucle de red, el router y el pool):

| Concurrencia | p50 | p95 | p99 | Throughput | Errores |
| --- | --- | --- | --- | --- | --- |
| 1 | 1.17 ms | 1.67 ms | 1.96 ms | 827 rps | 0 |
| 4 | 1.38 ms | 1.82 ms | 2.60 ms | 2 797 rps | 0 |
| 8 | 2.04 ms | 2.85 ms | 3.77 ms | 3 768 rps | 0 |
| 32 | 5.79 ms | 7.82 ms | 10.64 ms | 5 195 rps | 0 |

Con 2 000 peticiones por nivel, el mismo bench llega a **1 055 rps con p50 = 0.91 ms** a
concurrencia 1 y **4 718 rps con p50 = 1.59 ms** a concurrencia 8. Cada petición atraviesa
tres saltos de pipeline, así que el coste del plano de control es del orden de
**0.3–0.4 ms por salto**, incluidos framing, JSON de cabecera, lookup de tabla y pool.

**Pipeline híbrido completo** (`--data-plane http://127.0.0.1:50151`, con PyTorch de
verdad detrás del gRPC):

| Concurrencia | p50 | p95 | p99 | Throughput | Errores |
| --- | --- | --- | --- | --- | --- |
| 1 | 13.11 ms | 16.47 ms | 18.39 ms | 74.7 rps | 0 |
| 4 | 33.67 ms | 40.41 ms | 44.38 ms | 116.4 rps | 0 |
| 8 | 77.52 ms | 90.27 ms | 99.96 ms | 101.9 rps | 0 |
| 32 | 335.9 ms | 425.7 ms | 466.5 ms | 87.8 rps | 0 |

**Lectura de la tabla:** con tres saltos, el control aporta ~1.2 ms y el plano de datos
~12 ms. Es decir, **más del 90 % del tiempo de una petición lo consume PyTorch**, que es
exactamente donde debe estar el tiempo. Mover el control a Rust no hace la inferencia más
rápida: hace que el control **deje de ser el cuello de botella** y que pueda atender
cientos de peticiones concurrentes con presupuesto de latencia acotado.

La saturación a concurrencia 32 con plano de datos real es el comportamiento esperado de
un servidor `grpcio` con `max_workers=8` y kernels densos: la cola crece, el throughput se
estabiliza. En Rust esa cola sería *backpressure* sobre el pool, no latencia desbocada;
con GPU detrás, el límite lo pone la GPU mucho antes.

### 3.3 Qué pasa si se hace al revés

| Alternativa | Por qué se descartó |
| --- | --- |
| Todo en Python (`asyncio` + `grpcio.aio`) | El GIL serializa el trabajo de CPU del bucle de red con el de PyTorch: un `Forward` de 4 ms bloquea el *event loop* compartido y la latencia de cola se dispara. |
| Todo en Rust (sin PyTorch) | Habría que reimplementar RMSNorm, SDPA causal, SwiGLU y el optimizador del libro de códigos. Semanas de trabajo para obtener algo más lento que PyTorch. |
| Todo en Rust llamando a `libtorch` por FFI | Enlaza el binario a la ABI de PyTorch, obliga a `unsafe` (prohibido en este workspace) y complica el despliegue en tres sistemas operativos. |
| Python con `ProcessPoolExecutor` para el control | Serialización de mensajes por IPC, arranque de procesos, sin cancelación cooperativa. Se paga en latencia de cola justo lo que se ahorra en complejidad. |

### 3.4 Consecuencias de diseño que se derivan de la frontera

- **El payload es `bytes`, no `repeated float`.** El varint de protobuf inflaría tres
  veces el tamaño en la red para `d_model = 4096`. Se envía `f32` little-endian crudo y
  el plano de datos lo lee con `torch.frombuffer` (sin copia intermedia).
- **`Describe` y `Health` están fuera de la ruta crítica.** Se llaman al arrancar y desde
  el monitor; nunca bloquean un `Forward`.
- **El pool de conexiones usa `TCP_NODELAY`.** 40 bytes de activaciones no justifican
  esperar a Nagle; el pipeline es intrínsecamente interactivo.
- **El worker mantiene una tabla `{next_layer: addr}` por nodo**, no un único siguiente
  salto. Si un nodo aparece dos veces en la cadena (cabeza replicada + cola), cada capa
  debe saber a dónde va.
- **Los puertos por defecto son efímeros** (`DEFAULT_BASE_PORT = 0`) para que dos clústeres
  de prueba puedan convivir y para que la suite de tests sea determinista.

---

## 4. El contrato Protobuf

`proto/hecate/mesh/v1/dataplane.proto` es la **fuente única de verdad**. De él se generan
dos artefactos que nunca se editan a mano:

- Rust: `crates/mesh-proto/build.rs` → `tonic-prost-build` (con `protoc` vendorizado).
- Python: `scripts/gen-proto.sh` → `grpc_tools.protoc` → `src/hecate/mesh/v1/*_pb2*.py`.

```protobuf
service DataPlane {
  rpc Describe(DescribeRequest) returns (DescribeResponse);  // fuera de ruta
  rpc Health(HealthRequest)     returns (HealthResponse);    // fuera de ruta
  rpc Forward(ForwardRequest)   returns (ForwardResponse);   // ruta crítica
}
```

`ForwardRequest` lleva `request_id`, `layer_start` (inicio exacto de un fragmento: un
fragmento se ejecuta completo), `token_count`, `d_model`, `activations` (`bytes`) y
`want_trace`. `ForwardResponse` devuelve las activaciones, `layer_end` (para que el worker
sepa por dónde seguir), `compute_ms` y la traza de nodos.

`scripts/gen-proto.sh --check` forma parte de `verify.sh`: si alguien edita un stub
generado o toca el `.proto` sin regenerar, la verificación falla.

---

## 5. NCM vs. LLM: por qué el paralelismo por capas encaja

Un LLM denso reparte su cómputo casi uniformemente entre capas: trocearlo es posible, pero
cualquier desequilibrio se paga en *burbujas* de espera y el tráfico de activaciones crece
con la profundidad.

Una NCM es jerárquica por construcción:

1. **Tokenizador VQ-VAE residual** — comprime la señal en códigos discretos
   (`num_stages` etapas, cada una corrigiendo el residuo de la anterior).
2. **Torre de fragmentos** — cada bloque refina la representación en un nivel de
   abstracción distinto.
3. **Cabeza de reconstrucción** — decodifica la representación final.

Consecuencias prácticas:

- **Coste decreciente por capa**: las primeras mueven más información; las últimas
  refinan. Un reparto ponderado (VRAM × 2 + RAM × 0.5 + NPU × 1.5) sigue la forma real del
  modelo en lugar de asumir uniformidad.
- **Tolerancia natural a la latencia de la cola**: un error de red en las últimas capas
  degrada menos la calidad, porque el trabajo restante es menor.
- **Replicar la cabeza es barato y rentable**: son las capas que reciben la entrada y las
  que primero se saturan.

Detalles técnicos en [`docs/ncm.md`](docs/ncm.md).

---

## 6. Modos de operación

| Modo | Cuándo usarlo | Qué hace | Coste | Tolerancia a fallos |
| --- | --- | --- | --- | --- |
| **Nodo** (`serve`) | Desarrollar, validar un fragmento, medir un equipo. | Ejecuta sus fragmentos y responde; sin reenvío si no hay `--route`. | 0 saltos | Nula (un proceso) |
| **Clúster** (`orchestrate`) | 2–4 equipos en la misma LAN por Ethernet. | Pipeline completo: cada nodo ejecuta y reenvía. | 1 salto por nodo | Réplica de cabeza + failover |
| **Degradado** | Un nodo cae y no hay réplica para todas sus capas. | Reasigna capas a los supervivientes y sirve `ncm-tiny`. | Menos calidad | Alta (sigue sirviendo) |

El orquestador expone su estado en `status()`: `initializing`, `healthy`, `degraded`,
`failed`, `stopped`.

---

## 7. Guía de inicio rápido

### 7.1 Requisitos

**Toolchain Rust** (plano de control):

```bash
winget install Rustlang.Rustup
rustup default stable-x86_64-pc-windows-gnu
winget install BrechtSanders.WinLibs.POSIX.MSVCRT   # linker de GNU
```

> En Windows se usa el target **GNU** (`*-pc-windows-gnu`): no requiere Visual Studio ni
> el SDK de Windows, solo un `x86_64-w64-mingw32-gcc` en el `PATH`. En Linux/macOS basta
> `rustup default stable`.
>
> La versión mínima de Rust es **1.88** (edición 2024, requerida por `tonic-prost` 0.14).

**Entorno Python** (plano de datos):

```bash
git clone https://github.com/PABLO-BOLADO/HECATE.git
cd HECATE
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
```

Dependencias del plano de datos: `torch>=2.4`, `grpcio>=1.66`, `protobuf>=5.28`,
`numpy>=1.26`. El plano de control no necesita Python.

### 7.2 Compilar el plano de control

```bash
cargo build --release
./target/release/hecate-node --help
```

### 7.3 Arrancar un plano de datos (Python + PyTorch)

```bash
python -m hecate.dataplane \
  --node-id ncm-plane --listen 127.0.0.1:50051 \
  --layers 0-5,6-9,10-11 --d-model 24 --n-heads 4 --d-ff 48
```

Comprueba que responde con el contrato:

```bash
./target/release/hecate-node probe --data-plane http://127.0.0.1:50051
# {"describe":{"node_id":"ncm-plane","model":"ncm-dev","layers":[{"first":0,"last":5},...]},
#  "forward":{"layer_end":5,"bytes":96,"trace":["ncm-plane"]},
#  "health":{"alive":true,"served_requests":1}}
```

### 7.4 Un nodo concreto

```bash
./target/release/hecate-node serve \
  --node-id portatil --listen 127.0.0.1:17010 \
  --layers 0-3 --data-plane http://127.0.0.1:50051 --model ncm-dev
```

### 7.5 Un clúster de tres nodos

`topology.json`:

```json
{
  "total_layers": 12,
  "shared_data_plane": "http://127.0.0.1:50051",
  "head_ratio": 0.25,
  "nodes": [
    {"node_id": "gpu",   "vram_gb": 6.0, "ram_gb": 32.0, "latency_ms": 2.0},
    {"node_id": "mini",  "vram_gb": 0.0, "ram_gb": 16.0, "npu_tops": 8.0, "latency_ms": 4.0},
    {"node_id": "laptop","vram_gb": 2.0, "ram_gb": 64.0, "latency_ms": 1.0}
  ]
}
```

```bash
./target/release/hecate-node plan --topology topology.json       # plan + ruta sin arrancar
./target/release/hecate-node orchestrate --topology topology.json # despliega y emite JSON
./target/release/hecate-node orchestrate --topology topology.json --serve  # + monitor hasta Ctrl-C
```

### 7.6 Medir latencia y concurrencia

```bash
# Control aislado (plano de datos simulado en Rust)
./target/release/hecate-node bench --mock --nodes 3 --requests 400 --concurrency 1,8,32

# Pipeline híbrido real
./target/release/hecate-node bench --data-plane http://127.0.0.1:50051 \
  --nodes 3 --layers 12 --tokens 8 --requests 400 --concurrency 1,4,8,32 --json
```

### 7.7 El plano de datos desde Python

```python
from hecate.dataplane.service import DataPlaneService, PlaneSettings
from hecate.dataplane.server import build_server
from hecate.ncm_transformer.layer_fragment import FragmentConfig, NcmLayerFragment

fragmento = NcmLayerFragment(FragmentConfig(layer_start=0, layer_end=3, seed=42))
servicio = DataPlaneService([fragmento], PlaneSettings(node_id="portatil"))
print(servicio.describe()["layers"])  # [(0, 3)]
```

El tokenizador se usa igual que antes, sin red de por medio:

```python
from hecate.ncm_tokenizer.tokenizer_wrapper import NcmTokenizer, TokenizerConfig

tokenizer = NcmTokenizer(TokenizerConfig(frame_dim=8, codebook_size=16))
codigos = tokenizer.encode_text("hecate")  # [N, num_stages]
print(tokenizer.decode_text(codigos))
print(tokenizer.summary())  # uso del libro de códigos
```

---

## 8. Verificación local (sin CI en la nube)

Este repositorio **no contiene `.github/workflows/`** y no se apoya en GitHub Actions,
CircleCI, GitLab CI ni Travis. Es una decisión de diseño:

- **Soberanía**: el criterio de calidad vive en el repositorio y se ejecuta en tu máquina.
- **Coste cero**: sin minutos de CI, sin cuotas, sin runners que cambian de versión.
- **Independencia del forge**: si mañana el proyecto se migra, la verificación sigue igual.
- **Cubre los dos planos**: una arquitectura híbrida que solo verifica Python dejaría el
  código más crítico (el bucle de red) sin red de seguridad.

```bash
./scripts/verify.sh          # 10 pasos: Python + Protobuf + Rust + docs
./scripts/install-hooks.sh   # instala el hook pre-push
```

| Paso | Comando | Qué garantiza |
| --- | --- | --- |
| 1 | `ruff check` | Sin imports muertos ni patrones sospechosos en Python. |
| 2 | `ruff format --check` | Formato estable (diffs mínimos). |
| 3 | `mypy` (estricto) | Contratos de tipos reales en `src/hecate`. |
| 4 | `pytest --cov` | Comportamiento verificado del plano de datos, cobertura ≥ 70 %. |
| 5 | `gen-proto.sh --check` | Los stubs de Python no derivan del `.proto`. |
| 6 | `cargo fmt --all --check` | Formato de Rust. |
| 7 | `cargo clippy --workspace --all-targets -- -D warnings` | Análisis estático con `unsafe_code = forbid`, `missing_docs = deny`, `clippy::all = deny`. |
| 8 | `cargo test --workspace` | Tests de unidad, integración y *doctests* del plano de control. |
| 9 | `cargo build --release -p hecate_node` | El binario compila y enlaza con el linker de GNU. |
| 10 | comprobación de docs | `README.md` y `docs/*.md` existen y no son esqueletos vacíos. |

Variables útiles:

| Variable | Efecto |
| --- | --- |
| `COVERAGE_MIN=80` | Umbral de cobertura del plano de datos (por defecto 70). |
| `SKIP_RUST=1` | Solo plano de datos (para entornos sin toolchain Rust). |
| `PYTHON=...`, `CARGO=...` | Forzar intérpretes/binarios concretos. |

El hook `pre-push` invoca `verify.sh` y aborta el `git push` si algo falla. Guía completa
y resolución de problemas en [`docs/verify.md`](docs/verify.md).

---

## 9. Limitaciones conocidas

- **WiFi degrada el rendimiento.** El pipeline envía activaciones en cada salto; con WiFi
  la latencia de cola se dispara. Usa Ethernet (1 GbE mínimo) o un switch dedicado.
- **El pipeline no acelera la inferencia: permite modelos más grandes.** Tres nodos suman
  VRAM y RAM, pero añaden saltos. Un modelo que cabe en un nodo siempre irá más rápido en
  ese nodo.
- **La heterogeneidad exige reparto ponderado.** Un reparto uniforme desaprovecha la GPU y
  ahoga al que solo tiene NPU; por eso el planificador pondera y admite pesos ajustables.
- **La réplica de cabeza solo cubre la cabeza.** Si cae un nodo cuyas capas intermedias no
  están replicadas, se degrada el modelo (por diseño y de forma controlada).
- **Los fragmentos son deterministas, no entrenados.** Los pesos se derivan de una semilla:
  sirven para validar el plano de control. Los checkpoints reales se publican en la forja.
- **El plano de datos usa `grpcio` síncrono con `max_workers`.** Con concurrencia alta la
  cola crece antes que el throughput (ver §3.2). Migrar a `grpcio.aio` o a un servidor con
  batching es trabajo futuro; con GPU detrás, el límite lo pone la GPU antes.
- **`tonic` 0.14 separó los codecs.** El build usa `tonic-prost-build` + `protoc`
  vendorizado; si actualizas `tonic`, revisa `crates/mesh-proto/build.rs`.
- **mDNS es opcional y best-effort.** Si el descubrimiento no encuentra nada, usa semillas
  estáticas en el registro de nodos.

---

## 10. Roadmap de 4 semanas

| Semana | Entregable | Criterio medible |
| --- | --- | --- |
| **1 · Núcleo verificable** | Repositorio público, `verify.sh` de 10 pasos, hook `pre-push`, scheduler + router con tests. | `./scripts/verify.sh` en verde (Python **y** Rust) en un equipo limpio; hook abortando un push roto. |
| **2 · Frontera gRPC** | `dataplane.proto`, plano de datos en PyTorch, worker en Tokio consumiéndolo. | `hecate-node probe` devuelve `layer_end` y traza correctos; `bench` mide los dos planos (§3.2) reproducibles. |
| **3 · Tolerancia a fallos** | Réplica de cabeza, `failover()` en el orquestador, modo degradado documentado. | Matar un nodo no rompe el servicio: < 2 s de detección, ruta recompuesta, `status()` en `healthy` o `degraded`. |
| **4 · Benchmarks y forja** | `docs/benchmarks/methodology.md` aplicada, release 0.2.0, checkpoints de ejemplo. | Tabla de p50/p95/p99 y throughput por configuración publicada; artefactos en HECATE FORGE COMPARADO. |

Hitos posteriores: planificador con presupuesto de latencia, descubrimiento mDNS con
rebalanceo automático, batching en el plano de datos, transporte con `io_uring` sobre Unix
y *pipeline parallelism* con micro-lotes.

---

## 11. Forja oficial y artefactos

La forja oficial del proyecto es **[HECATE FORGE COMPARADO](https://hecate-forge-comparado.example)**.
Allí se publican:

- **Checkpoints NCM de ejemplo** (`*.pt`) para `NcmLayerFragment.load()` y
  `NcmTokenizer.load()`.
- **Binarios** de `hecate-node` para Linux/macOS/Windows.
- **Datasets de benchmark** y resultados reproducibles según
  [`docs/benchmarks/methodology.md`](docs/benchmarks/methodology.md).

Los artefactos también se adjuntan a las *Releases* cuando el tamaño lo permite; los
ficheros grandes nunca se versionan con el código (ver `.gitignore`).

---

## 12. Licencia

MIT — ver [`LICENSE`](LICENSE). Copyright (c) 2026 PABLO-BOLADO / HECATE contributors.
