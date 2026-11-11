# Fase 1 · cierre (ronda 91, T11–T19)

**Esta fase no ha movido la capacidad y ha cambiado lo que la ronda entera significa.** Su trabajo era
medir lo que el producto ejecuta de verdad. Lo ha medido, y el resultado falsa la premisa de la ronda.

## 1 · Los nueve tickets

| # | qué se pidió | qué hay | estado |
| --- | --- | --- | --- |
| T11 | la configuración del producto, citada del código | `docs/operations/configuracion-del-producto-v91.md` | cerrado |
| T12 | el cociente, calculado | `examples/cociente-instrumento-v91.json` | cerrado |
| T13 | re-medir con la configuración del producto | `examples/latencia-v91.json` | cerrado |
| T14 | el p50 honesto y su descomposición | `docs/operations/p50-honesto-v91.md` | cerrado |
| T15 | contraste de P3 | `docs/operations/contraste-p3-v91.md` §1 | cerrado |
| T16 | el A/B del instrumento (R3) | `docs/operations/medicion-latencia-v91.md` | cerrado |
| T17 | cuánto es instrumento y cuánto sistema | `docs/operations/contraste-p3-v91.md` §2 | cerrado |
| T18 | el ítem, antes y después | `docs/operations/contraste-p3-v91.md` §3 | cerrado |
| T19 | consolidar la fase | este documento | cerrado |

## 2 · Lo medido, en una tabla

| brazo | tokens/tarea | p50 (ms) | estado del ítem |
| --- | ---: | ---: | ---: |
| **A · el producto** (crudo, sin sistema, 64) | **62,12** | **10 657,3** | **0,1342** |
| B · + plantilla de chat | 46,30 | 6 275,8 | 0,2279 |
| C · + instrucción de brevedad | **21,98** | **1 487,9** | **0,9611** |
| D · el volcado, reproducido (96) | 23,73 | 1 595,5 | 0,8963 |

**El recuento de tokens es determinista**: 62,12 / 46,30 / 21,98 / 23,73 se reprodujo **idéntico en tres
corridas independientes**. La latencia no lo es: rango del **44,26 %**, Δ mínima **4 716,5 ms**.

## 3 · P3 se falsa, y con ella la premisa de la ronda

| | |
| --- | --- |
| la predicción | `latencia_p50 ≥ 0,55` con el protocolo de R142 |
| el criterio | `< 0,30` → la medición de 9 717 ms sí era representativa y **H1 se falsa** |
| lo medido | **0,1342** |
| veredicto | **FALSADA** |

**Y no por el ruido**: la pasada más favorable de las cinco da **0,2375**, también por debajo de 0,30.

### 3.1 · El error del prompt, con su número

El prompt afirmaba que el producto emite **20,21** tokens y que el instrumento medía **91,72**, un
cociente de 4,54×. Lo medido:

- el producto emite **62,12** tokens con un tope de 64: el **97,1 %** del tope;
- el instrumento de la ronda 90 emitía **91,72** con un tope de 96: el **95,5 %** del tope;
- la diferencia es **91,72 − 62,12 = 29,60**, y la diferencia de topes es **96 − 64 = 32**.

> **Los dos brazos llenan su tope. Lo que los separa es el tope, casi exactamente.** El instrumento de la
> ronda 90 **no estaba midiendo otro trabajo en latencia**: 9 717 ms frente a 10 657 ms es un 9,7 %, y
> esa diferencia **está dentro de la Δ mínima** (4 716,5 ms), así que ni siquiera se puede afirmar.

**20,21 nunca fue el número del producto.** Sale de un volcado que **sí** llevaba una instrucción de
brevedad por mensaje de sistema (`measure-emergence.py:204`), y el producto **no manda ninguna**
(`llama_cpp.rs:78`, `openai.rs:92`).

### 3.2 · Las dos palancas, medidas por separado

$$\text{tope: } \frac{91{,}72}{62{,}12} = 1{,}48\times \qquad \text{instrucción: } \frac{62{,}12}{21{,}98} = 2{,}83\times \qquad 1{,}48 \times 2{,}83 = 4{,}17\times$$

**La instrucción de entrega es casi el doble de palanca que el tope**, y es la que el producto no tiene.
La frase del prompt 62 se aplica al revés: aquí la capacidad está en los **instrumentos** de medida y no
en el **camino de la petición**.

## 4 · El coste de la honestidad, medido

| ítem | peso | la fórmula tiene | lo medido | puntos |
| --- | ---: | ---: | ---: | ---: |
| `latencia_p50` | 0,06 | 0,500157 | 0,134180 | **−2,196** |
| `tokens_por_tarea` | 0,03 | 0,742574 | 0,241468 | **−1,503** |
| | | | **total** | **−3,699** |

**P5 decía −1,07 ± 0,30** (banda `[−1,37, −0,77]`). Lo medido es **−3,699**, **2,33 puntos por debajo
del límite inferior**. **P5 se falsa**, y por la misma causa: el valor honesto de los tokens no es
`0,492149` (de 20,21) sino `0,241468` (de 62,12).

Los dos valores **se leen del árbol** (`compute-capacity.py --json`), no se copian.

## 5 · Los tres defectos que la fase encontró

### 5.1 · El analizador comparaba contra una cifra que no gobierna

`scripts/analiza-latencia-v91.py` llevaba `ESTADO_LATENCIA_FORMULA = 0.1472` escrito a mano: el valor
que **midió** la ronda 90, no el que **tiene cargado** la fórmula (0,500157, porque V90-1 lo declinó).
Comparar contra 0,1472 daba **−0,078 puntos** donde el honesto es **−2,196**: **28 veces menos**.

Es el defecto de la ronda —una cifra copiada que deja de seguir al árbol— cometido por el script que iba
a auditarlo. Ahora los estados y los pesos se leen de `compute-capacity.py --json`.

### 5.2 · El medidor no escribía hasta el final

Dos corridas se cortaron y **no dejaron artefacto**: 40 minutos de generaciones perdidos. Ahora
`_escribir` se llama **tras cada pasada**, con `completo: false` mientras falten brazos.

### 5.3 · La salida iba con búfer

`print` acumula 8 KB si la salida está redirigida, y el operador veía un log de cero bytes durante media
hora sin poder distinguir «trabajando» de «muerto». Se arregla con `line_buffering` y `flush`.

## 6 · Lo que la fase NO hace

- **No adopta la instrucción de brevedad.** Fase 3, con la ablación de R106 y la nota delante (R143).
- **No mueve la capacidad.** 69,85 antes y después: el coste de la honestidad **se publica, no se cobra
  todavía**; cobrarlo es la decisión de la fase 4 (T50).
- **No afirma el salto de latencia del tope.** 4 381,5 ms < 4 716,5 ms de Δ mínima: `no medible`.
- **No gasta generaciones del banco** (R124): re-mide con las mismas 40 tareas.

## 7 · Presupuesto de generación consumido

| concepto | generaciones |
| --- | ---: |
| brazo A (5 pasadas × 40 tareas) | 200 |
| brazos B, C, D (1 pasada × 40 cada uno) | 120 |
| calentamiento (3 por brazo y pasada) | 24 |
| **total de la fase** | **344** |
| **del banco de 140 tareas** | **0** |

Las 344 son generaciones de **medición de latencia**, no de evaluación del banco. El presupuesto del
banco se declara en T20 y se ejecuta en la fase 2.

## 8 · Verificación

```bash
python scripts/estado-ronda.py                       # SIGUIENTE FASE: 2
python scripts/analiza-latencia-v91.py               # P3, T17 y T18
python scripts/check-constancia.py                   # cerradas [0, 1]
bash scripts/preflight.sh                            # verde
```
