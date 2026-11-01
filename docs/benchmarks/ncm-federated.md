# NCM federada: el residuo entre nodos ahorra el 60,45 % — **se cumple**

> Ticket 7 del prompt 59. Cierra la Fase 1. La hipótesis aguantó, y la letra pequeña importa tanto
> como la cifra.

## La hipótesis, escrita antes de medir

Enviar el **residuo** de rango de la NCM en vez del documento reduce el tráfico entre nodos en al
menos un **30 %**, y el receptor reconstruye el texto exacto porque tiene el mismo modelo.

## Lo que se midió

16 documentos de `examples/ncm-test-manifest.txt`, 123 662 B de texto, compresor zstd nivel 19.

| Concepto | Bytes |
| --- | ---: |
| Texto original | 123 662 |
| **Residuo de rango comprimido** | **48 903** |
| Ahorro | **60,45 %** |

**Umbral escrito antes de medir: 30 %.** Se alcanza con 30 puntos de margen.
**VEREDICTO: la hipótesis SE CUMPLE.**

Ningún documento ahorra menos que su propio tamaño: los 16 ahorran, y el test
`test_el_residuo_es_menor_que_el_texto_en_cada_documento` lo exige para que un agregado positivo no
tape un caso negativo.

## La reconstrucción: exacta, y sólo en la muestra

El residuo de rango dice «el id real fue el `r`-ésimo en el orden del modelo». Para deshacerlo el
receptor necesita el orden, y el orden depende del prefijo. Así que decodifica **autoregresivamente**:
reconstruye una posición, la añade al prefijo, vuelve a preguntar.

Sobre los 55 346 tokens del manifiesto eso son 55 346 pasadas del modelo. **La reconstrucción exacta
se comprobó sobre las primeras 200 posiciones de cada documento: 16 de 16 exactas.** La cifra de
tráfico se mide sobre el corpus entero.

Esa separación se publica tal cual, y no por escrúpulo: extrapolar «exacto en 200 posiciones» a
«exacto en 55 346» es exactamente el tipo de afirmación que este repositorio ya pagó caro. Si el
decodificador se rompe en la posición 40 000, la muestra de 200 no lo habría visto.

## Por qué esto es federado y no compresión

La diferencia es **quién paga el modelo**, y es la única que importa:

| | Compresión | Federado |
| --- | --- | --- |
| El que lee necesita el modelo | sí | sí |
| El modelo viaja con el mensaje | no aplica | **no**, ya está en el otro nodo |
| Coste marginal del modelo | — | **cero** |

Ese cero marginal es lo que cambia la conclusión. El mismo residuo de 48 903 B que en el ticket 6 no
compensaba porque el modelo pesa 2 783 281 B, aquí **sí** compensa: el modelo no se envía.

## La letra pequeña: 596 paquetes para amortizar

Y si el receptor **no** tuviera el modelo, la cuenta se da la vuelta:

| Concepto | Bytes |
| --- | ---: |
| Ahorro por paquete (media de los 16) | 4 672 |
| Modelo | 2 783 281 |
| **Paquetes para amortizarlo** | **595,7** |

Es decir: por debajo de unos **2,8 MB de tráfico acumulado**, federar cuesta más que no federar. Un
enjambre que se intercambia cuatro documentos ahorra cero y paga 2,78 MB. El uso correcto es un nodo
que ya tiene el fragmento cargado por otra razón; el uso incorrecto es el que se pone a ello para
ahorrar 50 KB.

## Lo que queda abierto, con nombre

- **La reconstrucción del corpus completo.** Sin medir. Exigiría un decodificador con caché de
  prefijo, que es trabajo de ingeniería, no de medición.
- **La latencia.** 596 paquetes de media son 596 decodificaciones autoregresivas. El coste en CPU no
  se midió, y una compresión que ahorra bytes y multiplica por cien el tiempo de pared no es una
  victoria sin más.
- **El caso de un nodo con otro modelo.** Todo esto asume fragmento idéntico en los dos extremos. Con
  fragmentos distintos el orden cambia y el rango no significa lo mismo: sería otra medición.
