# Cierre de la fase 2 · H3 · el juez, y las dos categorías que no pueden aprobar

> **Ronda 95** · fase 2 · tickets **T17–T24** · 8 de 8 cerrados · **0 generaciones**.
>
> Artefactos: [`formula-efectiva-v95.json`](../../examples/formula-efectiva-v95.json) ·
> [`juez-v95.json`](../../examples/juez-v95.json) ·
> [`hoja-ciega-creatividad-v95.json`](../../examples/hoja-ciega-creatividad-v95.json) ·
> [ADR 0210](../adr/0210-la-nota-se-paga-en-longitud.md).

## 1 · Los ocho tickets

| ticket | estado | artefacto | qué | cifra |
| --- | --- | --- | --- | ---: |
| **T17** | cerrado | [`formula-efectiva-v95.json`](../../examples/formula-efectiva-v95.json) | la fórmula efectiva, publicada | pesos **0,5 / 0,5**, suma **1,00** |
| **T18** | cerrado | [`juez-v95.json`](../../examples/juez-v95.json) | el techo por categoría | `creatividad` y `depuracion` **0,6000** |
| **T19** | cerrado | [`juez-v95.json`](../../examples/juez-v95.json) | la contradicción de `depuracion` | referencia **0** · modelo **8** |
| **T20** | cerrado | [ADR 0210](../adr/0210-la-nota-se-paga-en-longitud.md) | ¿modelo, juez o enunciado? | **el juez mide formato** |
| **T21** | cerrado | [`formula-efectiva-v95.json`](../../examples/formula-efectiva-v95.json) | el precio de la calibración ausente | **`[0,4066, 0,6066]`** |
| **T22** | cerrado | [`hoja-ciega-creatividad-v95.json`](../../examples/hoja-ciega-creatividad-v95.json) | la hoja ciega, emitida y sin rellenar | **20 filas vacías**, selladas |
| **T23** | cerrado | [`juez-v95.json`](../../examples/juez-v95.json) | la fórmula, los techos y el veredicto | publicado |
| **T24** | cerrado | [ADR 0210](../adr/0210-la-nota-se-paga-en-longitud.md) | ADR con las cinco secciones | aceptado, fila en el índice |

## 2 · La fórmula efectiva (T17)

$$0{,}5 \times 0{,}6056 \;+\; 0{,}5 \times 0{,}4108 \;=\; \mathbf{0{,}5082}$$

**Recalculada y cuadra hasta la cuarta cifra.** Los pesos efectivos suman **1,00** y el factor del
reparto (`0,4/0,8`) está publicado. **Precio de la ausencia de la calibración: la nota podría ir de
0,4066 a 0,6066.** No se rellena: `medido: false` con el comando literal que lo mediría.

## 3 · La contradicción de `depuracion` (T18 y T19)

| quién | nota | `correccion` | `razonamiento` | caracteres |
| --- | ---: | ---: | ---: | ---: |
| la referencia | 0,6000 | **1,0000** | **0,2000** | **22** |
| el modelo | 0,6415 | 0,5994 | **0,6837** | **406** |

**Las dos cifras eran ciertas y medían sujetos distintos.** La referencia **acierta la corrección al
100 % y no aprueba**, porque una respuesta de 22 caracteres no declara pasos.

Tres tareas, una por una:

| tarea | referencia | modelo |
| --- | --- | --- |
| `d03` | nota 0,60 · corr 1,00 · raz 0,20 · **18 chars** | nota **1,00** · corr 1,00 · raz 1,00 · **832 chars** |
| `d07` | nota 0,60 · corr 1,00 · raz 0,20 · 20 chars | nota **0,96** · corr 1,00 · raz 0,92 · 709 chars |
| `d15` | nota 0,60 · corr 1,00 · raz 0,20 · 34 chars | nota **0,92** · corr 0,83 · raz 1,00 · 616 chars |

## 4 · El hallazgo (T20)

$$r(\text{chars}, \texttt{razonamiento}) = \mathbf{+0{,}6598} \qquad r(\text{chars}, \texttt{correccion}) = \mathbf{+0{,}1093} \quad (n = 140)$$

**Veredicto único (R75):** *el juez mide formato y no corrección* en `depuracion` y `creatividad`.
Descartado «el banco está mal formado» (`matematicas` acierta **20 de 20**) y descartado «el juez está
bien» (el techo de `depuracion` cae por la **forma de la referencia**, no por la tarea).

**Lo que le hace a la ronda:** los dos ítems que quería mover —`tokens_por_tarea` y
`calidad_del_banco`— **tiran en direcciones opuestas, y el juez es el que los ata**. **P4 queda en
riesgo alto de falsación y se dice antes de medirla.**

## 5 · La hoja ciega (T22)

`examples/hoja-ciega-creatividad-v95.json`: **20 filas, 20 vacías**, sin la nota del juez, sin
corrección y sin razonamiento, selladas con
`sha256 a1ff3099154f3ae502e5cb6552ae06893194de19336754d541dba32bb910aabe`.

**El ingestor se niega, y se ha visto negarse:**

```text
HOJA NO ACEPTABLE
  - 20 fila(s) sin etiqueta valida (x01, x02, x03, x04, x05...)
  - 20 fila(s) sin persona (x01, x02, x03, x04, x05...)
El hueco sigue declarado. No se rellena con una heuristica (R124).
```

**La etiqueta la pone una persona o el hueco sigue** (R125). Quince minutos humanos, y el
`+0,2858` de `cobertura_de_categorias` sigue **sin cobrarse**.

## 6 · R165 entra en la puerta

| qué | antes | después |
| --- | ---: | ---: |
| banderas `--solo-*` | 111 | **112** |
| comprobaciones del registro | 111 | **112** |
| `regla_con_hueco` | 43 | **44** |
| `STEP_TOTAL` | 142 | **143** |
| los cuatro números | 142 / 137 / 135 / 130 | **143 / 138 / 136 / 131** |

**Sabe fallar:** sin `pesos_efectivos`, con pesos que no suman 1,00, o con una nota recalculada que
no coincide, sale en rojo.

## 7 · Lo que la fase 3 tiene en la mano

- **140 generaciones** para el eje de capacidad, con **p95 de 13 s** en dos categorías: la ronda de
  generación es lenta y el presupuesto de tiempo no es solo de generaciones.
- los dos bancos ciegos **sin sellar todavía** (T26 los sella antes de la primera generación).
- **`razonamiento` con `r = 0,66`**: el eje de capacidad también lo usará, y conviene saber que el
  instrumento paga longitud antes de interpretar cualquier subida.
