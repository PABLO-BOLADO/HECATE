# Fase 3 · Las dos fuentes retiradas — acta de cierre

> **Ronda 96 · PROMPT 96.** T29–T40. Reglas R84, R96, R123, R124, R126, R136, R138, R145, R165,
> **R169** (nueva). **Cero generaciones ejecutadas de las 140 declaradas** (R166: se devuelven).
>
> Verificación: `python scripts/check-fase.py 3`

## 1 · Qué pedía la fase, en una línea

Re-medir `calidad_del_banco` y `tokens_por_tarea` con el juez de tres componentes **incluida la
calibración**, y publicarlas con `fuente_retirada: false` **o con la bajada**.

## 2 · Qué salió, en una línea

**Las dos fuentes no estaban retiradas.** La etiqueta `fuente_retirada: true` la escribía a mano una
tabla de `PROCEDENCIA` que describe dónde **nació** cada ítem, y nadie la contrastaba con `fuente`.
El artefacto del que los dos ítems leen hoy lo produce un script que instancia `TaskJudge()` —el juez
del ADR 0113— y llama a `puntuar_una` **sin** `calibracion=`.

## 3 · Los tres números de la fase

| qué | cifra | fuente |
| --- | ---: | --- |
| componentes efectivos del juez en el artefacto del ítem | **2 de 3** | `scripts/formula-v96.py` → `el_juez.quien_lo_usa` |
| lo que vale el componente que falta, sobre el mismo denominador | **+0,039527** | `examples/calidad-v90.json`, celda `qwen2.5-3b`, 140 tareas |
| lo que se mueve la capacidad al corregir las dos etiquetas | **+0,00** (69,27) | `python scripts/compute-capacity.py --json` |

**Y el cuarto, que es el que importa y no es una subida:** con las dos etiquetas corregidas entran al
tablero **1,9672** y **1,8590** puntos **sin condición**. Lo que falta para R38 son **1,65**.
**Dos márgenes que lo superan por sí solos** llevaban tres rondas fuera del tablero.

## 4 · Los tickets

| ticket | estado | artefacto | qué | cifra |
| --- | --- | --- | --- | --- |
| **T29** | cerrado | `examples/formula-v96.json` | el juez con los tres componentes, incluida la calibración | **2 de 3** |
| **T30** | cerrado | `examples/formula-v96.json` | la fórmula efectiva con el componente ausente declarado | R165 verde |
| **T31** | cerrado | `examples/formula-v96.json` | re-medir `calidad_del_banco` con el juez completo | brecha **+0,039527** |
| **T32** | **falsado** | `examples/formula-v96.json` | re-medir `tokens_por_tarea` «con el juez vigente» | **el juez no entra** |
| **T33** | cerrado | `examples/margenes-v96.json` | publicar las dos con `fuente_retirada: false` | **17 de 25 disponibles** |
| **T34** | cerrado | `examples/formula-v96.json` | contrastar P5 | **cumplida** |
| **T35** | cerrado | `scripts/rojo-reglas-v96.py` | R165 con su rojo | rojo demostrado |
| **T36** | cerrado | `scripts/rojo-reglas-v96.py` | R168 con su rojo | rojo demostrado |
| **T37** | cerrado | `scripts/check-rules.py` | R169 en `check-rules.py`, con su rojo | **paso 147** |
| **T38** | cerrado | `scripts/formula-v96.py` | el presupuesto ejecutado de la fase (R166) | **0 de 140** |
| **T39** | cerrado | `docs/operations/formula-v96.md` | la fórmula efectiva, publicada | 9 § |
| **T40** | cerrado | `docs/adr/0218-la-etiqueta-era-la-que-mentia.md` | ADR 0218 · las dos fuentes re-medidas | Aceptado |

**Once cerrados, uno falsado.** El falsado es T32 y no es una errata: la fase pedía re-medir un
recuento de tokens «con el juez», y el juez no participa en un recuento de tokens. Lo que entra en
ese ítem es el **contrato de generación**, que el artefacto ya declara con su `sha256`. Re-medirlo no
era una operación pendiente: era una premisa equivocada.

## 5 · P5, contrastada

| condición | resultado |
| --- | --- |
| las dos dan `fuente_retirada: false` | **sí** |
| al menos una conserva ≥ 1,0 de margen | **sí, las dos** (1,9672 y 1,859025) |

**Veredicto: cumplida.** Con el matiz al lado y no debajo: se cumple **corrigiendo una etiqueta**, no
midiendo un sistema nuevo. La ronda no gana capacidad aquí, y decirlo es lo que impide que este acta
se lea como un avance.

## 6 · Los rojos, demostrados

`python scripts/rojo-reglas-v96.py` rompe el artefacto, comprueba el rojo y restaura:

| regla | qué se rompe | resultado |
| --- | --- | :---: |
| R169 | `causa_nombrada = «no aplica»` con el tejido perdiendo | **ROJO** |
| R169 | `umbral_de_resuelta = 0,60` para que el tejido gane | **ROJO** |
| R168 | `tareas_compuestas_resueltas.margen_puntos = 3,9836` | **ROJO** |

**Y el arnés tenía el mismo defecto que vigila.** La primera versión de `rojo-reglas-v96.py` escribía
`margen_puntos` en la raíz del JSON en vez de en la fila del ítem: el artefacto no cambiaba, R168
seguía **verde** y el script publicaba «VERDE <-- el check no caza el defecto». El rojo que no
aparece delata al que lo intenta: un arnés que no rompe nada y no lo dice es indistinguishable de un
check que no comprueba nada. Se arregló y ahora busca la clave en los tres sitios donde puede estar.

## 7 · Presupuesto (R166)

| | declarado | ejecutado | devuelto |
| --- | ---: | ---: | ---: |
| fase 3 | **140** | **0** | **140** |

No es una falta de presupuesto: es que la fase resultó ser de **lectura**. Todo lo que hacía falta ya
estaba en `examples/` desde la ronda 94, y lo que faltaba era contrastar dos campos del mismo JSON.

## 8 · Los umbrales, sin mover (R169.4)

`META_TOKENS` 15,0 · `META_P50_MS` 1 430,0 · corte de «resuelta» 0,70 · R38 +2,00 · `MINOR` 2,0.
Ninguno se toca. El paso 147 **falla** si el umbral del artefacto deja de ser 0,70: es la única forma
de que la prohibición gobierne.

## 9 · La puerta

Los cuatro números viajan juntos: **147 / 142 / 140 / 135**. El cuarto se **deriva**
(`147 − 5 − 7`). Actualizados en `scripts/verify.sh`, `docs/verify.md` y
`docs/operations/cadencia-v96.md`, y el censo `docs/operations/reglas-p96.md` gana su fila.

De paso se corrige un hueco del documento anterior: `docs/verify.md` **saltaba del paso 144 al 146**
—el 145 (R167, cota inferior) estaba en la puerta y no en la tabla—. Una tabla de pasos con un hueco
es la lista de lo que se comprueba menos un paso.

## 10 · Las cuatro lecciones, con su comando

1. **Una etiqueta de procedencia es una cifra sin unidad si nadie la contrasta.** `fuente_retirada`
   decidía qué se podía cobrar y nadie la comparaba con `fuente`.
   `python scripts/formula-v96.py`.
2. **Un componente ausente se publica, no se estima.** La calibración mueve **+0,039527** y aun así
   no se cobra: cobrarla exige cambiar de volcado, y eso es otro sistema (R123).
3. **Un rojo que no se demuestra no es un rojo.** El arnés estaba roto y se delató solo.
   `python scripts/rojo-reglas-v96.py`.
4. **La frase del artefacto también se deriva.** `lectura` decía «el único que supera los 1,65 es
   `nodos_fisicos`» con tres ítems más arriba. Ahora se construye de las filas.
   `python scripts/margenes-v96.py`.
