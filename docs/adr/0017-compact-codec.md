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
