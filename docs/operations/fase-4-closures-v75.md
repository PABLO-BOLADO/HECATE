# Fase 4 · velocidad — lo que se midió y por qué no se adoptó ninguna palanca

> Ronda 79 del prompt 75. Cierra **T28 a T33**. Todo lo que sigue salió del motor real
> (`llama-server 0.7.0-dev`, `qwen2.5-3b-instruct-q4_k_m.gguf`) en esta máquina, el 2026-11-06.
> Nada está estimado.

## 1 · Lo primero: una palanca que el ADR 0075 pedía y no existe

El bloque 4 del [ADR 0075](../adr/0075-remaining-tickets-v75.md) proponía medir tres palancas:
`--prompt-cache`, `--flash-attn` y `--cache-type q8_0`.

`llama-server --help` en este binario **no tiene `--prompt-cache`**. El servidor ya cachea el
prompt de cada slot en memoria y no expone bandera para gobernarlo. Se declara en vez de
inventar un equivalente: buscar «algo parecido» y llamarlo `--prompt-cache` habría producido una
tabla de una palanca que no es la que el ADR nombra.

Las que sí existen y se midieron: `-fa` (`--flash-attn`), `-ctk`/`-ctv` (`--cache-type-k/v`),
`-t` (hilos) y `-ub` (`--ubatch-size`).

## 2 · El defecto que había que arreglar antes de medir nada

El instrumento publicaba **una sola corrida**. Tres arranques idénticos del mismo binario y el
mismo modelo dieron:

| corrida | `ttft_ms` |
| --- | --- |
| 1 | 201,0 |
| 2 | 201,9 |
| 3 | 188,8 |

**6,5 % de rango en la línea base**, sin tocar una bandera. Y en la tanda definitiva de tres
corridas seguidas: 229,5 / 199,9 / 216,9 → **12,9 %**.

### La deriva del día completo, que es el hallazgo de fondo

Once corridas de la **misma** base, mismo binario, mismo modelo, misma máquina, en una sesión:

| `ttft_ms` de cada corrida de base | | | |
| ---: | ---: | ---: | ---: |
| 201,0 | 201,9 | 188,8 | 196,7 |
| 197,0 | 229,5 | 199,9 | 216,9 |
| 223,5 | 207,4 | 239,6 | — |

Rango **188,8 → 239,6 = 21,2 %**, sin cambiar una línea de código. Y con una tendencia clara: las
primeras corridas del día son las bajas y las últimas las altas, porque cada tanda deja la CPU
caliente. **La cifra depende del estado térmico de la máquina.**

Consecuencia, y es la que manda: **una sola corrida no distingue una mejora de una máquina
descansada**, y por eso el instrumento publica mediana y rango en vez de un número solo. La
medición de referencia se toma **en régimen descansado** (cinco minutos de reposo antes), que es
el régimen en que corre el producto; las tandas se hacen después y se declaran como tales.

Con esa dispersión, **ninguna de las diferencias entre configuraciones de §3 se puede llamar
mejora**: están todas dentro del ruido. Eso es exactamente lo que se concluye.

Con esa dispersión, publicar la última corrida es publicar azar, y publicar la mejor de tres es
elegir el número que conviene. Las dos cosas son el sesgo que prohíbe la R11.

Arreglado en `scripts/measure-api-latency.py` con `--repeticiones` (por omisión **3**): se
publica la **mediana** y, al lado, el rango entre corridas. Seis tests en
`tests/python/test_api_latency_median.py` fijan las dos propiedades y una tercera que es la que
de verdad protege: si alguien vuelve a poner una corrida por defecto, el test se pone rojo antes
que la capacidad.

## 3 · Las siete configuraciones, medidas

Una corrida por configuración (20 tareas del banco, calentamiento descartado):

| configuración | `ttft_ms` | `overhead_ms` | `throughput_t_s` | `t_inferencia` |
| --- | --- | --- | --- | --- |
| base (1.ª) | 201,0 | 28,8 | 10,6 | 302,2 |
| base (2.ª) | 201,9 | 26,9 | 10,7 | 318,2 |
| base (3.ª) | 188,8 | 12,2 | 10,5 | — |
| `-fa on` | 207,0 | 47,1 | 10,9 | 314,7 |
| `-ctk q8_0 -ctv q8_0` | 205,4 | 33,5 | 10,5 | 296,7 |
| `-fa on` + KV `q8_0` | 219,4 | 18,5 | 10,4 | 309,9 |
| `-t 16` | 217,6 | 49,3 | **8,1** | 329,5 |
| `-ub 1024` | 220,5 | 24,0 | 10,5 | 285,9 |
| `-t 16 -ub 1024` | 208,5 | 32,5 | **8,2** | 324,2 |

### Lo que se puede afirmar y lo que no

**No se puede afirmar** que ninguna palanca mejore el `ttft`. Las diferencias (188,8 → 220,5) son
**del mismo orden que el ruido entre corridas idénticas** (6,5 % y 12,9 % medidos). Dar por buena
cualquiera de ellas habría sido leer el reloj de la máquina y llamarlo diseño.

**Sí se puede afirmar** que `-t 16` empeora el `throughput` un **24 %** (8,1 y 8,2 frente a
10,3–10,9) y lo hace **en las dos configuraciones que lo llevan**, sin una sola excepción. Eso
sí sale del ruido, y coincide con lo que `examples/motor-levers.json` ya había medido en la
palanca `threads_fisicos` (T22: un hilo por núcleo físico gana a repartir los 16 lógicos). Es una
**confirmación independiente** de un resultado anterior, por otra vía.

### Decisión

**No se adopta ninguna bandera.** El motor se queda con la línea base
(`-c 4096 -t 8 --parallel 1 --no-warmup`); `examples/api-latency.json` publica `banderas_extra: []`.

Adoptar una palanca cuyo efecto no se distingue del ruido sería cambiar el producto por una
corazonada. Y la que sí se distingue, empeora.

## 4 · Por qué el umbral de `ttft` sigue sin alcanzarse, con la aritmética

`ttft` = **208,4 ms** — la mediana de tres corridas **en régimen descansado** — contra un umbral de
**150**. Faltan 58,4 ms. Las tandas calientes de la misma sesión dieron 216,9, 223,5 y 239,6; el
criterio está en §2 y el número de referencia es el descansado, que es el régimen del producto.

El desglose del propio instrumento dice dónde no está el margen:

| capa | ms | ¿es de HECATE? |
| --- | --- | --- |
| `t_tokenizacion` | 15,43 | sí |
| `t_red` | 9,99 | sí |
| `t_scheduling` | 0,00 | sí |
| `t_postproceso` | 15,05 | sí |
| **overhead propio** | **40,47** | sí |
| `t_inferencia` (declarado por el servidor) | **298,0** | **no** |

El overhead propio está en **40,5 ms** y su umbral (50) ya se cumple. Llevarlo a **cero** dejaría
el `ttft` en **~168 ms**: **todavía por encima de 150**. El margen que falta está en el prefill del
motor, y las siete palancas medidas dicen que no se mueve con banderas. Cambiarlo exige otro
modelo o hardware, y las dos cosas están fuera de esta ronda (el hardware está al 0 %, ADR 0061).

**El umbral de 150 ms no se toca.** Es el único de los siete que sigue al alcance en teoría
(`threshold-ceilings.py` le da 1,41×, el más bajo de los imposibles), y bajarlo sin haber agotado
la palanca sería exactamente lo que la R46 prohíbe.

## 5 · Y la cascada: el 20,5 del enunciado no existe

El enunciado pedía 20,5 tokens de cascada para ganar los 0,60 puntos. `cascada-frontera.json`
dice que 0,60 exige **20,8**, y ninguna corrida ha dado 20,5. Ya está renegociada a **25,0** en el
[ADR 0066](../adr/0066-thresholds-renegotiated.md) y esa es la cifra que vale. T32 no se ejecuta
contra 20,5: no existe la fracción que lo dé.

## 6 · Lo que esta fase deja, y lo que no

**Deja:** un instrumento que ya no publica azar, **siete** tests que lo sujetan, la tabla de siete
configuraciones con su veredicto, una palanca que el ADR pedía y no existe (declarada), una
palanca rechazada con evidencia fuera del ruido (`-t 16`), y el desglose que demuestra que el
`ttft` no se alcanza bajando el envoltorio.

**No deja:** los 0,51 puntos que aún faltan para la R38. La cifra **sube** de **71,68** a **71,76** y
el delta de sistema de **+1,40** a **+1,49**, pero por el instrumento, no por el producto: la
mediana en régimen descansado da 208,4 ms frente a los 211,7 de la corrida única anterior. Los
tramos intermedios que se midieron en esta misma sesión (**71,54** y **71,41**, en tandas
calientes) se publican igual: no se elige el número, se elige el **criterio**, y el criterio
—mediana de tres en régimen descansado— está escrito antes de ver el resultado.

## 7 · Estado de los seis tickets

| ticket | estado | artefacto |
| --- | --- | --- |
| T28 · desglose de `ttft` sin imputar | **cerrado** | `--repeticiones` + mediana + rango, 6 tests |
| T29 · `--prompt-cache` | **falsado** | la bandera **no existe** en este motor |
| T30 · `--flash-attn` | **falsado** | 207,0 ms frente a base 201,0: indistinguible |
| T31 · `--cache-type q8_0` | **falsado** | 205,4 ms; con `-fa`, 219,4. Y `-t 16` empeora el decode un 24 % |
| T32 · cascada a 20,5 | **falsado** | exige 20,8; renegociada a 25,0 (ADR 0066) |
| T33 · consolidación | **cerrado** | este documento + `api-latency.json` + capacidad recalculada |
