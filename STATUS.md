# HECATE Status Report — 2026-10-30

> Foto fija del repositorio en `main` @ `v2.2.0`. Todas las cifras están **medidas en este
> equipo**, no estimadas. Cuando algo no se ha medido, se dice: es la regla que el proyecto aplica
> desde `v1.1.0` y la razón de que este documento tenga una sección de huecos más larga que la de
> logros.

---

## 1. Métricas globales

| Métrica | Valor | Cómo se obtuvo |
| --- | --- | --- |
| Tests de Rust **definidos** | **874** | `cargo test --workspace -- --list`, `scripts/count-tests.sh` |
| Tests de Rust **ejecutados por defecto** | **804**, 0 fallos | `cargo test --workspace` |
| Tests de Rust ignorados | **6** — requieren `llama.cpp` real | `#[ignore]` + `HECATE_LLAMA_CPP_URL`, se lanzan con `just test-integration` |
| Avisos de `clippy` | **0** con `-D warnings` | `cargo clippy --workspace --all-targets` |
| Avisos de `clippy::pedantic` | **0** fuera de las excepciones justificadas | ver `Cargo.toml` `[workspace.lints]` |
| Tests de Python | **304**, 0 fallos | `pytest` |
| Errores de `ruff` | **0** (reglas `ALL`) | `ruff check python tests scripts` |
| Errores de `mypy` | **0** en modo estricto | `mypy` sobre `python/hecate` |
| Cobertura de Python | **94,38 %** (líneas 95,14 % · ramas 92,60 %) | `pytest --cov=hecate` |
| Umbral de cobertura del repo | **70 %** | `scripts/verify.sh:47` |
| Cobertura de Rust | **no medible en este entorno** | ver §4.2 |
| Pasos de verificación | **22**, todos en verde | `scripts/verify.sh` |
| Documentos | **108** ficheros `.md` bajo `docs/` | `git ls-files 'docs/**/*.md'`, `scripts/count-tests.sh` |
| Crates del plano de control | **9** | `crates/core/*/Cargo.toml` |
| Tamaño | 40 264 líneas Rust · 6 649 Python | `Get-ChildItem -Include *.rs,*.py \| Measure-Object -Line` |
| Versión publicada | **3.0.0** | `[workspace.package] version` de `Cargo.toml` |
| Siguiente versión prevista | **3.1.0** | derivada de la anterior; `docs/roadmap.md` tiene que coincidir |

La diferencia entre 810 y 804 no es un redondeo: son los 6 tests de
`tests/rust/tests/backend_integration.rs`, que hablan con un `llama-server` de verdad y por eso
están tras `#[ignore]`. Publicar «758 tests pasando» sin decir que 6 no se ejecutan sería
exactamente el tipo de cifra que este repositorio evita.

Ninguna cifra de este informe está escrita a mano en los documentos del sitio: `count-tests.sh`
las cuenta, `sync_metrics.py` las propaga y `check_metrics.py` falla si derivan. Desde `v2.0.0`
la comprobación alcanza también a **este fichero**: las siete filas que el recuento puede
demostrar (versión, siguiente versión, tests de Rust, tests de Python, documentos, pasos de
verificación y crates) se comparan contra `examples/metrics.json` en cada `verify.sh`.

---

## 2. Arquitectura actual (el «qué hay»)

### 2.1 Plano de control — Rust, 8 crates, planificación pura y determinista

| Crate | Responsabilidad | Estado |
| --- | --- | --- |
| `mesh-proto` | Contrato Protobuf entre los dos planos | Estable desde `v0.4.0` |
| `mesh-worker-net` | Worker gRPC, transporte, motores HTTP (`llama.cpp`, `vLLM`, `MLC`, `mock`) | Funcional |
| `mesh-scheduler` | Halda, MoE, redundancia, anti-straggler, plan de enjambre | Funcional |
| `mesh-router` | Enrutado local-primero y **`ExpertRouter`** con registro local/remoto | Funcional |
| `mesh-discovery` | mDNS, `NodeRegistry` con TTL y **gossip** | Funcional + emisión/recepción |
| `mesh-orchestrator` | Modo dual (Standalone/Cluster/Degraded), guardián del host, crecimiento | Funcional |
| `mesh-profiler` | Perfilado real del hardware (GFLOPS, ancho de banda, VRAM) | Funcional |
| `hecate-node` | CLI, worker, **ingress HTTP/1.1 escrito a mano** | Funcional |

### 2.2 Plano de datos — Python

| Módulo | Responsabilidad | Estado |
| --- | --- | --- |
| `ncm_tokenizer` | Cuantización vectorial residual multietapa (VQ-VAE) | Funcional, **medido**: curva de error por nivel monotónica |
| `ncm_transformer` | Fragmento transformer (**profundidad incremental**) y **cabeza de códigos** | Funcional + cabeza **entrenada** |
| `telomerase` | LoRA local, fusión federada, crecimiento en profundidad, **disparador periódico desde la `v2.4.0`** | Funcional, **medido** |
| `model_zoo` | Catálogo, cuantización, selector de variante por tier | Funcional |
| `growth` | Composición y crecimiento gobernados por criterio | Funcional, **medido** |
| `runtime` | Detección de GIL / free-threading | Funcional; intérprete **con GIL** |

### 2.3 Integraciones nuevas de esta fase

1. **Gossip con carga útil real.** `GossipPayload { node_id, host, ingress_port, worker_port,
   models, skills }` sustituye al `String` opaco. `POST /v1/gossip` lo aplica a `NodeRegistry` con
   `source="gossip"`, y una tarea **emite** el anuncio propio cada 5 s por defecto. Un nodo nuevo
   aparece en el registro de sus vecinos **sin semilla manual** (test de dos procesos reales).
2. **Ingress con lectura replicada.** Cuando varios pares sirven el mismo modelo se pide a `k` a la
   vez (por defecto 2) y gana **la primera respuesta que acierta** — no la primera que contesta:
   descartar los 5xx evita devolver el error más rápido teniendo una réplica sana a punto de
   responder. La respuesta publica `replicated_read: k` para que el coste sea visible.
3. **NCM CodeHead entrenada.** `FrameProjection` tiende el puente `frame_dim 16 → d_model 24` que
   **no existía** (el fragmento lanzaba `FragmentError`), y `NcmCodeHead` predice los códigos del
   tokenizador. Medido sobre el 20 % final del `README.md`, que no se usa para ajustar pesos:
   pérdida 2,5596 → 1,4580, validación **53,77 %** frente al **3,12 %** de azar (×17,2), sin
   sobreajuste (entreno 55,16 %). Por nivel: 0,72 / 0,56 / 0,34 — la firma de una jerarquía de
   residuos.
4. **Autenticación del ingest.** `--gossip-token` exige `Authorization: Bearer`; comparación sin
   corte temprano y token vacío que falla cerrado.
5. **UDP con retroceso exponencial y confirmación de repeticiones.** El plazo de espera del `ACK`
   dobla en cada ronda (100 → 200 → 400 → 800 → 1600 → 2000 ms) con techo de 2 s, y el presupuesto
   total está acotado por `RECV_TIMEOUT`. La segunda mitad es la que importa: el receptor confirmaba
   solo el `ACK` que esperaba y tiraba el resto, así que su sordera duraba lo que su paciencia.
   Medido con 20 % de descarte real y 1 KiB: **97/100**, p50 109,7 ms, p95 713,1 ms
   (`docs/benchmarks/udp-loss.md`, que recoge también las dos configuraciones que empeoraron).
6. **`scripts/tag-guard.sh`, en el hook y no en la memoria.** El `pre-push` rechaza publicar una
   etiqueta `vX.Y.Z` que no sea `origin/main` o el `main` de ese mismo push. `tag-release.sh` ya lo
   comprobaba, pero había que acordarse de usarlo; en la `v2.0.0` el script existía y no se ejecutó.
7. **Descubrimiento activo: preguntar en vez de esperar.** `GossipMessageKind::PeerQuery` lleva
   `wanted_skills` y `wanted_model`, y **el payload de la consulta es el anuncio del que pregunta**,
   así que una trama sirve en las dos direcciones. El ingress la emite sólo cuando no encuentra
   experto, espera `--discovery-wait-ms` (200 ms) y enruta si llega; si no, `404` diciendo que se
   preguntó. Tres contadores en `/health`. Test de tres procesos: el experto **nunca** se anuncia y
   la petición llega igual, en menos de 2 s; el control con `--peer-query-fanout 0` da `404` y cero
   consultas. La consulta **no** pasa por la tarea de gossip (esa drena cada 5 s, o sea después de
   que la ventana de 200 ms haya expirado) y su amplificación está acotada por fanout 3,\
   `MAX_GOSSIP_HOPS` y un presupuesto mínimo de 2 ms.
8. **Skill-MoE: `k` especialistas en paralelo, con modelos distintos.** `--skill-top-k` (1 por
   omisión, 8 máximo) recluta por `model_id` distinto —dos nodos con el mismo modelo no aportan nada
   a una carrera—, lanza las `k` a la vez y adjudica a la primera respuesta **no 5xx**; las
   perdedoras se cancelan en local y por `POST /v1/cancel` en remoto. Además `declares_skill` hace
   que el especialista declarado gane al generalista **aunque esté más lejos**: antes desempataba el
   identificador alfabético y `general@ncm-general` le ganaba a `matematicas@ncm-math`.
   Desde la `v2.4.0` `--skill-aggregate quality` cambia la adjudicación: se espera a todos y gana el
   que el juez puntúa más alto, con `skill_moe_scores` y `skill_moe_selected` en la respuesta.
9. **Códec de trama compacto para LoRa/BLE.** Cabecera fija de 16 B con CRC32 y bloque TLV, elegido
   con `--frame-codec compact`; el worker contesta en el códec de la petición y la lectura es
   automática. Medido: cabecera `forward` de **123 B a 54 B** (−56 %), `health` desnudo en **16 B**,
   y un `health` con 200 B de payload cabe en los 246 útiles de LoRa.
   `docs/benchmarks/codec-size.md` y ADR 0017.
10. **Mini-servidor y miembro del clúster en el mismo proceso.** `serve` enlaza el `Worker` en
    `--listen` y el `Ingress` en `--ingress` a la vez, y publica los dos puertos; no hay un «modo
    híbrido» que activar porque nunca hubo dos modos. El ingress local se sirve **sin preguntar a
    nadie** (`peer_queries_sent = 0`, `discovery_waits = 0`), que es lo que permite tener el enjambre
    caído y seguir trabajando. `tests/hybrid.rs` y `docs/architecture/v3-ingress-federation.md` §9.bis.

---

## 3. Benchmarks y rendimiento (lo «medido»)

Todo lo de esta tabla se ejecutó en este equipo. Lo que depende del modelo corre con
`Qwen2.5-0.5B-Instruct Q4_K_M` (**un** modelo de 0,5 B en **un** equipo), y así se declara porque
de ahí no se puede extrapolar a un clúster.

### 3.1 Planificación y reparto

| Medición | Resultado | Fuente |
| --- | --- | --- |
| Tiempo de planificación (Halda) | **0,6–0,9 µs** | `halda.md` |
| Halda homogéneo (3 × GPU 12 GB) | 3,218 ms, **1,00×** frente a uniforme | `halda.md` |
| Halda GPU+CPU (RTX 3080 + CPU-only) | 60,320 → **8,653 ms**, **6,97×** | `halda.md` |
| Halda heterogéneo (torre+portátil+tablet) | 240,640 → **24,640 ms**, **9,77×** | `halda.md` |
| Compresión de KV (Rust, int8 por bloque) | **3,56×** | `moe-sharding.md` |
| Compresión de KV (Python) | **3,556×** y **4,741×**, error relativo 0,0011 / 0,0021 | `transport.md` |

### 3.2 Inferencia y motores

| Medición | Resultado | Fuente |
| --- | --- | --- |
| p50 por 16 tokens, `llama.cpp` real | **1 155,8 ms** (0,9 req/s) | `backend-federation-real.md` |
| p50 con motor en memoria (2 ms/token) | **18,3 ms** (54,0 req/s) | ídem |
| Tests contra motor real | **6 de 6** en 2,1 s | ídem |
| Aceptación especulativa frente a `Σ min(p,q)` | desviación **0,009**, aceptación 0,646–0,991 | `backend-federation.md` |

### 3.3 Aprendizaje y crecimiento

| Medición | Resultado | Fuente |
| --- | --- | --- |
| LoRA: mejora de validación | **17,7 %** en 12 épocas | `telomerase.md` |
| Fusión compatible | **0,0 %** de degradación, **44,5 %** de mejora | `telomerase.md` |
| Fusión opuesta | **−87,6 %** → rechazada por el criterio | `telomerase.md` |
| Crecimiento en profundidad: olvido | **0,0 %** | `growth.md` |
| Crecimiento en profundidad: ganancia | **95,7 %** con 144 parámetros | `growth.md` |
| Composición frente al mejor especialista | 1,054 frente a 1,110 | `growth.md` |
| Cabeza de códigos NCM (validación) | **53,77 %** frente a 3,12 % de azar | esta sesión |

### 3.4 Sistema y escalado

| Medición | Resultado | Fuente |
| --- | --- | --- |
| p95 bajo carga, plano de control (6 pares) | mediana **1,52×** a c32 (rango 1,24–2,31×) | `host-guarantee.md` |
| p95 bajo carga, motor real (4 pares) | mediana **2,47×** a c8 (rango 0,97–2,84×) | ídem |
| Hardware detectado y medido | 33,37 GFLOPS · 11,46 GB/s · 63,49 GB RAM · 6,4 GB VRAM | `hardware-real.md` |
| Gossip: cobertura 1 000 nodos, grado 6, fanout 3 | **994/1000** en 10 rondas, **13 362 envíos** frente a 1 000 000 de broadcast (~75× menos) | `gossip.rs` |
| Gossip sobre anillo (aristas locales) | **< 100 nodos** en 10 rondas — crecimiento **lineal**, declarado | ídem |
| Predicción de portabilidad (6 perfiles) | error máximo **14,8 %**, medio 7,6 % | `portability-matrix.md` |

**Retractación vigente:** la «garantía de latencia ≤ 2×» se retiró en `v1.3.0`. El `2,31×` era una
muestra alta; con 6 pares la mediana es 1,52× y el máximo 2,14–2,31×, así que no se puede
certificar un factor.

---

## 4. Deuda técnica y huecos (el «qué falta»)

Ordenado por lo que rompería primero en un despliegue real.

### 4.1 Bloqueantes para uso real

| Hueco | Por qué importa | Qué haría falta |
| --- | --- | --- |
| **Nunca se ha medido en un clúster físico multi-nodo** | Todo lo medido es *loopback*, dos procesos locales o mocks. La latencia de red, el multicast entre segmentos y la contención real no están caracterizadas | Dos máquinas, `--gossip-host` con IP real y el mismo `verify.sh` |
| **Sin TLS en el ingress** | El prompt de un cliente viaja en claro por la LAN. El token cubre `POST /v1/gossip` y, desde `v1.5.0`, la firma ed25519 autentica al emisor del anuncio | Terminación TLS o `rustls` |
| **El primer anuncio de un nodo desconocido es creíble por defecto** | La firma prueba **quién firmó**, no que el `node_id` sea suyo. El emparejamiento `node_id → clave` es TOFU: a partir del primer contacto se detecta la suplantación, antes no. Un atacante que llegue primero al segmento se queda con el nombre | Lista de claves permitidas (o una CA) para el primer contacto |
| **Nadie verifica lo que un par contesta** | Desde la `v2.3.0` el ingress pide `GET /health` al par antes de reenviarle, pero **sólo cuando hay un destino único**: con `--replicated-read-fanout` o `--skill-top-k` por encima de 1 la carrera ya tolera un par muerto y el sondeo sólo añadiría un RTT (medido: 1,03 s frente a ~250 ms en un test con un par de 600 ms). Y descarta al **caído**, no al **mentiroso**: un par puede contestar `health` y no servir el modelo que anuncia. Ver `docs/architecture/v3-ingress-federation.md` §8 | Un `Describe` contra el **worker** del par (otro puerto, otro contrato), o una puntuación de aciertos por par que module su prioridad |
| **La cancelación no atraviesa la cadena** | Desde `v1.4.0` la réplica perdedora recibe `POST /v1/cancel` con su `request_id` y aborta su tarea local. Pero el motor externo (`llama-server`) no expone cancelación: si la petición ya entró en él, termina su cómputo. Y la cancelación no se reenvía a los nodos siguientes del pipeline | Un `cancel` en el protocolo del motor, o propagación en cascada por el salto |
| **Ganancia real de la lectura replicada sin medir** | `P(min > x) = (1−F(x))^k` supone réplicas independientes; dos nodos del mismo segmento comparten conmutador | Traza de p95 con y sin fan-out en dos máquinas |

### 4.2 Corrección incompleta (nombre más grande que la mecánica)

| Hueco | Qué hay | Qué falta |
| --- | --- | --- |
| **NCM coarse-to-fine** | `NcmConditionedCodeHead` **encadena** los niveles de verdad y aplica ***nested dropout*** desde `v1.5.0`; `NcmCodeHead` sigue siendo la cabeza paralela entrenada | Los pesos de condicionamiento **no están entrenados** (faltan pares por nivel) y el libro sigue teniendo la misma granularidad en los tres niveles |
| **`FrameProjection` congelada** | Matriz sembrada, equivalente a la de *embedding* de entrada | Entrenarla junto al fragmento: exige un objetivo que el repo no tiene |
| **Gossip «epidémico»** | Anti-entropy por **empuje a pares conocidos**; el grafo de destinatarios es el registro local, no la topología. Desde `v2.2.0` las **consultas** sí se reenvían con `MAX_GOSSIP_HOPS` y sin volver al origen, pero el **anuncio periódico** sigue siendo empuje directo | Que el anuncio periódico también se reenvíe, o anti-entropy con reconciliación de vistas |
| **Salida por flujos, ya multiplexada y medida** | Desde `v1.9.0` el `QuicConnector` mantiene **una** conexión por par y abre un flujo por petición; medido en `docs/benchmarks/quic-stress.md` (D y E): 50 peticiones concurrentes sobre **1 conexión y 50 flujos** tardan **34,9 ms con un solo handshake**, frente a **493,4 ms y 50 handshakes** si se abre una conexión por petición. **14,1×** | Que eso venza a TCP: contra una conexión TCP por petición siguen empatados en loopback (6,6 ms frente a 9,9 ms de última rápida). La ventaja aparece con un RTT real o con pérdida, y eso pide `netem` de verdad |
| **La pérdida sigue sin poder medirse por debajo de TCP** | `mesh-net-emulator` (crate nuevo, `v1.9.0`) mide latencia y cola sin Docker: 100 peticiones con 5 % de pérdida → **100/100 respondidas**, p50 30,2 ms y p95 35,3 ms (`docs/benchmarks/netem.md`) | La condición del ADR 0009 es descarte **por debajo** de TCP. Un proceso de usuario no puede: sus descartes ya fueron confirmados y nadie retransmite. Falta `tc qdisc netem` en dos máquinas o dos contenedores |
| **UDP no entrega el 100 %, y no promete hacerlo** | Sobre UDP **sí** hay pérdida de red medible (`NetemUdpProxy` descarta datagramas enteros). Con un 20 % de descarte y 1 KiB: **97/100**, p50 109,7 ms, p95 713,1 ms (`docs/benchmarks/udp-loss.md`). Los 3 fallos restantes son intercambios que agotan sus reintentos, no cuelgues | Ventana deslizante y reensamblado selectivo. Hoy es parada y espera: un mensaje en vuelo por sentido, y `udp.rs` garantiza **vivencia**, no entrega |
| **La skill sigue siendo una tabla de palabras** | `resolve_skill` es `classify_skill` y nada más. Se probó a inferirla de `model_id` (no-op: con modelo explícito la skill sólo **filtra**, así que asignarle la del propio modelo únicamente deja pasar lo que antes se rechazaba) y a descartar la clasificación fuera del vocabulario del operador (regresión: un nodo `chat` contestaba a una pregunta de matemáticas con `200` en vez de dejar que el descubrimiento encontrara al especialista). **Las dos revertidas**, con sus tests, en el ADR 0016 | Un clasificador de verdad, entrenado o al menos con más señal que palabras clave |
| **Skill-MoE sin agregador** | `--skill-aggregate` acepta `first` (omisión, gana el primero que acierta), `longest` (se espera a todos y se queda con el texto más largo), `quality` (desde la `v2.4.0`: se espera a todos y gana el que el juez puntúa más alto, declarando `quality_score`, `skill_moe_scores` y `skill_moe_selected`) y `vote` (desde la `v3.1.0`: se espera a todos y gana el texto que más especialistas repiten tras normalizar, declarando `skill_moe_votes`, `skill_moe_winner_votes` y un `skill_moe_agreement` de `unanime`/`mayoria`/`relativa`). **No hay fusión**: un MoE de verdad combina salidas, y aquí son textos de modelos distintos que no se pueden combinar sin volver a pasar por un modelo | Una medición que demuestre que `k > 1` bate a `k = 1`; si no lo bate, la conclusión honesta es que el mejor `k` es 1 |
| **El juez no es una métrica de calidad** | `--evaluate-quality` puntúa `0.55 · longitud_saturada + 0.45 · cobertura_de_palabras_del_prompt` y **ordena** candidatos, pero no hay conjunto de tareas con respuestas de referencia que respalde el número: los pesos no están medidos contra nada. Lo que sí es cierto es que el trait `QualityEvaluator` deja enchufar un juez de verdad sin tocar el camino de la petición | Un conjunto de tareas con referencia y una correlación medida (acuerdo con jueces humanos, o contra un `BLEU`/`BERTScore` sobre respuestas doradas) |
| **La Telomerase no anuncia el resultado** | Desde la `v2.4.0` el bucle fusiona adaptadores cada `--telomerase-interval-secs` y publica `telomerase_rounds`, `telomerase_revision` y `telomerase_contributors`, pero **no** emite un `model_id` nuevo por Gossip. `merge_messages` exige `base_model` idéntico —lo que produce es un adaptador sobre el mismo modelo, no un modelo— y el backend sirve un nombre fijo, así que anunciar `ncm-merged` daría un `404` al par que enrutara a él, que es el fallo que cerró la `v2.3.0` | Un backend que cargue el adaptador por nombre, y entonces sí un anuncio que declare la revisión
| **BLE y LoRa** | Declarados con RTT de referencia (7 500 µs y 2 000 000 µs). Desde `v2.2.0` la **cabecera** ya cabe: el códec compacto baja un `forward` de 123 B a 54 B y deja un `health` en 16 B (`docs/benchmarks/codec-size.md`, ADR 0017) | `open_strict` devuelve `Unsupported`; no hay pila ni adaptador. El ahorro de energía —la métrica que de verdad importa en LoRa— **no se ha medido**, porque exige hardware |
| **El códec compacto no funciona sobre TCP** | **Cerrado en la `v2.3.0`**: el transporte escribe su propia longitud de 4 B (`FRAME_LEN_BYTES`) y el códec deja de estar acoplado al framing. `--frame-codec compact` funciona con `tcp`, `quic` y `udp`; verificado con `Health` y `Forward` sobre TCP. ADR 0018 | — (cerrado) |
| **Nadie verifica lo que un par contesta** | Desde la `v2.3.0` el ingress pide `GET /health` al par antes de reenviarle, pero **sólo cuando hay un destino único**: con `--replicated-read-fanout` o `--skill-top-k` por encima de 1 la carrera ya tolera un par muerto y el sondeo sólo añadiría un RTT (medido: 1,03 s frente a ~250 ms con un par de 600 ms). Y descarta al **caído**, no al **mentiroso**: un par puede contestar `health` y no servir el modelo que anuncia | Un `Describe` contra el **worker** del par (otro puerto, otro contrato), o una puntuación de aciertos por par |
| **Cobertura de Rust** | **No medida** | `cargo llvm-cov` falla con `can't find crate for profiler_builtins` en el objetivo GNU, y el intento con MSVC no produjo instrumentación |

### 4.3 Decisiones cerradas, con su condición de reapertura

- **Free-threading** (ADR 0010): el intérprete corre **con GIL** (`sys._is_gil_enabled()` → `True`).
  Se reabre con un build `3.14t` **y** `torch` para él.
- **`TensorRT-LLM`** (ADR 0011) y **RoCEv2**: declarados fuera de alcance; su ADR dice qué los
  reabriría.
- **`libp2p`/Kademlia**: rechazado; una dependencia nueva pide ADR y aquí el algoritmo son 60 líneas
  verificables.
- **Gossip firmado** (ADR 0012): ed25519 con coste **medido** (+25 cajas), no estimado. HMAC se
  descartó por no resolver la suplantación: con un secreto compartido, verificar es poder firmar.
- **`PeerPool` sobre `TransportConnector`** (`v1.8.0`): la salida ya no nombra `TcpStream`. Se
  reabre si aparece un transporte que necesite multiplexar hacia el mismo par.
- **QUIC no es el transporte por omisión** (ADR 0015): decisión tomada **contra** la hipótesis del
  ticket que la pedía. El estrés mide bloqueo de cabeza de cola en TCP con una conexión y su
  ausencia en QUIC, pero también que el `PeerPool` ya lo evitaba abriendo una conexión por petición,
  y que en esa comparación TCP gana por 20–60×. **La condición 1 del ADR se cumplió en `v1.9.0`**
  (multiplexación real, medida en 14,1×); la condición 2, pérdida real, sigue abierta.
- **La skill elige backend sólo si nadie nombra el modelo** (`v1.9.0`): con `--skill` declarado y
  un prompt clasificado, la consulta viaja con `model_id` vacío —comodín que el router ya
  soportaba— y la especialidad reparte entre backends. Con modelo explícito la skill vuelve a ser
  un filtro, no un redirector. Se reabre si aparece un cliente que necesite las dos cosas a la vez:
  hoy pedir «matemáticas» a `ncm` es un 404 deliberado, no un reenvío silencioso.

---

## 5. Próximos pasos recomendados

1. **Medir en dos máquinas de verdad.** Es el único hueco que invalida la categoría entera de las
   mediciones de red. Un `verify.sh` contra `--gossip-host <ip-real>` y una traza de p95 con y sin
   lectura replicada convertirían «diseñado para escalar» en «escala hasta donde se midió».
2. **Propagar la cancelación por el salto.** El endpoint ya existe y el perdedor aborta en
   local; falta que el nodo que recibe la cancelación la reenvíe al siguiente del pipeline y que
   el motor externo sepa cancelar. Es donde queda el coste del hedged read.
3. **Reenvío en el gossip antes de bajar el fan-out.** Con empuje puro, reducir el fan-out
   *empeora* el descubrimiento: cada nodo avisa a menos y nadie reenvía. El orden correcto es
   primero el reenvío con dedup y límite de saltos, después el fan-out pequeño.
4. **Entrenar el condicionamiento de la NCM.** La mecánica ya está implementada y probada
   (`NcmConditionedCodeHead` con cadena entre niveles y *nested dropout*); lo que falta son los
   pares `(activación, códigos por nivel)` para ajustar el embedding y los cabezales. Hasta
   entonces la clase se presenta como estructura, no como modelo: su docstring lo dice y
   `train_ncm_head.py` sigue entrenando la cabeza paralela.
5. **Cerrar el primer contacto del gossip.** TOFU detecta la suplantación *después* del primer
   anuncio. Una lista de claves permitidas o una CA lo cerraría antes, y es lo único que separa
   «el que llegue primero gana» de «sólo entran los que deben».
6. **Publicar `1.7.0`.** Hecho: transporte por flujos, `PeerPool` todavía fuera, y **QUIC
   implementado y opcional** con los números en contra (4,23× más lento que TCP en loopback). El
   motor no se vende como mejora: la condición para que sea el transporte por omisión sigue siendo
   una medición con `netem` por encima de `IDLE_PER_PEER` conexiones concurrentes.
7. **Migrar el `PeerPool` a `TransportConnector`.** Hecho en `v1.8.0`: el pool guarda
   `Box<dyn TransportStream>` y conecta por el trait, así que la salida pasa por la misma
   abstracción que la entrada. Lo que la migración **no** trajo es la excusa para cambiar de
   transporte: el estrés de `docs/benchmarks/quic-stress.md` mide que el bloqueo de cabeza de cola
   es real en TCP con **una** conexión, que QUIC lo elimina, y que el `PeerPool` nunca lo tuvo
   porque abre una conexión por petición. En la comparación que el propio test propuso —50
   peticiones, la primera retenida 500 ms— TCP tarda **4,5 ms** en servir la última rápida y QUIC
   entre **92 y 270 ms**.
8. **Multiplexar de verdad sobre QUIC.** Hecho en `v1.9.0`: la condición se cumplió, y al cumplirla
   apareció un defecto real. `QuicConnector::connection` soltaba el candado antes del *handshake*,
   así que 50 peticiones simultáneas con el pool frío abrían 50 conexiones TLS (50 handshakes)
   mientras el código «parecía» multiplexar. Corregido, y el instrumento que debía delatarlo también
   estaba mal: `open_connections()` contaba entradas del mapa y la segunda conexión sobrescribía la
   entrada de la primera. Ahora `handshakes()` cuenta lo que ocurre, no lo que se guarda.
9. **Medir con `netem` de verdad.** Es lo único que falta para cerrar el ADR 0009, y ahora está
   claro por qué: no falta instrumento en el repositorio sino descarte por debajo de TCP.
   `mesh-net-emulator` cubre todo lo demás (latencia, cola, robustez del framing) sin Docker.
10. **Sondear al par antes de creerle.** El descubrimiento activo de la `v2.2.0` resuelve el
    problema de *no encontrar* al experto; el que queda es el de *encontrar a quien dice serlo y no
    lo es*. Un `health` antes de enrutar, o una puntuación de aciertos por par, convertiría la
    consulta en una promesa comprobada. Hoy el fallo se ve como `502` en el reenvío.
11. **Medir si `k > 1` bate a `k = 1`.** `--skill-top-k` y sus cuatro agregadores (`first`, `longest`,
    `quality` desde la `v2.4.0`, `vote` desde la `v3.1.0`) siguen sin una medición que demuestre que
    reclutar especialistas vale más que quedarse con el mejor. Si no lo demuestra, la conclusión
    honesta es que el mejor `k` es 1 y hay que decirlo.
