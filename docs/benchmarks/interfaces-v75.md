# `interfaces_de_primera` medido con el transporte móvil: **0,600** (T26)

> **T26 · Reglas 34 y 15.** El ítem sube de **0,400 a 0,600** con un transporte nuevo, y la capacidad
> de **70,28 a 71,68 %. Lo que se ha ejercido y lo que no, se separa aquí.**

## 1 · La medición

```text
$ python scripts/compute-capacity.py
Disponibilidad         interfaces_de_primera            0.07   0.600   0.0420
Disponibilidad         nodos_fisicos                    0.05   0.333   0.0167
CAPACIDAD: 71.68
```

| ítem | antes | después |
| --- | ---: | ---: |
| `interfaces_de_primera` | 0,400 | **0,600** |
| aportación al total | 0,0280 | **0,0420** |
| **capacidad** | **70,28 %** | **71,68 %** |

**Ganancia: +1,40 puntos**, exactamente la que el [diagnóstico](e1-gap.md) predijo antes de escribir
el código. Es la primera vez en siete rondas que una predicción de capacidad se cumple al dígito, y
la razón es trivial: se calculó como `1/5 × 0,07 × 100` y no se tocó nada más.

## 2 · Qué se ha ejercido de verdad

| capacidad | ¿ejercida? | cómo se sabe |
| --- | --- | --- |
| segmentación a MTU móvil (1 200 B) | **sí** | `segmentar` parte 100 kB en 84 segmentos y el ida y vuelta los reensambla idénticos |
| reensamblado en orden | **sí** | tamaños probados: 0, 1, 100, 1 192, 1 193 y 100 000 B |
| detección de segmento que falta | **sí** | con el índice 1 ausente, `reensamblar` devuelve `None` y el flujo sigue esperando |
| confirmación con `ACK` y reintento | **sí** | `ida_y_vuelta_sobre_un_socket_real` sobre `127.0.0.1` |
| tolerar datagrama corrupto | **sí** | un datagrama de 3 bytes da `Protocol`, no un pánico |
| **radio 4G/LTE** | **NO** | no hay módem. `MovilStream::radio_ejercida()` devuelve `false` |
| **caudal de 20 Mbps** | **NO** | el perfil está declarado, no medido sobre el medio |
| **pérdida del 2 %** | **NO** | ídem |

Las tres últimas filas son el precio de no tener hardware, y por eso el ítem se cuenta como
**0,60 y no como 1,00**: el transporte existe y funciona, el medio no se ha probado.

## 3 · Los tests

```text
$ cargo test -p mesh-worker-net --lib movil::
test movil::tests::una_trama_vacia_produce_un_segmento_vacio ... ok
test movil::tests::un_byte_produce_un_segmento ... ok
test movil::tests::justo_el_mtu_produce_un_segmento_y_uno_mas_produce_dos ... ok
test movil::tests::el_ida_y_vuelta_conserva_los_bytes_en_cualquier_tamano ... ok
test movil::tests::un_segmento_que_falta_no_reensambla ... ok
test movil::tests::la_cabecera_va_y_vuelve ... ok
test movil::tests::un_datagrama_corto_es_un_error_de_protocolo_y_no_un_panico ... ok
test movil::tests::una_carga_mayor_que_el_mtu_no_serializa ... ok
test movil::tests::la_radio_no_se_declara_ejercida ... ok
test movil::tests::ida_y_vuelta_sobre_un_socket_real ... ok
test movil::tests::un_cierre_es_idempotente ... ok
test result: ok. 11 passed; 0 failed
```

## 4 · El defecto que encontró el test, y que el diseño tenía

El test de ida y vuelta falló en la primera pasada con dos errores encadenados:

```text
accept: Io(Os { code: 10040 })   <- WSAEMSGSIZE
send:   Io(Os { code: 10054 })   <- ConnectionReset
```

**El `accept` leía con un búfer de un byte.** Un `accept` tiene que leer del socket para saber quién
llama, y ese datagrama ya es **dato**: con un búfer de 1 byte fallaba con `WSAEMSGSIZE`, y aunque se
hubiera limitado a ampliarlo, se habría **comido el primer segmento** y el flujo habría esperado para
siempre un índice 0 que nadie iba a reenviar.

La corrección es la de verdad: el `accept` lee con el búfer del MTU y **pasa el datagrama al flujo**
en un campo `pendiente`, que `recibir_mensaje` consume antes de volver a tocar el socket.

Un test que solo comprobara la segmentación no habría visto esto: el fallo está en la **frontera**
entre aceptar y recibir, que es justo donde se pierden los mensajes.

## 5 · Lo que sigue abierto

| transporte | estado | coste |
| --- | --- | ---: |
| Bluetooth (BLE/GATT) | `propuesta_con_ADR` — falta la pila y el adaptador | 8 h |
| Wi-Fi como interfaz de primera | `propuesta_con_ADR` — no aporta motor, aporta medio | 6 h |
| `test-multitransporte.ps1` con los 4 | pendiente: necesita los cuatro | 6 h |

Llegar a **1,00** daría +4,20 puntos, pero exige adaptador de radio y lo bloquea el ADR 0061.
