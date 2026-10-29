# Lineage de HECATE

> Auditoría arqueológica del proyecto: qué se prometió en cada versión, qué se entregó y
> dónde el nombre dejó de coincidir con la mecánica.
>
> **Método.** Todo se lee del propio repositorio: 208 commits, 30 etiquetas, 19 ADR, el
> `CHANGELOG.md` completo y el código. Donde se cita una línea es `fichero:línea` del
> árbol de `v2.4.0` (`ad50484`). Donde algo no está, se dice que no está; no se rellena.
>
> **No se ha modificado ni una línea de código de producción para escribir esto.**

---

## 0. El objetivo inicial, tal como se declaró

Resumido de la declaración del autor en las primeras sesiones:

> "Clúster por WiFi y Ethernet donde **cada capa de una IA vive en un ordenador**. Cada capa
> sirve como una IA pequeña local independiente. Cuando se juntan los nodos, forman una IA
> enorme y **más inteligente (más densa)** aunque más lenta. El ideal es que funcione
> infinitamente: si una empresa tiene **10.000 ordenadores**, usar la capacidad de todos.
> Con **redundancia mínima para que no colapse nunca**. Debe funcionar también por **WiFi,
> LoRa, Bluetooth Mesh** y otras vías alternativas. **Cada hardware es distinto y debe tener
> su propia IA local adaptada.** La IA mayor debe poder hacer un ***tap*** a las demás IAs
> locales para ser más inteligente cuantas más máquinas y variedad de IAs encuentre.
> **No quiere LLM sino NCM. No quiere depender de la nube.**"

Y en una sesión posterior:

> "El código debe ser limpio y claro, **sin slop, sin stubs**. No quiero desvirtuar lo hecho,
> quiero arreglarlo y ponerlo en funcionamiento. Necesito una **auditoría y comprobación
> total** del trabajo."

Esas son las dos declaraciones contra las que se mide todo lo que sigue. La primera es el
producto; la segunda es la norma de calidad.

---

## 1. Cronología de versiones

**30 etiquetas** entre el 20 y el 29 de octubre de 2026, de las cuales 29 son versiones
(`v1.9.0-final` no lo es y `check_versions.py` la ignora). El `CHANGELOG.md` tiene **32
secciones**: las 29 etiquetadas más `0.1.0`, `0.2.0` y `0.5.1`, que se documentaron antes de
que existiera la primera etiqueta. La tabla de abajo lista esas 32, no las 30.

La columna «Objetivo declarado» es la frase con la que el `CHANGELOG.md` abre cada versión,
no una paráfrasis.

| Versión | Fecha | Objetivo declarado (texto del CHANGELOG) | ¿Cumplido? | Evidencia |
| --- | --- | --- | --- | --- |
| `v0.1.0` | 2026-10-18 | Estructura inicial: "Clúster doméstico de NCM distribuida con redundancia de capas y enrutamiento adaptativo" | Parcial | `git show 23460f9:README.md`. El README describe reparto **por capas**; no existe `plan_swarm` todavía |
| `v0.2.0` | 2026-10-19 | Hitos 1–5: layout del enjambre, enrutamiento multi-modelo, telomerase, crecimiento | Sí | `cc43b6a`, `c1fb6cc`, `b309b98`, `ac6299e`. `mesh-scheduler/src/swarm.rs` y `mesh-orchestrator/src/telomerase.rs` existen |
| `v0.3.0` | 2026-10-20 | (sin párrafo de apertura) | — | `CHANGELOG.md:2322` |
| `v0.4.0` | 2026-10-21 | (sin párrafo de apertura) | — | `CHANGELOG.md:2313`. Entra `ea9e2c3` con grano fino, MoE y JEV |
| `v0.5.0` | 2026-10-22 | (sin párrafo de apertura) | — | `CHANGELOG.md:2302`. `mesh-profiler` y `model_zoo` |
| `v0.5.1` | 2026-10-22 | "Auditoría de fiabilidad. Sólo correcciones; ninguna función nueva." | Sí | `CHANGELOG.md:2274` |
| `v0.6.0` | 2026-10-22 | "Consolidación: **no se añade ninguna capacidad de IA**" | Sí | `CHANGELOG.md:2223`. SCM, camino caliente, descubribilidad |
| `v0.7.0` | 2026-10-23 | "Endurecimiento y medición. **No se añade ninguna capacidad de IA.**" | Sí | `CHANGELOG.md:2131`. Proptest + hypothesis |
| `v0.8.0` | 2026-10-22 | "Fase de política y validación. **Dos decisiones que cambian lo que HECATE decide**" | Sí | `CHANGELOG.md:2043`. ADR 0001–0005 |
| `v0.8.1` | 2026-10-23 | "Fase 0: **cerrar la deriva de números** antes de añadir capacidad" | Sí | `CHANGELOG.md:1978`. `examples/metrics.json` + `check_metrics.py` |
| `v0.8.2` | 2026-10-23 | "No hay funcionalidad nueva; cierra la deuda residual" | Sí | `CHANGELOG.md:1902` |
| `v0.9.0` | 2026-10-23 | "Fase 1: **el reparto de capas deja de ignorar la heterogeneidad**" | Sí | `CHANGELOG.md:1864`. `mesh-scheduler/src/partition.rs` |
| `v0.10.0` | 2026-10-23 | "Fase 2: **el motor de inferencia se elige por nodo** y la decodificación especulativa entra con la regla de muestreo correcta" | Parcial | `CHANGELOG.md:1825`. El motor se elige; la especulativa es `simulate()` sin llamador (`speculative.rs:205`) |
| `v0.11.0` | 2026-10-23 | "Fase 3: **el tráfico cero entre nodos deja de ser una afirmación**" | Sí | `CHANGELOG.md:1789`. `tests/rust/zero_traffic.rs` |
| `v0.12.0` | 2026-10-23 | "Fase 4: **la fusión de adaptadores deja de aplicarse a ciegas**" | Sí | `CHANGELOG.md:1753`. Criterio de aceptación de fusión |
| `v0.13.0` | 2026-10-23 | "Fase 5: **crecer sin olvidar**" | Sí | `CHANGELOG.md:1714` |
| `v0.14.0` | 2026-10-23 | "Fase 6, **incompleta a propósito**: la compresión está y QUIC está bloqueado" | **Declarada incompleta** | `CHANGELOG.md:1676` |
| `v1.0.0` | 2026-10-23 | "Primera release estable" | Sí, con reservas | `CHANGELOG.md:1642`, balance en `docs/release-1.0.0.md` |
| `v1.1.0` | 2026-10-23 | "Cierre y auditoría final. **No hay código nuevo**" | Sí | `CHANGELOG.md:1615` |
| `v1.2.0` | 2026-10-23 | "Portabilidad y agnosticismo de hardware. El sistema **deja de suponer GPU**" | Sí | `CHANGELOG.md:1568`, `docs/portability-matrix.md` |
| `v1.3.0` | 2026-10-27 | "Motor real, garantía medida y tres deudas cerradas. **No hay funcionalidad nueva de IA**" | Sí | `CHANGELOG.md:1497`. `llama.cpp` + `Qwen2.5-0.5B` medidos |
| `v1.4.0` | 2026-10-28 | "Consolidación del plano de control, cancelación remota" | Sí | `CHANGELOG.md:1329` |
| `v1.5.0` | 2026-10-28 | "Autenticación por nodo en el gossip y la pieza de la NCM que faltaba. **QUIC no entra**" | Parcial | `CHANGELOG.md:1100`. El gossip firma; la "pieza de la NCM" es `FrameProjection`, que **no está en el camino de datos** |
| `v1.6.0` | 2026-10-28 | "Un instrumento de medición honesto y **una negativa documentada con números**" | Sí | `CHANGELOG.md:819`. ADR 0013 |
| `v1.7.0` | 2026-10-28 | "QUIC entra de verdad… **y entra con los números en contra**" | Sí, con medida adversa | `CHANGELOG.md:483`. 8,74 ms QUIC vs 2,07 ms TCP |
| `v1.8.0` | 2026-10-28 | "La prueba de estrés que iba a vender QUIC **lo desmiente**, y se publica igual" | Sí | `CHANGELOG.md:414`. `docs/benchmarks/quic-stress.md` |
| `v1.9.0` | 2026-10-28 | "La versión que cumple las dos condiciones de reapertura… y encontró que algo que se daba por hecho no lo estaba" | Sí | `CHANGELOG.md:353`. 14,1× por multiplexación |
| `v2.0.0` | 2026-10-28 | "Hay una variante nueva en el enum de transportes" | Sí | `CHANGELOG.md:289`. `TransportBackend::Udp` |
| `v2.1.0` | 2026-10-28 | "El transporte UDP gana una garantía que antes no tenía" | Sí | `CHANGELOG.md:229`. 97/100 con 20 % de descarte |
| `v2.2.0` | 2026-10-28 | "El ingress gana una forma de encontrar expertos… la skill deja de enrutar a un solo nodo" | Sí | `CHANGELOG.md:161`. Códec compacto + PeerQuery |
| `v2.3.0` | 2026-10-28 | "Cambia **el cable**: el transporte escribe su propia longitud" | Sí | `CHANGELOG.md:118`. `FRAME_LEN_BYTES = 4`, ADR 0018 |
| `v2.4.0` | 2026-10-29 | Juez de respuestas, telomerase con disparador, prueba del nodo híbrido | Parcial | `CHANGELOG.md:12`. Ver §2 filas 17–20 |

**Observación sobre el ritmo.** 30 versiones en 12 días naturales. Las nueve primeras
(`v0.8.0`–`v0.14.0`) son un roadmap de fases con criterio de salida escrito. A partir de
`v1.0.0` el roadmap deja de mandar y cada versión responde a una deuda o a un ticket: el
`CHANGELOG` pasa de decir «fase N» a decir «la deuda X». Eso no es peor, pero **cambia el
criterio de éxito**: ya no hay un plan contra el que medir el progreso, solo una lista de
deudas que se cierran.

---

## 2. Objetivos del autor vs objetivos implementados

Veinte afirmaciones atómicas extraídas de la declaración inicial, cada una con la evidencia
que la sostiene o la ausencia que la desmiente.

| # | Objetivo inicial | Dónde se declaró | Estado actual | Divergencia y evidencia |
| --- | --- | --- | --- | --- |
| 1 | Clúster por **Ethernet** | README `v0.1.0`, `23460f9` | **Implementado y medido** | Ninguna. `crates/core/mesh-worker-net/src/transport.rs`, TCP con framing de longitud; latencias en `docs/benchmarks/` |
| 2 | Clúster por **WiFi** | Declaración del autor | **Solo heredado de TCP** | No hay nada específico de WiFi: ni detección de calidad de enlace, ni backoff distinto. El README lo admite: «over WiFi the tail explodes» (`README.md:578`) |
| 3 | **Cada capa de una IA vive en un ordenador** | README `v0.1.0`: «Cada nodo ejecuta un *fragmento* contiguo de capas» | **Existe el planificador; NO está en el camino de servicio** | `mesh-scheduler/src/partition.rs` reparte rangos de capas y `python/hecate/ncm_transformer/layer_fragment.py:334` tiene `forward_levels`. Pero el ingress **no ejecuta un forward fragmentado**: la única mención de clúster en `crates/core/hecate-node/src/ingress.rs` es `:2947`, que convierte `NodeMode::Cluster` a la cadena `"Cluster"` |
| 4 | Cada capa sirve como **IA pequeña local independiente** | Declaración del autor | **Parcial** | `NcmLayerFragment` se puede instanciar y ejecutar solo (`python/hecate/dataplane/service.py:27`), y `NodeMode::Standalone` existe (`mesh-orchestrator/src/mode_controller.rs:99`). Pero el README marca ese modo con estado `—` (`README.md:127`), no `healthy` |
| 5 | Al juntarse forman una IA **enorme y más densa** | Declaración del autor | **No implementado** | No hay ninguna medida de que N nodos juntos respondan mejor que uno. `docs/targets.md` §6 lo dice: «it does not claim the swarm is more intelligent than a single node. Today it is **wider**» |
| 6 | …aunque **más lenta** | Declaración del autor | **No medido** | No existe ninguna traza que compare el pipeline fragmentado contra el modelo monolítico. Solo hay latencia por salto (`docs/benchmarks/`) |
| 7 | Escala **infinita**: 10.000 ordenadores | Declaración del autor | **Recortado en silencio a 100** | `README.md:128`: «**Swarm**: 2–100 machines on the same LAN». El documento no explica por qué 100 ni qué se rompe al pasar de ahí. Lo medido son 3–4 procesos en loopback |
| 8 | **Redundancia mínima para que no colapse nunca** | Declaración del autor | **Implementado, con límites declarados** | `DEFAULT_MIN_REPLICAS = 2`, `--replicated-read-fanout`, cancelación del perdedor y failover medido. Lo que no hay: migración de estado — «Failover does not migrate state» (`README.md:589`) |
| 9 | **LoRa** | Declaración del autor | **No implementado**: solo presupuesto de bytes | `crates/core/mesh-worker-net/src/transport.rs:111`: «LoRa / LoRaWAN. **No implementado**: sólo declarado.» El códec compacto sí cabe en 246 B útiles (`frame.rs:1348`) |
| 10 | **Bluetooth Mesh** | Declaración del autor | **No implementado** | `transport.rs:106`: «Bluetooth Low Energy (GATT). **No implementado**: sólo declarado.» Y es BLE, no mesh |
| 11 | **Otras vías alternativas** | Declaración del autor | **Parcial** | Hay UDP propio con fragmentación (`mesh-worker-net/src/udp.rs`) y QUIC. Ninguno es «otra vía» física; son el mismo IP |
| 12 | **Cada hardware su propia IA local adaptada** | Declaración del autor | **Implementado** — el objetivo mejor cumplido | `crates/core/mesh-profiler/src/capability.rs` mide y clasifica el nodo; `mesh-scheduler/src/model_zoo.rs` + `selector.rs` eligen variante por perfil. Tests en ambos planos y fixture congelado |
| 13 | La IA mayor hace un ***tap*** a las demás IAs locales | Declaración del autor | **No existe, ni con otro nombre** | Cero apariciones de `tap` como palabra en el código: `git grep -w -i tap -- '*.rs'` no devuelve nada. Lo más cercano es `--skill-top-k`, que **carrerea** especialistas para quedarse con una respuesta, y el juez de `quality.rs`, que **ordena** candidatos. Ninguno de los dos incorpora conocimiento de un nodo a otro |
| 14 | **No LLM sino NCM** | Declaración del autor | **El camino medido es un LLM; el NCM no tiene pesos entrenados** | `python/hecate/ncm_transformer/layer_fragment.py:252`: `torch.manual_seed(self.config.seed)` en el constructor, y `:257`: `parameter.requires_grad_(False)`. **No hay ni un `.pt`/`.safetensors` versionado**: `git ls-files` no devuelve ninguno. Todas las cifras publicadas de inferencia (1 155,8 ms p50, 16 tokens) son de `Qwen2.5-0.5B` vía `llama.cpp` (`CHANGELOG.md:1505`) |
| 15 | **NCM = Neural Codebook Model** (jerárquico, coarse-to-fine) | `docs/ncm.md:5-10` | **Existe la cabeza; NO está conectada** | `NcmConditionedCodeHead` con `nested_dropout` está en `layer_fragment.py:719`, y `generate_coarse_to_fine` en `:635`. Pero `git grep` demuestra que `NcmCodeHead`, `NcmConditionedCodeHead` y `FrameProjection` **solo se usan en `tests/python/test_fragment.py`**: `python/hecate/dataplane/service.py:27` importa únicamente `FragmentConfig` y `NcmLayerFragment` |
| 16 | **No depender de la nube** | Declaración del autor | **Implementado** — el segundo mejor cumplido | `scripts/verify.sh` con 22 puertas y hook `pre-push`; cero workflows de CI. Verificado: `.github/` no contiene acciones de test |
| 17 | **Crecimiento**: añadir hardware y que escale | `README.md:57` Pillar B | **Decisión implementada; ejecución parcial** | `growth_decision` con `Replicate`/`ExtendDepth`/`AddExpert` y `apply_growth` en `mesh-orchestrator/src/swarm.rs`. Pero «`ExtendDepth` does not retrain the substrate» (`README.md:582`): las capas nuevas no se entrenan |
| 18 | Que el enjambre **aprenda** de lo que cada nodo sabe (Telomerase) | `README.md:70` Pillar C | **Implementado el ciclo; sin prueba de mejora** | `telomerase_round` extrae, fusiona **y aplica**: `mesh-orchestrator/src/telomerase.rs:177` y el `link.apply(...)` dentro. Desde `v2.4.0` corre sola cada `--telomerase-interval-secs`. Lo que falta es la medida de que el nodo con el adaptador fusionado responde mejor — el paso 4 de `docs/targets.md` §W2 |
| 19 | **Sin slop, sin stubs** | Declaración del autor | **Mejor que la media, con excepciones explícitas** | Las variantes no implementadas **se declaran** en el docstring (`transport.rs:106,111`). Pero `speculative.rs` es una simulación cuyo único llamador es un subcomando de CLI (`main.rs:106`), y `NcmCodeHead`/`FrameProjection` son código de producción usado solo por tests |
| 20 | **Auditoría y comprobación total** | Declaración del autor | **Implementado y en crecimiento** | 22 puertas, 828 tests de Rust, 299 de Python, clippy pedante sin avisos, `docs/audit/` con 6 informes previos. Es el eje donde el proyecto ha superado la promesa |

### Recuento del veredicto

| Estado | Filas | Cuáles |
| --- | --- | --- |
| Implementado y medido (sin divergencia) | 5 | 1, 8, 12, 16, 20 |
| Parcial: existe algo real, la promesa era mayor | 7 | 2, 4, 11, 15, 17, 18, 19 |
| No implementado, declarado como tal | 3 | 9, 10, 13 |
| Recortado en silencio | 1 | 7 |
| Core del objetivo ausente | 3 | 3, 5, 14 |
| No medido | 1 | 6 |

**El patrón.** El proyecto ha cumplido con holgura todo lo que se puede verificar desde el
plano de control —verificación local, perfiles de hardware, tolerancia a fallos— y ha
quedado corto justo en el eje que define el producto: **una IA partida por capas que se
vuelve más densa al juntar nodos**. Lo que hay hoy es un enrutador de modelos completos con
un plano de datos NCM ejecutable pero sin entrenar.

---

## 3. Las tres bisagras de la historia

Para el veredicto de `goal-audit.md`, los tres commits donde el rumbo se separó de la
declaración inicial.

1. **`ea9e2c3` · `v0.4.0` · 2026-10-22.** Entran grano fino, MoE, JEV y crecimiento modular.
   A partir de aquí el plano de control sabe describir un modelo troceado con mucha
   precisión, y el plano de datos **no ejecuta** esa descripción. Es la primera vez que la
   capacidad de *decidir* supera a la de *ejecutar*.
2. **`e3dd167` · `v1.3.0` · 2026-10-27.** Se compila `llama.cpp` y se integra
   `Qwen2.5-0.5B`. Desde ese commit, **todas las cifras de inferencia del proyecto son de un
   LLM**, no de una NCM. El backend que responde de verdad se llama `OpenAiCompatible`.
3. **`f994557` · 2026-10-28.** El claim del sitio y del README pasa a «**Every node holds the
   whole model; add one and the swarm gets wider**». Es la negación literal del objetivo
   inicial: de «cada capa en un ordenador, juntas una IA más densa» a «cada nodo el modelo
   entero, juntos más anchos».

Las tres son decisiones defendibles en su momento —la tercera, sobre todo, porque describe
lo que el código hace— pero **ninguna se registró como un cambio de objetivo**. Se
registraron como mejoras. Eso es exactamente lo que convierte una desviación en una
pérdida de rumbo: no hubo un momento en que alguien dijera «el producto es otro».

---

## 4. Lo que esta cronología no dice

- **No dice que el trabajo esté mal hecho.** 38 507 líneas de Rust con clippy pedante
  limpio, 828 tests y 22 puertas no son un accidente, y las medidas que se publican van
  acompañadas de las que salieron en contra (QUIC, `v1.7.0`/`v1.8.0`).
- **No dice que la NCM sea imposible.** Dice que hoy no hay pesos ni bucle de generación ni
  cabecera conectada al servicio. Las piezas C1–C6 de `docs/research/01-*.md` §2.4 son
  código, no renombres.
- **No mide intención.** Un mismo diff puede ser una desviación o una corrección de rumbo;
  lo único registrable es lo que el commit y el `CHANGELOG` declaran.
