# `interfaces_de_primera` medido con dos transportes nuevos: **0,800** (T26)

> **T26 · Reglas 34 y 15.** El ítem sube de **0,400 a 0,800** con **dos** transportes nuevos, y la
> capacidad de **70,28 a 73,16 %**. Lo que se ha ejercido y lo que no se separa aquí.
>
> El ticket T24 añadió el segundo —[`bluetooth.rs`](../../crates/core/mesh-worker-net/src/bluetooth.rs),
> 14 tests— después de que este documento se escribiera por primera vez con 0,600. Las dos cifras
> están en la tabla, no sólo la buena.

## 1 · La medición

```text
$ python scripts/compute-capacity.py
Disponibilidad         interfaces_de_primera            0.07   0.800   0.0560
Disponibilidad         nodos_fisicos                    0.05   0.333   0.0167
CAPACIDAD: 73.16
```

| ítem | antes | con móvil | **con móvil y bluetooth** |
| --- | ---: | ---: | ---: |
| `interfaces_de_primera` | 0,400 | 0,600 | **0,800** |
| aportación al total | 0,0280 | 0,0420 | **0,0560** |
| **capacidad** | **70,28 %** | **71,68 %** | **73,16 %** |

**Ganancia: +2,80 puntos**, dos veces los +1,40 que el [diagnóstico](../operations/e1-gap.md) predijo antes de
escribir el código, porque son dos transportes de los cinco exigidos y no uno. La aritmética es
`2/5 × 0,07 × 100 = 2,80` y no se tocó nada más.

## 2 · Qué se ha ejercido de verdad

| capacidad | móvil | bluetooth | cómo se sabe |
| --- | --- | --- | --- |
| segmentación a MTU del enlace | **sí**, 1 200 B | **sí**, 14 B por omisión | `segmentar` parte 100 kB en 84 y en **7 143** segmentos respectivamente |
| reensamblado en orden | **sí** | **sí** | tamaños probados: 0, 1, 13, 14, 15, 100, 1 192, 1 193 y 100 000 B |
| detección de segmento que falta | **sí** | **sí** | con un índice ausente, `reensamblar` devuelve `None` y el flujo sigue esperando |
| confirmación con `ACK` y reintento | **sí** | **sí** | `ida_y_vuelta_sobre_un_socket_real` sobre `127.0.0.1` |
| tolerar datagrama corrupto | **sí** | **sí** | un datagrama de 3 bytes da `Protocol`, no un pánico |
| negociación de MTU | no aplica | **sí** | 22 da error, 23 se acepta, 9 999 se satura a 517 |
| **radio 4G/LTE** | **NO** | — | no hay módem. `radio_ejercida()` devuelve `false` |
| **radio BLE** | — | **NO** | no hay adaptador. `radio_ejercida()` devuelve `false` |
| caudal declarado (20 y 1 Mbps) | **NO** | **NO** | el perfil está declarado, no medido sobre el medio |
| pérdida declarada (2 % y 1 %) | **NO** | **NO** | ídem |

Las cuatro últimas filas son el precio de no tener hardware, y son la razón de que el ítem valga
**0,80 y no 1,00**: los transportes existen y funcionan, el medio no se ha probado. Queda **wifi**,
que es el quinto, y sin él el ítem no llega a 1,00 por mucho que se escriba código de transporte.

## 3 · Por qué el MTU de Bluetooth se negocia y el del móvil no

En LTE el MTU lo fija el operador: nuestro 1 200 es una decisión local para no fragmentar fuera de
control. En BLE el MTU **se negocia en la conexión** y va de 23 a 517 bytes. Un transporte que
asumiera 247 —el valor que casi todo el mundo copia de los ejemplos— fallaría en la primera conexión
que no lo negocie, y fallaría **en silencio**: segmentaría en trozos que el par no puede recibir.

Por eso `MtuNegociado` es la única puerta: no existe un valor que ATT no permita, y
`carga_util()` no puede desbordar. Con el MTU por omisión son **14 bytes** de carga útil por
notificación, que es lo que hace que 100 kB sean 7 143 segmentos.

## 4 · El arnés que los ejercita juntos

`scripts/test-multitransporte.ps1` ejecuta las tres familias (`transport::`, `movil::`,
`bluetooth::`) en una pasada y comprueba que **cada flujo declara su backend**:

```text
-- transport::   29 passed
-- movil::       11 passed
-- bluetooth::   14 passed
-- backends::     7 passed
MULTI-TRANSPORTE: VERDE - 61 tests
```

Un `BtStream` que declarara `Movil` contaría el transporte equivocado en este mismo ítem. Eso es lo
que el arnés vigila y lo que las pruebas aisladas no pueden ver.

**El arnés falla si no ejecuta ni un test.** Se descubrió con la primera versión: el filtro de la
cuarta tanda no casaba con ningún nombre, `cargo` devolvía «0 tests» con código 0 y el arnés anunciaba
verde. Un verde sin tests publica una garantía que no ha comprobado nada, así que ahora cuenta los
tests y falla si la suma es cero.
