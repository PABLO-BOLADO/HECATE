# `interfaces_de_primera`: **1,000** — cinco de cinco, y ninguna radio probada

> Ronda 76, ticket **T14**. Regla **R34**.
> Medición: `scripts/compute-capacity.py` → ítem `interfaces_de_primera`.

## 1 · La medición

```text
$ python scripts/compute-capacity.py
Disponibilidad         interfaces_de_primera            0.07   1.000   0.0700
CAPACIDAD: 74.56
```

| | `v4.1.0` | **`v4.1.1`** |
| --- | ---: | ---: |
| `interfaces_de_primera` | 0,800 | **1,000** |
| aportación al total | 0,0560 | **0,0700** |
| **capacidad** | **73,16 %** | **74,56 %** |

**Ganancia: +1,40 puntos**, exactamente `1/5 × 0,07 × 100`, la predicción escrita en
[`wifi-gap.md`](../operations/wifi-gap.md) §3 **antes** de escribir el código.

## 2 · Las cinco interfaces, con su fichero y sus tests

| interfaz | fichero | tests | ¿radio ejercida? |
| --- | --- | ---: | --- |
| `ethernet` | `transport.rs` | 29 | **sí** — es la pila TCP real de la máquina |
| `loopback` | `transport.rs` | ídem | **sí** |
| `wifi` | **`wifi.rs`** | **13** | **no** — `radio_ejercida() == false` |
| `movil` | `movil.rs` | 11 | **no** |
| `bluetooth` | `bluetooth.rs` | 14 | **no** |

**3 de 5 radios sin ejercer.** El ítem vale 1,000 porque cuenta que el **motor** exista y cumpla el
contrato `TransportStream`; el medio es otra pregunta y se declara en cada módulo.

## 3 · Qué se ejercita de verdad en cada uno, y qué no

| capacidad | wifi | movil | bluetooth |
| --- | --- | --- | --- |
| segmentación a su MTU | **sí**, 1 500 B | sí, 1 200 B | sí, 14 B |
| reensamblado en orden | **sí** | sí | sí |
| detección de segmento ausente | **sí** | sí | sí |
| `ACK` con reintento | **sí** (1 reintento) | sí (3) | sí (3) |
| tolerar datagrama corrupto | **sí** | sí | sí |
| **radio real** | **NO** | **NO** | **NO** |
| caudal y pérdida del perfil | **NO** | **NO** | **NO** |

## 4 · El falso positivo que este ítem ya sufrió, y que no vuelve

La versión anterior de la métrica hacía un `regex` sobre `bluetooth` y **casaba con un comentario**
que decía «**No implementado**: sólo declarado». Contaba como presente una interfaz que no existía, y
eso valía **3 puntos** de capacidad.

La detección actual exige `impl TransportStream for` **dentro del fichero**. Por eso `wifi.rs` tuvo
que implementar el trait de verdad y no le bastó con existir: un fichero con el nombre correcto y un
`todo!()` dentro no suma.

## 5 · Lo que este 1,000 **no** significa

1. **No significa que haya cinco redes probadas.** Significa que hay cinco motores implementados y
   probados sobre `127.0.0.1`.
2. **No significa que el ítem no pueda bajar.** Si mañana se añade una sexta interfaz exigida
   —`LoRa`, por ejemplo, que sigue declarada y sin motor— el ítem cae a 0,833 sin que nadie toque
   `wifi.rs`. El denominador es la lista `INTERFACES_EXIGIDAS`, no el trabajo hecho.
3. **No significa que la disponibilidad del organismo sea 1,000.** El ítem pesa 0,07 dentro de
   Disponibilidad, que pesa 0,12 del total. La dimensión completa incluye `nodos_fisicos`, que está en
   **0,333** y bloqueada por hardware.
