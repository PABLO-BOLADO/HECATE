# Estrés de concurrencia: `head-of-line blocking` y el veredicto sobre QUIC

Medido en esta máquina (Windows 11, loopback, `cargo test --release` sobre
`crates/core/mesh-worker-net/tests/quic_stress.rs`). Un test por configuración, 50 peticiones
concurrentes contra el mismo servidor, y **la primera es lenta a propósito: 500 ms**.

La pregunta era: *¿QUIC evita el bloqueo de cabeza de cola que sufre HECATE?* La respuesta corta es
que el bloqueo existe, que QUIC lo evita, y que **HECATE nunca lo tuvo**.

## Las tres configuraciones

| | Configuración | Qué representa |
| --- | --- | --- |
| **A** | TCP, **1** conexión, 50 peticiones en orden | El escenario del paper: todo multiplexado sobre un flujo |
| **B** | QUIC, **1** conexión, **50 flujos** | Lo que QUIC aporta: flujos independientes |
| **C** | TCP, **50 conexiones**, una por petición | **Lo que `PeerPool` hace de verdad** |

## Resultados

| | Rápidas antes de la lenta | Última rápida | Lenta termina | Total |
| --- | --- | --- | --- | --- |
| **A** · TCP 1 conexión | **0 / 49** | 512,9 ms | 512,7 ms | 512,9 ms |
| **B** · QUIC 50 flujos | **49 / 49** | 92,0 ms | 532,8 ms | 532,8 ms |
| **C** · TCP 50 conexiones | **49 / 49** | **4,5 ms** | 512,8 ms | 512,8 ms |

Segunda ejecución de B (la varianza es real y se publica): última rápida a **269,8 ms**, total
567,3 ms.

## Qué dice cada fila

**A prueba que el bloqueo de cola existe.** Con un flujo ordenado, las respuestas salen en el orden
en que se pidieron. La lenta es la primera, así que **ninguna** de las otras 49 puede adelantarla: la
última llega a los 512,9 ms, prácticamente lo mismo que la lenta. Cero paralelismo útil.

**B prueba que QUIC lo evita.** Las 49 rápidas terminan antes de que la lenta acabe. El último
flujo rápido llega entre 92 y 270 ms —no en 4 ms, como en C, porque 50 flujos nuevos sobre una
conexión recién establecida pagan el *handshake* de TLS 1.3 y compiten por la ventana de
congestión—. Pero **adelantan a la lenta**, que es lo que se estaba midiendo.

**C prueba que HECATE no tenía el problema.** Con una conexión por petición no hay cola que
bloquear: cada petición tiene su propio socket y su propio flujo ordenado. La última rápida llega a
**4,5 ms**.

## El veredicto, que no es el que el ticket esperaba

El criterio de aceptación del prompt era «si TCP bloquea las otras 49 y QUIC las responde
inmediatamente, QUIC ha ganado». **La primera mitad de esa condición es falsa para HECATE**: TCP no
bloquea, porque no comparte conexión. Comparar A contra B y concluir «QUIC gana» sería cierto sobre
un sistema que este repositorio no es.

Con la comparación que sí aplica —**B contra C**— el resultado se invierte:

> **C (TCP, una conexión por petición) adelanta a B (QUIC, flujos) por un factor de 20 a 60** en la
> métrica que el propio ticket propuso.

Y eso sin contar que C ya era el comportamiento de `v1.7.0`: **el bloqueo de cabeza de cola nunca
estuvo en el camino de datos de HECATE**.

## Por qué, entonces, el `PeerPool` se migró al conector

No por rendimiento. Por dos razones que sí son reales:

1. **Coherencia de la abstracción.** El worker recibía por `TransportListener` y enviaba por
   `TcpStream`. Un nodo que escucha por un transporte y habla por otro es un nodo a medias; ahora
   entrada y salida las elige el mismo flag.
2. **La medición queda posible.** Sin el conector inyectable, cambiar el transporte de salida exigía
   editar el pool. Ahora es un `Arc<dyn TransportConnector>`, y el día que haya una razón medida
   para usar QUIC no hay que tocar el código de reenvío.

## Cuándo QUIC ganaría de verdad

No en esta tabla, porque el `PeerPool` ya abre una conexión por petición. La única ventaja que
queda es **no repetir el *handshake***, y eso sólo paga cuando el pool se queda sin flujos en caché:
por encima de `IDLE_PER_PEER` (**32**) peticiones concurrentes contra el mismo par. Este test usa
50, que es justo por encima —y aun así QUIC pierde, porque TLS cuesta más que el `SYN/SYN-ACK/ACK`
que ahorra en loopback—.

El caso en que QUIC debería ganar tiene dos ingredientes que aquí no existen:

- **Un RTT real entre máquinas** (0,3–0,6 ms en una LAN 1 GbE, no microsegundos), donde el
  *handshake* de tres vías pesa más.
- **Pérdida de paquetes**, donde la retransmisión de TCP detiene el flujo entero y la de QUIC sólo
  el flujo afectado.

Eso se mide con `docker/apply-netem.sh` en dos contenedores, y sigue pendiente porque Docker no está
instalado en esta máquina. Es la misma condición que dejaron escrita los ADR 0009, 0013 y 0014.

## Reproducir

```powershell
$env:CARGO_TARGET_DIR='C:\hecate-target'   # fuera de OneDrive: si no, el build se corrompe
cargo test -p mesh-worker-net --test quic_stress -- --nocapture
```

Las cifras salen por `stderr` con el prefijo `A)`, `B)`, `C)`, `D)` y `E)`.

---

# v1.9.0 · la comparación justa: multiplexar contra conectar

La tabla de arriba compara **transportes**. Esta compara **diseños dentro del mismo transporte**, y
es la que el ADR 0015 dejó como condición de reapertura: *«multiplexación real de flujos»*.

| | Configuración | Handshakes TLS 1.3 |
| --- | --- | --- |
| **D** | `PeerPool` sobre QUIC, 50 peticiones concurrentes | **1** |
| **E** | 50 conectores independientes, un flujo cada uno | **50** |

Servidor uniforme: **todas** las peticiones tardan 20 ms. Con una petición lenta de 500 ms los dos
lados arrastrarían el mismo medio segundo fijo y la diferencia relativa quedaría enterrada; el
experimento mide coste de conexión, no comportamiento de cola.

## Resultados

| | Tiempo total (50 peticiones) | Handshakes |
| --- | --- | --- |
| **D/E** · 1 conexión + 50 flujos | **35,4 ms** | **1** |
| **D/E** · 50 conexiones + 1 flujo | 479,5 ms | 50 |

> **Multiplexar gana por 13,5×** cuando la comparación es QUIC contra QUIC.

Y en el experimento de cola (la tabla de arriba), la misma configuración de pool con QUIC da
**49/49 rápidas antes de la lenta**, última rápida a **7,6 ms** — a la par de TCP con 50 sockets
(6,6 ms) y sin abrir 50 sockets.

## El defecto que apareció al medir

El primer intento de este experimento dio **0,55×**: multiplexar parecía *más lento*. Y el
instrumento decía que había **una** conexión.

Las dos cosas eran ciertas y la conclusión era falsa:

- `QuicConnector::connection` soltaba el candado **antes** del *handshake*. Con el pool frío y 50
  tareas a la vez, todas veían el mapa vacío y **cada una abría su propia conexión TLS**. Se pagaban
  50 handshakes creyendo pagar uno.
- `open_connections()` contaba las entradas del mapa. La segunda conexión **sobrescribía** la
  entrada de la primera; la vieja seguía viva con sus flujos, pero ya no aparecía. Un instrumento
  que cuenta lo que se guarda no cuenta lo que ocurre.

El arreglo son dos cosas, y la segunda importa tanto como la primera:

1. El candado se mantiene **durante** el handshake. El primer acceso concurrente a un par se
   serializa; se paga una vez por par y proceso, y la alternativa es N handshakes completos.
2. El conector expone `handshakes()`, un contador de *handshakes completados*. Es lo que el test
   afirma (`assert_eq!(handshakes, 1)`) porque no tiene el punto ciego del mapa.

Regla que queda escrita: **si el test puede pasar con el defecto dentro, el test no mide el
defecto**. `open_connections() == 1` pasaba con 50 conexiones abiertas.

## Lo que esto NO cambia

QUIC sigue **sin ser el transporte por omisión**, y la tabla de arriba lo explica: en la comparación
que aplica al camino de datos —TCP con una conexión por petición contra QUIC— los dos empatan en
loopback (6,6 ms frente a 7,6 ms en la última rápida), y TCP no paga certificados ni 25 cajas de
dependencias.

Lo que sí cambia es que **la condición 1 del ADR 0015 está cumplida y medida**: el pool multiplexa
de verdad, sobre una conexión y con un solo *handshake*. La condición 2 —pérdida real— sigue
abierta, y ahora tiene instrumento propio en `docs/benchmarks/netem.md`.

