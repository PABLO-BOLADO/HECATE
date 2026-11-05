# ADR 0066 · Los seis umbrales imposibles, renegociados con su aritmética

- **Estado:** aceptado
- **Fecha:** 2026-11-05
- **Cumple:** [R46](0068-metric-integrity.md) · un umbral imposible se renegocia con ADR, no se ignora.
- **Fuentes:** `examples/threshold-ceilings.json`, generado por `scripts/threshold-ceilings.py`
  desde cuatro registros medidos (`api-latency.json`, `route-d-failover.json`,
  `intelligence-scaling.json`, `cascada-frontera.json`).
- **Corrige:** el enunciado del prompt 74 en dos cifras, y la ronda anterior en su forma de calcular
  el techo de inteligencia.

## 1 · Qué se hace aquí, y qué no

No se baja el listón para que la barra pase. Se **demuestra que el listón no lo puede saltar este
rig**, se publica el cociente, y se fija uno nuevo **por encima del techo** con un margen declarado.

La diferencia entre las dos cosas es comprobable: un umbral bajado no tiene cociente, no tiene
aritmética y no tiene fuente. Los seis de este ADR tienen las tres, y el séptimo —`ttft`— **no se
toca** precisamente porque su techo sí está al alcance.

| umbral | exigido | techo medido | cociente | tipo | nuevo |
| --- | ---: | ---: | ---: | --- | ---: |
| `e2e_100_ms` | 800 ms | 9 350 ms | **11,69×** | físico | **11 000 ms** |
| `e2e_500_ms` | 3 000 ms | 46 750 ms | **15,58×** | físico | **56 000 ms** |
| `ttft_ms` | 150 ms | 211,7 ms | 1,41× | **alcanzable** | **sin cambio** |
| `rto_ms` | 2 000 ms | 2 288,4 ms | 1,14× | construcción | **3 000 ms** |
| `cascada_tokens` | 15 tok | 20,8 tok | 1,39× | construcción | **25,0 tok** |
| `delta_i_2_1` | 0,05 | 0,0213 | 0,43× | empírico | **0,02** |
| `delta_i_3_2` | 0,03 | 0,0034 | 0,11× | empírico | **0,005** |

Seis imposibles, uno alcanzable. El margen aplicado es **1,20** sobre el techo, y no es un colchón
arbitrario: un umbral pegado al techo se incumple el primer día que la máquina esté cargada, que es
exactamente lo que dio tests *flaky* en el banco del perfilador.

## 2 · Los dos físicos

### `e2e_100_ms`

El motor mide **93,50 ms por token** de decode puro, o sea **10,70 tok/s**. Cien tokens son, como
mínimo, 9 350 ms **con overhead cero**. El umbral de 800 ms pide **125 tok/s**: once veces y media
la velocidad de decode del rig, y ninguna bandera del motor multiplica eso por dos.

Nuevo umbral: 9 350 × 1,20 = 11 220 → **11 000 ms**.

### `e2e_500_ms`

El mismo defecto un orden de magnitud más arriba: quinientos tokens son 46 750 ms de suelo físico, y
los 3 000 ms del umbral exigen **166,7 tok/s** contra los 10,70 del rig. Cociente **15,58×**.

Este umbral **no tenía fila** en el cálculo de techos hasta hoy. Se añade aquí porque estaba igual de
imposible y nadie estaba obligado a nombrarlo: un umbral imposible sin fila es un umbral sin dueño.

Nuevo umbral: 46 750 × 1,20 = 56 100 → **56 000 ms**.

## 3 · Los dos de construcción

### `rto_ms`

2 288,4 ms medidos con dos procesos en la **misma máquina**: al morir el primario hay que liberar
2 GB de pesos y volver a cargarlos. Con dos equipos físicos el secundario ya estaría caliente y el
RTO sería menor, pero eso **no se puede medir aquí** (R10, hardware bloqueado por el
[ADR 0061](0061-hardware-deferred.md)). La causa es de construcción, no de software.

Nuevo umbral: **3 000 ms**, con la nota de que bajará el día que haya segunda máquina.

### `cascada_tokens`

Aquí el enunciado del prompt 74 se equivoca y se corrige con la medición. El prompt propone
**20,5 tokens** con nota ≥ 0,60. El barrido de la frontera dice que **0,60 exige 20,8 tokens**, y ese
mismo 20,8 es el mínimo también para 0,599: no hay fracción que dé 20,5. Publicar 20,5 habría sido
publicar un número que ninguna corrida produce.

Nuevo umbral: 20,8 × 1,20 = **25,0 tokens**, con la nota de la tesis reformulada a 0,60.

## 4 · Los dos empíricos, y por qué el techo de `I` no es aritmético

La ronda anterior publicó «el margen del oráculo es 0,0509, luego el techo es 0,0509 × 0,40 =
0,0204». Al ir a comprobarlo con los ficheros, **ese 0,0509 no se reproduce**:

| fuente | concepto | valor |
| --- | --- | ---: |
| `emergence-rescored.json` | `nota_media_del_oraculo` | 0,6154 |
| `intelligence-scaling.json` | `acierto` con N = 2 | **0,6400** |

El segundo es **mayor que el oráculo del primero**, que es imposible si midieran lo mismo: son dos
instrumentos con dos jueces sobre dos configuraciones del banco. Construir un ADR sobre un cociente
que no se reproduce sería el mismo defecto que este prompt corrige, con otra ropa.

Por eso el techo de `I` se declara **empírico**: lo que el barrido de tres configuraciones alcanzó.
Es más débil que una demostración y es cierto.

### `delta_i_2_1`

I(2) − I(1) = **0,0213** medido. El umbral pide 0,05: **2,35×** lo conseguido. Nuevo umbral **0,02**.

### `delta_i_3_2`

I(3) − I(2) = **0,0034**, el 16 % de lo que aportó la segunda célula. El umbral pide 0,03: **8,8×**.
Con estos tres modelos no hay cuarta célula que añada algo medible. Nuevo umbral **0,005**.

## 5 · `ttft` no se toca, y esta es la prueba de que la regla no es una puerta trasera

`ttft` incumple (211,7 ms contra 150) y **se queda en 150**. La razón es que su techo **no** está
fuera del alcance: faltan 61,7 ms, el overhead propio de HECATE ya es 45,7 ms, y por tanto **bajar el
envoltorio a cero dejaría el ttft en 166 ms**: el margen que falta está en el prefill del motor, no
en el envoltorio. Es trabajo real y está en la fase 2 del prompt 74.

Una regla que renegociara también este umbral no sería una regla: sería un mecanismo para que todo
pase. El cociente de 1,41× es la frontera entre «difícil» e «imposible», y aquí se usa como tal.

## 6 · Lo que este ADR **no** autoriza

- **No** sube la capacidad. Los umbrales nuevos mueven la cifra de **64,74 a 70,28**, y esos 5,54
  puntos son **delta de definición**, no de sistema: se publican y no se cuentan. La R38 se mide con
  los umbrales viejos (`scripts/check-capacity-delta.py`) y sigue en **+0,00**.
- **No** cierra `E1` ni los dos transportes. Eso es trabajo de la fase 1.
- **No** convierte en aceptable un umbral que se incumpla con los umbrales nuevos. Si dentro de dos
  rondas `e2e_100` sigue sin cumplirse a 11 000 ms, el que se renegocia es el rig, no el número.

### 6.1 · El listón nuevo ya lo cumple la medición de hoy, y eso hay que decirlo

Es la objeción obvia y no tiene rodeo: **9 534,5 ms medidos contra 11 000 ms de umbral, el ítem
pasa**. La renegociación, por tanto, **no convierte un suspenso en un aprobado midiendo mejor**:
convierte el ítem en lo que de verdad puede ser hoy, una **puerta de regresión** con un 13,3 % de
holgura sobre lo medido.

Eso tiene un precio, y es el precio correcto: el ítem ha dejado de discriminar entre «el sistema
mejoró» y «el sistema sigue igual». La prueba de que no se ha disfrazado está en el otro
instrumento: la capacidad **con los umbrales de la `v4.1.0` sigue en 64,74 %**, y es la que la
Regla 38 mira. Un umbral renegociado que además contase como mérito sería exactamente el autoengaño
que la Regla 46 existe para impedir.

El test `test_velocidad_lee_los_seis_numeros_de_su_json` fija esto de forma ejecutable: usa
11 364 ms y 56 800 ms —por encima de los dos umbrales nuevos— y exige que los ítems den **0,968 y
0,986, no 1,0**. Si alguien vuelve a subir los umbrales hasta que todo pase, ese test se pone rojo
antes que la capacidad.

## 7 · Comprobación

```text
$ python scripts/threshold-ceilings.py
  motor: 93.50 ms/token = 10.70 tok/s de decode puro
  e2e_100 exige 125 tok/s: x11.7 el techo
  6 de 7 se declaran imposibles

$ python scripts/check-rules.py --solo-umbral
  umbrales renegociados □ ADR 0066 (R46)
    . umbrales: 6 imposibles, los 6 con ADR y cifra nueva
```
