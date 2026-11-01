# ComprExIT: los estados ocultos no comprimen el contexto — **falsado por aritmética**

> Ticket 10 del prompt 59. Se falsa, y el camino hasta la falsación tiene un defecto que casi
> publica lo contrario. Se cuenta porque es la parte útil.

## La hipótesis, escrita antes de medir

Guardar un estado oculto cada `k` posiciones en vez de todas reduce el contexto **4×** sin perder
capacidad de predicción.

## La aritmética que ya la ponía en desventaja

Un id de subpalabra ocupa **2 bytes**. Un estado oculto de dimensión 64 en `float16` ocupa
**128 bytes**. La razón es **64**, no 4.

| Concepto | Bytes |
| --- | ---: |
| Un id | 2 |
| Un estado oculto fp16 (d = 64) | 128 |
| Posiciones que hay que conservar sólo para **empatar** | 1 de cada 64 |
| Posiciones que hay que conservar para **reducir 4×** | **1 de cada 256** |

Así que la pregunta no era «¿comprime?» sino «¿qué queda con 1 de cada 256 posiciones?».

## Lo que se midió

16 documentos de `examples/ncm-test-manifest.txt`, 55 346 posiciones. Para cada fracción se queda
`ids[::fraccion]`, **se reejecuta el modelo** sobre esa secuencia y se mide la precisión top-1.

| Fracción | Posiciones | Precisión top-1 | Bytes de estados | Bytes de ids | Reducción |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 (completo) | 55 346 | **37,06 %** | 7 084 288 | 110 692 | 0,02× |
| 4 | 13 831 | 14,40 % | 1 770 368 | 110 648 | 0,06× |
| 16 | 3 453 | 19,78 % | 441 984 | 110 496 | 0,25× |
| 64 (empate) | 857 | 19,25 % | 109 696 | 109 696 | **1,00×** |
| **256 (4×)** | **207** | **20,29 %** | **26 496** | **105 984** | **4,00×** |

**Umbral escrito antes de medir: 4× de reducción con al menos el 90 % de la precisión original
(≥ 33,35 %).** En el corte de 4× la precisión es **20,29 %**, que es el 54,7 % de la original.

**VEREDICTO: la hipótesis NO se cumple.** El contexto comprimido a 4× conserva la mitad de la
precisión que tenía.

## El defecto que casi lo publica al revés

La primera versión de la medición evaluaba los logits de la secuencia **completa** en menos
posiciones: se quedaba con uno de cada 256 *resultados* de una pasada que había visto todo el texto.
Así la precisión no podía bajar —era el mismo modelo, la misma pasada— y la tabla publicó
**41,70 %** con 4× de reducción, es decir **«la hipótesis SE CUMPLE»**.

Era falso. Submuestrear la evaluación **no es comprimir el contexto**: hay que volver a ejecutar el
modelo con lo que queda. Corregido, la precisión en el corte de 4× es 20,29 %, no 41,70 %.

El test `test_la_precision_cae_al_cortar_el_contexto` existe para que este defecto no pueda volver:
exige que la precisión en el corte sea **menor** que el 75 % de la completa. Si alguien reintroduce
la versión que no reejecuta el modelo, ese test falla antes que el informe.

## Un segundo defecto, de aritmética

El corte necesario para 4× se calculaba como `empate / 4`, que da 16, cuando es `empate × 4`, que da
256. Dividir en vez de multiplicar hacía parecer que el corte estaba cuatro veces **antes** del
empate cuando está cuatro veces **después**. Con la fórmula equivocada el informe habría medido la
fracción 16 y publicado una reducción de 0,25× —cuatro veces **más grande**— presentada como éxito.

## Lo que la tabla sí dice, y sirve

La precisión **no baja de forma monótona**: 9,12 % en la fracción 2, 19,78 % en la 16, 20,29 % en la
256. Eso no es ruido: al submuestrear, el texto deja de ser texto y el modelo acierta por la
distribución de fondo del vocabulario, no por contexto. La predicción de la NCM sobre texto roto es
la de un **unigrama**, y ese suelo está entre el 18 % y el 20 %.

Es un dato aprovechable: **el 37,06 % con contexto completo es 17 puntos por encima del suelo**. Eso
mide cuánto aporta de verdad el contexto, que es justo la cantidad que ComprExIT necesitaba
conservar y no conserva.

## Lo que queda abierto

- **Estados ocultos de menos dimensiones.** Todo esto es para d = 64. Con d = 8 el estado ocuparía
  16 bytes, el empate estaría en 1 de cada 8 y el corte de 4× en 1 de cada 32. No se midió: exigiría
  reentrenar el fragmento con otra dimensión.
- **Cuantizar los estados.** Los mismos 8 bytes con `int8` en vez de `float16` mueven el empate a 1 de
  cada 4. Tampoco se midió, y sin medirlo no se afirma que ayude: cuantizar un estado que sólo sirve
  para predecir puede destruir justo la parte que importa.
