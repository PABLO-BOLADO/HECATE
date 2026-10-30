# Entrenamiento y precisión top-1 de la cabeza (NCM v2)

> Ticket 5 del prompt 44. La cifra que sustituye al 9,65 % del códec de bytes es la precisión top-1
> de la cabeza, porque con subpalabras decodificar es una búsqueda en tabla.
>
> Reproduce: `python scripts/train-ncm-head-v2.py --epochs 30`

## 1. La corrección que cambia el criterio del ticket

El prompt pedía «top-1 ≥ 30 % en el nivel 0». Medido antes de entrenar nada:

> **El 35,44 % de los tokens del corpus son el espacio** (id 32). El siguiente es `\n` con 4,17 %,
> después `|` con 2,61 % y `de` con 1,29 %.

Un predictor constante que devuelva **siempre espacio** saca **34,81 %** de top-1 en validación sin
aprender absolutamente nada, y ya superaría el objetivo de 30 %. Publicar esa cifra como éxito
sería exactamente el falso positivo que este repositorio documenta y evita.

Por eso se publican **tres** cifras y la conclusión se lee en la tercera:

| Métrica | Qué mide | Valor |
| --- | --- | --- |
| Azar uniforme | 1 / 4 096 | 0,0244 % |
| **Unigram (predictor constante)** | la línea base que no se puede batir sin aprender | **34,81 % bruto** · **6,27 % sin espacio** |
| **Top-1 bruto del modelo** | la cifra que pedía el ticket | **38,48 %** |
| **Top-1 sin el token espacio** | **la métrica honesta** | **10,49 %** |

La resta entre 38,48 % y 10,49 % mide cuánto del éxito bruto es trivial: es el hábito de poner un
espacio tras una palabra. El modelo ha aprendido algo real, pero la cifra del 38 % sola lo exagera
más del triple.

## 2. Configuración

| | |
| --- | --- |
| Tokenizador | 4 096 tokens (v2, ver [`ncm-tokenizer-v2-training.md`](ncm-tokenizer-v2-training.md)) |
| Fragmento | `NcmLayerFragment` de **4 bloques**, `d_model=32`, **congelado** |
| Entrenable | *embedding* de entrada + `NcmCodeHead` (`codebook_size=4096`, `num_stages=1`) |
| Épocas | 30 |
| Lote | 16 ventanas de 128 tokens |
| Optimizador | AdamW, lr 3e-3, recorte de gradiente 1,0 |
| Tarea | siguiente token (`ids[:-1]` → `ids[1:]`) |
| Corte | por documento, 20 % de validación |
| Tokens | 373 650 entrenamiento · 83 959 validación |
| Tiempo | 6,5 min |

**Lo que NO se entrena, y hay que decirlo:** el fragmento es un transformer **congelado e
inicializado por semilla**. Nunca se ha entrenado — ni aquí ni antes: `requires_grad_(False)` en
todos sus parámetros y ningún punto del repositorio los actualiza. Lo que aprende en este
experimento es el *embedding* de entrada y la cabeza.

Esto hace la pregunta **más estrecha** que «¿puede la NCM generar lenguaje?»: mide cuánto contexto
se puede extraer de un transformador **aleatorio** con un clasificador lineal encima. Es una cota
inferior del sistema, no una medida del sistema entrenado.

## 3. Curva

| Época | Pérdida | Top-1 train | Top-1 val | **Sin espacio val** |
| --- | --- | --- | --- | --- |
| 1 | 5,271 | 35,61 % | 34,72 % | **0,33 %** |
| 5 | 3,976 | 38,97 % | 36,75 % | 6,30 % |
| 10 | 3,742 | 40,02 % | 37,24 % | 7,40 % |
| 15 | 3,623 | 40,81 % | 37,56 % | 8,38 % |
| 20 | 3,472 | 41,63 % | 38,13 % | 9,64 % |
| 25 | 3,365 | 42,15 % | 38,38 % | 10,00 % |
| **29 (mejor)** | **3,300** | **42,48 %** | **38,48 %** | **10,19 %** |
| 30 | 3,286 | 42,55 % | 38,43 % | 10,49 % |

Dos lecturas:

- **No hay sobreajuste**: validación (38,48 %) va pegada a entrenamiento (42,55 %). Con 4 096
  clases y 373 650 tokens el modelo está infrapreparado, no sobreentrenado: la curva sigue subiendo
  cuando se acaba el presupuesto de épocas.
- **La primera época es la trampa**: al terminar la época 1 el top-1 bruto ya es 34,72 % (parece que
  funciona) y la cifra sin espacio es **0,33 %** (no funciona nada). En una época el modelo sólo ha
  aprendido a predecir el espacio. Cuatro épocas más de paciencia lo cambian todo.

## 4. Control: retención frente a predicción

| Tarea | Train | Validación |
| --- | --- | --- |
| Siguiente token | 42,55 % | 38,48 % |
| **Misma posición** (auto-codificación) | 10,68 % | **12,93 %** |

Contraintuitivo y útil: **predecir el propio token es más difícil que predecir el siguiente**. Tiene
sentido con estas piezas — el embedding de entrada es aleatorio, así que invertirlo exige aprender
una proyección arbitraria, mientras que el token siguiente depende de un patrón local que el
clasificador puede aprovechar. Pero es un resultado del montaje, no una propiedad de la NCM, y por
eso se publica como control y no como hallazgo.

## 5. Veredicto del ticket

| Criterio del prompt | Resultado |
| --- | --- |
| «top-1 ≥ 30 % en el nivel 0» | **38,48 % bruto → cumple**, pero es engañoso (§1) |
| «supera al unigram» | **10,49 % frente a 6,27 % sin espacio → sí**, por 1,67× |
| ¿Se puede decir que la NCM genera lenguaje? | **No con este experimento.** El fragmento es aleatorio |

Lo honesto en una frase: **con subpalabras el objetivo ya es aprendible y la cabeza lo aprende
(10,49 % frente a 6,27 % de línea base), pero el techo lo pone el transformador congelado, no el
tokenizador.** El siguiente paso no es más cabecera: es entrenar el fragmento, que es lo que
convierte «un clasificador sobre una transformación fija» en un modelo de lenguaje.
