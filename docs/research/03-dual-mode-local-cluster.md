# 03 · Modo dual local / clúster: máquina de estados

> **Pregunta que responde este documento:** ¿cómo se consolida el modo dual sin que sean dos
> sistemas distintos?
>
> **Punto de partida verificado:** hoy **no existe** ni un tipo que represente el modo de un nodo
> ni un punto único de decisión ni una transición en ejecución. Ver `00-repo-inventory.md` §0.5.
> Este documento define lo que falta; **no lo implementa**.

---

## 1. El gap, en tres frases medidas

1. **No hay tipo de modo.** Búsqueda de `enum .*Mode`, `NodeRole`, `role:` en
   `crates/core/**/*.rs`: **cero resultados**. `proto/hecate.proto:21-202` no tiene campo `role`
   ni `mode`. `[REPO]`
2. **El modo lo decide un `match` de la CLI.** `crates/core/hecate-node/src/main.rs:86-118`:
   `serve` → `:88`, `orchestrate` → `:89`. Sin rama por defecto (`:117`), sin fichero de
   configuración, sin variable de entorno. `[REPO]`
3. **No hay transición.** `serve` (`main.rs:299-372`) no llama a `Cluster`, ni a `Swarm`, ni a
   descubrimiento. `orchestrate` levanta workers **como tareas Tokio en el mismo proceso**
   (`mesh-orchestrator/src/lib.rs:353-421`, `tokio::spawn` en `:414`). Son dos mundos sin
   intersección. `[REPO]`

> **Consecuencia:** un nodo encendido en `serve` **no puede** unirse a un clúster sin reiniciarse
> con otro subcomando. Y al reiniciarse, pierde todo (§4).

---

## 2. Precedentes

Todos `[BRIEFING]`, sin verificación bibliográfica en esta sesión.

### 2.1 Cascadia (sep 2026) — el mismo binario, decisión por petición

Flotas de PCs commodity Intel con CPU + iGPU + NPU. **Cada nodo ejecuta el mismo binario
estático**, sin plano de control dedicado, y **el ingress por request es el único punto de
decisión**.

Lo que HECATE debe copiar de ahí es la **forma**, no el sustrato:

- **Un solo artefacto.** Hoy hay un binario Rust y un servicio Python con flags; el «modo» sale
  del argv. Cascadia sugiere que el modo salga del **estado observado** (¿hay pares?) y no de cómo
  se invocó el proceso.
- **Decisión por petición, no por despliegue.** Hoy `[REPO]` el router no está en el camino
  caliente (`worker.rs:605-606` reenvía por tabla estática). Cascadia pone la decisión exactamente
  ahí.
- **Sin plano de control dedicado.** HECATE ya tiene un orquestador que es «la única autoridad»
  (`docs/redundancy.md:149`). Cascadia sugiere el camino inverso: autoridad distribuida o ninguna.

### 2.2 Skill-MoE / Symbolic-MoE (ICML 2026) — la pieza que enlaza experto y modo

Selección de expertos **a nivel de instancia** por skills inferidas, **gradient-free**, 16 expertos
en una GPU, **+8,15 % absoluto**.

La clave para el modo dual es esta: **el router decide qué experto atiende cada consulta, y ese
experto puede estar local o en el clúster.** Es decir, **la decisión local/clúster y la decisión de
experto son la misma decisión**, tomada en el mismo punto. Si se diseñan por separado, se acaba
con dos políticas que se contradicen — que es exactamente lo que hoy ocurre: `selector.rs` elige
variante por perfil de nodo, `swarm_route.rs` elige pipeline por `model_id`, y nadie compone las
dos. `[REPO]` + `[BRIEFING]`

### 2.3 Narwhal (sep 2026) — desagregación sin recargar

Hot-swap de roles prefill/decode sin recargar pesos. Relevante para el modo clúster, donde un nodo
hace prefill y otro decode.

**Aviso crítico `[REPO]`:** HECATE **no puede** hacer esto hoy. `supervisor.rs:285-286` define
`NO_HOT_SWAP` con el texto «este nodo no puede cambiar de variante en caliente: el plano de datos
aún no recarga modelos», y `PauseOnlyWorker::load_variant` devuelve `Err(NO_HOT_SWAP)` (`:305-307`)
con `ModelZoo::empty` (`:297`). **Cualquier diseño que asuma hot-swap está asumiendo algo que el
código dice explícitamente que no existe.** Narwhal entra como objetivo de fase, no como supuesto.

---

## 3. La máquina de estados

```
                        ┌───────────────────────────────────────────┐
                        │                 BOOT                      │
                        │  perfil HAL (mesh-profiler) + descubrimiento│
                        │  (mDNS, hoy NO enlazado al binario)        │
                        └───────────────────┬───────────────────────┘
                                            │
              ┌─────────────────────────────┼─────────────────────────────┐
              │                             │                             │
              ▼                             ▼                             ▼
     ┌────────────────┐          ┌──────────────────┐          ┌──────────────────┐
     │  STANDALONE    │◄────────►│    DEGRADED      │◄────────►│    CLUSTER       │
     │  1 nodo        │          │  parcial: el     │          │  N nodos,        │
     │  sirve su      │          │  pipeline sigue  │          │  reparto por     │
     │  variante      │          │  con menos       │          │  capas/expertos  │
     │  local         │          │  capacidad       │          │                  │
     └────────────────┘          └──────────────────┘          └──────────────────┘
              ▲                             ▲                             ▲
              └─────────────────────────────┴─────────────────────────────┘
                      transiciones por heartbeat, quórum y presupuesto
```

### 3.1 Las tres transiciones que importan

| Transición | Condición de disparo (medible) | Qué la hace falsable |
| --- | --- | --- |
| `STANDALONE → CLUSTER` | **(a)** ≥ 2 nodos descubiertos **y** anunciando `Describe` correcto; **(b)** heartbeat estable durante **N ciclos consecutivos** (propuesta: N = 5, con intervalo 1 s, es decir 5 s sin pérdidas); **(c)** el modelo **cabe** en el reparto: `plan_swarm` devuelve un plan válido sin `InsufficientCapacity` (`mesh-scheduler/src/swarm.rs:355`, error declarado en `moe.rs:396`) | Si (c) falla pero (a) y (b) se cumplen, el nodo **debe quedarse en STANDALONE** y decirlo. Hoy no hay nadie que lo diga |
| `CLUSTER → DEGRADED` | Un nodo cae (`Op::Health` falla o supera timeout) **y** `redundancy_map` (`mesh-scheduler/src/plan.rs:89`) no tiene réplica para alguna capa afectada | Si hay réplica, **no** se degrada: se reescribe la tabla (`lib.rs:460-505`). Es la diferencia entre failover y degradación |
| `DEGRADED → STANDALONE` | **< 2** nodos vivos. Cada nodo superviviente sirve **su** variante local (`select_variant` sobre su propio perfil medido) | Si el nodo no tiene variante que quepa, el estado es `Failed`, no `Standalone`. Hoy no existe esa distinción |
| `* → CLUSTER` (reapertura) | El nodo que vuelve pasa el health check **con `GET`, no `POST`** | Regresión directa del bug de `v1.3.0`: `POST /health` daba 404 y el `mock` lo ocultaba (`mesh-worker-net/src/backend/llama_cpp.rs:109-115`). El test de regresión ya existe en `backend/http.rs:371-388` |

> **Nota sobre «N ciclos».** El valor N = 5 no es una medida: es una **política**. Se propone como
> tal y se marca como decisión del usuario (§8, pregunta 3). Lo que sí es una medida es el
> intervalo: `main.rs:342-348` usa 1000 ms por defecto para el guardián.

### 3.2 Quórum: sí o no

`[REPO]` **Hoy no hay quórum, ni elección de líder, ni protocolo de membresía.** Búsqueda de
`quorum|majority|vote|raft|consensus` en `crates/core/**/*.rs`: cero coincidencias reales (los
únicos aciertos son la subcadena `raft` de `draft`). El `Cluster` es un **único cerebro**
(`[REPO]`, y `docs/redundancy.md:149` lo declara: «**No hay consenso**: el orquestador es la única
autoridad»).

Hay dos opciones y **no son equivalentes**:

| Opción | Ventaja | Coste | Riesgo |
| --- | --- | --- | --- |
| **Heartbeat simple** (el orquestador cuenta vivos) | Cero código nuevo de consenso; ya existe el bucle (`lib.rs:607-620`) | Ninguno de implementación | **Un solo punto de fallo.** Si el orquestador muere, nadie re-elige. Y un nodo particionado puede creer que el clúster murió |
| **Quórum** (mayoría de nodos) | Tolera la caída del orquestador; evita split-brain | Hay que implementar membresía y votación: **no existe nada** | Dos nodos que se ven y un tercero aislado: hay que decidir a quién se obedece |

**Recomendación `[HIPÓTESIS]`:** **heartbeat simple para la fase A, quórum solo si aparece el
fallo que lo justifica.** Razón: con 3 nodos domésticos y un solo operador, el split-brain es un
problema teórico; el coste de implementarlo bien es alto y el riesgo de implementarlo mal es mayor
que el problema. **Condición de reapertura:** se adopta quórum cuando se observe al menos una vez,
en un experimento reproducible con dos nodos aislados del tercero, que el sistema actual toma una
decisión contradictoria consigo mismo.

---

## 4. Qué estado se pierde en cada transición

Esta es la parte que casi todos los diseños se saltan, y la que hay que escribir con honestidad,
porque **medio inventario dice que hoy ese estado no existe**.

### 4.1 Inventario real del estado `[REPO]`

| Estado | ¿Existe como objeto en ejecución? | Dónde | Se pierde al conmutar |
| --- | --- | --- | --- |
| **KV cache** | **NO.** `kv_cache.rs:43` es un cuantizador (`QuantizedKv { blocks, len }`), sin mapa de sesiones ni desalojo. `kv/cachegen.py:75` es un códec de bits | `mesh-worker-net/src/kv_cache.rs:43`, `python/hecate/kv/cachegen.py:75` | **Nada: no hay nada que perder.** Cualquier promesa de «preservar el KV cache» sería falsa |
| **Afinidad de sesión** | **NO como tabla.** Solo la lista de nodos; el mapeo se **recalcula** por rendezvous hash | `mesh-router/src/session_hash.rs:34`, `:72` | Nada, pero **las sesiones se remapean**: al añadir o quitar un nodo cambian las asignaciones (`:83`, `:99`). El invariante de movimiento mínimo está medido (`docs/benchmarks/final.md:28`) |
| **Residencia de modelo** | **SÍ** (Python) | `python/hecate/model_zoo/selector.py:289-303`: `self._loaded[variant_id] = module` | **Sí.** Habría que recargar. Coste real: `predict_cold_start_ms` (`selector.py:127`) existe pero es **predicción**, no medida |
| **Tensores LoRA** | **SÍ** (Python) | `python/hecate/telomerase/service.py:56` | **Sí.** Y no hay serialización a disco intermedia: `extract_state` produce un `dict` en memoria (`telomerase/extract.py:49`) |
| **Sockets ociosos** | Sí | `mesh-worker-net/src/pool.rs:29` (`IDLE_PER_PEER = 32`) | Sí, y es barato: se descartan en `rewire` (`lib.rs:503`) |
| **Telemetría EWMA** | Sí | `mesh-router/src/state.rs:17`, `worker.rs` (`EWMA_ALPHA` :35) | Sí, se recalcula. Consecuencia: **el router arranca a ciegas** y puede enrutar mal los primeros segundos |
| **Caché de plantilla del motor** | No en HECATE, pero sí en el motor | `docs/benchmarks/backend-federation-real.md:63-65`: el prefix caching de `llama-server` invalidó una medición | **Sí, y es un riesgo de medición**, no solo de rendimiento |
| **Recarga en caliente** | **Explícitamente imposible** | `supervisor.rs:285-286` (`NO_HOT_SWAP`), `:305-307` | Bloqueante: **no se puede evitar la pérdida**, solo declararla |

### 4.2 Tabla de pérdidas por transición

| Transición | Se pierde | Se conserva | Mitigación propuesta | ¿Medible hoy? |
| --- | --- | --- | --- | --- |
| `STANDALONE → CLUSTER` | Sockets del pool; telemetría EWMA local | Variante cargada en Python **si** el nodo sigue siendo el mismo proceso | Mantener el `_loaded` de Python y no reiniciar el proceso al transicionar | **No**: no hay transición que medir |
| `CLUSTER → DEGRADED` | Ninguna sesión, porque no hay tabla de sesiones; se **remapa** | El pipeline sigue con menos nodos | Aceptar el remapeo y declararlo (el invariante de movimiento mínimo ya está medido, `final.md:28`) | Parcialmente: `failover_in_swarm` (`swarm_route.rs:259`) está probado |
| `DEGRADED → STANDALONE` | **La variante del clúster**; hay que cargar la local | Los LoRA si el proceso Python sobrevive | `select_variant` sobre el perfil propio; coste = `predict_cold_start_ms`, **predicho** | **No**: `NO_HOT_SWAP` lo impide |
| `* → CLUSTER` (reapertura) | El estado EWMA del nodo que vuelve | Nada más | Arrancar con `DEFAULT_LATENCY_MS` (`mesh-router/src/state.rs:9`) y corregir con el primer heartbeat | Sí: es solo el health check con GET |

### 4.3 La conclusión incómoda

**El diseño no puede prometer preservación de estado que hoy no existe.** La máquina de estados
de este documento preserva lo que hay:

- **Lo que de verdad hay que preservar es la variante cargada en Python y los tensores LoRA.**
- **Lo que hay que dejar de prometer es el KV cache**, porque no hay ninguno.

Y hay una **condición previa** que el documento debe declarar: **la transición `DEGRADED →
STANDALONE` exige recarga de modelo, y la recarga en caliente no existe** (`NO_HOT_SWAP`). Por
tanto:

> **La fase A no puede incluir `DEGRADED → STANDALONE` con cambio de variante.** Puede incluir
> `DEGRADED → STANDALONE` sirviendo **la misma variante que ya estaba cargada**, y declarar que el
> cambio de variante pertenece a una fase posterior. Cualquier otra cosa es prometer `NO_HOT_SWAP`
> resuelto cuando `supervisor.rs:285` dice que no lo está.

---

## 5. Dónde vive el punto único de decisión

Se propone que el punto único sea **el bucle de servicio de cada nodo**, y que la decisión sea
**por petición**, siguiendo a Cascadia `[BRIEFING]`. Concretamente:

```
petición entrante
      │
      ▼
┌─────────────────────────────────────────────────────────┐
│ ModeController::current()  →  NodeMode                  │
│                                                          │
│   Standalone          →  servir con la variante local    │
│   Cluster { role, … } →  enrutar a experto local/remoto  │
│   Degraded { reason } →  servir con capacidad reducida   │
└─────────────────────────────────────────────────────────┘
      │
      ▼
ExpertRouter::route(query, registry) → Vec<ExpertSelection>
```

Dos decisiones de diseño que hay que justificar (y que se detallan en
`06-architecture-proposal.md` §3.1 y §3.2):

1. **Por qué un trait y no un `enum` con `match` disperso.** Porque **el punto único de decisión
   es lo que hoy falta**. Un `enum` en una crate y `match` en cinco sitios es exactamente el
   estado actual, con nombres nuevos. El trait obliga a que haya **un** objeto que responda
   `current()` y **un** método que ejecute la transición de forma atómica y observable.
2. **Por qué la decisión de modo y la de experto son el mismo punto.** Porque el experto puede
   estar local o remoto (`[BRIEFING]`, Skill-MoE). Si se separan, se acaba con dos políticas que
   se contradicen: hoy `selector.rs` elige variante por nodo y `swarm_route.rs` elige pipeline por
   `model_id`, y nadie compone las dos. `[REPO]`

---

## 6. Criterio de salida de este documento

- [x] La máquina de estados está definida con **tres** estados y **cuatro** transiciones.
- [x] Cada transición tiene condiciones **medibles** (nodos, ciclos, resultado de un plan, código
      de error concreto del código existente).
- [x] Se dice explícitamente **qué estado se pierde** en cada transición, y se marca cuál **no
      existe hoy** (KV cache, tabla de sesiones).
- [x] Se declara la limitación dura: `NO_HOT_SWAP` (`supervisor.rs:285-286`) impide el cambio de
      variante, así que la fase A no puede incluirlo.
- [x] Se plantea el quórum como **decisión abierta** con recomendación y condición de reapertura,
      no como dogma.
- [ ] **No** se ha implementado nada. Las firmas propuestas están en `06-architecture-proposal.md`.
