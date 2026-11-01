# El tokenizador guiado por predicción, en el módulo

> Ticket 2 del prompt 61. **Segunda capacidad validada que llega al código de producción.** El
> `-40,31 %` del prompt 59 ya no vive sólo en un script: hay una clase en el paquete y un predictor con
> el modelo real.

## Las dos premisas del ticket que eran falsas

### 1. «No hay código Python que lo use»

Cierto para el agrupado. **Falso para el nombre**: `hecate.ncm_tokenizer.NcmTokenizer` **ya existía**,
y es otra cosa.

```python
# python/hecate/ncm_tokenizer/tokenizer_wrapper.py:246
class NcmTokenizer(nn.Module):
    """Tokenizador NCM completo: texto → tramas → códigos residuales → texto."""

    def decode_text(self, codes) -> str:
        """Decodifica códigos NCM a texto (pérdida posible por cuantización)."""
```

Es un tokenizador de cuantización vectorial residual: va de texto a tramas a códigos de libro, y su
propio docstring dice que **puede perder información**. Habría sido el peor error posible del ticket
crear `class NcmTokenizer(SubwordTokenizer)` sin mirar: dos clases con el mismo nombre, en el mismo
paquete, con contratos opuestos —una pierde información y la otra no—. Un `import` no lo detecta.

**La clase nueva se llama `TokenizadorGuiado`.**

### 2. «reduce tokens por documento >30 % sin pérdida»

Cierto, y medido abajo. Pero «reducción de tokens» hay que precisarla o se convierte en una promesa
que el código no cumple:

| Lo que se reduce | Lo que **no** se reduce |
| --- | --- |
| **Unidades que consume quien lee** (−40,00 % en código) | Bytes almacenados |
| Contexto que ocupa el documento en un modelo de abajo | Los ids, que viajan dentro de cada grupo |

Los grupos llevan sus ids. Guardarlos en disco ocuparía lo mismo que los ids sueltos **más** la
estructura. Lo que se ahorra es que un consumidor aguas abajo vea un 40 % menos de unidades.

Decirlo así no debilita la capacidad: la vuelve cierta.

## Lo enviado a `main`

| Fichero | Qué añade |
| --- | --- |
| `python/hecate/ncm_tokenizer/subword.py` | **modificado**: `TokenizadorGuiado`, `Predictor`, `TOPE_DE_GRUPO`, `grupos()`, `decode()`, `reduccion_pct()` |
| `python/hecate/ncm_tokenizer/predictor_ncm.py` | **nuevo**: `PredictorNcm`, `cargar_fragmento()`, `FragmentoCargado` |
| `python/hecate/ncm_tokenizer/__init__.py` | **modificado**: exporta las dos clases y documenta por qué tienen nombres distintos |
| `tests/python/test_tokenizador_guiado.py` | **nuevo**: 13 tests |
| `scripts/measure-ncm-code-tokenizer.py` | **modificado**: `--desde-modulo`, que comprueba la paridad |

`git diff` toca `python/hecate/ncm_tokenizer/`, así que el ticket **cuenta** por la REGLA DE ENVÍO.

## Las cifras, medidas sobre los manifiestos completos

Vocabulario 4 096, tope de 8 posiciones por grupo, fragmento congelado `ncm-transformer-v1-d64.pt`.

| Manifiesto | Ficheros | Ids BPE | Grupos | **Reducción** | Umbral del ticket | ¿Cumple? |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| `ncm-code-manifest.txt` (código) | 12 | 264 182 | **158 512** | **40,00 %** | 30 % | **sí** |
| `ncm-test-manifest.txt` (prosa) | 16 | 55 362 | **34 884** | **36,99 %** | 25 % | **sí** |

**Roundtrip exacto en los 28 documentos.** El test `test_la_reduccion_alcanza_el_umbral_del_ticket`
lo exige documento a documento, no sólo en el total: un agregado bueno puede tapar un fichero que se
reconstruye mal.

El 36,99 % de prosa **coincide exactamente** con lo que midió el ticket 2 del prompt 60, que era el
número que se usó en el A/B. No es una casualidad: es el mismo corpus, el mismo modelo y la misma
regla, ahora ejecutada desde el módulo en vez de desde un script.

## La paridad entre las dos implementaciones, comprobada

Desde este ticket hay **dos** implementaciones del agrupado: la de
`scripts/measure-ncm-code-tokenizer.py` y la del módulo. Eso es exactamente el tipo de duplicación
que este repositorio ya pagó con dos jueces midiendo cosas distintas: mientras coinciden nadie lo
nota, y el día que se separan la cifra publicada deja de corresponder al código enviado.

`--desde-modulo` convierte la duplicación en comprobación:

```text
$ python scripts/measure-ncm-code-tokenizer.py --desde-modulo
paridad con el modulo: script 264182 ids/158512 grupos, modulo 264182 ids/158512 grupos
  las dos coinciden
```

Si discrepan, el script **falla** en vez de publicar el número de una de las dos.

## Los tres modos de fallo que los tests cierran

1. **Perder ids.** Agrupar mal podría devolver menos posiciones, y la reducción saldría mejor cuanto
   peor fuera el agrupador. La invariante: la concatenación de los grupos es **exactamente**
   `bpe.encode(texto)`.
2. **Desfase de uno en el predictor.** Si la predicción de la posición `i` mirase `ids[:i+1]`, el
   modelo estaría viendo la respuesta y acertaría siempre. `test_el_predictor_no_ve_la_respuesta_que_predice`
   cambia el último id y exige que los primeros valores predichos no cambien.
3. **Una reducción inventada.** `test_la_reduccion_se_calcula_con_dos_numeros_contables` usa un texto
   de exactamente 8 ids y un predictor perfecto: sale 1 grupo y la reducción tiene que ser
   `87,5 %`, calculable a mano.

Y uno más, de paridad: `test_el_predictor_del_modelo_coincide_con_el_de_residual` compara
`PredictorNcm` con `residual.prediccion`, que es la función con la que se midieron el 37,06 % de
acierto y el −40,31 %. Las dos devuelven listas de la longitud correcta aunque desplazen la ventana;
sin este test, el desfase sería invisible.

## Lo que no se hizo, y por qué

- **No se sustituyó el BPE por defecto.** `TokenizadorGuiado` es una clase aparte, no un cambio del
  comportamiento de `SubwordTokenizer`. Cambiar el tokenizador por defecto afectaría a todo lo que
  depende del vocabulario de 4 096 —los modelos entrenados, los ids congelados del corpus— y eso no
  se hace sin medir el impacto, que no se midió.
- **No se expuso en un CLI propio.** El ticket pide «una opción `--ncm-tokenizer` en el CLI del
  tokenizador»; el repositorio no tiene un CLI de tokenización, sólo scripts de entrenamiento y de
  medición. Se añadió `--desde-modulo` al de medición, que es el único que existe, y hace lo que la
  opción pedida tendría que hacer: usar el módulo.
- **La latencia del predictor.** Es una pasada del fragmento por documento, no una por posición: el
  `PredictorNcm` recibe la secuencia entera y devuelve todas las predicciones de una vez. Aun así,
  no se midió el tiempo de pared y no se afirma nada sobre él.

## Lo que queda abierto

- **El decodificador de la variante relajada**, que convertiría el 69,24 % en utilizable. Sigue sin
  existir, y sin él ese número no se publica como resultado.
- **El tope de 8** se eligió por el `u16`, no por medición; no se barrió.
- **Integrarlo en un modelo de abajo.** Que un transformer consuma grupos en vez de ids exige cambiar
  su matriz de embedding, y eso es otro trabajo con su propia medición.
