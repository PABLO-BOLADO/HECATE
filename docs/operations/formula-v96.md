# La fórmula efectiva con los tres componentes, y las dos fuentes que no estaban retiradas

> **Fase 3 de la ronda 96 · T29–T40.** Reglas R84, R96, R123, R126, R136, R138, R145, R165, R169.
> **Cero generaciones.** Todo lo que hay aquí ya estaba en el árbol; lo que faltaba era leerlo con
> el instrumento que el propio árbol declara.
>
> Comando único: `python scripts/formula-v96.py` → `examples/formula-v96.json`.

## 1 · Lo que la fase pedía, y lo que salió

La fase pedía re-medir `calidad_del_banco` y `tokens_por_tarea` con el juez de tres componentes
**incluida la calibración**, y publicarlas con `fuente_retirada: false` o con la bajada.

Lo que salió es más incómodo que una re-medición: **las dos fuentes no estaban retiradas**. La
etiqueta `fuente_retirada: true` que la fórmula publica para las dos es **falsa desde la ronda 94**,
y lo es por un motivo que se puede señalar con una línea de código.

## 2 · El juez que el artefacto del ítem usa de verdad

Los dos ítems leen `examples/calidad-banco-v94-analisis.json`. Ese artefacto lo produce
`scripts/analiza-banco-v94.py`, y ahí:

| qué se lee | línea | valor |
| --- | --- | --- |
| la instancia del juez | `juez = TaskJudge()` | **el juez de tres componentes del ADR 0113** |
| la llamada | `juez.puntuar_una(tarea=…, respuesta=…, referencia=…, keywords=…)` | **sin `calibracion=`** |
| componentes efectivos | — | **2 de 3** |

El campo que la fórmula publica como `instrumento_de_la_fuente` dice, para estos dos ítems:

> *«juez de 1 componente (all-MiniLM-L6-v2, coseno, corte 0,7)»* · *«generacion original de la
> v3.6.0, NO repetida»*

Ninguna de las dos frases es el instrumento del artefacto. **Y no es que estuvieran desactualizadas:
es que nunca se contrastaron con `fuente`.** Las dos salen de `PROCEDENCIA`, una tabla escrita a mano
por ítem en `compute-capacity.py`, que describe **dónde nació el ítem** (rondas 51 y 57). `fuente`
dice dónde lee hoy. Los dos campos viajan juntos en el mismo JSON y nadie los compara.

Es el patrón de la ronda 87 —*un campo que se publica y no se lee*— con una etiqueta en lugar de un
número. Y es peor que un número, porque una etiqueta de procedencia **decide qué se puede cobrar**:
`fuente_retirada` es lo que `R136` mira.

| ítem | valor en la fórmula | margen (puntos) | `fuente_retirada` publicado | `fuente_retirada` real |
| --- | ---: | ---: | :---: | :---: |
| `calidad_del_banco` | 0,5082 | 1,9672 | sí | **no** |
| `tokens_por_tarea` | 0,380325 | 1,859025 | sí | **no** |

## 3 · El componente que falta, medido sobre el mismo denominador

La calibración **no se puede añadir al artefacto del ítem**: es de tanda y exige **confianzas
declaradas por tarea**. El volcado del ítem (`examples/calidad-banco-v94.json`, 280 generaciones,
brazo `con_instruccion` y `sin_instruccion`) **no trae `confianza`**, y el producto tampoco la
declara en la respuesta.

Sí se puede medir **cuánto vale el componente**, sobre el único volcado del proyecto que sí trae
confianzas y **sobre el mismo número de tareas**:

| con / sin la calibración de tanda | nota | Δ |
| --- | ---: | ---: |
| sin el componente (2 de 3, como el ítem) | 0,487012 | — |
| con el componente (3 de 3) | 0,526539 | **+0,039527** |

Fuente: `examples/emergence-raw-v2.json`, celda `qwen2.5-3b`, **140 tareas**; cifras publicadas en
`examples/calidad-v90.json` (`notas_por_celda["qwen2.5-3b"]`).

**El signo importa y se publica.** El componente que falta **sube** la nota: el ítem está
**sub-declarado**, no inflado. Un ítem conservador no es un ítem roto.

**Y no se cobra.** Cobrarlo exige cambiar de volcado, y eso cambia la política y el contrato de
generación a la vez: es otro sistema, y R123 prohíbe compararlo con éste. La ruta honesta es un
contrato nuevo en el que el producto declare confianza —`propuesta_con_ADR`, no un número estimado
(R124).

## 4 · `tokens_por_tarea` no tiene juez

El ticket pedía re-medirlo «con el juez vigente». **El juez no entra en ese ítem.** Lo que entra es
el **contrato de generación** —plantilla, tope, instrucción—, y el artefacto del ítem declara su
`sha256_conjunto`. Re-medir «con el juez» no es una operación: no hay nada que el juez pueda mover.

Lo que sí hay que declarar es la **resolución** (R126): el ítem se cobra con **una corrida de 140**.
Eso publica el coste de esa corrida, no *el* coste — la lección del ADR 0097, que ya retiró el
ítem una vez por esto mismo.

## 5 · Lo que la fase decide

| ítem | `fuente_retirada` antes | después | cambia el valor | cambia la capacidad |
| --- | :---: | :---: | :---: | ---: |
| `calidad_del_banco` | sí | **no** | no | **0,00** |
| `tokens_por_tarea` | sí | **no** | no | **0,00** |

**Corregir una etiqueta no es ganar un punto.** Ningún estado se mueve, y la capacidad se queda en
**69,27**. Si esta fase se leyera como una subida, sería el error de R123 con otro nombre: se habría
cambiado el instrumento y se habría llamado progreso.

Lo que sí se gana es que **R136 vuelve a mirar algo verdadero**: dos ítems que llevaban tres rondas
declarados «alimentados por un instrumento retirado» están alimentados por el juez vigente, con un
componente que el producto no puede entregar y que se publica.

## 6 · P5, contrastada

> **P5** · las dos fuentes re-medidas dan `fuente_retirada: false` y **al menos una** conserva
> **≥ 1,0** de margen.

| condición | resultado |
| --- | --- |
| las dos dan `fuente_retirada: false` | **sí** |
| al menos una conserva ≥ 1,0 de margen | **sí, las dos**: 1,9672 y 1,859025 |

**Veredicto: cumplida.** Con un matiz que se escribe al lado y no debajo: se cumple **corrigiendo una
etiqueta**, no midiendo un sistema nuevo. La ronda no gana nada de capacidad aquí, y decirlo es la
diferencia entre cerrar un ticket y cerrarlo bien.

## 7 · Presupuesto (R166)

| | declarado | ejecutado | devuelto |
| --- | ---: | ---: | ---: |
| fase 3 | 140 | **0** | **140** |

Las 140 generaciones no se gastan porque la fase resultó ser de **lectura**, no de medición nueva. El
presupuesto vuelve a la ronda, y no se gasta en otra cosa sin declararlo (R157).

## 8 · Los umbrales

**Ninguno se mueve** (R169.4). `META_TOKENS` sigue en 15,0; `META_P50_MS` en 1 430,0; el corte de
«resuelta» del juez en 0,70. Un ítem que se cobra con un umbral más blando no es el mismo ítem.

## 9 · Cómo se comprueba

```bash
python scripts/formula-v96.py                 # el artefacto y la tabla
python scripts/check-rules.py --solo-formula-efectiva   # R165, verde
python scripts/check-rules.py --solo-ablacion-nombrada  # R169, verde
python scripts/compute-capacity.py --json | grep -A 3 '"calidad_del_banco"'
```
