# 05 · Análisis del gap: respuestas a las cinco preguntas

> **Regla de este documento:** si una respuesta es «no» o «no está implementado», se dice **qué
> haría falta** para que sí se pueda, con la técnica o el paper que lo permitiría. **Un «no» sin
> camino es un callejón; un «no todavía, y esta es la vía» es un plan.**
>
> Las citas de papers van marcadas `[BRIEFING]` (sin verificar bibliográficamente en esta sesión).
> Lo del repositorio va con ruta y línea.

---

## Tabla de respuestas

| Pregunta | Respuesta | Evidencia | Qué falta |
| --- | --- | --- | --- |
| **1. ¿Se pueden mezclar expertos de distintos NCM?** | **Hoy la pregunta no tiene objeto**: no existe ningún modelo NCM. Cuando exista, aplica el régimen de misma arquitectura, que es el barato | `01-*.md` §2: no hay niveles, ni cabeza de códigos, ni generación. `compose.py:60-90` combina **salidas**; `merge.py:135-141` exige mismo `base_model` y mismas formas | Implementar NCM primero (C1–C6), y luego Symphony-MoE sobre las variantes resultantes |
| **2. ¿NCM va por difusión o por tokenización?** | **Ni una ni otra: es una tercera vía.** Genera **un nivel a la vez**, todos los códigos de ese nivel en paralelo. **No es difusión** (no hay ruido ni refinamiento global) y **no es BPE** (no hay decodificación token a token) | `[BRIEFING]` para la definición. `[REPO]`: el código actual **no hace ninguna de las tres** — el transformer es un fragmento denso sin cabeza (`layer_fragment.py:239-266`) | Decidir si se implementa la tercera vía o se renombra el módulo actual (§8, decisión 2) |
| **3. ¿Se pueden usar expertos de IAs open source o hay que crear propias?** | **Se pueden usar las open source. No hace falta entrenar desde cero.** Lo que hace falta es un **router** que sepa qué experto atiende qué consulta | `[BRIEFING]` (BTS/Nexus, Skill-MoE). `[REPO]`: `GrowthAction::AddExpert` ya existe (`growth.rs:56-64`) pero el router solo enruta por igualdad de `model_id` (`swarm_route.rs:175`) | Router por skill a nivel de instancia (fase B). Y cerrar el bug de `server.py:200-210`, que descarta el perfil de hardware |
| **4. ¿Cómo se configura el modo local vs el modo clúster?** | **Hoy no se configura: se elige al arrancar con un subcomando.** No hay tipo de modo, ni transición, ni descubrimiento enlazado | `main.rs:86-118`; `00-*.md` §0.5; `mesh-discovery` no está en `hecate-node/Cargo.toml:18-31` | `ModeController` + `NodeMode` (fase A). Ver `06-architecture-proposal.md` §3.1 |
| **5. ¿Qué falta para que el proyecto esté consolidado?** | **Cinco huecos concretos**, todos identificados con línea. Ninguno es investigación abierta: son integraciones | `00-*.md` §0.7 | Las seis fases de `07-implementation-plan.md` |

---

## 1. «¿Se pueden mezclar expertos de distintos NCM?»

### Respuesta corta

**La pregunta está un paso por delante de la realidad del proyecto.** No hay ningún modelo NCM
funcionando, así que no hay expertos NCM que mezclar. Cuando los haya, la respuesta técnica es
**sí, si comparten arquitectura**, y ese es precisamente el caso barato.

### Evidencia

- `[REPO]` El tokenizador implementa cuantización residual real pero **no** libros anidados ni
  niveles (`01-*.md` §2.2): todas las etapas comparten `frame_dim` y `codebook_size`
  (`tokenizer_wrapper.py:272-276`).
- `[REPO]` El transformer **no genera** (`layer_fragment.py:238-266`): es una función
  `activaciones → activaciones`.
- `[REPO]` Lo que sí existe para combinar modelos es **composición de salidas**
  (`growth/compose.py:60-90`) y **media de adaptadores del mismo base** (`merge.py:135-141`).
- `[REPO]` Mezclar bases distintas está **prohibido por comprobación**: `federated.py:100-107`.

### Qué falta

1. **Tener NCM** (fases C1–C6 del documento 01). Sin eso, «mezclar expertos NCM» es mezclar nada.
2. **Cuando haya varios NCM, Symphony-MoE** `[BRIEFING]`: backbone compartido por fusión
   *layer-aware* + alineación funcional por activaciones. Ojo: aquí el riesgo es real, porque
   **este proyecto construye sus propios checkpoints** y por tanto los órdenes de neuronas pueden
   divergir sin que nadie lo note.
3. **Un criterio de aceptación de la mezcla**, con la misma disciplina que ya existe para LoRA:
   `merge_with_report` (`merge.py:226`) con `MAX_DEGRADATION = 0.05`. La mezcla de expertos debe
   pasar el mismo examen, no uno más laxo.

---

## 2. «¿NCM va por difusión o por tokenización?»

### Respuesta corta

**Es una tercera vía: un tokenizador VQ-VAE residual multiescala + un transformer que genera un
nivel a la vez, prediciendo todos los códigos de ese nivel en paralelo.** `[BRIEFING]`

Y el corolario incómodo: **el código de HECATE no implementa esa tercera vía.** Implementa un
cuantizador residual (que sí es real) y un fragmento de transformer denso (que también es real) que
**no están conectados entre sí** y a los que les falta justo lo que define a NCM.

### Tres diferencias que se pueden defender sin creer a nadie

| | Difusión | Tokenización BPE | NCM `[BRIEFING]` |
| --- | --- | --- | --- |
| Unidad | token o tramo | token | **código de un nivel** |
| Pasos | $T$ iteraciones sobre toda la secuencia | $L$ (uno por token) | $S$ (uno por nivel) |
| Corrección | refinamiento global | ninguna | ninguna: el nivel siguiente añade detalle |
| Vocabulario | uno plano | uno plano | **varios codebooks anidados** |

### Evidencia del estado real `[REPO]`

| Lo que se necesita para ser NCM | Estado |
| --- | --- |
| Libros de distinta granularidad por nivel | **No.** Etapas homogéneas (`tokenizer_wrapper.py:259-276`) |
| Nested dropout | **No.** 0 ocurrencias de `nested`; único `dropout_p=0.0` (`layer_fragment.py:172`) |
| Predicción de todos los códigos de un nivel | **No.** No hay cabeza de salida |
| Puente códigos → activaciones | **No.** 16 componentes de trama vs `d_model=24`; nada los convierte |
| Lógica de difusión (ruido, schedule) | **No.** Cero |
| Vocabulario coherente | **No.** `vocab_size` = producto = 96 (`:100-102`) vs `docs/ncm.md:55-58` = 32 768 |

### Qué falta

C1–C6 de `01-ncm-vs-diffusion-vs-tokenization.md` §2.4: codebooks multigranular, nested dropout,
encoder/decoder **o renombrar**, cabeza de códigos por nivel, puente de dimensiones, bucle de
generación. **Es investigación aplicada, no integración.** Y por tanto hay un camino alternativo
legítimo: **renombrar** `ncm_tokenizer` y `ncm_transformer` a lo que son, y dejar NCM como objetivo
declarado.

---

## 3. «¿Se pueden usar expertos de IAs open source o hay que crear propias?»

### Respuesta corta

**No hace falta entrenar modelos desde cero.** `[BRIEFING]` El ecosistema open source es el
insumo. Lo que sí hace falta es **el router**: sin él, añadir un experto no mejora nada, y hay una
medición propia que lo demuestra.

### La medición que hay que citar

`docs/benchmarks/growth.md:48-52`: la composición da **1,054** frente al **mejor especialista,
1,110** (especialistas en 1,182 / 1,270 / 0,977).

**Componer sin router es peor que elegir bien.** Ese número, ya publicado con honestidad en el
repo, es el argumento interno más fuerte a favor de la fase B. No hace falta citar a nadie para
justificarlo: está medido aquí.

### Qué existe hoy `[REPO]`

| Pieza | Estado |
| --- | --- |
| Añadir un experto al enjambre | **Existe**: `GrowthAction::AddExpert` (`growth.rs:56-64`), disparado por `has_local_intelligence()` (`profile.rs:242`) |
| Combinar salidas | **Existe**: `compose.py:125` con pesos por $1/\text{error}$ |
| Enrutar por consulta | **No existe.** Solo igualdad de `model_id` (`swarm_route.rs:175`), coste mínimo, hash de sesión y tablas de umbral |
| ¿Se puede disparar `AddExpert` desde un nodo real? | **No en la práctica**: `server.py:200-210` construye `PlaneSettings` **sin** `hardware=` ni `expert_id`, así que `service.py:251-262` anuncia `has_telomerase=False` y `local_models=[]` |

### Qué falta

1. **Cerrar el bug de propagación de perfil.** Es una línea de cableado en `server.py:200-210`, y
   sin ella toda la funcionalidad de «Composition of Experts» está muerta para nodos reales. Es el
   arreglo con mejor relación impacto/coste de todo el documento.
2. **Router por skill a nivel de instancia** (fase B). Skill-MoE `[BRIEFING]`: gradient-free, lo
   que permite añadir expertos sin reentrenar, que es exactamente lo que `AddExpert` necesita.
3. **Agrupación por experto** en la planificación, para no recargar modelos entre peticiones.
   Es trabajo de `mesh-scheduler`, no del plano de datos.

---

## 4. «¿Cómo se configura el modo local vs el modo clúster?»

### Respuesta corta

**Hoy no se configura. Se elige al arrancar y no se puede cambiar sin reiniciar.** No hay tipo de
modo, no hay transición, y el descubrimiento por red no está enlazado al binario.

### Evidencia `[REPO]`

| Hecho | Línea |
| --- | --- |
| El modo es un `match` sobre `args.first()` | `hecate-node/src/main.rs:86-118` |
| Subcomando desconocido = error duro, sin rama por defecto | `main.rs:117` |
| `serve` es un reenviador estático sin noción de clúster | `main.rs:299-372` |
| `orchestrate` levanta workers como tareas Tokio **en el mismo proceso** | `mesh-orchestrator/src/lib.rs:353-421` |
| Única reconfiguración en caliente: reescribir tablas de salto dentro de un clúster | `lib.rs:460-505` |
| `ClusterState` describe el orquestador, no el rol del nodo | `lib.rs:77-88` |
| `mesh-discovery` **no está** en las dependencias del binario | `hecate-node/Cargo.toml:18-31` |
| No hay quórum, ni elección de líder | 0 coincidencias de `quorum\|raft\|vote` |

### Qué falta

`NodeMode` + `ModeController` (fase A, `06-architecture-proposal.md` §3.1), con tres estados y
cuatro transiciones, y con el descubrimiento enlazado al binario **o** la declaración explícita de
que la topología es estática y viene de un JSON. Ambas salidas son válidas; lo que no es válido es
tener mDNS escrito y no usarlo.

**Y una restricción que hay que respetar:** `NO_HOT_SWAP` (`supervisor.rs:285-286`) significa que
la fase A **no puede** prometer cambio de variante al degradar. Puede prometer seguir sirviendo con
la variante ya cargada. Ver `03-dual-mode-local-cluster.md` §4.3.

---

## 5. «¿Qué falta para que el proyecto esté consolidado?»

### Respuesta corta

**Cinco huecos, todos de integración, ninguno de investigación abierta.** Lo que falta no es más
ciencia: es conectar piezas que ya existen y declarar con precisión lo que no existe.

| # | Hueco | Dónde | Por qué es de integración y no de investigación | Fase |
| --- | --- | --- | --- | --- |
| 1 | **No hay tipo de modo ni punto único de decisión** | `main.rs:86-118` | Los ingredientes existen: `ClusterState`, `failover`, `HostResourceGuard`. Falta el trait que los unifique | A |
| 2 | **No hay router por consulta** | `swarm_route.rs:175` | El coste, el hash de sesión y el plan de enjambre ya existen. Falta la señal de skill | B |
| 3 | **`InferenceBackend` no está cableado al servicio** | `worker.rs:24-31` vs `main.rs:1640-1651` | El trait y 5 implementadores existen; solo lo usa `bench-engine` | B |
| 4 | **`mesh-discovery` no está enlazado al binario** | `hecate-node/Cargo.toml:18-31` | El módulo compila y tiene tests de registro. Falta una dependencia y un bucle | A |
| 5 | **El perfil de hardware no se propaga desde Python** | `server.py:200-210` | Es un argumento que no se pasa. Una línea | B (prerrequisito) |

Y tres huecos **documentales**, igual de importantes porque afectan a lo que el proyecto afirma:

| # | Hueco | Dónde | Qué lo cierra |
| --- | --- | --- | --- |
| D1 | `docs/ncm.md` describe una arquitectura que el código no implementa | `ncm.md:5-12, :62, :75-77` | Fase C (implementar o renombrar) |
| D2 | `docs/adr/README.md:46` no marca 0008 como sustituido por 0009 | `README.md:46` vs `0009:6` | Corrección de una línea |
| D3 | ADR 0002 nunca se marca como superado tras retirarse la garantía | `0002:5-7` vs `host-guarantee.md:3-5` | Corrección de una línea |

### Lo que **no** falta

- **No falta hardware.** Un equipo basta para las fases A, B y D. La fase de dos máquinas sigue
  bloqueada (`docs/portability.md:31-38`), pero no bloquea la consolidación.
- **No falta CI.** `scripts/verify.sh` (21 pasos) y `just audit` son la garantía declarada y
  funcionan sin nube (`llms.txt:38`, `:78-80`).
- **No falta motivación para reescribir.** El código es correcto y está probado; el problema es de
  **cableado y de nomenclatura**, no de calidad.

---

## 6. Resumen ejecutivo del gap

```
Lo que HECATE ES hoy:      un sistema distribuido por capas con planificador real,
                           motor real verificado (llama.cpp), cuantización real,
                           LoRA real, y documentación honesta sobre lo que no mide.

Lo que HECATE DICE SER:    lo mismo + "NCM" + "modo dual" + "MoE".

El gap:                    3 de las 5 piezas del nombre están implementadas a medias
                           (NCM: no; modo dual: no; MoE: colocación sí, routing no)
                           y ninguna de las tres es investigación básica:
                           las tres son cableado + decisión.
```
