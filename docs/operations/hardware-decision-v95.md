# Decisión de hardware · ronda 95

> **T77 · T78 · T79 · T80** · R41 (condición A), R148 (la cifra de esta ronda), R147 (el techo se
> recalcula), R10 (lo bloqueado se documenta, no se simula), ADR 0061 (hardware aparcado).
> **0 generaciones**: todo sale del JSON de la fórmula.

## 1 · El techo de esta ronda (T77)

**No se recalcula aquí: ya está publicado en [`techo-v95.md`](techo-v95.md)**, y duplicarlo en dos
documentos sería la forma más rápida de tener dos cifras (R123, R161). Lo que se copia es el número,
con su fuente:

| qué | valor | fuente |
| --- | ---: | --- |
| capacidad | **69,27** | `compute-capacity.py` |
| techo | **30,73** | `examples/techo-v95.json` |
| margen alcanzable | **20,4002** | idem |

## 2 · Los tres números del hardware, juntos (T78)

| cifra | valor |
| --- | ---: |
| nodos físicos | **1 de 3** |
| puntos que daría completarlos | **3,3333** |
| puntos por dólar | **0,009259** (**108,00 USD/punto**) |
| coste declarado | **360 USD** (dos nodos) |

$$\text{USD por punto} = \frac{360}{3{,}3333} = \mathbf{108{,}00}$$

**Y el número que importa de verdad, recalculado con la cifra de hoy:**

| qué | valor |
| --- | ---: |
| capacidad con el hardware comprado | **72,60** |
| objetivo del minor | 70,92 |
| **holgura sobre el minor** | **+1,68** |
| **¿alcanza el minor?** | **sí** |
| condición A (80 %) | **no**: faltarían **7,40** |

**La holgura sobre el minor ha MEJORADO esta ronda** (1,02 → **1,68**), y por una razón que no tiene
nada que ver con el hardware: la capacidad subió 0,75 al medir el eje de capacidad sobre el banco
entero ([ADR 0213](../adr/0213-el-eje-se-cobra-con-el-banco-entero.md)).

**Eso es exactamente el argumento en contra de comprar:** el margen que la compra aportaría **ya lo
ha aportado software esta misma ronda, con 0 generaciones**.

## 3 · La condición A del ADR 0061, con la cifra de esta ronda (T79)

| # | condición | valor | ¿cumple? |
| ---: | --- | --- | :---: |
| 1 | **capacidad ≥ 80 %** | **69,27** | **no** (faltan **10,73**) |
| 2 | motor 14 de 14 | 14 de 14 | sí |
| 3 | cinco transportes en `ingress` | 5 | sí |
| 4 | cascada de capacidad | medida | sí |

**A está en 3 de 4.** La que falta es la primera y **es la que decide**.

| con qué | capacidad | falta para 80 |
| --- | ---: | ---: |
| hoy | 69,27 | **10,73** |
| con los dos nodos comprados | 72,60 | **7,40** |

**Comprar 360 USD de hardware reduce la distancia a la condición A en 3,33 puntos y la deja en
7,40.** No la cruza. Y **ninguna palanca medida en cuatro rondas ha entregado 7,40 puntos**: el
máximo histórico fue **+4,77** (la instrucción cableada de la ronda 92), y aquello fue un cableado,
no una mejora.

## 4 · La comparación que decide (T78 · el dato nuevo)

| vía | margen en puntos | coste | ¿medida? |
| --- | ---: | --- | :---: |
| `nodos_fisicos` (hardware) | **3,3333** | **360 USD** + dos máquinas | sí |
| `tareas_compuestas_resueltas` (software) | **3,9836** | **0 generaciones** + una rampa | sí |

**La vía de software da 0,65 puntos MÁS que la de hardware, y cuesta cero euros.** No es una
coincidencia de esta ronda: es que `tareas_compuestas_resueltas` está en **0,0041** y su margen es
casi entero, mientras `nodos_fisicos` está en 0,3333 y su margen es de dos tercios.

**Y hay una diferencia que el margen no dice:** el hardware, además de dar menos puntos, **no
desbloquea lo que dice desbloquear** — ARM64 sigue sin compilar y el laboratorio Docker sigue sin
ejecutarse. La vía de software sí desbloquea la palanca que la ronda 94 nombró.

## 5 · La recomendación, con su cifra (T80)

**Recomendación: no comprar hardware en esta ronda.**

| # | razón | cifra |
| ---: | --- | --- |
| 1 | **no cumple la condición A** | 72,60 < **80**: faltarían **7,40** incluso después de comprar |
| 2 | **es la vía más cara del tablero, y la de menos margen** | **108,00 USD/punto** por **3,3333** puntos, frente a **0 USD** por **3,9836** de la vía de software |
| 3 | **no desbloquea lo que dice desbloquear** | pone `nodos_fisicos` en 3 de 3; **ARM64 sigue sin compilar** y el laboratorio Docker sigue sin ejecutarse |

**La razón 1 decide por R148**: el [ADR 0061](../adr/0061-hardware-decision.md) exige las cuatro
condiciones **en A a la vez**, y la condición 1 no se alcanza ni gastando.

**La razón 2 tiene hoy un dato que la ronda 94 no tenía:** por primera vez en el proyecto, **una
palanca de software supera en margen a la de hardware**. Comprar dos máquinas para conseguir 3,3333
puntos cuando hay 3,9836 disponibles sin gastar es pagar 360 USD por el camino más corto y más estrecho.

**La razón 3 dice cuál es la alternativa:** el margen alcanzable por software es **20,40** y la
palanca más barata de esta ronda costó **0 generaciones**.

**Lo que la recomendación NO dice:** no dice que el hardware sea inútil. Dice que **esta ronda no lo
paga**, y que mientras la condición 1 exija 80 % el hardware se compra por R148 (decisión del
titular), no por R38.

## 6 · El bloqueo, documentado y no simulado (R10)

| qué | estado |
| --- | --- |
| hardware | **bloqueado al 0 %** |
| ARM64 compilado | **no**, nunca |
| laboratorio Docker ejecutado | **no** |
| segunda máquina física | **no** |

**No se simula.** Un nodo emulado no es un nodo: contarlo subiría `nodos_fisicos` sin que exista la
máquina, y eso sería exactamente el defecto que R10 cierra. El ítem se queda en **0,3333** (1 de 3) y
así se publica.

## 7 · El comando

```bash
python scripts/hardware-decision-v95.py    # recalcula los tres numeros y la condicion A
python scripts/compute-capacity.py --json  # la fuente de todo
```
