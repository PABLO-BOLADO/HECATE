# El techo, recalculado · ronda 94

> **`superado_por: docs/operations/techo-v95.md`** (R123, [ADR 0154](../adr/0154-one-concept-one-number.md)).
> Este documento **no se reescribe**: es fechado. Se conserva porque es la fuente de la cifra
> publicada de la ronda 94, y **deja de leerse** para el techo vigente.
>
> **Su desfase, declarado al superarlo:** publica capacidad **68,61** y el cierre canónico de la
> ronda 94 fue **68,52** — se escribió en la fase 7, antes de que la fase 8 retirara
> `tareas_compuestas_resueltas` con su instrumento. Por tanto **el techo que publica (31,39) no era
> el verdadero: era 31,48.** La deuda de 0,46 que declara no cambia de signo; cambia el punto de
> partida de 0,09.
>
> Tickets T45 y T46 del prompt 94 (**R147**: el techo se recalcula cada ronda que mueve un margen;
> **R148**: el hardware se decide con la cifra de esta ronda).

## 1 · La cifra

| qué | valor |
| --- | ---: |
| **capacidad vigente** | **68,61** |
| techo (complemento: `100 − capacidad`) | **31,39** |
| margen bruto (suma de `margen` de los 25 ítems) | **31,3851** |
| **margen que no se puede cobrar** | **10,3333** |
| **margen alcanzable** | **21,0518** |

**El margen bruto y el techo coinciden por construcción** (31,3851 ≈ 31,39): la suma de los márgenes
por peso es exactamente lo que falta para 100. Comprobado, no supuesto.

### Lo que no se puede cobrar, y por qué

| ítem | margen | motivo |
| --- | ---: | --- |
| `cobertura_coste` | **4,0000** | **invertida** (R144): `entra_en_la_formula: false`, su curva premia acertar menos |
| `nodos_fisicos` | **3,3333** | **hardware** (R41/R10): no hay segunda máquina |
| `coherencia` | **3,0000** | **retirada** (R121): `entra_en_la_formula: false`, el peso **no se redistribuye** |
| | **10,3333** | los tres juntos |

**31,3851 − 10,3333 = 21,0518** alcanzable. La resta está ejecutada, no estimada:
`python scripts/compute-capacity.py --json` sobre los `margen` de los 25 ítems.

## 2 · ¿Sube el techo? **Sí, y es deuda** — conviene decirlo despacio

**El techo es `100 − capacidad`.** No es una magnitud propia: es el complemento. Cuando la capacidad
**baja**, el techo **sube** sin que nada haya mejorado.

| ronda | capacidad | techo | qué pasó |
| --- | ---: | ---: | --- |
| 91 | 63,46 | 36,54 | dos fuentes retiradas se cobraron (−6,39) |
| 92 | 68,23 | 31,77 | la instrucción se cableó (+4,77) |
| 93 | 69,07 | 30,93 | la unidad del `throughput` (+0,84) |
| **94** | **68,61** | **31,39** | **dos instrumentos dejaron de mentir (−0,46)** |

**La trampa que la ronda 91 dejó escrita** —«un techo que crece porque la cifra de partida empeora es
deuda»— **se da esta ronda y se declara**: 30,93 → 31,39 es una **subida de 0,46 puntos de deuda**.

**Y el matiz importa, porque no es el mismo caso que la ronda 91.** Allí el techo creció porque dos
ítems **dejaron de cobrarse**; aquí crece porque **la fórmula cobraba de menos y se ha corregido**.
Las dos correcciones suman −0,46 y **ninguna describe un empeoramiento del producto**:

| corrección | puntos | qué pasaba |
| --- | ---: | --- |
| función de throughput con dos argumentos decorativos | **−0,0718** | devolvía una constante del artefacto v92 ([ADR 0205](../adr/0205-funcion-sin-argumentos.md)) |
| el contrato leía `calidad-banco-v92` | **−0,3834** | el producto ejecuta el contrato v94 desde la ronda 92 |

**El techo verdadero siempre fue 31,39.** El 30,93 de la ronda 93 era una cifra **corta**: el
instrumento no veía 0,46 puntos de margen que el producto nunca había cubierto. No se ha ganado
terreno: se ha dejado de contar terreno que no existía. **Quien lea esta serie buscando una subida, no
la va a encontrar aquí, y no debe encontrarla.**

## 3 · Los ítems que no pueden subir, y no es margen disponible

| ítem | peso | estado | por qué no sube |
| --- | ---: | ---: | --- |
| `cobertura_coste` | 0,04 | **0,0000** | fuera de la fórmula por `invertido` |
| `coherencia` | 0,03 | **0,0000** | fuera de la fórmula por `efecto real (negativo)` |
| `versatilidad` | 0,02 | **0,0000** | dentro, pero **0 de 5 categorías ganadas** |

**Sus 9,00 puntos de margen no son alcanzables por software** en esta ronda: dos están fuera de la
fórmula (y el peso no se redistribuye, R121) y el tercero depende de la **calidad del pool**, no de la
coordinación. `versatilidad` está **dentro** de la fórmula y aporta 0 (R121: el peso no se mueve).

## 4 · Los puntos por dólar (T46)

| qué | valor |
| --- | ---: |
| `nodos_fisicos` margen | **3,3333** puntos |
| coste declarado | **360 USD** |
| **puntos por dólar** | **0,009259** |
| **dólares por punto** | **108,00 USD** |

**Un punto de capacidad cuesta 108 USD por esta vía**, y la vía exige **dos nodos físicos** que no
existen (`nodos_fisicos` = 1 de 3). Es la ruta más cara del tablero: para los +2,00 de R38 por hardware
harían falta **216 USD** y dos máquinas, frente a **0 generaciones** por las dos correcciones de
instrumento de esta ronda (que además **quitan** puntos, no los dan: es la prueba de que la ronda no
compró un número).

## 5 · La condición A de hardware, con la cifra de esta ronda (R148)

El [ADR 0061](../adr/0061-hardware-deferred.md) son **cuatro condiciones en A** que se exigen a la vez,
más una B (decisión del titular):

| # | condición | valor | ¿cumple? |
| ---: | --- | --- | --- |
| 1 | **capacidad ≥ 80 %** | **68,61** | **no** (faltan 11,39) |
| 2 | motor 14 de 14 | 14 de 14 | sí |
| 3 | cinco transportes en `ingresos` | 5 | sí |
| 4 | cascada de capacidad | medida | sí |

**A está en 3 de 4.** La que falta es la primera y **es la que decide**: 68,61 contra 80 son **11,39
puntos**. El margen alcanzable por software es **21,05** (31,39 − 10,33), así que **el margen existe**;
lo que no existe es una palanca **medida** que lo entregue. La mejor palanca medida de las últimas
cuatro rondas movió **+0,84** y el ítem nombrado para el minor tiene margen **+3,8852**.

**El hardware se aleja esta ronda**, no se acerca: la cifra baja 0,46 y la distancia a la condición 1
sube de 10,93 a **11,39**. Y **sigue faltando más de lo que ninguna palanca medida ha entregado en una
ronda** (máximo histórico: +4,77, y fue un cableado, no una mejora).

## 6 · Los tres números del hardware, juntos

| cifra | valor |
| --- | --- |
| nodos físicos | **1 de 3** |
| puntos que daría completarlos | **3,3333** |
| puntos por dólar | **0,009259** (108 USD/punto) |
| ¿lleva a R38? | **sí, por poco**: 68,61 + 3,33 = **71,94**, que supera 70,92 por **1,02** |
| ¿lleva a la condición 1? | **no**: 71,94 < 80 (faltarían 8,06) |

**Y hay que decirlo, con la cifra de esta ronda y no con la de la anterior:** comprar dos nodos **sí
alcanzaría el objetivo del minor** (71,94 ≥ 70,92), y el margen se ha **estrechado** desde la ronda 93
(entonces sobraban 1,48; ahora sobran **1,02**). Es la única ruta medida que lo alcanza con una sola
palanca. Pero **no alcanza la condición A** (80 %) y la decisión es del titular (R148, condición B).

## 7 · La recomendación: no comprar (T46)

**Recomendación: no comprar hardware en esta ronda.** Tres razones, cada una con su cifra:

| # | razón | cifra |
| ---: | --- | --- |
| 1 | **no cumple la condición A** | 71,94 < **80** (faltarían 8,06 incluso después de comprar) |
| 2 | **es la vía más cara del tablero** | **108,00 USD/punto**, y el margen del minor se estrecha 0,46 este mismo trimestre |
| 3 | **no desbloquea lo que dice desbloquear** | comprar 2 nodos da `nodos_fisicos` 3 de 3; **ARM64 sigue sin compilar** y el laboratorio Docker sigue sin ejecutarse |

**La razón 1 es la que decide por R148**: el [ADR 0061](../adr/0061-hardware-deferred.md) exige las
cuatro condiciones **en A a la vez** y la condición 1 no se alcanza ni gastando. Comprar para llegar a
71,94 sería pagar 360 USD por un número que **no abre la puerta que la condición A guarda**.

**La razón 2 tiene ahora un dato nuevo y desfavorable al hardware:** el margen sobre el minor era
**1,48** en la ronda 93 y es **1,02** ahora. Si el instrumento sigue corrigiendo a la baja, comprar
hardware para cruzar 70,92 puede dejar de bastar **sin que nadie compre nada**. Un objetivo que se
alcanza con 1,02 de holgura no se asegura con una compra de 360 USD: se asegura cobrando margen.

**La razón 3 dice cuál es la alternativa**: el margen alcanzable por software es **21,05** y la palanca
más barata de esta ronda costó **0 generaciones** —y restó, que es lo que debía hacer. El ítem nombrado
para el minor, `tareas_compuestas_resueltas`, tiene **margen +3,8852** y su condición escrita
`0,029 → 0,53`; la rampa ejecutada en la fase 6 de la ronda 93 midió **+0,3443** como máximo con 4 de 4
confirmaciones (32,3 de 61 tareas). **H5 sigue abierta y es la fase 8 de esta ronda.**

**Lo que la recomendación NO dice:** no dice que el hardware sea inútil. Dice que **esta ronda no lo
paga**, y que mientras la condición 1 exija 80 % el hardware no se compra por R38 sino por R148.

## 8 · El comando

```bash
.venv/Scripts/python.exe scripts/compute-capacity.py --json
.venv/Scripts/python.exe scripts/check-capacity-delta.py --json
```
