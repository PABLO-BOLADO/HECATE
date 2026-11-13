# Cierre de la fase 6 · ronda 93

- **Ronda:** 93 · **Fase:** 6 · **Tickets:** T54–T61
- **Presupuesto:** **0 generaciones** declaradas · **0 ejecutadas**. Todo se recalcula desde el árbol.
- **Reglas:** R92, R133, R152, R157 · **ADR:** [0172](../adr/0172-banco-compuesto-v89.md)

## 1 · Qué se cierra

| ticket | estado | artefacto | qué se cierra |
| --- | --- | --- | --- |
| **T54** | cerrado | [rampa-compuestas-v93.json](../../examples/rampa-compuestas-v93.json) | **la rampa, ejecutada**: `k / valor / Δ` y la base necesaria |
| **T55** | cerrado | [rampa-compuestas-v93.json](../../examples/rampa-compuestas-v93.json) | el valor del ítem, con la cifra de hoy |
| **T56** | cerrado | [fase-6-closures-v93.md](fase-6-closures-v93.md) | el control negativo: **real 6, barajado máximo 2** |
| **T57** | cerrado | [rampa-compuestas-v93.json](../../examples/rampa-compuestas-v93.json) | lo que haría falta para cobrar el margen entero |
| **T58** | propuesta_con_ADR | [fase-6-closures-v93.md](fase-6-closures-v93.md) | `V90-4` **no se cierra**: se re-declara con la cifra nueva |
| **T59** | cerrado | [banco-compuesto-v93.json](../../examples/banco-compuesto-v93.json) | los cuatro bancos, el contrato y las confirmaciones |
| **T60** | propuesta_con_ADR | [fase-6-closures-v93.md](fase-6-closures-v93.md) | `capacidad_solo_tejido`: **480 generaciones** de precio |
| **T61** | cerrado | [fase-6-closures-v93.md](fase-6-closures-v93.md) | el cierre de la fase |

## 2 · La rampa, ejecutada (T54, R133)

`valor = base × (confirman / 4)`, con `base = 7/61` y **1 de 4** confirmando. La tabla se genera con
`scripts/rampa-compuestas-v93.py`, no a mano:

| confirman | factor | valor | Δ puntos vs hoy |
| ---: | ---: | ---: | ---: |
| **1 de 4** (hoy) | 0,2500 | **0,028689** | — |
| 2 de 4 | 0,5000 | 0,057377 | **+0,1148** |
| 3 de 4 | 0,7500 | 0,086066 | **+0,2295** |
| **4 de 4** | 1,0000 | 0,114754 | **+0,3443** |

**Mover solo las confirmaciones vale +0,3443 como máximo.** El margen de 3,8852 que publica el
tablero **no se cobra moviendo confirmaciones**: hace falta mover la base.

### La base necesaria, para cada objetivo y cada número de confirmaciones

| objetivo | 1 de 4 | 2 de 4 | 3 de 4 | 4 de 4 |
| ---: | --- | --- | --- | --- |
| **0,25** | base 1,0000 = 61,0 | base 0,5000 = 30,5 | base 0,3333 = 20,3 | base 0,2500 = 15,2 |
| **0,53** | **base 2,1200 = 129,3** ⟵ imposible | **base 1,0600 = 64,7** ⟵ imposible | base 0,7067 = **43,1** | base 0,5300 = **32,3** |

**Dos de las cuatro filas de 0,53 son aritméticamente imposibles**: piden una base mayor que 1, y la
base es `resueltas / 61`. Ese es el hallazgo de la fase, y desmonta la condición que el tablero venía
publicando: **«0,029 → 0,53» no se alcanza con una confirmación más, ni con dos.**

## 3 · El valor del ítem, con la cifra de hoy (T55)

| campo | valor |
| --- | ---: |
| `base_hoy` | 0,114754 (**7 de 61**) |
| `confirman_hoy` | **1 de 4** |
| `valor_hoy` | **0,028689** |
| `margen_a_uno` | **3,8852** puntos |

**El ítem no se recablea.** La fase 5 re-midió **uno** de los cuatro bancos y su base bajó de 8/61 a
6/61 con un estadístico distinto del `p_binomial` del juez. Recablear con eso sería cobrar una
medición parcial y mezclar dos estadísticos con el mismo nombre (R123, R152). La capacidad sigue en
**69,07**.

## 4 · El control negativo (T56, R92)

Se sustituye la lista de piezas de cada tarea compuesta por la de otra tarea del mismo banco,
**rotando en k**, conservando su `solucion_esperada`: la tarea pide lo que pedía, pero las respuestas
que se le concatenan son de otro sitio.

| | valor |
| --- | ---: |
| **real** | **6 de 61** |
| barajado, máximo de 60 rotaciones | **2 de 61** |
| barajado, mediana | **0 de 61** |
| rotaciones en que el real supera al barajado | **60 de 60** |

**La señal no es azar.** El barajado nunca llega a 6 y en la mayoría de rotaciones da 0. Lo que la
señal mide es pequeño (6 de 61) y bajó respecto a la ronda 89 (8), pero **no es un artefacto**.

## 5 · Lo que haría falta para cobrar el margen entero (T57)

Para que el ítem llegue a **0,53** —el valor con el que el tablero calcula los +3,8852—:

| escenario | base necesaria | tareas de 61 | ¿posible hoy? |
| --- | ---: | ---: | --- |
| con **3 de 4** confirmando | 0,7067 | **43,1** | sí, es una fracción válida |
| con **4 de 4** confirmando | 0,5300 | **32,3** | sí |

**La naturaleza de lo que falta está clara:** no es un banco nuevo ni una confirmación más. Es que el
tejido resuelva **32 de las 61 tareas compuestas** en vez de 7 — un factor **4,6×** en la capacidad de
composición. Eso es un cambio de régimen del método, no del instrumento, y es lo que cuatro rondas
han intentado sin conseguirlo.

## 6 · `V90-4`, re-declarado (T58)

**No se cierra.** El hueco pedía «re-medir los cuatro bancos compuestos». La ronda 93 ha re-medido
**uno** y su resultado **baja** la base (8/61 → 6/61 con el estadístico de `acierta()`).

Se re-declara con la cifra nueva y con el precio exacto de los tres que faltan:

**T48 · el banco 2.** **210 generaciones.**
`scripts/measure-compuesto-v93.py --banco composite-bank-v78-val-p1.json`
Criterio: `verificacion` y su `p` sobre las 49 tareas.

**T49 · el banco 3.** **294 generaciones.**
`scripts/measure-compuesto-v93.py --banco banco-ciego-1-v79.json`
Criterio: ídem sobre las 50 tareas del ítem.

**T50 · el banco 4.** **294 generaciones.**
`scripts/measure-compuesto-v93.py --banco banco-ciego-2-v79.json`
Criterio: ídem sobre las 59 tareas del ítem.

**Total: 798 generaciones**, fuera del presupuesto de la ronda 93 (419 de 500). Dueño: la ronda 94.

## 7 · `capacidad_solo_tejido`, con su precio (T60)

No se puede medir esta ronda, y el precio está calculado:

- **Banco:** `examples/ciego-1-v82.json`, **80 tareas**, sello
  `a64c19bf7e6bce694f3807e32d3474a627495d62425602dde576777b3f999045`.
- **Celdas:** 6.
- **Precio: 80 × 6 = 480 generaciones.** Comando:
  `.venv/Scripts/python.exe scripts/measure-ejes-v82.py --salida=v93`
- **Criterio de cierre:** `p < 0,05` en `solo_tejido / (solo_tejido + solo_router)`. Hoy: 3 contra 5,
  `p = 0,7266` → **no medible** (R126).
- **Por qué no ahora:** la fase 6 tiene presupuesto 0 y 480 no caben en los 81 que quedan de la ronda.

**Lo que sí se sabe sin medir:** el eje sale de un banco de 80 tareas y su resolución declarada es
0,7500. Para que `p < 0,05` con la proporción de hoy harían falta **7 de 8** discordantes del lado del
tejido, y hay **3 de 8**. La distancia no es de generaciones: es de régimen.

## 8 · Lo que la fase deja dicho

1. **El margen del ítem no se cobra con confirmaciones.** +0,3443 es el techo si la base no se mueve.
2. **La condición que el tablero publicaba era imposible en dos de sus cuatro lecturas.** Ahora está
   ejecutada y publicada con las filas marcadas.
3. **La señal del ítem no es azar** (6 contra máximo 2 en 60 rotaciones), pero es pequeña.
4. **`V90-4` sigue abierto** con 798 generaciones de precio, y `capacidad_solo_tejido` con 480.

## 9 · Presupuesto ejecutado

**0 de 0.** La fase entera lee del árbol: una tabla generada y dos controles calculados sobre
volcados que ya existían.

## 10 · El comando de verificación

```bash
.venv/Scripts/python.exe scripts/rampa-compuestas-v93.py
.venv/Scripts/python.exe scripts/check-fase.py 6
```
