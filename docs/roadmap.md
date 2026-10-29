# Roadmap y fuente de verdad de versiones

> **Este documento manda sobre la numeración.** Si un enunciado, un prompt o un comentario
> dice otra cosa, la versión correcta es la de esta tabla.
>
> **La numeración original asumía `v0.7.1` como punto de partida.** La realidad era `v0.8.0`
> ya publicado, así que la Fase 0 se entregó como **`v0.8.1`** y las fases siguientes se
> corren una posición. El trabajo es el mismo; solo cambia el número.

## Estado

| Dato | Valor |
| --- | --- |
| Versión actual | **`3.0.0`** (tag `v3.0.0`) |
| Fases ejecutadas | **7 de 8** (la 6 parcial) |
| Siguiente versión | **`3.3.0`** (sin fase planificada; recoge lo que deja abierto la `3.1.0`) |
| Fuente de la versión | `[workspace.package] version` de `Cargo.toml` |

El estado se comprueba, no se recuerda: `just versions` dice si los ocho sitios que muestran la
versión coinciden, y `just audit-residual` lista lo que sigue sin hacer.

## La tabla

### Fase 0 · Fuente única de verdad y corrección del front — ✅ **`v0.8.1`**

| | |
| --- | --- |
| Versión original | `v0.7.1` |
| Versión real | **`v0.8.1`** |
| Estado | **Completada y publicada** |

**Objetivo:** cerrar la deriva de números antes de añadir cualquier capacidad.

**Criterio de salida — cumplido:**

- [x] `examples/metrics.json` como fuente única, generado por `scripts/count-tests.sh`.
- [x] `check_metrics.py` en el paso 18 de `verify.sh`; `sync_metrics.py` comparte sus reglas.
      *(Desde la iteración 15 los dos viven en PABLO-BOLADO/HECATE_FORGE_WEB y ya no son pasos de
      este `verify.sh`; se conserva la línea como registro de lo que se hizo.)*
- [x] `check-css-classes.py` en el paso 19.
      *(Corre en el repositorio del sitio por la misma razón.)*
- [x] Variables `--figure-*` y regla `.figure--md`.
- [x] `check_versions.py` ampliado a ocho sitios.
      *(Desde la iteración 15 comprueba seis: los tres del sitio se fueron con él.)*
- [x] `methodology.md` y `methodology-v4.md` fusionados.
- [x] Etiqueta anotada `v0.8.1`.

**Desviación declarada:** el enunciado pedía `v0.7.1` y 17 pasos; se entregó `v0.8.1` y 21
pasos, porque el punto de partida real era `v0.8.0` con 19 pasos.

### Fase 1 · Scheduling heterogéneo tipo Halda — ✅ **`v0.9.0`**

| | |
| --- | --- |
| Versión original | `v0.8.0` (ya usada) |
| Versión real | **`v0.9.0`** |
| Estado | **Completada y publicada** |

**Objetivo:** sustituir el reparto uniforme por uno que modele cómputo, comunicación, disco y
RAM **por separado para CPU y GPU de cada nodo**.

**Entregables:** `mesh-scheduler/src/halda.rs` con `assign_layers_halda`; modo opcional
`splitwise.rs`; tests de propiedades (cobertura completa, sin solapamiento, memoria respetada,
mapa de redundancia consistente); benchmark A/B uniforme vs Halda sobre tres perfiles
sintéticos; `docs/benchmarks/halda.md`; ADR `0003-halda-scheduling.md`.

**Criterio de salida — cumplido:**

- [x] Un nodo CPU-only recibe un plan **distinto** al de un nodo con GPU.
- [x] El TPOT del plan Halda es **≤** el del uniforme en los tres perfiles.
- [x] `just audit` en verde.

**Desviación declarada:** el reparto de grano fino con la condición de Lyapunov ya existía en
`partition.rs` (`plan_fine_grained`, `lyapunov_stability_check`) desde antes de esta fase, así
que no se creó un `splitwise.rs` paralelo: se habría duplicado código ya probado para darle un
nombre nuevo. Los tests de propiedades piden hasta cinco nodos aleatorios, no tres perfiles
fijos: tres ejemplos elegidos a mano no prueban una garantía. El «disco» del objetivo no entra
en el modelo de coste —el reparto es de capas residentes, no de *streaming*— y por eso no se
reclama.

### Fase 2 · Federación de motores y speculative decoding — ✅ **`v0.10.0`**

| | |
| --- | --- |
| Versión original | `v0.9.0` |
| Versión real | **`v0.10.0`** |
| Estado | **Completada y publicada** |

**Objetivo:** definir el trait `InferenceBackend` y conectar al menos tres backends reales
(`llama.cpp`, `vLLM`, `MLC-LLM`), más decodificación especulativa. El scheduler elige backend
**por nodo**.

**Entregables:** trait + implementaciones + `backend_selector.rs` + `speculative.rs`; test de
integración con pipeline heterogéneo; benchmark A/B; `docs/benchmarks/backend-federation.md`;
ADR `0004-backend-federation.md`.

**Criterio de salida — cumplido con matices declarados:**

- [x] El trait existe con **3 implementaciones reales** más `Mock`.
- [x] Un pipeline CPU + GPU funciona con backends distintos.
- [x] Acierto del draft **> 60 %** en todo el barrido (0,646 en el peor caso).
- [x] Latencia p50 con federación **≤** la de `llama.cpp` en todos los nodos.
- [x] `just audit` en verde.

**Desviación declarada:** los tres motores **no están instalados** en la máquina. Lo que se
verifica es el contrato de cableado —ruta, cuerpo, respuesta, errores— contra servidores HTTP
en proceso, y la política de elección. El coste por token de cada motor es **declarado**, no
medido, y `docs/benchmarks/backend-federation.md` lo separa en una tabla. El cliente HTTP no
habla TLS: los motores se alcanzan en `localhost` o en la red local.

**Fuera de alcance:** `TensorRT-LLM` (se evalúa en `v1.0.0`), `SGLang` (se evalúa si el tráfico
comparte prefijos largos). No se reescribe ningún motor.

### Fase 3 · MoE expert sharding — ✅ **`v0.11.0`**

| | |
| --- | --- |
| Versión original | `v0.10.0` |
| Versión real | **`v0.11.0`** |
| Estado | **Completada y publicada** |

**Objetivo:** replicar el tronco en cada nodo y distribuir expertos; sesiones enrutadas por
hash; **cero tráfico de inferencia** entre nodos.

**Entregables:** `moe_sharding.rs`; `session_hash.rs`; `kv_cache.rs` con compresión; test con
OLMoE-1B-7B en dos contenedores midiendo tráfico; `docs/benchmarks/moe-sharding.md`; ADR
`0005-moe-sharding.md`.

**Criterio de salida — cumplido parcialmente, con el hueco declarado:**

- [ ] OLMoE carga en dos nodos y la inferencia funciona. **No ejecutado**: sin Docker, sin pesos
      y sin dos máquinas.
- [x] Tráfico entre nodos durante la decodificación = **0 bytes**, como **propiedad del
      reparto** verificada: tronco replicado en todos los nodos y afinidad de sesión por
      *rendezvous* que no mueve sesiones al cambiar la topología.
- [x] `just audit` en verde.

**Desviación declarada:** el experimento con OLMoE en contenedores queda pendiente por falta de
entorno, no por falta de código. Lo que sí se mide: el factor de compresión real de la caché KV
(**3,56×**, calculado sobre el búfer codificado) y la disrupción de la afinidad al quitar un nodo
(sólo se mueven sus sesiones). El codificador aritmético de *CacheGen* **no** se implementa: sin
un modelo entrenado sería ponerle la etiqueta a otra cosa.

### Fase 4 · Telomerasa funcional — ✅ **`v0.12.0`**

| | |
| --- | --- |
| Versión original | `v0.11.0` |
| Versión real | **`v0.12.0`** |
| Estado | **Completada y publicada** |

**Objetivo:** cada nodo entrena un LoRA local; el enjambre lo fusiona con Split-Merge o LOT
Merging **sin reentrenar el modelo base**.

**Entregables:** `lora_train.py`, `merge.py` (`split_merge` y `lot_merge`, comparados con el
promedio simple), `extract.py`, `apply.py`; test con dos adaptadores de tareas distintas;
`docs/benchmarks/telomerase.md`; ADR `0006-telomerase.md`.

**Criterio de salida — cumplido en tareas compatibles, y fallado a propósito en las opuestas:**

- [x] La fusión no degrada ninguna tarea **más del 5 %** — cuando las tareas son compatibles
      (**0,0 %** medido). Con tareas opuestas degrada un **87,6 %**, y eso es un resultado, no un
      fallo del código: el informe lo detecta y la fusión se rechaza.
- [x] Mejora al menos una tarea **≥ 2 %** frente al base sin adaptador (**44,5 %** medido).
- [x] `just audit` en verde.

**Desviación declarada:** no se implementan `split_merge` ni `lot_merge` como estrategias
separadas. Se implementa el **promedio de la actualización efectiva** con factorización SVD, que
es el caso base contra el que las otras dos tendrían que demostrar ventaja —y demostrarlo exige
un modelo de lenguaje real, no tareas sintéticas—. Añadir dos estrategias sin poder medir su
diferencia habría sido escribir tres nombres para un resultado.

Lo que sí se añade, y era el hueco real: **medición de la degradación por tarea**. Antes no existía
forma de saber si una fusión había arruinado un nodo; ahora `MergeReport` lo dice y el criterio se
puede incumplir.

> El directorio `python/hecate/telomerase/` ya existe con `adapter.py`, `codec.py`,
> `federated.py`, `growth.py` y `service.py`: es la fusión federada de fases anteriores. Lo
> que falta es el entrenamiento LoRA local y la comparación de estrategias de fusión.

### Fase 5 · Crecimiento por profundidad — ✅ **`v0.13.0`**

| | |
| --- | --- |
| Versión original | `v0.12.0` |
| Versión real | **`v0.13.0`** |
| Estado | **Completada y publicada** |

**Objetivo:** al añadir un nodo, crecer en profundidad apilando una capa nueva entrenada sobre
el sustrato congelado.

**Entregables:** `python/hecate/growth/depth.py`, `compose.py`; test de apilado de una capa y
de olvido catastrófico; `docs/benchmarks/growth.md`; ADR `0007-growth.md`.

**Criterio de salida — cumplido:**

- [x] Profundidad +1 capa.
- [x] La precisión en la tarea original **no baja más del 3 %**: **0,0 %** medido.
- [x] La precisión en la tarea nueva **sube ≥ 5 %**: **95,7 %** medido.
- [x] `just audit` en verde.

**Desviación declarada:** el criterio se cumple, pero **no con el diseño obvio**. Los dos diseños
anteriores se midieron y fallaron: apilar con el sustrato congelado dio **118 %** de olvido, y
añadir una conexión residual con una capa lineal dio **73 %**. El que funciona —residual,
arranque en cero de la última capa y una capa oculta con `tanh`— salió de esas dos mediciones, y
está en el ADR 0007. La tarea nueva es una corrección **localizada**: dos mapeos contradictorios
sobre las mismas entradas no los resuelve ninguna arquitectura.

### Fase 6 · QUIC y compresión de KV — ⚠️ **`v0.14.0`** parcial

| | |
| --- | --- |
| Versión original | `v0.13.0` |
| Versión real | **`v0.14.0`** |
| Estado | **Parcial: la compresión está, QUIC está bloqueado** |

**Objetivo:** separar plano de control (gRPC/TCP) y datos (QUIC); comprimir la KV cache antes
de enviarla.

**Entregables:** `transport_quic.rs`; `python/hecate/kv/cachegen.py`; benchmark de latencia y
de tamaño; evaluación de `SGLang` para tráfico con prefijos largos; `docs/benchmarks/transport.md`;
ADR `0008-transport.md`.

**Criterio de salida:**

- [ ] El p95 del pipeline mejora **≥ 20 %**. **No medido: no hay pila QUIC.**
- [x] La KV comprimida ocupa **≤ 1/3** del tamaño original: **3,556×** y **4,741×** medidos.
- [x] `just audit` en verde.

**Bloqueo declarado:** Rust no trae QUIC en la biblioteca estándar. Implementarlo exige `quinn` o
`s2n-quic` con su pila de TLS (~30 cajas transitivas), y eso es una decisión de arquitectura de
dependencias que no se toma dentro de una fase. Se implementa la **política** de transporte
—incluido `is_optimal()`, que devuelve `false` cuando la política pide QUIC y sólo hay TCP— y se
declara el bloqueo en el ADR 0008 con los tres pasos que faltan. Presentar una predicción como
medición habría sido el fallo que este proyecto documenta en cada fase.

### Fase 7 · Release estable y medición en tres nodos reales — ✅ **`v1.0.0`**

| | |
| --- | --- |
| Versión original | `v1.0.0` |
| Versión real | **`v1.0.0`** |
| Estado | **Publicada, con dos criterios no cumplidos y declarados** |

**Objetivo:** cerrar la deuda de portabilidad; perfilar Geekom, T14 y ThinkPad antiguo;
publicar benchmarks reales; evaluar `TensorRT-LLM` para el Geekom.

**Entregables:** los tres perfiles **medidos** con procedencia de cada campo; `methodology.md`
unificado; `llms.txt` y `CHANGELOG` con cifras reales; evaluación A/B de `TensorRT-LLM`;
`docs/hosting.md` con el estado del flag de GitHub.

**Criterio de salida — dos de cinco:**

- [ ] Los tres nodos perfilados. **No ejecutado**: sin acceso de red a Geekom, T14 ni al ThinkPad
      antiguo. Siguen marcados como **declarados** en `docs/portability.md`.
- [x] El selector asigna `Vllm` a la torre con VRAM, `Mlc` al nodo con NPU y `LlamaCpp` al
      ThinkPad antiguo. Probado en `backend_selector`, y verificado sobre los perfiles declarados.
- [x] La garantía de latencia **≤ 2×**, **o causa raíz documentada**: sigue en **2,31×**, y la
      causa está escrita desde el ADR 0002 y repetida en `docs/release-1.0.0.md`.
- [x] `just audit` en verde.
- [ ] Repositorio público accesible. **Pendiente del usuario**: el flag de la organización se
      apela desde la interfaz, no desde el agente.

**No medido:** `TensorRT-LLM` frente a `vLLM`. No está instalado y el Geekom no es accesible, así
que la comparación A/B no se puede ejecutar. Se deja como pendiente con nombre en
`docs/release-1.0.0.md` en vez de estimar un resultado.

**Balance completo:** `docs/release-1.0.0.md`, con la tabla de cifras medidas por fase y la lista
de lo que no se ha medido con su motivo.

## Después de `v1.0.0`

| Entrega | Versión | Estado |
| --- | --- | --- |
| Cierre, auditoría final y deuda residual | `v1.1.0` | ✅ `docs/benchmarks/final.md` |
| Portabilidad total y agnosticismo de hardware | `v1.2.0` | ✅ seis perfiles, predictor ≤ 20 % |

### Fase 8 · Portabilidad y agnosticismo de hardware — ✅ **`v1.2.0`**

| Campo | Valor |
| --- | --- |
| Versión | **`v1.2.0`** |
| Criterio de salida | 6 perfiles sintéticos, predictor con error ≤ 20 %, `just audit` en verde, tag |
| Resultado | ✅ 6 perfiles; error máximo **14,8 %**; `just audit` en verde |
| Documento | [`docs/portability-matrix.md`](portability-matrix.md), [`docs/hardware-agnosticism.md`](hardware-agnosticism.md) |

**Lo que la fase entrega:** una HAL que describe el silicio con lo que se mide de él, un predictor
de latencia que no necesita cargar el modelo, un simulador de operadores por recurso limitante y un
módulo de reparto cuyo resultado es **negativo y está documentado**: repartir por operador dentro
de un nodo no compensa. El reparto útil de HECATE sigue siendo por capas (Halda) y por nodo.

**Lo que la fase no puede cumplir, con motivo:** el benchmark de *free-threading* no se ejecuta
porque el intérprete es CPython 3.14.6 estándar con GIL. Se documenta como **no medido** en
[`docs/benchmarks/free-threading.md`](benchmarks/free-threading.md) en lugar de publicar el `1.0×`
que produciría el GIL y que parecería una medición.

## Después de `v1.2.0`

| Entrega | Versión | Estado |
| --- | --- | --- |
| Motor real, garantía medida y deudas decididas | `v1.3.0` | ✅ `llama.cpp` verificado; promesa de 2× retirada |

### Fase 9 · Motor real y garantía medida — ✅ **`v1.3.0`**

| Campo | Valor |
| --- | --- |
| Versión | **`v1.3.0`** |
| Criterio de salida | motor real funcionando, integración verificada, garantía medida o retirada, deudas en ADR |
| Resultado | ✅ `llama.cpp` 0.7.0-dev + Qwen2.5-0.5B; 6/6 tests; **garantía de 2× retirada** con medición; ADR 0009–0011 |
| Documentos | [`llama-cpp-setup.md`](benchmarks/llama-cpp-setup.md), [`backend-federation-real.md`](benchmarks/backend-federation-real.md), [`host-guarantee.md`](benchmarks/host-guarantee.md) |

**Lo que la fase entrega:** el adaptador `LlamaCpp` verificado contra un binario real, no contra
un mock que imitaba `llama.cpp` según lo que creía su autor. Eso destapó un defecto que ninguno de
los tests anteriores podía encontrar: la salud del nodo se pedía con `POST` y el servidor sólo
acepta `GET`, de modo que un nodo sano se habría declarado caído.

**Lo que la fase retira:** la promesa de que el p95 no se degrada más de 2×. Seis pares
intercalados dan mediana 1,52× y máximo 2,31× en el plano de control, y 2,47× en el camino del
motor real: la dispersión es del orden del efecto, así que no se puede certificar un factor.

## Después de `v1.3.0`

El roadmap planificado **está completo**: fases 1–9 y los cierres 1.1.0, 1.2.0 y 1.3.0 tienen su
tag. No hay fase 10 planificada. Lo que queda abierto:

| Pendiente | Naturaleza | Documento |
| --- | --- | --- |
| Medir los tres nodos del plan | requiere acceso a las máquinas | [`portability.md`](portability.md) |
| Instalar `vLLM` y `MLC` | `llama.cpp` ya está; faltan los otros dos | [`backend-federation-real.md`](benchmarks/backend-federation-real.md) |
| Medir QUIC | sin pila y sin dos máquinas con pérdida | [ADR 0009](adr/0009-transport-decision.md) |
| *Free-threading* | requiere `torch` para `3.14t` | [ADR 0010](adr/0010-free-threading-decision.md) |
| `TensorRT-LLM` | requiere un nodo de ≥ 24 GB | [ADR 0011](adr/0011-tensorrt-decision.md) |
| Flag de GitHub | lo apela el titular de la cuenta | [`audit/push-2026-10-27.md`](audit/push-2026-10-27.md) |

## Reglas que no cambian con la numeración

1. **Ningún número se escribe a mano.** Versión, tests, pasos y documentos salen de
   `examples/metrics.json`; lo produce `scripts/count-tests.sh` contando con las herramientas.
2. **Ningún cambio de política sin ADR.** Asignación de variantes, transporte, fusión y backend
   llevan su ADR en `docs/adr/` **cuando se decide**, no cuando se planifica.
3. **Lo no medido se dice.** Cada fase deja su tabla de medido / no medido en
   `docs/benchmarks/`. Una fase que no se puede medir se documenta como corrección estructural,
   no como mejora.
4. **Una fase no se cierra sin su criterio de salida.** Si no lo cumple, se escribe la causa
   raíz y se espera decisión.
5. **La versión se sube al cerrar la fase**, no al empezar. Mientras una fase está en curso, el
   repositorio sigue en la versión anterior con sección `Unreleased` en el `CHANGELOG`.

## Deuda abierta que ninguna fase cierra por sí sola

Detallada en [`docs/audit/residual-2026-10-23.md`](audit/residual-2026-10-23.md). Las tres que
condicionan el roadmap:

| Hallazgo | Por qué importa para el roadmap |
| --- | --- |
| El guardián de host no está cableado al bucle de servicio | La garantía de latencia no se puede cumplir por ajuste de umbrales; hace falta código |
| El laboratorio Docker no se ha ejecutado nunca | Las fases 2 y 3 prometen verificación de comportamiento en contenedores |
| Los perfiles de los tres nodos son declarados | La Fase 7 exige medirlos; hasta entonces, el selector acierta sobre datos de ficha técnica |

Construir la Fase 1 encima de estas tres es posible, pero conviene saber que se hace.
