# El A/B de los dos jueces sobre las mismas respuestas (T24)

- **Ronda**: 90 · **Fase**: 2 · **Reglas**: R3, R84, R96, R123

## Cómo se hizo el A/B sin re-ejecutar el juez viejo

**R3 exige A/B intercalado en la misma sesión, no una sesión por variante.** Aquí hay una ventaja que
hace el intercalado trivial y exacto: **las notas del juez viejo ya están guardadas** en
`examples/emergence-rescored.json`, que es literalmente la fuente que alimenta el ítem hoy
(`policies-ab-v39.json` las promedia). No se re-ejecuta `all-MiniLM-L6-v2`: se leen sus notas.

**Las 840 respuestas son las mismas para los dos jueces.** Ni una generación nueva (R124), ni una
sesión distinta. Es el mismo material puntuado dos veces.

## El resultado, y es el hallazgo más fuerte de la fase

| medición | valor |
| --- | ---: |
| tareas donde **coinciden** en qué célula gana | **32 de 140** |
| concordancia simple | **0,2286** |
| **κ de Cohen** | **0,0149** |
| Pearson de las notas (840 pares tarea-célula) | 0,4887 |
| tareas donde **cambia** la ganadora | **108 de 140** |

**κ = 0,0149 es acuerdo a nivel de azar.** Los dos jueces, sobre el mismo material, **no coinciden en
qué respuesta es mejor** más de lo que coincidirían dos tiradas de dados.

## El reparto de la ganadora

| célula | ganadas con embeddings | ganadas con 3 componentes |
| --- | ---: | ---: |
| `llama-3.2-3b` | 31 | **90** |
| `qwen2.5-3b` | **64** | 17 |
| `qwen2.5-coder-0.5b` | 18 | 5 |
| `qwen2.5-0.5b` | 13 | 14 |
| `smollm2-360m` | 9 | 8 |
| `smollm2-135m` | 5 | 6 |

**El juez viejo elige `qwen2.5-3b` en 64 de 140 tareas; el vigente, en 17.** Y el vigente elige
`llama-3.2-3b` en 90. **Ese es el mecanismo por el que la política activa quedó mal elegida:** no es
que `qwen2.5-3b` fuera una mala elección con la vara de entonces — era la mejor con esa vara. Es que la
vara ordenaba de otra manera.

## Por qué la correlación (0,4887) no contradice el κ (0,0149)

Son dos preguntas distintas y conviene no confundirlas:

| pregunta | medida | valor |
| --- | --- | ---: |
| ¿dan notas parecidas a la misma respuesta? | Pearson | **0,4887** — moderado |
| ¿eligen la misma respuesta como la mejor? | κ | **0,0149** — nulo |

**Dos jueces pueden coincidir a medias en la nota y no coincidir en el orden.** Y lo que decide la
política no es la nota, es **el orden**: qué célula gana cada tarea. Ahí el acuerdo es cero.

Es el mismo fenómeno que el ADR 0028 documentó al revés: el techo de la especialización es la línea
base porque **el orden importa más que el valor**.

## Lo que esto cambia en la lectura del hallazgo original

El enunciado dice que el 13 % se mide «con un instrumento **retirado**». Cierto. Pero «retirado» puede
sonar a «un poco viejo». Lo medido es más fuerte:

> **Los dos instrumentos no están de acuerdo en nada.** κ = 0,0149 sobre el mismo material.

Con esa cifra, decir que el ítem «estaba un poco desactualizado» sería quedarse corto. **El ítem estaba
midiendo un orden distinto del que el proyecto decidió que importa.**

Y explica, sin necesidad de más hipótesis, por qué cuatro rondas atacando ese ítem no movieron la
cifra: no había margen que recuperar, había **otra pregunta** siendo respondida.

## Lo que este A/B NO dice

- **No dice que el juez viejo estuviera roto en su momento.** El ADR 0034 lo midió como el mejor de
  cuatro para medir **parecido**; y mide parecido bien.
- **No dice que el vigente sea correcto en absoluto.** Dice que mide lo que R84 pide, y que su orden es
  el que la fórmula debe usar.
- **No mide falsos positivos con etiqueta humana** (R120). Las 21 etiquetas siguen vacías: sin persona,
  el hueco se declara y no se rellena (R125).

## Reproducirlo

```bash
.venv/Scripts/python.exe scripts/verify-ab-jueces-v90.py
```

Salida (la del artefacto, no una copia):

```
=== A/B de los dos jueces · 140 tareas x 6 celulas = 840 pares
  coinciden en la celula ganadora  32 de 140  (0.2286)
  kappa de Cohen                   0.0149
  Pearson de las notas             0.4887

  ganadora mas frecuente por juez:
    retirado: {'qwen2.5-3b': 64, 'llama-3.2-3b': 31, ...}
    vigente:  {'llama-3.2-3b': 90, 'qwen2.5-3b': 17, ...}
```

El script lee `examples/emergence-rescored.json` (las notas del juez retirado, tarea a tarea) y
re-puntúa las mismas respuestas con `TaskJudge`. **Cero generaciones** (R124).

Se añadió porque las cifras de este documento se escribieron **antes** de que existiera un comando que
las recalculara, y un número que no se puede reproducir no se publica (R1). Las tres coinciden al
decimal con lo que el documento afirma; una versión anterior de la comprobación daba 59 de 140 porque
comparaba **solo las dos células de este análisis** en vez de las seis del banco.
