# HECATE

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Rust 1.88+](https://img.shields.io/badge/rust-1.88%2B%20(%2A--windows--gnu)-000000.svg?logo=rust)](Cargo.toml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B%20%7C%20PyTorch-3776AB.svg?logo=python)](pyproject.toml)
![Verificación local](docs/badges/local-verify.svg)

**Enjambre neuronal auto-expandible: varias IAs conviviendo, crecimiento al añadir
hardware y las IAs locales cediendo su conocimiento sin ceder sus datos.**

Plano de control en **Rust + Tokio**, plano de datos en **Python + PyTorch**, contrato en
**Protobuf**.

**721 tests de Rust y 277 de Python en verde**, sin CI en la nube: la verificación es local
(`just check`, `scripts/verify.sh`, hook `pre-push`). Versión **1.6.0**, licencia MIT.

### Cifras medidas (un equipo, binario de release)

| Métrica | Valor | Nota |
| --- | --- | --- |
| Cómputo (matmul 192×192) | **34-37 GFLOPS** | en debug: 0,49 GFLOPS (70× menos) |
| Ancho de banda de memoria | **12-20 GB/s** | copia de 32 MiB |
| Disco secuencial | **1210 MB/s** lectura | 24 MiB |
| Pipeline de 3 nodos, p50 | **0,39 / 0,89 / 2,68 ms** | concurrencia 1 / 8 / 32, 0 errores |
| Rendimiento del pipeline | **2 228 / 7 852 / 11 183 rps** | concurrencia 1 / 8 / 32 |
| Huella del plano de control | **CPU 8,1 % · RAM 0,02 %** | p50 sobre el equipo completo |
| Motor real (`llama.cpp`, Qwen2.5-0,5B) | **1 155,8 ms** p50 por 16 tokens | CPU, 1 etapa, `bench-engine` |
| p95 bajo carga del host | **1,52×** (control) · **2,47×** (motor, c8) | mediana de 6 y 4 pares intercalados; **sin garantía de factor máximo** |

Equipo: Core Ultra 7 255H (16 hilos), 64 GB, RTX PRO 500 Laptop (6,4 GB), Windows 11. Cada
cifra lleva método y procedencia en [`docs/benchmarks/`](docs/benchmarks/hardware-real.md);
las que no se pudieron medir están marcadas como bloqueadas, no estimadas.

---

## 1. Qué es HECATE

HECATE ya no es un pipeline. Un pipeline es una sola IA ejecutándose en cadena: si un nodo
cae, se para; si añades hardware, no pasa nada; si un portátil aprende algo, se queda en el
portátil.

HECATE es un **enjambre**: varias copias completas del modelo conviven a la vez, la
topología crece en caliente y cada nodo puede ceder lo aprendido en forma de adaptador.
Tres pilares que se refuerzan:

### Pilar A · Enjambre multi-modelo con redundancia

Con suficientes nodos, el planificador instancia **múltiples pipelines concurrentes** a
partir de fragmentos replicados. El `redundancy_map` deja de ser solo una red de seguridad:
es el **mapa de despliegue**. La misma capa vive en varios nodos y alimenta a varios
pipelines a la vez.

Con 100 nodos se despliegan 10 copias completas del modelo: 10 réplicas por capa, 10 veces
la capacidad de servicio, y la caída de cualquier nodo tiene sustituto.

### Pilar B · Crecimiento por adición de hardware

Un nodo nuevo no reinicia el clúster. El scheduler ejecuta un **protocolo de expansión** y
decide si ese nodo:

- pasa a ser **réplica** de un fragmento (más redundancia y throughput),
- alarga el modelo con **capas nuevas** (*Growing Transformers*: composición modular sobre
  un sustrato congelado), o
- entra como **experto** de una *Composition of Experts*, aportando su propia IA.

La puntuación de extensión sigue el marco de **FSENNL**: combina el perfil del dispositivo
(VRAM, RAM, NPU, latencia) para decidir *dónde* expandir.

### Pilar C · La telomerasa

Cada nodo puede ejecutar una IA local independiente. La **telomerasa** le permite ceder una
**carga neuronal** al enjambre: un adaptador LoRA entrenado con sus datos locales, que el
enjambre fusiona por promedio federado y devuelve aplicado.

El nodo conserva su adaptador y sigue siendo autónomo. El enjambre incorpora una copia
fusionada que lo hace crecer en inteligencia **sin centralizar un solo dato**.

```mermaid
flowchart TB
    subgraph SWARM["Enjambre · Rust + Tokio"]
        direction LR
        P0["ncm-base#0<br/>gpu → mini → laptop"]
        P1["ncm-base#1<br/>laptop → gpu → mini"]
        P2["ncm-vision#0<br/>seer (experto)"]
        R["redundancy_map<br/>capa 0 → [gpu, laptop]<br/>capa 1 → [gpu, laptop]<br/>..."]
    end

    NEW["🆕 nodo que llega"] -->|"growth_decision"| D{¿qué aporta?}
    D -->|"más capacidad"| R
    D -->|"puntuación alta"| EXT["ExtendDepth<br/>+N capas"]
    D -->|"IA local"| P2
    R -.->|"habilita"| P0
    R -.->|"habilita"| P1

    subgraph EMBRYO["Plano de datos · Python + PyTorch"]
        A["ncm-a<br/>LoRA local"] -->|"Extract"| M["fusión FedAvg"]
        B["ncm-b<br/>LoRA local"] -->|"Extract"| M
        M -->|"Apply"| A
        M -->|"Apply"| B
    end
```

---

## 2. La metáfora biológica y su traducción técnica

La biología no es decoración: cada término tiene una contrapartida exacta en el código.

| Biología | HECATE | Qué significa técnicamente |
| --- | --- | --- |
| **Telómero** | Adaptador LoRA local | Módulo de parámetros eficientes sobre el sustrato congelado. Pequeño, reemplazable, no toca el núcleo. |
| **Telomerasa** | Protocolo de fusión federada | La enzima que renueva sin perder información: `merge_payloads` con promedio ponderado por muestras. |
| **Carga neuronal** | `AdapterPayload` | Los pesos del adaptador serializados, con `samples` como peso de la fusión. |
| **Crecimiento neuronal** | `ExtendDepth` / `AddExpert` | Capas nuevas al final del pipeline, o un experto nuevo que aporta otro modelo. |
| **Plasticidad** | `Replicate` | La misma función en otro sitio: más redundancia y throughput sin cambiar el modelo. |
| **ADN compartido** | `base_model` del payload | Dos adaptadores de modelos distintos no se pueden fusionar: se rechazan. |
| **Rechazo inmunitario** | `TelomeraseError` | Un adaptador con rango o capas incompatibles se rechaza en lugar de corromper el modelo. |
| **Organismo** | `SwarmPlan` | El cuerpo completo: qué nodo ejecuta qué tramo de qué copia. |

---

## 3. Modos de operación: cuatro, no tres

| Modo | Cuándo | Qué hace | Estado |
| --- | --- | --- | --- |
| **Nodo autónomo** | Un equipo trabaja solo con su IA local. | Ejecuta sus fragmentos y entrena su adaptador; no depende del enjambre. | — |
| **Enjambre** | 2–100 equipos en la misma LAN. | `N` pipelines concurrentes con réplicas por capa; el router elige la copia más barata por modelo. | `healthy` |
| **Crecimiento** | Se añade hardware. | `growth_decision` decide replicar, extender profundidad o añadir experto, sin reiniciar. | `healthy` |
| **Degradado** | Cae un nodo sin réplica completa. | Reencamina a la réplica, empalma por capa o sirve `ncm-tiny`. Nunca detiene el servicio salvo que no quede ningún nodo vivo. | `degraded` |

---

## 4. Fundamento técnico

| Referencia | Qué aporta al diseño |
| --- | --- |
| **Mesh LLM** | Distintos nodos sirven modelos distintos simultáneamente y se enrutan por el campo `model` de la petición. Es la base del **Pilar A**: `route_request(model_id, …)` filtra pipelines por modelo en lugar de mezclarlos. |
| **PipeBoost / SOLLOL** | Múltiples peticiones se distribuyen en paralelo por el clúster. Confirma que la concurrencia entre copias es la palanca correcta, y que el coste por salto debe medirse, no suponerse. |
| **Growing Transformers** | Composición modular y expansión capa a capa sobre un sustrato congelado. Justifica `ExtendDepth`: añadir capas sin reentrenar lo que ya funciona. |
| **Composition of Experts (CoE)** | Muchos modelos pequeños juntos igualan o superan a uno monolítico. Justifica `AddExpert` y que el router mantenga pipelines de modelos distintos. |
| **FSENNL** (Federated Self-Expanding Neural Network Learning) | Puntuación de extensión que combina información de Fisher con perfiles de dispositivo para decidir **cuándo y dónde** expandir. HECATE implementa la mitad observable desde el plano de control: `score = w_vram·vram + w_ram·ram + w_npu·npu − w_lat·latency`. |
| **FedAvg / FedMerge** | Promedio federado de pesos con emparejamiento de capas. Justifica `merge_payloads`: el peso de cada nodo es su número de muestras locales. |

La sección 6 mide lo que el diseño promete; la sección 9 dice lo que **no** promete.

---

## 4.bis Los cinco upgrades de la v4

La v4 no cambia el diseño de tres pilares: **estresa las tres piezas donde el cuello de
botella estaba mal resuelto**. Cada upgrade tiene su documento de investigación con las
cifras, su procedencia y lo que falta por medir.

| # | Upgrade | Módulo | Documento |
| --- | --- | --- | --- |
| 1 | Transporte con abstracción y sonda RDMA | `mesh-worker-net::transport` | [`docs/deep-research/latency.md`](docs/deep-research/latency.md) |
| 2 | Partición de grano fino (cabezas + sub-bloques FFN) | `mesh-scheduler::partition` | [`docs/deep-research/decomposition.md`](docs/deep-research/decomposition.md) |
| 3 | Sharding MoE con cero tráfico entre nodos | `mesh-scheduler::moe` | [`docs/deep-research/decomposition.md`](docs/deep-research/decomposition.md) |
| 4 | Crecimiento modular (composición, profundidad, fusión) | `hecate.telomerase.growth` | [`docs/deep-research/growth.md`](docs/deep-research/growth.md) |
| 5 | JEV como plano de decisión (System One) | `mesh-orchestrator::jev` | [`docs/deep-research/jev.md`](docs/deep-research/jev.md) |

### Lo que la v4 añade, en una tabla

| Antes (v3) | Ahora (v4) |
| --- | --- |
| gRPC sin alternativa | `TransportEngine` con TCP real, sonda RDMA honesta y degradación visible |
| Corte por capas | `plan_fine_grained` evalúa capa, atención y atención+FFN |
| Sólo pipeline denso | `plan_moe_experts`: tronco replicado, expertos repartidos, 0 bytes por token |
| Telomerasa = LoRA + FedAvg | + `compose_experts`, `grow_depth`, `merge_with_nash` |
| Router numérico | + `JevClient` con *timeout* y *fallback* determinista |

### Dos comandos nuevos

```bash
# Partición de grano fino con su test de estabilidad de Lyapunov
./target/release/hecate-node fine --topology examples/swarm.json

# Reparto de expertos MoE (verifica 0 bytes de tráfico y equilibrio por nodo)
./target/release/hecate-node moe --topology examples/swarm.json --profile olmoe
```

### Y una advertencia que va en serio

**RoCEv2 no está implementado.** El trait, la sonda y la selección sí; el camino de datos
no. La razón está en `docs/deep-research/latency.md` §4: `libibverbs` no existe en Windows y
esta máquina no tiene ninguna NIC con RoCE, así que un motor RDMA sería código que no
compila ni se puede probar. Preferí dejarlo fuera y documentar la ruta exacta antes que
entregar un stub que parezca funcionar.

Lo mismo con **JEV**: el cliente está probado contra un servidor local, pero el contrato
(`POST /v1/systemone`) viene del informe del proyecto y **no se ha contrastado con el
servicio real**. Está aislado en `build_request` y `parse_decision` para que un cambio de
esquema no toque nada más.

---

## 4.ter Asignación plástica: cada nodo recibe su modelo

La v4 repartía un modelo dado. Eso falla cuando el parque va de un portátil de 2012 a una
workstation con dos GPU: el grande queda infrautilizado y el pequeño se atraganta. La v5
cambia la pregunta de "¿dónde reparto este modelo?" a **"¿qué variante corresponde a este
nodo, medido ahora?"**.

```text
  benchmark real  →  NodeCapabilityProfile  →  selector  →  ModelVariant  →  módulo cargado
        │                     │                    │              │
   matmul, memoria,      tier + procedencia   filtros duros    cuantización
   disco, red            de cada campo        + banda de       empaquetada
   (medido)              (measured/detected)  calidad          (int4/ternary)
```

| Pieza | Módulo | Documento |
| --- | --- | --- |
| Perfilado por benchmark y clasificación por tiers | `mesh-profiler` | [`profiling.md`](docs/data-architecture/profiling.md) |
| Catálogo de variantes y selector device-aware | `mesh-scheduler::{model_zoo, selector}` | [`model-zoo.md`](docs/data-architecture/model-zoo.md) |
| Cesión de recursos al host (degradar / pausar) | `mesh-orchestrator::host_guard` | [`host-coexistence.md`](docs/data-architecture/host-coexistence.md) |
| Abstracción de hardware y sus huecos | — | [`modularity.md`](docs/data-architecture/modularity.md) |
| Catálogo versionado (contrato Rust ↔ Python) | `examples/model-zoo.json` | — |

### El mismo catálogo, tres respuestas

Con el catálogo de referencia y el objetivo equilibrado:

| Nodo | VRAM | Variante | Huella de pesos |
| --- | --- | --- | --- |
| Geekom (2× 3080) | 24 GB | `ncm-chat-int8` | 3.50 GB |
| ThinkPad T14 | 6 GB | `ncm-chat-int4` | 1.75 GB |
| Portátil antiguo | 0 GB | `ncm-chat-ternary` | 0.30 GB |

Y cuando el host se ocupa, el nodo cede en lugar de competir:

```bash
./target/release/hecate-node profile          # benchmarks reales + tier
./target/release/hecate-node zoo --task chat  # qué variante le toca a este nodo
./target/release/hecate-node guard --ramp     # int8 → int4 → ternary → pause → recupera
```

### Tres cosas que no se asumen

1. **Ningún número del perfil es un valor típico.** Cada campo lleva su origen
   (`measured`/`detected`/`declared`/`absent`), y un TOPS de NPU declarado no se confunde con
   un GFLOPS medido.
2. **Ningún dato del catálogo es una promesa.** `resident_gb` se calcula de los parámetros y
   la cuantización, y una variante cuyos mínimos no cubran su huella se rechaza al cargar el
   catálogo.
3. **Ninguna degradación sube de huella.** Bajar de nivel se filtra por memoria y se hace un
   paso cada vez; un test de rampa lo verifica, porque la primera versión *subía* de `int4` a
   `int8` y lo detectó el test, no una revisión.

---

## 5. Arquitectura: dos planos y un contrato

```mermaid
flowchart TB
    subgraph CTRL["Plano de control · Rust + Tokio"]
        direction LR
        DISC["mesh-discovery<br/>mDNS + NodeProfile"]
        SCHED["mesh-scheduler<br/>plan_swarm + growth"]
        ROUTER["mesh-router<br/>route_request + failover"]
        ORCH["mesh-orchestrator<br/>Swarm + telomerase_round"]
        WORKER["mesh-worker-net<br/>bucle de red + clientes gRPC"]
        NODE["hecate-node<br/>serve · orchestrate · swarm · swarm-sim · swarm-live · bench"]
        DISC --> SCHED --> ROUTER --> ORCH --> WORKER
        NODE -.-> ORCH
    end

    subgraph CONTRACT["Contrato · proto/hecate.proto"]
        PB["service DataPlane<br/>Describe · Health · Forward · Profile<br/><br/>service Telomerase<br/>Extract · Merge · Apply · Stats"]
    end

    subgraph DATA["Plano de datos · Python + PyTorch"]
        direction LR
        TOK["ncm_tokenizer<br/>VQ-VAE residual"]
        FRAG["ncm_transformer<br/>RMSNorm + SDPA + SwiGLU"]
        TEL["telomerase<br/>LoRA + FedAvg"]
        SRV["dataplane<br/>servidor gRPC"]
        TOK --> SRV
        FRAG --> SRV
        TEL --> SRV
    end

    WORKER ==>|"Forward (ruta crítica)"| PB
    ORCH ==>|"Extract / Merge / Apply (ruta fría)"| PB
    PB ==> SRV
```

### Reparto de responsabilidades

| Capa | Lenguaje | Qué hace | Qué **no** hace |
| --- | --- | --- | --- |
| `crates/core/mesh-profiler` | Rust | Perfila el nodo (GFLOPS, ancho de banda, disco, red) con procedencia por campo. | No mide otros nodos. |
| `crates/core/mesh-scheduler` | Rust | `NodeProfile`, `plan_swarm` (N pipelines), `growth_decision`, model zoo y selector de variante. | No mueve bytes. |
| `crates/core/mesh-router` | Rust | `route_request` por modelo, `failover_in_swarm` por redundancia. | No ejecuta capas. |
| `crates/core/mesh-orchestrator` | Rust | `Swarm` (plan + telemetría + crecimiento), `telomerase_round` y `host_guard`. | No hace matemáticas de tensor. |
| `crates/core/mesh-worker-net` | Rust | Framing, pool de pares, clientes de `DataPlane` y `Telomerase`. | Nunca ejecuta un fragmento. |
| `python/hecate/ncm_*` | Python | Transformer y tokenizador en PyTorch. | No sabe nada del clúster. |
| `python/hecate/telomerase` | Python | LoRA, fusión federada, servicio gRPC. | No decide qué nodos participan. |

**Regla de oro:** si algo necesita saber *quién* ejecuta *qué*, vive en Rust. Si algo
necesita saber *cuánto mide un tensor*, vive en Python.

### Estructura del repositorio

```text
HECATE/
├── Cargo.toml                    # workspace: members, versión única, lints
├── justfile                      # superficie de tareas (just check / audit / build)
├── pyproject.toml                # paquete Python; la versión viene de Cargo.toml
├── llms.txt                      # descripción canónica para LLMs
├── .well-known/ai.txt            # manifiesto legible por máquina
├── CITATION.cff                  # metadatos de citación
├── CHANGELOG.md                  # Keep a Changelog
├── CONTRIBUTING.md               # ramas, commits y flujo de PR
├── proto/hecate.proto            # contrato único (DataPlane + Telomerase)
├── scripts/
│   ├── verify.sh                 # 21 pasos: Rust + Python + SCM + docs + laboratorio
│   ├── check_versions.py         # versión única (Cargo.toml como fuente)
│   ├── check-scaffolding.sh      # ficheros de política y recetas del justfile
│   ├── check-llms-txt.sh         # valida llms.txt y ai.txt
│   ├── check_hosting_links.py    # auditoría de enlaces sin autenticar
│   ├── check_docker_lab.py       # coherencia del laboratorio sin Docker
│   ├── emit_quant_fixture.py     # congela el cuantizador de Python
│   ├── emit_acceleration_fixture.py # congela la política del ADR 0001
│   ├── gen-proto.sh              # regenera stubs de Python
│   └── install-hooks.sh          # hook pre-push
├── docker/                       # laboratorio de comportamiento (red y failover)
│   ├── docker-compose.yml        # cinco servicios, subred fija, healthchecks
│   ├── Dockerfile.node           # plano de control + plano de datos
│   ├── Dockerfile.slm            # llama.cpp + Qwen2.5-0.5B-Instruct
│   ├── apply-netem.sh            # retardo, partición y limpieza con tc
│   └── test-failover.sh          # siete pasos, sale con 0 si pasan todos
├── docs/adr/                     # decisiones de política (0001, 0002)
├── crates/
│   ├── core/                     # API congelada para v1.0
│   │   ├── hecate-node/          # CLI (serve, plan, zoo, guard, bench…)
│   │   ├── mesh-proto/           # stubs generados del .proto
│   │   ├── mesh-discovery/       # mDNS, anuncia perfil y telomerasa
│   │   ├── mesh-profiler/        # perfilado real del nodo
│   │   ├── mesh-router/          # enrutamiento multi-modelo y failover
│   │   ├── mesh-scheduler/       # plan_swarm, model zoo, selector
│   │   ├── mesh-worker-net/      # bucle de red
│   │   └── mesh-orchestrator/    # Swarm + telomerase_round + host_guard
│   └── experimental/             # API inestable (hoy vacío, ver su README)
├── python/hecate/
│   ├── ncm_tokenizer/            # VQ-VAE residual
│   ├── ncm_transformer/          # fragmento NCM
│   ├── telomerase/               # adaptador LoRA + fusión federada
│   ├── dataplane/                # servicio gRPC
│   └── mesh/v1/                  # stubs generados
├── docs/
│   ├── architecture.md           # tres pilares
│   ├── scm.md                    # segmentación core/experimental y versionado
│   ├── hosting.md                # la organización PABLO-BOLADO como fuente canónica
│   ├── audit/                    # concurrencia, cuantización, seguridad de red
│   ├── benchmarks/               # hardware real y garantía con el host
│   └── performance/              # caminos calientes y cerrojos
├── tests/rust/                   # integración del plano de control
└── tests/python/                 # plano de datos y telomerasa
```

Documentación: [`docs/architecture.md`](docs/architecture.md) ·
[`docs/growth-protocol.md`](docs/growth-protocol.md) ·
[`docs/telomerase.md`](docs/telomerase.md) ·
[`docs/swarm-routing.md`](docs/swarm-routing.md) ·
[`docs/verify.md`](docs/verify.md)

---

## 6. Qué mide el diseño

Medido con `hecate-node swarm-sim` y `bench` en un portátil Intel Core Ultra 7 255H,
plano de datos en el mismo equipo.

### Enjambre: réplicas por capa según pipelines objetivo (3 nodos, 12 capas)

| Pipelines pedidos | Pipelines construidos | Réplicas mínimas | Estado |
| --- | --- | --- | --- |
| 1 | 1 | 1 | `healthy` |
| 2 | 2 | 2 | `healthy` |
| 3 | 3 | 3 | `healthy` |
| 8 | 3 | 3 | `saturated` (faltan nodos) |

### Crecimiento: decisión con 3 nodos y 2 pipelines

| Nodo que llega | Puntuación FSENNL | Decisión | Motivo |
| --- | --- | --- | --- |
| `old-tablet` (0 GB VRAM, 60 ms) | −2.0 | `Replicate` | No sostiene un tramo nuevo, pero sí una réplica. |
| `beast` (20 GB VRAM, 14 TOPS) | 20.9 | `ExtendDepth` | Capacidad para alargar el modelo. |
| `seer` (16 GB, telomerasa + IA local) | 49.9 | `AddExpert` | Aporta conocimiento distinto, no más cómputo. |

### Ciclo de vida completo (simulado y contra nodos reales)

```text
start     → 2 pipelines, healthy
kill gpu  → 1 pipeline,  degraded   (la petición sigue servida por la réplica)
add seer  → 2 pipelines, degraded   (experto añadido sin reiniciar)
add tablet→ 3 pipelines, degraded   (réplica añadida)
plan_valid = true
```

### Latencia y concurrencia (heredado del plano híbrido)

| Plano | p50 @ 1 | p99 @ 1 | Throughput @ 32 |
| --- | --- | --- | --- |
| Control aislado (`--mock`, 3 saltos) | 1.17 ms | 1.96 ms | 5 195 rps |
| Híbrido con PyTorch real | 13.11 ms | 18.39 ms | 87.8 rps |

Más del 90 % del tiempo de una petición es cómputo de tensor: el control no es el cuello de
botella, que es exactamente el objetivo de tenerlo en Rust. Metodología completa en
[`docs/benchmarks/methodology.md`](docs/benchmarks/methodology.md).

---

## 7. Guía de inicio rápido

### 7.1 Requisitos

```bash
# Toolchain Rust (plano de control)
winget install Rustlang.Rustup
rustup default stable-x86_64-pc-windows-gnu
winget install BrechtSanders.WinLibs.POSIX.MSVCRT   # linker GNU, sin Visual Studio
```

```bash
# Entorno Python (plano de datos)
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
```

Rust mínimo **1.88** (edición 2024, lo exige `tonic-prost` 0.14). Dependencias del plano de
datos: `torch>=2.4`, `grpcio>=1.66`, `protobuf>=5.28`, `numpy>=1.26`.

### 7.2 Compilar y verificar

```bash
cargo build --release
./scripts/verify.sh                # 21 pasos, Rust + Python + docs
./scripts/install-hooks.sh         # hook pre-push
```

### 7.3 Un nodo con IA local (telomerasa)

```bash
python -m hecate.dataplane \
  --node-id ncm-a --listen 127.0.0.1:50251 \
  --layers 0-5 --model ncm-base \
  --telomerase --adapter-rank 4 \
  --vram-gb 6 --ram-gb 32 --npu-tops 2 --latency-ms 2 \
  --local-model ncm-base
```

El nodo anuncia su perfil (RPC `Profile`) y expone `Extract`/`Merge`/`Apply` en el mismo
puerto que la inferencia.

### 7.4 Planificar el enjambre sin levantar nada

```bash
./target/release/hecate-node swarm --topology examples/swarm.json
```

Devuelve los pipelines, el mapa de redundancia y la decisión de crecimiento para cada nodo
de `newcomers`.

### 7.5 Simular el ciclo de vida (sin red)

```bash
./target/release/hecate-node swarm-sim \
  --topology examples/swarm.json --kill gpu --pipelines 2
```

Cada paso (`start`, `failover`, `growth`), el estado resultante y si el plan final valida.

### 7.6 Ciclo de vida contra nodos reales

```bash
# Terminal 1 y 2: dos planos de datos con telomerasa (puertos 50251 y 50252)
# Terminal 3:
./target/release/hecate-node swarm-live \
  --topology examples/swarm-live.json --merge
```

Descubre perfiles por gRPC, planifica, integra el nodo nuevo y ejecuta una ronda de
telomerasa: recolecta de cada nodo, fusiona y reparte.

### 7.7 Enjambre con inferencia real

```bash
./target/release/hecate-node orchestrate --topology examples/topology.json --serve
./target/release/hecate-node bench --data-plane http://127.0.0.1:50251 \
  --nodes 3 --layers 12 --requests 400 --concurrency 1,4,8,32 --json
```

### 7.8 La telomerasa desde Python

```python
from hecate.ncm_transformer.layer_fragment import FragmentConfig, NcmLayerFragment
from hecate.telomerase import LoraConfig, TelomeraseAdapter, merge_payloads

adapter = TelomeraseAdapter(
    NcmLayerFragment(FragmentConfig(layer_start=0, layer_end=1)),
    LoraConfig(rank=4, alpha=8.0),
)
history = adapter.fit_local(pares_locales, epochs=30)  # datos que no salen del nodo
payload = adapter.extract_local_payload(node_id="nodo-a", samples=len(pares_locales))
colectivo = merge_payloads([payload, otro_payload])  # FedAvg por muestras
adapter.apply_to_swarm(colectivo)  # adopta el conocimiento
```

---

## 8. Verificación local (sin CI en la nube)

Este repositorio **no contiene `.github/workflows/`** y no se apoya en GitHub Actions,
CircleCI, GitLab CI ni Travis. Tres razones:

- **Soberanía**: el criterio de calidad vive en el repositorio y se ejecuta en tu máquina.
- **Coste cero**: sin minutos de CI, sin cuotas, sin runners que cambian de versión.
- **Independencia del forge**: si mañana el proyecto se migra, la verificación sigue igual.

Y una razón específica de este proyecto: **una arquitectura híbrida que solo verifica Python
dejaría el código más crítico sin red**. El bucle de red, el planificador del enjambre y el
protocolo de crecimiento están en Rust; los tensores están en Python. Verificar solo la
mitad sería un espejismo.

```bash
just check     # lint + test de los dos planos + coherencia del laboratorio Docker
just audit     # además: versión, andamiaje, llms.txt y verify.sh
./scripts/verify.sh
```

| Paso | Comando | Qué garantiza |
| --- | --- | --- |
| 1 | `ruff check` | Sin imports muertos ni patrones sospechosos en Python. |
| 2 | `ruff format --check` | Formato estable. |
| 3 | `mypy` (estricto) | Contratos de tipos reales en `python/hecate`. |
| 4 | `pytest --cov` | **277 tests** del plano de datos y telomerasa, cobertura ≥ 70 %. |
| 5 | `gen-proto.sh --check` | Los stubs de Python no derivan del `.proto`. |
| 6 | `emit_quant_fixture.py --check` | El fixture de paridad sigue describiendo lo que hace el cuantizador. |
| 7 | `emit_acceleration_fixture.py --check` | El ratio de aceleración del ADR 0001 coincide en los dos planos. |
| 8 | `cargo fmt --all --check` | Formato de Rust. |
| 9 | `cargo clippy --all-targets -- -D warnings` | `unsafe_code = forbid`, `missing_docs = deny`, `clippy::all = deny`. |
| 10 | `cargo clippy -- -W clippy::pedantic` | Sin avisos fuera de la lista justificada en `Cargo.toml`. |
| 11 | `cargo test --workspace` | **721 tests** de unidad, integración y *doctests*. |
| 12 | `cargo build --release -p hecate_node` | El binario compila y enlaza con el linker GNU. |
| 13 | `bench` en debug | El binario de debug se niega a medir (y se comprueba que se niega). |
| 14 | `check_versions.py` | La versión coincide en Cargo.toml, pyproject, CHANGELOG y CITATION. |
| 15 | `check-scaffolding.sh` | Ficheros de política, visibilidad y recetas del `justfile`. |
| 16 | `check-llms-txt.sh` | `llms.txt` y `.well-known/ai.txt` válidos. |
| 17 | `check_docker_lab.py` | El laboratorio Docker es coherente (sintaxis, compose, puertos, `.dockerignore`). |
| 18 | `check_metrics.py` | Las cifras de `README`, `llms.txt`, `ai.txt` y el sitio coinciden con `examples/metrics.json`. |
| 19 | `check-css-classes.py` | Toda clase usada en el HTML del sitio tiene al menos una regla CSS. |
| 20 | `check_hosting_links.py --offline` | Los enlaces internos resuelven (sin red). |
| 21 | comprobación de docs | `README.md` y `docs/*.md` existen y no son esqueletos. |

El paso 17 comprueba el laboratorio **sin ejecutarlo**: esta máquina no tiene Docker, así que
lo verificado es su coherencia estática, no que los contenedores arranquen. Lo pendiente está
declarado en [`docs/benchmarks/docker-lab.md`](docs/benchmarks/docker-lab.md).

Variables: `COVERAGE_MIN`, `SKIP_RUST=1`, `PYTHON=...`, `CARGO=...`. El hook `pre-push`
invoca `verify.sh` y aborta el `git push` si algo falla. Guía completa en
[`docs/verify.md`](docs/verify.md).

---

## 9. Limitaciones honestas

- **El crecimiento en inteligencia es gradual, no instantáneo.** Fusionar un adaptador
  mejora el comportamiento en la dirección de los datos locales; no convierte un modelo
  pequeño en uno grande. Hacen falta muchas rondas y datos representativos.
- **Promediar puede empeorar a un nodo.** FedAvg no garantiza que todos mejoren: dos nodos
  con distribuciones opuestas producen un punto intermedio que puede ser peor que ambos
  extremos. Mitigarlo exige ponderación por pérdida o agrupación de adaptadores; hoy no está.
- **La latencia de red sigue siendo el límite físico.** Cada salto añade milisegundos; con
  WiFi la cola se dispara. Ethernet es requisito, no recomendación.
- **La heterogeneidad exige perfiles precisos.** Un `vram_gb` mal declarado hace que el
  planificador coloque un tramo que no cabe. El perfil se puede falsear y HECATE no lo
  verifica.
- **`ExtendDepth` no reentrena el sustrato.** El planificador decide *dónde* crecer; las
  capas nuevas hay que ajustarlas aparte.
- **Un experto no sustituye al modelo base.** Son pipelines de modelos distintos; el router
  no los mezcla aunque el experto esté ocioso.
- **No hay verificación de procedencia en la telomerasa.** La fusión valida *forma*, no
  *calidad*: un nodo podría ceder un adaptador envenenado. Aceptable en una LAN de
  confianza; inadmisible en un clúster abierto.
- **El failover no migra estado.** Una petición en vuelo cuyo nodo cae a mitad de pipeline
  se pierde; el cliente reintenta, no se reanuda.
- **El reparto de carga es reactivo.** El coste usa el último EWMA, no el estado inmediato:
  con picos muy cortos, varias peticiones pueden elegir la misma copia antes de que su
  coste lo refleje.

---

## 10. Plan de 4 semanas

| Semana | Entregable | Criterio medible |
| --- | --- | --- |
| **1 · Enjambre** | `mesh-discovery` con perfil, `plan_swarm` con N pipelines y `redundancy_map`. | 2 pipelines concurrentes con 3 nodos; todas las capas con 2 réplicas; plan determinista. ✅ |
| **2 · Enrutamiento y failover** | `route_request` por modelo, `failover_in_swarm`, esqueleto del orquestador. | Matar un nodo no detiene las peticiones: se sirven por la réplica de otra copia. ✅ |
| **3 · Telomerasa** | LoRA, fusión federada, servicio gRPC. | Un adaptador entrenado en un nodo mejora a otro que nunca vio esos datos. ✅ |
| **4 · Crecimiento** | `growth_decision` + `apply_growth` + ciclo completo en el orquestador. | Añadir un nodo simulado produce `Replicate`/`ExtendDepth`/`AddExpert` sin reiniciar; plan final válido. ✅ |

Hitos posteriores: presupuesto de latencia en el planificador, descubrimiento mDNS con
rebalanceo automático, batching en el plano de datos, ponderación por pérdida en la fusión,
y transporte con `io_uring` sobre Unix.

### Qué viene después

El plan de cuatro semanas está cumplido; lo que queda por hacer vive en
[`docs/roadmap.md`](docs/roadmap.md), que es la **fuente de verdad de la numeración**. La
versión actual es **0.8.1** y la siguiente es **0.9.0** (scheduling heterogéneo tipo Halda),
seguida de federación de motores, MoE expert sharding, telomerasa funcional, crecimiento por
profundidad y transporte QUIC, hasta `1.0.0`.

La deuda conocida que condiciona ese orden —el guardián de host sin cablear, el laboratorio
Docker sin ejecutar, los perfiles de los tres nodos sin medir— está inventariada en
[`docs/audit/residual-2026-10-23.md`](docs/audit/residual-2026-10-23.md).

---

## 11. Artefactos y releases

Cada *release* del repositorio distribuye:

- **Checkpoints NCM** (`*.pt`) para `NcmLayerFragment.load()` y `NcmTokenizer.load()`.
- **Adaptadores de ejemplo** (`*.adapter`) listos para `apply_to_swarm`.
- **Binarios** de `hecate-node` para Linux/macOS/Windows.
- **Resultados de benchmark** reproducibles según
  [`docs/benchmarks/methodology.md`](docs/benchmarks/methodology.md).

Los ficheros grandes nunca se versionan con el código. La web del proyecto vivirá en
`hecateforge.com`; hasta entonces, la sección *Releases* de este repositorio es la única
fuente de artefactos.

---

## 12. Licencia

MIT — ver [`LICENSE`](LICENSE). Copyright (c) 2026 PABLO-BOLADO / HECATE contributors.
