# El instrumento de la fase 2, declarado antes de medir (T19)

- **Ronda**: 90 · **Fase**: 2 · **Reglas**: R84, R96, R124, R136, R138

## Qué se mide y con qué

`calidad_del_banco` (peso **0,04**) es la nota del banco **de la política que corre**, y esa política
es `constante_qwen2.5-3b`. El ítem lee hoy:

```
examples/policies-ab-v39.json -> constante_qwen2.5-3b.nota = 0,5645
```

**El instrumento con el que se midió ese 0,5645 está retirado** (R136): la cabecera del fichero
declara `all-MiniLM-L6-v2` con coseno, una componente, y R84 pide tres desde el ADR 0113.

## El instrumento vigente, con sus pesos

```
nota = 0,40 · corrección + 0,40 · razonamiento + 0,20 · calibración
```

| componente | qué pregunta | módulo |
| --- | --- | --- |
| corrección | ¿la respuesta afirma lo que la referencia afirma? | `python/hecate/runtime/task_judge_components/correccion.py` |
| razonamiento | ¿el paso que lleva a la conclusión se sostiene? | `python/hecate/runtime/task_judge_components/razonamiento.py` |
| calibración | ¿la confianza declarada se corresponde con el acierto? | `python/hecate/runtime/task_judge_components/calibracion.py` |

Los pesos **no se ajustan después de ver el resultado** (están en `PESOS`, en `task_judge.py`). El
umbral de «correcta» es `UMBRAL_CORRECTA = 0,70` y es el mismo que usa todo el proyecto: dos
umbrales distintos para «resuelta» serían una trampa.

## La calibración es de tanda, no de respuesta — y esto cambió el resultado

Este es el detalle técnico que decidió la fase, y se declara **antes** de publicar la cifra:

> La calibración es una propiedad de la **tanda**, no de la respuesta: un ECE de una sola muestra
> sería siempre `|1 − confianza|` y no mediría calibración.

Cuando se llama a `puntuar_una` **sin** calibración, `_combinar` reparte su 20 % entre las otras dos
«en la misma proporción que ya tenían». Es una decisión declarada, no un error, pero **da una nota que
no es la del juez vigente**.

| forma de llamar | `qwen2.5-3b` en 140 tareas |
| --- | ---: |
| `puntuar_una` sin calibración (reparto 50/50 entre corr y razon) | 0,4870 |
| **`puntuar_tanda` con las confianzas declaradas** | **0,5265** |

**Se usa `puntuar_tanda`**, porque las 840 respuestas de `emergence-raw-v2.json` **traen su
`confianza`** y no hay razón para tirarla. La nota del ítem es la segunda.

Y se publica la primera también, porque `scripts/measure-specialist-v81.py` —de donde sale el
`0,6404` del enunciado— usa precisamente `puntuar_una`. **No se está comparando lo mismo por dos
motivos a la vez**, y el segundo se trata en [`contraste-p1-v90.md`](contraste-p1-v90.md).

## La muestra parcial, que es donde vivía el `0,6404`

Hay una **tercera** cifra en juego y se declara aquí antes de que aparezca en otro sitio. El
`0,6404` del enunciado sale de `examples/pool-v81.json`, generado por
`scripts/measure-specialist-v81.py`, que puntúa **las 50 primeras tareas** y lo hace con
`puntuar_una` (línea 190: `juez.puntuar_una(...)`), es decir **sin calibración**.

Medido con el mismo juez, la misma célula y el mismo volcado:

| forma | tareas | calibración | `qwen2.5-3b` |
| --- | ---: | --- | ---: |
| `puntuar_una` — como mide `measure-specialist-v81.py` | 50 | **no** | **0,6384** |
| `puntuar_tanda` sobre la muestra parcial | 50 | sí | 0,6946 |
| `puntuar_tanda` sobre el banco entero — **el ítem** | 140 | sí | **0,5265** |

Reproducir el `0,6404` declarado da **0,6384**: quedan **+0,0020**, compatibles con que la ronda 81
puntuara un volcado de respuestas anterior al actual. La causa gruesa no es esa: es que el número
reduce **dos veces** en la misma dirección —quita 4 de 7 categorías y quita la calibración—.

Esto es lo que R123 obliga a separar. El ítem lee **0,5265**; las otras dos cifras existen, están
medidas y **no se comparan con él**.

## Cero generaciones nuevas (R124)

| | |
| --- | ---: |
| respuestas que se re-puntúan | **840** (140 tareas × 6 células) |
| generaciones nuevas | **0** |
| fichero de origen | `examples/emergence-raw-v2.json` |
| por qué está permitido | las respuestas **ya existen**; R124 solo limita generaciones, no lecturas |

**No se arranca ningún modelo.** El script `scripts/measure-calidad-v90.py` importa `TaskJudge` y
recorre el volcado: tarda segundos.

## Lo que este documento NO declara

- **No declara que el juez vigente sea «mejor» en abstracto.** Declara que es el que R84 exige, y que
  la cifra del ítem tiene que medirse con él.
- **No presume la dirección.** El §0.3 del prompt adelanta que la nota sube (+0,0759). **Eso se mide
  en el T23 y no se copia aquí.** Si baja, se publica la bajada (R11).
