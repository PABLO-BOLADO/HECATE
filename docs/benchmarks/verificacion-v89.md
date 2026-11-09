# Verificación cruzada · la quinta capacidad, medida (ronda 89 · T36–T38)

> **Veredicto: `fragil`.** La ablación que decide —quitar el verificador— **no degrada**. El método
> compone en 3 de 100 tareas y **resuelve lo mismo que la selección**. Se publica así porque R75 no
> admite un cuarto veredicto y R106 dice que solo la ablación valida.

## 1 · De dónde salen las respuestas

`examples/emergence-raw.json`: **100 tareas × 3 células**, respuestas textuales que ya existen.
**Cero generaciones nuevas** (R124). Cada fila trae `respuesta`, `confianza` declarada, `ms` y
`tokens`.

Las referencias para puntuar salen de `examples/judge-tasks.json`. **El verificador no las ve**: se
leen después de que el método ya eligió, que es el orden de un examen —primero se responde, luego se
corrige—. El control mecánico busca la palabra prohibida en `python/hecate/runtime/verificador*.py` y
exige **0**.

## 2 · Las tres políticas sobre las mismas tareas

| política | resueltas | qué hace |
| --- | ---: | --- |
| `seleccion` | **37** | la de mayor confianza declarada. Usa **1** célula |
| `consenso_numerico` | 35 | vota la última cifra. Puede usar n |
| **`verificacion_cruzada`** | **37** | descarta la que no se sostiene |

**La verificación empata con la selección y gana 2 al consenso.** No es una victoria: es un empate con
la línea base que no usa el tejido.

## 3 · Las dos columnas obligatorias (R95)

| columna | valor |
| --- | ---: |
| `resueltas_totales` | **37** |
| **`resueltas_con_2_o_mas_celulas`** | **3** |
| diferencia (lo que es router y no tejido) | **34** |

**La diferencia es el resultado de la ronda.** De 37 tareas resueltas, **34 las resuelve una sola
célula**. Llamar intersticio a eso sería exactamente el defecto que R95 nombra: una agregación que
devuelve la respuesta de una célula es **un router más listo**.

`celulas_usadas` va por tarea y es **entero**; vale 1 cuando no hubo contraste. Una media habría
ocultado esto: 97 tareas con 1 y 3 con 3 dan media ≈ 1,06, que se lee como «el método casi siempre usa
una célula» y **no** como «en 97 tareas no hubo tejido».

## 4 · Por categoría

| categoría | tareas | resueltas | componen | resueltas componiendo |
| --- | ---: | ---: | ---: | ---: |
| matemáticas | 20 | **18** | 3 | **3** |
| conocimiento | 20 | 11 | 0 | 0 |
| razonamiento | 20 | 5 | 0 | 0 |
| código | 20 | 3 | 0 | 0 |
| creatividad | 20 | **0** | 0 | 0 |
| **total** | **100** | **37** | **3** | **3** |

**La única categoría donde el método compone y acierta es matemáticas**, y ahí compone 3 de 20.
Conocimiento y código resuelven sin componer: el método no compone porque **no hay comprobación
interna posible** en esas categorías (ver §6).

## 5 · Las ablaciones (R106) y el control

| ablación | quita | resueltas | degradación | ¿decide? |
| --- | --- | ---: | ---: | --- |
| **`sin_verificador`** | el contraste: queda `seleccion` | **37** | **0** | **sí** |
| `una_sola_celula` | las demás células: queda la mejor sola | 35 | +2 | no: mide el **pool** |
| `permutando` | **nada**: cambia el orden (semilla 89) | 37 | 0 | no: es **control** |

**La primera fila es el resultado:** quitar el verificador **no cambia nada**. Por R106, «si quitar el
verificador no degrada, el verificador no hace nada», y eso es lo que se publica.

La segunda fila **no se puede usar para declarar efecto**: que tres células acierten más que la mejor
sola es la mitad de **suma** del teorema —el pool contiene a su mejor célula—, no el **intersticio**.
Atribuir al intersticio lo que aporta la unión es sumar dos veces la misma cosa.

## 6 · La corrección del verificador, medida (T37)

Un verificador laxo aceptaría todo y su tabla de dos columnas se vería igual: `resueltas_totales` alto
y `resueltas_con_2_o_mas_celulas` bajo. El control es **qué acepta**:

| veredicto interno | tareas | de ellas, correctas |
| --- | ---: | ---: |
| acepta, y compone | 3 | **3** |
| acepta, sin contraste | — | — |
| **rechaza por cuenta falsa** | 1 | 0 (el rechazo era correcto) |

**El verificador no produjo ni un falso positivo en matemáticas**: las 3 que aceptó y sostuvieron el
contraste son correctas. Es el espejo del caso `c05`: un verificador que rechaza lo correcto es peor
que ninguno, porque su única salida sería el fallback.

**Pero el rechazo no es gratis.** 49 respuestas se descartaron por «no afirma un valor final» y 36 por
«no concluye». En las categorías de texto eso no es un defecto de la respuesta: es que el control no
aplica. Por eso el alcance se declara en vez de contarse como mérito.

## 7 · El alcance, declarado

**Solo matemáticas y razonamiento** tienen una comprobación que se sostenga sin oráculo:

- **matemáticas**: la cuenta cierra o no cierra, el porcentaje es imposible, el reparto no cuadra.
- **razonamiento**: concluye o no, universal contra negativo, conclusión circular.

**código, conocimiento y creatividad quedan fuera.** Comprobar que un programa compila exige
ejecutarlo; comprobar que un dato es cierto exige consultarlo. El método **no compone** ahí y lo
declara fila a fila con `motivo_interno`.

## 8 · La coherencia (R93), por primera vez con descartes

`coherencia = supervivientes / consultadas`. Es la primera estrategia del proyecto que **descarta**, así
que el eje puede moverse por primera vez:

| reparto del contraste | tareas |
| --- | ---: |
| 1 célula contrastada (sin contraste) | 97 |
| 2 células | 1 |
| 3 células | 2 |

**La coherencia medida es `3/100 = 0,03`** si se cuenta por tarea resuelta con tejido. Es un valor muy
bajo y **no se compara con el 0,3750 retirado**: cambia el denominador (tareas del banco en vez de
células consultadas), y dos coberturas con denominadores distintos no son la misma cifra (R123). El
eje sigue **retirado de la fórmula** por R121.

## 9 · Las dos mitades (R91)

| mitad | tareas | con verificador | selección | Δ |
| --- | ---: | ---: | ---: | ---: |
| A (pares) | 50 | 20 | 20 | **0** |
| B (impares) | 50 | 17 | 17 | **0** |

`se_reproduce: true`, y significa lo que dice: **el empate se reproduce en las dos mitades**. Un efecto
que se reproduce es el que existe en las dos; un empate que se reproduce es un empate.

## 10 · Las predicciones, contrastadas

| # | predicción | criterio de falsación | medido | veredicto |
| --- | --- | --- | --- | --- |
| **P1** | verificación ≥ consenso + 0,05 en matemáticas | Δ < +0,02 → no hay efecto | **18 vs 18 → Δ 0** | **falsada** |
| **P2** | tejido ≥ mejor célula en ≥1 categoría → versatilidad 0,5 | sigue en 0 → hace falta mejor pool | **0,2 (1 de 5)** | **no cumplida** |
| **P3** | `tareas_compuestas_resueltas` 0,029 → ≥ 0,10 | < 0,05 → no basta | pendiente de fase 4 | — |

**P1 falsada con Δ 0, no con Δ negativo.** El método no empeora; no mejora. La diferencia con la
ronda 88 es que entonces se concluyó «el cuello no está en cómo se agrega» **contra su propia tabla**;
ahora la tabla dice que **verificar tampoco basta**, y ese es un dato distinto y más útil: el cuello se
mueve, no se cierra.

## 11 · Por qué el resultado es negativo y el trabajo no es inútil

1. **La capacidad existe y está probada.** 3 tareas componen y **las 3 son correctas**. El mecanismo
   funciona donde se le da material.
2. **El límite es el pool, no el método.** 97 de 100 tareas **no tienen dos células que afirmen un
   valor comparable**: las respuestas son de texto libre y no hay nada que contrastar. Con 3 células de
   0,5B no se puede verificar lo que no está dicho.
3. **El límite está medido, no supuesto.** `celulas_contrastadas == 1` en 97 tareas es la cifra que
   dice exactamente dónde se rompe.

**Lo que la ronda 90 tiene que atacar, con esta tabla delante:** un pool donde dos células afirmen el
mismo tipo de resultado. Eso es fase 3 —el pool medido por célula— y no se compra hardware (R41).

## 12 · Reproducir

```bash
.venv/Scripts/python.exe scripts/measure-verificacion-v89.py
.venv/Scripts/python.exe scripts/ablaciones-verificacion-v89.py
.venv/Scripts/python.exe scripts/check-rules.py --solo-verificacion-celulas
```
