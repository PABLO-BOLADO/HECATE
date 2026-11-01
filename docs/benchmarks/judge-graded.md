# Juez graduado: el banco no se puede graduar, y el juez es ciego a la verbosidad

> Ticket 5 del prompt 57. **Falsado por dos vías independientes**, cada una con su número.

## Lo que el ticket pide

Partir cada referencia del banco en **3–5 componentes con peso**, y puntuar
`Σ peso_i · cobertura_i(respuesta)`. La hipótesis: menos sesgo de longitud que una referencia
monolítica y más acuerdo con anotación humana.

## Falsación 1 · el banco no tiene referencias graduables

Medido sobre las 140 tareas (`examples/judge-tasks.json`), con la descomposición por cláusulas
implementada en `python/hecate/runtime/graded_judge.py`:

| Palabras en la referencia | Tareas |
| --- | ---: |
| 1–2 | **77** |
| ≥ 3 | 63 |
| ≥ 6 | 8 |

Referencia **mediana: 2 palabras**. La primera es `4` (tarea `m01`).

```text
componentes_min          = 1
componentes_max          = 2
componentes_histograma   = {1: 132, 2: 8}
tareas_graduables_3a5    = 0
```

**Cero de 140 tareas** alcanzan los 3 componentes que el ticket exige. No es que la
descomposición sea mala: es que **«4» no se parte en tres**. La única forma de llegar a 3–5
componentes en 132 tareas sería inventarlos, y un componente inventado con peso 0,1 puntuaría
igual a todo el mundo y ocultaría que la tarea no es graduable. El juez **no los inventa**, y lo
dice (`ReferenciaGraduada.descomponible`).

## Falsación 2 · el juez es ciego a lo que sobra

La versión implementada, con un componente por referencia (que es lo que el banco permite):

| Métrica | Valor |
| --- | ---: |
| `R²` de la longitud prediciendo la nota | **0,0010** |
| Pearson(longitud, nota) | +0,0311 |
| Tareas donde gana el loro | 0 / 140 |
| Spearman vs `ReferenceEvaluator` | **0,9035** |
| Spearman vs `MockEvaluator` | 0,0792 |
| Nota media de la referencia | 1,0000 |
| Nota media del loro | 0,1112 |
| **Nota media de la referencia + paja** | **1,0000** |
| Nota media de la respuesta vacía | 0,0000 |

El `R²` de 0,0010 parece una victoria y **no lo es**. La prueba directa:

```text
prueba_precision_sin_paja = 1,0000
prueba_precision_con_paja = 1,0000
```

Una respuesta de **diez palabras correctas más 300 palabras de relleno** saca exactamente lo mismo
que «París». El juez no premia la verbosidad — pero tampoco la detecta. Su `R²` es bajo **porque no
mira la longitud**, no porque entienda la calidad. Un juez que devolviera siempre `0,5` tendría
`R² = 0` y sería peor que este en todo lo demás.

**Esta es la lección que el informe tiene que dejar escrita:** un `R²` bajo es una condición
necesaria, no suficiente. El `EmbeddingJudge` también tiene `R²` bajo (0,0372) pero **sí** castiga
el relleno: la nota media de la versión rellena cae de 1,0000 a 0,4053.

## Falsación 3 · no es un juez nuevo

`ρ = 0,9035` contra `ReferenceEvaluator`. Con un componente por referencia, el juez graduado es
**cobertura de los tokens de la referencia**, que es lo que `ReferenceEvaluator` ya hace con
Jaccard. La diferencia es de tokenización, no de criterio.

Añadir un segundo juez que coincide al 90 % con uno existente no mejora el organismo: lo duplica.

## Veredicto del ticket 5

**Falsado.** Se implementó el juez completo y se midió; no se adopta:

1. El formato que pide (3–5 componentes) es **inalcanzable en 140 de 140 tareas**.
2. Su `R²` de 0,0010 se consigue **ignorando la longitud**, no midiendo calidad: es ciego al
   relleno, con la prueba explícita en el informe.
3. Coincide al 90,35 % con el juez que ya existe, así que no aporta un criterio nuevo.

**Artefacto generado:** `examples/judge-references-graded.json` con las 140 referencias graduadas
tal y como el banco las permite, para que la falsación sea reproducible y no una afirmación.

## Lo que este ticket sí deja

- `python/hecate/runtime/graded_judge.py` — implementación completa, por si el banco gana
  referencias largas en el futuro.
- `tests/python/test_graded_judge.py` — 7 tests, incluido `test_el_banco_no_es_graduable_en_el_formato_del_ticket`,
  que **fallará** si alguien añade referencias graduables y hay que revisar esta conclusión.
- La prueba de precisión, que es la que impide presentar un `R²` bajo como bondad.

## Reproducir

```bash
.venv/Scripts/python.exe scripts/measure-judge-graded.py
.venv/Scripts/python.exe -m pytest tests/python/test_graded_judge.py -q
```
