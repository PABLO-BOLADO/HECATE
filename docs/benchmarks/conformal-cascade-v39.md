# Conformal Cascade en el camino de la petición

> Ticket 7 del prompt 64. **No implementa el paper: conecta lo que llevaba tres releases escrito y
> desconectado.** Es la diferencia entre un módulo que existe y uno que cambia la respuesta del
> binario, y esa diferencia es la regla 8.

- **Fecha:** 2026-11-01
- **Paper:** Conformal Cascade, `arXiv:2607.25018`
- **Estado:** activo por opt-in (`--cascade-conformal <alpha>`)
- **Ficheros:** `crates/core/hecate-node/src/ingress.rs` (conexión), `crates/core/mesh-router/src/conformal_cascade.rs` (lógica, ya existía)

---

## 1 · Lo que había antes de este ticket

`conformal_cascade.rs` tiene 27 357 bytes y lo creó el commit `bad0056` en la `v3.6.2`. Contiene
`CascadaConformal`, `CascadaCalibrada`, `CascadaClopperPearson` y `repartir_en_cascada`. Está
probado: `conformal_cascade/tests.rs` lo ejercita con siete casos.

Y no lo usaba nadie. Lo decía el propio repositorio, en `docs/benchmarks/conformal-cascade.md:219`:

> - **No está conectado al camino de datos.** `repartir_en_cascada` existe y se prueba; nada en…

```console
$ git grep -E "repartir_en_cascada|CascadaConformal" -- crates/core/hecate-node/src/ingress.rs
(vacío antes de este ticket)
```

## 2 · Lo que se ha conectado

El registro de expertos (`build_registry`) asigna a cada par su calidad con
`handle.with_quality(...)`. Esa llamada es el único punto donde la calidad de un par remoto entra
en una decisión de enrutado. Ahora pasa por un método nuevo:

```rust
// antes
if let Some(calidad) = self.calidad_ajustada_por_salud(&node.node_id) { ... }

// ahora
if let Some(calidad) = self.calidad_para_el_registro(&node.node_id) { ... }
```

`calidad_para_el_registro` hace lo mismo que antes **cuando no hay `alpha` configurado**, y cuando
lo hay aplica el umbral calibrado:

| paso | qué hace |
| --- | --- |
| 1 | calcula `calidad_ajustada_por_salud` (idéntico a antes) |
| 2 | si `cascade_conformal` es `None`, devuelve ese valor y termina |
| 3 | si no, calibra `CascadaConformal` con las calidades observadas y obtiene el umbral |
| 4 | si el umbral dejaría **cero** células, no filtra (salvaguarda) |
| 5 | si la calidad del par no llega al umbral, devuelve `None` → el par no entra y el router escala |

## 3 · Los tres fallos que encontró el camino

Este apartado existe porque los tres aparecieron **mientras se conectaba**, no antes, y ninguno se
habría visto sin escribir el test.

### 3.1 · Se calibraba con una escala y se comparaba con otra

La primera versión calibraba el umbral con `calidad_relativa` (la EWMA que se publica en `/health`)
y comparaba contra `calidad_ajustada_de` (el `mu - λσ` bayesiano que ordena). Son **dos medidas
distintas de la misma cosa**: un 1,0 relativo y un 0,6 ajustado no son el mismo número con dos
nombres.

El síntoma: el filtro dejaba fuera pares de forma impredecible. Lo detectó
`el_filtro_conformal_no_vacia_el_enjambre`, que es un test escrito para otra cosa.

Es exactamente el defecto que el comentario de `build_registry` ya avisaba de no cometer, y se
cometió igual. Ahora calibrar, contar y comparar usan las tres la cifra bayesiana.

### 3.2 · `mu - λσ` no está en `[0,1]` y `calibrar` lo rechaza

`lower_bound(lambda)` puede ser negativo. `CascadaConformal::calibrar` valida `0.0..=1.0` porque
espera una confianza, así que devolvía `ErrorCalibracion::ConfianzaInvalida` y el filtro se apagaba
en silencio.

Se acota con `clamp(0.0, 1.0)`, que es **monótono** y por tanto no altera el orden del que sale el
cuantil. Reescalar habría inventado una escala nueva; acotar sólo comprime los extremos.

### 3.3 · El filtro vaciaba el enjambre

Con calidades parecidas el cuantil cae por encima de todas, y el registro se quedaba sin pares. Un
conjunto de predicción vacío es un resultado **legítimo** en el paper —significa «no sé»—, pero
aquí significa un enjambre sin a quién escalar, y eso no es prudencia: es una caída.

Se añadió la salvaguarda: **si el umbral deja cero células, no se aplica.** El test
`el_filtro_conformal_no_vacia_el_enjambre` lo fija con tres pares idénticos y `alpha = 0,30`, el
caso exacto que lo rompía.

## 4 · La traducción del paper, declarada

El abstract de `arXiv:2607.25018` dice, literalmente:

> uses conformal prediction set size as the deferral rule: accept when the calibrated set collapses
> to a single answer, defer otherwise […] Across **18 multiple-choice benchmarks** […] Extension to
> **open-ended generation requires an answer-clustering step that we leave for future work.**

HECATE genera texto abierto sobre 140 tareas. **No hay conjunto de respuestas discretas sobre el
que colapsar**, y el paper lo declara fuera de su alcance.

La traducción aplicada es la única que no inventa un dato:

| paper | HECATE |
| --- | --- |
| conjunto de predicción de respuestas | conjunto de **células** cuya calidad ajustada supera el umbral |
| «colapsa a una sola respuesta» | «queda al menos una célula aceptable» |
| deferir | el par no entra en el registro y el router escala |
| garantía de cobertura `1 - Kα` | el umbral es el cuantil `1 - α` de las calidades observadas |

**Es una hibridación, no una reproducción.** El ticket 7 del prompt pedía «escaladas −25 %
manteniendo accuracy» como criterio; ese criterio se escribió para opción múltiple y aquí no se
puede sostener. Se declara en vez de fingir que se ha replicado el paper.

## 5 · Lo que está medido y lo que no

**Medido**, con cuatro tests unitarios en `ingress.rs`:

| test | qué fija |
| --- | --- |
| `sin_alpha_el_filtro_conformal_no_estrena_comportamiento` | sin `--cascade-conformal`, la calidad del registro es **idéntica** a la de antes (`f64::EPSILON`) |
| `el_filtro_conformal_descarta_el_par_que_no_supera_el_umbral` | con `alpha = 0,20` y cuatro pares, el malo queda fuera y el mejor entra |
| `el_filtro_conformal_no_cambia_el_orden_de_los_aceptados` | el filtro **no reescribe** la calidad de un par aceptado: filtra, no ordena |
| `el_filtro_conformal_no_vacia_el_enjambre` | con tres pares idénticos y `alpha = 0,30`, al menos uno sobrevive |

**Medido en el binario**, con `hecate-node serve --mock-backend --cascade-conformal 0.10`:

```console
$ curl -s http://127.0.0.1:18100/v1/metrics | jq .cascade_conformal
null
```

`null` es el resultado **correcto** en un nodo sin pares: sin observaciones no hay calibración, y
un umbral inventado filtraría por una cifra que nadie midió.

> El endpoint es **`/v1/metrics`**, no `/health`. `/health` responde `alive`, `backend` y
> `cell_health`; las cifras por par y la configuración de enrutado viven en `/v1/metrics`
> (`metricas_propias`). Se corrige aquí porque el documento lo daba por supuesto.

**No medido, y hay que decirlo:** el delta en las 140 tareas. Medirlo exige un enjambre con pares
reales alimentando `registrar_calidad_con_prompt`, que es el arnés de `metrica_21`/`metrica_23`.
Hasta entonces, la afirmación publicable es «el filtro está en el camino de la petición y no cambia
nada si no se enciende», no «el filtro mejora el score». La segunda necesita la medición que este
documento no trae.

## 6 · Cómo se enciende, y por qué no por omisión

```bash
hecate-node serve ... --cascade-conformal 0.10
```

El valor por omisión es `None`, y eso es deliberado: un filtro que puede dejar el enjambre con una
sola célula no se enciende por defecto en una release de parche. Se enciende a sabiendas, se mide y
se decide con el número.

El rango se valida en el arranque: `alpha` fuera de `(0,1)` se rechaza con un mensaje que explica
por qué (con 0 no queda ninguna célula aceptable; con 1 el filtro no filtra).
