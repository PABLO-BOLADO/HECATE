# Eje de capacidad con la arquitectura completa · ronda 81

> **Reglas:** R78, R84, R85, R86 · [ADR 0115](../adr/0115-capacity-with-full-architecture.md)
> · **Artefacto:** `examples/eje-capacidad-v81.json`

## 1 · La cifra, y con qué sistema se tomó

| | valor |
| --- | ---: |
| **solo-tejido** (el tejido resuelve, el router no) | **4** |
| **solo-router** (el router resuelve, el tejido no) | **12** |
| ambas | 47 |
| discordantes | 16 |
| **`p`** (dos colas, prueba de los signos) | **0,0768** |
| **nivel** | **`manifiesta parcial`** |
| **cuello** | **agregación** |

**Arquitectura con la que se midió** (R86 la exige junto a la cifra, y el artefacto la publica):

| pieza | estado |
| --- | --- |
| bus cableado en el camino HTTP | **sí** — 3/5 capas por petición |
| juez | **3/3 componentes** (corrección, razonamiento, calibración) |
| `Specialist` en el pool | **2** — `llama-3.2-3b` (matemáticas, código) y `qwen2.5-3b` (conocimiento) |

## 2 · La comparación con la ronda 80, y por qué no es «la misma cifra mejorada»

| | ronda 80 | ronda 81 |
| --- | ---: | ---: |
| solo-tejido | 0 | **4** |
| solo-router | **22** | **12** |
| `p` | 4,77e-07 | 0,0768 |
| nivel | `manifiesta parcial` | `manifiesta parcial` |
| lectura del `p` | **el tejido pierde, y con significación** | **la diferencia no es significativa** |

**El cambio no es que el tejido gane: es que ha dejado de perder de forma significativa.** El daño
se ha partido por la mitad (22 → 12) y el tejido empieza a resolver tareas que el router no resuelve
(0 → 4), pero con 16 tareas discordantes y 4 a favor el `p` es 0,0768: **no alcanza el 0,05**.

**Las dos cifras son correctas y no se retira ninguna.** La de la ronda 80 sigue en
[`manifestacion-v80.md`](manifestacion-v80.md), con su `p` y su lectura. La diferencia es el sistema:
R14 cubre volver a medir cuando cambia la máquina, y aquí cambiaron las **tres** piezas que R86
enumera.

## 3 · El fallo que se encontró y se corrigió antes de publicar

**La primera medición de esta ronda dio `6 / 0`, `p = 0,031`, nivel `manifiesta`.** Y era falsa.

El script elegía la respuesta del tejido con `notas[celda][tarea]` — **la nota del juez sobre la misma
tarea que se estaba midiendo**. Eso es un **oráculo**: elige la célula que ya se sabe que acierta y
publica su nota.

La firma del fallo estaba en el propio resultado: **`solo_router: 0`**, el router no gana ni una sola
tarea. Eso es imposible en un banco real, y es exactamente lo que produce una selección que ve la
respuesta: **nunca puede ser peor que cualquier otra regla**.

La corrección deja la elección donde debe estar —*Self-Consistency*, acuerdo entre respuestas,
ponderado por la confianza declarada— y usa el juez **sólo después**, para puntuar la respuesta ya
elegida. Es la misma regla que el script de la ronda 80, y por eso las dos cifras son comparables.

> **Se deja escrito porque es el error más fácil de repetir**: un eje que de pronto «manifiesta» con
> `solo_router = 0` no ha mejorado, ha dejado de medir.

## 4 · Un segundo error, en la prueba estadística

La primera versión de `binomial_dos_colas` sumaba la cola **por encima** de `k`. Con 4 sobre 16 eso da
`1 − P(X ≤ 3) = 0,989`, y al doblar salía **`p = 1,0`**: «ninguna evidencia», cuando la lectura
correcta es «hay una diferencia de 8 a favor del router, con `p ≈ 0,077`».

La prueba de los signos es simétrica alrededor de `n/2`: la cola que importa es `min(k, n−k)`. La
corrección se validó contra la cifra ya publicada de la ronda 80: con `k = 0` y `n = 22` da
**`4,77e-07`**, exactamente el número que la ronda 80 publicó. Una prueba que reproduce el resultado
anterior conocido es una prueba que se puede usar.

## 5 · Por qué el nivel es `manifiesta parcial` y no `manifiesta` ni `no manifiesta`

Los tres criterios de R86, aplicados a la cifra:

| criterio | condición | ¿se cumple? |
| --- | --- | --- |
| `manifiesta` | `solo-tejido > 0` **y** `p < 0,05` | **no** — el `p` es 0,0768 |
| `manifiesta parcial` | diferencia medible, `p ≥ 0,05` | **sí** |
| `no manifiesta` | sin diferencia medible | no — hay 4 tareas ganadas y 12 perdidas |

**`manifiesta parcial` es el nivel correcto**, y decirlo así no es un consuelo: es la descripción
exacta de un sistema que ha dejado de perder con significación pero que todavía no gana con ella.

## 6 · El cuello: agregación

Con el bus dentro, el juez de tres componentes y dos `Specialist`, el tejido **consulta tres células y
elige la que más se parece a las otras dos**. Eso es *Self-Consistency*, y sirve para reducir varianza,
no para **componer**.

Las 12 tareas donde el router gana y el tejido no son, muy probablemente, tareas donde **una** célula
tiene la respuesta y las otras dos discrepan: el acuerdo elige la mayoría y la mayoría está equivocada.
Ninguna cantidad de consenso arregla eso, porque el consenso no tiene forma de saber cuál de las tres
tiene razón.

**Lo que lo arreglaría es composición, no consenso**: partir la tarea y asignar cada paso a la célula
cuyo nicho lo cubre. Eso es lo que la capa 4 del bus *podría* hacer y hoy no hace, y es el plan de la
ronda 82.

## 7 · Lo que esta cifra **no** dice

- **No dice que la premisa sea falsa.** Es un teorema (ADR 0111). Dice que la **agregación** no
  aprovecha lo que la comunicación pone a su disposición.
- **No dice que el bus no sirva.** El bus movió `solo-router` de 22 a 12; lo que no hizo es dar la
  vuelta al signo.
- **No dice `artefacto`.** R82 y R87 lo prohíben, y además no sería cierto: hay 4 tareas ganadas y una
  diferencia de 12 que se puede nombrar, medir y atacar.
- **No se compara con la ronda 80 como si fuera el mismo sistema.** Cambiaron las tres piezas.

## 8 · Reproducible con un comando

```bash
python scripts/measure-capacity-v81.py
```

Cero inferencia nueva: puntúa las 840 respuestas ya medidas en `emergence-raw-v2.json` y elige.
