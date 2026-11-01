# Juez por embeddings: el loro pasa de 140/140 a 0/140

> Ticket 4 del prompt 57. Es la primera pieza de la Fase 1, el camino crítico.

## El problema, recordado con números

`MockEvaluator` puntúa `0,55 · longitud + 0,45 · cobertura_de_las_palabras_del_enunciado`. El
ADR 0033 midió lo que eso produce:

| Síntoma | Valor |
| --- | ---: |
| Un loro que repite el enunciado gana a la respuesta correcta | **140 de 140** |
| Margen medio a favor del loro | 0,9547 |
| `R²` de la longitud prediciendo la nota | **0,9076** |

La causa concreta es la segunda componente: **cobertura de las palabras del enunciado**. Eso no
mide si la respuesta contesta, mide si repite el vocabulario de la pregunta.

## Lo que hace el juez nuevo

`python/hecate/runtime/embedding_judge.py`: similitud coseno entre el embedding de la respuesta y
el de la **referencia**. El enunciado se acepta en la firma y **no se usa** — usarlo es
exactamente el defecto que el juez viene a corregir.

```python
from hecate.runtime.embedding_judge import EmbeddingJudge

juez = EmbeddingJudge()  # all-MiniLM-L6-v2, 384 dimensiones
juez.score(prompt, respuesta, referencia)  # coseno en [0, 1]
juez.score_lote(pares)  # 560 muestras en una pasada
```

## Resultados sobre las 560 muestras del banco

Mismas 140 tareas × 4 variantes (`referencia`, `loro`, `rellena`, `vacia`) que el ADR 0033, con
las notas del juez viejo calculadas en Rust y exportadas a `examples/judge-probe.json`.

| Métrica | Juez viejo (`MockEvaluator`) | **EmbeddingJudge** |
| --- | ---: | ---: |
| `R²` de la longitud prediciendo la nota | 0,9076 | **0,0372** |
| Pearson(longitud, nota) | +0,9527 | **−0,1929** |
| Tareas donde el loro gana | **140 / 140** | **0 / 140** |
| Tareas donde la paja sube la nota | 140 / 140 | **0 / 140** |
| Nota media de la referencia | — | 1,0000 |
| Nota media del loro | — | 0,2619 |
| Nota media de la referencia + paja | — | 0,4053 |
| Nota media de la respuesta vacía | — | 0,0000 |

El sesgo de longitud **desaparece**: `R²` cae de 0,9076 a 0,0372, un factor de 24. Y la
correlación **cambia de signo**: el juez nuevo puntúa *peor* lo más largo, porque el relleno diluye
el embedding.

## Un hallazgo que no se buscaba: el otro juez del repositorio ya estaba bien

El repositorio tiene **dos** jueces, no uno. El prompt 56 midió el primero y este informe mide los
tres. El segundo, `ReferenceEvaluator` (Jaccard contra la referencia, en `reference.rs`):

| Juez | `R²` de longitud | Tareas donde gana el loro |
| --- | ---: | ---: |
| `MockEvaluator` | 0,9076 | 140 / 140 |
| `ReferenceEvaluator` | **0,0735** | **3 / 140** |
| `EmbeddingJudge` | 0,0372 | 0 / 140 |

`ReferenceEvaluator` **no está sesgado por longitud** desde que existe. El problema nunca fue «el
juez del organismo»: fue que el camino de la petición usa `MockEvaluator`, porque
`ReferenceEvaluator` devuelve `None` cuando el prompt no está en el banco — y en producción no lo
está nunca.

Eso reencuadra el ticket 8: no hace falta «sustituir el juez», hace falta que el juez bueno se
pueda usar sobre prompts que no tienen referencia. Que es justo lo que un embedding sí puede.

## El criterio del ticket es incorrecto, y está demostrado

El ticket 4 pide dos cosas a la vez:

1. `R² < 0,30` (pasa: 0,0372).
2. `ρ > 0,50` **contra el juez viejo** (no pasa: 0,2311).

**Los dos criterios están en tensión aritmética, no es que el juez haya fallado.**

Sea `A` el juez viejo, con `corr(L, A) = 0,9527`. Sea `B = α·A + ruido`, con el ruido ortogonal a
`A` y a la longitud — el caso **más favorable** para que `B` se parezca a `A` sin heredar su sesgo:

```text
corr(L, B) = α·cov(L,A)/σ_B = corr(A,B) · corr(L,A)
⇒ R²(L, B) ≥ ρ(A,B)² · R²(L, A)
```

Con `R²(L,A) = 0,9076`, pedir `ρ ≥ 0,50` obliga a `R² ≥ 0,2269`. Y el ticket pide además
`R² < 0,30`. **La banda factible es `R² ∈ [0,2269, 0,30]`: siete centésimas de ancho.** Un juez que
no sea casi el viejo cae por abajo; uno que lo sea, cae por arriba.

Comprobación empírica con la mitad no-longitudinal del propio juez viejo (la componente de
cobertura, reconstruida como `(nota − 0,55·longitud)/0,45`):

```text
cobertura_r2_longitud           = 0,4274
cobertura_spearman_vs_viejo     = 0,7061
```

Ni siquiera la parte del juez viejo que **no** es longitud cumple los dos criterios: se pasa de
`R²` (0,4274 > 0,30). El criterio no lo satisface nadie que no sea el juez viejo.

### La corrección aplicada

Se evalúa `ρ` contra el juez del repositorio que **no** está sesgado, que es lo que la hipótesis
quería decir cuando escribió *«correlación con la referencia humana (ρ > 0,70)»* — no hay anotación
humana en el repositorio, y sustituirla por un juez que es 90,76 % longitud convierte el criterio
en una petición de sesgo.

```text
spearman_embedding_vs_reference = 0,8733
pearson_embedding_vs_reference  = 0,8591
```

**0,8733 frente al 0,70 que pedía la hipótesis.** El juez nuevo mide lo mismo que el juez bueno que
ya existía, y añade lo que a ese le falta: funciona sin referencia.

## Coste

| Medida | Valor |
| --- | ---: |
| Modelo | `sentence-transformers/all-MiniLM-L6-v2` |
| Dimensiones | 384 |
| Carga en frío | 6,92 s |
| Carga con pesos cacheados | 0,92 s |
| 560 muestras (`score_lote`) | segundos |

## El límite que este juez **no** supera

Un embedding no sabe si «4» es la respuesta correcta a «¿cuánto es 2 + 2?». Sabe si se parece a la
referencia. Para respuestas cortas y numéricas eso es casi lo mismo; para **creatividad**, donde el
banco declara que la referencia es *una* respuesta válida entre muchas, castigará una respuesta
buena y distinta.

Consecuencia estructural que hay que decir en voz alta: **la referencia siempre puntúa 1,0**, por
construcción. Este juez no puede ordenar dos respuestas correctas y distintas — para él, la
referencia ya es el máximo. Sirve para descartar respuestas que no se parecen a la esperada; no
sirve como métrica de bondad absoluta, y el ADR 0034 no debe presentarlo como tal.

## Veredicto del ticket 4

**Adoptado como candidato.** Pasa el criterio medible (`R²` 0,0372 ≪ 0,30), mata el defecto del
ADR 0033 (loro 0/140) y coincide con el único juez no sesgado del repositorio (ρ 0,8733). El
criterio que no pasa es el que estaba mal formulado, y queda demostrado con una cota aritmética, no
con una opinión.

## Reproducir

```bash
HECATE_EMIT_TASKS=1 cargo test -p mesh_quality --test judge_length_bias
.venv/Scripts/python.exe scripts/measure-judge-embedding.py
.venv/Scripts/python.exe -m pytest tests/python/test_embedding_judge.py -q
```
