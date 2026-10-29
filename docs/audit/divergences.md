# Divergencias nombradas

> Casos en los que **el nombre promete más de lo que la mecánica hace**. No es un catálogo de
> errores: en varios de ellos el código es correcto y el nombre es el que miente; en otros el
> nombre es correcto y falta el código. La distinción está en la columna «qué falta».
>
> Toda línea citada es del árbol de `v2.4.0` (`ad50484`). Método: lectura del código, no
> búsqueda en internet.

## Escala de severidad

| Severidad | Criterio |
| --- | --- |
| **Crítica** | El nombre es la propuesta de valor del producto. Si miente, el producto es otro. |
| **Media** | El nombre describe algo que existe pero con un alcance mucho menor del que sugiere. |
| **Baja** | El nombre es correcto y el propio código declara el límite. Solo despista a quien no lee el docstring. |

---

## 1. Tabla de divergencias

| # | Nombre | Qué promete | Qué hace realmente | Evidencia | Severidad |
| --- | --- | --- | --- | --- | --- |
| 1 | **NCM** (Neural Codebook Model) | Un modelo generativo jerárquico sobre códigos discretos, alternativo a un LLM | Un cuantizador residual de bytes + un fragmento de transformer denso de **pesos aleatorios y congelados**, sin conexión entre ambos y sin bucle de generación | `ncm_transformer/layer_fragment.py:252` (`manual_seed`), `:257` (`requires_grad_(False)`); `dataplane/service.py:27` importa solo el fragmento. Ningún `.pt`/`.safetensors` en `git ls-files` | **Crítica** |
| 2 | **VQ-VAE** (tokenizador) | Un autoencoder vectorial-cuantizado con pérdida de reconstrucción y de compromiso | Un **k-means online** residual. No hay encoder ni decoder neuronales, ni un solo `backward()` en el fichero | `ncm_tokenizer/tokenizer_wrapper.py:125-243`; el codebook es `nn.Parameter(requires_grad=False)` y `update` va bajo `@torch.no_grad()` | **Crítica** |
| 3 | **Coarse-to-fine** | `generate_coarse_to_fine`: generar nivel a nivel, de grueso a fino, con todos los códigos de un nivel en paralelo | Existe la función y existe la cabeza con `nested_dropout`… **usada solo por tests**. El servicio no la llama | `layer_fragment.py:635` y `:719`; `git grep` de `NcmConditionedCodeHead` solo aparece en `tests/python/test_fragment.py:22` | **Crítica** |
| 4 | **Fragmento del modelo** en el servicio | Cada nodo ejecuta una parte real de la red | Cada nodo ejecuta bloques con pesos sembrados por semilla, sin entrenamiento. La inferencia "funciona" y devuelve bytes con la forma correcta | `layer_fragment.py:248-258`: el constructor siembra y congela. `FrameProjection` lo admite en su docstring (`:463`): «el fragmento tiene los pesos congelados y no hay corpus con supervisión» | **Crítica** |
| 5 | **Cada capa en un ordenador** (arquitectura del README `v0.1.0`) | Un pipeline partido por capas que atraviesa la LAN | `plan_swarm` decide el reparto y `forward_levels` lo puede ejecutar, pero el **camino de petición** no hace forward fragmentado: enruta a un nodo que sirve un modelo completo | `crates/core/hecate-node/src/ingress.rs:2947`: única aparición de `Cluster`, y solo convierte el enum a `"Cluster"` para un mensaje | **Crítica** |
| 6 | **Skill-MoE** | Mezcla de expertos: `k` especialistas que combinan su conocimiento | Una **tabla de palabras clave** que elige a quién preguntar, más una **carrera** (o un juez) que se queda con una respuesta. No hay mezcla | `ingress.rs:376-441`: `CODE_KEYWORDS`, `MATH_KEYWORDS`, `CREATIVE_KEYWORDS` y `classify_skill`. El propio docstring lo admite (`:469`): «llamarlo Skill-MoE y dejar que el nombre haga el trabajo» | **Media** |
| 7 | **Métrica de calidad** / `quality_score` | Un número que dice si una respuesta es mejor que otra | Un **juez heurístico**: `0,55 · longitud_saturada + 0,45 · cobertura_de_palabras`. Ordena candidatos; no mide calidad | `quality.rs:55,58,65,71` y `:164`. Sin conjunto de tareas con respuestas de referencia ni pesos calibrados | **Media** |
| 8 | **Speculative decoding** | Rechazo especulativo real entre dos modelos, con ganancia de reloj medida | Una **simulación** sobre vectores de probabilidad sintéticos. Su único llamador es un subcomando de CLI que la propia ayuda etiqueta como barrido | `mesh-orchestrator/src/speculative.rs:124` (`speculative_round`) y `:205` (`simulate`); único llamador externo `hecate-node/src/main.rs:106` | **Media** |
| 9 | **Gossip epidémico** | Propagación epidémica con anti-entropy, reconciliación de vistas y reparación tras partición | Empuje a pares conocidos **con reenvío y tope de saltos** (eso sí es difusión). Falta anti-entropy, detección de partición y reparación | `ingress.rs:95-97` describe exactamente lo que hay y lo que falta; `MAX_GOSSIP_HOPS = 3` en `:158` | **Baja** |
| 10 | **TLS en el enjambre** — **cerrado en parte el 2026-10-29 (`7bc36ca`)** | Canal cifrado, o al menos autenticado, en toda la superficie | Desde la `v3.1.0` el **ingress** habla TLS 1.2/1.3 con `--tls-cert`/`--tls-key`, y `/health` publica `tls_enabled`. El **plano de datos** (tramas entre workers) sigue por TCP plano salvo `--transport quic`. **No hay autenticación de cliente**: TLS da confidencialidad, no identidad | `crates/core/hecate-node/src/tls.rs`, `ingress.rs` (`serve_with_tls`), `tests/tls.rs` (4 pruebas), ADR 0021 | **Baja** (era Media) |
| 11 | **LoRa / BLE** | Enlaces alternativos de bajo consumo | Variantes del enum para que la política pueda nombrarlas, con MTU y RTT de referencia. `open_strict` devuelve `Unsupported` | `transport.rs:106` y `:111`: «**No implementado**: sólo declarado» | **Baja** |
| 12 | **QUIC** | Un transporte mejor para el enjambre | Motor real (`quinn`, flujos por petición) y **más lento que TCP en loopback**: 8,74 ms vs 2,07 ms a 8 idas y vueltas. No es el transporte por omisión (`--transport` vale `tcp`) | `CHANGELOG.md:483-520`; `main.rs:524`: `unwrap_or("tcp")` | **Baja** |
| 13 | **Telomerase** | Un ciclo que hace al enjambre más listo con el tiempo | El ciclo completo existe: extrae, fusiona con FedAvg y **aplica** a los nodos que contribuyeron, y desde `v2.4.0` corre solo. Lo que no existe es la prueba de que mejore nada | `telomerase.rs:177` (`telomerase_round`) con `link.apply(...)` dentro; `ingress.rs:668` (`TelomeraseCounters`). Falta el paso 4 de `targets.md` §W2 | **Media** |
| 14 | **Cuatro modos de operación** | Cuatro modos con estado: autonomo, swarm, growth, degradado | Tres tienen estado (`healthy`, `healthy`, `degraded`). El **autónomo** aparece con `—`, y su descripción incluye «entrena su adaptador», que el nodo no hace por sí solo | `README.md:123-131` (el autónomo en `:127`) | **Media** |
| 15 | **`vocab_size`** del tokenizador | Tamaño del vocabulario efectivo, que debería ser $K^S$ | Publica el **producto** $K \cdot S$ = 96, mientras `docs/ncm.md:55-58` afirma $K^S$ = 32 768. El docstring y la propiedad se contradicen dentro del mismo fichero | `ncm_tokenizer/tokenizer_wrapper.py:100-102` (producto) frente a `:96` (exponencial para el tope de 64 bits) | **Media** |
| 16 | **Escala del enjambre** — **medida el 2026-10-29 (`bb2591f`)** | «Funcione infinitamente… 10 000 ordenadores» | «2–100 machines on the LAN». Lo medido hasta la `v3.0.0` eran 3-4 procesos. Desde la `v3.1.0` se miden **10 procesos y 100 peticiones**: 100/100, p50 0,88 ms, p95 15,68 ms, todo en loopback y con motor mock | `docs/benchmarks/scale-10.md`; `tests/scale.rs`. Las latencias heterogéneas **no** se pueden declarar (`--ingress-seed` no tiene campo de latencia) y el documento lo dice | **Media** |he same LAN», sin decir en ningún sitio por qué 100 ni qué se rompe al pasar | `README.md:128` frente a la declaración del autor | **Media** |
| 17 | **`docs/ncm.md`** | Documenta la API y la arquitectura de la NCM | Documenta métodos que no existen (`NcmTokenizer.train()`, `to_json()`, ficheros `*.vqvae`) y una «torre de bloques transformer» que reconstruye, cosa que el código no hace | `docs/ncm.md:62,71,75-77,6` frente a `tokenizer_wrapper.py:377,416,436-507` | **Media** |
| 18 | **`docs/targets.md`** como estado del proyecto — **corregido el 2026-10-29 (`9c252d2`, `6388cd9`)** | El estado de hoy | Estaba firmado como estado de la `v2.3.0` y desfasado en dos secciones. Desde la `v3.1.0` las cifras de §1 son las del recuento, §2.1 y §2.3 dicen «cerrado en parte» con lo que falta nombrado, §2.7 está cerrado, §2.9 es nuevo (el tap) y §2.8 sigue abierto porque nadie lo arregló | `docs/targets.md` | **Baja** | desde `v2.4.0`) y §2.5 dice «Telomerase no tiene disparador ni consumidor» (tiene los dos). También da 810 tests, 23 puertas y 17 ADR, cuando hay 828, 22 y 19 | `docs/targets.md:18-21,54,74` | **Baja** |
| 19 | **`docs/research/01-*`** | Auditoría del NCM contra la especificación | Correcta cuando se escribió, **hoy parcialmente obsoleta**: afirma que no existe puente tokenizador↔transformer ni nested dropout, y ambos entraron el 2026-10-28 | `docs/research/01-*.md` §2.2 frente a `layer_fragment.py:447` (`FrameProjection`) y `:511-526` (`nested_dropout`) | **Baja** |
| 20 | **CHANGELOG** — **corregido en la `v3.0.0`** | Una sección por versión | Tuvo **dos encabezados `## [2.3.0]`** durante la `v2.3.0`/`2.4.0`: uno en `:95` con tres entradas huérfanas duplicadas y el real en `:118`. Se eliminaron las 23 líneas duplicadas tras comprobar que las tres entradas también estaban en `2.4.0` | `CHANGELOG.md` | **Baja** |
| 21 | **El tap de conocimiento** — **cerrado en parte el 2026-10-29 (`758d653`, `0c5ccd0`)** | Que la IA mayor consulte a las pequeñas y **se lleve algo** | Existe el registro: `--tap <ruta>` guarda cada consulta a un par en un JSONL (prompt, respuesta, nota, quién contestó, cuándo), se publica por `GET /v1/tap/export`, y la calidad media medida **decide el enrutado** por delante de la latencia. Lo que no existe es el aprendizaje: el tap **no mueve pesos**. Convertir el fichero en un adaptador es `W2` de `targets.md` §3 | §2.3 de este documento; `crates/core/hecate-node/src/tap.rs`; `architecture/v3-ingress-federation.md` §10 | **Media** |
| 22 | **Un salto del pipeline es un punto único de fallo** — **abierto, medido el 2026-10-29 (`2e661d0`)** | Tolerar la caída de un nodo del medio «con menos capacidad» | La cadena **se rompe**: la tabla de reenvío tiene una dirección por capa (`worker.rs:88`) y no hay reintento (`:741`). `failover()` existe pero vive en el plano de control y repara la petición **siguiente**. Los procesos de los extremos siguen vivos (~2 s de plazo por salto muerto) | `docs/benchmarks/pipeline-failover.md`; `tests/pipeline.rs::matar_el_nodo_del_medio_...`; `targets.md` §2.8 | **Alta** | lo detecta porque `check_changelog_history` comprueba que cada etiqueta tenga sección, no que sea única | `CHANGELOG.md:95` y `:118` | **Baja** |

---

## 2. Las cuatro que importan

El resto son despistes de nombre. Estas cuatro son el producto.

### 2.1 La NCM no tiene pesos

`NcmLayerFragment.__init__` hace `torch.manual_seed(self.config.seed)` y después
`parameter.requires_grad_(False)`. El resultado es un transformer **estable y reproducible
pero arbitrario**. La inferencia devuelve tensores con la forma correcta, así que todos los
tests de contrato pasan y todos los benchmarks miden latencia real — pero la «respuesta» no
significa nada, porque no hay nada aprendido.

**Qué falta para que el nombre sea verdad:** pesos entrenados y versionados, y un corpus con
objetivo. `docs/research/01-*.md` §2.4 enumera las seis piezas (C1–C6); ninguna es un
renombre.

**Por qué no es un bug:** el código lo dice. `FrameProjection` lo escribe en su docstring
(«**No está entrenada**… se inicializa con una semilla fija y se documenta como lo que es»).
El fallo no está en el código, está en que `README.md` y `docs/ncm.md` presentan NCM como la
arquitectura del producto sin repetir esa frase.

### 2.2 El pipeline por capas no está en el camino de servicio

Hay tres piezas reales: el planificador reparte rangos (`partition.rs`), el fragmento sabe
ejecutar varios niveles (`forward_levels`), y el contrato de bytes está validado a ambos
lados. Lo que no hay es **quien las encadene durante una petición**. El ingress elige un
nodo y le reenvía el prompt completo.

Consecuencia medible: el objetivo «cada capa en un ordenador» está implementado como
*planificación*, no como *ejecución*. Un usuario que arranque el binario hoy obtiene un
enrutador, no un pipeline.

### 2.3 El «tap» no existe — **cerrado en parte en la `v3.1.0`**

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

**Qué sigue faltando, y es la mitad que importa.** El tap **no mueve pesos**. La única pieza del
repositorio que transfiere conocimiento entre nodos sigue siendo la telomerasa, y lo hace por
**promedio de pesos** (FedAvg), no por consulta. El fichero es el material; convertirlo en un
adaptador que la telomerasa promedie y un nodo aplique es `W2` de
[`targets.md`](../targets.md) §3, y sigue abierto. Ver
[`architecture/v3-ingress-federation.md`](../architecture/v3-ingress-federation.md) §10.

### 2.4 La escala se recortó sin decirlo

El objetivo habla de 10 000 ordenadores. El README dice 2–100. Entre esos dos números no hay
un análisis: hay un cambio de cifra. Lo medido son tres o cuatro procesos en loopback.
Cualquier afirmación sobre escalar a miles de nodos —y el proyecto no la hace, pero el
objetivo la pedía— carece de instrumento.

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
