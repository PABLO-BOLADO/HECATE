# El techo, recalculado · ronda 93

> Tickets T78, T79, T80 y T81 del prompt 93 (**R147**: el techo se recalcula cada ronda que mueve un
> margen; **R148**: el hardware se decide con la cifra de esta ronda).

## 1 · La cifra

| qué | valor |
| --- | ---: |
| **capacidad vigente** | **69,07** |
| techo (complemento: `100 − capacidad`) | **30,93** |
| margen bruto (suma de `margen` de los 25 ítems) | **30,9285** |
| **margen que no se puede cobrar** | **10,3333** |
| **margen alcanzable** | **20,5952** |

**El margen bruto y el techo coinciden por construcción** (30,9285 ≈ 30,93): la suma de los márgenes
por peso es exactamente lo que falta para 100. Comprobado, no supuesto.

### Lo que no se puede cobrar, y por qué

| ítem | margen | motivo |
| --- | ---: | --- |
| `cobertura_coste` | **4,0000** | **invertida** (R144): `entra_en_la_formula: false`, su curva premia acertar menos |
| `nodos_fisicos` | **3,3333** | **hardware** (R41/R10): no hay segunda máquina |
| `coherencia` | **3,0000** | **retirada** (R121): `entra_en_la_formula: false`, el peso **no se redistribuye** |
| | **10,3333** | los tres juntos |

**30,9285 − 10,3333 = 20,5952** alcanzable. La resta está ejecutada, no estimada:
`/c/tmp/verifica-techo.py` sobre el `--json`.

## 2 · ¿Sube el techo? Sí, y por qué

**El techo es `100 − capacidad`.** No es una magnitud propia: es el complemento. Cuando la capacidad
**baja**, el techo **sube** sin que nada haya mejorado.

| ronda | capacidad | techo | qué pasó |
| --- | ---: | ---: | --- |
| 91 | 63,46 | 36,54 | dos fuentes retiradas se cobraron (−6,39) |
| 92 | 68,23 | 31,77 | la instrucción se cableó (+4,77) |
| **93** | **69,07** | **30,93** | la unidad del `throughput` (+0,84) |

**En esta ronda el techo baja 0,84 porque la cifra sube 0,84.** Es la dirección buena: el techo se
cierra porque se cobra margen, no porque el suelo se hunda.

**La trampa que la ronda 91 dejó escrita** —«un techo que crece porque la cifra de partida empeora es
deuda»— no se ha dado esta ronda. Se comprueba con la tabla: 31,77 → 30,93 es una bajada.

## 3 · Los ítems que no pueden subir, y no es margen disponible

| ítem | peso | estado | por qué no sube |
| --- | ---: | ---: | --- |
| `cobertura_coste` | 0,04 | **0,0000** | fuera de la fórmula por `invertido` |
| `coherencia` | 0,03 | **0,0000** | fuera de la fórmula por `efecto real (negativo)` |
| `versatilidad` | 0,02 | **0,0000** | dentro, pero **0 de 5 categorías ganadas** |

**Sus 9,00 puntos de margen no son alcanzables por software** en esta ronda: dos están fuera de la
fórmula (y el peso no se redistribuye, R121) y el tercero depende de la **calidad del pool**, no de la
coordinación. `versatilidad` está **dentro** de la fórmula y aporta 0 (R121: el peso no se mueve).

## 4 · Los puntos por dólar (T81)

| qué | valor |
| --- | ---: |
| `nodos_fisicos` margen | **3,3333** puntos |
| coste declarado | **360 USD** |
| **puntos por dólar** | **0,009259** |
| **dólares por punto** | **108,00 USD** |

**Un punto de capacidad cuesta 108 USD por esta vía**, y la vía exige **dos nodos físicos** que no
existen (`nodos_fisicos` = 1 de 3). Es la ruta más cara del tablero: para los +2,00 de R38 por hardware
harían falta **216 USD** y dos máquinas, frente a 0 generaciones por la unidad del `throughput`.

## 5 · La condición A de hardware, con la cifra de esta ronda (R148)

El [ADR 0061](../adr/0061-hardware-deferred.md) son **cuatro condiciones en A** que se exigen a la vez,
más una B (decisión del titular):

| # | condición | valor | ¿cumple? |
| ---: | --- | --- | --- |
| 1 | **capacidad ≥ 80 %** | **69,07** | **no** (faltan 10,93) |
| 2 | motor 14 de 14 | 14 de 14 | sí |
| 3 | cinco transportes en `ingresos` | 5 | sí |
| 4 | cascada de capacidad | medida | sí |

**A está en 3 de 4.** La que falta es la primera y **es la que decide**: 69,07 contra 80 son **10,93
puntos**. El margen alcanzable por software es **20,60** (30,93 − 10,33), así que **el margen existe**;
lo que no existe es una palanca **medida** que lo entregue. La mejor de la ronda movió **+0,84**
(la unidad del `throughput`) y el ítem nombrado para el minor tiene margen **+3,89**.

**El hardware se aleja esta ronda**, no se acerca: la cifra sube 0,84 y la distancia baja de 11,77 a
**10,93**. Y **sigue faltando más de lo que ninguna palanca medida ha entregado en una ronda**
(máximo histórico de esta ronda: +0,84).

## 6 · Los tres números del hardware, juntos

| cifra | valor |
| --- | --- |
| nodos físicos | **1 de 3** |
| puntos que daría completarlos | **3,3333** |
| puntos por dólar | **0,009259** (108 USD/punto) |
| ¿lleva a R38? | **no**: 69,07 + 3,33 = **72,40**, que sí supera 70,92 |
| ¿lleva a la condición 1? | **no**: 72,40 < 80 |

**Y hay que decirlo:** comprar dos nodos **sí alcanzaría el objetivo del minor** (72,40 ≥ 70,92). Es la
única ruta medida que lo alcanza con una sola palanca. Pero **no alcanza la condición A** (80 %) y la
decisión es del titular (R148, condición B).

## 7 · La recomendación: no comprar (T79 y T80)

**Recomendación: no comprar hardware en esta ronda.** Tres razones, cada una con su cifra:

| # | razón | cifra |
| ---: | --- | --- |
| 1 | **no cumple la condición A** | 72,40 < **80** (faltarían 7,60 incluso después de comprar) |
| 2 | **es la vía más cara del tablero** | **108,00 USD/punto** frente a **0 generaciones** por la unidad del `throughput` (+0,8369) |
| 3 | **no desbloquea lo que dice desbloquear** | comprar 2 nodos da `nodos_fisicos` 3 de 3; **ARM64 sigue sin compilar** y el laboratorio Docker sigue sin ejecutarse |

**La razón 1 es la que decide por R148**: el [ADR 0061](../adr/0061-hardware-deferred.md) exige las
cuatro condiciones **en A a la vez** y la condición 1 no se alcanza ni gastando. Comprar para llegar a
72,40 sería pagar 360 USD por un número que **no abre la puerta que la condición A guarda**.

**La razón 2 dice cuál es la alternativa**: el margen alcanzable por software es **20,60** y la palanca
más barata de esta ronda costó **0 generaciones**. El ítem nombrado para el minor,
`tareas_compuestas_resueltas`, tiene **margen +3,89** y su condición escrita `0,029 → 0,53`; la rampa
ejecutada en la fase 6 midió **+0,3443** como máximo con 4 de 4 confirmaciones (32,3 de 61 tareas).

**Lo que la recomendación NO dice:** no dice que el hardware sea inútil. Dice que **esta ronda no lo
paga**, y que mientras la condición 1 exija 80 % el hardware no se compra por R38 sino por R148.

## 8 · El comando

```bash
.venv/Scripts/python.exe scripts/compute-capacity.py --json
.venv/Scripts/python.exe scripts/check-capacity-delta.py --json
```
