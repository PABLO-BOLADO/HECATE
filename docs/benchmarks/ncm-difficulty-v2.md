# La perplejidad de la NCM como gauge: no mide dificultad, y el normalizador satura

> Ticket 9 del prompt 59. Hipótesis **falsada** en su forma útil y **defecto encontrado** en el
> normalizador. La perplejidad distingue **categorías** con fuerza pero no mide **dificultad**, y la
> escala `normalizar` deja las 140 tareas en 1,0.

## Lo medido

Sobre las 140 tareas del banco, perplejidad del enunciado bajo `ncm-transformer-v1-d64.pt`:

| Estadístico | Valor |
| --- | ---: |
| Mínima | 30,63 |
| Media | 241,89 |
| Máxima | 2 119,19 |

### Correlación con la dificultad observada

Se correlaciona contra la **contención media** de las palabras clave en las 6 respuestas: una tarea
donde las células apenas aciertan palabras clave es una tarea difícil.

```text
r = −0,0656
```

**Prácticamente cero, y con el signo cambiado.** La perplejidad no predice qué tareas son difíciles.
La hipótesis del ticket no se cumple.

### AUC prediciendo la categoría

| Categoría | AUC |
| --- | ---: |
| uso_herramientas | **0,9354** |
| conocimiento | **0,7167** |
| matemáticas | 0,5642 |
| depuración | 0,4150 |
| razonamiento | 0,3996 |
| creatividad | 0,3983 |
| código | **0,0708** |

Media de `|AUC − 0,5|`: **0,2046**.

La perplejidad **sí distingue categorías**, y con fuerza — pero **en direcciones distintas**. Un AUC
de 0,94 en `uso_herramientas` y de 0,07 en `código` significa que los enunciados de herramientas le
parecen raros al modelo y los de código le parecen comunes. Eso es un detector de **registro**, no de
dificultad, y confirma lo que el módulo avisaba: mide rareza del texto.

## El defecto que encontró la medición

`normalizar(perplejidad, referencia=16)` satura: `log(241,89) / log(16) = 1,98 > 1`, así que **las
140 tareas dan 1,0000**. La característica es constante y por tanto inútil como tal.

El `referencia = 16` se eligió con la perplejidad del vocabulario uniforme en mente
(`log(4096) ≈ 8,32`), no con la del modelo real. El modelo da perplejidades de 30 a 2 119, así que
la referencia correcta para repartir ese rango está en el orden de `e` elevado a la media del log, no
en 16.

**No se cambia el número para que quede bonito.** Se declara: con la referencia vigente, la
característica normalizada es constante. Si alguien la quiere usar, tiene que calibrar la referencia
contra **este** corpus, y eso es trabajo del ticket 12 (NCM-Surprise-Router), que sí necesita el
número útil.

## Lo que este resultado **no** dice

- **No dice que la perplejidad no sirva para nada.** Dice que no mide dificultad. Como detector de
  registro funciona con AUC 0,94 en una categoría y 0,93 invertido en otra.
- **No toca el clasificador léxico.** `Requisitos::estimar` sigue con su cobertura del 98,6 % medida
  en el prompt 51; no se ha cambiado ni una línea. La cobertura se mantiene al 100 % **porque no se
  añadió la característica**, y eso hay que decirlo así en vez de apuntarse el mérito.
- **No invalida los 2,731 bits/byte del NCM.** La entropía cruzada del modelo sobre el corpus
  congelado es una pregunta distinta de la perplejidad sobre enunciados del banco. Aquella cifra se
  midió sobre `examples/ncm-test-manifest.txt` y su huella vive en `examples/ncm-entropy.json`;
  esta se mide sobre el banco de 1 000 tareas, que no forma parte de ese manifiesto.

## Por qué falla, y era previsible

El módulo lo dejó escrito antes de medir: **perplejidad mide rareza del texto, no dificultad de la
tarea**. «Demuestra que la raíz de 2 es irracional» usa vocabulario común y es difícil; «¿cuál es el
resultado de `zlib.crc32(b'x')`?» usa jerga y es trivial. La medición confirma el aviso.

## La decisión

**No se integra en `Requisitos::estimar`.** El código de `difficulty.py` se conserva con sus tests
porque la medición es el resultado, y porque el ticket 12 lo necesita con la referencia calibrada.

## Reproducir

```bash
python scripts/measure-ncm-difficulty.py --json examples/ncm-difficulty.json
```
