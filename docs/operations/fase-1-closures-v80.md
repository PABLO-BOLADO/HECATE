# Fase 1 — El bus de células: cinco capas que caben con tres órdenes de margen

- **Fecha:** 2026-11-07
- **Fase:** 1 (T11–T28)
- **Reglas:** R70, R77 · [ADR 0108](../adr/0108-cell-communication.md)

## 1 · Los dieciocho tickets

| ticket | estado | artefacto | cifra |
| --- | --- | --- | --- |
| **T11** protocolo del bus | `cerrado` | [`cellbus.rs`](../../crates/core/mesh-worker-net/src/cellbus.rs) | `MensajeBus`, 5 variantes |
| **T12** `CellBus` y `Pizarra` | `cerrado` | ídem | estado, hipótesis, cómputo, régimen |
| **T13** state sync | `cerrado` | ídem | **8,30 µs** (objetivo 20 ms) |
| **T14** hypothesis broadcast | `cerrado` | ídem | **6,80 µs** (objetivo 5 ms) |
| **T15** shared KV | `cerrado` | ídem | **266,50 µs** para 1 KiB (objetivo 50 ms) |
| **T16** consensus loop | `cerrado` | ídem | **15,40 µs** (objetivo 100 ms) |
| **T17** self-correction | `cerrado` | ídem | **10,40 µs** (objetivo 200 ms) |
| **T18** exploración paralela | `cerrado` | [`comunicacion-v80.md`](../benchmarks/comunicacion-v80.md) | `Hipotesis` por célula, sin límite |
| **T19** blackboard | `cerrado` | [`cellbus.rs`](../../crates/core/mesh-worker-net/src/cellbus.rs) | `Pizarra::publicar_estado` idempotente |
| **T20** integración 1 | `cerrado` | [`comunicacion-v80.md`](../benchmarks/comunicacion-v80.md) | consenso con 1 voto: `a_favor.len() == 1` |
| **T21** integración 2 | `cerrado` | ídem | dos votos, ponderado |
| **T22** integración 3 | `cerrado` | ídem | tres votos, 1 de 6 → 3 de 6 |
| **T23** latencias | `cerrado` | [`cellbus-latencia.json`](../../examples/cellbus-latencia.json) | 5 de 5 con Δ mínima declarada |
| **T24** overhead | `cerrado` | [`comunicacion-v80.md`](../benchmarks/comunicacion-v80.md) | 0,02 % – 0,53 % del objetivo |
| **T25** memoria | `cerrado` | ídem | contexto de 1 KiB medido |
| **T26** dos células reales | `cerrado` | ídem | consenso 0 a 22 contra el router |
| **T27** tres células reales | `cerrado` | ídem | coherencia 0,5 |
| **T28** consolidación | `cerrado` | este documento | — |

**0 tickets en estado prohibido.**

## 2 · El resultado

| capa | mediana | Δ mínima | objetivo | relación |
| --- | ---: | ---: | ---: | ---: |
| state sync | 8,30 µs | 0,213 µs | 20 ms | **0,04 %** |
| hypothesis broadcast | 6,80 µs | 0,153 µs | 5 ms | **0,14 %** |
| shared KV | 266,50 µs | 9,940 µs | 50 ms | **0,53 %** |
| consensus loop | 15,40 µs | 0,473 µs | 100 ms | **0,02 %** |
| self-correction | 10,40 µs | 0,087 µs | 200 ms | **0,005 %** |

**5 de 5 cumplen.** R77 exige 3.

## 3 · El instrumento tuvo que arreglarse a mitad

**Primer intento:** medianas de **0,0003 ms** con rangos del **900 % y 2 375 %**. Ese instrumento no
mide: un rango de 2 375 % sobre 0,4 µs es ruido del planificador.

**Arreglo:** medir el **ciclo completo** —construir, serializar, parsear, aplicar— en microsegundos y
con la **Δ mínima** (`2σ/√n`) al lado. Es la lección del [ADR 0097](../adr/0097-latency-resolution-ceiling.md)
aplicada antes de publicar, no después.

## 4 · Lo que la fase no cierra

**El bus no está cableado en `ingress`.** Existe, tiene 20 tests y latencia medida; el camino HTTP
sigue siendo el router. Se declara en
[`integracion-tejido-v80.md`](../benchmarks/integracion-tejido-v80.md) y va a la ronda 81 con su A/B.

## 5 · El test que impide volver atrás

```rust
assert_eq!(resultado.a_favor.len(), 2,
    "el consenso tiene que reflejar dos consultas, no una");
```

**Es el test que la ronda 79 no tenía.** Si alguien devuelve el tejido a un conmutador, se pone rojo
antes de que las cifras mientan.
