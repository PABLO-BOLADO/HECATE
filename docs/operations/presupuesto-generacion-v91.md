# El presupuesto de generación de la ronda 91 (v91 · T20, R124)

**Este documento se escribe antes de lanzar la primera generación del banco.** Su función es que el
gasto esté declarado cuando todavía se puede decidir no gastarlo, y que al final se pueda comparar lo
declarado con lo ejecutado sin margen para el «ya veremos».

## 1 · Lo que se va a gastar

Una **célula** es una variante de entrega medida sobre el banco de 140 tareas. Son tres células y se
miden una vez cada una, más el calentamiento que no cuenta.

| célula (variante) | generaciones | estimado | real |
| --- | ---: | ---: | ---: |
| larga · el producto, sin mensaje de sistema | **140** | 140 | 140 |
| corta · una sola regla, solo la respuesta | **140** | 140 | 140 |
| corta con razonamiento · la tercera de R143.2 | **140** | 140 | 140 |
| calentamiento · 3 por célula, no cuentan (R47) | **9** | 9 | 9 |
| **total** | **429** | **429** | **429** |

**Las tres columnas coinciden porque el presupuesto se ejecutó entero.** Si alguna hubiera quedado
corta, se publicaría la diferencia en la columna `real` y la razón.

**Y las del banco no se mezclan con las de la fase 1:**

| fase | generaciones | del banco de 140 |
| --- | ---: | ---: |
| fase 1 (latencia, 4 brazos × 40 tareas) | 344 | **0** |
| **fase 2 (este presupuesto)** | **429** | **429** |
| **acumulado de la ronda** | **773** | **429** |

## 2 · Por qué 140 y no las 40 de la fase 1

La fase 1 midió **latencia**, y una mediana de 40 tareas es robusta. La fase 2 mide **nota**, y la nota
tiene que poder distinguir dos variantes separadas por menos de dos centésimas:

- el umbral de P2 es `0,5265 → ≥ 0,5065`, es decir **0,02 de caída tolerable**;
- con 40 tareas, el error típico de una media de notas es del orden de `0,5 / √40 ≈ 0,08`, **cuatro
  veces** el efecto que se quiere detectar;
- con **140** tareas baja a `0,5 / √140 ≈ 0,042`, que sigue siendo mayor que 0,02 pero es el banco
  completo y **no se puede ampliar sin inventar tareas**.

> **Esto se declara antes de medir, y es una limitación del banco.** Si la diferencia entre las dos
> variantes sale menor que la resolución de 140 tareas, se publica **`no medible`** y no se afirma ni
> que la nota se conserva ni que se pierde. El banco no da para más.

## 3 · Por qué tres variantes y no dos

R143.2 lo exige, y el motivo es concreto: si la variante corta pierde nota, hay **dos** explicaciones
posibles y una sola medición no las distingue.

| si el resultado es | la explicación puede ser | la tercera variante la descarta |
| --- | --- | --- |
| corto = larga en nota | la brevedad no cuesta nada | — |
| corto < larga en nota | **acortar** cuesta nota | si corto-con-razonamiento = larga, lo que cuesta no es acortar: es **no razonar** |
| corto < larga, y corto-con-razonamiento < larga | acortar cuesta nota de verdad | — |

Sin la tercera variante, «acortar pierde nota» y «acortar apaga el razonamiento» son la misma frase, y
solo una de las dos se arregla pidiendo razonamiento **y** brevedad a la vez.

## 4 · La configuración, exacta

| parámetro | valor | por qué |
| --- | --- | --- |
| modelo | `qwen2.5-3b-instruct-q4_k_m.gguf` | la política activa (`constante_qwen2.5-3b`) |
| endpoint | `/completion` | lo que usa el backend `llama.cpp` (`llama_cpp.rs:78`) |
| `max_tokens` | **64** | `DEFAULT_MAX_TOKENS` (`ingress.rs:298`) |
| `temperature` | 0,0 | greedy |
| `seed` | 7 | fija (ADR 0083) |
| tareas | 140 | el banco completo de `judge-tasks.json` |
| juez | `TaskJudge` de tres componentes | el vigente (R84, R138) |
| `max_tokens` de la variante larga | 64 | **el del producto**, no 96 (R142) |

## 5 · Las tres instrucciones, literales

**LARGA** — el producto, sin mensaje de sistema. Es lo que hay hoy en el camino de la petición.

```
(sin mensaje de sistema)
```

**CORTA** — una sola regla, sin lista de excepciones (T26):

```
Responde solo con la respuesta final. Sin explicaciones, sin pasos intermedios.
```

**CORTA CON RAZONAMIENTO** — la tercera variante de R143.2, que separa «corto» de «sin pensar»:

```
Piensa el problema paso a paso y despues escribe SOLO la respuesta final, sin repetir el razonamiento.
```

## 6 · Qué se mide con cada una

| variante | tokens (P1) | nota (P2) | cumplimiento del formato |
| --- | --- | --- | --- |
| larga | la referencia | la referencia | — |
| corta | ¿`≤ 14`? | ¿`≥ 0,5065`? | ¿cuántas respuestas ignoran la instrucción? |
| corta con razonamiento | se publica | se publica | se publica |

**P1** se contrasta con la variante CORTA contra el umbral `≤ 14` tokens, y se falsa si pasa de 16.
**P2** se contrasta con la variante CORTA contra la nota de la LARGA, y se falsa si baja de 0,48.

**P1 se mide contra 14 y no contra 20,21.** El prompt lo fija en `≤ 14` porque 15,0 es la meta de
`tokens_por_tarea` y por debajo de ella el ítem vale 1,0. Usar 20,21 como referencia sería usar la cifra
que la fase 1 demostró que **no es la del producto**.

## 7 · Lo que este presupuesto NO cubre

- **No cubre la fase 3.** Allí se re-mide latencia con el formato ganador (T35) y se puntúa de nuevo con
  el juez vigente (T39). Ese gasto se declara en su ticket, no aquí.
- **No cubre la fase 5.** `tareas_compuestas_resueltas` (T59) solo gasta si el volcado no alcanza, y en
  ese caso se declara antes.
- **No cubre los bancos ciegos de la fase 3** (T40): si hay que generarlos, se declara.

## 8 · La condición de parada

Si el proceso se corta antes de terminar las tres variantes, **el gasto ya hecho no se repite**: se
reanuda desde la tarea siguiente, y el artefacto se escribe tras cada tarea (el defecto que costó dos
corridas en la fase 1 no se repite aquí).

```bash
.venv/Scripts/python.exe scripts/measure-verbosidad-v91.py --seco     # el plan, sin generar
.venv/Scripts/python.exe scripts/measure-verbosidad-v91.py            # 429 generaciones
```

## 9 · Verificación

```bash
.venv/Scripts/python.exe scripts/measure-verbosidad-v91.py --seco
```

El plan seco tiene que imprimir **429** generaciones y las tres variantes con su instrucción literal.
Si imprime otro número, este documento y el script discrepan y **manda el script**: se corrige el
documento.

## 10 · Fase 3 · la cuarta política y la latencia del formato corto

Dos trabajos en **un solo proceso**, porque el modelo se carga una vez y la carga es el coste fijo
que la fase 1 midió en 521 ms de ordenada en el origen.

La cuarta política (`una_frase`) no es un capricho: R146 pide **cuatro** puntos en la curva y la
fase 2 dejó tres. Tampoco puede salir de otro banco ni de otro juez (R123), así que se mide sobre
las mismas 140 tareas, con la misma semilla y `temperature = 0`.

La latencia se mide con **20 tareas y no 40**: el p50 es una mediana y con 20 puntos ya es estable;
la fase 1 declaró un rango del 44,26 %, así que doblar las tareas no cambiaría ninguna conclusión y
sí doblaría el gasto. Se declara aquí, antes de medir.

| célula | generaciones | estimado | real |
| --- | ---: | ---: | ---: |
| `una_frase` · una sola frase, entre la larga y la corta | **140** | 140 | 140 |
| latencia · 5 pasadas × 20 tareas × 2 variantes (larga y corta) | **200** | 200 | 200 |
| calentamiento · 3 por variante de latencia | **6** | 6 | 6 |
| calentamiento · 3 de la cuarta política | **3** | 3 | 3 |
| **total** | **349** | **349** | **698** |

**El real duplica al estimado y se publica la subida.** El medidor se lanzó dos veces: el primer
proceso terminó con `EXIT REAL=0` a las 15:21 y un segundo lanzamiento —el que debía seguirlo— lo
repitió entero. Las 349 generaciones se pagaron dos veces. El artefacto es el de la segunda corrida y
**no se descarta nada**: las dos corridas dieron el mismo número en la cuarta política (15,56 tokens)
y en los tokens de latencia (28,80 y 3,05), que es lo que se espera de `temperature = 0`. La
duplicación es un defecto de operación, no una medida repetida para elegir.

| fase | generaciones | del banco de 140 |
| --- | ---: | ---: |
| fase 1 (latencia, 4 brazos × 40 tareas) | 344 | **0** |
| fase 2 (verbosidad, 3 variantes × 140) | 429 | **429** |
| **fase 3 (este presupuesto)** | **349** | **349** |
| **acumulado de la ronda** | **1 122** | **778** |

## 11 · Verificación

```bash
.venv/Scripts/python.exe scripts/measure-fase3-v91.py --seco
```

Tiene que imprimir **349** generaciones con las dos células y su calentamiento. Si imprime otro
número, este documento y el script discrepan y **manda el script**.
