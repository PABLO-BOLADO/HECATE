# 06 · Propuesta de arquitectura

> **Qué es este documento:** la especificación del upgrade arquitectónico. **Firmas, invariantes y
> justificación.** No es código de producción: nada de lo que sigue se ha escrito en `crates/`.
> Es la propuesta que el usuario aprueba o rechaza antes de la sesión de implementación.
>
> **Restricción de partida `[REPO]`:** el punto único de decisión que este documento introduce
> **no existe hoy** (`00-repo-inventory.md` §0.5). Y `NO_HOT_SWAP` (`supervisor.rs:285-286`)
> impide el cambio de variante en caliente, así que ninguna firma de aquí puede prometerlo.

---

## 3.1 Máquina de estados dual

### Firmas propuestas

```rust
/// Identificador estable de nodo en el mesh. Ya existe el concepto en el protocolo;
/// falta el tipo. Hoy los nodos son `String` sueltos (`mesh-router/src/session_hash.rs:34`).
pub struct NodeId(String);

/// Rol de un nodo cuando participa en un clúster.
///
/// Hoy no existe: el papel lo decide el subcomando (`hecate-node/src/main.rs:86-118`).
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ClusterRole {
    /// Sirve un tramo del modelo base (lo que hoy hace `Worker`).
    Stage,
    /// Sirve expertos de un modelo MoE (`mesh-scheduler/src/moe.rs:181-196`).
    Expert,
    /// Sirve el plano de datos completo y delega el resto (equivalente a `serve`).
    Ingress,
}

/// Por qué el nodo está degradado. Un motivo, no una cadena de texto libre:
/// el motivo determina qué se puede hacer a continuación.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum DegradationReason {
    /// Un nodo cayó y no había réplica en `redundancy_map`.
    PeerLost { peer: NodeId, layer: u32 },
    /// El host está por encima de umbral y se ha pausado servicio.
    /// Proviene de `host_guard::HostResourceGuard::evaluate` (`host_guard.rs:411`).
    HostPressure { metric: String },
    /// Un nodo volvió pero aún no ha pasado el health check.
    PeerRecovering { peer: NodeId },
}

/// Salud de un par, tal como la mide el camino existente.
///
/// El health check **debe** usar GET en los motores HTTP. Ver
/// `mesh-worker-net/src/backend/llama_cpp.rs:109-115`: `POST /health` daba 404 y el `mock`
/// en proceso lo ocultaba.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum PeerHealth {
    Healthy,
    Degraded,
    Unreachable,
}

/// Estado del nodo en el mesh. La transición es atómica y observable.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum NodeMode {
    /// Un nodo sirve su variante local. Es lo que hoy hace `serve`.
    Standalone,
    /// N nodos con reparto. Es lo que hoy hace `orchestrate`, pero sin poder salir de ahí.
    Cluster { role: ClusterRole, peers: Vec<NodeId> },
    /// El pipeline sigue, con menos capacidad y con el motivo escrito.
    Degraded { reason: DegradationReason, active_peers: Vec<NodeId> },
}

/// Recibo de una transición. Existe para que la transición sea **observable**:
/// sin esto, un cambio de modo es un efecto secundario que nadie puede auditar.
#[derive(Debug, Clone)]
pub struct TransitionReceipt {
    pub from: NodeMode,
    pub to: NodeMode,
    /// Qué se perdió, explícitamente. Ver `03-dual-mode-local-cluster.md` §4.
    pub lost_state: Vec<LostState>,
    pub at_ms: u64,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum LostState {
    /// Variante de modelo descargada. Coste: `predict_cold_start_ms`, **predicho**.
    ModelVariant(String),
    /// Tensores LoRA en memoria (`python/hecate/telomerase/service.py:56`).
    Adapters,
    /// Sockets ociosos del pool (`mesh-worker-net/src/pool.rs:29`).
    IdleConnections,
    /// Telemetría EWMA del router (`mesh-router/src/state.rs:17`).
    Telemetry,
}

#[derive(Debug)]
pub enum ModeError {
    /// La transición no es legal desde el estado actual. Nunca se «fuerza».
    IllegalTransition { from: NodeMode, to: NodeMode },
    /// El plan no cabe: `InsufficientCapacity` viene de `mesh-scheduler/src/moe.rs:396`.
    DoesNotFit { detail: String },
    /// Se pidió algo que el plano de datos no puede hacer hoy.
    /// Ejemplo real: cambiar de variante (`NO_HOT_SWAP`).
    Unsupported { detail: String },
}

/// El punto único de decisión que hoy falta.
pub trait ModeController: Send + Sync {
    fn current(&self) -> NodeMode;

    /// Aplica la transición o la rechaza. Nunca deja el estado a medias.
    async fn transition(&mut self, target: NodeMode) -> Result<TransitionReceipt, ModeError>;

    /// Un latido de par. Puede disparar una transición **por sí solo**: es la diferencia
    /// entre tener un controlador y tener un `enum` que alguien consulta a veces.
    fn on_heartbeat(&mut self, peer: NodeId, health: PeerHealth);
}
```

### Por qué un trait y no un `enum` con `match` disperso

Esta es la decisión de diseño más importante del documento, y la justificación no es estética:

1. **Porque el punto único de decisión es exactamente lo que hoy falta.** Hoy el «modo» se
   materializa en un `match` en `main.rs:86-118` y el estado en `ClusterState`
   (`mesh-orchestrator/src/lib.rs:77-88`), que **nadie del lado del worker consulta**. Poner un
   `enum` nuevo sin un trait que lo gobierne reproduce el problema con nombres distintos: el enum
   se consulta en cinco sitios y se muta en tres, y nadie sabe cuál es la verdad.
2. **Porque `transition` devuelve un recibo.** Sin `TransitionReceipt` no se puede auditar qué se
   perdió. Y en este proyecto la pérdida de estado **importa**: hoy la mitad del «estado» que se
   suele citar no existe (`03-*.md` §4.1), así que el recibo es también el mecanismo que impide
   volver a prometer cosas falsas.
3. **Porque `on_heartbeat` devuelve `()` y puede transicionar.** Un trait que solo responde a
   `current()` no es un controlador, es un getter. La transición tiene que poder originarse en el
   camino de salud, que ya existe (`lib.rs:607-620`).
4. **Porque permite dos implementaciones y un test A/B honesto.** `HeartbeatModeController` (sin
   consenso) y, más adelante, `QuorumModeController`. Con un `enum` habría que duplicar el estado.
   Ver `03-*.md` §3.2: se recomienda heartbeat simple primero, con condición de reapertura.

### Dónde se cablea (y dónde no)

| Punto | Se toca | Motivo |
| --- | --- | --- |
| `main.rs:86-118` (despacho) | **Sí**: `serve` y `orchestrate` pasan a construir un `ModeController` | Es donde hoy se decide todo |
| `worker.rs` (bucle de servicio) | **Sí**: consulta `current()` por petición | Cascadia `[BRIEFING]`: el ingress es el punto de decisión |
| `lib.rs:607-620` (bucle de salud) | **Sí**: llama a `on_heartbeat` | Ya existe y ya sondea |
| `supervisor.rs` | **No** | La pausa por presión de host es ortogonal al modo |
| `mesh-scheduler` | **No** | Sigue siendo puro: `transition` le pide un plan y decide con el resultado |

**Invariante de la fase A:** ninguna transición puede cambiar la variante de modelo cargada,
porque `NO_HOT_SWAP` lo prohíbe. `DEGRADED → STANDALONE` sirve **la misma variante**. El cambio de
variante es una fase posterior y hoy no tiene implementación (`supervisor.rs:305-307`).

---

## 3.2 Router de expertos con doble registro

### Firmas propuestas

```rust
/// Identificador de experto. Puede ser un sub-módulo FFN de un MoE
/// (`mesh-scheduler/src/moe.rs:164-178`) o un modelo entero
/// (`growth.rs:56-64`, "Composition of Experts"). El tipo debe admitir ambos
/// porque el repositorio usa las dos acepciones (`00-*.md` §0.6.1).
pub struct ExpertId(String);

/// Handle a un experto servible. `model_id` es lo que hoy usa el router para enrutar
/// (`swarm_route.rs:175`), así que se conserva: no se rompe lo que ya funciona.
pub struct ExpertHandle {
    pub id: ExpertId,
    pub model_id: String,
    /// Perfil de coste del experto: lo que permite comparar local contra remoto.
    pub cost: ExpertCost,
    /// Skill declarada. **No inferida todavía.** Ver la nota de honestidad más abajo.
    pub skill: Option<SkillTag>,
}

#[derive(Debug, Clone, Copy)]
pub struct LatencyEstimate {
    pub p50_ms: f64,
    /// `true` si viene de una medición de este nodo; `false` si es un valor por defecto.
    /// Mismo espíritu que `FieldSource` en `mesh-profiler/src/capability.rs:83`.
    pub measured: bool,
}

pub struct ExpertRegistry {
    /// Expertos que este nodo puede servir sin red.
    pub local: Vec<ExpertHandle>,
    /// Expertos accesibles en el mesh, con su latencia estimada.
    pub remote: Vec<(NodeId, ExpertHandle, LatencyEstimate)>,
}

/// Consulta tal como llega al router. `skill` empieza siendo `None` y es el hueco
/// que la fase B llena; el resto ya existe.
pub struct Query {
    pub model_id: String,
    pub prompt_tokens: u32,
    pub skill: Option<SkillTag>,
    pub max_latency_ms: Option<f64>,
}

pub struct ExpertSelection {
    pub handle: ExpertHandle,
    pub origin: Origin,
    pub weight: f64,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Origin {
    Local,
    Remote(NodeId),
}

pub trait ExpertRouter {
    /// Selecciona k expertos por skill inferida de la query.
    /// Prefiere local si la latencia estimada es menor.
    fn route(&self, query: &Query, registry: &ExpertRegistry) -> Vec<ExpertSelection>;
}
```

### Por qué este diseño y no otro

**Contra Skill-MoE `[BRIEFING]`, tres decisiones deliberadas:**

1. **Routing por skill, no por tarea.** `selector.rs:143` ya tiene `TaskSpec.task`, que es
   **un nombre** («chat», «embedding»). Eso es routing por tarea y es lo que hace que la
   composición pierda contra el mejor especialista (`growth.md:48-52`: 1,054 vs 1,110). La unidad
   de decisión debe ser la consulta.
2. **Gradient-free.** El trait devuelve una selección sin gradiente ni entrenamiento en línea. Eso
   es lo que permite que `GrowthAction::AddExpert` (`growth.rs:56-64`) sea seguro: añadir un
   experto no invalida el router. Un router entrenado obligaría a reentrenar cada vez que entra un
   nodo.
3. **Batch por experto.** `route` devuelve un `Vec<ExpertSelection>`, **no un solo experto**. La
   lista es lo que permite agrupar peticiones por experto y no recargar modelos entre peticiones.
   Si devolviera uno solo, el batching sería imposible por construcción.

**Y la parte que hay que decir en voz alta:** `SkillTag` es hoy `Option<SkillTag>` porque **no
existe ningún mecanismo de inferencia de skill en el repositorio**. Búsqueda de
`embedding|classifier|intent` en `crates/core/**`: solo etiquetas del catálogo. Por tanto:

> **La fase B no empieza por el router: empieza por definir cómo se infiere `SkillTag`.** Si no hay
> forma de inferirlo, `route` degrada a lo que ya existe (coste mínimo + afinidad de sesión) y
> **la fase B no aporta nada**. Eso hay que declararlo antes de empezar, no después.

### Regla de desempate local vs remoto

```text
si latency_estimate(local) <= latency_estimate(remote) + margen_de_red
    → preferir local
si no
    → remoto, pero solo si el experto local devuelve peor calidad en la skill
```

`margen_de_red` es una **política**, no una medida, y debe ir en el ADR de la fase B con su
condición de reapertura. Hoy lo único medido es el RTT de loopback (0,036 ms,
`hardware-real.md:44`), que **no es un enlace** (`methodology.md:58`). Sin dos máquinas, el margen
se elige por política.

---

## 3.3 Política de expertos

| Caso | Política | Paper | Coste | ¿Por defecto? |
| --- | --- | --- | --- | --- |
| Misma familia (Qwen2.5, Qwen2) | **Symphony-MoE**: backbone compartido + alineación funcional por activaciones | `[BRIEFING]` | Medio | **Sí** |
| Familias distintas (Llama + Qwen + Mistral) | **NinaXander**: un adaptador latente compartido por cruce, topología en estrella | `[BRIEFING]` | Alto | Solo con caso de uso |
| Expertos congelados + router aprendido | **BTS / Nexus**: stitch layers sobre un seed model común | `[BRIEFING]` | Bajo-medio | Sí, como paso intermedio |
| Composición de salidas (lo que ya hay) | Mantener como **suelo medido** | `[REPO]` `compose.py:125` | Nulo | Como baseline, no como objetivo |

### Recomendación por defecto y justificación

**Misma familia + Symphony-MoE.** Tres razones, en orden de peso:

1. **El repositorio ya asume familia única.** `model_zoo` trabaja con variantes del **mismo**
   modelo (`catalog.py:130-236`) y `merge.py:135-141` exige mismo `base_model` y mismas formas. El
   caso homogéneo es el que el código ya soporta; el cross-family exigiría deshacer invariantes.
2. **Cross-family exige $O(F)$ adaptadores entrenados y validados por tarea**, y hoy no hay ni un
   segundo modelo cargado: `final.md:65` declara que vLLM y MLC no están instalados.
3. **El riesgo de promediar sin alinear es silencioso**, y este proyecto construye sus propios
   checkpoints, así que el desalineamiento no lo detectaría nadie de fuera. La alineación funcional
   no es un lujo: es la condición para que el régimen A no empeore el modelo.

### Condición de reapertura del cross-family

Se adopta NinaXander solo si se cumplen **las tres**: (i) hay un segundo modelo de familia distinta
servido por un nodo real; (ii) hay una tarea medida donde el experto de la otra familia gana al de
la base por más margen que el coste del adaptador; (iii) hay un informe de degradación del
adaptador por tarea con la disciplina de `merge.py:226` (`MAX_DEGRADATION = 0.05`).

---

## 3.4 Upgrade de eficiencia priorizado

Ordenado por ganancia/coste (detalle y justificación en `04-efficiency-upgrade.md` §2):

| Orden | Vía | Ganancia | Coste | Riesgo | Condición de reapertura |
| --- | --- | --- | --- | --- | --- |
| 1 | **Speculative como experto del router** | 1,3–2,5× p50 en tareas repetitivas `[BRIEFING]` | Bajo | Medio | Se revisa si el hit rate con un draft real baja de 0,5 |
| 2 | **Crear KV cache de ejecución** (prerrequisito) | Habilita desagregación prefill/decode | Medio | Medio | Si no hay caso multi-turno medido, no se hace |
| 3 | **KV comprimida sobre ese cache** | 3,5–4,7× de tráfico KV (códec **ya medido**) | Bajo tras el 2 | Bajo | Se revisa si el error de reconstrucción degrada la generación (hoy `NO`, `final.md:67`) |
| 4 | **NCM coarse-to-fine** | Cierra la deuda documental | Medio-alto | Alto reputacional | Se revisa si el usuario decide renombrar |
| 5 | **Híbridos MoE-SSM** | O(n) frente a O(n²) `[BRIEFING]` | Alto | Alto | Cuando haya un nodo real sirviendo un híbrido |

### La primera implementación concreta

**V3 + fase B juntas**, porque comparten objeto:

```text
ExpertRegistry.local  = [ target_model, draft_model ]
ExpertRegistry.remote = []

Query { model_id: target, skill: None, … }
   → ExpertRouter::route devuelve
       [ ExpertSelection { draft, Local, w=1.0 },
         ExpertSelection { target, Local, w=1.0 } ]
   → speculative_round(target, draft, cfg)   // ya existe: speculative.rs:124
```

No se inventa nada: `speculative_round` ya está implementado y validado contra la teoría
(desviación ≤ 0,009, `backend-federation.md:53`). Lo nuevo es **que el draft sea un experto del
registro**, con lo que el router no necesita saber que existe decodificación especulativa.

---

## 3.5 Invariantes que la implementación debe respetar

1. **Ningún trait nuevo sin al menos un test contra un servicio real, o marca explícita de
   `solo mock`.** Es la lección de `llama.cpp`: `POST /health` daba 404 y el `mock` lo ocultaba
   (`llama_cpp.rs:109-112`).
2. **`transition` es atómica**: si falla, el estado no cambia. Nada de estados intermedios.
3. **`TransitionReceipt.lost_state` no puede contener elementos que no existan.** Hoy
   `LostState` no tiene variante de KV cache **porque no hay KV cache**. Añadirla sería mentir.
4. **El router no puede degradar el comportamiento actual.** Si `route` no encuentra señal de
   skill, devuelve lo que devuelve hoy `route_request` (`swarm_route.rs:175`): coste mínimo y
   `model_id` exacto. Se implementa primero la equivalencia y se comprueba con un test A/B.
5. **El health check usa GET** en cualquier motor HTTP, con el test de regresión
   `backend/http.rs:371-388` como guardia.

---

## 3.6 Criterio de salida de este documento

- [x] `NodeMode`, `ClusterRole`, `DegradationReason`, `LostState`, `TransitionReceipt`,
      `ModeController` con firmas completas.
- [x] `ExpertRegistry`, `ExpertHandle`, `LatencyEstimate`, `Query`, `ExpertSelection`,
      `ExpertRouter` con firmas completas.
- [x] Justificación explícita de **por qué trait y no enum** (cuatro razones, la primera es que el
      punto único es lo que falta).
- [x] Justificación contra Skill-MoE: skill no tarea, gradient-free, batch por experto.
- [x] Política de expertos con **recomendación por defecto** y condición de reapertura.
- [x] Tabla de eficiencia ordenada con la primera implementación concreta.
- [x] Declaración honesta de lo que **no** se puede prometer: cambio de variante (`NO_HOT_SWAP`) y
      inferencia de skill (no existe).
