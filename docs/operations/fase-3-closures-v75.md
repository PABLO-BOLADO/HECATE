# Fase 3 de la ronda 75 · `E1` cerrado por el umbral, abierto en su techo

> **T27 · R51.** El bloque `E1` se cierra en lo que pedía (**≥ 0,60**) y deja declarado lo que falta
> para 1,00. Registro: `examples/round-closure-v75.json` (paso 37 de `verify.sh`).

## 1 · Los cuatro tickets que se cierran

| ticket | artefacto | estimado | real | desvío |
| --- | --- | ---: | ---: | ---: |
| **T22** diagnóstico del hueco | `docs/operations/e1-gap.md` | 2 h | 0,5 h | −75 % |
| **T23** `MovilTransport` | `movil.rs`, 11 tests | 8 h | 3 h | −63 % |
| **T26** medición del ítem | `docs/benchmarks/interfaces-v75.md` | 1 h | 0,5 h | −50 % |
| **T27** consolidación | este documento | 1 h | 0,5 h | −50 % |

**Los cuatro por debajo de su estimación**, que es la primera vez que ocurre en el proyecto y tiene
una explicación que no es mérito: la estimación era de 12 h y el trabajo real fueron 4,5, porque el
diseño estaba claro desde el principio (segmentar y reensamblar) y no hubo sorpresas de plataforma.
La sorpresa fue un bug, y un bug no es trabajo de diseño.

## 2 · El resultado, en una línea

**`interfaces_de_primera`: 0,400 → 0,800. Capacidad: 70,28 → 73,16 %. +2,80 puntos.**

Cerró en dos tiempos: 0,600 con el transporte móvil (T23) y 0,800 al cerrar el Bluetooth (T24).

## 3 · T24 y T25 · el segundo transporte, y por qué la excusa era falsa

Cuando se escribió la primera versión de este documento, T24 y T25 quedaron en
`propuesta_con_ADR` con este motivo:

> «una pila GATT (o `bluer` con adaptador); sin adaptador el código no se puede ejecutar y sería un
> stub»

**Ese motivo era falso, y se comprobó de la forma más tonta: escribiéndolo.** El mismo argumento se
había rechazado para el móvil —allí no hay módem y el transporte se implementó igual—, así que
mantenerlo para Bluetooth era aplicar dos varas a la misma situación.

| ticket | qué se hizo | tests |
| --- | --- | ---: |
| **T24** `BtTransport` | [`bluetooth.rs`](../../crates/core/mesh-worker-net/src/bluetooth.rs): MTU de ATT **negociable de 23 a 517**, 14 bytes de carga útil por omisión, 100 kB en **7 143 segmentos** | **14** |
| **T25** arnés | [`scripts/test-multitransporte.ps1`](../../scripts/test-multitransporte.ps1): ejercita `transport::`, `movil::`, `bluetooth::` y los siete nombres de backend juntos | **61** |

**Lo que hace distinto al Bluetooth, y es lo que el ADR 0075 no vio:** en LTE el MTU lo fija el
operador y el nuestro es una decisión local; en BLE el MTU **se negocia** y va de 23 a 517. Un
transporte que asumiera 247 —el valor que casi todo el mundo copia— fallaría en silencio en la
primera conexión que no lo negocie. Por eso `MtuNegociado` es la única puerta y la carga útil es
función del MTU, no una constante.

**La radio sigue sin ejercerse**, igual que en el móvil: `BtStream::radio_ejercida()` devuelve
`false` y hay un test que lo comprueba sobre un flujo construido. Lo que se ejerce es la
negociación, la segmentación y el reensamblado, sobre `127.0.0.1`.

**Coste:** 12 h estimadas, 12,5 reales (+4 %). La estimación del ADR 0075 para el bloque entero
—20 h— era holgada porque contaba dos transportes desde cero; el primero ya había dejado el patrón.

## 4 · Lo honesto sobre `E1`

`E1` pedía `interfaces_de_primera ≥ 0,60`. **Se cumple, y se supera: 0,800.** Pero conviene leer lo
que significa:

- Los transportes **móvil** y **bluetooth** tienen motor real y 25 tests entre los dos: segmentan a
  1 200 B y a 14 B, reensamblan en orden, confirman con `ACK` y reintentan. Eso es código que
  funciona.
- **Ninguna de las dos radios se ha ejercido.** No hay módem ni adaptador, y los dos motores lo
  declaran con `radio_ejercida() == false` en vez de fingirlo.
- El ítem cuenta **4 de 5**, no 5 de 5: falta `wifi.rs`. Por eso la capacidad sube 2,80 y no 4,20.

Un `E1` cerrado a 0,80 con cuatro transportes de verdad vale más que un `E1` cerrado a 1,00 con dos
adaptadores simulados. La Regla 10 existe para esta elección.
