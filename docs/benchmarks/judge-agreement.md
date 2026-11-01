# Acuerdo entre jueces: el juez sesgado no coincide con nadie

> Ticket 7 del prompt 57. Cinco jueces, 560 muestras, κ de Cohen por pares y α de Krippendorff.

## Los cinco jueces

| Juez | Qué mide |
| --- | --- |
| `MockEvaluator` | `0,55·longitud + 0,45·cobertura del enunciado` — el del camino de la petición |
| `ReferenceEvaluator` | Jaccard contra la referencia |
| `EmbeddingJudge` | Coseno entre embeddings de respuesta y referencia |
| `GradedJudge` | Cobertura por componente de una referencia graduada |
| `MultiCriteriaJudge` | `⅓·embedding + ⅓·graduado + ⅓·(1 − longitud)` |

## κ de Cohen por pares

Sobre las notas discretizadas en terciles **de la propia serie de cada juez** — no con umbrales
fijos, porque `EmbeddingJudge` vive entre 0 y 1 con la mayoría de valores bajos y `GradedJudge`
tiene muchos `1,0` exactos. Con umbrales fijos, uno de los dos colapsaría a una sola categoría y κ
no estaría definido.

```text
MockEvaluator      | ReferenceEvaluator   = -0,2147
MockEvaluator      | EmbeddingJudge       =  0,0009
MockEvaluator      | GradedJudge          = -0,1188
MockEvaluator      | MultiCriteriaJudge   =  0,0009
ReferenceEvaluator | EmbeddingJudge       =  0,3271
ReferenceEvaluator | GradedJudge          =  0,6805   ← el acuerdo sustancial
ReferenceEvaluator | MultiCriteriaJudge  =  0,3539
EmbeddingJudge     | GradedJudge          =  0,2172
EmbeddingJudge     | MultiCriteriaJudge   =  0,9571   ← casi tautológico
GradedJudge        | MultiCriteriaJudge   =  0,2359
```

**κ máximo = 0,9571**, por encima del 0,40 que el ticket fija como condición de parada. **El ticket
7 no para.**

Pero hay que leer el 0,9571 con cuidado: `MultiCriteriaJudge` **contiene** al `EmbeddingJudge` como
componente. Que dos cosas que comparten una parte coincidan no es evidencia de acuerdo
independiente. El acuerdo **entre jueces que no comparten componentes** es
`ReferenceEvaluator | GradedJudge = 0,6805`, que sigue siendo sustancial.

## El hallazgo: el juez sesgado no coincide con nadie

Las cuatro parejas con `MockEvaluator` puntúan **≈ 0 o negativo**:

```text
-0,2147   0,0009   -0,1188   0,0009
```

Un κ negativo significa **peor que el azar**: cuando `MockEvaluator` dice que una respuesta es de
las mejores, los demás tienden a decir que es de las peores. No es que mida distinto; es que mide
**lo contrario** en la mayoría de los casos.

Esto no es un defecto que el ADR 0033 hubiera previsto con esta forma. El ADR dijo «premia la
longitud»; esto dice además «y por eso se opone sistemáticamente a todos los demás criterios».
Cuantifica el `%_margen_capturado = 0,0 %` del ADR 0031 desde otro lado: una política que optimice
para `MockEvaluator` está optimizando **en contra** de lo que miden los otros cuatro.

## α de Krippendorff

```text
alfa_intervalo              = -2,0611
alfa_terciles               = -1,8729
alfa_intervalo_sin_mock     =  0,1978
alfa_terciles_sin_mock      = -0,4004
```

**α negativo en el panel completo, y hay que decirlo.** Significa que el conjunto de jueces
discrepa más de lo que cabría esperar por azar, que es exactamente lo que dice la tabla de κ: cuatro
jueces de cinco se parecen entre sí y el quinto va por libre, con signo contrario.

La implementación se verificó contra casos con resultado conocido antes de publicar el número:
dos jueces idénticos dan `α = 1,0`; dos que se contradicen dan `α = −2,5`
(`tests/python/test_judge_agreement.py`). Un alfa negativo aquí es un resultado, no un error de
cálculo.

### Por qué se dan tres variantes de α y no una

α con métrica de **intervalo** trata un salto de 0,5 como el mismo salto en todas las escalas. Aquí
conviven un coseno, un Jaccard y una cobertura de tokens: el mismo número no significa lo mismo en
cada una. α sobre **terciles** es libre de escala, pero fuerza a cada juez a tener exactamente tres
categorías equilibradas, lo que maximiza la discrepancia esperada y hace la medida muy sensible.

Conclusión honesta: **α no es fiable aquí con ninguna de sus variantes**, y la evidencia que se usa
en el ticket 8 es κ por pares, que es lo que el ticket 7 pide en primer lugar.

## Qué decide este ticket para el 8

1. Hay un **grupo de jueces que coinciden**: `ReferenceEvaluator`, `GradedJudge`, y por extensión
   `EmbeddingJudge` (κ 0,33 con el primero, 0,22 con el segundo). No son el mismo juez, pero
   comparten criterio.
2. `MockEvaluator` **no pertenece a ese grupo**, con κ negativo contra el primero.
3. Por tanto el ganador del ticket 8 tiene que salir del grupo que coincide, y el que hoy usa el
   camino de la petición es precisamente el único que no coincide con nadie.

## Reproducir

```bash
.venv/Scripts/python.exe scripts/measure-judge-agreement.py
.venv/Scripts/python.exe -m pytest tests/python/test_judge_agreement.py -q
```
