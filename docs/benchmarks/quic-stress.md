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

Las cifras salen por `stderr` con el prefijo `A)`, `B)` y `C)`.
