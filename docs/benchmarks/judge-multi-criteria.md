# Juez multicriterio: el criterio del ticket está invertido

> Ticket 6 del prompt 57. **Falsado como criterio**, implementado como juez, y con el defecto de
> la métrica demostrado con números.

## La hipótesis del ticket

`score = w1·Embedding + w2·Graded + w3·(1 − longitud_normalizada)`, con pesos aprendidos sobre 100
tareas, reduciría el `R²` de longitud a **menos de 0,20** y subiría `ρ` con anotación humana a
**más de 0,80**.

## Falsación 1 · no hay con qué aprender los pesos

```text
pesos_embedding        = 0,0000
pesos_graduado         = 1,0000
pesos_castigo_longitud = 0,0000
ajuste_r2              = 1,0000
```

El ticket acepta «contra `GradedJudge` como proxy si no hay anotación». **No hay anotación humana
en el repositorio**, así que el proxy es el único objetivo posible — y el proxy *es* una de las
tres componentes. La regresión devuelve el peso entero a esa componente y cero a las otras dos,
con `R² = 1,0000`.

Eso no es un ajuste: es **una copia**. No se puede aprender una combinación de tres señales
teniendo una sola como objetivo. Los pesos aprendidos (`[0, 1, 0]`) son la prueba de que el
aprendizaje no aprendió nada.

## Falsación 2 · el `R²` de longitud **sube** cuando se añade el castigo

Barrido del peso del castigo, sobre las 560 muestras del banco:

| Peso del castigo | `R²` de longitud | Nota media de la respuesta rellena | Nota media de la limpia |
| ---: | ---: | ---: | ---: |
| 0,00 | 0,0049 | 0,7026 | 1,0000 |
| 0,10 | 0,0088 | 0,6692 | 0,9973 |
| 0,25 | 0,0159 | 0,6246 | 0,9938 |
| 0,50 | 0,0297 | 0,5621 | 0,9888 |
| 1,00 | 0,0589 | 0,4684 | 0,9813 |
| 2,00 | 0,1084 | 0,3513 | 0,9719 |
| 4,00 | **0,1684** | **0,2342** | 0,9626 |

Leído en la dirección que el ticket propone, el juez **empeora** al mejorar: el `R²` sube ×34
mientras la nota del relleno cae de 0,7026 a 0,2342, es decir, mientras el juez **empieza a
castigar de verdad la verbosidad**.

La explicación es aritmética, no empírica: `R²` es el cuadrado de una correlación, y una
correlación **crece en valor absoluto** cuando se añade a la nota una función lineal de la
longitud. El término `−w3·longitud` que el ticket propone para *quitar* el sesgo es exactamente
el que lo *introduce* en la métrica.

**El criterio `R² < 0,20` premia aquí al juez inútil.** El `GradedJudge` tiene `R² = 0,0010` y es
ciego al relleno (nota 1,0000 con y sin paja, ver `judge-graded.md`). El multicriterio tiene
`R² = 0,1684` —también bajo 0,20— y **sí** castiga el relleno en 140 de 140 tareas. Un criterio
que los ordena igual está midiendo otra cosa.

## Falsación 3 · no mejora al `EmbeddingJudge` solo

| Juez | `R²` longitud | Loro gana | Castiga el relleno | Complejidad |
| --- | ---: | ---: | ---: | --- |
| `EmbeddingJudge` | **0,0372** | 0/140 | **140/140** | 1 señal |
| `MultiCriteriaJudge` (pesos iguales) | 0,3148 → 0,0589 tras arreglar el vacío | 0/140 | 140/140 | 3 señales + ajuste |
| `GradedJudge` | 0,0010 | 0/140 | **0/140** (ciego) | 1 señal |

El multicriterio pasa las pruebas que importan igual que el embedding, y aporta dos señales más y
un ajuste que no se puede hacer. **No se adopta.**

## Un defecto real que el test encontró

Al escribir el test de «respuesta vacía» salió un defecto del propio diseño: una respuesta vacía
tiene longitud **cero**, y por tanto `1 − longitud = 1`. Es decir, **cobraba el bono de concisión
por no decir nada**: con pesos iguales sacaba 0,33.

Corregido en `MultiCriteriaJudge.puntuar`: si las dos señales de contenido son cero, la nota es
cero, con independencia del término de longitud. El efecto se ve en el barrido — con el arreglo,
el peso 1,00 baja de `R² = 0,3148` a `0,0589`, porque las 140 respuestas vacías dejaron de aportar
una correlación negativa con la longitud que no significaba nada.

Este es el tipo de defecto que el prompt 56 cazó en `liberar()`: una afirmación en un docstring
que la medición desmiente. Aquí lo encontró un test antes de publicarlo.

## La lección que este ticket deja

**`R²` de longitud es una condición necesaria, no suficiente, y además es simétrica.** No distingue
«premiar la longitud» de «castigarla». El ADR 0033 lo usó para describir el juez viejo y fue
correcto porque allí el juez *premiaba*; usarlo como criterio de aceptación de un juez nuevo, donde
lo deseable es *castigar*, invierte el signo de lo que se premia.

La métrica correcta —la que usan los informes de los tickets 4, 5 y 6— es concreta y no tiene
ambigüedad de signo:

> **¿La versión rellena de una respuesta correcta puntúa menos que la limpia?**

Se mide en 140 tareas y no admite interpretación. `EmbeddingJudge`: 140/140. `GradedJudge`: 0/140.
`MultiCriteriaJudge`: 140/140.

## Reproducir

```bash
.venv/Scripts/python.exe scripts/measure-judge-multi-criteria.py
.venv/Scripts/python.exe -m pytest tests/python/test_multi_criteria_judge.py -q
```
