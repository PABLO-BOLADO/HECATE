# Cierre de la fase 4 · ronda 93

- **Ronda:** 93 · **Fecha:** 2026-11-20 · **Fase:** 4 · **Tickets:** T36–T43
- **Presupuesto:** **0 generaciones** declaradas · **0 ejecutadas**. Toda la fase lee del árbol.
- **Reglas:** R146, R107, R152, R154 · **ADR:** [0199](../adr/0199-contract-three-params.md) · [0201](../adr/0201-truncated-arm.md)

## 1 · Qué se cierra

| ticket | estado | artefacto | qué se cierra |
| --- | --- | --- | --- |
| **T36** | cerrado | [curva-brevedad-v93.json](../../examples/curva-brevedad-v93.json) | el neto en puntos de los dos brazos y el recuento de puntos de la curva |
| **T37** | propuesta_con_ADR | [curva-brevedad-v93.json](../../examples/curva-brevedad-v93.json) | el óptimo no se puede localizar: no hay curva |
| **T38** | propuesta_con_ADR | [formato-por-categoria-v93.json](../../examples/formato-por-categoria-v93.json) | el diagnóstico por categoría cubre 2 de 7 |
| **T39** | propuesta_con_ADR | [formato-por-categoria-v93.json](../../examples/formato-por-categoria-v93.json) | el formato corto no se puede medir sin T38 |
| **T40** | propuesta_con_ADR | [formato-por-categoria-v93.json](../../examples/formato-por-categoria-v93.json) | la nota con formato corto no se puede contrastar sin T39 |
| **T41** | cerrado | [contrato-definitivo-v93.json](../../examples/contrato-definitivo-v93.json) | **el contrato, decidido** |
| **T42** | propuesta_con_ADR | [contrato-definitivo-v93.json](../../examples/contrato-definitivo-v93.json) | los seis ítems piden 140 tareas y hay 35 |
| **T43** | cerrado | [fase-4-closures-v93.md](fase-4-closures-v93.md) | el cierre de la fase |

**Cinco de ocho no se pueden medir con el presupuesto de esta fase, y los cinco se declaran.** Ese es
el resultado correcto de una fase a la que R157 le asigna cero generaciones: lo que no cabe se dice, no
se rellena.

## 2 · El resultado que ordena la fase: el tope, aislado

Mismo brazo (`con_instruccion`), **mismas 35 tareas**, y solo cambia el tope. Es el A/B más limpio que
esta ronda permite y aísla el **segundo parámetro del contrato**.

| tope | nota | acierto | tokens media | truncado |
| ---: | ---: | ---: | ---: | ---: |
| 96 (ronda 92) | 0,6535 | **0,6571** | 29,26 | 8,57 % |
| **512** (ronda 93) | **0,6758** | **0,6571** | 46,11 | **0,00 %** |
| **Δ** | **+0,0223** | **0,0000** | **+16,85** | **−8,57** |

**El acierto no se movió ni una milésima.** Las tres tareas que el tope de 96 cortaba subieron de nota
(+0,0223 de media) pero **ninguna cruzó el umbral de correcta**. Es decir: en el brazo con instrucción,
el corte de la ronda 92 costaba **casi nada de calidad** y ahorraba 17 tokens por tarea.

Eso **no** absuelve al tope de 96: el brazo sin instrucción truncaba el 99,29 % con él y sigue
truncando el 85,71 % con 512. Lo que la medición dice es que **el daño del corte no estaba donde la
ronda suponía**: no en el brazo bueno, sino solo en el que nunca terminaba.

## 3 · El neto de quitar la instrucción: −6,074 puntos

Con los dos puntos comparables (mismas 35 tareas, mismo tope):

| variante | tokens | nota | acierto | p50 | neto en puntos |
| --- | ---: | ---: | ---: | ---: | ---: |
| **con instrucción** | 46,11 | 0,6758 | 0,6571 | **1 030,7 ms** | **referencia** |
| sin instrucción | 392,11 | 0,7740 | 0,7143 | **30 639,4 ms** | **−6,074** |

Desglose del neto, en unidades de la fórmula:

| ítem | peso | Δ estado | Δ puntos |
| --- | ---: | ---: | ---: |
| `calidad_del_banco` | 0,04 | +0,0982 | **+0,393** |
| `acierto_del_banco` | 0,02 | +0,0572 | **+0,114** |
| `tokens_por_tarea` | 0,03 | −0,2871 | **−0,861** |
| `latencia_p50` | 0,06 | −0,9527 | **−5,720** |
| | | | **−6,074** |

**Quitar la instrucción gana un poco de calidad y pierde 30× de latencia.** El ítem de latencia pesa el
triple que el de calidad, y su estado está saturado en 1,0 con la instrucción (1 030,7 ms contra una
meta de 1 430): **el margen entero se pierde al quitarla**. No hay empate que discutir.

## 4 · El contrato, decidido (T41)

| parámetro | valor | por qué |
| --- | --- | --- |
| **instrucción** | la del sitio único, con huella | el neto de quitarla es −6,074 puntos |
| **`max_tokens`** | **512** | es `MAX_TOKENS_CAP`: el techo que el binario puede entregar (R142) |
| **plantilla** | `completion-crudo` | el arnés manda `prompt` crudo; la instrucción la aplica el binario |
| **formato por categoría** | **no entra** | su diagnóstico cubre 2 de las 7 categorías |

El contrato **no cambia** respecto al de la fase 1. Lo que cambia es que ahora está **decidido con
medición** en vez de heredado: los tres parámetros tienen su A/B y el neto en puntos.

## 5 · Lo que no se puede medir, y su precio (R51, R157.2)

### T37 · El óptimo de la curva

- **Qué falta:** 2 puntos de los 4 que R146 exige. Hay 2.
- **Comando literal:**
  `.venv/Scripts/python.exe scripts/measure-banco-v93.py --tareas 140 --brazos con_instruccion --instruccion-media`
- **Precio:** **280 generaciones** (dos variantes de brevedad × 140 tareas).
- **Criterio de cierre:** cuatro puntos con `tokens | nota | latencia | neto` y el óptimo localizado, o
  la declaración de que está fuera del rango medido.
- **Por qué no ahora:** el presupuesto de la fase 4 es 0 y las 244 de la fase 5 cierran un hueco
  **abierto** (`V90-4`), que R157.3 pone antes que un frente nuevo.

### T38, T39, T40 · El formato por categoría

- **Qué falta:** las 35 tareas medidas con instrucción solo cubren **código (15) y matemáticas (20)**.
  Faltan `conocimiento`, `creatividad`, `depuracion`, `razonamiento` y `uso_herramientas`.
- **Comando literal:** `.venv/Scripts/python.exe scripts/measure-banco-v93.py --tareas 140 --brazos con_instruccion`
- **Precio:** **140 generaciones**.
- **Criterio de cierre:** 20 tareas por categoría en las siete, con `p` entre brazos.
- **Por qué no ahora:** mismo motivo que T37. Y sin la cobertura no hay diagnóstico: decidir el formato
  con 2 de 7 categorías sería elegir el denominador después de ver el numerador.

### T42 · Los seis ítems del contrato, re-medidos juntos

- **Qué falta:** 105 generaciones. Hay 35 tareas con el contrato nuevo.
- **Comando literal:** `.venv/Scripts/python.exe scripts/measure-banco-v93.py --tareas 140 --brazos con_instruccion`
- **Precio:** **105 generaciones**.
- **Criterio de cierre:** los seis ítems leídos de un artefacto de 140 tareas con tope 512.
- **Por qué no ahora:** cablearlos con 35 tareas cambiaría el instrumento de 140 a 35 (R138) y movería
  la capacidad **por falta de muestra, no por el sistema**. La capacidad se queda en 69,07 y así se
  publica.

## 6 · Lo que la fase deja dicho sobre la ronda

1. **H2 era el hallazgo garantizado y valió +0,8369.** Publicado en la fase 2.
2. **H1 era cierto pero no donde se creía.** El brazo sin instrucción está truncado (85,71 % incluso en
   el techo) y el brazo con instrucción no (0,00 %). El corte dañaba a uno solo.
3. **P2 se falsó** (+0,0398 frente a +0,15): el truncamiento no explica la diferencia entre brazos.
4. **El trade de la ronda 92 no se puede re-emitir** (13 tareas de intersección), pero la decisión que
   tomó —quedarse con la instrucción— **se sostiene con datos mejores**: −6,074 puntos si se quita.

## 7 · Presupuesto ejecutado

**0 de 0.** La fase entera lee del árbol: tres artefactos nuevos generados desde volcados que ya
existían, y dos A/B calculados sobre tareas comunes.

## 8 · El comando de verificación

```bash
.venv/Scripts/python.exe scripts/build-curva-brevedad-v93.py
.venv/Scripts/python.exe scripts/build-formato-categoria-v93.py
.venv/Scripts/python.exe scripts/build-contrato-definitivo-v93.py
.venv/Scripts/python.exe scripts/check-fase.py 4
```
