# Deep research 2027-Q1 · la ronda de vanguardia que faltaba

> Prompt 64, Fase 0. **No se implementa nada aquí**: se identifican los papers que pueden mover la
> barra, con hipótesis falsable, criterio de falsación, coste e hibridación declarada (regla 12).
>
> Numeración: este es el `14`. El `11` no existe —hueco de la serie anterior— y el `15` es la
> [matriz de prioridad](15-priority-matrix-2027-Q1.md). El prompt pedía «`15-deep-research-2027-Q1.md`»;
> el informe es el 14 porque la matriz ocupa el 15.

---

## 0 · Cómo se ha verificado, y por qué eso es la mitad del trabajo

Cada identificador de esta ronda se ha consultado **contra la API de arXiv** (`export.arxiv.org/api/query`),
no contra la memoria de nadie. El resultado de esa consulta es lo primero que hay que publicar,
porque de los 19 papers que el prompt propone, **siete no tienen identificador verificable**.

```console
$ python - <<'PY'   # consulta real, 12 identificadores
... export.arxiv.org/api/query?id_list=2603.04445,2506.06579,...
PY
entradas devueltas: 12
```

Los doce existen y sus títulos coinciden con los que el prompt cita. Los siete restantes no se han
podido verificar porque el prompt no da un identificador completo: da `arXiv:2507.xxxxx`,
`arXiv:2512.xxxxx`, «ICLR 2026», «AAAI 2026», «COLM 2026» o «zenodo». **Un `xxxxx` no es una cita.**

### Los doce verificados

| id | fecha | título real | cifra del prompt |
| --- | --- | --- | --- |
| `2603.04445` | 2026-02-23 | Dynamic Model Routing and Cascading for Efficient LLM Inference: A Survey | — |
| `2506.06579` | 2025-06-06 | Towards Efficient Multi-LLM Inference: Characterization and Analysis of LLM Routing and Hierarchical Techniques | — |
| `2607.25018` | 2026-07-27 | Conformal Cascade: Distribution-Free Accuracy Guarantees for Multi-Tier LLM Inference | — |
| `2510.17543` | 2025-10-20 | Reliable Inference in Edge-Cloud Model Cascades via Conformal Alignment | — |
| `2610.38210` | 2026-10-28 | GAAC: Lossless KV Compression for Bandwidth-Efficient LLM Inference on Personal Devices | **1,405–1,407×** ✓ |
| `2511.01815` | 2025-11-03 | KV Cache Transform Coding for Compact Storage in LLM Inference | **20×** ✓ |
| `2510.01290` | 2025-10-01 | ThinKV: Thought-Adaptive KV Cache Compression for Efficient Reasoning Models | **<5 %** ✓ |
| `2512.23765` | 2025-12-29 | Entropy-Aware Token Rejection for Improving Speculative Decoding | — |
| `2607.12839` | 2026-07-14 | HeteroMosaic: Exposing and Exploiting Heterogeneous Execution Opportunities for Energy-Efficient Edge LLM Inference | **1,73× y −45,3 %** ✓ |
| `2610.08268` | 2026-10-06 | DySCo: Dynamic Sharding for Collaborative Edge-Cloud LLM Inference with Depth-Synchronized Batching | **+275 %** ✓ |
| `2512.01786` | 2025-12-01 | Who Judges the Judge? LLM Jury-on-Demand: Building Trustworthy LLM Evaluation Systems | — |
| `2512.16041` | 2025-12-17 | Are We on the Right Way to Assessing LLM-as-a-Judge? (método: **Sage**) | — |

**Las cifras numéricas del prompt son correctas.** Se han contrastado contra los abstracts: `1.405`
y `1.407` en GAAC, `20×` (y hasta `40×`) en KVTC, `less than 5%` en ThinKV, `1.73`/`1.78` y `45.3`
en HeteroMosaic, `275%` en DySCo. Eso es lo que hay que decir cuando el prompt acierta.

### Los siete sin identificador verificable

| paper | lo que da el prompt | estado |
| --- | --- | --- |
| KeepKV | «AAAI 2026» | **no verificado**: sin arXiv ID ni DOI |
| T-Tamer | «ICLR 2026» | **no verificado** |
| SimLens / SimExit | `arXiv:2507.xxxxx` | **identificador incompleto** |
| LYNX | `arXiv:2512.xxxxx` | **identificador incompleto** |
| Ghidorah | `arXiv:2506.xxxxx` | **identificador incompleto** |
| The Embedder's Dilemma | «COLM 2026» | **no verificado** |
| ArcAsha / ODAR | «`zenodo`, 2026» | **no verificado**: `zenodo` no es un identificador |

Un `xxxxx` en un identificador es una promesa, no una fuente. **Ninguno de estos siete entra en el
plan de implementación** hasta que alguien produzca el identificador. Los ejes 2, 3, 4 y 5 pierden
un paper cada uno, y eso reduce el trabajo del prompt de 19 papers a 12 verificados.

### Y un aviso sobre el nombre «ArcAsha»

El prompt lo cita dos veces como `ArcAsha` y una como `ArcAsha/ODAR`. En el repositorio ya existe
`ODAR` en tres ficheros. Si `ArcAsha` es un alias del mismo trabajo, hay que decirlo con una cita;
si es otro, no está verificado. Hasta entonces, **`ODAR` se trata como código propio del
repositorio**, no como paper pendiente de implementar.

---

## 1 · El hallazgo que cambia la Fase 1: lo que el prompt manda implementar ya existe

El ticket 7 del prompt manda:

> **Acción:** 1. Implementar `ConformalCascade` en `crates/core/mesh-router/src/conformal_cascade.rs`.

Ese fichero **existe desde la `v3.6.2`** (commit `bad0056`, 27 357 bytes) y contiene las tres
cascadas:

| tipo | qué hace |
| --- | --- |
| `CascadaConformal` | umbral calibrado por split conformal: `calibrar(correctas, alpha)`, `acepta`, `deferir`, `cobertura` |
| `CascadaCalibrada` | calibrada por isotónica; `probabilidad_de_error(confianza)` |
| `CascadaClopperPearson` | cota superior de Clopper-Pearson con garantía heredada (`heredar_de`) |

Y contiene también la función que el prompt nombra como destino de la activación:

```console
$ git grep -n "fn repartir_en_cascada" -- crates
crates/core/mesh-router/src/conformal_cascade.rs:633:pub fn repartir_en_cascada<F, D>(
```

**Lo que falta no es el código: es la conexión.** Y ya estaba escrito en el repositorio, en
`docs/benchmarks/conformal-cascade.md:219`:

> - **No está conectado al camino de datos.** `repartir_en_cascada` existe y se prueba; nada en…

```console
$ git grep -E "repartir_en_cascada|CascadaConformal" -- crates/core/hecate-node/src/ingress.rs
(vacío)
```

Es el mismo patrón del prompt 61 que este proyecto lleva tres releases documentando: **una capacidad
enviada no es una capacidad activa**. Los tickets 7, 8 y 10 del prompt 64 no son tickets de
implementación; son tickets de **activación**, y eso es exactamente lo que la regla 13 quiere. Se
acepta el trabajo y se corrige el enunciado.

## 2 · El segundo hallazgo: Conformal Cascade no está validado donde HECATE lo quiere usar

El abstract de `2607.25018` dice, literalmente:

> Across **18 multiple-choice benchmarks** spanning science, medicine, commonsense, and standardized
> exams […] Extension to **open-ended generation requires an answer-clustering step that we leave for
> future work.** The method requires no model training and only black-box API access.

El banco de HECATE son **140 tareas de generación abierta** puntuadas por un juez de embeddings. La
regla del paper —«aceptar cuando el conjunto de predicción calibrado colapsa a **una sola
respuesta**»— necesita un conjunto discreto de respuestas candidatas. En generación abierta no hay
conjunto: hay una cadena de texto.

Eso no invalida el ticket 7, pero **cambia su criterio de aceptación**. El paper no puede sostener
«escaladas −25 % manteniendo accuracy» en un régimen que declara no haber resuelto. La hipótesis
tiene que escribirse con esa condición dentro, o el ticket se falsará por una razón que el paper ya
sabía. Queda así:

> **Hipótesis corregida (ticket 7):** sustituir el umbral de confianza por el tamaño del conjunto
> conformal, **con las respuestas agrupadas por el juez de embeddings como paso de clustering
> declarado**, reduce las escaladas >25 % en las 140 tareas sin bajar la accuracy más de 1 punto.
> **Criterio de falsación:** si la accuracy baja >1 punto, o si el clustering de respuestas no
> produce conjuntos estables entre folds, la hipótesis se falsa y se publica con el número.

## 3 · Eje routing y cascadas — 4 papers, 4 hipótesis

| paper | contribución | aplic. | coste | riesgo | hipótesis | falsación | hibridación |
| --- | --- | ---: | --- | ---: | --- | --- | --- |
| `2603.04445` survey | taxonomía de routing: dificultad, preferencias, clustering, incertidumbre, RL, cascadas | 5 | S | 1 | el survey da una síntesis de routing por dificultad que el repo no tiene: `utility_matching` no usa dificultad como feature | si la síntesis no produce ninguna feature nueva, se cierra sin código | `expert_profile.rs`: features de `MultiDimensionalProfile` |
| `2506.06579` | caracteriza routing y jerarquía *small → large* en edge | 4 | S | 2 | la jerarquía explícita reduce tokens >20 % sin bajar score | si tokens bajan pero score baja >1 punto, falsado | `repartir_en_cascada`, que ya recorre de barata a cara |
| `2607.25018` Conformal Cascade | regla de deferral por tamaño del conjunto; garantía distribution-free | 4 | **M** | **4** | ver §2, hipótesis corregida | accuracy −1 punto, o conjuntos inestables entre folds | `CascadaConformal` (ya existe) + `repartir_en_cascada` (ya existe) |
| `2510.17543` CAb | cobertura condicional edge-cloud con alineación conformal | 3 | M | 3 | la alineación conformal reduce el offloading >30 % manteniendo cobertura ≥95 % | cobertura <90 % | `CascadaCalibrada` + `repartir_en_cascada` |

El riesgo 4 del Conformal Cascade es deliberado y no una errata: el paper resuelve opción múltiple y
deja abierta la generación. Un riesgo alto con la mitigación escrita vale más que un riesgo bajo
fingido.

## 4 · Eje KV cache — 3 papers verificados, 1 descartado

| paper | contribución | aplic. | coste | riesgo | hipótesis | falsación | hibridación |
| --- | --- | ---: | --- | ---: | --- | --- | --- |
| `2610.38210` GAAC | compresión KV **sin pérdida**: exponentes BF16 con base+offset por canal | 5 | M | 2 | GAAC reduce el KV >25 % **con perplejidad idéntica** | perplejidad sube >0,1 % | `python/hecate/kv/`, junto a `cachegen.py` |
| `2511.01815` KVTC | transform coder: PCA + cuantización adaptativa + entropía; hasta 20× | 4 | L | 3 | KVTC reduce KV >40 % manteniendo accuracy | accuracy −2 puntos | codec alternativo, opt-in |
| `2510.01290` ThinKV | compresión thought-adaptive para CoT; <5 % del KV | 3 | L | 4 | ThinKV reduce KV >80 % en razonamiento sin bajar score | score −2 puntos | **requiere kernel PagedAttention**: fuera del alcance de este repo |
| ~~KeepKV~~ | «AAAi 2026» | — | — | — | **descartado por la regla 12**: sin identificador verificable | — | — |

**GAAC es el único de los tres que se puede activar sin tocar el kernel de atención**, y es el único
cuyo criterio (perplejidad idéntica) es verificable con el material que hay. Los otros dos reducen
memoria a costa de un kernel que este repositorio no tiene ni va a escribir.

ThinKV es el caso más claro de la ronda: 5 % del KV original es un resultado excelente y **no es
aplicable aquí**, porque su contribución es un kernel que extiende PagedAttention. Copiar el número
y no el kernel sería exactamente la clase de cifra que este proyecto ha tenido que retirar tres
veces.

## 5 · Eje decodificación especulativa y early exit — 1 verificado, 3 descartados

| paper | contribución | aplic. | coste | riesgo | hipótesis | falsación | hibridación |
| --- | --- | ---: | --- | ---: | --- | --- | --- |
| `2512.23765` EASD | rechazo de tokens por entropía: mejora **calidad**, no solo velocidad | 4 | M | 3 | EASD sube el score >1 punto sobre SD estándar con `smollm2-360m` de drafter | score no sube ≥1 punto | `mesh-orchestrator/src/speculative.rs` (ya existe) |
| ~~T-Tamer~~ | «ICLR 2026» | — | — | — | descartado: sin identificador | — | — |
| ~~SimLens / SimExit~~ | `arXiv:2507.xxxxx` | — | — | — | descartado: identificador incompleto | — | — |
| ~~LYNX~~ | `arXiv:2512.xxxxx` | — | — | — | descartado: identificador incompleto | — | — |

EASD merece atención porque **no promete latencia: promete calidad**. El repo ya tiene
`speculative.rs` y esa combinación es la única del eje con suelo firme.

## 6 · Eje heterogéneo y edge — 2 verificados, 2 descartados

| paper | contribución | aplic. | coste | riesgo | hipótesis | falsación | hibridación |
| --- | --- | ---: | --- | ---: | --- | --- | --- |
| `2607.12839` HeteroMosaic | scheduling CPU+iGPU+NPU en SoC de memoria unificada; 1,73× y −45,3 % energía | 2 | L | 5 | en el Jetson **real**, reduce latencia >30 % frente a un solo acelerador | **no falsable en esta máquina**: sin Jetson, el emulador no captura la contención de memoria unificada | `mesh-worker-net` |
| `2610.08268` DySCo | sharding dinámico edge-cloud con batching sincronizado en profundidad; +275 % | 2 | L | 5 | entre edge y cloud reduce p95 >20 % | ídem: sin dos máquinas, el sharding no tiene dónde ocurrir | `repartir_en_cascada` + `mesh-worker-net` |
| ~~ArcAsha/ODAR~~ | «zenodo» | — | — | — | descartado como paper; `ODAR` se trata como código propio | — | — |
| ~~Ghidorah~~ | `arXiv:2506.xxxxx` | — | — | — | descartado: identificador incompleto | — | — |

**Este eje entero choca con la regla 10.** Los dos papers aplicables se validan en hardware que esta
máquina no tiene, y el emulador no puede capturar lo que los papers aportan: HeteroMosaic gana por
**contención de memoria unificada** entre CPU, iGPU y NPU, y un emulador de red no modela eso;
DySCo gana por **latencia de red entre dos máquinas**, y aquí hay una. Ejecutarlos en el emulador y
publicar el speedup sería simular, que es lo que la regla prohíbe.

Se implementan como **opt-in, sin criterio de aceptación numérico**, y se declaran bloqueados por
hardware, que es la verdad.

## 7 · Eje evaluación y jueces — 2 verificados, 1 descartado

| paper | contribución | aplic. | coste | riesgo | hipótesis | falsación | hibridación |
| --- | --- | ---: | --- | ---: | --- | --- | --- |
| `2512.01786` Jury-on-Demand | jurado dinámico que elige los jueces más fiables por punto | 5 | M | 2 | un jurado dinámico sobre los jueces del repo reduce el sesgo >50 % frente al mejor individual | la reducción de sesgo no supera el 20 % | jueces existentes (`Mock`, `Reference`, `Embedding`, `Graded`) |
| `2512.16041` Sage | evalúa jueces sin anotación humana, vía axiomas de elección racional | 4 | S | 2 | Sage detecta el sesgo del juez actual **sin datos nuevos** | no detecta el sesgo conocido del `MockEvaluator` (ADR 0033) | suite de tests del juez |
| ~~The Embedder's Dilemma~~ | «COLM 2026» | — | — | — | descartado: sin identificador | — | — |

Sage tiene la propiedad que este repositorio lleva cinco releases necesitando: **un evaluador de
evaluadores que no necesita verdad humana**. Y su criterio de falsación es especialmente bueno,
porque el sesgo del `MockEvaluator` está medido y publicado: si Sage no lo ve, Sage no sirve.

---

## 8 · Lo que esta ronda NO puede dar, y hay que decirlo antes de empezar

1. **Siete papers sin identificador.** No se implementan. El prompt contaba 19; hay 12.
2. **Tres de los doce no son aplicables aquí** (ThinKV por kernel, HeteroMosaic y DySCo por
   hardware). Quedan **nueve** con hipótesis ejecutable en esta máquina.
3. **Dos de los doce ya están implementados** (Conformal Cascade y, en parte, la cascada
   Clopper-Pearson). De nueve ejecutables, dos no son trabajo nuevo: son conexión.
4. **El margen real sigue siendo +0,0509**, no +0,1513. El prompt 64 repite la resta que el prompt 63
   ya corrigió (`oráculo 0,7158 − constante 0,5645`), y esos dos números vienen de jueces distintos:
   el 0,7158 es de `matriz()` con el juez viejo. Con el juez activo el oráculo es 0,6154. **Ningún
   paper de esta ronda cambia esa aritmética**, y presentar 0,1513 como el premio disponible sería
   prometer tres veces lo que hay.
5. **Ningún paper del eje heterogéneo se puede validar sin placas.** La Fase 3 del prompt (tickets
   20–25) es, en esta máquina, documentación, no medición.

## 9 · Inventario medido de las «9 capacidades validadas sin activar»

El ticket 26 del prompt manda activar nueve capacidades. Antes de intentarlo hay que saber cuáles
existen, porque una lista que no se puede localizar no se puede activar. Búsqueda por nombre, con
`git grep -i`, sobre `crates/` y `python/`:

| capacidad (nombre del prompt) | ficheros | ¿existe? |
| --- | ---: | --- |
| NCM federada | 12 | **sí** — `tap.rs`, `telomerase/`, `federated_integration.rs` |
| NCM tokenizer | 11 | **sí** — `subword.py`, `ncm_tokenizer/` |
| `CascadaIsotonicaPorCategoria` | 7 | **sí** — `isotonic.rs`, `conformal_cascade.rs` |
| `ODAR-TS` | 4 | **sí** — `emergence.rs` y router |
| `Speculative-NCM` | 3 | **sí** — `main.rs`, `speculative.rs` |
| `Consensus-Multi-Judge` | 2 | **sólo en comentarios**: las tres apariciones de `ingress.rs` (463, 3603, 5596) son prosa, no código |
| `Self-Healing-Tissue` | 0 | **no existe** |
| `R2-Pareto-Cascade` | 0 | **no existe** |
| `Privacy-Routing` | 0 | **no existe** |

Resultado: **cinco existen, una sólo aparece en comentarios y tres no existen.** Y ninguna de las
cinco está en el camino de la petición:

```console
$ git grep -i -E "federat|subword|isoton|odar|speculative" -- crates/core/hecate-node/src/ingress.rs
(sin coincidencias de código; las tres únicas son la palabra «consenso» en comentarios)
```

El ticket 26 no se puede ejecutar como está escrito. Se sustituye por: **inventario medido primero,
activación de lo que exista después, y declaración de lo que no existe** — que es lo que hace este
apartado. Tres capacidades del inventario del prompt no están en el repositorio, y ninguna de las
nueve lo estaba en el camino de la petición; la lista describía un estado que no es el de `main`.
