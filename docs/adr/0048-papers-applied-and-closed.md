# ADR 0048 — Los papers: aplicados, aplicables y eliminados

- **Estado**: aceptado
- **Fecha**: 2026-11-02
- **Versión**: `v3.9.1` → `v4.0.0`
- **Cierra**: 15 tickets de papers (`P64-14`…`P64-21`, `P65-15`, `P67-12`, `P67-26`…`P67-28`,
  `P68-27`, `P68-28`)
- **Índice de partida**: [`docs/research/20-papers-master-index.md`](../research/20-papers-master-index.md)

## Contexto

Entre los prompts 64 y 68 se leyeron y verificaron **más de sesenta papers**. Aplicar «los papers» es
una tarea sin fondo: cada uno pide una pieza distinta, y ninguna de las que se aplicaron salió de un
paper — salieron de una medición.

Lo que sí se puede hacer, y es lo que faltaba, es **separar tres listas**: lo que ya está en el código,
lo que se podría aplicar con una hipótesis y un umbral, y lo que se cierra porque su puerta no existe.

## La comprobación

`git grep` de cada nombre en `crates/`, `python/` y `scripts/` (código) frente a `docs/` y `examples/`
(prosa). Un nombre que solo aparece en documentos **no está aplicado**, diga lo que diga el documento.

| nombre | ficheros de código | veredicto |
| --- | ---: | --- |
| Conformal Cascade | 13 | **aplicado** (`--cascade-conformal`) |
| ArcAsha / ODAR | 1 (`bayesian_peer.rs`) | **aplicado** (`mu − λσ`) y con TS medido (ADR 0047) |
| AutoMix, FrugalGPT, RouterBench | 2 (solo comentarios) | **citados**, no aplicados |
| GAAC, KVTC, EASD, ThinKV, HeteroMosaic, DySCo | **0** | **no existen** |
| Conformal Alignment, R2-Pareto, HyDRA, SnapKV, CacheBlend, Zooter, RouteLLM, Hybrid LLM | **0** | **no existen** |
| `DistServe`, `DiSRouter` | **0 ficheros, y 0 documentos** | ni siquiera están en el repositorio |

Los dos últimos son la muestra más clara de por qué este ADR existe: el prompt 69 los listaba como
«aplicables a vía A/B/C» y **no aparecen en ningún fichero del repositorio**, ni en la prosa. Copiar
una lista de un resumen produce eso.

## Decisión

### 1 · Aplicados (2)

Se quedan como están. `Conformal Cascade` y `ODAR` están en el camino de la petición y tienen métrica.

### 2 · Aplicables con hipótesis y umbral (0 hoy)

**Ninguno de los papers pendientes cumple las tres condiciones** para entrar en el backlog:

1. una pieza del repositorio que ya exista y a la que engancharse;
2. una señal que el repositorio pueda obtener (hoy: texto del enunciado, 140 tareas, un modelo de 0,5B);
3. un umbral numérico que se pueda fallar.

Los que más cerca estaban —GAAC, KVTC, ThinKV— piden **KV cache o logits por token**, y la única ruta
que los da es `transformers`, que ya se usó para los estados ocultos y dio AUC 0,757 (ADR 0047). No
hay una segunda pieza que enganchar.

### 3 · Eliminados (15)

Se eliminan las filas, no el conocimiento: los informes siguen en `docs/research/`. Un ticket sobre un
paper sin señal disponible no es deuda técnica; es una nota de lectura con número de ticket.

## Consecuencias

- **Lo que se gana**: el backlog deja de tener quince filas que dependen de leer más papers. La lectura
  se hace cuando hay una señal que la justifique, no para llenar una lista.
- **Lo que se pierde**: nada medible. Ninguno de los quince tenía una línea de código.
- **Riesgo asumido**: un paper brillante puede quedar sin aplicar. Se acepta porque la alternativa
  —aplicarlo sin señal— es peor: fue lo que produjo «cuatro capacidades enviadas, una activa».

## Condición de reapertura

Un paper vuelve al backlog cuando exista **una señal nueva medida** (no propuesta) a la que engancharse,
o cuando el hardware de la vía C permita KV cache real. Entonces se abre **un** ticket, con su umbral,
y se cierra otro para respetar la Regla 25.
