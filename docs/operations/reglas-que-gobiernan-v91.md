# Las reglas que gobiernan · ronda 91

> R145: toda regla nueva entra en el gate con su comprobación, y esa comprobación se ejecuta contra el
> árbol real en la misma ronda que crea la regla. Este documento es el recuento y la lista de las que
> no. El prompt 91 creó siete reglas nuevas (**R142** a **R148**).

## El recuento

| | |
| --- | ---: |
| reglas creadas en esta ronda | **7** |
| reglas que gobiernan | **7** |
| reglas que no | **0** |

`creadas = 7 · gobiernan = 7 · no = 0`

Las siete se ejecutan como pasos **121 a 127** de `scripts/verify.sh`, y cada una se probó **a la
inversa** con un artefacto malo antes de darla por buena (condición 4 del ADR 0186: fabricar el caso
malo). La prueba inversa dio **7 de 7** en rojo.

| regla | qué comprueba | paso | prueba inversa | ¿gobierna? |
| --- | --- | ---: | --- | --- |
| **R142** | el instrumento que mide el producto es el del producto: `tokens_por_tarea_medidos` / `tokens_por_tarea_del_producto` con banda [0,9; 1,1] o `no_comparable` | 121 | cociente 3,16 con banda puesta → rojo | **sí** |
| **R143** | la intervención sobre tokens publica `tokens_antes`, `tokens_despues`, `nota_antes`, `nota_despues`, las **3** variantes y los **3** sumandos del neto | 122 | artefacto sin `puntos_netos` ni la variante con razonamiento → rojo | **sí** |
| **R144** | ningún eje entra en la fórmula si su curva lo desmiente: `invertido` calculado y `entra_en_la_formula` coherente | 123 | `invertido: true` con `entra_en_la_formula: true` → rojo | **sí** |
| **R145** | este documento existe, publica `creadas`/`gobiernan` y nombra **R142** a **R148** | 124 | documento sin `creadas` → rojo | **sí** |
| **R146** | el trade calidad/tokens se decide en la curva: ≥ 4 puntos con `tokens`/`nota`/`puntos_netos` y `optimo` declarado | 125 | 2 puntos sin `optimo` → rojo | **sí** |
| **R147** | el techo se recalcula en la ronda que mueve un margen, con `delta_del_techo` y dirección | 126 | documento sin tabla de márgenes → rojo | **sí** |
| **R148** | el hardware se re-decide con la cifra de hoy, con las cuatro partes y la que falta | 127 | documento con la cifra del año anterior → rojo | **sí** |

## La que gobierna y **no** estaba gobernando: R136

**R136** no es de esta ronda —la creó la 90— pero R145 la obliga a ejecutarse, y al ejecutarla sale
**verde**:

```
. fuente vigente: 7 items retirados, todos declarados en un ADR
```

El ADR 0186 anticipaba que seguiría roja hasta T50. No lo estaba, y ese verde **no es conformidad**:
la condición de fallo de R136 es *«hay ítems retirados que ningún ADR nombra»*, y el ADR 0174 los
nombra a los siete. Es decir, **R136 comprueba que la excepción esté documentada, no que la
prohibición se cumpla**. Su condición de fallo era alcanzable solo mientras nadie escribiera la
excepción.

No se cambia R136 a mitad de ronda —sería reescribir el termómetro después de leerlo— sino que se
**decide el contenido** (ADR 0190): se cobran los dos ítems que esta ronda re-midió. R136 pasa a
gobernar el caso real sin tocar su texto, porque ya no hay ítems que incumplan entre los medidos.

## Las que gobiernan de verdad, y las que solo existen

Las 141 reglas anteriores no se cuentan una por una aquí (ADR 0186, *lo que no hace*). Lo que se
publica es que **las siete de esta ronda se ejecutan**, y que una de las antiguas —R136— pasó de
estar verde sin gobernar a gobernar por decisión, no por texto.

## Reproducir

```bash
.venv/Scripts/python.exe scripts/check-rules.py                      # las 12 + las 7 nuevas
.venv/Scripts/python.exe scripts/check-rules.py --solo-reglas-gobiernan
bash scripts/verify.sh                                               # pasos 121-127
```
