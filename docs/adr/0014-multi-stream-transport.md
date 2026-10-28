# ADR 0014 · Transporte por flujos y motor QUIC: implementados, opcionales y sin promesa de mejora

- **Estado:** aceptado (revisado: QUIC se implementa)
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

## Decisión final (revisada al implementar `quinn`)

Este ADR nació con otra decisión: **no** añadir `quinn` en `v1.7.0`, apoyándose en que el
`PeerPool` ya usa una conexión por petición y, por tanto, el bloqueo de cabeza de cola no ocurre hoy.
Esa conclusión sobre el `PeerPool` **sigue siendo correcta** y se mantiene. Lo que cambió es la
decisión de producto: se implementa el motor igualmente, y aquí queda registrado por qué se puede
hacer sin mentir sobre lo que aporta.

1. **Se implementa y publica el transporte por flujos.** Correcto por sí mismo: la abstracción
   refleja la forma de las redes modernas y permite migrar el worker por partes.
2. **Se añade `quinn` 0.11 y se implementa `QuicEngine`** ([`crate::quic`]): flujos bidireccionales
   sobre una conexión por par, con el mismo formato de cable que TCP.
3. **QUIC es opcional y no es el valor por omisión.** `--transport quic` exige certificado y clave;
   sin ellos el nodo **no arranca** y el error nombra la bandera que falta. Un nodo que se
   autofirmara no podría ser autenticado por nadie.
4. **No se declara ninguna mejora de rendimiento.** Los números medidos van en la dirección
   incómoda; están abajo.

## Coste real, corregido

Una versión anterior de este ADR afirmaba **66 cajas** para `quinn`. Era una estimación heredada de
una prueba externa y **era falsa**. La cifra medida en este árbol, con `default-features = false` y
`rustls-ring`, es:

| Métrica | Antes | Después | Δ |
| --- | --- | --- | --- |
| Cajas en `Cargo.lock` | 203 | **227** | **+24** |
| Cajas declaradas en el workspace | 10 | 13 | +3 (`quinn`, `rustls`, `rustls-pemfile`) |

## Qué se midió al ejecutarlo

| Medición | Resultado | Qué significa |
| --- | --- | --- |
| 8 idas y vueltas, QUIC (1 conexión, 8 flujos) | **8,74 ms** | — |
| 8 idas y vueltas, TCP (8 conexiones, como el `PeerPool`) | **2,07 ms** | — |
| Cociente | **4,23× más lento QUIC** | En loopback TCP gana: no cifra. Era previsible y se publica igual |
| Dos flujos de 400 ms sobre una conexión | **412 ms en total** | Son independientes: si compartieran cola serían ~800 ms |
| Nodo real con `--transport quic` | responde `Health` | El flag no es una rama muerta |

**Conclusión honesta:** el motor funciona y los flujos son independientes; **QUIC no es más rápido
en este repositorio, y hoy no hay motivo para usarlo por defecto**. Su ventaja —no repetir el
*handshake* al abrir un flujo— sólo paga por encima de [`crate::IDLE_PER_PEER`] (32) conexiones
concurrentes contra el mismo par, un régimen que ningún test de este repositorio ha ejercitado.

## Condición de reapertura (cuarta versión, y la primera medible de punta a punta)

> QUIC pasará a ser el transporte por omisión cuando exista una medición con `netem` en dos
> contenedores que compare, **a concurrencia superior a `IDLE_PER_PEER`** y con pérdida ≥ 0,1 %, el
> p95 de TCP contra el de QUIC.

El umbral de 32 no es un detalle: por debajo, el `PeerPool` ya evita el *handshake* y QUIC sólo
puede empatar o perder, como muestra la tabla de arriba.

## Consecuencias

- **Mejora:** el worker ya no nombra `TcpStream` ni `TcpListener` en su camino de entrada; sirve por
  el transporte que le inyecten. Hay una segunda implementación real del trait, así que la
  abstracción no es una declaración de intenciones: QUIC y TCP son intercambiables y hay un test
  que lo ejerce con una función que sólo conoce `TransportStream`.
- **Empeora:** +24 cajas, `ring` compilando código C, y dos implementaciones que mantener. El
  beneficio medido en loopback es **negativo** (4,23× más lento).
- **Queda abierto:** la medición con `netem`, que sigue exigiendo Docker o dos máquinas. El
  instrumento está en [`docker/apply-netem.sh`](../../docker/apply-netem.sh); aquí no hay Docker.
- **Riesgo declarado:** un motor nuevo y opcional que nadie usa por omisión puede podrirse. El test
  de extremo a extremo (`crates/core/hecate-node/tests/quic_transport.rs`) arranca el binario con
  `--transport quic`, así que la puerta lo ejercita en cada `verify.sh`.
