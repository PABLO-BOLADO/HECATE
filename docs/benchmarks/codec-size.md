# Tamaño de trama: JSON frente al códec compacto

> **Estado:** medido con el código del repositorio, no estimado. Las cifras salen de los tests de
> `crates/core/mesh-worker-net/src/frame.rs`, que imprimen el resultado en cada ejecución para que
> cualquiera pueda comprobarlo sin creerse este documento.

---

## 1. Por qué hay dos códecs

La cabecera de trama es JSON porque es legible con `tcpdump` y, frente a los megabytes de
activaciones de una petición real, sus ~120 bytes no movían la aguja. Eso deja de ser cierto en el
otro extremo del espectro: **LoRaWAN da 255 bytes por trama**, y el transporte UDP ya gasta 9 de
cabecera propia, así que quedan 246 útiles. Con 123 bytes de cabecera JSON, quedan 123 para
activaciones; con 54, quedan 169.

El códec compacto no sustituye al JSON: convive con él y se elige con `--frame-codec compact`.

## 2. La medición

Escenario: una cabecera `forward` con `request_id`, `next_layer`, `rows=16`, `cols=1024`, un
elemento de traza y el token de enjambre. Payload vacío, para medir **solo la cabecera**, que es lo
que se paga por trama.

| Formato | Cabecera | Notas |
| --- | --- | --- |
| JSON | **123 B** | Incluye los 8 B del prefijo de dos longitudes |
| Compacto | **54 B** | 16 B fijos + 38 B de TLV |
| — | **−56 %** | Lo que se ahorra por trama |

Casos límite medidos con el mismo código:

| Cabecera | JSON | Compacto |
| --- | --- | --- |
| `health` sin campos opcionales | 15 B + 8 B de prefijo = **23 B** | **16 B** |
| `health` con 200 B de payload | 223 B | **216 B** |
| `forward` completo (arriba) | 123 B | 54 B |
| **`forward` con 100 B de payload** (trama entera) | **185 B** | **129 B** (−30 %, cabe en LoRa) |

Con payload grande la ventaja se diluye, y eso es correcto: el ahorro está en la cabecera, y la
cabecera es lo que domina en las tramas de control (`health`, `describe`, `error`), que son la
mayoría del tráfico de un enjambre ocioso.

La última fila es la que decide un despliegue real: no «cuánto mide la cabecera» sino «cabe la
petición». Un `forward` con 100 bytes de activaciones mide **129 B** en compacto, así que entra
holgado en los 246 útiles de LoRa; en JSON mide 185 B y también entra, pero con 56 B menos de
margen para el siguiente campo que alguien añada.

## 3. Qué cuesta el formato compacto

Nada es gratis, y lo que se paga es **expresividad**:

| Limitación | Por qué | Qué pasa al cruzarla |
| --- | --- | --- |
| `d_model` no viaja | No quedaba espacio en los 16 B fijos y no se usa para enrutar | Se pierde. Documentado, no silencioso |
| Textos ≤ 255 B | La longitud del TLV es un `u8` | `encode_compact` **falla**, no recorta |
| `rows`, `cols`, `next_layer` ≤ 65 535 | Van como `u16` en la cabecera fija | `encode_compact` **falla** |
| TLV + payload ≤ 65 535 B | `total_len` es `u16` | `encode_compact` **falla** |
| Orden de campos fijo | El bloque TLV no lleva su propia longitud: **el orden es el delimitador** | Cambiarlo exige subir `COMPACT_VERSION` |

Que falle en vez de recortar es deliberado: un `auth` truncado no autentica y un `request_id`
truncado no cancela nada. Una trama que pierde un campo en silencio se interpreta como otra cosa.

## 4. Cómo se distingue un formato del otro

`Frame::decode_auto` trata unos bytes como compactos sólo si se cumplen **tres** condiciones: el
primer byte es un código de operación válido, el segundo es `COMPACT_VERSION` y el **CRC32
cuadra**. Un JSON empieza por `total_len` como `u32` big-endian, así que su primer byte es `0x00`
para cualquier trama de menos de 16 MiB y no puede pasar la primera condición.

La probabilidad de confundir un JSON con una trama compacta no es «baja»: es la de que un CRC32
coincida por azar, 2⁻³².

## 5. Cuándo usar cada uno

| Enlace | Códec | Motivo |
| --- | --- | --- |
| TCP, QUIC, loopback | `json` | Los 69 B ahorrados no se notan, el JSON se lee con `tcpdump`, y **`compact` no funciona sobre TCP** (ver abajo) |
| UDP con MTU de red (1200) | `json` o `compact` | El payload es lo que domina; el ahorro es pequeño pero el formato no estorba |
| **UDP con MTU de LoRa (255)** | **`compact`** | 123 B de cabecera sobre 246 útiles es la diferencia entre mandar activaciones o no |
| BLE (futuro) | `compact` | Mismo argumento, MTU aún menor |

El valor por omisión es `json`, igual que el transporte por omisión es TCP: lo nuevo se enciende a
sabiendas. `--frame-codec compact` afecta a **las dos salidas**: el cliente de `bench` y el pool de
reenvío del nodo (`PeerPool`), que es el que habla con el siguiente salto del pipeline.

### `compact` exige `--transport udp`, y no es una limitación cosmética

El framing de TCP lee los 8 bytes del prefijo **del formato JSON** y usa los cuatro primeros como
longitud de la trama. Con una trama compacta esos bytes son `op, version, total_len_hi,
total_len_lo`, que para un `Health` dan ≈ **50 MB**: por debajo del máximo de payload, así que no hay
error y el receptor se queda esperando datos que no llegan. **Cuelgue, no fallo.**

Por eso el arranque rechaza `--frame-codec compact` con cualquier transporte que no sea `udp`, con un
mensaje que lo explica. La condición para levantar la restricción está en el ADR 0017: darle al
transporte su propio prefijo de longitud, que es un cambio de cable.

## 6. Que el formato sobreviva al cable, no sólo que ahorre

El ahorro no sirve de nada si la trama no llega. Está medido con el emulador de red del propio
repositorio: **100 peticiones de 1 KiB con un 20 % de descarte real de datagramas, en compacto**
(`el_codificador_compacto_sobrevive_al_mismo_veinte_por_ciento_de_perdida`, en
`tests/network_emulation.rs`). Medido: **96/100 en 41 s**, la misma cifra que el mismo escenario en
JSON. La prueba exige tres cosas a la vez: que se resuelvan al menos 90, que el compacto envíe menos
bytes que el JSON para la misma carga, y que el receptor reconozca la trama con `decode_auto` sin que
nadie le diga qué formato llega.

### Y una cifra que no es la que uno espera

La misma prueba imprime los bytes enviados: **104 000 B en compacto frente a 104 700 B en JSON**
sobre 100 peticiones, es decir **7 B por trama**. No es un error: una trama `health` con 1 KiB de
payload **no tiene cabecera que ahorrar**, porque `health` casi no lleva campos opcionales (15 B de
JSON frente a 16 B fijos del compacto) y el payload es el 98 % de la trama.

El ahorro del 56 % está donde está el tráfico de control, no donde está el tráfico de datos. Quien
lea esta tabla tiene que ver las dos cosas: el formato ahorra mucho en cabeceras ricas (`forward` con
traza, `auth` y `request_id`) y casi nada en una trama de datos desnuda. Prometer «−56 % por trama»
sin decir esto sería vender el mejor caso como si fuera el típico.

## 7. Lo que **no** se midió

- **No hay medición con hardware LoRa real.** El argumento del tamaño es aritmética sobre el MTU
  declarado, no una prueba en un radioenlace.
- **No se midió el coste de CPU del CRC32** (implementado bit a bit, sin tabla). En un enlace de
  kilobits por segundo el ciclo de CPU no es el cuello de botella; en uno de gigabits, este códec no
  se usa.
- **No se midió el ahorro de energía**, que en LoRa es la métrica que de verdad importa. Un enlace
  más corto gasta menos, pero cuánto menos exige un banco de pruebas que este repositorio no tiene.
