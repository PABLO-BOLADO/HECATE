# Delta de capacidad de la ronda 75 — **+2,88**, y R38 pedía +2,00

> Tickets **T45** y **T50**. Reglas **R11** y **R38**.
> El número lo produce `scripts/compute-capacity.py` desde los ficheros de medición y `verify.sh`
> falla si [`real-progress.md`](real-progress.md) dice otro. Este documento **no lo recalcula**: dice
> **de dónde viene el movimiento y de dónde no**.

## 1 · Las dos columnas, y por qué hay dos

| | capacidad | umbrales de la `v4.0.3` |
| --- | ---: | ---: |
| punto de partida de la ronda | **70,28** | **64,74** |
| cierre, sin el transporte Bluetooth | 71,76 | 66,23 |
| **cierre, con el transporte Bluetooth** | **73,16** | **67,63** |
| **delta de la ronda** | **+2,88** | **+2,89** |

La columna de la derecha mide lo mismo con los umbrales del release **anterior**. Existe por una
razón concreta: el [ADR 0066](../adr/0066-thresholds-renegotiated.md) subió la cifra de 64,74 a 70,28
**sin que el binario respondiera distinto**, y desde entonces los 5,53 puntos de esa renegociación
están excluidos del delta. Sin la segunda columna, una renegociación de umbrales se apuntaría el
mérito de una mejora que no existe.

Las dos columnas dan **+2,88** y **+2,89**. La diferencia de una centésima es redondeo de las filas,
no una tercera medición.

**La cifra de cierre se movió a mitad de ronda, y el movimiento está publicado.** Con 71,76 el delta
era +1,49 y R38 no se cumplía; la decisión de release era `v4.0.5`. Cerrar el ticket T24 (el segundo
transporte de primera) llevó `interfaces_de_primera` de 0,600 a 0,800 y el cierre a **73,16**. La
§4 conserva el análisis anterior, con su error, porque el error es parte del resultado.

## 2 · Qué se movió, fila por fila

| dimensión | peso | antes | **ahora** | aporta antes | aporta ahora | delta |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Cobertura | 0,12 | 0,4217 | 0,4217 | 0,0506 | 0,0506 | 0 |
| Robustez | 0,12 | 0,9150 | 0,9150 | 0,1098 | 0,1098 | 0 |
| **Disponibilidad** | **0,12** | 0,4892 | **0,6058** | 0,0447 | **0,0727** | **+0,0280** |
| Eficiencia | 0,12 | 0,6217 | 0,6217 | 0,0746 | 0,0746 | 0 |
| **Velocidad** | **0,20** | 0,5750 | **0,8520** | 0,1150 | **0,1704** | **+0,0554** |
| Fiabilidad escalable | 0,20 | 0,6685 | 0,6685 | 0,1337 | 0,1337 | 0 |
| Diagnóstico | 0,12 | 1,0000 | 1,0000 | 0,1200 | 0,1200 | 0 |
| | | | | **0,6474** | **0,7316** | **+0,0842** |

Las dos filas que se mueven lo hacen por **código nuevo**, no por umbrales, y cada una tiene su
documento:

### Disponibilidad · de 0,3725 a 0,6688 (+0,0356 de capacidad)

`interfaces_de_primera` pasó de **0,400 a 0,800**: hay **dos** transportes de primera nuevos con
segmentación real —[`movil.rs`](../../crates/core/mesh-worker-net/src/movil.rs) con 11 tests y
[`bluetooth.rs`](../../crates/core/mesh-worker-net/src/bluetooth.rs) con 14— y su medición está en
[`interfaces-v75.md`](../benchmarks/interfaces-v75.md). Es el +1,40 + 1,40 que el ADR 0075 prometía
al cerrar el bloque 3, y llegó completo, no a medias.

### Velocidad · de 0,5750 a 0,8520 (+0,0554 de capacidad)

**Esta es la fila que hay que explicar con cuidado, porque el número se movió por dos motivos y sólo
uno es del producto.**

1. **El instrumento estaba roto y se arregló.** El `ttft` se publicaba con **una sola corrida**; once
   corridas idénticas de la base dan de **188,8 a 239,6 ms** —un 21,2 % de rango— porque la cifra
   depende del estado térmico de la máquina. Ahora se publica la **mediana de tres en régimen
   descansado**, con el rango al lado ([fase 4](fase-4-closures-v75.md) §2).
2. **Y el envoltorio propio bajó de verdad**, aunque poco: `overhead_hecate_ms` es **40,5 ms** de un
   `ttft` de **208,4 ms**. Ni una de las tres palancas del bloque 4 se adoptó, porque las tres
   quedaron dentro del ruido de §1 del acta de la fase 4.

**Lo que no se hizo, y por eso la fila no está más alta:** el margen del umbral sigue estando en el
prefill del motor, no en el envoltorio. Bajar el envoltorio a cero dejaría el `ttft` en 166 ms y eso
no llega al umbral. Está escrito en el acta de la fase 4 y no se va a repetir aquí como si fuera
nuevo.

## 3 · Lo que este documento **no** dice

- **No dice que la capacidad subiera 8 puntos.** 0,6474 → 0,7316 es el salto **absoluto** de la
  tabla, y 5,53 de esos puntos son la renegociación del ADR 0066, que no cuentan. El delta que cuenta
  es **+2,88**.
- **No dice que las tres lecturas intermedias de la ronda sean tres mediciones.** 71,54 y 71,41 son
  el mismo instrumento en dos tandas con la CPU caliente; la que vale es **73,16**, con el `ttft`
  como mediana de tres en régimen descansado y su criterio declarado en
  [`real-progress.md`](real-progress.md).
- **No dice que el release sea de capacidad porque el producto resuelva.** Entra por la
  **disponibilidad**. La resolución del organismo sigue en cero. Ver §6.

## 4 · R38 y la versión: el análisis de mitad de ronda, con su error dentro

R38: **la capacidad tiene que subir ≥ 2,00 puntos por release o no hay release de capacidad.**

**Este apartado se escribió cuando la cifra era 71,76 y se conserva tal cual, porque el error es
parte del resultado.**

| | valor |
| --- | ---: |
| delta de la ronda, con un solo transporte | +1,49 |
| exigido | +2,00 |
| **faltaban** | **−0,51** |

El ADR 0075 §8 ya dejó escrito el criterio de versión antes de medir: «≥72,28 % → `v4.1.0`; si no,
`v4.0.5`». Con 71,76 % **la decisión era `v4.0.5`**.

**Dónde estaban los 0,51 que faltaban, con nombre y apellido:**

| de dónde saldrían | cuánto se estimó | cuánto aportó de verdad |
| --- | ---: | ---: |
| segundo transporte de primera (`bluetooth.rs`, T24) | **+0,0070** | **+1,4000** |
| `ttft` por debajo de 180 ms | +0,0116 | no se hizo |
| `fiabilidad_escalable` de 0,6685 a 0,75 | +0,0163 | no se hizo |
| resolución del organismo | **+0,47** | sigue en −0,1605 |

### El error de la primera fila, que hay que publicar

Se estimó **+0,0070** y aportó **+1,40**. Un factor de **200**, y por una razón trivial:

1. Se calculó `0,1 × 0,07 = 0,007` y se leyó como **puntos de capacidad** cuando es **fracción**:
   0,70 puntos.
2. Y el salto no fue de un quinto del ítem sino de **dos quintos** (0,600 → 0,800, porque los
   transportes exigidos son cinco y entraron dos), así que eran 1,40 y no 0,70.

Los dos errores se multiplican: 0,007 publicado frente a 1,40 real. **De haber acertado, la decisión
de release habría sido `v4.1.0` desde el primer día** en vez de corregirse a mitad de ronda. El
análisis de §2 tampoco incluía el escenario en que el +1,40 llegara, y eso lo hacía doblemente
inútil: no sólo estaba mal la cifra, estaba mal el conjunto de casos.

**Lo que sí acertó ese análisis**, y es lo que se sostiene: el 92 % de lo que faltaba era un solo
número —la resolución del organismo— y **sigue siéndolo**. La ronda entra en `v4.1.0` por la puerta
de la disponibilidad; la tesis no se ha movido.

## 5 · El registro de la ronda

| cifra | antes | después |
| --- | ---: | ---: |
| capacidad (ADR 0066) | 70,28 % | **73,16 %** |
| capacidad (umbrales `v4.0.3`) | 64,74 % | **67,63 %** |
| delta de sistema | — | **+2,88** |
| `interfaces_de_primera` | 0,400 | **0,800** |
| transportes de primera con motor | 3 (ethernet, loopback, móvil) | **4** (+ bluetooth) |
| `ttft` publicado | 211,7 ms (una corrida) | **208,4 ms** (mediana de 3) |
| `overhead_hecate_ms` corregido | 45,7 | **40,5** |
| versión | 4.0.4 | **4.1.0** |

## 6 · La letra pequeña del `v4.1.0`

El release **sí** cumple R38 y **sí** supera el 72,28 % del ADR 0075. Lo que no cambia es el número
que importa para el producto:

| | valor |
| --- | ---: |
| tareas que el organismo resuelve (nota ≥ 0,70) | **0 de 140** |
| margen del organismo contra su mejor célula | **−0,1605** (IC95 [−0,1993, −0,1251]) |
| semillas en que el bandido gana a la constante | **0 de 5** |
| hardware validado | **0 %** |

Los 2,88 puntos vienen de **dos interfaces más y un instrumento que dejó de mentir**. Ninguno viene
de que el tejido resuelva. Un release que se leyera como «el organismo gana» sería falso, y por eso
está escrito aquí y no sólo en el ADR.
