# ADR 0014 · Transporte por flujos: el trait rediseñado, y por qué QUIC sigue esperando

- **Estado:** aceptado
- **Fecha:** 2026-10-28
- **Fase:** 9 del roadmap (`v1.7.0`)
- **Sustituye parcialmente:** [ADR 0013](0013-quic-emulated-measurement.md), en el sentido de que
  ahora la condición 1 está cumplida

## Lo que este ADR cierra

El ADR 0013 dejó dos condiciones para implementar QUIC:

> 1. `TransportEngine` expone flujos independientes, y el worker sabe usarlos.
> 2. Existe una medición con `netem` sobre dos contenedores con pérdida ≥ 0,1 % que muestre que el
>    p95 mejora al cambiar de transporte.

**La condición 1 queda cumplida por este ADR** con los traits `TransportStream`,
`TransportListener` y `TransportConnector`. La condición 2 **sigue sin cumplirse**, y este ADR
explica por qué no bloquea lo que sí se entregó y por qué sí bloquea `quinn`.

## Qué se implementó

| Pieza | Qué sustituye | Qué garantiza |
| --- | --- | --- |
| `TransportStream` (`&mut self`) | `TransportEngine` (`&self` + mutex interno) | Un dueño por flujo. Dos flujos no pueden estorbarse porque **no comparten nada**, y el compilador lo impone |
| `TransportListener::accept()` | poseer un `TcpListener` | El worker deja de saber si por debajo hay TCP, QUIC o memoria |
| `TransportConnector::connect()` | `TcpStream::connect` en el pool | El `PeerPool` podrá abrir flujos sin nombrar TCP |
| `TransportPair` | — | Escucha y salida del **mismo** backend, en un solo tipo |
| `TcpStreamChannel` / `TcpStreamListener` / `TcpStreamConnector` | `TcpEngine`/`FrameStreamEngine` | Cable byte a byte idéntico: un cliente antiguo habla con un servidor nuevo |

El trait antiguo **se conserva** y se documenta como legado. El motivo de no marcarlo
`#[deprecated]` está medido, no supuesto:

```
error: use of deprecated trait `transport::TransportEngine`
    = note: `-D deprecated` implied by `-D warnings`
```

En un repositorio con `-D warnings`, `#[deprecated]` **no avisa: rompe la compilación**. Marcarlo
obligaría a `#[allow(deprecated)]` en los siete ficheros que lo usan (41 menciones), con lo que la
marca dejaría de significar nada. Un nombre explícito y un bloque de documentación cumplen la misma
función sin impedir la migración incremental, que es precisamente lo que hace falta cuando el cambio
atraviesa cuatro capas.

## La propiedad que justifica el cambio, medida

El trait antiguo no podía expresar esto, y el nuevo sí:

| Escenario | Con el trait nuevo | Si los flujos se serializaran |
| --- | --- | --- |
| 2 flujos contra un eco de 400 ms | **< 700 ms** | ~800 ms |
| 5 flujos contra un eco de 200 ms | **< 700 ms** | ~1000 ms |

Son los tests `un_flujo_lento_no_bloquea_a_otro` y `cinco_flujos_en_paralelo_cuestan_lo_que_uno`.
La distinción es de tipo: con `send(&self)`, el segundo flujo esperaría el candado del primero y el
test tardaría el doble. Con `&mut self`, cada flujo tiene su dueño.

## Hallazgo que cambia el cálculo sobre QUIC

Al ir a justificar `quinn` se revisó el camino de datos real, y apareció algo que el ADR 0013 no
había considerado:

> **`PeerPool` ya usa una conexión por petición.** `checkout` saca un socket del pool, `exchange`
> escribe la petición y lee la respuesta, y `checkin` lo devuelve. Ningún socket atiende dos
> peticiones a la vez, y el pool guarda hasta **`IDLE_PER_PEER = 32`** por par.

Consecuencia: **el bloqueo de cabeza de cola que el ADR 0013 midió (0/5 frente a 2/5) no ocurre en
el camino de datos de HECATE.** Lo medido era «1 conexión compartida frente a 5 conexiones», y
HECATE ya está en el segundo caso por diseño.

Eso deja el beneficio incremental de QUIC reducido a una cosa, y es concreta:

| Ventaja de QUIC | ¿Aplica a HECATE? |
| --- | --- |
| Independencia entre flujos (sin HOL) | **Ya la tiene**, vía una conexión por petición |
| Evitar el *handshake* al abrir flujo | **Sí, pero solo por encima de 32 conexiones concurrentes por par.** Por debajo, el pool reutiliza y no hay handshake |
| TLS 1.3 y cifrado | **No hay TLS que sustituir**: el plano de datos va en claro. QUIC *añadiría* el coste del handshake criptográfico que hoy no se paga |
| 0-RTT, migración de conexión | Marginal para un pipeline de peticiones cortas |

Y el instrumento disponible (el relé de `tests/network_emulation.rs`) **no puede medir la ventaja
que queda**: hace `accept`/`connect` locales, así que el *handshake* no atraviesa el enlace emulado.
Medir el ahorro de *handshake* exige `netem` real, que exige Docker, que no está instalado.

## Decisión

1. **Se implementa y publica el transporte por flujos.** Es correcto por sí mismo: la abstracción
   refleja la forma de las redes modernas y permite migrar el worker por partes. No depende de QUIC.
2. **No se añade `quinn` en `v1.7.0`.** No por la condición 1, que ya está cumplida, sino porque
   **la condición 2 sigue sin poder cumplirse**, y porque el beneficio incremental medible se reduce
   a evitar *handshakes* por encima de 32 conexiones concurrentes por par — un caso que ningún test
   de este repositorio ha ejercitado nunca, ni en loopback.
3. **`quinn` es viable y está verificado**: compila en este toolchain con **66 paquetes** (medido con
   `cargo add` + `cargo build` en un crate desechable). El obstáculo no es técnico.

## Condición de reapertura (actualizada, tercera versión)

> Se implementará QUIC cuando exista una medición con `netem` en dos contenedores que compare, **a
> concurrencia superior a `IDLE_PER_PEER`** y con pérdida ≥ 0,1 %, el p95 de TCP contra el de QUIC.
> El umbral de 32 no es un detalle: por debajo, el pool ya evita el *handshake* y QUIC solo puede
> empatar o perder.

Esta formulación es más exigente que la del ADR 0009 y que la del 0013, y es la primera que mide la
magnitud correcta. Las anteriores comparaban transporte sin fijar la concurrencia, que es
exactamente la variable que decide el resultado.

## Consecuencias

- **Mejora:** el worker podrá migrar a flujos sin cambiar el cable. La abstracción deja de mentir
  sobre lo que puede expresar. Se gana la capacidad de tener transporte multiplexado sin tocar a los
  consumidores.
- **Empeora:** quedan dos abstracciones conviviendo mientras dure la migración del `PeerPool` y del
  `Worker`. Es deuda declarada, no olvido.
- **Queda medido:** el coste de `quinn` (66 paquetes), la incompatibilidad de `#[deprecated]` con
  `-D warnings` (error literal), y la independencia de flujos (dos tests con umbral temporal).
