# ADR 0009 · Transporte: se cierra la decisión de QUIC sin implementarlo

- **Estado:** aceptado, **parcialmente sustituido por el [ADR 0013](0013-quic-emulated-measurement.md)**
- **Fecha:** 2026-10-27
- **Fase:** 8 del roadmap (`v1.3.0`)
- **Sustituye parcialmente:** [ADR 0008](0008-transport.md), que dejó la pila abierta

> **Nota de lectura (2026-10-28).** El veredicto de este ADR sigue en pie: la pila QUIC no entra.
> El ADR 0013 cambia **el motivo**: al ir a implementarla se midió que `TransportEngine` es un
> flujo único y que, detrás de él, QUIC sería estrictamente peor que TCP. La condición de medición
> de abajo **no se ha cumplido** y sigue vigente.

## Contexto

El ADR 0008 implementó la **política** de transporte y dejó la **pila** sin decidir: `quinn` o
`s2n-quic` aportarían ~30 cajas transitivas y una superficie criptográfica que el proyecto no
tiene. La decisión quedó pendiente para una fase posterior, y esta es esa fase.

Lo que se sabe hoy, y es todo lo que se sabe:

| Dato | Valor | Procedencia |
| --- | --- | --- |
| Pila QUIC en el proyecto | ninguna | `transport_quic::Transport::is_available()` sólo devuelve TCP |
| Coste de añadir `quinn` | ~30 cajas transitivas + `rustls`/`ring` | estimación del ecosistema, **no medida aquí** |
| Beneficio de QUIC en p95 | **no medido** | no hay pila con la que medir |
| Latencia que la política gobierna | 0,39–2,68 ms en loopback (p50, c1–c32) | `docs/benchmarks/host-guarantee.md` |

El último renglón es el que decide. La política de transporte se aplica a **activaciones entre
nodos**, y esas activaciones viajan en el mismo equipo o en una red local. A 2,68 ms de p50 en el
percentil 99, la diferencia entre TCP y QUIC —que aparece cuando hay pérdida y jitter reales— no
se puede manifestar en loopback: no hay pérdida que medir.

## Opciones consideradas

| Opción | Coste | Por qué se descarta o se elige |
| --- | --- | --- |
| **A · Implementar QUIC con `quinn`** | ~30 cajas, TLS propio, auditoría criptográfica | se descarta: pagar el coste sin poder medir el beneficio |
| **B · Retirar la recomendación de QUIC del código** | perder la política ya escrita y probada | se descarta: la política es correcta y su ausencia volvería a esconder el problema |
| **C · Dejar la política y declarar la pila ausente** | ninguno nuevo | **se elige** |

## Decisión

**No se añade ninguna pila QUIC en `v1.3.0`.** `transport_quic.rs` se queda como está: la política
con sus umbrales, `Transport::is_available()` devolviendo `true` sólo para TCP, y
`is_optimal()` devolviendo `false` cuando la red pide QUIC y no lo hay.

La condición para reabrir la decisión queda escrita y es comprobable:

> Se implementará QUIC cuando exista **una medición de red real entre dos nodos** con pérdida
> ≥ 0,1 % o jitter ≥ 5 ms que muestre que el p95 del pipeline mejora al cambiar de transporte.

Sin dos máquinas y una red con pérdida, esa condición no se puede cumplir, y añadir la pila antes
sería implementar a ciegas.

## Consecuencias

- **Mejora:** el proyecto no crece en dependencias que no puede justificar con una cifra. El árbol
  sigue con `tokio`, `tonic` y `serde` como únicas dependencias pesadas.
- **Empeora:** en una red con pérdida real —un enlace wifi saturado, un nodo remoto— HECATE
  seguirá usando TCP y pagará el bloqueo entre flujos. La política **detectará** la situación y
  pedirá QUIC; no podrá darlo.
- **Queda abierto:** medir. Las dos máquinas y la red con pérdida controlada son el requisito, y
  ninguno de los dos está disponible.
