# ADR 0018 · El transporte escribe su propia longitud

- **Estado:** aceptado
- **Fecha:** 2026-10-28
- **Fase:** `v2.3.0`
- **Cierra:** la deuda de [ADR 0017](0017-compact-codec.md) «el códec compacto no funciona sobre TCP»
- **Relacionado:** [ADR 0008](0008-transport.md), [ADR 0015](0015-transport-decision.md)

## Contexto

El códec compacto de la `v2.2.0` funciona y ahorra un 56 % de cabecera, pero tenía un límite que
lo hacía inútil justo donde se quería usar: **sólo funcionaba sobre UDP**.

El motivo no estaba en el códec. Estaba en que el framing de TCP y QUIC **no era del transporte**:

```rust
// transport.rs, hasta la v2.2.0
let mut prefix = [0_u8; 8];                       // el prefijo del formato JSON
read_exact_or_closed(&mut self.reader, &mut prefix).await?;
let total = u32::from_be_bytes([prefix[0], prefix[1], prefix[2], prefix[3]]) as usize;
```

Esos 8 bytes son `[u32 total][u32 header_len]`, o sea el prefijo **del códec JSON**. El transporte
conocía el layout de la cabecera que transportaba. Con una trama compacta —`op, version, total_len`,
más el TLV— los cuatro primeros bytes se leían como longitud: para un `Health` daban `0x03010028`,
unos **50 MB**. Menos que el máximo de payload (64 MiB), así que no saltaba ninguna comprobación y
el `recv` se quedaba esperando 50 MB que no iban a llegar.

**El modo de fallo era el peor posible: un cuelgue silencioso en la primera petición.** Lo encontró
un test unitario que tardó 54 minutos en fallar, no una revisión.

## Decisión

El transporte escribe **su** longitud delante de cada trama, y no mira qué lleva dentro:

```text
+-------------------------+--------------------------------------+
| u32 BE: longitud trama  | trama (JSON o compacta, da igual)    |
| 4 B                     | N B                                  |
+-------------------------+--------------------------------------+
```

```rust
// transport.rs, desde la v2.3.0
pub const FRAME_LEN_BYTES: usize = 4;

self.writer.write_all(&longitud.to_be_bytes()).await?;
self.writer.write_all(frame).await?;
```

El mismo cambio en `QuicStream`, que arrastraba el defecto idéntico.

### No se reutiliza `FRAME_HEADER_BYTES`

Existe ya una constante `FRAME_HEADER_BYTES = 4` en este módulo, y se ha dejado como está. Aquélla
mide el **payload** de una trama del motor antiguo; ésta mide la trama **entera**. Dos cosas
distintas con el mismo número son una invitación a confundirlas dentro de seis meses.

## Lo que esto cambia en el cable

Es un **cambio incompatible**. Un nodo de la `v2.2.0` no puede hablar con uno de la `v2.3.0`: el
antiguo leería los 4 bytes de longitud como si fueran el `total_len` del JSON, y el nuevo leería el
`total_len` del JSON como si fuera la longitud del transporte. Ambas lecturas dan números plausibles,
así que no habría un error claro: habría basura o un cuelgue.

Por eso se sube la **versión menor** y se declara aquí. No hay despliegue en producción que migrar
(el proyecto no tiene usuarios), así que no se implementa negociación de versión en el handshake; si
algún día la hay, la condición está escrita en este ADR.

## Lo que cuesta y lo que devuelve

| | Antes | Después |
| --- | --- | --- |
| Bytes por trama (TCP) | 0 extra | **+4** |
| Códec acoplado al transporte | sí | **no** |
| `compact` sobre TCP/QUIC | cuelgue | funciona |
| Códec nuevo (CBOR, Protobuf) | exigiría tocar el transporte | **no** |

Cuatro bytes por trama es el 3 % de una cabecera `forward` en JSON y el 7 % de una compacta. En un
enlace de banda ancha no se notan; en uno restringido, el códec compacto devuelve 69 bytes por
cabecera, así que el saldo sigue siendo muy favorable.

## Los instrumentos también hablan el cable

Tres ecos de prueba (`worker.rs`, `transport.rs`, `network_emulation.rs`) leían con
`Frame::read_from` sobre el socket crudo. Con el cable nuevo eso ya no es lo que viaja, y **no
fallan: se cuelgan** — leen sus 8 bytes esperados, que ahora son la longitud del transporte más los
cuatro primeros de la trama, y esperan un cuerpo con esa cuenta.

Los tres se han pasado a `TcpStreamChannel::from_stream` + `decode_auto`, que es lo que hace el
worker de producción. Es la misma lección que dejó el códec compacto en la `v2.2.0`, y por eso se
repite aquí: **todo instrumento de prueba tiene que leer lo mismo que producción**. Un test que
habla un cable que ya no existe no mide el sistema, mide su propio supuesto.

El test que faltaba —y que ahora existe— es el que habría cazado el defecto original:
`el_codigo_compacto_funciona_sobre_tcp_y_no_se_cuelga`, en `tests/network_emulation.rs`. Levanta un
`Worker` real, le manda `Health` y `Forward` **en compacto por TCP** y envuelve todo en
`tokio::time::timeout`: sin plazo, un cuelgue del framing es indistinguible de un test lento, que es
exactamente cómo se perdió una hora en la `v2.2.0`.

## Lo que este ADR **no** afirma

- **No hay negociación de versión.** Un nodo de la `v2.2.0` y uno de la `v2.3.0` no se entienden y
  no lo dicen: simplemente fallan. Aceptado porque no hay despliegues que migrar.
- **No se ha medido el coste de los 4 bytes.** Es aritmética, no una medición: 4 bytes sobre 123
  son el 3 %. Decir «no se nota» es una predicción, no un resultado.
- **No cambia nada en UDP.** Ese transporte ya era transparente al códec: lleva su propia cabecera
  de fragmentación (mensaje, índice, total) y entrega la trama entera sin interpretarla. Por eso el
  códec compacto funcionaba ahí desde la `v2.2.0`.

## Verificación

| Test | Qué demuestra |
| --- | --- |
| `el_codigo_compacto_funciona_sobre_tcp_y_no_se_cuelga` | `Health` y `Forward` compactos por TCP responden, con plazo |
| `un_listener_y_un_conector_mueven_una_trama` | El cable nuevo transporta una trama JSON igual que antes |
| `el_worker_pide_flujos_al_listener_inyectado` | El listener inyectado sirve por el cable nuevo |
| `el_codigo_compacto_sobrevive_al_mismo_veinte_por_ciento_de_perdida` | UDP sigue funcionando con compacto tras el cambio |
| `dos_flujos_de_la_misma_conexion_no_se_bloquean` | El framing de QUIC también cambió y sigue multiplexando |
