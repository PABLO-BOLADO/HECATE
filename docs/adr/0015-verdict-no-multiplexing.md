# ADR 0015 · QUIC no sustituye a TCP en la salida: el bloqueo de cola que iba a resolver nunca existió

- **Estado:** aceptado
- **Fecha:** 2026-10-28
- **Fase:** 9 del roadmap (`v1.8.0`)
- **Sustituye:** el criterio de aceptación del ADR 0014, que pedía «una medición donde QUIC gane»
- **Se apoya en:** [ADR 0014](0014-multi-stream-transport.md) (motor implementado),
  [ADR 0013](0013-quic-emulated-measurement.md) (medición con `netem`)

## El ticket pedía declarar ganador

La tarea de `v1.8.0` describía el experimento y su resultado esperado en la misma frase:

> Si TCP bloquea las otras 49 peticiones detrás de la primera (HOL blocking), pero QUIC las
> responde inmediatamente, el test debe fallar intencionadamente… indicando que QUIC ha ganado.

Un experimento cuyo criterio de éxito está escrito antes de medir no es un experimento: es una
confirmación. La premisa se comprobó antes de aceptarla, y la premisa es falsa.

## Lo que se midió

50 peticiones contra un servidor en loopback; la primera se retiene 500 ms en el servidor. Si hay
bloqueo de cabeza de cola, las otras 49 esperan detrás de ella.

| Configuración | Rápidas antes de la lenta | Última rápida |
| --- | --- | --- |
| **A** · TCP, **1** conexión multiplexada | **0 / 49** | 512,9 ms |
| **B** · QUIC, 1 conexión, 50 flujos | **49 / 49** | 92,0 – 269,8 ms |
| **C** · TCP, **50** conexiones (lo que hace el pool) | **49 / 49** | **4,5 ms** |

De aquí salen tres hechos y ningún ganador cómodo:

1. **El bloqueo de cabeza de cola es real** (A). No es una hipótesis de manual: 49 peticiones
   rápidas se convierten en una sola latencia de 513 ms.
2. **QUIC lo elimina** (B). Los flujos son independientes y se comportan como tales.
3. **HECATE nunca lo tuvo** (C). El `PeerPool` abre **una conexión por petición**, así que no hay
   cola compartida que bloquear. En la comparación que el propio ticket propuso, TCP gana por
   **20–60×**.

El test no falla «indicando que QUIC ha ganado». Falla la premisa: se comparó QUIC contra una
arquitectura que el repo no usa.

## La decisión

**QUIC sigue siendo opcional y TCP sigue siendo el transporte por omisión.** No por inercia ni por
falta de motor —el motor es real y está probado de extremo a extremo— sino porque la ventaja que se
le atribuía ya estaba resuelta por otra vía, más barata y sin certificados.

Lo que **sí** cambia con este ADR es la pregunta pendiente. Ya no es «¿cuándo gana QUIC?» sino
«¿qué tendría que cambiar en el pool para que los flujos sirvieran de algo?».

## La condición de reapertura, ahora concreta

QUIC vuelve a la mesa con **una** de estas dos, medida:

1. **Multiplexación real.** Hoy `IDLE_PER_PEER` (32) cuenta **conexiones**: con QUIC se reutiliza un
   flujo, no se abren varios en paralelo. Devolver varios flujos vivos del mismo par es el único
   diseño que aprovecha los flujos independientes, y el único escenario donde QUIC puede ganar a la
   conexión por petición.
2. **Pérdida.** En loopback no hay pérdida que recuperar, y la recuperación por flujo es la virtud
   real de QUIC. La condición sigue siendo la del ADR 0013: `netem` con pérdida ≥ 0,1 % sobre dos
   contenedores. Sin eso, seguir midiendo en loopback sólo repetirá esta tabla.

## Seguimiento en `v1.9.0`: la condición 1 se cumple, y al cumplirse apareció un defecto

El `QuicConnector` ya reutilizaba una conexión por par **en el camino feliz**, pero no bajo
concurrencia: soltaba el candado antes del *handshake*, de modo que 50 peticiones simultáneas con el
pool frío abrían 50 conexiones TLS —50 *handshakes*— mientras el código «parecía» multiplexar. El
instrumento que lo habría delatado (`open_connections`, que contaba entradas del mapa) también
mentía: la segunda conexión sobrescribía la entrada de la primera y la vieja seguía viva.

Corregido en `v1.9.0` tomando el candado durante el *handshake*, y con `QuicConnector::handshakes()`
como instrumento honesto. Medido (`docs/benchmarks/quic-stress.md`, experimentos D y E):

| | Tiempo (50 peticiones) | Handshakes |
| --- | --- | --- |
| 1 conexión + 50 flujos | **35,4 ms** | **1** |
| 50 conexiones + 1 flujo | 479,5 ms | 50 |

**La multiplexación gana por 13,5×** cuando se compara QUIC contra QUIC. Es la primera medición de
este repositorio en la que QUIC gana algo, y gana exactamente lo que se le atribuía: el *handshake*.

**La decisión de este ADR no cambia**, y conviene decir por qué sin adornos: en la comparación que
aplica al camino de datos —TCP con una conexión por petición contra QUIC con flujos— los dos empatan
en loopback (6,6 ms frente a 7,6 ms en la última rápida de 50). Que QUIC sea 13,5× mejor que *sí
mismo sin multiplexar* no lo hace mejor que TCP. La condición 2 —pérdida real— sigue abierta.

## Lo que este ADR no dice

No dice que QUIC sea mala idea. Dice que **el argumento con el que se pedía era falso**, y que
adoptar un transporte porque su virtud teórica suena bien, sin comprobar que el defecto exista, es
la forma más cara de no mejorar nada: se paga en certificados, dependencias y superficie de ataque
para resolver un problema que ya no se tenía.

Tampoco cierra la deuda del pool: la salida pasa por `TransportConnector` desde `v1.8.0`, pero
`IDLE_PER_PEER` sigue contando conexiones. Eso queda abierto y anotado en `STATUS.md` §4.2.
