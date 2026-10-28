# ADR 0013 · QUIC: qué se midió con la emulación y por qué sigue sin entrar

- **Estado:** aceptado, **parcialmente sustituido por el [ADR 0014](0014-multi-stream-transport.md)**
  (la condición 1 ya está cumplida; la 2 sigue vigente)
- **Fecha:** 2026-10-28
- **Fase:** 9 del roadmap (`v1.6.0`)
- **Sustituye parcialmente:** [ADR 0009](0009-transport-decision.md) — cambia **el obstáculo**, no la conclusión

> **Nota de lectura (al cerrar `v1.7.0`).** Este ADR concluyó que QUIC no entraba porque el trait era
> de un solo flujo. El ADR 0014 rediseñó el trait e implementó el motor, así que esa conclusión ya no
> aplica. Lo que **sigue vigente** de aquí: la emulación de usuario no es `netem`, el umbral del 0,1 %
> necesita miles de tramas para observarse, y la medición con Docker continúa pendiente.

## Lo que este ADR sí cambia y lo que no

| Aspecto | ADR 0009 | ADR 0013 |
| --- | --- | --- |
| Veredicto sobre QUIC en esta versión | no entra | **no entra** |
| Motivo | no hay forma de medir el beneficio | **la abstracción no puede expresar el beneficio** |
| Medición del mecanismo | no existía | **existe y está medida** |
| Exigencia de medición en red real | sí | **sí, sin cambios** |

No se declara cumplida la condición del ADR 0009. Se añade un requisito previo que se descubrió al
intentar cumplirla, y que es más urgente que la propia medición.

## Contexto

La condición de reapertura del ADR 0009 era:

> Se implementará QUIC cuando exista **una medición de red real entre dos nodos** con pérdida
> ≥ 0,1 % o jitter ≥ 5 ms que muestre que el p95 del pipeline mejora al cambiar de transporte.

En la máquina donde se escribió esto no hay dos nodos ni Docker (`docker --version` no existe), así
que el instrumento correcto del repositorio —[`docker/apply-netem.sh`](../../docker/apply-netem.sh),
con `tc qdisc netem delay 5ms loss 0.1%` sobre TCP real— no se pudo ejecutar.

Se construyó un sustituto: un relé en espacio de usuario
([`crates/core/mesh-worker-net/tests/network_emulation.rs`](../../crates/core/mesh-worker-net/tests/network_emulation.rs))
que aplica retardo y pérdida sobre sockets reales, moviendo las tramas reales del protocolo.

## Hallazgo 1 · La emulación de usuario **no** es una medición de red

El relé descarta el trozo de bytes después de que los dos núcleos lo hayan confirmado. Nadie
retransmite: la petición se queda esperando hasta el plazo. `netem` descarta **por debajo** de TCP,
el emisor no recibe el ACK, retransmite, reduce la ventana de congestión y la aplicación sólo nota
un RTT extra.

Son dos experimentos distintos, y el primero hace que TCP parezca frágil por construcción: basta con
romperlo desde arriba. El test `una_perdida_de_aplicacion_no_se_reintenta` lo demuestra y lo deja
escrito.

**Consecuencia:** la emulación de usuario sirve para estudiar el *mecanismo* de una abstracción. No
sustituye a una medición de red y no puede satisfacer el ADR 0009.

## Hallazgo 2 · El umbral del ADR es invisible a la escala de este proyecto

Medido sobre el mismo generador que usa el relé:

| Pérdida | Tramas | Pérdidas observadas |
| --- | --- | --- |
| 0,1 % (umbral del ADR) | 1 000 000 | **970** |

Para ver **una** pérdida con 95 % de confianza al 0,1 % hacen falta ≈ 2 995 tramas. Una ronda de
lectura replicada usa 2–3 peticiones, así que la probabilidad de toparse con una pérdida es
≈ 0,3 %. **Un banco de pruebas de laboratorio de cinco peticiones no puede distinguir TCP de QUIC ni
aunque la pérdida fuese real.** El umbral del ADR, aplicado a un test de integración, no mide nada.

**Consecuencia:** cumplir el ADR 0009 exige o una red real con pérdida sostenida, o millones de
tramas — no un test.

## Hallazgo 3 · El obstáculo real: `TransportEngine` es un flujo único

Esto es lo que se descubrió al ir a implementar el motor, y es más grave que la falta de medición.

`TransportEngine` declara:

```rust
async fn send(&self, payload: &[u8]) -> Result<(), TransportError>;
async fn recv(&self) -> Result<Vec<u8>, TransportError>;
```

Un `&self` con exclusión mutua interna: **un flujo ordenado por motor**. Es la forma de TCP. La
ventaja entera de QUIC es tener **varios flujos independientes dentro de una conexión**, de modo que
la pérdida de un paquete de un flujo no detenga a los demás. Este trait no puede expresar esa
propiedad: no hay dónde devolver un asa de flujo.

Medido con el relé, misma pérdida (40 %), mismo protocolo, mismas 5 peticiones:

| Configuración | Entregadas | Tiempo |
| --- | --- | --- |
| **1 flujo ordenado** (lo que da el trait) | **0/5** | 152,9 ms |
| **5 flujos independientes** (lo que da QUIC) | **2/5** | 155,1 ms |

Con un solo flujo, la pérdida de la **primera** respuesta deja a las otras cuatro detenidas detrás
del hueco: se entrega **cero**. Con flujos independientes, la misma pérdida cuesta dos de cinco y
las demás llegan.

**Consecuencia:** un `QuicEngine` implementado detrás del trait actual heredaría exactamente el
bloqueo de la columna izquierda y añadiría el *handshake* de TLS 1.3 (1–2 RTT extra por conexión) y
~30 cajas transitivas más. Sería **estrictamente peor que `TcpEngine`**, y parecería progreso.

## Decisión

1. **No se implementa la pila QUIC en `v1.6.0`.** El motivo cambia: ya no es sólo que no se pueda
   medir el beneficio, es que **la abstracción actual no puede entregarlo**.
2. **El requisito previo es un `TransportEngine` orientado a flujos**, no una medición. Algo como
   `async fn open_stream(&self) -> Box<dyn TransportStream>` con `send`/`recv` por flujo. Eso es un
   rediseño del trait **y** del worker, que hoy hace una petición y una respuesta por conexión.
3. **La condición de medición del ADR 0009 se mantiene íntegra.** Se cumplirá con
   `docker/apply-netem.sh` en dos contenedores —TCP real, pérdida real— y no con un relé de usuario.
4. **`--transport quic` seguirá fallando**, pero nombrando este ADR. Nunca se implementará un motor
   que no pueda entregar lo que su nombre promete.

## Consecuencias

- **Mejora:** el proyecto no crece en 30 dependencias para ganar cero. El siguiente paso queda
  identificado y es concreto: rediseñar el trait. El hallazgo del bloqueo de cabeza de cola sirve
  igual para RDMA y para cualquier transporte multiplexado futuro.
- **Empeora:** en una red con pérdida real, HECATE seguirá en TCP. La política de `transport_quic`
  lo detectará y pedirá QUIC; no podrá darlo.
- **Queda medido, no supuesto:** las cifras de este ADR salen de ejecutar el test, no de una
  estimación del ecosistema. Es la deuda que el ADR 0009 señalaba en sí mismo.

## Condición de reapertura (actualizada)

> Se implementará QUIC cuando se cumplan **las dos** cosas:
>
> 1. `TransportEngine` expone flujos independientes, y el worker sabe usarlos.
> 2. Existe una medición con `netem` sobre dos contenedores con pérdida ≥ 0,1 % que muestre que el
>    p95 mejora al cambiar de transporte.
>
> Con sólo la segunda, el motor no podría aprovechar la mejora. Con sólo la primera, no habría
> evidencia de que la mejora exista.
