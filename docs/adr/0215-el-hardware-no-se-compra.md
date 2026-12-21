# ADR 0215 · El hardware no se compra, y por primera vez una palanca de software lo supera

- **Estado:** Aceptado
- **Fecha:** 2026-11-13
- **Ronda:** 95 · fase 8 (T77–T80)
- **Reglas:** [R148](0040-non-negotiable-rules.md) (el hardware se decide con la cifra de esta
  ronda), R41 (condición A), R10 (lo bloqueado se documenta, no se simula), R147 (el techo se
  recalcula)
- **Decide sobre:** [ADR 0061](0061-hardware-deferred.md) · el hardware sigue aparcado
- **Reemplaza a:** [`hardware-decision-v92.md`](../operations/hardware-decision-v92.md) como la
  decisión vigente

## 1 · La condición A, con la cifra de esta ronda

| # | condición | valor | ¿cumple? |
| ---: | --- | --- | :---: |
| 1 | **capacidad ≥ 80 %** | **69,27** | **no** (faltan **10,73**) |
| 2 | motor 14 de 14 | 14 de 14 | sí |
| 3 | cinco transportes en `ingress` | 5 | sí |
| 4 | cascada de capacidad | medida | sí |

**A está en 3 de 4, y la que falta es la que decide.**

## 2 · El dato nuevo: el software supera al hardware

| vía | margen en puntos | coste | ¿medida? |
| --- | ---: | --- | :---: |
| `nodos_fisicos` (hardware) | **3,3333** | **360 USD** + dos máquinas | sí |
| `tareas_compuestas_resueltas` (software) | **3,9836** | **0 generaciones** + una rampa | sí |

$$\text{margen}_{\text{software}} - \text{margen}_{\text{hardware}} = 3{,}9836 - 3{,}3333 = \mathbf{+0{,}6503}$$

**Es la primera vez en el proyecto que una palanca de software tiene más margen que la de hardware.**
No es una casualidad del cálculo: `tareas_compuestas_resueltas` está en **0,0041** (casi todo su
margen por delante) y `nodos_fisicos` está en **0,3333** (un tercio cubierto).

**Y la vía de software desbloquea lo que la de hardware no:** comprar dos nodos pone `nodos_fisicos`
en 3 de 3 y **deja ARM64 sin compilar y el laboratorio Docker sin ejecutar**. La palanca de software
es la que la ronda 94 nombró para el minor.

## 3 · La decisión

**No comprar hardware en esta ronda.** Tres razones, cada una con su cifra:

| # | razón | cifra |
| ---: | --- | --- |
| 1 | **no cumple la condición A** | 72,60 < **80**: faltarían **7,40** incluso comprando |
| 2 | **es la vía de menos margen y más caro** | **108,00 USD/punto** por 3,3333 puntos, frente a **0 USD** por 3,9836 |
| 3 | **no desbloquea lo que dice desbloquear** | ARM64 y el laboratorio Docker siguen bloqueados |

**La razón 1 decide por R148.**

### Y el argumento que la ronda 94 no podía hacer

La ronda 94 decía «comprar **sí** alcanza el minor (71,94 ≥ 70,92), con 1,02 de holgura». Hoy la
holgura es **1,68** — **sin comprar nada**.

| ronda | capacidad | holgura sobre 70,92 si se compra | qué la movió |
| --- | ---: | ---: | --- |
| 93 | 69,07 | 1,48 | — |
| 94 | 68,52 | 1,02 | dos instrumentos dejaron de mentir |
| **95** | **69,27** | **1,68** | **una medición se completó (+0,75)** |

**El margen que la compra aportaría lo ha aportado software en una sola ronda, con 0 generaciones.**
Comprar dos máquinas para asegurar una holgura que ya se consiguió midiendo el banco entero es pagar
360 USD por un problema que la ronda anterior resolvió gratis.

## 4 · Lo que la decisión NO dice

- **No dice que el hardware sea inútil.** Da 3,3333 puntos reales y sigue siendo la única vía medida
  que lleva `nodos_fisicos` a 3 de 3.
- **No cierra la puerta.** El hardware se compra **por R148** (decisión del titular, condición B), no
  por R38. Esta ronda solo declara que **no lo paga**.
- **No cambia el objetivo de 70,92.** Lo que cambia es el camino: software, con rampa, no compra.

## 5 · El bloqueo, documentado y no simulado (R10)

| qué | estado |
| --- | --- |
| hardware | **bloqueado al 0 %** |
| ARM64 compilado | **no**, nunca |
| laboratorio Docker ejecutado | **no** |
| segunda máquina física | **no** |

**Un nodo emulado no es un nodo.** Contarlo subiría `nodos_fisicos` sin que exista la máquina y
`estabilidad_de_la_politica` mediría una red que no existe. El ítem se queda en **0,3333** y así se
publica.

## 6 · Lo que deja dicho

1. **Un margen grande no es una palanca barata.** `nodos_fisicos` tenía el tercer margen del tablero
   (3,3333) y era la ruta más cara: 108 USD por punto. **El margen no dice el precio.**
2. **La comparación entre vías hay que hacerla, no suponerla.** Durante cuatro rondas el hardware fue
   «la única ruta medida que alcanza el minor». Dejó de serlo cuando se midió el eje sobre el banco
   entero, y nadie lo habría visto sin poner las dos columnas al lado.
3. **Comprar para cruzar un umbral no asegura el umbral.** La holgura pasó de 1,48 a 1,02 a **1,68**
   en dos rondas sin comprar nada. Un objetivo que oscila ±0,46 no se asegura con una compra: se
   asegura cobrando margen.
