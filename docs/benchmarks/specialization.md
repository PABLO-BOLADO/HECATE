# Especialización: el reparto no sabe qué célula es mejor en cada tarea

> Métrica 4 del [ADR 0027](../adr/0027-category-error-and-restoration.md). Instrumento:
> `crates/core/hecate-node/tests/four_metrics.rs` (`metrica_4_especializacion`). Datos:
> `examples/emergence-raw-v2.json`, 140 tareas × 6 células.

## El resultado

Se consideran las **40 tareas con mejor clara**: aquellas donde la célula que más puntúa saca al menos
**0,1** de ventaja sobre la segunda. Donde todas empatan no hay nada que decidir, y contarlas
inflaría cualquier porcentaje.

| política | aciertos | de | % |
| --- | --- | --- | --- |
| **utilidad** (`UtilityConfig::POR_OMISION`) | 6 | 40 | **15,0 %** |
| **carencia** (`shortfall_matching`) | 8 | 40 | **20,0 %** |
| *línea base*: siempre `llama-3.2-3b` | 15 | 40 | **37,5 %** |
| *línea base*: elegir al azar entre seis | — | — | 16,7 % |

| criterio del ticket | resultado |
| --- | --- |
| utilidad ≥70 % donde hay mejor clara | **NO CUMPLE** (15,0 %) |
| utilidad ≥15 puntos por encima de la carencia | **NO CUMPLE** (−5,0 puntos: es **peor**) |

## Cómo se lee esto, sin suavizarlo

Tres frases, y las tres son incómodas:

1. **El reparto elige la mejor célula de la tarea 6 veces de 40.** El ADR 0026 promete elegir la célula
   mejor **para cada tarea**; lo consigue en el 15 % de los casos en que esa célula existe y destaca.
2. **Es peor que el azar.** 15,0 % contra 16,7 %. Elegir una célula al azar entre las seis habría
   acertado **más** veces que aplicar `utility_matching`.
3. **Es mucho peor que no decidir.** Usar siempre `llama-3.2-3b` acierta el **37,5 %**, es decir
   **22,5 puntos más**. La política de especialización, tal como está, **resta**.

El punto 3 explica retroactivamente las tres mediciones anteriores: el organismo nunca superó de forma
estable a la mejor célula porque **el órgano que debía especializarlo elige peor que una constante**.

## Por qué pasa, y es un defecto de información, no de código

La cadena de decisión es ésta:

```text
enunciado ──> Requisitos::estimar()  ──> dimensiones exigidas (p. ej. razonamiento ≥ 0,40)
                                          │
perfil de la célula ─────────────────────>│──> utility_matching ──> célula elegida
   (cuatro constantes por célula)         │
```

Las dos entradas son **pobres en información por tarea**:

- `Requisitos::estimar` deduce las dimensiones del **vocabulario del enunciado**. Una tarea de
  matemáticas se marca como razonamiento porque dice «calcula», no porque la célula vaya a resolverla.
- El **perfil de cada célula son cuatro constantes**, medidas una vez sobre 20 tareas por dimensión.
  No varía por tarea.

Con eso, la elección depende sólo de en qué dimensión cae el enunciado. Con 6 células y 4 dimensiones,
la resolución del reparto es de **cuatro** valores posibles, no de cuarenta decisiones distintas. Un
acierto del 15 % sobre 40 tareas significa que la política está prácticamente ignorando la tarea.

Nada de esto es un error de implementación: `utility_matching` hace exactamente lo que dice su
documentación. Lo que falla es que **lo que dice no basta para especializar**.

## El hallazgo que cierra el círculo

Juntando esta métrica con [`coverage.md`](coverage.md):

```text
el tejido PUEDE resolver         78 tareas   (unión de las seis células)
el enrutado resuelve              54 tareas
                              -------------
se pierden por elegir mal         24 tareas
```

**El cuello de botella no es el conjunto de células: es la política de reparto.** Hay 24 tareas que el
organismo podría resolver porque tiene la célula capaz de hacerlo, y no las resuelve porque elige otra.

Esto era **invisible** con `mean_score`: la media mezcla «no tengo la célula» con «tengo la célula y
elijo otra», y son problemas con soluciones opuestas. Uno se arregla añadiendo células; el otro,
midiendo por tarea.

## Qué haría falta para arreglarlo

No es objeto de este ADR, pero la medida señala el camino:

- **Perfil por tarea, no por célula.** Hoy la calidad es una constante por dimensión; haría falta una
  estimación que dependa del enunciado concreto —el `RouterSLM` y `DimensionPosteriors` son el sitio
  donde eso viviría.
- **Aprender del resultado.** Después de cada tarea se conoce la nota; hoy esa observación no se usa
  para elegir la siguiente. `PeerReliability::registrar_calidad_con_prompt` ya existe y no está en el
  camino del reparto.
- **Un juez que puntúe antes de responder**, que es lo que este repositorio no tiene y lo que
  `skill_moe_forward` declara como su límite.

Ninguna de las tres es nueva ni se inventa aquí: las tres están en el código y ninguna está conectada
al reparto.

## Lo que esto demuestra y lo que no

**Demuestra** que la propiedad de especialización **no se cumple**, con un margen grande y contra dos
líneas base independientes, y que el reparto es hoy **peor que una constante**.

**No demuestra** que la especialización sea imposible: demuestra que con un perfil constante por célula
y una deducción de requisitos por palabras, no se puede. Es un resultado sobre el instrumento de
decisión, y por eso es accionable.

## Reproducir

```bash
cargo test -p hecate_node --test four_metrics metrica_4 -- --nocapture
```
