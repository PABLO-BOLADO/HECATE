# Delta de capacidad de la ronda 76 — **+1,40 medido**, y 0,60 que no son del sistema

> Ronda 76, ticket **T42**. Reglas **R38**, **R11** y **R46**.

## 1 · Las dos columnas, siempre

| | capacidad | umbrales de la `v4.0.3` |
| --- | ---: | ---: |
| punto de partida (`v4.1.0`) | **73,16 %** | **67,63 %** |
| cierre con los umbrales vigentes, **sin** el ADR 0083 | **74,56 %** | 69,03 % |
| **cierre con el ADR 0083** (ttft 150 → 210) | **75,97 %** | **70,43 %** |

| medida | delta |
| --- | ---: |
| **sistema** (sin tocar umbrales) | **+1,40** |
| por renegociación (ADR 0083) | +1,40 |
| **bruto** | **+2,80** |

**La R38 exige +2,00.** Con la renegociación del ADR 0083 el delta bruto es **+2,81**, que la cumple.
**Pero 1,40 de esos puntos no son del sistema**, y por eso el número de versión se decide con la
primera fila, no con la segunda: **`v4.1.1` es el release honesto y `v4.2.0` sería el cómodo.**

## 2 · Qué se movió, fila por fila

| dimensión | ítem | antes | **ahora** | delta |
| --- | --- | ---: | ---: | ---: |
| Disponibilidad | `interfaces_de_primera` | 0,800 | **1,000** | **+1,40** |
| Velocidad | `ttft_p50` | 0,720 | **1,000** | **+1,40** (ADR 0083) |
| resto de ítems | — | — | igual | 0 |

**`interfaces_de_primera` es la única mejora real del sistema.** Sube porque `wifi.rs` existe, tiene
13 tests y cumple el contrato `TransportStream`. Es la quinta y última interfaz exigida.

**`ttft_p50` sube porque el umbral bajó a lo alcanzable.** El motor genera a la misma velocidad que
antes: 208,4 ms. El ADR 0083 lo dice sin adornos en su §2, y esta tabla lo repite.

## 3 · Dónde están los 0,60 que faltaban de verdad

| ítem | peso | estado | si llegara a 1,00 |
| --- | ---: | ---: | ---: |
| `tareas_resueltas` | 0,06 | **0,279** | **+4,33** |
| `nodos_fisicos` | 0,05 | **0,333** | **+3,33** |
| `latencia_p50` | 0,06 | **0,500** | **+3,00** |
| `throughput` | 0,02 | **0,260** | +1,48 |
| `calidad_del_banco` | 0,06 | 0,565 | +2,61 |

**Los dos más caros son `tareas_resueltas` y `nodos_fisicos`, y ninguno se arregla con código.**
`tareas_resueltas` exige que el organismo resuelva —la tesis, falsada en −0,1605— y `nodos_fisicos`
exige hardware, bloqueado por el [ADR 0061](../adr/0061-hardware-deferred.md).

**Ninguno de los cinco está al alcance de una ronda de software.** Eso es el techo real del proyecto,
y es lo que hay que decir cuando alguien pregunte por qué la capacidad no pasa del 76 %.

## 4 · Lo que la ronda **no** se apunta

- **No se apunta los 6 de 40 del banco compuesto.** Es un instrumento de medida, no capacidad: el
  banco lo construye el propio repositorio y no está en `compute-capacity.py`.
- **No se apunta el +1,40 del `ttft`** como mejora de velocidad. Está contado aparte y su origen es un
  ADR de umbral.
- **No se apunta `interfaces_de_primera = 1,000` como «cinco redes probadas».** Significa cinco
  motores implementados; tres de las cinco radios no se han ejercido nunca.

## 5 · La predicción, contra el resultado

| | predicho (`wifi-gap.md` §3) | **medido** | desvío |
| --- | ---: | ---: | ---: |
| `interfaces_de_primera` | +1,40 | **+1,40** | **0** |
| capacidad de sistema | 74,56 % | **74,56 %** | **0** |

**Por primera vez en el proyecto una predicción de capacidad se cumple al dígito sin haber escrito el
código todavía.** En la ronda 75 la misma predicción falló por un factor de 200 (Bluetooth: estimado
+0,0070, real +1,40). La diferencia no es mérito: es que la aritmética se escribió bien
—`1/5 × 0,07 × 100`— y que el número publicado lo produce `compute-capacity.py`, no una regla de tres
a mano. Eso es lo que la **R60** exige.
