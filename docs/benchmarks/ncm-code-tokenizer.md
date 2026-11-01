# Tokenizador de código guiado por la predicción: **se cumple**, y aun así no es gratis

> Ticket 8 del prompt 59. Es el **primer resultado positivo** de la Fase 1. Se publica con su
> coste al lado, porque la reducción de tokens es real y el precio también.

## Qué se midió

Corpus: `examples/ncm-code-manifest.txt`, 12 ficheros de código del propio repositorio (8 `.rs`
elegidos por regla mecánica, 4 módulos Python del NCM). 466 352 B, 260 446 tokens BPE. Cada fichero
con su SHA-256 en `examples/ncm-code-tokenizer.json`.

Mecanismo: agrupar posiciones consecutivas mientras la NCM acierte la siguiente. Un grupo = un
token emitido. Tope de 8 posiciones por grupo, porque un grupo mayor que 8 no cabe en un `u16`.

| Variante | Grupos | Reducción | Longitud media | Grupos de uno |
| --- | ---: | ---: | ---: | ---: |
| BPE (vara) | 260 446 | — | 1,00 | — |
| **Estricta** (sin pérdida) | **155 457** | **40,31 %** | 1,68 | 101 970 |
| Relajada (1 fallo por grupo) | 79 744 | 69,38 % | 3,27 | 3 |

**Umbral escrito antes de medir: 25 %.** Se alcanza con la variante estricta, que es la única que se
reconstruye sin pérdida. **VEREDICTO: la hipótesis SE CUMPLE.**

## Por qué la estricta se cree y la relajada no

La estricta agrupa **sólo** cuando el modelo acierta en todas las posiciones del grupo. El grupo se
puede deshacer con el mismo modelo: no se pierde nada. Su 40,31 % es un ahorro real.

La relajada admite un fallo por grupo porque asume que el decodificador puede corregirlo con el
contexto siguiente. **Ese decodificador no existe todavía.** Sus 69,38 % son el tamaño de la
oportunidad, no una cifra que se pueda usar. Publicarla sin decirlo sería contar como resultado algo
que sólo está medido.

La diferencia entre las dos (los 101 970 grupos de uno de la estricta frente a los 3 de la relajada)
dice dónde está el problema: el acierto del modelo está **disperso**. Con un 37,1 % de top-1 medido
en el ticket 6, la probabilidad de encadenar ocho aciertos seguidos es ínfima, y de ahí que la
estricta rara vez llegue al tope.

## El coste: el modelo pesa seis veces el corpus

Y aquí está lo que la cifra sola no dice:

| Concepto | Bytes |
| --- | ---: |
| Corpus de código medido | 466 352 |
| Fragmento NCM (3 capas, d=64) | **2 783 281** |
| Ahorro en la representación (2 B/token) | 209 978 |

El corpus entero pesa **seis veces menos** que el modelo que hace falta para leerlo. Sobre este
corpus, el tokenizador **no se paga**: cuesta 2,78 MB para ahorrar 0,21 MB.

**Punto de equilibrio:** 2 783 281 / 209 978 ≈ **13,3 corpus como éste**, es decir unos **6,2 MB**
de código antes de que el ahorro cubra el modelo. Por debajo de eso, es más barato no comprimir.

Esto no invalida la hipótesis —la hipótesis habla de tokens, y se cumple— pero cambia la conclusión
práctica: **no es un tokenizador para un documento, es una compresión para un archivo.** El uso
correcto es un nodo que ya tiene el modelo cargado para otra cosa y lo reutiliza para codificar el
corpus; el uso incorrecto es meter 2,78 MB de modelo en una CLI para ahorrar 200 KB.

## Lo que queda abierto, con nombre

- **El decodificador de la variante relajada.** Sin él, los 69,38 % no son utilizables. Sería un
  módulo que recibe los grupos y el modelo y reconstruye el texto corrigiendo un fallo por grupo.
- **El tope de 8 es arbitrario.** Se eligió por el `u16`, no por medición. Con tope 4 la estricta
  agruparía menos; con tope 16, más. No se barrió.
- **Corpus pequeño.** 466 KB de 12 ficheros. La cifra es cierta para este manifiesto y no se
  extrapola a un repositorio entero sin volver a medir.
