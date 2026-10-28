# UDP con pérdida real: la serie de mediciones completa

> **Estado:** medición real, hecha con el propio transporte del repositorio
> (`mesh_worker_net::udp`) a través de `mesh_net_emulator::NetemUdpProxy`, que descarta
> **datagramas enteros**. Este documento recoge las cuatro configuraciones medidas con el mismo
> escenario, incluidas las que **empeoraron**, porque publicar solo la que salió bien no se puede
> auditar.

---

## 1. La serie

**Escenario común:** peticiones de 1 KiB (trama codificada de **1047 bytes**, un solo trozo con
MTU de 1200), pérdida real del **20 %** de datagramas en los dos sentidos
(`Perdida::Descarte`), el `UdpListener` real del crate como servidor y el mismo emulador.

| # | Configuración | Peticiones | Resueltas | p50 | p95 | Reloj |
| --- | --- | --- | --- | --- | --- | --- |
| A | `v2.0.0`: plazo fijo 200 ms, 5 reenvíos | 40 | **37 (92,5 %)** | — | — | — |
| B | Retroceso exponencial, sin más | 40 | **17–25 (42–62 %)** | — | — | 78 s |
| C | Retroceso + cola de pendientes | 20 | **5 (25 %)** | — | — | 81 s |
| D | Retroceso + confirmar repeticiones | 40 | **39 (97,5 %)** | — | — | 24 s |
| E | **Retroceso + confirmar repeticiones** | 100 | **97 (97 %)** | **109,7 ms** | **713,1 ms** | 34,9 s |

La configuración **E** es la que se publica y la que mide el test
`cien_peticiones_de_un_kilobyte_con_un_veinte_por_ciento_de_perdida`, con `UdpConnector::red()`
—la de producción— y umbral `≥ 95`.
La **D** es la misma configuración con la mitad de peticiones; su umbral se queda en 85 porque ese
test corre también bajo la carga del pre-push y una décima de las peticiones puede caer sin que el
diseño haya empeorado.

---

## 2. Lo que se intentó y empeoró

### 2.1 El retroceso exponencial, solo, hundió la cifra

`esperar_ack` reintentaba con el mismo plazo en todas las rondas. La `v2.0.0` usaba
200 ms × 6 intentos = 1,2 s de paciencia. La `v2.1.0` introdujo el plazo que dobla:

| Ronda | Plazo | Acumulado |
| --- | --- | --- |
| 1 | 100 ms | 100 ms |
| 2 | 200 ms | 300 ms |
| 3 | 400 ms | 700 ms |
| 4 | 800 ms | 1 500 ms |
| 5 | 1 600 ms | 3 100 ms |
| 6 | 2 000 ms (techo) | 5 100 ms |

`INITIAL_TIMEOUT = 100 ms`, `TIMEOUT_MULTIPLIER = 2`, `MAX_TIMEOUT = 2 s`. La función que lo
calcula, `plazo_de_intento`, es pura y tiene seis pruebas unitarias.

Y con eso solo, la cifra **se hundió**: de 37/40 a 17–25/40. Más paciencia daba menos entregas.

### 2.2 Por qué: la sordera escala con la paciencia

Una sonda con el mismo escenario clasificó los 20 desenlaces de cada tanda:

```
resumen: 11 ok, 9 fallos de ENVÍO, 0 fallos de RECIBO
  cada fallo: "sin ACK del mensaje N tras 5 reenvíos", en 5,13–5,16 s
```

**Ningún** fallo fue de recepción. Todos eran la confirmación de la propia petición. El motivo está
en el otro extremo: cuando el servidor responde, su `send_frame` entra en `esperar_ack` y mientras
espera **descartaba todo lo que no fuera ese `ACK`**. Si el `ACK` de la respuesta se perdía —cosas
del 20 %—, el servidor se quedaba sordo durante toda su ventana de reintentos. En esa ventana el
cliente, que no había visto confirmada su petición, la repetía: el servidor no la leía, no la
confirmaba, y el cliente agotaba sus propios reintentos.

**La sordera del receptor dura exactamente lo que dura su paciencia.** Alargarla de 1,2 s a 5,1 s
multiplicó por cuatro el tiempo que cada extremo pasa sin atender al otro. El retroceso exponencial,
solo, era una regresión disfrazada de mejora.

### 2.3 La primera corrección fue peor todavía

Se probó a confirmar y **guardar** en una cola lo que llegaba durante la espera. La cifra cayó a
**5/20** y se revirtió sin publicar. El error conceptual: lo que llega durante `esperar_ack` es la
repetición de un mensaje **ya entregado** —el par sólo repite lo que no ha visto confirmado—, así
que guardarlo lo entregaría dos veces a la aplicación. Se estaba resolviendo el problema equivocado.

---

## 3. La corrección que sí funciona

En parada y espera, lo que llega mientras se espera un `ACK` es, por definición, una repetición de
un mensaje ya entregado. Basta con **confirmarlo y descartarlo**: se rompe el bucle de reintentos
del par sin duplicar nada en la aplicación.

```rust
// Datos que llegan mientras se espera el ACK: es la repetición de un mensaje ya entregado.
// Confirmarlo y descartarlo rompe el bucle de reintentos del par sin duplicar nada.
enviar_ack(&self.socket, self.destino, recibido.mensaje).await?;
```

Tres líneas. La diferencia entre 17/40 y 39/40.

Además, el presupuesto de `esperar_ack` está acotado por `RECV_TIMEOUT` aunque `reintentos` y
`timeout` permitan más: aguantar más que el par no sirve —el par ya dio la trama por perdida— y
deja datagramas viejos circulando que el intercambio siguiente podría recibir como suyos.

---

## 4. Lo que el transporte garantiza, y lo que no

Medido, con 20 % de descarte:

- **97 de 100** intercambios completos de 1 KiB.
- **p50 109,7 ms · p95 713,1 ms**: lo que se resuelve, se resuelve dentro del techo del plazo.
- **Ninguna petición se cuelga.** Todo desenlace ocurre dentro de un plazo.

Lo que sigue sin hacer, y es el límite declarado del módulo:

- **No hay entrega garantizada.** `udp.rs` promete **vivencia**, no entrega. 3 de 100 fallan y la
  aplicación tiene que reintentar el intercambio completo.
- **No hay ventana deslizante.** Un mensaje en vuelo por sentido: un `ACK` perdido bloquea al
  emisor y el par que comparte el flujo espera detrás. Para activaciones de un pipeline alcanza;
  para transferir pesos, no.
- **No hay reensamblado selectivo.** Se reenvía el mensaje entero; pedir sólo los trozos que faltan
  con un mapa de bits en el `ACK` está en la lista de límites del módulo.

Recomendación operativa: **UDP es la puerta a LoRa/BLE, no el transporte por omisión**. Para red,
`quic`.

---

## 5. Lección

Un cambio que suena a mejora —«más paciencia ante la pérdida»— puede ser una regresión, y solo se
sabe midiendo. Las cinco mediciones de arriba usan el mismo escenario y la misma semilla; la que se
publica es la única que supera el umbral del ticket, y las otras están aquí para que se pueda
comprobar que no salió a la primera.
