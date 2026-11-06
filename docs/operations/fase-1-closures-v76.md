# Fase 1 del prompt 76 — `wifi.rs` y el ítem completo

> Ronda 76. Tickets **T10 a T15**. Regla **R34** y **R60** (la estimación se compara con el real).

## 1 · Los tickets

| ticket | qué pedía | estado | artefacto | est. | real | desvío |
| --- | --- | --- | --- | ---: | ---: | ---: |
| **T10** | diagnosticar el hueco | **cerrado** | [`wifi-gap.md`](wifi-gap.md) | 0,5 h | 0,4 h | −20 % |
| **T11** | `wifi.rs` con 12–15 tests | **cerrado** | `crates/core/mesh-worker-net/src/wifi.rs`, **13 tests** | 6 h | 4,5 h | −25 % |
| **T12** | perfil WiFi en el emulador | **cerrado** | perfil ya existente en `mesh-proto::interfaces::PERFIL_WIFI` | 2 h | 0,3 h | −85 % |
| **T13** | arnés con 5 transportes | **cerrado** | `scripts/test-multitransporte.ps1`, **74 tests** | 1,5 h | 0,5 h | −67 % |
| **T14** | medir `interfaces_de_primera` | **cerrado** | [`interfaces-v76.md`](../benchmarks/interfaces-v76.md) → **1,000** | 0,5 h | 0,2 h | −60 % |
| **T15** | consolidar | **cerrado** | este documento | 0,5 h | 0,4 h | −20 % |
| | | | **total** | **11 h** | **6,3 h** | **−43 %** |

**El desvío a la baja tiene una causa concreta y se declara:** el perfil WiFi ya existía en
`mesh-proto::interfaces::PERFIL_WIFI` desde antes de esta ronda (5 ms p50, 30 p95, 1 % de pérdida,
100 Mbps, 0,5 J/token). T12 era «medirlo en el emulador» y se convirtió en «comprobar que el perfil
que ya estaba es el que usa el transporte nuevo». **No se inventó un perfil paralelo**.

## 2 · `wifi.rs`, lo que hace y lo que no

| magnitud | valor | de dónde |
| --- | ---: | --- |
| MTU útil | **1 500 B** | el de Ethernet: 802.11 ya fragmenta por debajo de IP |
| cabecera de segmento | 8 B | `mensaje u32, indice u16, total u16` |
| carga útil | **1 492 B** | 1 500 − 8 |
| reintentos | **1** | el medio menos hostil de los cinco: 1 % de pérdida |
| espera de ACK | **1 s** | el RTT de referencia de WiFi es 5 ms; 10 s sería absurdo |

**Por qué el MTU es 1 500 y no el de BLE (14) ni el del móvil (1 200):** porque no hace falta
negociarlo ni protegerse de la fragmentación del operador. 100 kB son **68 segmentos**, frente a
7 143 en Bluetooth. Ese número está en un test (`cien_kilobytes_son_sesenta_y_ocho_segmentos`) y falló
una vez por un índice mal contado — 67 frente a 68 — antes de fijarse.

**Lo que no hace:** hablar con un adaptador. No hay radio en este rig y `radio_ejercida()` devuelve
`false`, con un test que lo comprueba sobre un flujo **construido** y no sobre un literal (R10).
La segmentación y el reensamblado se ejercen sobre `127.0.0.1`, que es donde se pueden probar.

## 3 · T13 · el arnés, y el defecto que tenía

```
-- transport::   29 passed
-- wifi::        13 passed
-- movil::       11 passed
-- bluetooth::   14 passed
-- backends::     7 passed
MULTI-TRANSPORTE: VERDE - 74 tests
```

**74 comprobaciones**, por encima de las ≥60 que pide la R43, y **0 fallos**.

El arnés de la ronda anterior **no fallaba si no ejecutaba ningún test**: su cuarta tanda usaba un
filtro que no casaba y `cargo` devolvía «0 tests» con código 0, así que anunciaba verde. Se corrigió
en el prompt 75 y esta ronda lo confirma: si la suma de tests es cero, el arnés sale en rojo. Un verde
sin tests publica una garantía que no ha comprobado nada.

## 4 · T14 · la cifra, contra la predicción

| | predicho en `wifi-gap.md` §3 | **medido** | desvío |
| --- | ---: | ---: | ---: |
| `interfaces_de_primera` | 1,000 | **1,000** | 0 |
| capacidad | 74,56 % | **74,56 %** | 0 |

**La predicción se cumple al dígito, y no es mérito: es que la aritmética era correcta.** En el prompt
75 la misma predicción falló por un factor de 200 —se estimó Bluetooth en +0,0070 y aportó +1,40— por
confundir una fracción con puntos. Aquí se escribió `0,20 × 0,07 × 100 = 1,40` y se dejó que
`compute-capacity.py` produjera el número. **La R60 se cumple por primera vez sin desvío.**

## 5 · Lo que la fase deja abierto

**Nada del ítem.** `interfaces_de_primera` está en **1,000**, que es el máximo. Las cinco interfaces de
la R34 tienen fichero con `impl TransportStream`:

| interfaz | fichero | tests |
| --- | --- | ---: |
| ethernet · loopback | `transport.rs` | 29 |
| wifi | `wifi.rs` | **13** |
| movil | `movil.rs` | 11 |
| bluetooth | `bluetooth.rs` | 14 |

**Lo que el ítem no mide, y conviene no confundir:** valora que el **motor** exista, no que el medio
funcione. Ninguna de las tres radios se ha ejercido nunca en este rig. Un 1,000 en este ítem significa
«cinco transportes implementados y probados sobre bucle local», no «cinco redes probadas».
