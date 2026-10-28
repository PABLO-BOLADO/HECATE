# Emulación de enlace sin Docker: qué mide y qué no

Medido en esta máquina (Windows 11, loopback) con el crate `mesh-net-emulator` y los tests de
`crates/core/mesh-worker-net/tests/network_emulation.rs`. Las cifras salen por `stderr` con
`--nocapture`.

El [ADR 0009](../../adr/0009-transport-decision.md) pide una medición con pérdida ≥ 0,1 % entre dos
máquinas, y el [ADR 0013](../../adr/0013-quic-emulated-measurement.md) la vuelve a pedir con
`netem`. Docker no está instalado aquí, así que este documento construye el instrumento que se puede
construir sin él, y empieza por decir para qué **no** sirve.

## Lo que este instrumento no puede hacer

Un proxy de usuario está **por encima** de TCP. El descarte de paquetes ocurre **por debajo**.

| | `tc qdisc netem` | este proxy |
| --- | --- | --- |
| Dónde descarta | antes del ACK | después del ACK |
| Qué hace el emisor | retransmite, reduce la ventana | nada, ya le consta que llegó |
| Qué ve la aplicación | un RTT extra | un flujo corto y un cuelgue hasta el plazo |

Por eso **este instrumento no satisface el ADR 0009**, y por eso el crate ofrece dos modos que se
llaman por lo que hacen:

- **`Perdida::Retardo`** — el tramo afectado se retiene un RTT y se entrega intacto. Es lo que la
  pérdida de paquetes **parece** desde encima de TCP: el núcleo retransmite y la aplicación sólo
  nota tiempo. Ningún byte se pierde, el protocolo no se corrompe.
- **`Perdida::Descarte`** — el tramo se tira. Modela corrupción, no pérdida de red. Sirve para
  reproducir el fallo, no para simular un enlace.

El resto de este documento usa `Retardo`, porque es el modo que responde a la pregunta que el plano
de control necesita: *¿sobrevive el protocolo de tramas a una cola con latencia, y cuánto empeora el
p95?*

## Resultados

120 peticiones secuenciales (una cada vez, para que la varianza del planificador no tape el efecto),
plazo de 2 s por petición, protocolo de tramas real contra un eco real.

| Enlace | Respuestas | p50 | p95 | Tramos | Afectados |
| --- | --- | --- | --- | --- | --- |
| Sin emulador | 100 / 100 | **0,11 ms** | **0,28 ms** | — | — |
| 5 % pérdida, 5 ms | **100 / 100** | 30,2 ms | 35,3 ms | 200 | 13 (6,5 %) |
| 30 % pérdida, 10 ms | **120 / 120** | 45,9 ms | 65,7 ms | 240 | 82 (34 %) |

## Qué dicen las tres filas

**El sistema sigue siendo funcional bajo pérdida.** Cero peticiones sin respuesta en los dos
escenarios con pérdida. En modo `Retardo` eso es por construcción —no se pierde un byte— y el test lo
comprueba en lugar de suponerlo: `perdidas == 0` y `respuestas == peticiones`.

**La pérdida aparece en la cola, no como datos perdidos.** Con el 30 % de los tramos retenidos, el
p95 sube un 43 % sobre el p50. Esa diferencia **es** la pérdida vista desde la aplicación. Si se
midiera con descarte de bytes, el p95 no crecería: crecería el número de cuelgues.

**El emulador declara menos retardo del que aplica, y es culpa del sistema operativo.** Con 5 ms
declarados el p50 es de 30 ms, no de 10. La razón es la granularidad del temporizador en Windows:
`tokio::time::sleep` no baja de ~15,6 ms, así que un `sleep(5 ms)` cuesta ~15 ms. Dos sentidos, dos
redondeos.

> **Consecuencia práctica:** en Windows, un retardo declarado por debajo de ~15 ms no es
> reproducible. Para comparar escenarios usa valores ≥ 20 ms, o mide en Linux o WSL. El emulador
> declara lo que pide; la plataforma redondea, y quien lea la tabla tiene que saberlo.

## Lo que este experimento habilita, y lo que sigue faltando

Habilita medir **robustez y cola** sin Docker ni privilegios: que el framing no se corrompe, que la
cancelación y el fan-out funcionan con latencia, y cuánto empeora el p95 cuando el enlace es malo.

No habilita lo único que el ADR 0009 exige para adoptar QUIC: demostrar que la retransmisión **por
flujo** bate a la retransmisión **por conexión**. Eso necesita descarte real, y descarte real
necesita `tc qdisc netem`, que necesita dos máquinas o dos contenedores. Sigue pendiente, y ahora
está pendiente por la razón correcta: falta el instrumento de red, no la máquina.

## Reproducir

```powershell
$env:CARGO_TARGET_DIR='C:\hecate-target'
cargo test -p mesh-worker-net --test network_emulation -- --nocapture --test-threads=1
```

El proxy también existe como binario, para ponerlo delante de un nodo real sin escribir código:

```powershell
cargo run -p mesh-net-emulator --bin netem-proxy -- `
  --destino 127.0.0.1:9000 --escucha 127.0.0.1:9001 --retardo-ms 5 --perdida-ppm 50000
```
