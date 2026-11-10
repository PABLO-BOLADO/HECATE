# El coste del hardware, con la cuenta hecha (v90 · T71)

> **Artefacto de T71.** La recomendación de T69 es **esperar**, y este documento **no la cambia**: pone el
> precio (~$360) para que el día que se decida comprar no haya que discutirlo, lo compara con lo que
> cuesta la alternativa y dice qué se pierde mientras no se compra.

## 1 · El desglose

| concepto | coste | imprescindible | qué pasa si falta |
| --- | ---: | :---: | --- |
| Jetson Orin Nano Super (8 GB, ARM64, 67 TOPS) | ~$249 | **sí** | sin ella, `nodos_fisicos` llega a 2 de 3 como mucho |
| Radxa Cubie A7Z (8 GB, Allwinner A733, ARM64) | ~$60 | **sí** | ídem: sin dos placas no hay vía C |
| fuente oficial Jetson | ~$25 | sí | la placa no arranca con cualquier fuente |
| microSD / NVMe de 64 GB | ~$15 | sí | sin medio de arranque no hay sistema |
| cables, adaptador USB-UART, disipador | ~$11 | recomendable | el UART es la única consola si la red no sube |
| **total** | **~$360** | | |

## 2 · Lo que cuesta la alternativa

| alternativa | coste | qué da | qué no da |
| --- | ---: | --- | --- |
| **esperar** ← **la recomendación** | $0 | 69,85, los 4 tickets de hardware abiertos **y la condición A del ADR 0061 intacta** | ningún punto de `nodos_fisicos` |
| **no comprar nunca** | $0 | ídem, y cierra `C3`/`C4` por decisión (ADR 0054) | lo mismo, sin vuelta atrás |
| **sólo Jetson** | ~$285 | `nodos_fisicos` 2 de 3 (+1,67), ARM64 + GPU | vía C: no hay segunda placa |
| **sólo Radxa** | ~$110 | `nodos_fisicos` 2 de 3 (+1,67), ARM64 barato | inferencia: RAM justa |
| **el par** | **~$360** | `nodos_fisicos` **3 de 3** (+3,33) y vía C | heterogeneidad de centro de datos |
| **alquilar ARM64 en nube** | ~$20/mes | ARM64 real, compilación | **no cuenta para `nodos_fisicos`**: no hay `uname -a` de una máquina propia documentada como nodo del organismo |

**La nube no sirve para este ítem.** El ítem cuenta **placas propias** con su `uname -a` guardado en
`docs/operations/`; una instancia alquilada no es un nodo del organismo y no se documenta como tal.
Cuesta $20/mes y da **cero** puntos: es la peor opción en puntos por dólar.

**`esperar` y `no comprar nunca` dan el mismo número hoy y no son lo mismo.** `esperar` deja la puerta
abierta a que la condición A se cumpla o a que el titular invoque la B; `no comprar nunca` la cierra,
porque el criterio de eliminación de `C3`/`C4` es «si la placa no se compra, ADR 0054 lo declara
cerrado por decisión». Lo que se recomienda es lo primero.

## 3 · El coste por punto, y por qué el par es la única opción racional

| compra | puntos | $/punto |
| --- | ---: | ---: |
| sólo Jetson | +1,67 | **$171** |
| sólo Radxa | +1,67 | **$66** |
| **el par** | **+3,33** | **$108** |

Comprar **una** placa cuesta entre 66 y 171 dólares por punto. Comprar **las dos** cuesta 108. La Radxa
sola es la más barata por punto, y **no llega a R38**: +1,67 sobre 69,85 da 71,52, que sí supera 70,92
— pero deja el ítem en 0,667 y el ticket `C4` sin cerrar, porque la vía C exige **dos** `uname -a`.

**El par es la única compra que cierra los dos tickets a la vez.** Comprar una sola placa deja trabajo
abierto que ya se ha pagado a medias, y eso es lo caro.

**Y ninguna de las tres filas está autorizada hoy.** El ADR 0061 exige la condición A (cuatro partes a
la vez) y está en **2 de 4**: la capacidad vale **62,94 %** con los umbrales de `v4.1.0` frente a los
80 % exigidos, y el motor lleva **8 de 14** mejoras. Este apartado dice **qué comprar si se compra**, no
que se compre.

## 4 · Lo que se pierde si no se compra

| qué | consecuencia |
| --- | --- |
| `nodos_fisicos` se queda en 0,333 | **3,33 puntos** de capacidad que no se cobran nunca (5,00 pts de peso × 0,667 de recorrido) |
| `C3`, `C4`, `P68-16`, `P68-20` | siguen abiertos y bloqueados; **cuatro de los ocho abiertos del backlog** |
| ARM64 | nunca se compila en placa; `hardware-agnosticism.md` sigue siendo una promesa |
| la vía C | no se mide; el ADR 0054 la declara no medida, no falsada |

**El coste de no comprar no es $0: es 3,33 puntos de capacidad que no se cobran y cuatro tickets que no
se cierran.** Lo que sí se ahorra son los $360, y esa es la decisión que T69 toma al revés.

## 5 · El riesgo, cuantificado

La recomendación es **esperar**, y este documento no la cambia: pone el precio para que el día que se
decida comprar no haya que discutirlo. El riesgo es gastar y no llegar:

| escenario | probabilidad declarada | resultado |
| --- | --- | --- |
| las dos placas llegan y se documentan | **la que se espera** | +3,33 puntos, `C3` y `C4` cerrados |
| llegan y sólo se documenta una | posible | +1,67; $360 pagados y la mitad del trabajo |
| llegan y no arrancan | baja | $0 puntos; los tickets siguen abiertos con su criterio escrito |
| no se compran | decisión | $0 y 0,333 |

**La probabilidad no se inventa.** No hay serie histórica de compras de hardware en este proyecto y
poner un número sería rellenar un hueco (R124). Lo que sí se declara es que el escenario malo **no
empeora nada**: el ítem se queda como está y el dinero es lo único perdido.

## 6 · Lo que este documento no afirma

- **No afirma** que $360 sea el precio final. Son precios de catálogo a la fecha del documento, sin
  envío ni aduana; el orden de magnitud es lo que sostiene la decisión, no el céntimo.
- **No afirma** que el par sea suficiente para la heterogeneidad de centro de datos: no lo es.
- **No incluye** el coste de oportunidad del tiempo de montaje. Es trabajo, no dinero, y no se suma a
  un presupuesto en dólares (no se mezclan unidades).

## 7 · Reproducirlo

Los precios están en [`hardware-acquisition-v40.md`](hardware-acquisition-v40.md) §1 y el criterio de
recuento en `nodos_fisicos()` de `scripts/compute-capacity.py`.
