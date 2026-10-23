# Transporte y caché KV

## Qué es medido y qué no

| Dato | Naturaleza | Evidencia |
| --- | --- | --- |
| La política de transporte elige bien según la red | **medido** | 6 tests con pérdida, jitter y RTT sintéticos |
| `is_available` distingue recomendar de poder | **medido** | sólo `Tcp` devuelve `true` |
| Compresión de la caché KV | **medido** | tamaño calculado sobre el búfer empaquetado |
| Error de reconstrucción | **medido** | RMSE y máximo absoluto |
| **p50/p95 de QUIC frente a TCP** | **no medido** | **no hay pila QUIC en el proyecto** |

La última fila es el resultado de la fase, y es incómodo: el criterio pedía una mejora del 20 % en
el p95 con QUIC, y eso no se puede medir sin QUIC.

## Por qué no hay QUIC

Rust no lo trae en la biblioteca estándar. Hace falta `quinn` o `s2n-quic` con su pila de TLS: ~30
cajas transitivas y una superficie criptográfica más, en un proyecto que hoy sólo depende de
`tokio`, `tonic` y `serde`.

Esa es una decisión de arquitectura de dependencias. Tomarla para poder escribir «QUIC medido»
sería cambiar un número del informe por un riesgo real, y el ADR 0008 lo deja escrito con los
pasos que faltan.

## La política, que sí está implementada

| Red | Transporte recomendado | `is_optimal` |
| --- | --- | --- |
| pérdida 0,0 %, jitter 0,1 ms (loopback) | TCP | `true` |
| pérdida 1,0 %, jitter 1,0 ms | QUIC | **`false`** — se sirve TCP |
| pérdida 8,0 %, jitter 15 ms | QUIC + FEC | **`false`** |

`is_optimal` devolviendo `false` es la parte útil: el sistema sabe que no está sirviendo con el
transporte que su propia política prefiere, y lo dice.

## Compresión de la caché KV

Dos vectores de prueba, midiendo el tamaño sobre el búfer empaquetado real:

| Vector | Ratio | Bits/valor | Error relativo | Error absoluto máximo |
| --- | --- | --- | --- | --- |
| Continuo con picos periódicos | **3,556×** | 9,00 | 0,00112 | 0,0054 |
| Disperso (valores pequeños, un pico) | **4,741×** | 6,75 | 0,00206 | — |

Anchos elegidos en el vector disperso: `[5, 5, 8, 5]` bits. El bloque del pico usa 8; los demás,
5. **El criterio de ≥3× se cumple en los dos casos**, y en el disperso con margen.

La diferencia entre 3,556× y 4,741× es el punto del diseño: la compresión depende del **contenido**,
no de una constante.

## Un error que los tests encontraron

La primera versión cuantizaba con una escala y luego **recortaba** los bits al máximo permitido. Un
valor 127 guardado en 4 bits se relee como `1111`, que en complemento a dos es `-1`: los valores
salían con el signo cambiado y el error relativo era de 0,87 en vez de 0,001.

La corrección ata el ancho a una condición de precisión —nunca un paso más grueso que
`pico_global / 127`— y con ella el error está acotado por construcción. La primera versión pasaba
el test de ratio y fallaba el de error; sin el segundo, el fallo habría llegado a producción con
un número bonito de compresión.

## Reproducirlo

```bash
cargo test -p mesh-worker-net transport_quic
.venv/Scripts/python.exe -m pytest tests/python/test_kv_cachegen.py -q
```

## Lo que este benchmark no demuestra

- **Que QUIC mejore el p95.** No hay QUIC.
- **Que la compresión no degrade la generación.** El error de reconstrucción es pequeño; su efecto
  sobre la perplejidad depende del modelo.
- **Que la política de umbrales sea la correcta.** Son valores razonables y escritos, no medidos
  sobre una red real con pérdida.
