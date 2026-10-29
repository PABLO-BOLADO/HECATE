# 07 · Plan de implementación por fases

> **Qué es este documento:** la secuencia de implementación propuesta. **No se ejecuta aquí.** Cada
> fase tiene un criterio de salida **medible**; ninguna fase se aprueba por haber escrito código.
>
> **Regla de la fase, heredada del proyecto:**
>
> 1. Ninguna fase se implementa sin que la anterior pase `just check` **y** `just audit`.
> 2. **Ninguna fase crea un tag con una versión que no refleje el estado real** — la lección de
>    `v1.3.0`, donde `HEAD` va 2 commits por delante de la etiqueta.
> 3. Ningún criterio de salida es «está implementado». Es siempre una observación que se puede
>    repetir y, si falla, se nota.

---

## 1. Tabla de fases

| Fase | Versión | Objetivo | Criterio de salida medible | Depende de | Riesgo principal |
| --- | --- | --- | --- | --- | --- |
| **P** | `v1.4.0` | **Prerrequisito de cableado**: propagar el perfil de hardware desde Python | `Describe`/`Profile` de un nodo real devuelve `vram_gb`, `ram_gb`, `has_telomerase` y `local_models` con los valores pasados por CLI, y un test en Rust lo comprueba contra el servicio Python arrancado | — | Bajo. Una línea de cableado en `server.py:200-210` |
| **A** | `v1.4.0` | `ModeController` + `NodeMode` cableados al bucle de servicio | Test de transición `Standalone ↔ Cluster ↔ Degraded` con heartbeats reales | P (opcional), `03-*.md` §3.1 | Medio: `NO_HOT_SWAP` limita `DEGRADED → STANDALONE` |
| **B** | `v1.4.0` | `ExpertRegistry` + `ExpertRouter` con routing por skill | Dos expertos locales y uno remoto; el router elige correctamente en **20/20** consultas | P (obligatorio), `06-*.md` §3.2 | **Alto**: si no hay forma de inferir `SkillTag`, la fase no aporta |
| **C** | `v1.5.0` | Auditar `ncm_transformer` contra la especificación NCM | El transformer implementa coarse-to-fine **o** `docs/ncm.md` deja de afirmar que lo hace | `01-*.md` §2.4 | Alto reputacional si se aplaza |
| **D** | `v1.5.0` | Speculative decoding como experto del router | Hit rate > 60 % en tareas repetitivas; latencia p50 ≥ 1,3× mejor **con distribución** | B, `04-*.md` §1.3 | Medio: hoy es simulación |
| **E** | `v1.6.0` | Composición de expertos de la misma familia (Symphony-MoE mínimo) | Dos expertos Qwen2.5 fusionados; **sin degradación > 5 %** en ninguna tarea | C, `02-*.md` | Alto: promediar sin alinear degrada en silencio |
| **F** | `v1.6.0` | KV de ejecución + KV comprimida en el pipeline multi-nodo | Tráfico KV entre nodos reducido ≥ 3×, **y existe un pipeline que lo mueva** | D (desagregación) | Medio: el códec existe, el pipeline no |

### Nota sobre la fase **P**

No estaba en el encargo y se añade por un hallazgo del inventario: `dataplane/server.py:200-210`
construye `PlaneSettings` **sin** `hardware=` ni `expert_id`, de modo que
`service.py:251-262` anuncia `vram_gb=0.0`, `has_telomerase=False` y `local_models=[]` para
**cualquier** nodo real. Consecuencia: `has_local_intelligence()` (`profile.rs:242`) es siempre
`false`, y `GrowthAction::AddExpert` (`growth.rs:56-64`) **no puede dispararse** desde un nodo vivo.

Sin la fase P, la fase B elige entre expertos que nunca se registran. **Es el arreglo con mejor
relación impacto/coste de todo el plan.**

### Nota sobre la fase **A** y `NO_HOT_SWAP`

`mesh-orchestrator/src/supervisor.rs:285-286` declara:

> «este nodo no puede cambiar de variante en caliente: el plano de datos aún no recarga modelos»

y `PauseOnlyWorker::load_variant` devuelve `Err(NO_HOT_SWAP)` (`:305-307`), con `ModelZoo::empty`
(`:297`). Por tanto **la fase A no puede incluir `DEGRADED → STANDALONE` con cambio de variante**.
Puede incluir la transición sirviendo **la misma variante ya cargada**, y declarar en el ADR que el
cambio de variante está fuera del alcance. Cualquier criterio de salida que diga «al degradar, el
nodo sirve su variante local» está prometiendo algo que el código dice que no puede hacer.

---

## 2. Criterios de salida, en detalle

### Fase P — propagación del perfil

**Criterio:** arrancar `python -m hecate.dataplane --layers 0-5 --vram-gb 6 --ram-gb 64
--local-model ncm-base --telomerase` y obtener de `Profile` exactamente esos valores.

- **Cómo se comprueba:** un test en Rust que arranca el servicio, llama `Profile` y compara campo a
  campo. Si es demasiado lento para `cargo test`, se marca `#[ignore]` **con el motivo escrito** y
  se ejecuta en `scripts/verify.sh`. Nunca se deja sin ejecutar y sin marcar.
- **Qué NO vale:** un test contra `MockDataPlane`. Es exactamente el error de `llama.cpp`: el mock
  devuelve lo que uno espera (`backend/llama_cpp.rs:109-112`).
- **Riesgo de falsa salida:** que el test pase porque el mock también anuncia valores. Hay que
  comprobar el valor concreto, no la forma.

### Fase A — máquina de estados

**Criterio:** un test de integración que ejerza las cuatro transiciones con heartbeats reales sobre
sockets reales.

| Transición | Observación que se debe poder repetir |
| --- | --- |
| `STANDALONE → CLUSTER` | Con 1 nodo, `current()` es `Standalone`. Al arrancar un segundo nodo y pasar 5 heartbeats, `current()` es `Cluster` y el `TransitionReceipt` registra `from`/`to` |
| `CLUSTER → DEGRADED` | Al matar un nodo **sin réplica** en `redundancy_map`, `current()` es `Degraded` con `PeerLost { peer, layer }` correcto |
| `CLUSTER → DEGRADED` (negativo) | Al matar un nodo **con réplica**, `current()` **sigue siendo `Cluster`**: es failover, no degradación (`lib.rs:460-505`) |
| `DEGRADED → STANDALONE` | Con < 2 nodos vivos, `current()` es `Standalone` y `lost_state` **no contiene** `ModelVariant`, porque no se cambia de variante |

- **Riesgo de falsa salida:** usar el `Cluster` en proceso (`lib.rs:353-421`) y llamarlo «heartbeats
  reales». No lo son: son tareas Tokio. El test debe usar **sockets**, como
  `tests/service_gate.rs:30-110`.
- **Riesgo de falsa salida 2:** que `on_heartbeat` nunca dispare la transición y el test la dispare
  llamando a `transition` a mano. Eso no prueba el controlador; prueba el `enum`.

### Fase B — router de expertos

**Criterio:** dos expertos locales y uno remoto; el router elige correctamente en 20/20 consultas.

- **Precondición bloqueante:** definir cómo se obtiene `SkillTag`. Si no hay inferencia de skill,
  el router **degrada** a coste mínimo + afinidad de sesión y el criterio 20/20 se cumple **sin que
  la fase B aporte nada**. Ese caso hay que declararlo como **fallo de la fase**, no como éxito.
- **Criterio de honestidad:** el mismo test debe correr con el router antiguo (`swarm_route.rs:175`)
  y demostrar que el nuevo **no empeora**. Si no mejora en nada, se dice.
- **Riesgo de falsa salida:** un corpus de 20 consultas elegido para que acierte. La selección del
  corpus debe ser anterior a la implementación y describirse en el ADR.

### Fase C — auditoría NCM

**Criterio doble, y **cualquiera de los dos** cierra la fase:

- (a) El transformer implementa coarse-to-fine: existe una cabeza que predice los códigos de un
  nivel, existe el puente de dimensiones, y la generación son $S$ pasos. Verificable por
  inspección de código y por un test que compruebe que el número de pasos es $S$ y no $L$.
- (b) `docs/ncm.md` deja de afirmar lo que no se cumple: se corrigen `:5-12` (torre de
  reconstrucción), `:55-58` ($K^S$ vs producto), `:62,71` (`train()`), `:75-77` (`to_json`/
  `*.vqvae`), y el módulo se renombra a lo que es.

- **Riesgo de falsa salida:** elegir (b) y llamarlo «resuelto» sin tocar `docs/ncm.md`. El criterio
  es que el documento **cambie**, no que se tome la decisión.
- **Coste de (a):** es investigación aplicada. Puede no converger, y eso hay que decirlo antes.

### Fase D — speculative como experto

**Criterio:** hit rate > 60 % en tareas repetitivas y latencia p50 ≥ 1,3× mejor, **con
distribución**.

- **Cómo se mide:** pares intercalados, mínimo 6, alternando el orden, con salt por ejecución para
  invalidar el prefix caching del motor. Es la lección de `backend-federation-real.md:63-65`: la
  primera campaña dio 0,81×/0,93×/0,95× y **se descartó** porque el caché de prefijo hacía la
  segunda pasada más rápida independientemente de la carga.
- **Qué NO vale:** reportar `tokens_per_pass` (que sale de la simulación) como ganancia de latencia.
  El propio CLI ya lo separa (`main.rs:646-650`).
- **Riesgo de falsa salida:** elegir una tarea donde el draft siempre acierta. La tarea debe tener
  entropía declarada de antemano.

### Fase E — composición misma familia

**Criterio:** dos expertos Qwen2.5 fusionados, sin degradación > 5 % en ninguna tarea.

- **Reutilizar el criterio que ya existe:** `merge.py:226` con `MAX_DEGRADATION = 0.05` y
  `MIN_IMPROVEMENT = 0.02`. No inventar un criterio más laxo para la fase E.
- **Criterio de honestidad adicional:** comparar contra el **baseline medido** de composición de
  salidas (`growth.md:48-52`: 1,054 vs mejor especialista 1,110). Si Symphony-MoE no lo supera, la
  fase ha fallado y se dice.
- **Riesgo de falsa salida:** medir solo en la tarea de calibración. Debe haber al menos una tarea
  **no** usada para fusionar.

### Fase F — KV en el pipeline

**Criterio:** tráfico KV entre nodos reducido ≥ 3×, **y existe un pipeline que lo mueva**.

- **Precondición bloqueante:** hoy **no hay KV cache de ejecución** (`00-*.md` §0.5.3:
  `kv_cache.rs:43` es un cuantizador sin almacén). Comprimir lo que no existe no es una mejora.
- **Criterio de honestidad:** además del ratio, reportar **calidad de generación** con KV
  cuantizada. Hoy es `NO` (`final.md:67`), y sin esa medición la fase no se puede aprobar.
- **Riesgo de falsa salida:** medir en loopback y llamarlo «entre nodos». `methodology.md:58` ya
  avisa de que el RTT de loopback **no es un enlace**.

---

## 3. Orden recomendado, y por qué no es el del encargo

El encargo ordena A → B → C → D → E → F. Se propone **P → A → B → D → C → E → F**, por tres
razones:

1. **P va antes que B** porque sin perfil propagado no hay expertos que enrutar. Es una línea de
   cableado que desbloquea todo lo demás.
2. **D va antes que C** porque D usa un esqueleto **ya validado** (`speculative.rs`, desviación
   ≤ 0,009) mientras que C es investigación aplicada que puede no converger. Poner primero lo que
   tiene probabilidad alta de entregar valor es gestión de riesgo, no preferencia.
3. **C no se puede aplazar indefinidamente** por el riesgo reputacional, pero tampoco debe bloquear
   las fases que sí son ejecutables. La opción (b) de la fase C —renombrar y corregir
   `docs/ncm.md`— se puede hacer **en una tarde** y elimina el riesgo. Se recomienda hacer (b) de
   inmediato y dejar (a) como trabajo de investigación separado y sin fecha.

---

## 4. Qué NO se hace en ninguna fase

| Tentación | Por qué no |
| --- | --- |
| Crear un tag por fase completada | Regla 2: la etiqueta debe reflejar el estado real. `v1.3.0` va 2 commits por detrás de `HEAD` |
| Publicar una garantía de latencia | Retirada en `v1.3.0` por dispersión (`host-guarantee.md:3-5`). Cualquier garantía nueva exige **distribución**, no una pasada |
| Presentar los 3 nodos no medidos como medidos | Siguen declarados (`portability.md:31-38`). No cambia en ninguna fase |
| Medir con `mock` y llamarlo verificación | La lección de `llama.cpp`. Cada trait nuevo: un test contra servicio real o marca `solo mock` |
| Tocar ficheros de un frente ajeno | Proceso externo activo (`git status`: 8 modificados) |
| Implementar hot-swap de variante | `NO_HOT_SWAP` (`supervisor.rs:285-286`). Es una fase propia que no está en este plan |

---

## 5. Diez correcciones documentales de coste cero

Ninguna es una fase: son arreglos que se pueden hacer en cualquier momento y que **eliminan
afirmaciones falsas**. Se listan porque valen más por hora invertida que cualquier fase.

| # | Qué | Dónde | Coste |
| --- | --- | --- | --- |
| 1 | Marcar ADR 0008 como «Sustituido parcialmente por 0009» | `docs/adr/README.md:46` | 1 línea |
| 2 | Marcar ADR 0002 como superado tras retirarse la garantía | `docs/adr/0002-host-guarantee.md:5-7` | 2 líneas |
| 3 | Corregir el «2,1 s» vs «2,36 s» del test de integración | `benchmarks/final.md:40` vs `backend-federation-real.md:37` | 1 número |
| 4 | Reconciliar `hardware-real.md` con `hardware-local.json` (33,37 vs 35,86 GFLOPS; 11,46 vs 12,51 GB/s) | `hardware-real.md:35,38` | Reconocer la deriva entre pasadas |
| 5 | Anotar que las campañas de `v1.3.0` usan 9 muestras por ventana, no 46–47 | `host-guarantee.md` | 1 nota |
| 6 | Corregir `vocab_size` de `docs/ncm.md:55-58` o el de `tokenizer_wrapper.py:100-102` | ambos | Decisión, luego 1 línea |
| 7 | Corregir `train()` → `train_codebooks`/`train_text` en `docs/ncm.md:62,71` | `docs/ncm.md` | 2 líneas |
| 8 | Corregir `to_json`/`from_json`/`*.vqvae` → `save`/`load`/`to_bytes`/`from_bytes` | `docs/ncm.md:75-77` | 2 líneas |
| 9 | Quitar «se reconstruye con una torre de bloques transformer» o implementarla | `docs/ncm.md:6` | 1 frase |
| 10 | Documentar que `mesh-discovery` no está enlazado al binario | `docs/architecture.md`, `mesh-discovery/src/lib.rs:1-6` | 1 nota |

Ninguna de estas diez toca código de producción, y todas eliminan una afirmación que hoy un lector
atento puede desmentir con `git grep`.

---

## 6. Criterio de salida de este documento

- [x] Siete fases (P, A–F) con objetivo, criterio de salida **medible**, dependencia y riesgo.
- [x] Para cada fase, al menos un **riesgo de falsa salida** identificado, con la observación que lo
      desmonta.
- [x] La fase A está acotada por `NO_HOT_SWAP`, con la restricción escrita.
- [x] La fase C admite dos salidas válidas, y se recomienda la barata de inmediato.
- [x] Se propone un orden distinto al del encargo, con justificación de gestión de riesgo.
- [x] Se listan explícitamente seis cosas que **no** se hacen en ninguna fase.
- [x] Diez correcciones documentales sin coste, ninguna de las cuales es una fase.
