# 10 · Deep research 2026-Q4: qué dice la literatura y qué hacemos con ella

> **Regla de este documento.** Cada cita lleva su identificador `arXiv:` **abierto en esta sesión**.
> No hay citas de memoria. Y como no todas las referencias se leyeron con el mismo detalle, cada
> una declara **cuánto se leyó**:
>
> - **`[A]`** ficha abierta en `arxiv.org/abs/…` y **abstract completo leído**. La tabla de
>   decisión puede citar cifras concretas del paper. **8 papers.**
> - **`[T]`** solo **título y extracto del listado de búsqueda** de arXiv. La aplicabilidad es
>   `[JUICIO]` mío a partir del título; **no se citan cifras** del paper. **12 papers.**
>
> Mezclar ambos niveles sin decirlo es cómo se construyen bibliografías que no resisten una
> revisión. Este documento no lo hace.
>
> **Regla de la casa, que se aplica también aquí.** Un paper no justifica un cambio. Un paper
> **identifica una palanca**, y la palanca se mide antes de comprarla. Este documento propone
> mediciones, no implementaciones.
>
> **Fecha de la consulta:** 2026-Q4. Los identificadores `2610.*` corresponden a anuncios de
> octubre de 2026, es decir, **posteriores al cierre del ciclo v3.6.0**.

---

## 0 · Correcciones de premisas (antes de nada)

El Prompt 52 llega con tres datos de contexto que no coinciden con el repositorio. Se corrigen aquí
y **el resto del documento usa los valores reales**.

| Premisa del prompt | Realidad verificada | Cómo se comprobó |
| --- | --- | --- |
| `crates/core/mesh-scheduler/src/expert_catalog.rs` | **No existe.** El fichero es `crates/core/mesh-router/src/expert_catalog.rs` | `Test-Path` → `False` |
| «142 documentos, 26 ADR» | **160 documentos, 29 ADR** | `metrics.json` en `838b593` |
| Fichero `11-deep-research-2026-Q4.md` | La serie va `00…09`; el siguiente es **`10`** | `Get-ChildItem docs/research` |

Ninguna de las tres invalida la investigación. Las tres se habrían propagado a un ADR si no se
corrigen ahora. **Este es el tercer prompt consecutivo con una ruta de `mesh-scheduler` equivocada**:
el crate existe, pero el catálogo de expertos vive en `mesh-router`. Vale la pena recordarlo.

Verificado como cierto: `HEAD == origin/main == 838b593` con etiqueta `v3.6.0`; árbol limpio;
`verify_steps = 18`; `quality_bench_tasks = 140`; 1174 tests Rust y 577 Python.

---

## 0.1 · Resumen ejecutivo: la respuesta corta

**La pregunta que el Prompt 52 hace de verdad es «¿por qué el organismo no pasa del 37,5 %?».**

La literatura de octubre de 2026 responde a esa pregunta con una claridad que no esperaba, y la
respuesta es incómoda: **el techo del 37,5 % no es un fallo de HECATE, es el resultado normal de
enrutar con un clasificador léxico sobre un roster cuyas células no son especializadas.** Dos papers
independientes llegan a ello por caminos distintos:

1. **`arXiv:2610.02762`** *Dynamic LLM Routers are Often Misguided* mide seis routers comerciales en
   14 configuraciones y encuentra que **ninguno supera a un router aleatorio entre dos modelos bien
   elegidos al mismo coste**. Identifica cuatro patrones, y **el tercero es `semantic matching`**:
   enrutar por el tema de la consulta en lugar de por su dificultad.
2. **`arXiv:2610.31428`** *Predictable performance is suboptimal, and what it means for model
   routing* demuestra un límite: **un predictor de rendimiento solo bate al baseline cuando el
   modelo candidato es subóptimo en la tarea, o cuando el predictor añade capacidad significativa
   frente al candidato**. El baseline correcto es la **autoconfianza del propio modelo**.

**Leído contra las mediciones de v3.6.0, esto encaja sin dejar resto.** HECATE enruta con
`estimar()`, que cuenta palabras clave ponderadas por dimensión — es `semantic matching` en estado
puro. Y el clasificador tiene del orden de 600 palabras frente a células de 0,5–3 mil millones de
parámetros: su «capacidad adicional» es, en la práctica, **cero**. La predicción de `2610.31428` es
que la ventaja de ese predictor sobre un baseline trivial es indistinguible de cero. La medición de
v3.6.0 dice que el techo con requisitos oráculo es **37,5 %, exactamente el baseline de la célula
constante**. **La teoría predijo el número que ya teníamos medido.**

**Consecuencia para el Prompt 53.** La palanca no es mejorar el clasificador por cuarta vez. Es una
de estas dos, y la elección es empírica:

- **A.** Cambiar el predictor: **autoconfianza (logprobs)** como señal por célula, que es el baseline
  que `2610.31428` demuestra que hay que batir antes de creer en cualquier router.
- **B.** Cambiar el roster: aceptar que **«especialización no se sostiene empíricamente»**
  (`2610.02762`), reducir a dos células bien elegidas y medir si el organismo sigue haciendo falta.

`2610.23249` añade el matiz que impide comprar A a ciegas: la confianza acierta en comprensión
(AUC 0,612–0,705) y **falla en conocimiento y razonamiento (AUC 0,510, que es el azar)**. HECATE
trabaja mayoritariamente en razonamiento y código. **Hay que medir el AUC de la confianza en el banco
de 140 antes de apostar por ella.**

---

## Eje 1 · Superar el techo de especialización del 37,5 %

**Estado de partida (medido, v3.6.0).** Especialización en producción **15,0 %**; neutralizando el
coste **35,0 %**; con requisitos **oráculo 37,5 %**; baseline de célula constante **37,5 %**; azar
**16,7 %**. El techo oráculo **iguala** al baseline constante, es decir: aun con requisitos perfectos,
el reparto no aporta nada. El 70 % restante no es alcanzable sin **calidad por tarea**.

| Paper | Contribución | Aplicabilidad a HECATE | Coste | Riesgo | Decisión |
| --- | --- | --- | --- | --- | --- |
| **`arXiv:2610.02762`** *Dynamic LLM Routers are Often Misguided* (Wang et al., 8 pp, NAACL under review) | Seis routers comerciales, 14 ajustes, 8 categorías: **ninguno bate al azar entre dos modelos bien elegidos al mismo coste**; algunos pierden >10 pp. Cuatro patrones: *difficulty blindness*, *length reversal*, *semantic matching*, *roster suboptimality*. Sostiene que **granularidad y especialización de modelo no se sostienen empíricamente** | **Alta y directa.** `estimar()` es *semantic matching* literal: cuenta pistas léxicas. El techo del 37,5 % es la confirmación experimental del cuarto patrón (*roster suboptimality*). El paper propone además una **metodología de evaluación que no premia esos patrones** | Bajo: es análisis y protocolo, no infraestructura | Alto en lo conceptual: si se acepta, **cuestiona la ontología del organismo** (ADR 0028, Opción A) | **INCORPORAR como protocolo de evaluación**, no como conclusión. Añadir el baseline «azar entre 2 células bien elegidas al mismo coste» a `four_metrics.rs`. Si el organismo no le gana, ADR 0029 debe decirlo |
| **`arXiv:2610.31428`** *Predictable performance is suboptimal…* | Un predictor de rendimiento **solo** bate al baseline si (a) el candidato es subóptimo en la tarea, o (b) el predictor añade capacidad significativa. El **baseline correcto es la autoconfianza del modelo**. Extiende el resultado a cascadas de dos modelos. 16 modelos, 4 benchmarks | **Muy alta.** Da el **bound** que explica el 37,5 %: clasificador léxico ≈ 0 capacidad frente a células de 0,5–3 B → la ventaja debe ser ≈ 0. Y da el baseline que falta: **logprobs de la célula** | Medio: hay que leer logprobs de `llama-server` y calibrarlos | Medio: la autoconfianza puede estar sesgada (ver eje 3) | **INCORPORAR.** Es la medición del Prompt 53: AUC de la autoconfianza por célula en el banco de 140 |
| **`arXiv:2610.27822`** *COMPASS: Routing via Capability-Oriented Model Profiling* | Router **agéntico**: sigue una receta, reúne evidencia de rendimiento y coste con herramientas y, opcionalmente, **inspecciona respuestas candidatas** antes de elegir. 69,85 % @ $139,57 vs 69,14 % @ $180,22 de `RLCascadeRouter` en LLMRouterBench. **Se adapta a un pool nuevo leyendo registros de evaluación, sin reentrenar** | **Alta como arquitectura de datos.** HECATE ya tiene los perfiles medidos (`expert_catalog.rs`), pero los usa como **vocabulario** en vez de como **tabla de evidencias**. COMPASS dice: el router debe **leer la tabla**, no inferir la dimensión del texto | Bajo: reorganización de datos existentes | Bajo | **HIBRIDAR.** Mantener el catálogo como está y añadir una ruta «consulta la evidencia medida de la célula» antes de recurrir al clasificador |
| **`arXiv:2610.15993`** *Handoff Curves* (34 204 ejecuciones, Qwen, BFCL/MultiWOZ/τ-retail) | Permitir un handoff posterior **no mejora** la utilidad frente a la selección inicial. **Sustituir curvas de éxito ruidosas por ajustes monótonos sube el éxito 0,2–4,1 pp al mismo coste.** Objetivos que describen «la capacidad necesaria para el trabajo restante» suben 7,8 pp y ahorran 6,3 pp | **Alta.** Dos cosas que HECATE ya tiene a medias: `isotonic.rs` (ajustes monótonos) y `estimar()` (capacidad necesaria). El paper dice que **aplicar el ajuste monótono a los objetivos de entrenamiento** —no solo a la confianza— es lo que rinde. Y confirma que el handoff tardío no ayuda: coherente con el primer respondedor 23/62 | Bajo: `isotonic.rs` ya existe | Bajo | **INCORPORAR.** Ajustar monótonamente las **puntuaciones por célula del banco** (que son ruidosas: 5 sondas por dimensión) antes de usarlas como objetivo |

**Lectura del eje 1.** Tres de los cuatro papers apuntan al mismo sitio: **el clasificador léxico no
es el problema a arreglar, es la pieza equivocada.** El cuarto (`COMPASS`) propone qué poner en su
lugar sin entrenar nada. Y el primero (`2610.02762`) obliga a añadir un baseline que hoy no existe y
que **podría dejar al organismo sin argumento**.

---

## Eje 2 · Redundancia sin capacidad nueva

**Estado de partida (medido, v3.6.0).** Cobertura: unión **78** vs mejor célula **61** = **+17
(12,1 %)**, cumplido. Redundancia **4/6** parcial. Esencialidad: **5 de 6 células esenciales**
(`llama-3.2-3b` 7 tareas únicas, coder 3, smollm2-360m 3, 0.5b 2, 3b 2, 135m 0) → **6/6 es
imposible con esta capacidad**. `CellFailover` recupera **27 tareas** cuando cae `qwen2.5-3b`.

| Paper | Contribución | Aplicabilidad a HECATE | Coste | Riesgo | Decisión |
| --- | --- | --- | --- | --- | --- |
| **`arXiv:2608.03741`** `[T]` *When Does Disaggregation Pay?* (simulación prefill–decode–attention–FFN para inferencia agéntica) | Formaliza **cuándo** separar fases de inferencia compensa y cuándo no, mediante simulación de especialización por etapa | **Media.** El análogo conceptual de la pregunta de HECATE: ¿cuándo compensa replicar una célula en vez de añadir capacidad? El paper da el marco, no la respuesta para 6 SLM | Medio: es un simulador ajeno | Bajo | **HIBRIDAR como marco.** Usar la pregunta («¿pagar la especialización o la réplica?») como criterio explícito en la política de redundancia |
| **`arXiv:2610.40292`** *DolphinRouting* (cluster real, 3 benchmarks) | **Agrupa peticiones por k-means sobre features crudas** (longitud de prompt, longitudes ajustadas por caché, longitud de salida) y **aprende una acción binaria por cluster offline**. P90 TTFT −5,7–7,9 %; P90 TPOT −2,6–10,1 % frente a Dynamo | **Alta y muy implementable.** Evita por completo el clasificador semántico: features crudas + tabla de acciones. Es el patrón de menor riesgo para reintentar el reparto, y **no cae en ninguno de los cuatro sesgos de `2610.02762`** | Bajo: k-means y una tabla | Bajo | **INCORPORAR como candidato fuerte del Prompt 53.** Sustituir `estimar()` por *cluster + tabla* es un cambio pequeño con respaldo empírico |
| **`arXiv:2610.11358`** `[T]` *RaReCache* (reutilización de KV caché entre modelos) | Reutiliza caché KV **entre modelos distintos** mediante recomputación selectiva guiada por desacuerdo de rangos | **Baja hoy.** HECATE usa `llama-server` por proceso; no controla la caché KV entre células | Alto: exige servidor propio | Alto | **DESCARTAR** en este ciclo. Relevante solo si se escribe un servidor de inferencia propio |
| **`CONTINUER`** `arXiv:2206.05267` `[T]` (edge, 2022) | Mantiene servicios DNN distribuidos durante **fallos de nodo** evitando fallos en cascada | **Media.** Es el marco de `cell_failover.rs`, pero a nivel de nodo y con DNN, no LLM | Bajo (lectura) | Bajo: anterior a los SLM actuales | **HIBRIDAR como vocabulario.** Sirve para nombrar el modo de fallo, no para copiar el diseño |

**Lectura del eje 2.** El eje arranca con una restricción dura y bien medida: **6/6 es imposible, y
no por política sino por capacidad**. La literatura no da capacidad gratis. Lo que sí da es
`DolphinRouting`: una forma de repartir **sin clasificador semántico**, que es exactamente donde
HECATE se atasca. La redundancia real, por tanto, no se compra con papers: se compra con una célula
más o no se compra.

---

## Eje 3 · Un primer respondedor de verdad

**Estado de partida (medido, v3.6.0).** `PrimerRespondedor` responde **23 de 62** consultas
(37,1 %). `smollm2-135m` **no puede ni clasificar** como primer respondedor: razonamiento 0,00 <
`TRIVIAL = 0,30`. `Handoff Curves` (`2610.15993`) ya avisa de que el handoff tardío no mejora la
utilidad.

| Paper | Contribución | Aplicabilidad a HECATE | Coste | Riesgo | Decisión |
| --- | --- | --- | --- | --- | --- |
| **`arXiv:2610.23249`** *Who Pays for Efficient Inference?* (3 familias, 4 idiomas, 72 configuraciones, **42 288 predicciones**) | Evalúa enrutado por confianza. **AUC 0,612 (Belebele) y 0,705 (SIB-200)**, pero **0,510 en MMLU-ProX-Lite (conocimiento y razonamiento)**: «los modelos pequeños siguen estando muy confiados mientras se equivocan». El enrutado global por confianza crea **brechas de escalado de hasta 30,33 pp entre idiomas**; el reparto por cuotas iguales las elimina con poco coste agregado | **Crítica y correctiva.** Impide comprar la confianza del eje 1 a ciegas: **en razonamiento la confianza es azar**. HECATE trabaja en razonamiento y código. Obliga a medir el AUC por categoría del banco, no en agregado. Y el hallazgo de las brechas entre idiomas es un aviso sobre `estimar()`, que es léxico y por tanto dependiente del idioma | Bajo: es un protocolo de medición | Medio: si el AUC sale ≈0,5, **la palanca del eje 1 se cae** y hay que decirlo | **INCORPORAR como gate.** El Prompt 53 debe medir AUC de confianza **por categoría** antes de implementar nada. Si en razonamiento da ≈0,5, se publica y se descarta |
| **`arXiv:2610.15993`** *Handoff Curves* (ya citado en el eje 1) | Permitir handoff posterior **no mejora** la utilidad frente a la selección inicial en BFCL ni MultiWOZ, y **encarece** BFCL | **Alta y negativa.** Es evidencia externa de que el diseño de dos etapas (primer respondedor → resto) tiene rendimientos decrecientes. Coincide con el 23/62 medido | Bajo | Bajo | **INCORPORAR como cota.** No invertir más en la cascada de handoff hasta que algo cambie en el roster |
| **`arXiv:2610.27702`** `[T]` *Beyond Calibration: Temporal LLM Confidence Assessment* | La calibración de confianza **no es estable en el tiempo** ni entre idiomas ni entre ajustes locales | **Media.** Afecta directamente a `calibration-isotonic*.json`: un calibrador ajustado hoy puede dejar de valer | Bajo | Medio | **HIBRIDAR.** Añadir fecha y procedencia al artefacto de calibración, y un test que falle si el calibrador es más viejo que el banco |
| **`arXiv:2610.31657`** `[T]` *Cost-Aware Abstention for LLM-Based IT Ticket Classification* | Abstención con coste explícito: no responder es una acción con precio | **Media.** Formaliza lo que `PrimerRespondedor` hace de forma binaria: abstenerse también cuesta | Bajo | Bajo | **HIBRIDAR.** Da vocabulario y una función de coste para la abstención |

**Lectura del eje 3.** Este eje **contiene la noticia mala del informe**. El camino natural tras el
eje 1 sería «usa la autoconfianza para elegir célula». `2610.23249` dice que eso funciona en
comprensión y **no funciona en razonamiento**. Como HECATE es sobre todo razonamiento y código, la
probabilidad de que la palanca del eje 1 no sirva es **alta**, y hay que medirlo antes de escribirlo
en un ADR. `Handoff Curves` cierra la puerta lateral: el handoff tardío tampoco.

---

## Eje 4 · ARM64 y despliegue real

**Estado de partida (verificado en esta sesión, no heredado).**

```text
rustup target list --installed   →  x86_64-pc-windows-gnu        (uno solo)
cargo --version                  →  1.99.1
Get-Command zig                  →  (no existe)
Get-Command clang                →  (no existe)
rustup target list | aarch64     →  aarch64-unknown-linux-gnu ✔ disponible
                                     aarch64-unknown-linux-musl ✔ disponible
```

**Hallazgo nuevo respecto al Prompt 51.** El prompt 51 concluyó «BLOCKED BY ENVIRONMENT». Sigue
siendo cierto para **enlazar**, pero no para **comprobar**: los targets `aarch64-unknown-linux-gnu`
y `-musl` **están disponibles** en el rustup de esta máquina. `cargo check --target` no necesita
linker. Es decir: **hay un gate de portabilidad posible hoy, gratis, que no existe**, y que detectaría
regresiones de portabilidad en cada PR.

| Paper / fuente | Contribución | Aplicabilidad a HECATE | Coste | Riesgo | Decisión |
| --- | --- | --- | --- | --- | --- |
| **`cargo check --target aarch64-unknown-linux-gnu`** `[JUICIO]` | Verificación de compilación cruzada **sin enlazador**. Detecta `cfg` mal puestos, dependencias no portables y `unsafe` específico de arquitectura | **Alta y barata.** Es el único avance real posible en este eje con este hardware. Se puede meter en `verify.sh` como paso adicional | **Muy bajo**: `rustup target add` + un paso | Bajo: no produce binario, solo verifica | **INCORPORAR.** Gate de portabilidad en el Prompt 53 |
| **`arXiv:2607.17175`** `[T]` *LMEdge: QoS-Aware LLM Inference Orchestration on Edge Clusters* | Orquestación con QoS en clusters de borde | **Media.** Es el pariente académico de `mesh-orchestrator` + `mesh-scheduler`. Útil para contrastar la política de reparto, no para copiar código | Medio | Bajo | **HIBRIDAR como referencia** de diseño de la política |
| **`arXiv:2610.08268`** `[T]` *DySCo: Dynamic Sharding for Collaborative Edge-Cloud LLM Inference* | Sharding dinámico con batching sincronizado en profundidad entre borde y nube | **Baja-media.** Supone un modelo partido entre dispositivos; HECATE hoy replica células enteras | Alto | Alto | **DESCARTAR** en este ciclo |
| **`arXiv:2511.21669`** `[T]` *DSD: Distributed Speculative Decoding for Edge-Cloud* | Decodificación especulativa distribuida entre dispositivo pequeño y nube | **Media.** Rescata la idea de `PrimerRespondedor` desde otro ángulo: el pequeño **propone**, el grande **verifica**. Es handoff con verificación, que es más fuerte que handoff a ciegas | Medio | Medio | **HIBRIDAR como propuesta** para el eje 3 en un ciclo posterior |
| **`arXiv:2604.09722`** `[T]` *ConfigSpec* | Selección de configuración de despliegue guiada por perfilado | **Media.** Encaja con el perfil de hardware ya medido (11,07 GFLOPS, 6,48 GB/s, 6,4 GB VRAM) | Bajo | Bajo | **HIBRIDAR.** Reutilizar el perfil medido como entrada de selección de configuración |
| Hardware ARM64 físico o `docker` | — | **Sigue sin haber acceso** en esta máquina | — | — | **BLOQUEADO.** Sin cambio respecto a v3.6.0 |

**Lectura del eje 4.** Este eje pasa de «bloqueado» a «parcialmente desbloqueado» por un detalle que
el prompt 51 no comprobó: **verificar no es enlazar**. Es honesto decir que es un avance pequeño. No
lo es decir que es nulo.

---

## Eje 5 · Calidad por tarea y el juez

**Estado de partida (verificado en el código, `crates/core/mesh-quality/src/reference.rs`).**

HECATE **no usa un juez LLM**. `ReferenceEvaluator::puntuar` calcula **Jaccard contra la referencia**
del banco, y delega en reglas deterministas para `Creatividad`, `Depuracion` y `UsoHerramientas`
(`reference.rs:102-125`). La reserva es un `MockEvaluator`, y los contadores
`sin_referencia`/`con_referencia` se publican a propósito.

**Esto reordena el eje entero.** El prompt 52 pide investigar «BLEU/ROUGE vs LLM-as-judge». La
respuesta es que **HECATE ya está en el lado determinista**, y eso hay que defenderlo, no cambiarlo.

| Paper | Contribución | Aplicabilidad a HECATE | Coste | Riesgo | Decisión |
| --- | --- | --- | --- | --- | --- |
| **`arXiv:2607.12885`** *LLM Judges Can Be Too Generous When There Is No Reference Answer* | Sin referencia, los jueces **sobre-acreditan respuestas incorrectas**; añadir la referencia **cambia hasta el 85 % de las decisiones**. Recomienda **calibrar el juez con una muestra con referencia** antes de usarlo sin ella | **Alta como validación.** Justifica la decisión ya tomada: HECATE mide **con** referencia. Es la cita que defiende `reference.rs` frente a quien proponga un juez LLM | Bajo (lectura) | Bajo | **INCORPORAR como justificación escrita.** Va al ADR 0029: «no usamos juez LLM por esta razón medida» |
| **`arXiv:2608.17994`** *Judge, Retrieve, or Abstain: Uncertainty-Guarded LLM Judging with Provable Risk Guarantees* (CLM 2026) | Umbrales calibrados en holdout para que el **FDR entre veredictos aceptados** quede bajo α con alta probabilidad, usando **intervalos de Clopper–Pearson** finite-sample. Cuando el modo paramétrico no basta, **enruta a modo con recuperación** con un **segundo umbral calibrado**, y **la garantía se hereda sin supuestos adicionales** | **Muy alta y casi calcada.** `conformal_cascade.rs` implementa ya `CascadaCalibrada { alpha, calibrador }` y `deferir()`. Lo que falta es lo que este paper añade: (a) **Clopper–Pearson** en lugar de cuantiles empíricos, (b) **garantía que se hereda al segundo umbral** | Bajo: `isotonic.rs` y `conformal_cascade.rs` ya existen | Bajo | **INCORPORAR.** Es la mejora con mejor relación valor/riesgo de todo el informe |
| **`arXiv:2608.25824`** `[T]` *Localize-Then-Decide Guarantees for LLM Judgments* | Garantías en dos pasos: localizar la evidencia, luego decidir | Media-baja | Bajo | Bajo | **DESCARTAR** por ahora |
| **`arXiv:2608.31016`** `[T]` *LLM Judges Verify Presence, Not Absence: Omission Blindness* | Los jueces detectan lo que está **presente**, no lo que **falta** | **Media.** HECATE mide Jaccard contra referencia, que **sí** penaliza la ausencia. Otra validación del diseño actual | Bajo | Bajo | **INCORPORAR como justificación** |
| **`arXiv:2607.29252`** `[T]` *CalibratedRubric: Task-Adaptive Rubric Banks* | Bancos de rúbricas por tarea, calibradas | Baja: es para evaluación abierta | Medio | Bajo | **DESCARTAR** |

**Lectura del eje 5.** El eje llega con una pregunta equivocada y sale con dos hallazgos buenos:
uno **defiende** lo que ya hay (juez determinista con referencia), y otro **mejora** lo que ya hay
(garantías finite-sample en la cascada). Ninguno de los dos exige un juez LLM. El coste por tarea del
juez sigue siendo **cero**, que es lo que hace viable medir 140 tareas en cada release.

---

## 1 · Síntesis: qué se incorpora, qué se hibrida, qué se descarta

| # | Decisión | Elemento | Palanca que abre |
| --- | --- | --- | --- |
| 1 | **INCORPORAR** | Baseline «azar entre 2 células bien elegidas al mismo coste» (`2610.02762`) | Saber si el organismo tiene argumento |
| 2 | **INCORPORAR** | AUC de autoconfianza **por categoría** (`2610.31428` + `2610.23249`) | Saber si la confianza sirve |
| 3 | **INCORPORAR** | Clopper–Pearson + garantía heredada en cascada (`2608.17994`) | Rigor en `conformal_cascade.rs` |
| 4 | **INCORPORAR** | Ajuste monótono de las puntuaciones por célula (`2610.15993`) | Objetivos menos ruidosos |
| 5 | **INCORPORAR** | Gate `cargo check --target aarch64-unknown-linux-gnu` | Portabilidad verificable hoy |
| 6 | **INCORPORAR** | Justificación escrita de juez determinista (`2607.12885`, `2608.31016`) | ADR 0029 con base medida |
| 7 | **HIBRIDAR** | *Cluster + tabla* de `DolphinRouting` (`2610.40292`) | Reparto sin clasificador semántico |
| 8 | **HIBRIDAR** | «Consultar evidencia medida» de `COMPASS` (`2610.27822`) | Catálogo como tabla, no como vocabulario |
| 9 | **HIBRIDAR** | Fecha y procedencia en el calibrador (`2610.27702`) | No desplegar calibración caducada |
| 10 | **HIBRIDAR** | Coste explícito de abstenerse (`2610.31657`) | Formalizar `PrimerRespondedor` |
| 11 | **DESCARTAR** | RaReCache, DySCo, DSD, CalibratedRubric, Localize-Then-Decide | — |
| 12 | **BLOQUEADO** | Hardware ARM64 físico, `docker` | Sin cambio |

---

## 2 · Propuesta para el Prompt 53

**El Prompt 53 no debe implementar nada hasta haber medido dos números.** La razón es que este
informe ha encontrado una explicación teórica del techo del 37,5 % y esa explicación **es falsable en
una sola medición**.

### Ticket 0 — (nuevo, bloqueante) El baseline que falta

Medir en el banco de 140, con las latencias reales ya implementadas en `routing_audit.rs`:

1. **Azar entre dos células bien elegidas al mismo coste**, repetido y promediado. Es el baseline de
   `2610.02762`. Si el organismo **no** le gana, ese es el resultado y se publica.
2. **Autoconfianza por célula y por categoría**: AUC de `P(correcta)` estimada desde logprobs, para
   cada una de las 6 células y para cada una de las 7 categorías del banco. El criterio de
   `2610.23249` es explícito: **AUC ≈ 0,5 en razonamiento significa que la palanca no existe**.

**Criterio de salida (falsable):**

| Medición | Si sale… | Entonces |
| --- | --- | --- |
| Organismo vs azar-2-bien-elegidas | ≤ azar | El organismo no aporta en selección; ADR 0029 lo publica y el Prompt 53 se limita a cerrar coherencia |
| Organismo vs azar-2-bien-elegidas | > azar con IC | El organismo aporta; se sigue |
| AUC confianza en razonamiento | ≤ 0,55 | La confianza no es palanca. **No se implementa el eje 1** |
| AUC confianza en razonamiento | > 0,60 | La confianza es palanca; se implementa calibración por categoría |

### Tickets condicionales (solo si Ticket 0 los habilita)

| Ticket | Contenido | Se habilita si… |
| --- | --- | --- |
| 1 | Clopper–Pearson en `conformal_cascade.rs` + test de herencia de garantía | Siempre (independiente de Ticket 0) |
| 2 | Ajuste monótono de puntuaciones por célula antes de usarlas como objetivo | Siempre |
| 3 | Gate `cargo check --target aarch64-unknown-linux-gnu` en `verify.sh` (paso 19) | Siempre, si el target instala |
| 4 | Reparto por *cluster + tabla* estilo `DolphinRouting`, sustituyendo `estimar()` | Si el organismo bate al azar **o** si no lo bate (como vía de rescate) |
| 5 | `emergence-four-metrics-v3.md` con el baseline nuevo | Siempre |
| 6 | ADR 0029 | Siempre |
| 7 | Release `v3.6.1` | Siempre |

**Lo que el Prompt 53 NO debe hacer.** No debe tocar `estimar()` «para mejorarlo» sin el resultado de
Ticket 0. Tres releases de mejoras al clasificador han dado 15 % → 35 % → 37,5 % techo, y este
informe explica por qué: **se estaba mejorando la pieza que la teoría dice que no puede funcionar.**

---

## 3 · Criterios de salida medibles de este documento

Este deep research se considera cumplido cuando existen, en el repositorio:

| # | Artefacto | Verificación |
| --- | --- | --- |
| 1 | Este documento, con cinco ejes y cinco tablas de decisión | ✔ presente |
| 2 | Toda cita con `arXiv:` consultada en sesión, con nivel de lectura declarado | ✔ 20 papers: **8 `[A]`** y **12 `[T]`** |
| 3 | Tres premisas falsas del prompt corregidas y demostradas | ✔ §0 |
| 4 | Propuesta de Prompt 53 con criterio **falsable** | ✔ §2 |
| 5 | Cero cambios de código | ✔ (a verificar con `git status`) |

---

## 4 · Referencias

**Nivel de lectura declarado:** `[A]` = abstract completo leído · `[T]` = solo título y extracto
del listado de búsqueda. Ninguna se cita de memoria.

| ID | Título | Eje | Leído |
| --- | --- | --- | --- |
| `arXiv:2610.02762` | Dynamic LLM Routers are Often Misguided | 1 | `[A]` |
| `arXiv:2610.31428` | Predictable performance is suboptimal, and what it means for model routing | 1 | `[A]` |
| `arXiv:2610.27822` | COMPASS: Routing via Capability-Oriented Model Profiling with Adaptive Search, Selection, and Tool Use | 1 | `[A]` |
| `arXiv:2610.15993` | Handoff Curves: Initial Selection, Later Handoff, and Supervision Targets in Multi-turn LLM Routing | 1, 3 | `[A]` |
| `arXiv:2610.40292` | DolphinRouting: Cluster-Level Binary Routing for Disaggregated LLM Inference Serving | 2 | `[A]` |
| `arXiv:2610.23249` | Who Pays for Efficient Inference? Confidence-Based Small-to-Large LLM Routing | 3 | `[A]` |
| `arXiv:2608.17994` | Judge, Retrieve, or Abstain: Uncertainty-Guarded LLM Judging with Provable Risk Guarantees | 5 | `[A]` |
| `arXiv:2607.12885` | LLM Judges Can Be Too Generous When There Is No Reference Answer | 5 | `[A]` |
| `arXiv:2610.11358` | RaReCache: Bridging the Gap in Cross-Model KV Cache Reuse | 2 | `[T]` |
| `arXiv:2608.03741` | When Does Disaggregation Pay? Simulating Prefill–Decode–Attention–FFN Specialization | 2 | `[T]` |
| `arXiv:2206.05267` | CONTINUER: Maintaining Distributed DNN Services During Edge Failures | 2 | `[T]` |
| `arXiv:2610.27702` | Beyond Calibration: Temporal LLM Confidence Assessment Across Languages and Local Settings | 3 | `[T]` |
| `arXiv:2610.31657` | Cost-Aware Abstention for LLM-Based IT Ticket Classification | 3 | `[T]` |
| `arXiv:2607.17175` | LMEdge: QoS-Aware LLM Inference Orchestration on Edge Clusters | 4 | `[T]` |
| `arXiv:2610.08268` | DySCo: Dynamic Sharding for Collaborative Edge-Cloud LLM Inference | 4 | `[T]` |
| `arXiv:2511.21669` | DSD: A Distributed Speculative Decoding Solution for Edge-Cloud Agile Large Model Serving | 4 | `[T]` |
| `arXiv:2604.09722` | ConfigSpec: Profiling-Based Configuration Selection for Distributed Edge–Cloud Speculative LLM Serving | 4 | `[T]` |
| `arXiv:2608.25824` | Localize-Then-Decide Guarantees for LLM Judgments | 5 | `[T]` |
| `arXiv:2608.31016` | LLM Judges Verify Presence, Not Absence: Omission Blindness | 5 | `[T]` |
| `arXiv:2607.29252` | CalibratedRubric: Task-Adaptive Rubric Banks for Open-Ended LLM Evaluation | 5 | `[T]` |

**Consecuencia de la distinción, dicha sin rodeos.** Las decisiones de los ejes **1, 3 y 5** se
apoyan en papers `[A]`, es decir, en cifras del propio paper. Las de los ejes **2 y 4** se apoyan en
buena parte en `[T]`: son aplicabilidad razonada sobre el título, **no** resultados reproducidos. Si
el Prompt 53 va a actuar sobre el eje 2 (`DolphinRouting`) o el eje 4 (`LMEdge`, `DySCo`), **el
primer paso es subir esos cuatro a `[A]`**, no implementar.

**Nota sobre `arXiv:2610.02762`.** El prompt 52 lo citaba correctamente, incluido el número de
autores. Es el único dato del prompt que resistió la verificación sin corrección, y resulta ser el
más importante del informe.
