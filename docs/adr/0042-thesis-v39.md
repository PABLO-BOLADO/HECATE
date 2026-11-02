# ADR 0042 — La tesis se falsa con una medición, y la línea de enrutado se cierra

- **Estado**: aceptado
- **Fecha**: 2026-11-02
- **Versión**: `v3.9.0-rc2`
- **Sustituye a**: la condición de reapertura del [ADR 0026](0026-pluricellular-ontology.md) en su
  forma actual, que se cumple en un sentido y no en el que la decisión le daba valor
- **Instrumento**: `crates/core/hecate-node/tests/four_metrics.rs::metrica_27_tesis`
- **Medición completa**: [`docs/benchmarks/thesis-v39.md`](../benchmarks/thesis-v39.md)

## Contexto

El proyecto entero se apoya en una frase:

> el organismo supera a su mejor célula

Se llevaba cuatro prompts midiéndola por partes. `metrica_23` mide la especialización, `metrica_26` el
margen del oráculo, `metrica_8` la política por confianza, `metrica_24` la activación del juez. Las
cuatro son honestas y ninguna responde a la pregunta, porque **ninguna compara lo que el organismo
entrega contra lo que entrega la constante al mismo coste**.

Ese hueco permitía dos lecturas incompatibles de las mismas cifras:

- «el organismo empata, y con margen de mejora» (mirando el `+0,0509` del oráculo);
- «el organismo pierde» (mirando el `0,5282` de `utility_matching` contra `0,5645`).

Las dos se publicaron, en documentos distintos, sin que ninguna fuera falsa. Ése es el defecto: un
proyecto que no puede decidir si su tesis está viva o muerta no tiene una tesis, tiene un tema.

## Decisión

**Una sola métrica decide, y decide con las tres condiciones a la vez:**

```text
score(organismo)  >  score(constante)
tokens(organismo) <=  tokens(constante)
p50(organismo)    <=  p50(constante)
```

Se implementa en `metrica_27_tesis` y se ejecuta sin llamar a ningún modelo: 840 respuestas reales ya
medidas, 140 tareas, 6 células, juez `EmbeddingJudge`.

### El resultado

```
politica                             score   tokens   p50_ms   desvios
constante                           0.5645     11.8   2859.1        0
odar (mu-1sigma, ciego a la tarea)  0.5645     11.8   2859.1        0
organismo (utility_matching)        0.5282     15.5   2602.8       60
oraculo                             0.6154     16.5   2140.8       75

VEREDICTO: FALSADA
```

Tres hechos, y el tercero es el que cierra la línea:

1. `utility_matching`, la única política que discrimina por tarea, **pierde 6,4 %** y paga **32 % más
   de tokens**.
2. El margen existe: **+0,0509**. No es un tejido sin diversidad — cinco células no constantes ganan
   74 de las 140 tareas.
3. **`ODAR` elige la misma célula en las 140 tareas.** La política que corre en producción no es un
   router: es una constante con otro nombre.

## Por qué esto no es «el organismo no funciona»

Es la parte que se suele saltar, así que se escribe como tabla:

| afirmación | estado |
| --- | --- |
| enrutar por perfil de tarea con células estáticas gana a la constante | **falsada** |
| la política de producción discrimina por tarea | **falsada** (0 desvíos en 140) |
| el tejido no tiene diversidad | **falsa** (+0,0509 de margen) |
| toda política de enrutado posible es inútil | **no medida** |
| el organismo nunca podrá superar a su célula | **no medida** |

Lo falsado es **una familia de políticas**: las que ordenan con una señal disponible *antes* de ver la
respuesta. El margen está ahí y no se alcanza, lo que dice que la señal que falta **no es más
calibración** — es información sobre el acierto. Reordenar lo que ya se sabe no la produce.

RouterBench (`2403.12031`) llega al mismo sitio por otro camino: los routers entrenados baten a la
constante en sus bancos, pero el margen se estrecha mucho al controlar el coste, y varios routers
publicados pierden contra un baseline trivial al normalizar el presupuesto.

## Consecuencias

1. **La línea de enrutado se cierra.** No se abren routers nuevos. Los tickets T2 (Conformal
   Alignment), T4 (R2-Pareto), T6 (Early Exit) y T13–T15 (híbridos) del prompt 65 **no se
   implementan**: los cuatro construyen routers, y el problema no es que falte un router.
2. **Thompson Sampling se queda implementado y apagado por omisión.** Es correcto, tiene 26 tests y
   `--routing-policy thompson` lo enciende. Pero **su efecto sobre el score no se ha medido**, y no se
   va a presentar como una mejora. Se conserva porque el mecanismo estocástico sirve para lo que viene
   en el punto 3.
3. **La condición de reapertura, escrita y comprobable.** La línea se reabre sólo si aparece **una
   señal por tarea que exista antes de la respuesta**. Candidatas con literatura detrás, ninguna
   medida aquí: dificultad estimada por perplejidad de la NCM (`docs/benchmarks/ncm-surprise-router.md`)
   o la confianza del propio modelo. Con la primera que se mida, `metrica_27_tesis` es el árbitro.
4. **El porcentaje baja y se publica.** 37,56 → **37,06**: el ítem de routing pasa de 15 % a 10 %, por
   la regla 11. Medio punto de bajada por enterarse de que la política de producción es una constante
   es el mejor cambio del prompt.
5. **Lo que sí funciona se queda, con su número.** El juez activo (**+0,1068 puntos, -51,3 % de
   tokens**, p50 4911→2859 ms), la NCM (**2,717 bits/byte** frente a 3,493 de bz2 sobre los 16
   documentos de `examples/ncm-test-manifest.txt`) y la cascada conformal.

## Alternativas descartadas

| alternativa | por qué no |
| --- | --- |
| Seguir sin medir y abrir los tickets pendientes | Los cuatro construyen routers; el problema no es que falte un router |
| Publicar «empata» y no cerrar nada | Un empate sin coste medido no distingue «no gana» de «gana y no lo vemos» |
| Declarar la tesis muerta para todo el proyecto | Falsa lo que no se ha medido: el margen existe y las señales candidatas no se han probado |
| Añadir la quinta dimensión al perfil (T5) antes de medir | Cambiar el instrumento antes de leer el resultado es cómo se acaba midiendo lo que conviene |

## Cómo se verifica

```bash
CARGO_TARGET_DIR=… cargo test -p hecate_node --test four_metrics metrica_27_tesis -- --nocapture
```

El test exige cuatro cosas que **sí** pueden fallar:

```rust
assert!(oraculo.score >= politica_constante.score);
assert!(organismo.desvios > 0);
assert_eq!(odar.desvios, 0);
assert_eq!(odar.score, politica_constante.score);
```

La segunda impide el verde vacío —una política que elige siempre la constante compararía nada— y la
tercera fija el hallazgo como invariante: el día que alguien le dé señal por tarea a `ODAR`, el test
fallará antes de que la documentación se quede atrás.

No hay aserción sobre el veredicto. **Un fracaso no es un fallo del código**, y un test que falla
cuando la ciencia avanza hacia atrás es un test que alguien acabará borrando.
