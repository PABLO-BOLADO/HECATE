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

**`interfaces_de_primera`: 0,400 → 0,600. Capacidad: 70,28 → 71,68 %. +1,40 puntos.**

## 3 · Lo que queda abierto, y por qué

| ticket | estado | qué lo desbloquea |
| --- | --- | --- |
| **T24** `BtTransport` | `propuesta_con_ADR` | una pila GATT (o `bluer` con adaptador); sin adaptador el código no se puede ejecutar y sería un stub |
| **T25** `test-multitransporte.ps1` con 4 | `propuesta_con_ADR` | necesita los cuatro transportes; hoy hay tres |

Los dos están en el [ADR 0075](../../adr/0075-remaining-tickets-v75.md), bloque 3.

## 4 · Lo honesto sobre `E1`

`E1` pedía `interfaces_de_primera ≥ 0,60`. **Se cumple.** Pero conviene leer lo que significa:

- El transporte **móvil** tiene motor real y 11 tests: segmenta a 1 200 B, reensambla en orden,
  confirma con `ACK` y reintenta. Eso es código que funciona.
- **La radio no se ha ejercido.** No hay módem, y el motor lo declara con
  `radio_ejercida() == false` en vez de fingirlo.
- El ítem cuenta **3 de 5**, no 5 de 5, y por eso la capacidad sube 1,40 y no 4,20.

Un `E1` cerrado a 0,60 con tres transportes de verdad vale más que un `E1` cerrado a 1,00 con dos
adaptadores simulados. La Regla 10 existe para esta elección.
