# ADR 0017 · Códec de trama compacto para enlaces restringidos

- **Estado:** aceptado, opcional y apagado por omisión
- **Fecha:** 2026-10-29
- **Fase:** 10 del roadmap (`v2.2.0`)
- **Relacionado:** [ADR 0008](0008-transport.md) (transporte), [ADR 0009](0009-transport-decision.md) (selección de transporte)

## Contexto

`HopHeader` es JSON desde la primera versión, y con razón: se lee con `tcpdump`, cuesta ~120 bytes y
frente a los megabytes de activaciones de una petición real no movía la aguja.

Ese argumento **se invierte** en el otro extremo del enlace. LoRaWAN da 255 bytes por trama; el
transporte UDP de la `v2.0.0` gasta 9 de cabecera propia, así que quedan 246 útiles. Con 123 bytes
de cabecera JSON quedan 123 para activaciones, que es una petición de un token y `d_model` 128. Con
el códec compacto quedan 169.

La `v2.0.0` ya había preparado el terreno con `Mtu::LoRa`; lo que faltaba era que la cabecera
cupiera.

## Decisión

Un segundo formato de trama, **opcional**, elegido con `--frame-codec json|compact`:

```text
[0]      op            u8
[1]      version       u8      = 1
[2..4]   total_len     u16 BE    TLV + payload
[4]      hop_count     u8
[5]      flags         u8
[6..10]  checksum      u32 BE    CRC32 de la trama con este campo a cero
[10..12] next_layer    u16 BE
[12..14] rows          u16 BE
[14..16] cols          u16 BE
[16..]   TLV + payload
```

### Y una corrección de la propuesta

El formato propuesto enumeraba `op(1) + version(1) + total_len(2) + hop(1) + flags(1) + +
checksum(4) + reserved(4)`, que suman **14 bytes, no 16**. Aquí se usan los 16 con campos reales:

- `reserved` se elimina. Cuatro bytes reservados en una trama de 220 son el **1,8 %** del
  presupuesto a cambio de nada.
- `next_layer`, `rows` y `cols` suben a la cabecera fija. `forward` los necesita siempre y, en TLV,
  costarían tres bytes de etiqueta y longitud cada uno.

### Cómo se delimita el bloque TLV

El bloque no lleva su propia longitud: la cabecera son 16 bytes fijos y no hay hueco para un
`tlv_len`. **El delimitador es el orden**: el decodificador recorre exactamente un TLV por cada bit
de `flags`, en el orden en que se escribieron, y donde acaba el último campo empieza el payload.

La primera versión leía «hasta que no quedaran bytes», y el primer byte del payload se interpretaba
como etiqueta. Se detectó con un test que enviaba 40 bytes de payload `0x09` y fallaba con «TLV de
u32 con 44 bytes». Los campos repetidos (traza, capas, métricas) van **agrupados en un solo TLV**
con su cuenta dentro, porque con etiquetas repetidas el final del grupo es indistinguible del
payload.

### Qué hace cuando un campo no cabe

**Falla.** Un texto de más de 255 bytes, `rows` por encima de 65 535 o un TLV+payload de más de
65 535 bytes devuelven `WorkerError::Header`.

La alternativa —recortar en silencio— mandaría una trama que el receptor interpretaría como otra
cosa: sin `auth` no hay autenticación, sin `request_id` no hay cancelación. Un error se ve; un campo
perdido, no.

## Medición

| Cabecera | JSON | Compacto | Ahorro |
| --- | --- | --- | --- |
| `forward` con `request_id`, traza y `auth` | 123 B | **54 B** | **−56 %** |
| `health` sin campos opcionales | 23 B | **16 B** | −30 % |
| `health` con 200 B de payload | 223 B | 216 B | −3 % |

Detalle y limitaciones en [`docs/benchmarks/codec-size.md`](../benchmarks/codec-size.md).

## Cómo conviven los dos formatos

- **Se escribe** con el códec configurado. Es un acuerdo entre extremos.
- **Se lee** con `Frame::decode_auto`, que acepta los dos. Distingue por tres condiciones
  simultáneas: código de operación válido, `COMPACT_VERSION` en el byte 1 y **CRC correcto**. Un
  JSON no puede pasar la primera; la probabilidad de aceptar uno por error es la de que un CRC32
  coincida por azar.
- **El worker responde en el códec de la petición.** Quien escribe compacto está en un enlace
  restringido y contestarle en JSON le costaría los bytes que acaba de ahorrar.

Que se acepte cualquiera al leer es lo que permite un despliegue por fases: un extremo puede
adelantarse al otro sin que el mensaje se pierda por el camino.

### El flag tiene que llegar al cable, y eso costó una corrección

En la primera pasada, `--frame-codec` sólo llegaba al cliente del subcomando `bench`. El **pool de
reenvío** (`PeerPool`), que es por donde sale todo reenvío del enjambre, seguía llamando a
`Frame::encode()` y hablando JSON. Es decir: el códec estaba implementado, documentado y medido, y
el tráfico real no lo usaba. Eso no lo detecta ningún test unitario del formato, porque el formato
estaba bien.

El cableado correcto son tres piezas:

1. `PeerPool::with_codec` / `codec()` — el pool recuerda con qué escribe.
2. `WorkerConfig::codec` — el nodo lo transporta hasta el pool que construye en `bind`.
3. `--frame-codec` en la CLI, aplicado a `WorkerConfig`.

Y una comprobación que lo demuestre de punta a punta:
`el_pool_compacto_habla_con_un_worker_que_solo_escucha` levanta un `Worker` real, le manda un
`health` por el pool en compacto y exige que la respuesta traiga el `node_id` del nodo. Si la
cabecera compacta se decodificara mal, ese campo sería `None` y el test lo diría en vez de dar por
bueno un `Op::Health` a medias.

### El instrumento también puede tener el punto ciego

El servidor de eco de `tests/network_emulation.rs` decodificaba con `Frame::decode`, que sólo
entiende JSON. Con una trama compacta su `else { return; }` **mataba la tarea sin contestar**, así
que el cliente esperaba el plazo entero. El resultado no fue un error de formato: fue un test que
tardó **54 minutos** y luego falló por el umbral de entregas, señalando al sitio equivocado.

Ahora el eco hace lo que el worker de producción: `detect_codec` para leer y contestar en el mismo
códec. Y el test corta a los **cinco fallos seguidos**, porque con un 20 % de descarte acertar cinco
seguidas es lo normal: cinco fallos seguidos es cableado, no pérdida. Un test que tarda una hora en
decir «no te entiendo» no está midiendo nada.

## El límite grande: `compact` **no funciona sobre TCP**

Éste es el hallazgo caro de esta fase, y hay que decirlo antes que las bondades del formato.

El framing del transporte TCP **no es suyo**: `TcpStreamChannel::recv_frame` lee 8 bytes y toma los
cuatro primeros como longitud de la trama. Esos 8 bytes son el prefijo del **formato JSON**
(`[u32 total][u32 header_len]`), o sea que el transporte conoce el layout de la cabecera que
transporta. Con una trama compacta, los cuatro primeros bytes son `op, version, total_len_hi,
total_len_lo`: para un `Health` compacto eso da `0x03010028` ≈ **50 MB**, que es menos que el máximo
de payload (64 MiB), así que **no hay error**: el `recv` se queda esperando 50 MB que no van a
llegar. Cuelgue silencioso en la primera petición.

Lo encontró un test unitario que se colgaba, no una revisión. Consecuencias, todas aplicadas:

1. **`--frame-codec compact` exige `--transport udp`.** El arranque lo rechaza con un mensaje que
   explica el motivo. UDP lleva su propia cabecera de fragmentación (mensaje, índice, total) y
   entrega la trama entera sin interpretarla, así que el códec le da igual.
2. **El test del pool va sobre UDP**, que es donde el códec sirve.
3. El defecto queda escrito aquí como deuda con su condición de cierre: darle al transporte **su
   propio** prefijo de longitud (4 bytes escritos por el transporte, no por la trama), lo que hace
   el framing independiente del formato. Es un cambio de cable y por eso no se hizo de paso dentro
   de una release que ya tenía tres tickets.

La lección es la de siempre en este repositorio: **el formato estaba bien**. Lo que estaba mal era
el transporte que decía poder con él. Un test de ida y vuelta sobre un `Vec<u8>` no habría detectado
nunca esto; hizo falta un socket real, y un test que se colgó durante 54 minutos.

## Lo que este ADR **no** afirma

- **No hay medición en hardware LoRa.** El argumento del tamaño es aritmética sobre el MTU
  declarado. El ahorro de energía —la métrica que de verdad importa en LoRa— no se ha medido.
- **No es más rápido.** El códec compacto paga un CRC32 bit a bit por trama; en un enlace de
  kilobits por segundo eso no es el cuello de botella, y en uno de gigabits este códec no se usa.
- **No sustituye al JSON.** El valor por omisión sigue siendo `json`, igual que el transporte por
  omisión sigue siendo TCP: lo nuevo se enciende a sabiendas.
- **`d_model` no viaja.** Es el único campo de `HopHeader` que el formato compacto no transporta.
  Se declara aquí y se comprueba en un test que compara la cabecera decodificada con la original
  poniendo ese campo a `None`, en lugar de fingir que la ida y vuelta es total.

## Verificación

| Test | Qué demuestra |
| --- | --- |
| `el_crc32_coincide_con_los_vectores_conocidos` | El CRC es el IEEE estándar (`123456789` → `0xCBF43926`) |
| `la_cabecera_compacta_son_dieciseis_bytes_y_no_mas` | El presupuesto de LoRa no cambia sin que alguien lo vea |
| `una_trama_compacta_vuelve_igual_a_su_cabecera` | Ida y vuelta con todos los campos, salvo `d_model` |
| `un_campo_que_no_cabe_falla_en_vez_de_recortarse` | Los límites devuelven error, no recortes |
| `un_byte_corrupto_se_detecta_por_el_crc` | Un bit cambiado no pasa |
| `una_version_desconocida_se_rechaza` | Un formato posterior no se interpreta como éste |
| `el_auto_detecta_el_codigo_y_no_confunde_json_con_compacto` | Los dos formatos conviven sin ambigüedad |
| `el_compacto_ahorra_mas_de_la_mitad_en_una_cabecera_de_forward` | La cifra que justifica el formato |
| `una_trama_compacta_cabe_en_una_de_lora` | `health` con 200 B de payload cabe en 246 |
