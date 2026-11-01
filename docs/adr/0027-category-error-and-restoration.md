# ADR 0027 · Error de categoría en la medición, y restauración del ADR 0026

> **Nota de coherencia (v3.9.0)**
> Este documento cita cifras medidas con el juez anterior (ADR 0033), que premiaba la
> longitud: un loro que repite el enunciado ganaba a la respuesta correcta en 140 de 140
> tareas. El ADR 0035 revisa el diagnóstico. **La cifra se conserva como se publicó** —no se
> borra— pero está superada en:
>
> - la **cobertura de +17 tareas** (12,1 %). Con el juez nuevo son **+3 tareas (2,1 %)**; ver `docs/benchmarks/emergence-four-metrics-v4.md`.
> - la **«célula débil»** (`smollm2-135m` nunca elegida). Con el juez nuevo **ninguna célula es débil**, aunque su nota media (0,2860) sigue siendo la peor; ver `docs/benchmarks/emergence-four-metrics-v4.md`.
>
> `docs/adr/0027-category-error-and-restoration.md`


- **Estado:** aceptado. Restaura la ontología del [ADR 0026](0026-pluricellular-ontology.md) y
  **enmienda su condición de reapertura**.
- **Fecha:** 2026-10-31
- **Fase:** prompt 50, posterior a `v3.5.0`
- **Supera a:** [ADR 0026.ter](0026-ter-third-and-final-measurement.md) (que declaró la reversión)
- **No reabre:** el cierre de la NCM como generador ([ADR 0025](0025-ncm-final-decision.md)). Lo que
  se revisa del 0025 es sólo su frase de identidad, que el 0026 ya había sustituido.

## Contexto

Tres mediciones (prompts 47, 48 y 49) compararon el organismo con una célula sola usando **la
puntuación media sobre 140 tareas fijas**, y el prompt 49 revirtió la ontología porque el número salió
por debajo de la mejor célula.

### La premisa del encargo que era falsa, y hay que decirla primero

El prompt 50 afirma que el criterio `conjunto > mejor célula` viene del ADR 0025 y que aplicarlo fue
«una regla mecánica mal escrita». **La primera parte es falsa y está comprobada**: el criterio es del
propio ADR 0026. Su §Decisión punto 4 dice, literalmente:

> «la comparación `conjunto con órganos > mejor célula` en calidad **o** igual calidad con menos de la
> mitad del coste»

y su §Condición de reapertura lo repite: se revierte «si la comparación de
`docs/benchmarks/emergence.md` sigue sin dar `conjunto > mejor célula` en calidad». El ADR 0025 no
menciona emergencia en ningún momento. Atribuirle el criterio al 0025 habría sido una corrección
escrita sobre un hecho falso, y este repositorio no hace eso ni cuando el hecho falso favorece su
propia tesis.

### Lo que sí es cierto: el ADR 0026 se contradice a sí mismo

En su §Contexto, el ADR 0026 diagnostica el error con precisión:

> «El síntoma que lo delató está en cómo se justificó cada ticket de la ronda anterior: **todos** se
> midieron con un benchmark de enrutado (arrepentimiento, calidad por coste). Cuando la única métrica
> que se mide es la del router, todo acaba pareciendo un router. No fue un error de ejecución: fue la
> ontología filtrándose al criterio de aceptación.»

Y a continuación escribe **exactamente esa métrica** como condición de reapertura: `calidad`, medida
por un banco de enrutado. El ADR contiene el diagnóstico del error que su propia cláusula comete.

### Las cuatro afirmaciones del ADR 0026 que `mean_score` no puede ver

El ADR 0026 no promete cuatro propiedades en prosa; promete cuatro cosas y luego las reduce a un
número. `mean_score` no ve ninguna de las cuatro:

| Propiedad que el ADR 0026 promete | Qué mide `mean_score` | Por qué no la ve |
| --- | --- | --- |
| Cobertura: el conjunto resuelve lo que ninguna célula sola | media aritmética | un conjunto que cubre 17 tareas más y falla en otras puntúa **menos** |
| Redundancia: si una célula cae, el organismo sigue | nada | el banco fijo no quita células |
| Contribución de una célula débil | media aritmética | una célula que arrastra la media puede ser necesaria en una tarea |
| Especialización: se elige la célula mejor **para esa tarea** | media aritmética | la media premia al «bueno en todo», que es lo contrario |

### Segunda señal de fragilidad, independiente del instrumento

El signo del resultado **cambia al añadir una célula**: con cinco células el organismo ganaba por
+0,0179; con seis perdía por −0,0024. Una conclusión que se invierte al añadir un elemento no es una
propiedad del sistema. El propio ADR 0026.ter lo reconoció por escrito y aun así revirtió, lo cual fue
un error de método: si el resultado no es robusto, no puede sostener una reversión.

## Decisión

### 1. Se restaura la ontología del ADR 0026

**HECATE es un organismo pluricelular de IAs locales.** El producto no es el router; el router es un
órgano del tejido. La NCM sigue cerrada como compresor y este ADR no la reabre.

La razón no es que «el número fuera injusto». Es que **el número no respondía a la pregunta**: medía
una propiedad (puntuación media) distinta de las cuatro que la decisión necesitaba.

### 2. Se enmienda la condición de reapertura, y esto es lo que impide repetir el error

La condición del ADR 0026 queda **sustituida** por esta:

> El ADR 0026 se revierte sólo si **fallan las cuatro métricas emergentes** definidas en
> [`docs/benchmarks/emergence-four-metrics.md`](../benchmarks/emergence-four-metrics.md) —cobertura,
> redundancia, contribución de la célula débil y especialización— **y** el fallo es robusto en al menos
> tres configuraciones distintas de células.
>
> `mean_score` contra la mejor célula **no es criterio suficiente** para revertir, y no se admite como
> prueba única. Sigue siendo un dato que hay que publicar; deja de ser el tribunal.

Los cuatro criterios concretos y sus umbrales están en el documento de métricas y en el instrumento
`crates/core/hecate-node/tests/four_metrics.rs`. Son estos, y se fijaron **antes** de medir:

| Métrica | Criterio de aceptación |
| --- | --- |
| Cobertura | la unión resuelve **≥5** tareas más que la mejor célula sola |
| Redundancia | **≥4 de 6** células se pueden quitar con ≤5 % de caída de nota **y** todas conservan ≥90 % de las tareas resueltas |
| Célula débil | **≥1** tarea donde incluirla gana y excluirla pierde |
| Especialización | la utilidad acierta **≥70 %** donde hay mejor clara, y supera a la carencia en **≥15 puntos** |

### 3. Lo que se mide, medido

Resultado completo en [`emergence-four-metrics.md`](../benchmarks/emergence-four-metrics.md). Resumen:

| Métrica | Resultado | Criterio | ¿Cumple? |
| --- | --- | --- | --- |
| **Cobertura** | unión 78 tareas, mejor célula 61 → **+17** (12,1 %) | ≥5 | **SÍ** |
| **Redundancia** | 4 de 6 células con ≤5 % de caída; 4 de 6 conservan ≥90 % | ambas | **Parcial** |
| **Célula débil** | `smollm2-135m` nunca se elige: Δ nota **+0,0000**, 0 tareas propias | ≥1 | **NO** |
| **Especialización** | utilidad **15,0 %**, carencia 20,0 % — **por debajo del azar (16,7 %)** | ≥70 % y +15 pts | **NO** |

**Una de las cuatro propiedades queda demostrada, una a medias y dos no.** Ése es el resultado, y es el
que va al ADR: el organismo **está parcialmente demostrado por cobertura**, y las otras dos métricas
señalan defectos concretos, no ausencia de organismo.

### 4. El hallazgo que ninguna medición anterior podía ver

El conjunto **puede** resolver 78 tareas, pero el organismo **resuelve 54**. La diferencia —**24
tareas**— es lo que se pierde porque el router elige mal. Es decir:

```text
cobertura del tejido (unión de células)     78 tareas
lo que el enrutado aprovecha                54 tareas
-----------------------------------------   ---------
perdido por elegir mal                      24 tareas
```

El cuello de botella **no es el conjunto de células**: es la política de reparto. Con la métrica
anterior esto era invisible, porque `mean_score` mezclaba «no tengo la célula» con «tengo la célula y
elijo otra». Ahora se ve, y es accionable.

## Consecuencias

- **No se revierte ni una línea de código** de los prompts 47, 48 y 49. `CalibradorIsotonico`,
  `PoliticaDeReparto`, `UtilityMatching`, `CascadaConformal`, `CascadaCalibrada`, `RouterSLM`,
  `CellHealth`, `TissueTopology`, `DimensionPosteriors` y `ExpertProfile` se quedan. Lo que se retira
  es **la afirmación de reversión**, no el trabajo.
- **`docs/benchmarks/emergence-v3.md` y `docs/adr/0026-ter-…` no se borran.** Se marcan como superados.
  Borrar una medición negativa convertiría el historial en publicidad.
- **El trabajo que queda abierto, y es el importante:** la especialización al 15 % significa que el
  reparto no tiene información por tarea. `Requisitos::estimar` deduce dimensiones de las palabras del
  enunciado, y los perfiles son constantes por célula; con eso no se puede elegir la mejor célula de
  cada tarea. Es el siguiente órgano que hay que construir, y ahora hay un número que lo mide.
- **Ningún ticket futuro puede declarar emergencia con `mean_score`.** Se exige la tabla de las cuatro
  métricas.

## Lo que este ADR NO afirma

- **No afirma que el organismo supere a la mejor célula en puntuación media.** No lo hace: 0,5833
  contra 0,5857. Eso sigue siendo cierto y sigue publicado.
- **No afirma que las dos métricas fallidas sean un artefacto del banco.** La especialización al 15 %
  es peor que el azar y eso apunta a la política, no al banco; pero no se ha probado con otro banco.
- **No afirma que la célula débil sirva.** Medido: no se elige nunca. Su papel es redundancia, no
  emergencia, y así queda escrito en su documento.

## Referencias

- [`docs/benchmarks/emergence-four-metrics.md`](../benchmarks/emergence-four-metrics.md) — la tabla
- [`docs/audit/category-error.md`](../audit/category-error.md) — el incidente, para que no se repita
- [`docs/benchmarks/coverage.md`](../benchmarks/coverage.md) · [`redundancy.md`](../benchmarks/redundancy.md)
  · [`weak-contribution.md`](../benchmarks/weak-contribution.md) · [`specialization.md`](../benchmarks/specialization.md)
- [ADR 0026](0026-pluricellular-ontology.md) · [ADR 0026.bis](0026-bis-pluricellular-ontology-v2.md)
  · [ADR 0026.ter](0026-ter-third-and-final-measurement.md)
- [ADR 0025](0025-ncm-final-decision.md) — la NCM como compresor, que **no** se reabre
