# Transporte UDP: qué se midió y qué no puede hacer

Medido en esta máquina (Windows 11, loopback) con `crates/core/mesh-worker-net/src/udp.rs` y los
tests de `crates/core/mesh-worker-net/tests/network_emulation.rs`.

## Primero, la corrección al enunciado

La justificación habitual de un transporte sobre UDP es que TCP «asume un enlace fiable». Es cierto
para TCP y **falso para QUIC**, que ya corre sobre UDP y ya resuelve la pérdida con retransmisión
por flujo. HECATE ya tiene QUIC (`v1.7.0`), así que «UDP con fiabilidad propia» no añade fiabilidad
que faltara.

Lo que añade es **tamaño**: nueve bytes de cabecera y cero dependencias de TLS. En LoRa el MTU es de
255 bytes y el ciclo de trabajo está regulado al 1 %; un *handshake* de TLS 1.3 cuesta más que el
dato que se quiere mandar. Ese es el hueco que este transporte cubre, y es el único.

## El protocolo

Cabecera fija de 9 bytes: `id de mensaje` (u32 BE), `índice de trozo` (u16 BE), `total de trozos`
(u16 BE) y `banderas` (u8, bit 0 = ACK). Todo mensaje se fragmenta según el MTU y el receptor lo
reensambla antes de entregarlo.

Fiabilidad: **parada y espera**. Se envía el mensaje completo, el receptor confirma, y si el ACK no
llega en el plazo se reenvía el mensaje entero. El receptor deduplica por identificador.

## Lo que medido

| Escenario | Resultado |
| --- | --- |
| Sin pérdida, 40 peticiones | **40 / 40**, sin reenvíos |
| **22,1 % de datagramas perdidos**, 40 peticiones | **37 / 40**, ningún cuelgue |
| MTU de LoRa (255 B), trama de 4 000 B | Reensamblada correcta en ≥ 5 trozos |

Los contadores del proxy confirman la pérdida real (`stats().descartados > 0` y
`fraccion_afectada() ≈ 22 %`), así que el experimento ocurrió.

## Por qué 37 de 40 y no 40 de 40

Y por qué el test **no** afirma 40 de 40: sería publicar una cifra que el diseño no sostiene.

El ACK garantiza que llegó **el mensaje del emisor**. No garantiza nada sobre la respuesta. Cuando el
emisor es el servidor y su respuesta se pierde entera —cinco reenvíos consecutivos perdidos—, el
cliente se queda esperando una trama que ya no tiene quien la reenvíe hacia él. Con un receptor sin
plazo eso es un cuelgue eterno; con plazo, es un error que la aplicación reintenta.

Eso es lo que hace el transporte: **garantiza liveness, no entrega**. Ninguna petición se queda
colgada, y las tres que fallan fallan dentro de su plazo. La entrega completa bajo pérdida alta es
responsabilidad de una capa superior que reintente el intercambio, y HECATE ya tiene esa capa
(`PeerPool::send` reintenta una vez).

## Límites, escritos aquí y no en un comentario

- **Sin ventana deslizante.** Un mensaje en vuelo por flujo: el rendimiento es `tamaño / RTT`, no
  `ventana / RTT`. Sirve para activaciones de un pipeline; no para transferir pesos.
- **Sin control de congestión.** Reenviar el mensaje entero ante cualquier pérdida es generoso con el
  enlace justo cuando está peor.
- **Sin reensamblado selectivo.** Un mapa de bits en el ACK permitiría pedir sólo los trozos que
  faltan; aquí se reenvía todo.
- **Sin cifrado ni autenticación.** Cualquiera que alcance el puerto puede inyectar datagramas con
  cualquier identificador y no hay firma que lo distinga. Es para un segmento de laboratorio o por
  encima de una capa que ya cifre (WireGuard, túnel del despliegue). Por eso **no es el transporte
  por omisión** y el arranque lo avisa con un `warn`.

## Dos defectos reales que aparecieron al construirlo

Los dos eran del protocolo, no del test, y ninguno se habría visto sin medir.

**1. Ventanas de identificadores solapadas.** Cada flujo empezaba a contar en 1. El listener separa
flujos por dirección de origen, y detrás de un NAT —o de un proxy, que es lo que ve un test— todos
los flujos de un cliente llegan con el mismo par. El mensaje 1 del segundo flujo se tomaba por una
repetición del primero del primer flujo, se reconfirmaba y se descartaba. La petición no llegaba
nunca. Se corrigió reservando una ventana de 65 536 identificadores por flujo.

**2. El lado servidor leía del socket compartido.** Todos los flujos de un listener comparten un
socket, y ese socket no está conectado: `recv()` sobre él falla con `WSAENOTCONN` en Windows. Y
aunque estuviera conectado, que varios flujos leyeran del mismo socket haría que se robaran
datagramas. Ahora **solo el listener lee** y reparte por un canal por par; el reensamblado vive en
`recv_frame`, igual en los dos lados.

## Reproducir

```powershell
$env:CARGO_TARGET_DIR='C:\hecate-target'
cargo test -p mesh-worker-net --test network_emulation -- --nocapture --test-threads=1
```

Con el binario, delante de un nodo real:

```powershell
cargo run -p mesh-net-emulator --bin netem-proxy -- `
  --destino 127.0.0.1:9000 --retardo-ms 5 --perdida-ppm 200000 --modo descarte
```
