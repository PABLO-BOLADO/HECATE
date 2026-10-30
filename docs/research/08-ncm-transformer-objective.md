# Qué se le pide aprender al transformer de la NCM

> Ticket 1 del prompt 45. Antes de escribir el bucle de entrenamiento hay que decidir **qué
> objetivo** se persigue, porque de eso depende que el resultado signifique algo y que sea
> comparable con el experimento anterior.
>
> Estado de partida: `top1_sin_espacio = 10,49 %` ([`benchmarks/ncm-head-v2-training.md`](../benchmarks/ncm-head-v2-training.md))
> con el fragmento **congelado y aleatorio**. `NcmLayerFragment` tiene `requires_grad_(False)` en
> todos sus parámetros (`layer_fragment.py:281`) y ningún punto del repositorio los actualiza.

## 1. Qué tiene que aprender el transformer

La división de trabajo ya existe y conviene no romperla:

| Pieza | Qué hace | Estado |
| --- | --- | --- |
| `SubwordTokenizer` | texto → ids (4 096 clases, 2,29 B/token) | entrenado, exacto |
| **`NcmLayerFragment`** | **ids → representación latente contextual** | **aleatorio** |
| `NcmCodeHead` | representación → siguiente subpalabra | entrenada |

El transformer es la pieza que convierte «el token `nodo`» en «el token `nodo` **en esta frase**».
Sin pesos entrenados esa representación es una transformación aleatoria: contiene el token de
entrada deformado y nada del contexto. Eso es exactamente lo que midió el 10,49 %.

**No hay que inventarle una tarea nueva.** La cabeza ya define cuál es la tarea: predecir la
siguiente subpalabra a partir de la activación. Lo que falta es que la activación **sepa** algo.

## 2. Las tres opciones, con su coste

### A) *Masked Language Modeling* (BERT)

Enmascarar tokens y predecir los originales.

**Problema real, no teórico:** el vocabulario está cerrado en 4 096 ids aprendidos y **no tiene
token `[MASK]`**. Para hacer MLM habría que reservar uno, lo que cambia `vocab_size`, invalida el
tokenizador guardado y obliga a reentrenarlo (120 s) y a rehacer la cabeza (6,5 min). Todo eso
para un objetivo que además encaja mal con la atención del fragmento: es **causal**
(`is_causal=True`, `layer_fragment.py:250`), así que un token enmascarado sólo vería su izquierda y
el «bidireccional» de BERT quedaría en el nombre.

### B) *Causal Language Modeling* (GPT)

Predecir la siguiente subpalabra.

- **Encaja con la atención existente** sin tocar una línea: el fragmento ya es causal.
- **No necesita vocabulario nuevo.**
- **Es la única opción que da una comparación limpia**: el experimento anterior ya midió esta misma
  tarea con el mismo tokenizador, el mismo corte y la misma cabeza. Cambiar sólo
  `requires_grad` del transformer de `False` a `True` convierte el resultado en la medida del
  efecto de entrenarlo.

### C) Contraste con `NcmCodeHead` (alinear activaciones con el top-1)

Entrenar el transformer para maximizar la precisión de una cabeza congelada.

**Es circular y hay que decirlo antes de que alguien lo proponga otra vez.** Si el transformer se
optimiza para maximizar el top-1 de la cabeza, y después se publica el top-1 de la cabeza como
medida de calidad, la cifra no mide modelado de lenguaje: mide cuánto se ajustó el transformer a
complacer a ese clasificador concreto. Sería el mismo tipo de falso positivo que el 34,81 % del
predictor de espacios ([`benchmarks/ncm-head-v2-training.md`](../benchmarks/ncm-head-v2-training.md) §1).

Además es frágil: el gradiente llega a través de una cabeza que no se actualiza, y el transformer
aprendería a producir activaciones que le gusten a **esa** cabeza, no representaciones útiles.

## 3. Presupuesto medido, no estimado

Corpus: 899 157 B → **467 957 tokens**, 3 656 ventanas de 128. Medido en esta máquina con el
fragmento **descongelado** y retropropagando por los 4 bloques:

| `d_model` | Parámetros del fragmento | Época medida | Épocas en 30 min |
| --- | --- | --- | --- |
| **32** (el del experimento anterior) | 41 216 | **18,4 s** | **~97** |
| 64 | 164 352 | 25,2 s | ~71 |

**El tiempo no es la restricción.** Caben casi 100 épocas, así que la elección no puede excusarse
en el presupuesto: se hacen dos corridas y se comparan.

## 4. Decisión

**Objetivo: *causal language modeling* (opción B), con `d_model=32` como corrida principal y
`d_model=64` como control de capacidad.**

El razonamiento, en orden de peso:

1. **Es la única opción que permite un A/B honesto.** El 10,49 % se midió con esta tarea, este
   tokenizador y este corte. Si el objetivo cambia, el resultado no se puede atribuir a «entrenar
   el transformer» porque hay dos variables movidas.
2. **No exige tocar el vocabulario**, que está congelado en un artefacto entrenado y validado con
   decodificación exacta en los 114 documentos.
3. **No es circular**, a diferencia de la opción C.
4. **Encaja con la atención existente**: cero cambios en `NcmBlock`.

### Corrida principal y control

- **Principal: `d_model=32`, 4 bloques, 60 épocas.** Misma arquitectura que el experimento del
  prompt 44, de modo que la única variable es `requires_grad` del fragmento.
- **Control: `d_model=64`, 4 bloques, 45 épocas.** Cuatro veces más capacidad en el fragmento. Sirve
  para distinguir «entrenar no ayuda» de «no había capacidad para que ayudara». Sin este control,
  un resultado plano se podría leer como que el entrenamiento no sirve, cuando quizá el modelo era
  demasiado pequeño.

### Criterio de convergencia (definido antes de mirar la curva)

Se considera que **ha convergido** si:

- la pérdida de **validación** baja al menos un 30 % respecto de la inicial, y
- en las últimas 5 épocas la variación de la pérdida de validación es **menor que el 2 %**.

Y se considera que **no ha aprendido nada útil** si la pérdida de validación no baja de
`ln(4096) = 8,32` (el valor de un modelo uniforme) menos un margen del 10 %, es decir **7,49**.

El criterio del ticket 3 es el que decide sobre las fases B y C: `top1_sin_espacio ≥ 15 %`. Ese
umbral **no se toca después de ver el resultado**, que es lo que lo hace un criterio y no una
excusa.

## 5. Lo que este entrenamiento NO va a demostrar

- **No** convierte a la NCM en un LLM. `d_model=32` y 41 K parámetros en el fragmento es tres
  órdenes de magnitud menos que un 0,5 B.
- **No** cierra el ADR 0024. Lo reabre con datos: la condición 1 se cumple, y las otras tres siguen
  abiertas.
- **No** dice nada sobre MLA ni sobre draft heads: esas dependen de que este paso funcione, por eso
  el prompt las bloquea condicionalmente.
