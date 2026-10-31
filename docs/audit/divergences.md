# Divergencias nombradas

> Casos en los que **el nombre promete más de lo que la mecánica hace**. No es un catálogo de
> errores: en varios de ellos el código es correcto y el nombre es el que miente; en otros el
> nombre es correcto y falta el código. La distinción está en la columna «qué falta».
>
> Toda línea citada es del árbol de `v2.4.0` (`ad50484`), salvo las filas marcadas con su propia
> fecha y commit. Método: lectura del código, no búsqueda en internet.
>
> **Revisión del 2026-10-29 (`v3.2.0`).** Se cierran la 10 (mTLS en el ingress), la 21 (el tap ya
> mueve pesos) y la 22 pasa de «abierta» a «decidida sin implementar». Se añaden cuatro: la 23
> (`peer_quality` compara notas entre prompts, que es lo que el contrato prohíbe), la 24 (el voto
> puede ser peor que no agregar), la 25 (el banco de calidad no es reutilizable) y la 26 (mTLS da
> pertenencia, no identidad). Ninguna de las cuatro se ha arreglado en esta sesión, y cada una dice
> por qué.
>
> **Revisión del 2026-10-29 (`v3.3.0`).** Se cierran la **22** (`d9c4341`: B2 del ADR 0022 ya está
> codificado), la **23** (`f99b2d9`: el enrutado compara la nota dentro del prompt) y la **25**
> (`9bb846a`: el banco vive en el crate `mesh-quality`). Se añaden dos, ninguna de las cuales se
> arregla aquí: la 28 (una semilla de ingress no puede declarar skill ni latencia de un par, que es
> lo que impide montar una flota heterogénea desde la línea de órdenes) y la 29 (`/v1/metrics` no es
> un histograma y habla en milisegundos donde el ticket decía `_seconds`). **Ninguna queda con
> severidad Alta**: la única que lo era, la 22, está cerrada. Y una premisa que resultó falsa en el
> camino, aunque no sea una divergencia de nombre: el ticket 9 daba por hecho que el intervalo de
> gossip por omisión era de **30 s**; `main.rs:186` lo pone en **5000 ms**. El test lo usa como
> 200 ms y lo dice.
>
> **Revisión del 2026-10-29 (`v3.4.0`).** Se cierra la **28** (`c10fc37`: `--ingress-seed` admite
> skill y latencia por par, y el selector de skill mira las dos tablas). Sigue abierta la 29 con su
> nota: la ventana móvil de `/v1/metrics` es deliberada. **Quién cierra una divergencia no es
> siempre quien la abrió**: la 28 se abrió al medir veinte nodos y se cierra al intentar simular dos
> máquinas, y en el camino apareció un defecto del propio arreglo —`selector_por_skill` seguía
> mirando sólo la tabla por modelo, con lo que la skill por par existía en el registro y no servía
> para elegir—. Está escrito en la fila porque es el tipo de cosa que vuelve.

> **Revisión del 2026-10-30 (`v3.6.1`).** Se cierra la **1**, que era la única **Crítica** que
> quedaba y la que llevaba abierta desde la primera auditoría. **No se cierra arreglando la pieza,
> sino el nombre**: se entrenó el fragmento (prompt 45), se fijó el holdout y se midieron las dos
> últimas palancas —arquitectura y corpus— en el prompt 46, y el mejor resultado de la matriz lo da
> el fragmento **aleatorio**. [ADR 0025](../adr/0025-ncm-final-decision.md) reclasifica el producto:
> HECATE es un orquestador de LLMs y la NCM es un compresor de bytes. La fila 30 sigue cerrada y no
> se añade ninguna nueva: la matriz del prompt 46 no destapó defectos de nombre, destapó un resultado.

## Escala de severidad

| Severidad | Criterio |
| --- | --- |
| **Crítica** | El nombre es la propuesta de valor del producto. Si miente, el producto es otro. |
| **Media** | El nombre exagera una pieza que sí existe y funciona. El producto es el mismo, pero quien lo lee se hace una idea equivocada de lo que obtiene. |
| **Baja** | Una pieza concreta promete más de lo que hace, y el resto del proyecto no depende de ella. Se arregla con una línea de documentación o no hace falta arreglarla. |

---

## 1. Tabla de divergencias

| # | Nombre | Qué promete | Qué hace realmente | Evidencia | Severidad |
| --- | --- | --- | --- | --- | --- |
| 1 | **NCM** (Neural Codebook Model) — **cerrada el 2026-10-30 (ADR 0025)** | Un modelo generativo jerárquico sobre códigos discretos, alternativo a un LLM | Un cuantizador residual de bytes + un fragmento de transformer denso, sin conexión entre ambos y sin bucle de generación. El fragmento **ya se entrenó** y no bastó: sobre el manifiesto fijo, congelado da **10,19 %** de `top1_sin_espacio`, entrenado **9,32 %**, recortado 10× 9,44 % y con 3 MB de corpus externo **3,72 %**. El nombre deja de prometer generación de lenguaje: HECATE es un orquestador de LLMs y la NCM un compresor de bytes | `docs/benchmarks/ncm-transformer-small.md`, `docs/benchmarks/ncm-transformer-eval-v2.md`, ADR 0025 | **Cerrada** (era Crítica) |
| 2 | **VQ-VAE** (tokenizador) | Un autoencoder vectorial-cuantizado con pérdida de reconstrucción y de compromiso | Un **k-means online** residual. No hay encoder ni decoder neuronales, ni un solo `backward()` en el fichero | `ncm_tokenizer/tokenizer_wrapper.py:125-243`; el codebook es `nn.Parameter(requires_grad=False)` y `update` va bajo `@torch.no_grad()` | **Crítica** |
| 3 | **Coarse-to-fine** | `generate_coarse_to_fine`: generar nivel a nivel, de grueso a fino, con todos los códigos de un nivel en paralelo | Existe la función y existe la cabeza con `nested_dropout`… **usada solo por tests**. El servicio no la llama | `layer_fragment.py:635` y `:719`; `git grep` de `NcmConditionedCodeHead` solo aparece en `tests/python/test_fragment.py:22` | **Crítica** |
| 4 | **Fragmento del modelo** en el servicio | Cada nodo ejecuta una parte real de la red | Cada nodo ejecuta bloques con pesos sembrados por semilla, sin entrenamiento. La inferencia "funciona" y devuelve bytes con la forma correcta | `layer_fragment.py:248-258`: el constructor siembra y congela. `FrameProjection` lo admite en su docstring (`:463`): «el fragmento tiene los pesos congelados y no hay corpus con supervisión» | **Crítica** |
| 5 | **Cada capa en un ordenador** (arquitectura del README `v0.1.0`) | Un pipeline partido por capas que atraviesa la LAN | `plan_swarm` decide el reparto y `forward_levels` lo puede ejecutar, pero el **camino de petición** no hace forward fragmentado: enruta a un nodo que sirve un modelo completo | `crates/core/hecate-node/src/ingress.rs:2947`: única aparición de `Cluster`, y solo convierte el enum a `"Cluster"` para un mensaje | **Crítica** |
| 6 | **Skill-MoE** | Mezcla de expertos: `k` especialistas que combinan su conocimiento | Una **tabla de palabras clave** que elige a quién preguntar, más una **carrera** (o un juez) que se queda con una respuesta. No hay mezcla | `ingress.rs:376-441`: `CODE_KEYWORDS`, `MATH_KEYWORDS`, `CREATIVE_KEYWORDS` y `classify_skill`. El propio docstring lo admite (`:469`): «llamarlo Skill-MoE y dejar que el nombre haga el trabajo» | **Media** |
| 7 | **Métrica de calidad** / `quality_score` | Un número que dice si una respuesta es mejor que otra | Un **juez heurístico**: `0,55 · longitud_saturada + 0,45 · cobertura_de_palabras`. Ordena candidatos; no mide calidad | `quality.rs:55,58,65,71` y `:164`. Sin conjunto de tareas con respuestas de referencia ni pesos calibrados | **Media** |
| 8 | **Speculative decoding** | Rechazo especulativo real entre dos modelos, con ganancia de reloj medida | Una **simulación** sobre vectores de probabilidad sintéticos. Su único llamador es un subcomando de CLI que la propia ayuda etiqueta como barrido | `mesh-orchestrator/src/speculative.rs:124` (`speculative_round`) y `:205` (`simulate`); único llamador externo `hecate-node/src/main.rs:106` | **Media** |
| 9 | **Gossip epidémico** | Propagación epidémica con anti-entropy, reconciliación de vistas y reparación tras partición | Empuje a pares conocidos **con reenvío y tope de saltos** (eso sí es difusión). Falta anti-entropy, detección de partición y reparación | `ingress.rs:95-97` describe exactamente lo que hay y lo que falta; `MAX_GOSSIP_HOPS = 3` en `:158` | **Baja** |
| 10 | **TLS en el enjambre** — **cerrada en el ingress el 2026-10-29 (`ca82530`)** | Canal cifrado, o al menos autenticado, en toda la superficie | Desde la `v3.1.0` el **ingress** habla TLS 1.2/1.3 con `--tls-cert`/`--tls-key`, y desde la `v3.2.0` `--tls-client-ca` exige certificado de cliente y rechaza en el handshake a quien no lo traiga. `/health` publica `tls_enabled`. El **plano de datos** (tramas entre workers) sigue por TCP plano salvo `--transport quic`, y ese lado no tiene autenticación de cliente | `crates/core/hecate-node/src/tls.rs` (`cargar_acceptor_con_cliente`), `tests/tls.rs` (7 pruebas), ADR 0021, `SECURITY.md` | **Baja** (era Media) |
| 11 | **LoRa / BLE** | Enlaces alternativos de bajo consumo | Variantes del enum para que la política pueda nombrarlas, con MTU y RTT de referencia. `open_strict` devuelve `Unsupported` | `transport.rs:106` y `:111`: «**No implementado**: sólo declarado» | **Baja** |
| 12 | **QUIC** | Un transporte mejor para el enjambre | Motor real (`quinn`, flujos por petición) y **más lento que TCP en loopback**: 8,74 ms vs 2,07 ms a 8 idas y vueltas. No es el transporte por omisión (`--transport` vale `tcp`) | `CHANGELOG.md:483-520`; `main.rs:524`: `unwrap_or("tcp")` | **Baja** |
| 13 | **Telomerase** | Un ciclo que hace al enjambre más listo con el tiempo | El ciclo completo existe: extrae, fusiona con FedAvg y **aplica** a los nodos que contribuyeron, y desde `v2.4.0` corre solo. Lo que no existe es la prueba de que mejore nada | `telomerase.rs:177` (`telomerase_round`) con `link.apply(...)` dentro; `ingress.rs:668` (`TelomeraseCounters`). Falta el paso 4 de `targets.md` §W2 | **Media** |
| 14 | **Cuatro modos de operación** | Cuatro modos con estado: autonomo, swarm, growth, degradado | Tres tienen estado (`healthy`, `healthy`, `degraded`). El **autónomo** aparece con `—`, y su descripción incluye «entrena su adaptador», que el nodo no hace por sí solo | `README.md:123-131` (el autónomo en `:127`) | **Media** |
| 15 | **`vocab_size`** del tokenizador | Tamaño del vocabulario efectivo, que debería ser $K^S$ | Publica el **producto** $K \cdot S$ = 96, mientras `docs/ncm.md:55-58` afirma $K^S$ = 32 768. El docstring y la propiedad se contradicen dentro del mismo fichero | `ncm_tokenizer/tokenizer_wrapper.py:100-102` (producto) frente a `:96` (exponencial para el tope de 64 bits) | **Media** |
| 16 | **Escala del enjambre** — **medida el 2026-10-29 (`bb2591f`)** | «Funcione infinitamente… 10 000 ordenadores» | «2–100 machines on the LAN». Lo medido hasta la `v3.0.0` eran 3-4 procesos. Desde la `v3.1.0` se miden **10 procesos y 100 peticiones**: 100/100, p50 0,88 ms, p95 15,68 ms, todo en loopback y con motor mock | `docs/benchmarks/scale-10.md`; `tests/scale.rs`. Las latencias heterogéneas **no** se pueden declarar (`--ingress-seed` no tiene campo de latencia) y el documento lo dice | **Media** |
| 17 | **`docs/ncm.md`** | Documenta la API y la arquitectura de la NCM | Documenta métodos que no existen (`NcmTokenizer.train()`, `to_json()`, ficheros `*.vqvae`) y una «torre de bloques transformer» que reconstruye, cosa que el código no hace | `docs/ncm.md:62,71,75-77,6` frente a `tokenizer_wrapper.py:377,416,436-507` | **Media** |
| 18 | **`docs/targets.md`** como estado del proyecto — **corregido el 2026-10-29 (`9c252d2`, `6388cd9`)** | El estado de hoy | Estaba firmado como estado de la `v2.3.0` y desfasado en dos secciones. Desde la `v3.1.0` las cifras de §1 son las del recuento, §2.1 y §2.3 dicen «cerrado en parte» con lo que falta nombrado, §2.7 está cerrado, §2.9 es nuevo (el tap) y §2.8 sigue abierto porque nadie lo arregló | `docs/targets.md` | **Baja** |
| 19 | **`docs/research/01-*`** | Auditoría del NCM contra la especificación | Correcta cuando se escribió, **hoy parcialmente obsoleta**: afirma que no existe puente tokenizador↔transformer ni nested dropout, y ambos entraron el 2026-10-28 | `docs/research/01-*.md` §2.2 frente a `layer_fragment.py:447` (`FrameProjection`) y `:511-526` (`nested_dropout`) | **Baja** |
| 20 | **CHANGELOG** — **corregido en la `v3.0.0`** | Una sección por versión | Tuvo **dos encabezados `## [2.3.0]`** durante la `v2.3.0`/`2.4.0`: uno en `:95` con tres entradas huérfanas duplicadas y el real en `:118`. Se eliminaron las 23 líneas duplicadas tras comprobar que las tres entradas también estaban en `2.4.0` | `CHANGELOG.md` | **Baja** |
| 21 | **El tap de conocimiento** — **cerrada el 2026-10-29 (`3026061`, `d47d8de`)** | Que la IA mayor consulte a las pequeñas y **se lleve algo** | El ciclo está completo: `--tap <ruta>` registra cada consulta, `GET /v1/tap/export` lo publica, la calidad media decide el enrutado **y** `telomerase/tap_adapter.py` convierte el fichero en un adaptador LoRA entrenado cuyo `payload` entra directo en `merge_payloads`. Lo que el adaptador aprende, y se dice en el módulo y en el benchmark, es a predecir la **trama siguiente** de las respuestas servidas —un frontend de bytes, no una representación semántica— sobre un sustrato sintético | `python/hecate/telomerase/tap_adapter.py`; `docs/benchmarks/tap-to-lora.md`; `architecture/v3-ingress-federation.md` §10.6 | **Baja** (era Media) |
| 22 | **Un salto del pipeline es un punto único de fallo** — **cerrada el 2026-10-29 (`d9c4341`)** | Tolerar la caída de un nodo del medio «con menos capacidad» | La cadena **se rompía**: la tabla de reenvío tenía una dirección por capa y no había reintento. `failover()` existía pero vive en el plano de control y repara la petición **siguiente**. El ADR 0022 eligió la opción B2 —el plano de control empuja varias direcciones por capa y el worker las prueba sin conocer el plan— y **rechazó la opción A por medición**: reintentar el mismo puerto cuesta otros ~2 s y da el mismo `os error 10061`. **Ahora** la tabla es `BTreeMap<u32, Vec<SocketAddr>>`, el worker prueba las alternativas en orden, `--route` acumula al repetir una capa, el anti-bucle usa un campo nuevo `tried` en la cabecera (la `trace` lleva nombres de nodo y la tabla direcciones) y el error pasa de `Peer` a `NoRoute`, que dice cuántas se probaron. **Lo que sigue abierto y se dice**: el coste de un salto muerto (se paga su timeout antes de pasar al siguiente), el plan tiene que traer réplicas, y nada se ha medido en una LAN real | `docs/adr/0022-pipeline-failover.md` (§«Implementación (`v3.3.0`)»); `worker.rs` (`RoutingTable`, `alternativas`, `fin_de_cadena`); `tests/pipeline.rs::matar_el_nodo_del_medio_no_rompe_la_cadena_si_hay_alternativa_declarada` | **Baja** (era Alta) |
| 23 | **`peer_quality`: la nota comparada entre prompts** — **cerrada el 2026-10-29** | Un número que ordena pares por calidad | `quality.rs` dice, en el contrato del trait, que las puntuaciones **sólo se comparan dentro del mismo prompt**: «dos respuestas a preguntas distintas con 0,8 no son igual de buenas». Y `PeerReliability` promediaba justo eso: cada par acumulaba una EWMA de notas de **prompts distintos**, y el router ordenaba por ella antes que por latencia. **Ahora** se registra también el cociente `nota / media_del_prompt` y **el router ordena por él**; la absoluta se queda en `/health` como `peer_quality` para poder ver el sesgo que el cociente corrige, y su acceso individual está bajo `#[cfg(test)]` para que nadie vuelva a enrutar por ella sin enterarse | `ingress.rs` (`registrar_calidad_con_prompt`, `calidad_relativa_de`, `MediaDelPrompt`); `peer_quality_relative` en `/health`; test `la_misma_calidad_absoluta_pesa_distinto_segun_lo_dificil_de_su_prompt` | **Baja** (era Media) |
| 24 | **`--skill-aggregate vote` puede ser peor que `k = 1`** — **medido el 2026-10-29 (`34cf2cb`)** | Agregar `k` respuestas y quedarse con la mejor | Agrupa por texto normalizado y gana el grupo con más votos; en empate, el primero. Con especialistas que **discrepan**, votar es quedarse con el primero pagando `k` veces el cómputo: medido, 0,2522 frente a 0,2522. Con un relleno **compartido**, dos torpes forman mayoría contra el que sabía: 0,0476 frente a 0,2522, un 81 % peor que no agregar. `quality` con los mismos datos saca 0,6467 | `docs/benchmarks/k-comparison.md`; `ingress.rs:2832` (`agregar_por_voto`) | **Media** |
| 25 | **El banco de calidad no es reutilizable desde `tests/`** — **cerrada el 2026-10-29** | Un instrumento de medida que cualquiera pueda usar | `benchmark_quality` (100 tareas y el juez con referencia) estaba declarado `#[cfg(test)] mod` dentro del **binario** `hecate-node`, que declara `[[bin]]` y no declara `[lib]`. Un fichero de `tests/` es un crate aparte: no ve ese módulo. La medición de `k` se hizo dentro del módulo del banco por eso, no por gusto. **Ahora** los dos módulos son el crate `mesh-quality` (`crates/core/mesh-quality/`), `hecate-node` declara una `[lib]` de tres `pub use` y `tests/rust/tests/quality_integration.rs` usa `mesh_quality::benchmark_quality::TAREAS` desde fuera. **Lo que se pierde y se dice**: `benchmark_quality` estaba bajo `cfg(test)` para que llamarlo desde producción no compilara; en una biblioteca se compila siempre, y esa garantía se cambia por «el binario no lo importa en ningún sitio salvo en sus tests», que es más débil y está escrita en el `//!` del crate | `crates/core/mesh-quality/`; `crates/core/hecate-node/src/lib.rs`; `tests/rust/tests/quality_integration.rs` | **Baja** |
| 26 | **`--tls-client-ca` promete identidad y da pertenencia** — **abierta por diseño, declarada el 2026-10-29 (`ca82530`)** | Identidad del cliente | `rustls` valida la cadena contra la CA y **no mira el `subject`**: todos los certificados de la misma CA son iguales de válidos, con los mismos permisos. No hay autorización por usuario. Segundo detalle que el nombre tampoco dice: pasar un certificado de **hoja** como `--tls-client-ca` se acepta al cargar —`webpki` no comprueba `basicConstraints` en el ancla— y el fallo aparece en el primer cliente | `tls.rs` (`un_certificado_de_hoja_como_ca_se_acepta_y_eso_es_una_trampa`); `SECURITY.md` §«Mutual TLS on the ingress» | **Baja** |
| 27 | **check_versions.py no ve un CHANGELOG adelantado a la versión** — **abierta, encontrada el 2026-10-29** | Que un CHANGELOG y un Cargo.toml no se separen | El script exige que la versión de Cargo.toml tenga su sección ## [x.y.z], y comprueba que estén todas las versiones etiquetadas. No mira lo contrario: **una sección de una versión que nunca se publicó pasa desapercibida para siempre**. Al preparar la 3.2.0 (ticket 13) el guion esperaba que la comprobación fallara con «tag pendiente» y no falló: ## [3.2.0] convivía con Cargo.toml en 3.1.0 sin una queja | scripts/check_versions.py:113-127 (check_changelog busca la versión esperada en los encabezados, no el orden) | **Baja** |
| 28 | **Una semilla de ingress no puede declarar la skill ni la latencia del par** — **cerrada el 2026-10-29 (`c10fc37`)** | Que un operador declare un par con todo lo que el par es | `--ingress-seed id=url[,modelo]` tenía tres campos útiles y ninguno era la skill ni la latencia. La skill de un par remoto sólo se podía declarar **desde la cabeza y por nombre de modelo** (`--skill ncm-math=math`), así que dos pares que sirvieran el mismo modelo no podían tener especialidades distintas, y la latencia caía a `UNKNOWN_PEER_LATENCY_MS` para todos. **Ahora** la semilla es `id=url[,modelo][,skill:valor][,latencia:ms]`, la skill por par **gana** a la del modelo (mapa nuevo `peer_skills`, indexado por `node_id`) y la latencia entra por `capacities[latency_ms]`, el mismo canal que el anuncio de mDNS. Un campo con clave desconocida es un error de arranque, no un modelo, para que `skill=math` no se lea como un par que sirve un modelo llamado así. **Y un defecto que el test de dos máquinas destapó en el acto**: `selector_por_skill` miraba sólo la tabla por modelo, así que un nodo configurado **únicamente** con skills por par no las usaba nunca para elegir; ahora mira las dos. **Lo que sigue abierto:** la latencia de un par que se descubre por mDNS no se puede declarar desde la línea de órdenes —su anuncio no lleva ese campo— y nada de esto se ha medido en dos máquinas físicas | `main.rs` (`parse_seeds`); `ingress.rs` (`peer_skills`, `PEER_LATENCY_KEY`, `build_registry`); `tests/two_machines_simulated.rs`; `docs/benchmarks/two-machines-simulated.md`; `docs/operations/two-machines-test.md` §3.bis | **Baja** (era Media) |
| 29 | **`/v1/metrics` no es un histograma y no dice `_seconds`** — **declarada el 2026-10-29 (`df5611d`)** | Un endpoint de métricas con `requests_duration_seconds` y percentiles | El ticket 7 pedía `requests_duration_seconds`. Se publica `requests_duration_ms`, **en milisegundos**, porque el nombre y la unidad tienen que coincidir y las duraciones del ingress se miden en milisegundos. Y no es un histograma: son las **512 últimas** muestras en memoria del proceso, con percentiles por rango más cercano. No hay `_bucket`, no hay `_sum`, no hay `_count` y no hay acumulación: **reiniciar el nodo devuelve todo a `null`**. La ventana móvil es deliberada —un acumulador monótono da percentiles de toda la vida del proceso, que es lo que esconde una degradación de hace diez minutos— y es también la razón de que esto no sirva como fuente de un Prometheus sin un colector externo | `ingress.rs` (`MetricasDeServicio`, `MUESTRAS_DE_LATENCIA`, `METRICS_PATH`); `docs/architecture/v3-ingress-federation.md` §10.bis | **Baja** |
| 30 | **`free_port()` no reserva el puerto que entrega y la suite falla de vez en cuando** — **cerrada el 2026-10-30** | Que `cargo test --workspace` diga siempre lo mismo | `testing::free_port()` enlazaba `127.0.0.1:0`, leía el puerto que el núcleo le dio y **cerraba el socket** antes de devolverlo. Cuando otro binario de test en paralelo se quedaba con el mismo número, el hijo **moría al enlazar**, pero `esperar_escucha` —que sondea con un `TcpStream::connect` en claro— **acertaba igualmente**, porque quien escuchaba en ese puerto era el nodo del vecino. El cliente TLS se conectaba entonces a un servidor HTTP plano, que cierra al recibir el *ClientHello*, y el test fallaba con `handshake TLS: Custom { kind: UnexpectedEof, error: "tls handshake eof" }`: un mensaje que no se parecía en nada a la causa. **Medido:** 1 fallo en 4 ejecuciones completas (`con_mtls_un_cliente_con_certificado_de_la_ca_es_aceptado`), 4/4 en verde ejecutando ese binario solo. **Ahora** cada proceso **reclama un rango propio** de 200 puertos en `20000..40000` bloqueando el primero con un `TcpListener` centinela que no se cierra nunca: dos procesos no pueden solaparse porque el segundo encuentra el hueco ocupado y salta al siguiente. Dentro del proceso el reparto es monótono, así que dos llamadas nunca repiten número. **Lo que sigue abierto y se dice**: la sonda previa no impide que un programa ajeno al test ocupe el puerto después de repartirlo; eso lo detecta el arranque del nodo, que ahora falla al enlazar en vez de fingir que escucha. Y el mensaje de fallo de `esperar_escucha` sigue sin distinguir «puerto tomado» de «nodo lento» | `crates/core/mesh-worker-net/src/lib.rs` (`testing::reclamar_rango`, `free_port`, `puerto_centinela`); `crates/core/mesh-worker-net/tests/port_allocation.rs` (5 tests) | **Baja** (era Media) |

---

## 2. Las cinco que importan

El resto son despistes de nombre. Estas cuatro son el producto.

### 2.1 La NCM no tiene pesos — **cerrada el 2026-10-30: los tiene, y no bastan**

`NcmLayerFragment.__init__` hacía `torch.manual_seed(self.config.seed)` y después
`parameter.requires_grad_(False)`. El resultado era un transformer **estable y reproducible
pero arbitrario**. La inferencia devuelve tensores con la forma correcta, así que todos los
tests de contrato pasan y todos los benchmarks miden latencia real — pero la «respuesta» no
significa nada, porque no hay nada aprendido.

**Qué se hizo:** se descongeló (`SubwordNcmConfig(entrenar_fragmento=True)`) y se entrenó con
objetivo causal sobre subpalabras, sobre un reparto **fijado por hash de la ruta** para que la
comparación signifique algo ([`docs/research/09-corpus-split.md`](../research/09-corpus-split.md)).
Resultado medido, cuatro celdas, 30 épocas cada una:

| Corrida | Qué cambia | `top1_sin_espacio` |
| --- | --- | --- |
| A congelado, 32 dim, 4 bloques | — (referencia) | **10,19 %** |
| B entrenado, misma arquitectura | sólo `requires_grad` | 9,32 % |
| C entrenado, 20 dim, 1 bloque, dropout + wd | arquitectura | 9,44 % |
| D C + 3 MB de corpus externo | corpus | **3,72 %** |

**Qué falta para que el nombre sea verdad:** ya está medido que no se puede con estos medios. El
mejor número de la matriz lo da el fragmento **aleatorio**. `docs/research/01-*.md` §2.4 enumeraba
seis piezas (C1–C6) y ninguna es la que faltaba: la que faltaba era que el objetivo fuera aprendible,
y con subpalabras de 4096 clases sobre 400 K tokens no lo es lo suficiente.

**La divergencia se cierra renombrando el producto, no arreglando la pieza**
([ADR 0025](../adr/0025-ncm-final-decision.md)): la NCM deja de presentarse como motor de lenguaje
y pasa a compresor de bytes y predictor local. Un nombre que promete menos y cumple es mejor que uno
que promete más y no llega.

### 2.2 El pipeline por capas no está en el camino de servicio

Hay tres piezas reales: el planificador reparte rangos (`partition.rs`), el fragmento sabe
ejecutar varios niveles (`forward_levels`), y el contrato de bytes está validado a ambos
lados. Lo que no hay es **quien las encadene durante una petición**. El ingress elige un
nodo y le reenvía el prompt completo.

Consecuencia medible: el objetivo «cada capa en un ordenador» está implementado como
*planificación*, no como *ejecución*. Un usuario que arranque el binario hoy obtiene un
enrutador, no un pipeline.

### 2.3 El «tap» no existía — **cerrado en la `v3.2.0`**

Es el objetivo más distintivo de la declaración inicial y el más ausente: `git grep -w -i tap`
sobre todo el código no devolvía **nada**. Lo más parecido eran dos cosas que no lo son:

- `--skill-top-k`: lanza `k` especialistas en paralelo y **se queda con uno**. Los demás se
  cancelan. No queda conocimiento.
- El juez de `quality.rs`: **ordena** las respuestas recibidas. Tampoco queda conocimiento.

Un *tap* real significaría que la IA mayor consulta a las pequeñas y **se lleva algo** —
pesos, un adaptador, un resumen destilado.

**Qué hay ahora (commits `758d653` y `0c5ccd0`, `v3.1.0`).** `--tap <path>` guarda cada consulta a un par en un
JSONL persistente —prompt, respuesta, nota del juez, quién contestó y cuándo— y
`GET /v1/tap/export` lo publica. `PeerReliability` mide la calidad media de cada par con una EWMA y
el router ordena por ella antes que por latencia, así que lo que se observa al preguntar cambia a
quién se pregunta después.

**Qué sigue faltando, y es la mitad que importa.** ~~El tap **no mueve pesos**.~~ **Ya los mueve
(`v3.2.0`).** `python/hecate/telomerase/tap_adapter.py` lee el fichero, filtra por nota y produce un
adaptador LoRA cuyo `payload` entra directo en `merge_payloads`. Lo que **no** hace, y está escrito
en el módulo y en [`benchmarks/tap-to-lora.md`](../benchmarks/tap-to-lora.md), es aprender
preferencias: `NcmTokenizer.text_to_frames` es un frontend de bytes, así que lo que se aprende es a
predecir la trama siguiente, y el sustrato es un fragmento sintético cuyos deltas valen para él y
para ningún otro modelo. El ciclo está cerrado; la calidad de lo que transporta sigue abierta, y es
la misma deuda que la fila 1 de esta tabla. Ver
[`architecture/v3-ingress-federation.md`](../architecture/v3-ingress-federation.md) §10.6.

### 2.4 La escala se recortó sin decirlo

El objetivo habla de 10 000 ordenadores. El README dice 2–100. Entre esos dos números no hay
un análisis: hay un cambio de cifra. Cuando se escribió esto, lo medido eran tres o cuatro procesos
en loopback.

**Lo medido hoy, y sigue siendo poco:**

| Fecha | Procesos | Resultado |
| --- | --- | --- |
| `v3.1.0` (`2026-10-29`) | 10 | 100/100, p50 0,88 ms, p95 15,68 ms |
| `v3.3.0` (`2026-10-29`) | **20** con `--skill-top-k 3` | 100/100, p50 3,66–4,65 ms, p95 5,35–9,69 ms |

Ninguno de los dos supera el umbral de 100 ms que el ticket de la `v3.3.0` fijaba para declarar un
punto de ruptura, así que **no hay punto de ruptura que documentar**: hay un resultado negativo y se
publica como tal. Y sigue faltando lo mismo que faltaba: latencias heterogéneas (no se pueden
declarar, fila 28), una red real, y cien máquinas. Veinte procesos en loopback no dicen nada sobre
cien máquinas, y el gossip epidémico a esa escala sigue sin existir.

### 2.5 El enrutado usa una nota que su propio contrato prohíbe comparar — **cerrado en la `v3.3.0`**

Esta es la quinta y la encontró la `v3.2.0`, no la auditoría original. Es corta de contar y
vergonzosa de leer:

- `quality.rs:44-49` dice, en el contrato del trait, que el resultado «está en `[0, 1]`» y que
  «las puntuaciones **sólo se comparan dentro del mismo prompt**. Dos respuestas a preguntas
  distintas con puntuación 0,8 no son igual de buenas».
- `ingress.rs:2469` (`medir_calidad`) llamaba a `self.reliability.registrar_calidad(peer, nota)` sin
  pasar el prompt.
- `PeerReliability` acumulaba una EWMA por par y el router **ordenaba por ella antes que por
  latencia**.

El resultado era que el enjambre elegía a quién preguntar comparando exactamente lo que su propio
módulo de calidad dice que no se puede comparar. Un par que contestó veinte preguntas fáciles con
0,8 quedaba por delante de uno que contestó veinte difíciles con 0,7, y la segunda nota podía ser
la mejor de las dos.

**Cómo se cerró, y qué se hizo de la mitad barata.** El diagnóstico de esta misma sección decía que
se podía «guardar la nota relativa a la media del prompt en vez de la absoluta». Eso es lo que se
hizo, y resultó ser algo más que una nota relativa:

- `registrar_calidad_con_prompt(peer, prompt, nota)` divide la nota por la media de las notas **ya
  vistas para ese prompt** y suaviza el **cociente** con la misma EWMA. Un par que dobla la media
  de sus preguntas se queda con 2,0 venga la pregunta de donde venga.
- El recuerdo de prompts está acotado (`MAX_PROMPTS_RECORDADOS`, 1 024, desalojo del más antiguo)
  porque sin tope crecería con cada pregunta distinta que atienda el nodo.
- El cociente se acota a `[0,1, 10,0]`: una media de 0,02 con una nota de 0,9 daría 45 y un solo
  par con suerte arrastraría el orden durante decenas de peticiones.
- **El router ordena por el cociente, no por la nota.** La absoluta se queda en `/health` como
  `peer_quality`, y el cociente se publica al lado como `peer_quality_relative` para que se pueda
  ver el sesgo que se está corrigiendo. El acceso individual a la absoluta vive bajo `#[cfg(test)]`
  para que nadie vuelva a enrutar por ella sin que el compilador se lo diga.

**Lo que sigue abierto, y es otra fila:** el cociente arregla la *escala*, no la *validez*. Sigue
midiendo con `MockEvaluator`, que premia longitud y cobertura de palabras (fila 7), y sigue sin
conjunto de referencia externo (`targets.md` §2.3). Que la comparación sea legítima no la hace
correcta.

**Por qué no se hizo antes:** cambiar la EWMA cambia a quién se pregunta, y eso mueve todos los
benchmarks de enrutado del repositorio. Merecía su ticket y sus números, y lo tuvo en la `v3.3.0`.

---

## 3. Lo que **no** es una divergencia

Registrado para que la auditoría no se lea como una lista de acusaciones.

| Caso | Por qué no lo es |
| --- | --- |
| `Ble` / `LoRa` en el enum | El docstring dice «**No implementado**: sólo declarado» en la misma línea de la declaración. Es honesto |
| QUIC más lento que TCP | Se publicó con los números en contra y con la explicación (`v1.7.0`, `v1.8.0`). Es una medida, no una promesa rota |
| `--frame-codec compact` que no iba sobre TCP | Se detectó, se documentó en el ADR 0018 y se corrigió en `v2.3.0` |
| FedAvg que puede empeorar a un nodo | Está en «Honest limitations» (`README.md:575`) |
| Failover sin migración de estado | Ídem (`README.md:589`) |
| `ExtendDepth` que no reentrena | Ídem (`README.md:582`) |
| El enjambre es más ancho, no más listo | `docs/targets.md` §6 lo dice con esas palabras |
| Etiqueta `v2.0.0` mal puesta, corregida | Es historia cerrada: `tag-guard.sh` existe precisamente por eso |

El patrón: **todo lo que el autor revisó está declarado con honestidad**. Lo que se escapó
no son mentiras deliberadas, son ausencias: el README describe la arquitectura que el código
*sabe describir*, no la que *ejecuta*.
