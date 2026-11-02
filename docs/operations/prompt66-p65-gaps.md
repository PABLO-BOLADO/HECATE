# Prompt 66 · T2 — Auditoría de los tickets abiertos del prompt 65

> El prompt 66 pide, antes de empezar, saber **qué falta de verdad**. No «qué dice el documento del
> prompt 65», sino qué hay en el árbol. Todo lo de abajo sale de `git grep` sobre `HEAD`, no de la
> memoria de la sesión.

## 1 · El método

Para cada ticket abierto se comprueba lo mismo, en este orden:

1. **¿existe código?** `git grep` del identificador exacto, en `crates/`, `python/` y `scripts/`.
2. **¿existe un test que lo mida?** `git grep` del nombre de la métrica.
3. **¿está en el camino de la petición?** cadena de llamadas desde `ingress.rs`, no desde el test.
4. **¿se publica?** si el número no sale en `/v1/metrics` ni en un documento, no cuenta.

El paso 3 es el que la regla 8 exige y el que se saltó entre los prompts 61 y 62: cuatro capacidades
«enviadas», una en el camino, la barra sin moverse.

## 2 · La tabla

| ticket | ¿existe código? | ¿existe test? | ¿en el camino? | veredicto |
| --- | --- | --- | --- | --- |
| **T2** Conformal Alignment | **no** — 0 coincidencias | no | — | **no existe** |
| **T3** ODAR-TS | sí, y **más de lo que pedía** | sí, 26 tests | sí | **hecho** (ver §3) |
| **T4** R2-Pareto | **no** — 0 coincidencias | no | — | **no existe** |
| **T5** HyDRA: dificultad como *feature* | **a medias** | no | no | **a medias** (ver §4) |
| **T6** Early Exit | **no** — 0 coincidencias | no | — | **no existe** |
| **T7** métrica organismo-vs-célula | **no existía** | — | — | **hecho ahora**, `metrica_27_tesis` |
| **T13–T15** híbridos | **no** — sólo `tests/hybrid.rs`, ajeno | no | — | **no existen** |

### Evidencia literal

```console
$ git grep -nI -E "conformal_alignment|ConformalAlignment|alineamiento_conformal" -- .
(0 coincidencias)

$ git grep -nI -E "salida_temprana|early_exit|EarlyExit" -- .
(0 coincidencias)

$ git grep -nI "MultiDimensionalProfile" -- .
docs/research/14-deep-research-2027-Q1.md:140:  | `2603.04445` survey | taxonomía de routing ...
docs/research/16-deep-research-2024-2025.md:152: | 4 | **Hybrid LLM** | `MultiDimensionalProfile` | ...
```

Las dos únicas apariciones de `MultiDimensionalProfile` son **documentos que lo proponen**. El tipo
no existe en el código. Eso importa para T5, y se explica en §4.

## 3 · T3 no está a medias: está de más

El prompt 65 decía que T3 (ODAR-TS) era «el ticket clave» y daba por hecho que ODAR no estaba
activo. El `git grep` del prompt 65 lo desmintió: `ODAR` **es** `mu - lambdasigma`, y `calidad_ajustada_de`
lo aplica en producción desde `v3.6.2`.

Lo que sí faltaba era **Thompson Sampling**, y se implementó con su medición:

| pieza | dónde |
| --- | --- |
| `Posterior::muestra` (Box–Muller sobre `GeneradorLineal`) | `crates/core/mesh-router/src/bayesian_peer.rs` |
| `PoliticaDeOrden { Odar, Thompson }` | `crates/core/hecate-node/src/ingress.rs` |
| `--routing-policy` | `crates/core/hecate-node/src/main.rs` |
| `routing_policy` en `/v1/metrics` | `metricas_propias()` |
| 4 tests estadísticos + 4 del camino | `bayesian_peer.rs`, `ingress.rs` |

**Pero el efecto sobre el score no se ha medido**, y hay que decirlo: la única métrica que lo mediría
es `metrica_27_tesis`, y su resultado (§5) hace la pregunta menos interesante, no más.

## 4 · T5 está a medias por una razón concreta

`perplejidad_ncm` **sí existe** y **sí está medida**:

```console
$ git grep -nI "perplejidad_ncm" -- .
python/hecate/ncm_entropy/difficulty.py:5:  `perplejidad_ncm(enunciado)` mide cuánto se sorprende la NCM del texto.
examples/ncm-surprise.json:11:    "perplejidad_ncm": 0.4990661963062876,
scripts/measure-ncm-surprise.py:229:  "perplejidad_ncm": auc_perplex,
```

Lo que no existe es su sitio como *feature* del perfil, y el ticket lo nombró mal: pedía añadirla a
`MultiDimensionalProfile`, un tipo que no está en el código. El tipo real es
`mesh_router::expert_profile::ExpertProfile`:

```rust
pub struct ExpertProfile {
    pub dimensiones: BTreeMap<Dimension, f32>,   // 4 dimensiones, TODAS
    pub latencia_p50_ms: f64,
    pub vram_gb: f32,
}
```

Y no es un renombrado: `Dimension::TODAS: [Self; 4]` alimenta el constructor, el informe, el hash del
perfil y `scripts/measure-expert-profiles.py`. Añadir una quinta dimensión obliga a:

- tocar `Dimension::TODAS` (el orden es parte del hash);
- regenerar `examples/expert-profiles-v3.json` con una tanda de tareas con referencia;
- **y volver a medir el perfil de las 6 células**, porque un perfil con una columna nueva no es
  comparable con el viejo.

`ExpertProfile` lleva `#[serde(deny_unknown_fields)]`: un JSON con `dificultad_estimada` y sin el
enum extendido **falla al deserializar**, no se ignora en silencio. Eso está bien —es un fallo ruidoso
en vez de un cero invisible— pero significa que T5 no es «añadir un campo», es «volver a medir».

No se hace en este prompt porque el prompt 66 no pide capacidades nuevas: pide **probar o matar la
tesis**. Y la tesis se prueba con `metrica_27_tesis`, que no necesita la quinta dimensión.

## 5 · T7 era el único ticket que importaba, y ya está

`metrica_27_tesis` no existía. Ahora existe, y su resultado es el de
[`docs/benchmarks/thesis-v39.md`](../benchmarks/thesis-v39.md):

```
politica                             score   tokens   p50_ms   D_const    desv
constante                           0.5645     11.8   2859.1   +0.0000      0
odar (mu-1sigma, ciego a la tarea)  0.5645     11.8   2859.1   +0.0000      0
organismo (utility_matching)        0.5282     15.5   2602.8   -0.0363     60
oraculo                             0.6154     16.5   2140.8   +0.0509     75

VEREDICTO: FALSADA
```

**ODAR elige la misma célula en las 140 tareas.** La política de producción es una constante. Ese es
el hallazgo que cambia el plan, y ninguno de los tickets T2, T4, T6 o T13–T15 lo habría encontrado:
los cuatro construyen routers nuevos, y el problema no es que falte un router.

## 6 · Lo que esta auditoría dice del enunciado del prompt 66

El prompt 66 no afirma cifras concretas sobre los tickets 2–7 del prompt 65, así que no hay premisa
falsa que corregir. Sí hereda una **prioridad** equivocada: de los 16 tickets del prompt 65, doce
construyen capacidad nueva y uno mide. El que mide es el que ha movido el plan.

De ahí la regla que este documento deja escrita, y que vale más que la tabla:

> Un ticket que **añade** un mecanismo sin una línea en `metrica_27_tesis` no cambia lo que el
> binario responde. Antes de abrir el siguiente router, se mira si la tabla de §5 se movió.

## 7 · Lo que NO se ha verificado

- **No se ha auditado el ticket 1 del prompt 65** (el baseline), porque su salida está en
  `prompt65-baseline.md` y se reproduce con `bash scripts/verify.sh`.
- **No se ha comprobado que los tickets 8–12 del prompt 65** existan o no: no los he buscado por
  nombre porque el enunciado de este prompt no los enumera, y adivinar identificadores es cómo se
  acaba documentando un módulo que nadie escribió.
- **No se ha medido el efecto de Thompson Sampling sobre el score.** Requiere un camino que la
  métrica de la tesis no cubre (necesita observaciones por peer que el volcado no tiene).
