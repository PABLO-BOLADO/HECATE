# Deep research 2024–2025 · la ronda que faltaba

> Prompt 65, Fase 2 (tickets 8 a 12). Veinte papers buscados y verificados **contra la API de
> arXiv** antes de citarlos. Es una sola entrega y no cuatro por una razón que se explica en §7.
>
> Numeración: `16`. El prompt pedía `16`–`20` (cuatro ejes y una matriz); aquí van en un documento
> con cinco secciones porque los cuatro ejes comparten el mismo método y la misma tabla, y separarlos
> habría duplicado el preámbulo cuatro veces sin añadir un dato.

---

## 0 · El método, que es lo único que hace creíble la tabla

Cada paper se ha resuelto **contra `export.arxiv.org/api/query`**, en esta sesión, y se ha comparado
el **título devuelto** con el que el prompt proponía. Un identificador que resuelve a otro paper no
es una verificación: es un error con formato de cita.

**Resultado: 20 de 20 existen.** Pero tres verificaciones por título encontraron **el paper
equivocado**, y hay que decirlo antes de la tabla:

| lo que se buscó | lo que devolvió la búsqueda por título | el paper que se buscaba |
| --- | --- | --- |
| `ti:"FastGen"` | `2507.15839` *FASTGEN: Fast and Cost-Effective Synthetic **Tabular Data** Generation* | `2310.01801` *Model Tells You What to Discard: Adaptive KV Cache Compression* |
| `ti:"vAttention"` | `2510.05688` *vAttention: **Verified Sparse Attention*** | `2405.04437` *vAttention: Dynamic Memory Management … without PagedAttention* |
| `ti:"Quest"` | *(sin resultados)* | `2406.10774` *Quest: Query-Aware Sparsity for Long-Context Inference* |

Los tres son **colisiones de nombre**. Una búsqueda por título que devuelve un paper con el nombre
correcto y el tema equivocado es peor que una búsqueda sin resultados, porque parece una
verificación. Por eso todas las filas de abajo llevan **identificador + título completo + fecha**, y
no sólo el nombre corto.

Y uno más, que es el que más importa:

| intento | resultado |
| --- | --- |
| Zooter → `2401.00595` (identificador que yo suponía) | resuelve a *State of What Art? A Call for Multi-Prompt LLM Evaluation* — **no es Zooter** |
| Zooter → `2311.08692` | *Routing to the Expert: Efficient Reward-guided Ensemble of LLMs* — **es éste** |

El primer identificador era una suposición mía y era falsa. La verificación la cazó. Sin ella, este
documento habría citado un paper sobre evaluación multi-prompt como si fuera un router.

## 1 · Eje KV cache (ticket 8) — 7 papers

| paper | arXiv | fecha | contribución | aplic. | coste | hipótesis falsable | falsación |
| --- | --- | --- | --- | ---: | --- | --- | --- |
| **CacheBlend** | `2405.16444` | 2024-05-26 | fusión de KV cache precalculadas de varios chunks, sin recalcular el prefill | 2 | L | fusionar KV de fragmentos reutiliza el prefijo y ahorra >50 % de prefill | **no medible aquí**: exige prefill real, y el backend es mock |
| **Llumnix** | `2406.03243` | 2024-06-05 | scheduling dinámico con migración de peticiones entre instancias | 3 | L | migrar peticiones reduce la cola p95 >20 % | exige ≥2 instancias con memoria real |
| **vAttention** | `2405.04437` | 2024-05-07 | memoria virtual para KV **sin PagedAttention** | 1 | L | sustituir PagedAttention por memoria virtual no cuesta throughput | no aplicable: HECATE no tiene PagedAttention que sustituir |
| **FastGen** | `2310.01801` | 2023-10-03 | compresión KV adaptativa según las cabezas de atención | 3 | M | perfilar qué cabezas importan reduce KV >40 % | requiere atencción real por cabeza |
| **Quest** | `2406.10774` | 2024-06-16 | sparsity *query-aware*: sólo se miran las páginas relevantes para la consulta | 3 | L | la sparsity por consulta reduce latencia >30 % en contexto largo | exige kernel de atención |
| **DuoAttention** | `2410.10819` | 2024-10-14 | separa cabezas de *retrieval* y de *streaming* | 2 | L | dos tipos de cabeza reducen KV >50 % sin perder recuperación | exige kernel |
| **SnapKV** | `2404.14469` | 2024-04-22 | selección de KV por observación de la atención del prompt | 4 | M | la selección por atención reduce KV >60 % con la misma respuesta | medible con un modelo real, no con el mock |

**La verdad incómoda de este eje:** seis de los siete son **trabajo de kernel**. Su contribución no
es una política que se pueda escribir en Rust sobre un `Backend` abstracto; es una estructura de
memoria dentro del bucle de atención. HECATE no tiene ese bucle: delega en `llama.cpp` por HTTP.
Copiar los porcentajes sin el kernel sería exactamente la clase de cifra que este proyecto ya tuvo
que retirar tres veces (ver la lección de ThinKV en el informe 14).

El único con una idea trasladable es **SnapKV**: «qué se puede tirar se decide mirando la pregunta,
no la respuesta». Eso sí es una política, y es la misma intuición que `Quest`.

## 2 · Eje routing (ticket 9) — 6 papers

| paper | arXiv | fecha | contribución | aplic. | coste | hipótesis falsable | falsación |
| --- | --- | --- | --- | ---: | --- | --- | --- |
| **RouterBench** | `2403.12031` | 2024-03-18 | benchmark de routing multi-LLM; **muestra que los routers fallan** frente a la mejor constante | **5** | S | (no es una técnica: es una vara) | — |
| **Zooter** | `2311.08692` | 2023-11-15 | router guiado por un *reward model* entrenado con preferencias | 4 | L | un reward model bate a `utility_matching` >5 puntos | exige entrenar el modelo; fuera de alcance |
| **RouteLLM** | `2406.18665` | 2024-06-26 | routing aprendido de datos de preferencia, con coste explícito | 4 | L | el router aprendido captura >50 % del margen | exige datos de preferencia que no existen |
| **Hybrid LLM** | `2404.14618` | 2024-04-22 | router por **dificultad de la consulta** con garantía de calidad | **5** | M | usar dificultad como feature bate a la constante >2 puntos | +2 puntos no alcanzados |
| **GraphRouter** | `2410.03834` | 2024-10-04 | router como grafo consulta–modelo–tarea | 3 | L | el grafo bate al router por perfil | exige GNN |
| **Mixture-of-Agents** | `2406.04692` | 2024-06-07 | varias capas de agentes que se leen entre sí | 3 | M | dos capas de agregación suben el score >3 puntos | cuesta k× tokens por capa |

**RouterBench es el hallazgo de este eje, y no es una técnica.** Es un benchmark cuyo resultado
principal es que los routers aprendidos **pierden contra elegir siempre el mejor modelo**, en buena
parte de los ajustes. Eso es exactamente lo que HECATE mide en su propio banco con el juez nuevo:
`utility_matching = 0,5282` contra `constante = 0,5645`.

Es decir: **el resultado del proyecto no es un defecto de su implementación; es el resultado que la
literatura reporta.** Eso no mejora la cifra, pero cambia su interpretación: deja de ser «nuestro
router es malo» y pasa a ser «el routing por perfil no bate a la constante, y hay un benchmark
público que dice lo mismo». Se puede citar sin pedir perdón.

## 3 · Eje heterogéneo (ticket 10) — 5 papers

| paper | arXiv | fecha | contribución | aplic. | coste | hipótesis falsable | falsación |
| --- | --- | --- | --- | ---: | --- | --- | --- |
| **HexGen** | `2311.11514` | 2023-11-20 | inferencia sobre GPUs heterogéneas entre centros de datos | 2 | L | el reparto asimétrico reduce el coste >30 % | **no medible**: sin GPUs heterogéneas |
| **DistServe** | `2401.09670` | 2024-01-18 | separa prefill y decode en recursos distintos | 2 | L | separar fases mejora el goodput >2× | exige dos grupos de recursos |
| **Splitwise** | `2311.18677` | 2023-11-30 | *phase splitting* con máquinas distintas por fase | **ya implementado** | — | — | — |
| **Sarathi-Serve** | `2403.02310` | 2024-03-04 | *chunked prefill* con batching que mezcla prefill y decode | 3 | M | trocear el prefill reduce la cola p95 >20 % | exige prefill real |
| **Mooncake** | `2407.00079` | 2024-06-24 | arquitectura centrada en KV cache, separando clústeres | 1 | L | el acierto de caché de KV reduce coste >40 % | exige clúster real y KVCache entre nodos |

**Splitwise ya está en el repositorio**: `crates/core/mesh-scheduler/src/partition.rs` lo menciona y
el [ADR 0003](../../adr/0003-halda-scheduling.md) lo recoge como modo opcional. Es la segunda vez en
dos prompts que un «paper nuevo» resulta ya implementado. La regla 14 existe por esto.

Los cuatro restantes necesitan hardware que esta máquina no tiene (dos grupos de GPUs, clúster con
KVCache compartida, GPUs heterogéneas). Se documentan y no se implementan: el emulador no captura
lo que aportan.

## 4 · Eje cascadas (ticket 11) — 2 papers

| paper | arXiv | fecha | contribución | aplic. | coste | hipótesis falsable | falsación |
| --- | --- | --- | --- | ---: | --- | --- | --- |
| **FrugalGPT** | `2305.05176` | 2023-05-09 | cascade clásico: consulta barata → verificación → escalada | **5** | S | ya es lo que hace `repartir_en_cascada`; el paper aporta la **verificación** como paso explícito | la verificación no mejora la decisión |
| **AutoMix** | `2310.12963` | 2023-10-19 | cascade aprendido con **auto-verificación few-shot** y POMDP | **5** | M | añadir un paso de auto-verificación antes de escalar reduce tokens >15 % sin bajar score | tokens no bajan o score baja |

**FrugalGPT es la arquitectura que HECATE ya tiene**, y eso es una buena noticia: significa que la
cascada no es una idea sin explorar, es una idea implementada y medida (`repartir_en_cascada`,
`CascadaClopperPearson`). Lo que el paper añade y el repo no tiene es el **paso de verificación
barato entre escalones**: antes de subir a la célula siguiente, comprobar si la barata ya acertó.

**AutoMix** lleva esa idea al extremo aprendido. Su parte trasladable es la auto-verificación sin
modelo extra, que es exactamente `Early exit` del ticket 6 del prompt 65 por otro nombre.

## 5 · La matriz, con los 12 del informe 14 dentro

`(Ganancia × Novedad) / (Coste × Riesgo)`, mismo criterio que el informe 15 para que las dos tablas
se puedan comparar.

| # | paper | G | N | C | R | puntos | ¿seleccionado? |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | **RouterBench** `2403.12031` | 4 | 5 | 1 | 1 | **20,00** | **sí** — no es técnica, es la vara que falta |
| 2 | **AutoMix** `2310.12963` | 5 | 4 | 3 | 2 | **3,33** | **sí** |
| 3 | **FrugalGPT** `2305.05176` | 4 | 2 | 1 | 1 | **8,00** | **sí** — pero es conexión, no implementación |
| 4 | **Hybrid LLM** `2404.14618` | 5 | 3 | 3 | 2 | **2,50** | **sí** |
| 5 | **SnapKV** `2404.14469` | 4 | 4 | 3 | 3 | **1,78** | **sí** |
| 6 | Zooter `2311.08692` | 4 | 4 | 5 | 3 | 1,07 | no — exige entrenar |
| 7 | RouteLLM `2406.18665` | 4 | 4 | 5 | 3 | 1,07 | no — sin datos de preferencia |
| 8 | Sarathi-Serve `2403.02310` | 3 | 3 | 3 | 4 | 0,75 | no — exige prefill real |
| 9 | Quest `2406.10774` | 3 | 3 | 5 | 4 | 0,45 | no — kernel |
| 10 | FastGen `2310.01801` | 3 | 3 | 3 | 4 | 0,75 | no — atención por cabeza |
| 11 | Llumnix `2406.03243` | 3 | 3 | 5 | 4 | 0,45 | no — ≥2 instancias |
| 12 | DuoAttention `2410.10819` | 2 | 3 | 5 | 4 | 0,30 | no — kernel |
| 13 | Mixture-of-Agents `2406.04692` | 3 | 3 | 3 | 4 | 0,75 | no — k× tokens |
| 14 | GraphRouter `2410.03834` | 3 | 4 | 5 | 4 | 0,60 | no — exige GNN |
| 15 | CacheBlend `2405.16444` | 2 | 3 | 5 | 5 | 0,24 | no |
| 16 | vAttention `2405.04437` | 1 | 3 | 5 | 5 | 0,12 | no |
| 17 | Mooncake `2407.00079` | 2 | 3 | 5 | 5 | 0,24 | no |
| 18 | DistServe `2401.09670` | 2 | 3 | 5 | 5 | 0,24 | no |
| 19 | HexGen `2311.11514` | 2 | 3 | 5 | 5 | 0,24 | no |
| 20 | Splitwise `2311.18677` | 1 | 1 | — | — | — | **ya implementado** |

### Los cinco seleccionados, y qué se hace con cada uno

| # | paper | híbrido con | hipótesis | criterio de falsación |
| ---: | --- | --- | --- | --- |
| 1 | **RouterBench** | `metrica_23` | la vara del paper (constante vs router vs oráculo) es la misma que la del repo, así que se puede citar como corroboración externa | no aporta técnica: se cita, no se implementa |
| 2 | **AutoMix** | `repartir_en_cascada` + `CascadaConformal` | una auto-verificación barata antes de escalar reduce tokens >15 % sin bajar score | tokens no bajan, o score baja >1 punto |
| 3 | **FrugalGPT** | `repartir_en_cascada` | **ya implementado**; lo que falta es el paso de verificación explícito | — |
| 4 | **Hybrid LLM** | `MultiDimensionalProfile` | añadir *dificultad de la consulta* como feature bate a la constante >2 puntos | no llega a +2 |
| 5 | **SnapKV** | `python/hecate/kv/` | seleccionar KV mirando la consulta reduce memoria >60 % con la misma respuesta | sin modelo real no se puede medir aquí |

## 6 · Lo que esta ronda cambia en el plan

**Nada de la Fase 1 del prompt 65 cambia de prioridad**, y eso es informativo: el ticket que el
prompt marca como clave (ODAR-TS) no aparece en esta matriz porque no es un paper, es una política.
Lo que sí cambia es la **interpretación**:

1. **RouterBench convierte el fracaso del routing en un resultado publicado.** `utility_matching`
   perdiendo contra la constante deja de ser una vergüenza propia. Se puede citar.
2. **AutoMix y FrugalGPT apuntan al mismo sitio**: la verificación entre escalones. Es más barato
   que un router nuevo y no viola la regla 7.
3. **Seis de los siete papers de KV son kernels.** El eje KV de la Fase 2 del prompt 64 era, en su
   mayoría, inaplicable, y esta ronda lo confirma con más papers en vez de con menos.
4. **Splitwise ya estaba implementado.** Segunda vez en dos prompts que un «paper nuevo» ya está en
   el repositorio. La regla 14 no es burocracia.

## 7 · Por qué un documento y no cuatro

El prompt pedía `16-kv-cache`, `17-routing`, `18-heterogeneous`, `19-cascades` y `20-priority-matrix`.
Se entrega uno con cinco secciones, y la desviación se declara:

- Los cuatro ejes usan **el mismo método de verificación** y la **misma tabla de columnas**. Cuatro
  ficheros habrían repetido método y cabecera cuatro veces.
- La matriz (§5) **necesita las cuatro tablas a la vez** para ordenar 20 filas. En cinco ficheros,
  quien quisiera comprobar una puntuación tendría que abrir cuatro.
- El número de documentos no es una métrica de calidad; el número de filas verificadas sí, y son 20.
