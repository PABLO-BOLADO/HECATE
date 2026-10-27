# 00 · Inventario verificado del repositorio

> **Qué es este documento.** El inventario de lo que **existe de verdad** en el árbol de
> `main`, leído del código fuente y no de los README. Cada afirmación lleva ruta y línea.
> Donde el código contradice a la documentación, se dice y se citan ambos lados.
>
> **Sesión:** 2026-10-27 · rama `main` · estado de partida `v1.3.0-2-gb1f5f9e`.
> **Naturaleza:** documento de análisis. No modifica código de producción.

---

## 0.0 Estado del árbol en el momento de la auditoría

| Hecho | Valor | Cómo se comprobó |
| --- | --- | --- |
| Versión declarada | `1.3.0` | `Cargo.toml:16` |
| Etiqueta más reciente | `v1.3.0` (commit `e3dd167`) | `git tag --list --sort=-v:refname` |
| Posición de `HEAD` | **`v1.3.0-2-gb1f5f9e`** — 2 commits **por delante** de la etiqueta | `git describe --tags` |
| Etiquetas locales | 18 | `git tag --list` |
| Crate de control | 8 (7 de dominio + `hecate-node`) | `crates/core/*/src` |
| Ficheros `.rs` en `crates/core/*/src/` | 66 | recuento del árbol |
| Ficheros `.py` en `python/hecate/` | 32 (excluye `mesh/v1/*` generado) | recuento del árbol |
| Directorio `docs/research/` | **no existía** antes de esta sesión | `Test-Path docs/research` → `False` |
| Proceso externo activo | **sí**: `site/`, `tools/`, `justfile`, `docs/site-design.md` modificados; `docs/screenshots/`, `scripts/check_site_ux.mjs` sin seguimiento | `git status --porcelain` |

### Correcciones al briefing de la sesión

Tres afirmaciones del encargo **no coinciden con el árbol** y se dejan escritas para que
nadie las herede como ciertas:

1. **«tag `v1.3.0` en `HEAD`»** — falso. `HEAD` está dos commits por delante de la etiqueta
   (`v1.3.0-2-gb1f5f9e`). Los commits posteriores son de web (`b1f5f9e feat(web): …`), no de
   control ni de datos, pero la etiqueta **no** describe el árbol actual.
2. **«554 tests Rust»** — la documentación del propio repo dice **563** (`llms.txt:48`,
   `docs/benchmarks/final.md:45`), y una auditoría previa dice 437 (`docs/audit/estado-2026-10-23.md:198`).
   No se ha ejecutado la suite en esta sesión (§7 prohíbe ejecutar benchmarks nuevos; correr
   `cargo test` no es un benchmark, pero tampoco es necesario para un inventario). **Cifra sin
   verificar en esta sesión**; se usa 563 como la declarada por el repo.
3. **«18 tags locales y remotos»** — 18 locales, confirmado. La auditoría de push del 2026-10-27
   dice 17 locales / 17 remotos (`docs/audit/push-2026-10-27.md:5`): el tag 18 se creó después
   o no se empujó. **Estado remoto sin verificar en esta sesión.**

---

## 0.1 Árbol de módulos con su responsabilidad real

### Plano de control — `crates/core/`

#### `mesh-proto` (1 fichero)

| Ruta | Responsabilidad real (leída del código) | Ítems públicos clave |
| --- | --- | --- |
| `mesh-proto/src/lib.rs` | Reexporta los stubs gRPC generados (`tonic::include_proto!("hecate.mesh.v1")`) y define el códec de activaciones `f32` little-endian con validación de forma y tope de tamaño | `ActivationBuffer` :107 · `encode_activations` :185 · `MAX_ELEMENTS` :61 · `ActivationError` :68 |

#### `mesh-scheduler` (16 ficheros) — planificador **puro**, sin sockets

| Ruta | Responsabilidad real | Ítems públicos clave |
| --- | --- | --- |
| `lib.rs` | Declaración de módulos y reexportaciones (16 módulos) | `pub mod` :19-35 · reexports :37-76 |
| `assign.rs` | Reparto de capas con resto mayor y réplica de la cabeza | `assign_layers` · `rebalance` · `AssignOptions` :10 |
| `capacity.rs` | Capacidad declarada de nodo y puntuación | `NodeCapacity` :17 · `capacity_score` :131 |
| `error.rs` | Error del planificador | `ShardingError` :7 |
| `growth.rs` | Decide `Replicate` / `ExtendDepth` / `AddExpert` para un nodo nuevo | `GrowthAction` :34 (variantes `:56-64`) · `growth_decision` · `apply_growth` :262 · `merge_expert` :310 |
| `halda.rs` | Reparto **por tiempo** (Halda) y `uniform_plan` como referencia A/B | `HaldaOptions` :80 · `HaldaPlan` :184 · `assign_layers_halda` · `uniform_plan` |
| `interop.rs` | Puente perfil medido → perfil declarado | `MeasuredProfileExt` :63 · `servable_models` :88 · `From<&NodeCapabilityProfile>` :36 |
| `model_zoo.rs` | Catálogo versionado de variantes (cuantización → huella residente) | `ModelVariant` · `ModelZoo` · `Quantization` · `ReferenceDevice` |
| `moe.rs` | Colocación **round-robin** de expertos con tronco replicado, afinidad de sesión y auditoría de memoria | `MoEProfile` :47 · `plan_moe_experts` :375 · `route_session` :490 · `stable_hash` :358 · `MoEShardPlan` :214 |
| `moe_sharding.rs` | **Comprueba** invariantes del plan MoE; no planifica (declarado en :1-9) | `ShardingAudit` :29 · `audit` :79 · `is_traffic_free` :48 |
| `partition.rs` | Partición de grano fino (cabezas + sub-bloques FFN), coste energético, Lyapunov | `Granularity` :81 · `ModelProfile` :128 · `plan_fine_grained` :663 · `lyapunov_stability_check` :707 · `sustainable_rate` :717 · `MS_PER_LAYER` :50 · `J_PER_FLOP` :67 |
| `plan.rs` | Plan de sharding con mapa de réplicas por capa | `LayerRange` :11 · `ShardingPlan` :81 · `redundancy_map` :89 |
| `profile.rs` | Perfil **declarado** del nodo y puntuación de extensión de profundidad | `NodeProfile` :106 · `extension_score` :220 · `has_local_intelligence` :242 |
| `selector.rs` | Selector de variante con 3 filtros duros, presupuesto de latencia y predicción roofline | `select_variant` :485 · `predict_latency_ms` :432 · `TaskSpec` :143 · `with_latency_budget` :178 · `MAX_ACCURACY_LOSS` :66 |
| `swarm.rs` | Pipelines y plan de enjambre (N copias, etapas por nodo) | `Pipeline` :79 · `SwarmPlan` :191 · `plan_swarm_named` :367 · `pipeline_for_model` :219 |
| `weights.rs` | Pesos normalizados de la puntuación de capacidad | `CapacityWeights` :27 · `DEFAULT_WEIGHTS` :14 |

#### `mesh-router` (7 ficheros) — router determinista, sin red

| Ruta | Responsabilidad real | Ítems públicos clave |
| --- | --- | --- |
| `lib.rs` | Módulos y reexportaciones | `pub mod` :41-46 |
| `cost.rs` | Modelo de coste por nodo y por ruta | `RouteWeights` :21 · `RoutingRequest` :73 · `route_cost` :118 · `NodeStates` :221 |
| `state.rs` | Estado de nodo para el router (latencia, carga, capas, vivo) | `NodeState` :17 · `serves` :113 · `run_from` :125 |
| `route.rs` | Cadenas, puntuación, failover y traza | `best_chain` :63 · `score_route` :125 · `failover` :188 · `RoutingTrace` :345 |
| `session_hash.rs` | Afinidad sesión→nodo por **rendezvous hashing**; reubicación mínima | `SessionRouter` :34 · `node_for` :72 · `add_node` :83 · `remove_node` :99 |
| `swarm_route.rs` | Enrutado por `model_id` sobre el plan de enjambre, failover intra-enjambre y ruta degradada | `SwarmState` :35 · `route_request` :175 · `failover_in_swarm` :259 · `degraded_route` :433 |
| `error.rs` | Errores de enrutado | `RoutingError` :7 |

#### `mesh-discovery` (1 fichero) — **código muerto respecto al binario**

| Ruta | Responsabilidad real | Ítems públicos clave |
| --- | --- | --- |
| `mesh-discovery/src/lib.rs` | Registro de nodos con TTL + anuncio/navegación **mDNS** (`mdns-sd`) | `SERVICE_TYPE` :20 · `DiscoveredNode` :44 · `NodeRegistry` :161 · `MdnsDiscovery` :303 · `start` :416 · `discover` :480 |

> **Hallazgo.** `crates/core/hecate-node/Cargo.toml:18-31` **no declara** `mesh-discovery`
> como dependencia, y ninguna crate lo importa: solo aparece dentro de su propio fichero.
> El descubrimiento mDNS existe, compila y tiene tests de registro, pero **el binario que se
> publica no puede descubrir nada por red**. Los pares salen de un JSON de topología o de
> `--route`.

#### `mesh-worker-net` (13 + 7 ficheros)

| Ruta | Responsabilidad real | Ítems públicos clave |
| --- | --- | --- |
| `lib.rs` | Módulos, reexportaciones, utilidades de test | `pub mod` :36-48 · `testing::free_port` :75 |
| `client.rs` | Cliente TCP persistente de un worker: salud y forward de tramas | `WorkerClient` :52 · `HealthSnapshot` :22 · `health` :140 |
| `dataplane.rs` | Cliente gRPC del plano de datos con reconexión perezosa | `DataPlane` :41 · `forward` :128 · `describe` :171 · `profile` :204 · `health` :152 |
| `error.rs` | Error del crate | `WorkerError` :7 |
| `frame.rs` | Trama: dos longitudes `u32` BE + cabecera JSON + payload binario | `Frame` :181 · `HopHeader` :68 · `Op` :32 · `MAX_PAYLOAD_BYTES` :27 |
| `gate.rs` | Compuerta pause/resume consultada en el camino caliente | `ServiceGate` :72 · `PAUSED_REJECTION` :40 |
| `kv_cache.rs` | **Cuantizador** simétrico por bloques (i8 + escala `f32`). No es un almacén de KV | `quantize` :83 · `dequantize` :116 · `reconstruction_error` :139 |
| `mock.rs` | Implementación **del servicio gRPC** `DataPlane` en memoria | `MockDataPlane` :24 · `impl DataPlane` :94 |
| `pool.rs` | Pool de **sockets** TCP ociosos por vecino (no es un pool de modelos) | `PeerPool` :29 · `IDLE_PER_PEER` :25 |
| `telomerase.rs` | Cliente gRPC de telomerasa (extract/merge/apply/stats) | `Telomerase` :30 · `extract` :110 · `merge` :136 · `apply` :158 |
| `transport.rs` | `TransportEngine` + `TcpEngine`; sonda RDMA y degradación explícita | `TransportEngine` :166 · `TcpEngine` :252 · `probe_rdma` :351 · `open_strict` :444 |
| `transport_quic.rs` | **Política** de elección TCP/QUIC; QUIC no está implementado | `Transport` :48 · `recommend` :124 · `QuicConfig` :101 |
| `worker.rs` | Bucle de red del nodo: acepta trama, llama al plano de datos, reenvía; EWMA, token, compuerta | `Worker` :306 · `WorkerConfig` :58 · `serve_with_shutdown` · `set_routing` :204 |

##### `mesh-worker-net/src/backend/` — frontera de motores

| Ruta | Responsabilidad real | Rutas HTTP exactas |
| --- | --- | --- |
| `backend/mod.rs` | Contrato `InferenceBackend`, `BackendKind`, DTOs, fábrica | — (rutas documentadas :22-24) |
| `backend/http.rs` | Cliente HTTP/1.1 mínimo: solo `http://`, sin TLS, sin keep-alive, sin reintentos | `"POST {path}"` :117 · `"GET {path}"` :141 |
| `backend/llama_cpp.rs` | Adaptador `llama.cpp` | `POST /completion` :31, :86 · **`GET /health`** :114-115 |
| `backend/openai.rs` | Dialecto OpenAI compartido | `POST /v1/completions` :12, :126 · `POST /v1/chat/completions` :15 · **`GET /v1/models`** :161-162 |
| `backend/vllm.rs` | vLLM = `OpenAiCompatible { chat:false }` | hereda `/v1/completions` |
| `backend/mlc.rs` | MLC-LLM = `OpenAiCompatible { chat:true }` | hereda `/v1/chat/completions` |
| `backend/mock.rs` | Motor determinista en memoria, sin red | — |

#### `mesh-orchestrator` (8 ficheros)

| Ruta | Responsabilidad real | Ítems públicos clave |
| --- | --- | --- |
| `lib.rs` | `Cluster`: un worker **por nodo en el mismo proceso**, sondeo de salud, failover, `forward` | `Cluster` :315 · `ClusterConfig` :130 · `ClusterState` :77 · `monitor_loop` :635 · `handle_failure` :650 · `rewire` :460 |
| `backend_selector.rs` | Política de motor por perfil (VRAM ≥ 12 GB → vLLM; NPU → MLC; resto → llama.cpp) | `select_backend` :45 · `VLLM_VRAM_THRESHOLD_GB` :30 |
| `host_guard.rs` | Guardián del host con histéresis y degradación escalonada | `HostResourceGuard` :143 · `enforce` :411 · `NodeWorker` :666 · `AdaptiveWorker` :570 |
| `jev.rs` | Cliente de decisión externo (System One) + degradación a router determinista | `JevClient` :386 · `DEFAULT_ENDPOINT` :50 · `DEFAULT_TIMEOUT` :56 · `decide_route` :484 |
| `speculative.rs` | **Simulación** de decodificación especulativa (RNG sembrado, muestreo por rechazo) | `SpeculativeConfig` :32 · `SeededRng` :74 · `speculative_round` :124 · `simulate` :205 · `expected_acceptance` :171 |
| `supervisor.rs` | Convierte decisiones en pausas reales; **sin recarga en caliente** | `GuardSupervisor` :137 · `GatedWorker` :85 · `PauseOnlyWorker` :300 · `NO_HOT_SWAP` :285 |
| `swarm.rs` | Ciclo de vida del enjambre en memoria | `Swarm` :140 · `mark_down` :253 · `add_node` :315 |
| `telomerase.rs` | Ronda extraer → fusionar → aplicar sobre un trait de enlace | `TelomeraseLink` :43 · `GrpcTelomeraseLink` :101 · `telomerase_round` :177 |

#### `mesh-profiler` (12 ficheros) — lo único que **mide**

| Ruta | Responsabilidad real | Ítems públicos clave |
| --- | --- | --- |
| `lib.rs` | Módulos y reexportaciones | `pub mod` :45-58 |
| `bench.rs` | Benchmarks **reales**: matmul, ancho de banda, disco, eco TCP | `bench_matmul` :131 · `bench_memory` :185 · `bench_disk` :228 · `bench_network_latency` :287 · `MATMUL_SIZE` :33 |
| `capability.rs` | Perfil medido con procedencia por campo, tier y k-means determinista | `NodeCapabilityProfile` :240 · `FieldSource` :83 · `CapabilityTier` :153 · `kmeans` :537 |
| `detect.rs` | `sysinfo` + `nvidia-smi --query-gpu=name,memory.total` | `detect` :89 · `detect_nvidia` :151 |
| `detect_hal.rs` | Perfil medido → clase de silicio | `classify` :24 · `DISCRETE_VRAM_THRESHOLD_GB` :20 |
| `error.rs` | Error del perfilador | `ProfilerError` :7 |
| `hal.rs` | Abstracción de hardware por capacidades | `SiliconClass` :24 · `HardwareAbstraction` :79 · `effective_speedup` :121 |
| `host.rs` | Telemetría de host y contención por repetición de carga | `HostMetrics` :37 · `HostSampler` :190 · `contention_from_slowdown` :174 |
| `latency_predictor.rs` | Predicción de TPOT **sin cargar modelo**; se valida contra el simulador | `predict` :64 · `validate` :151 · `REFERENCE_TOKENS_PER_SECOND` :28 |
| `operator_split.rs` | Decide operador a operador GPU vs CPU | `OperatorSplit` :26 · `decide` :135 · `TRANSFER_MS_PER_GB` :22 |
| `profile.rs` | Orquesta detect + bench y clasifica tier | `profile_node_with` :89 · `ProfileOptions` :17 · `npu_tops = 0.0` :112 |
| `silicon_blocks.rs` | Simulador roofline por operador | `simulate` :92 · `OperatorKind` :49 |

#### `hecate-node` (1 fichero)

| Ruta | Responsabilidad real | Ítems clave |
| --- | --- | --- |
| `hecate-node/src/main.rs` | CLI completa con parseo manual (sin `clap`), 16 subcomandos, guardián en `serve` | `run` :86 · `require_release` :52 · `serve` :299 · `orchestrate` :1002 · `bench_engine` :1591 |

### Plano de datos — `python/hecate/`

#### `ncm_tokenizer` y `ncm_transformer`

| Ruta | Responsabilidad real | Ítems públicos clave |
| --- | --- | --- |
| `ncm_tokenizer/tokenizer_wrapper.py` | Cuantización vectorial **residual** por etapas: S libros de `[K, frame_dim]`, codificación por residuo encadenado, decodificación por suma de centroides, actualización de centroides por k-means online y reinicio de códigos muertos | `TokenizerConfig` :66 · `vocab_size` :100-102 · `VectorQuantizer` :125 · `NcmTokenizer` :246 · `encode_frames` :316 · `decode_codes` :332 · `train_codebooks` :377 |
| `ncm_transformer/__init__.py` | Reexporta solo `layer_fragment` | :5-21 |
| `ncm_transformer/layer_fragment.py` | Fragmento **ejecutable** de transformer denso causal: RMSNorm + atención causal + SwiGLU, sin cabeza y sin embeddings | `FragmentConfig` :66 · `NcmBlock` :146 · `NcmLayerFragment` :181 · `forward` :239 (bajo `@torch.no_grad()` :238) |

#### `dataplane`

| Ruta | Responsabilidad real | Ítems clave |
| --- | --- | --- |
| `dataplane/service.py` | Servicio gRPC `DataPlaneServicer`: Describe / Profile / Health / Forward sobre fragmentos sintéticos | `DataPlaneService` :170 · `PlaneSettings` :98 · `HardwareProfile` :68 · `Forward` :324 · `build_fragments` :390 · `EWMA_ALPHA` :35 |
| `dataplane/server.py` | Arranque gRPC, parseo de CLI, registro de servicios DataPlane (+ Telomerase opcional) en el mismo puerto | `build_server` :61 · `serve` :108 · `main` :154 · `MAX_WORKERS` :35 |
| `dataplane/__main__.py` | Entry point `python -m hecate.dataplane` | :11-14 |

#### `telomerase`

| Ruta | Responsabilidad real | Ítems clave |
| --- | --- | --- |
| `adapter.py` | LoRA **real** sobre `NcmLayerFragment`: envuelve `nn.Linear` en `LoraLinear`, entrena, extrae y aplica | `LoraLinear` :92 · `TelomeraseAdapter` :159 · `_attach` :196 · `fit_local` :311 · `apply_to_swarm` :418 |
| `lora_train.py` | Entrenamiento LoRA con split determinista, AdamW y parada temprana | `split_samples` :72 · `train_adapter` :101 · `TrainReport` :43 |
| `extract.py` | Extrae A/B como `dict[str, Tensor]` y resume | `extract_state` :49 · `describe_state` :69 |
| `merge.py` | Fusiona deltas efectivos `Δ=(α/r)·BA` con SVD truncada y **informe de degradación por tarea** | `merge_deltas` :107 · `merge_with_report` :226 · `MAX_DEGRADATION` :(0.05) · `MIN_IMPROVEMENT` |
| `apply.py` | Inyecta estado validado y **pliega** LoRA en los pesos base (destructivo) | `apply_state` :46 · `fold_into_base` :88 |
| `federated.py` | FedAvg ponderado por `samples`, con exigencia de mismo `base_model`/`rank`/`alpha` | `federated_average` :40 · `merge_messages` :78 · `merge_payloads` :165 |
| `codec.py` | Códec `AdapterTensor`/`AdapterPayload` `f32` LE con validación | `encode_tensor` :33 · `validate_payload` :118 · `MAX_ADAPTER_ELEMENTS` |
| `growth.py` | MoE post-entrenamiento **por promedio de logits**; pesos por utilidad; crecimiento de profundidad sobre `nn.Sequential` | `MixtureOfExperts` :124 · `nash_weights` :230 · `merge_with_nash` :260 · `GrowingSubstrate.grow_depth` :384 |
| `service.py` | Servicio gRPC `TelomeraseServicer`: Extract / Merge / Apply / Stats | `TelomeraseService` :36 · `Extract` :88 · `Merge` :111 · `Apply` :142 |

#### `growth`, `kv`, `model_zoo`, `mesh`

| Ruta | Responsabilidad real | Ítems clave |
| --- | --- | --- |
| `growth/depth.py` | Apila una capa residual inicializada a cero y entrena solo esa capa | `grow_depth` :154 · `GrownModel` :125 · `MAX_FORGETTING` :53 · `MIN_NEW_GAIN` :56 |
| `growth/compose.py` | **Composición de salidas** (no fusión de pesos): suma ponderada por `1/error` | `ComposeReport` :38 · `ComposedModel` :60 · `performance_weights` :96 · `compose` :125 |
| `kv/cachegen.py` | Cuantización por bloques con ancho de bits adaptativo + empaquetado de bits (sin entropía) | `PackedBlock` :58 · `PackedKv` :75 · `_width_for` :111 · `compress` :135 · `decompress` :199 · `DEFAULT_BITS` :43 |
| `model_zoo/catalog.py` | Catálogo de variantes y `Quantization`, serialización JSON | `Quantization` :33 · `ModelVariant` :130 · `ModelZoo` :283 · `reference()` :409 |
| `model_zoo/layers.py` | Módulos PyTorch con cuantización real (`QuantizedLinear`) sobre pesos **sintéticos** | `QuantizedLinear` :44 · `VariantTransformer` :150 · `build_variant_module` :223 |
| `model_zoo/profiles.py` | Espejo del perfil de capacidad del `mesh_profiler` | `NodeCapabilityProfile` :84 · `CAPABILITY_REFERENCE` :20 · `acceleration_ratio` :143 |
| `model_zoo/quantization.py` | int8 / int4 / ternario con empaquetado real de códigos | `quantize_int4` :65 · `pack_int4` :96 · `pack_ternary` :152 |
| `model_zoo/selector.py` | Réplica en Python del selector Rust, con carga de variantes en proceso | `DeviceAwareModelZoo` :142 · `select_for_node` :168 · `load_variant` :289 · `MAX_ACCURACY_LOSS` :(0.05) |
| `model_zoo/errors.py` | Excepción única | `ModelZooError` :11 |
| `mesh/__init__.py` | **Vacío** | — |

**Contrato Rust ↔ Python:** `examples/model-zoo.json`. Lo emite Rust (`hecate-node zoo --emit`),
lo consume Python (`catalog.py:380-390`) y lo verifica Rust (`tests/rust/tests/data_allocation.rs:32`).
Ambos lados además duplican el catálogo en código (`ModelZoo::hecate_reference` en Rust y
`ModelZoo.reference()` en `catalog.py:409`), que deben coincidir por construcción manual.

---

## 0.2 Traits públicos del plano de control y verificación real

En `crates/core/*/src/` hay **cinco** `pub trait`. Aviso global verificado: **no existe ni un
solo `#[ignore]` ni `#[cfg(feature = …)]` dentro de `crates/core/*/src/`**; los únicos
`#[ignore]` del proyecto están en `tests/rust/tests/backend_integration.rs:57,69,97,112,141,152`.

| Trait | Definición | Métodos | Implementaciones | ¿Contra servicio real? |
| --- | --- | --- | --- | --- |
| `InferenceBackend` | `backend/mod.rs:164` | `kind` :166 · `endpoint` :169 · `complete` :176 · `health` :186 | `LlamaCpp` `llama_cpp.rs:64` · `Vllm` `vllm.rs:52` · `Mlc` `mlc.rs:45` · `OpenAiCompatible` `openai.rs:112` · `MockBackend` `mock.rs:52` | **Solo `LlamaCpp`**, y únicamente en 6 tests `#[ignore]` gated por `HECATE_LLAMA_CPP_URL` (`backend_integration.rs:45`). `Vllm` y `Mlc` solo comprueban `kind()` (`vllm.rs:79-83`, `mlc.rs:78-82`). `openai.rs:155-159` declara por escrito que no están instalados. |
| `TransportEngine` | `transport.rs:166` | `backend` :168 · `expected_rtt` :171 · `stats` :174 · `send` :181 · `recv` :188 | `TcpEngine` `transport.rs:252` | **Sí, TCP en loopback**, solo en los tests del propio fichero. **Pero no tiene consumidores**: el bucle de servicio usa `pool.rs` sobre `TcpStream` crudo (`worker.rs:29`). `open`/`select_backend` no se llaman fuera de `transport.rs`. Sin motor RDMA (`open_strict(RoceV2)` → `Unsupported` :455-459) ni QUIC. |
| `AdaptiveWorker` | `host_guard.rs:570` | `profile` :572 · `zoo` :574 · `active_variant` :576 · `load_variant` :583 · `pause` :589 · `resume` :596 | `NodeWorker` `host_guard.rs:666` · `PauseOnlyWorker` `supervisor.rs:300` · `GatedWorker<W>` `supervisor.rs:85` | **Solo mock / sin evidencia** para recarga: `load_variant` solo clona la variante (`host_guard.rs:682-690`) y el que se usa en `serve` devuelve `Err(NO_HOT_SWAP)` (`supervisor.rs:305-307`) con zoo vacío (:297). La pausa sí llega a un socket (`tests/service_gate.rs:30-110`), con `DataPlane` apuntando a un puerto muerto. |
| `TelomeraseLink` | `telomerase.rs:43` | `extract` :49 · `merge` :56 · `apply` :64 | `GrpcTelomeraseLink` `telomerase.rs:101` · mocks en tests | **Sin evidencia.** No existe implementación Rust del servicio `Telomerase` en el repo, así que ningún test puede levantarlo. Único camino real: `swarm-live --merge` (`main.rs:970-999`), sin test. |
| `MeasuredProfileExt` | `interop.rs:63` | `to_node_profile` :65 · `to_node_profile_with_models` :71 | `NodeCapabilityProfile` (`interop.rs:74`) | Cálculo puro; tests con perfiles sintéticos. No aplica «servicio real». |

### Los cinco implementadores de motor, en una línea

- **`llama.cpp`** (`llama_cpp.rs:64`) — el único que ha hablado con un binario. La prueba está en
  el comentario de `llama_cpp.rs:109-112`, que documenta el bug histórico: `POST /health` daba 404
  y el `mock` en proceso lo ocultaba. Hoy usa **GET** (`:114-115`) y hay test de regresión
  (`http.rs:371-388`). **Los 6 tests que lo ejercitan están desactivados por defecto.**
- **`OpenAiCompatible`** (`openai.rs:112`) — la base compartida del dialecto OpenAI. Sus tests usan
  un `TcpListener` en proceso que simula el dialecto (`:184-310`), y el propio código admite que no
  se midió: «se corrige por especificación, no por medición, porque `vLLM` y `MLC` no están
  instalados en esta máquina» (`:155-159`).
- **`vLLM`** (`vllm.rs:52`) y **`MLC`** (`mlc.rs:45`) — nunca se han hablado. Su único test
  comprueba `kind()` (`vllm.rs:79-83`, `mlc.rs:78-82`).
- **`mock`** (`mock.rs:52`) — determinista, sin red. Es el que sostiene todos los benchmarks de
  pipeline.

> **Consecuencia para el diseño:** el trait de motores **no está cableado al camino de servicio**.
> `from_kind` solo se usa en `hecate-node bench-engine` (`main.rs:1640-1651`) y en tests. Un
> nodo sirve por gRPC `DataPlane`, no por HTTP de motor. Cualquier propuesta nueva que diga
> «el router elige entre motores» tiene que cerrar antes ese hueco.

---

## 0.3 ADRs: decisión y estado

| # | Fichero | Decisión en una línea | Estado literal | ¿Condición de reapertura? |
| --- | --- | --- | --- | --- |
| 0001 | `0001-acceleration-ratio.md` | `acceleration_ratio` = 1.00 GPU / 0.70 NPU / 0.35 CPU, y esa fracción fija el techo de cuantización | «Aceptado el 2026-10-24» (:5) | **No formal.** Dos `Abierto`: :156 (sustituir 0.35 por medida real), :161 (ROCm / Apple Silicon) |
| 0002 | `0002-host-guarantee.md` | El guardián mide CPU/RAM del sistema **y** del proceso, con umbrales separados | «Aceptado el 2026-10-24 … **no** cierra la garantía de latencia» (:5-7) | **No formal.** `Abierto` :127 («sigue sin cumplirse»), :154-156 |
| 0003 | `0003-halda-scheduling.md` | Repartir capas **por tiempo** (Halda) en lugar de por capacidad | «aceptado» (:3) | **No la declara.** Riesgos abiertos :43, :49, :65-68 |
| 0004 | `0004-backend-federation.md` | Un trait `InferenceBackend`, un motor por nodo según VRAM/NPU | «aceptado» (:3) | **No la declara.** «Es política, no medición» :44-45 |
| 0005 | `0005-moe-sharding.md` | Tronco replicado en todos los nodos + afinidad de sesión + KV int8 por bloque | «aceptado» (:3) | **No la declara.** «Lo que no está verificado» :79 |
| 0006 | `0006-telomerase.md` | La fusión se acepta o se rechaza **con un informe**, no con un promedio | «aceptado» (:3) | **No la declara.** Límites :64, :70-73 |
| 0007 | `0007-growth.md` | Crecer en profundidad exige residual y arranque en cero | «aceptado» (:3) | **No la declara.** Límite :72 |
| 0008 | `0008-transport.md` | Se implementa la **política** de QUIC; QUIC no | «aceptado, **con una parte bloqueada**» (:3) | **Sí, informal** (:90-96) |
| 0009 | `0009-transport-decision.md` | No hay pila QUIC en `v1.3.0`; sustituye parcialmente a 0008 | «aceptado» (:3), «Sustituye parcialmente» (:6) | **Sí, explícita y comprobable** (:42-45) |
| 0010 | `0010-free-threading-decision.md` | No se instala intérprete `3.14t` sin una tarea medida que lo justifique | «aceptado» (:3) | **Sí, explícita** (:47-50) |
| 0011 | `0011-tensorrt-decision.md` | `TensorRT-LLM` no entra; vLLM sigue siendo el motor de nodos con VRAM | «aceptado» (:3) | **Sí, explícita** (:37-39) |

### Inconsistencias documentales detectadas

1. **`docs/adr/README.md:46`** sigue listando 0008 como «Aceptado con bloqueo» y **nunca** lo
   marca como «Sustituido por 0009», aunque `0009:6` dice sustituirlo parcialmente y el propio
   formato del índice admite esa etiqueta (`README.md:20`).
2. **La garantía de ADR 0002 fue retirada por un benchmark, no por un ADR.** `host-guarantee.md:3-5`
   retira el `2,31×` y `:16` lo tacha; ADR 0002 nunca se marca como superado.
3. **Solo 3 de 11 ADRs tienen condición de reapertura explícita** (0009, 0010, 0011). Las 8
   restantes tienen «riesgos» o «lo que no sabemos», que es otra cosa. La regla de
   `docs/research/` (§5.4 del encargo) exigirá condición de reapertura a todo ADR nuevo.

---

## 0.4 Benchmarks: medido / predicho / no medido

Tabla consolidada. **MED** = medido en este equipo o contra un binario real · **PRE** = predicho
por un modelo de coste o roofline · **NO** = declarado como no medido.

| Métrica | Valor declarado | Dónde | Clase | Motivo si NO |
| --- | --- | --- | --- | --- |
| Cómputo fp32 (matmul 192³) | 34–37 GFLOPS | `benchmarks/hardware-real.md:35`, `llms.txt:49` | MED | — |
| Cómputo en debug | 0,49 GFLOPS | `benchmarks/methodology.md:15-16` | MED | — |
| Ancho de banda de memoria | 12–20 GB/s (oscila) | `benchmarks/hardware-real.md:38` | MED | — |
| Disco lectura / escritura | 1210 / 910 MB/s | `benchmarks/hardware-real.md:54` | MED | — |
| RTT loopback | 0,036 ms | `benchmarks/hardware-real.md:44` | MED (no representativo de LAN) | — |
| VRAM detectada | 6,4 GB | `benchmarks/hardware-real.md:39` | MED | — |
| NPU | 0,0, procedencia `absent` | `benchmarks/hardware-real.md:41` | NO | el perfilador no detecta NPU (`profile.rs:112`) |
| Huella del plano de control | CPU p50 8,11 %, RAM 0,017 % | `benchmarks/host-guarantee.md:13-15` | MED (3 nodos **en proceso**) | — |
| Pipeline 3 nodos, datos simulados | p50 0,39 / 0,89 / 2,68 ms; 2228 / 7852 / 11183 rps | `llms.txt:53-54` | MED (sobre `MockDataPlane`) | — |
| Garantía de latencia ≤ 2× | **retirada en `v1.3.0`** | `benchmarks/host-guarantee.md:3-5, :16, :267-268` | NO | «el `2,31×` era una muestra alta de una distribución ruidosa» |
| p95 plano de control bajo carga | mediana 1,52× (rango 1,24–2,31×) a c=32 | `benchmarks/host-guarantee.md:243-245` | MED, dispersa | 6 pares intercalados |
| p95 camino motor real | mediana 2,47× (rango 0,97–2,84×) a c=8 | `benchmarks/host-guarantee.md:257-262` | MED, dispersa | 4 pares; 1 par descartado por carga no aplicada |
| llama.cpp p50 (16 tokens, Qwen2.5-0.5B Q4_K_M) | 1155,8 ms | `benchmarks/backend-federation-real.md:52` | MED | — |
| Compresión KV (Rust int8/bloque) | 3,56× (128 B → 36 B) | `benchmarks/moe-sharding.md:53-55` | MED | — |
| Compresión KV (Python) | 3,556× / 4,741× | `benchmarks/transport.md:43-44` | MED | — |
| TPOT Halda vs uniforme | 1,00× / 6,97× / 9,77× | `benchmarks/halda.md:43-45` | **PRE** | «El TPOT no se ha medido en hardware» (:18) |
| Coste por operador GPU/CPU | 3,7× | `benchmarks/methodology.md:150-153` | **PRE** | «sale del modelo de coste» |
| Contraste predictor ↔ simulador | máx. 14,8 %, media 7,6 % | `benchmarks/final.md:37` | **PRE vs PRE** | ninguno validado en hardware (`portability-matrix.md:66-78`) |
| TPOT de 6 perfiles declarados | 14,09 … 128,15 ms | `portability-matrix.md:31-36` | **PRE** | «**Ninguno se ha medido en hardware**» (:3-4) |
| Coste por token de vLLM / MLC | «declarado» | `benchmarks/final.md:53` | NO | motores no instalados |
| Calidad de generación con KV cuantizada | — | `benchmarks/final.md:67` | NO | sin LM cargado |
| QUIC p50/p95 | — | `benchmarks/transport.md:11` | NO | no hay pila QUIC |
| Free-threading (`speedup`) | `nan` | `benchmarks/free-threading.md:35-36` | NO | intérprete con GIL; se emite `nan` en vez de un 1,0× falso |
| Laboratorio Docker (netem, failover) | 3 ms, 8 s, 25 s | `benchmarks/docker-lab.md:63-67` | NO | «No se ha ejecutado ni una vez» (:54) |
| Tráfico entre nodos con OLMoE en 2 contenedores | 0 B | `benchmarks/moe-sharding.md:12` | NO | sin Docker, sin pesos, sin 2 máquinas |
| OlMoE colocado 1024/1024, 342/341/341 | — | `benchmarks/methodology.md:166-169` | MED (invariante del plan, **no** captura de red :176-178) | — |
| «Tráfico cero por token» | `0` literal | `mesh-scheduler/src/moe.rs:263-265` | **constante de código**, no medición | — |

**Inconsistencias numéricas internas** (detectadas al cruzar ficheros, no corregidas por esta sesión):

- `final.md:40` dice «6 de 6 en **2,1 s**»; `backend-federation-real.md:37` dice «**2,36 s**».
- `hardware-real.md:35,38,54` (33,37 GFLOPS, 11,46 GB/s, 1210 MB/s) no coincide con el JSON que
  cita (`hardware-local.json:5,39-45`: 35,86 GFLOPS, 12,51 GB/s, 1388 MB/s).
- Los dos experimentos de garantía de `v1.3.0` usan **9 muestras por ventana**
  (`host-guarantee-control-2026-10-27.json:15-30`) frente a 46–47 de la primera campaña.

---

## 0.5 Mapa del modo dual local / clúster

### 0.5.1 ¿Dónde se decide el modo?

**En ningún tipo. En un `match` de la CLI.**

Búsqueda de `enum .*Mode`, `NodeRole`, `role:` en `crates/core/**/*.rs`: **cero resultados**.
`proto/hecate.proto` no tiene campo `role` ni `mode` (mensajes en `:21-202`).

El único punto de decisión es el despacho de subcomandos:

- `crates/core/hecate-node/src/main.rs:86-118` — `match args.first()`, con `serve` en `:88`,
  `orchestrate` en `:89`, `swarm-live` en `:93`, etc. Sin rama por defecto: subcomando
  desconocido es error duro (`:117`). **No hay fichero de configuración, ni variable de
  entorno, ni flag que fije un modo.**

Existe un `ClusterState` (`mesh-orchestrator/src/lib.rs:77-88`: `Initializing` / `Healthy` /
`Degraded` / `Failed` / `Stopped`), pero describe el **ciclo de vida de un objeto orquestador**,
no el rol de un nodo. Un `Worker` nunca lo consulta.

Definiciones de facto:

- **«local / standalone»** = `serve` (`main.rs:299`) con `--layers` cubriendo todo el modelo y
  sin entradas `--route`.
- **«clúster»** = `orchestrate` (`main.rs:1002`), que levanta `Cluster::start`, o `swarm-live`
  (`main.rs:871`).

### 0.5.2 ¿Dónde se conmuta?

**No se conmuta. No hay transición.**

- `serve` es un reenviador estático que bloquea hasta Ctrl-C: `main.rs:299-372`, `Worker::bind`
  en `:334`, `serve_with_shutdown` en `:364-366`. No llamada a `Cluster`, ni a `Swarm`, ni a
  descubrimiento. La tabla de reenvío es un `BTreeMap<u32, SocketAddr>` construido desde
  `argv` (`main.rs:308`, `worker.rs:66`).
- `orchestrate` construye un `Cluster` que lanza los workers **como tareas Tokio en el mismo
  proceso** (`mesh-orchestrator/src/lib.rs:353-421`, `tokio::spawn` en `:414`), no procesos
  `serve`.

La **única** reconfiguración en caliente es reescribir tablas de siguiente salto **dentro** de
un clúster ya arrancado: `lib.rs:460-505` (`rewire`) → `worker.rs:204-206` (`set_routing`), y
`handle_failure` (`lib.rs:650`) que puede mover `Healthy → Degraded` (`:702`) o `→ Failed` (`:680`).

> **Este es el gap que §1.3 y §3.1 tienen que cerrar.** Un proceso `serve` no tiene ninguna ruta
> de código capaz de enterarse de que existe un clúster.

### 0.5.3 ¿Qué estado se pierde al conmutar?

Versión escéptica, porque **la mitad de los ficheros que se suelen citar no guardan estado**:

| Concerniente | Fichero:línea | Qué guarda realmente | ¿Se pierde? |
| --- | --- | --- | --- |
| KV cache (Rust) | `mesh-worker-net/src/kv_cache.rs:43` | `QuantizedKv { blocks, len }` — un **cuantizador sin estado de sesión**, sin mapa, sin desalojo | **No hay nada que perder: no existe un almacén de KV en ejecución** |
| KV cache (Python) | `python/hecate/kv/cachegen.py:75` | `PackedKv` — códec de empaquetado de bits | **No hay almacén** |
| Afinidad de sesión | `mesh-router/src/session_hash.rs:34` | Solo la lista de nodos; el mapeo se **recalcula** (`node_for` :72) | **No hay tabla por sesión** |
| Estado de nodo del router | `mesh-router/src/state.rs:17` | Telemetría y EWMA | Sí, se pierde (se recalcula) |
| «Residencia de modelo» | `mesh-worker-net/src/pool.rs:29` | **Sockets TCP ociosos**, no modelos | Solo conexiones |
| Residencia de modelo (la real) | `python/hecate/model_zoo/selector.py:289-303` | `self._loaded[variant_id] = module` | **Sí, es el estado real** |
| Recarga en caliente | `mesh-orchestrator/src/supervisor.rs:285-286` | `NO_HOT_SWAP` — el código **declara** que no puede cambiar de variante | Bloqueante por diseño |
| Adaptadores (Rust) | `mesh-worker-net/src/telomerase.rs:30-33` | Un cliente gRPC y un canal cacheado | No |
| Adaptadores (real) | `python/hecate/telomerase/service.py:56` | Tensores LoRA en proceso | **Sí** |

> **Conclusión honesta.** Hoy lo único que se perdería en una conmutación es (a) la caché de
> módulos cargados en Python, (b) los tensores LoRA en Python, (c) los sockets ociosos del pool
> y (d) la telemetría EWMA. **El KV cache y la afinidad de sesión no existen como objetos en
> ejecución**, así que una máquina de estados que prometa «preservar el KV cache» estaría
> prometiendo algo que no hay.

### 0.5.4 Salud y heartbeat

| Camino | Mecanismo | Método |
| --- | --- | --- |
| Orquestador → nodo | Trama TCP propia `Op::Health` | **No es HTTP** (`lib.rs:607-620`, `client.rs:140-141`, `worker.rs:514`) |
| Orquestador → plano de datos Python | RPC gRPC `Health` | HTTP/2 (`dataplane.rs:152-154`) |
| Nodo → `llama.cpp` | `GET /health` | **GET** (`llama_cpp.rs:114-115`, con la razón escrita en `:109-112`) |
| Nodo → motor OpenAI-compatible | `GET /v1/models` | **GET** (`openai.rs:161-162`) |
| Servicio de decisión JEV | `POST /v1/systemone` | POST (decisión, no salud) (`jev.rs:50`, `:435`) |
| Guardián de host | Muestreo local, sin red | — (`supervisor.rs:212`, cableado en `main.rs:384-410`) |

`Health` y `Describe` están deliberadamente exentos de la compuerta de pausa (`worker.rs:494-497`):
solo `Forward` se rechaza.

**Descubrimiento:** existe `MdnsDiscovery` (`mesh-discovery/src/lib.rs:303`) con
`start()` en `:416` y `discover()` en `:480`, pero **no está enlazado** al binario (§0.1).

**Quórum: no existe.** Búsqueda de `quorum|majority|vote|raft|consensus` en `crates/core/**/*.rs`:
cero coincidencias reales (los únicos aciertos son la subcadena `raft` dentro de `draft`). No hay
elección de líder ni protocolo de membresía. Lo que hay es **replicación para failover**
(`mesh-scheduler/src/plan.rs:89` `redundancy_map`, y `handle_failure` en `lib.rs:650`), decidida
por un único proceso. Si el orquestador muere, **nadie re-elige**: no hay segundo cerebro, y por
tanto tampoco riesgo de split-brain.

**Presupuesto de latencia:** existe **solo como filtro offline** en la selección de variante
(`selector.rs:555-565`, `RejectReason::OverLatencyBudget`). **No hay deadline por petición**: el
mensaje `ForwardRequest` (`proto/hecate.proto:98-110`) no tiene campo de deadline, así que un
presupuesto no se puede propagar entre saltos. Solo hay timeouts fijos (`worker.rs:614-627`,
`jev.rs:56`).

---

## 0.6 Mapa de la política de expertos

### 0.6.1 «Experto» significa dos cosas distintas, y ambas existen

1. **Sub-módulo FFN de un mismo modelo MoE** — `mesh-scheduler/src/moe.rs`. `MoEProfile` (:47)
   describe `layers`, `experts_per_layer`, `active_experts`, `trunk_bytes`, `expert_bytes`;
   `ExpertSlot { layer, expert }` (:164-178) indexa un bloque de parámetros de **un** modelo.
   Presets `olmoe()` (:93-101) y `mixtral()` (:107-115).
2. **Modelo distinto dentro del enjambre** — «Composition of Experts», en
   `mesh-scheduler/src/growth.rs`: `GrowthAction::AddExpert { expert_id, model_id, reason }`
   (:56-64), disparado en `growth_decision_with` (:181-197) cuando
   `has_local_intelligence()` (`profile.rs:242`) es cierto. El protocolo tiene el campo
   `expert_id` (`proto/hecate.proto:76-77`).

> **Aviso verificado.** El segundo camino es prácticamente inalcanzable desde un nodo Python
> vivo: `dataplane/server.py:200-210` construye `PlaneSettings` **sin** `hardware=` ni
> `expert_id`, de modo que `service.py:251-262` anuncia los valores por defecto
> (`vram_gb=0.0`, `has_telomerase=False`, `local_models=[]`). Solo se dispara si el **JSON de
> topología lo declara** y `swarm-live` sobrescribe el perfil descubierto (`main.rs:884-891`).

### 0.6.2 Qué hay implementado y con qué algoritmo

| Fichero | Algoritmo real | ¿Hay gate / top-k? | ¿Hay pesos? |
| --- | --- | --- | --- |
| `mesh-scheduler/src/moe.rs:375-470` | Colocación **round-robin con paso** sobre nodos elegibles; comentario explícito «no por hash» (:414-416). Hash FNV-1a solo para **sesiones** (`route_session` :490-497) | **No** | **No.** `active_experts` es metadato |
| `mesh-scheduler/src/moe_sharding.rs:79` | No planifica: **audita** el plan recalculando lo alojado desde las declaraciones de nodo (:104-108) | — | — |
| `python/hecate/telomerase/growth.py:124` | `MixtureOfExperts`: promedio **denso** de logits con pesos `w_i` | **No** | Sí, normalizados (:154-158) |
| `python/hecate/growth/compose.py:125` | Composición de **salidas** ponderada por `1/error` con suelo 0,05 | **No** | Sí (`performance_weights` :96) |

### 0.6.3 ¿Hay selección por consulta o por skill?

**No existe.** Búsqueda de `embedding|semantic|classifier|intent|prompt_class` en `crates/core/**`:
solo etiquetas de tarea del catálogo (`model_zoo.rs:158,399,471,485`).

Lo que hay, y con qué clave:

| Función | Fichero:línea | Clave de selección | Algoritmo |
| --- | --- | --- | --- |
| `route_request` / `route_request_with` | `mesh-router/src/swarm_route.rs:175,187` | **igualdad exacta de `model_id`** | descarta pipelines con nodos muertos (:213-215), elige mínimo `pipeline_cost` (:143-167), desempata por `pipeline_id` (:220-224) |
| `route_session` | `mesh-scheduler/src/moe.rs:490` | `session_id` | FNV-1a módulo nodos activos |
| `SessionRouter::node_for` | `mesh-router/src/session_hash.rs:72` | `session_id` | rendezvous hashing |
| `decide_route` | `mesh-orchestrator/src/jev.rs:484` | servicio externo | POST JSON; valida `choice ∈ live` (:520-528); si falla, router determinista (:530-541) |
| `select_variant` | `mesh-scheduler/src/selector.rs:485` | `TaskSpec.task` (**un nombre**) + perfil medido | 3 filtros duros + puntuación |
| `select_backend` | `mesh-orchestrator/src/backend_selector.rs:45` | VRAM/NPU | tabla de umbrales |

`prompt_tokens` solo entra como **penalización de coste** (`swarm_route.rs:166-168`), nunca como
señal de contenido. Y `route_request` **no está en el camino caliente**: el worker reenvía por la
tabla estática (`worker.rs:605-606`), no consulta el router.

### 0.6.4 ¿Hay composición entre modelos distintos?

**Ausente**, con evidencia negativa:

| Capacidad | Realidad | Evidencia |
| --- | --- | --- |
| Composición a nivel de **salida** | Presente (no es fusión de pesos) | `growth/compose.py:69-90`, cabecera :1-19 «se combinan sus **salidas**, no sus pesos» |
| Media de adaptadores LoRA (mismas formas) | Presente, **solo mismo modelo base** | `telomerase/merge.py:107-163` exige nombres (:135-137) y formas (:138-141) idénticos |
| LoRA dentro del modelo base | Presente | `telomerase/apply.py:88` `fold_into_base` |
| Adaptador **entre familias** | **Bloqueado por comprobación explícita** | `telomerase/federated.py:100-107` error si `base_model` difiere |
| Fusionar pesos de dos checkpoints distintos | **No existe** | `grep merge_models\|model_merge\|slerp\|ties\|dare` → 0 |
| Stitching / empalme de capas de modelos distintos | **No existe** | `grep stitch\|splice` → 0 |

### 0.6.5 ¿Está `speculative.rs` conectado al router?

**No.** API pública en `mesh-orchestrator/src/speculative.rs`: `SpeculativeConfig` (:32),
`SeededRng` (:74), `speculative_round` (:124), `expected_acceptance` (:171),
`total_variation` (:180), `simulate` (:205). Único llamador: `hecate-node/src/main.rs:597-650`
(`speculative_cmd`, despachado en `:96`), sobre vectores de probabilidad sintéticos
(`main.rs:602-614`). El propio CLI etiqueta la ganancia como «predicha»
(`main.rs:646-650`). **Ninguna referencia desde `mesh-router`.**

---

## 0.7 Los cinco huecos que este inventario deja abiertos

1. **No existe tipo de modo de nodo ni punto único de decisión** (§0.5.1). El «modo» es el
   subcomando.
2. **No existe transición en ejecución entre local y clúster** (§0.5.2). `serve` no puede
   enterarse de que hay un clúster.
3. **La frontera de motores no está cableada al servicio** (§0.2). `InferenceBackend` solo lo usa
   `bench-engine`.
4. **El descubrimiento mDNS no está enlazado al binario** (§0.1). Los pares vienen de JSON.
5. **No hay selección de experto por consulta** (§0.6.3), y la variante «modelo distinto»
   (Composition of Experts) no puede dispararse desde un nodo Python real (§0.6.1).

Los documentos 01–07 construyen, sobre estos cinco huecos, la formalización y la propuesta.
