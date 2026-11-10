# P2 · el contraste de latencia, y la trampa que casi lo falsa al revés (T33)

> **Artefacto de T33.** Predicción escrita en `docs/operations/prompt90-baseline.md` (commit
> `6bed948`), antes de medir.
>
> Comando: `.venv/Scripts/python.exe scripts/measure-latencia-v90.py`
> Artefactos: `examples/latencia-v90.json`, `latencia-pool6-v90.json`, `latencia-pool2-v90.json`

## 1 · La hipótesis, tal como se escribió

> **P2.** La latencia medida con 5 repeticiones da **p50 ≤ 2 400 ms**.

| campo | valor escrito antes de medir |
| --- | --- |
| magnitud | `p50` de 40 tareas, 5 repeticiones intercaladas, `--warmup 3` |
| valor de partida | **2 859,1 ms** (`policies-ab-v39.json`, de la `v3.6.0`, «NO repetida») |
| predicción | **≤ 2 400 ms** |
| criterio de falsación | **≥ 2 859 ms** → no se movió |

## 2 · Lo primero que hubo que corregir: el protocolo

El artefacto que alimenta el ítem declara `p50_ms` **sin decir cuántos tokens se generaron**. Y eso no
es un detalle: **la latencia de una generación depende de cuántos tokens produce**. Medir con
`max_tokens = 96` y comparar contra un `p50` de ~24 tokens es comparar cuatro veces más trabajo con
uno.

El volcado `emergence-raw-v2.json` sí guarda las dos columnas, así que la comparación honesta se puede
hacer **en la misma unidad**:

| | volcado (`v3.6.0`) | medición de esta ronda |
| --- | ---: | ---: |
| tareas | 40 (las mismas) | 40 (las mismas) |
| `p50` | **2 970,4 ms** | **9 717,2 ms** (mediana de 5 pasadas) |
| tokens por tarea | **23,73** | **91,72** |
| **coste por token** | **125,20 ms/token** | **105,94 ms/token** |

**Por token, la medición de hoy es un 15,4 % MÁS RÁPIDA** (`105,94 / 125,20 = 0,8462`). El `p50` es más
alto porque genera 3,9× más tokens, no porque el motor vaya peor.

> Si se hubiera comparado `9 717` contra `2 970` sin mirar los tokens, P2 se habría declarado falsada
> con la conclusión **contraria a la verdad**: «hemos empeorado 3,3×» cuando el motor ha mejorado un
> 15,4 % por token. Es exactamente la trampa que §8 del prompt avisa —*mezclar unidades*— y por eso el
> script publica `tokens_medios_por_tarea` y `ms_por_token` en **cada** configuración.

## 2-bis · El rango, que es lo que hace la medición utilizable

R139 pide la mediana **y el rango**, porque el ADR 0097 midió un 21,2 % de rango en once corridas
idénticas —una sola corrida publica el estado térmico—. Con 5 repeticiones intercaladas y `--warmup 3`:

| | `pool6_actual` | `pool2_llama` |
| --- | ---: | ---: |
| corridas (`p50` de cada pasada) | 9 545,2 · 9 419,6 · 9 881,4 · 9 717,2 · 9 784,8 | 8 553,3 · 8 657,3 · 8 659,8 · 8 282,6 · 8 631,2 |
| **mediana** | **9 717,2 ms** | **8 631,2 ms** |
| **rango** | **4,75 %** | **4,37 %** |
| **Δ mínima detectable** | **461,8 ms** | **377,2 ms** |

**El rango es del 4,75 %, no del 21,2 %.** Intercalar las configuraciones (R3) y calentar (R47) eliminó
la mayor parte del ruido térmico que el ADR 0097 sufrió. Con Δ mínima de 462 ms, una diferencia de
**6 858 ms es medible diez veces por encima del umbral**.

**Y el pool de 2 sí mejora la latencia**: 8 631 ms frente a 9 717, un **11,2 %** menos, muy por encima
de su Δ mínima (377 ms). Pero **empeora el coste por token** (117,35 frente a 105,94): entrega menos
tokens y el motor aprovecha peor el viaje.

## 2-ter · Un valor atípico que la mediana absorbió

La repetición 5 de `pool6_actual` tiene un `max` de **539 761 ms** — un atasco de la máquina de nueve
minutos, probablemente el compresor o el indexador de Windows. Su `p50` fue **9 784,8 ms**, en línea con
las otras cuatro.

**Esto es exactamente por lo que R139 pide mediana y no media.** Con media, ese solo valor habría
movido el resultado 100 s. Con mediana no entra. Y no se descarta la pasada: se publica el `max` para
que se vea que el ruido existió y que el estadístico lo absorbió.

## 3 · Por qué la referencia tiene que ser 2 970 y no 2 859

El `2 859,1` publicado es la mediana de **las 140 tareas**. La medición usa **las 40 primeras**
(`matematicas` 20 + `codigo` 20), y sobre esas 40 el volcado da **2 970,4**. Son 111 ms de diferencia
que no son ruido: son el denominador.

| referencia | valor | ¿se usa? |
| --- | ---: | --- |
| `p50` de las 140 tareas (lo publicado) | 2 859,1 | no, es otro denominador |
| **`p50` de las 40 medidas** | **2 970,4** | **sí** |
| `p50` por categoría | 870,6 (matem.) – 7 756,8 (depur.) | contexto: el banco no es homogéneo |

## 4 · El veredicto, en las dos unidades

**En milisegundos** (`p50`): **9 717,2 ms** frente a 2 859,1 declarados y 2 970,4 en el mismo
denominador. La diferencia es **−6 858 ms**, **medible** (14,9× la Δ mínima de 461,8 ms) y en la
dirección **mala**, así que **el ítem baja**: `estado_por_meta(9717,2, 1430) = 0,1472`, frente a
0,5002 de hoy. Son **−2,12 puntos** de capacidad.

**En ms/token**, que sí es comparable: **105,94 frente a 125,20**, una mejora del **15,4 %**.

| lectura | veredicto |
| --- | --- |
| ¿P2 se cumple? **p50 ≤ 2 400 ms** | **no** |
| ¿el motor es más lento por token? | **no**: es un 15,4 % más rápido |
| ¿se mueve el ítem? | **sí, y baja**: 0,5002 → **0,1472** (−2,12 puntos) |

**El ítem baja aunque el motor mejore**, y eso no es una contradicción: el ítem mide **milisegundos de
una generación**, no eficiencia del motor. El sistema pide 4× más tokens que la `v3.6.0`, y el ítem
cobra ese trabajo extra. Es coherente con su definición y es la primera vez que se mide con el mismo
protocolo que el artefacto retirado.

## 4-bis · El defecto del instrumento que esta medición encontró

La primera corrida escribió `medible: false` y **dejó el `p50` en 2 859,1** teniendo delante una
diferencia de −6 858 ms. El motivo: la comprobación era `medible = diferencia >= delta_minima`, y con
una diferencia **negativa y grande** eso da `False`.

R139.4 dice *«no se afirma una MEJORA por debajo de la Δ mínima»*. Su motivo es no atribuir al sistema
una diferencia que el ruido térmico puede producir. Ese motivo **no aplica a un empeoramiento grande**:
no publicarlo no es prudencia, es **esconder la bajada**, y R11 obliga a publicarla.

| comprobación | con `diferencia >= delta` | con `abs(diferencia) >= delta` |
| --- | --- | --- |
| diferencia de −6 858 ms | `no medible` → `p50` sigue en 2 859 | **`empeora`, medible** → `p50` 9 717 |

Corregido en `_decidir_si_es_medible`, con el caso escrito en su docstring. **Un control que solo
sabe callar en una dirección no es un control: es un filtro que deja pasar lo que conviene.**

## 5 · Lo que esto significa para la ruta D

La ruta D del prompt contaba **+3,00 puntos** si el `p50` bajaba de 2 859 a 1 430. **No baja: sube a
9 717**, y la ruta D **no solo no aporta: cuesta 2,12 puntos**. El objetivo estaba expresado en una
unidad que el sistema no controlaba, y medirlo de verdad lo demuestra.

Lo que **sí** se puede afirmar con la medición hecha:

- el motor rinde **105,94 ms/token** frente a 125,20 del artefacto retirado: **mejor**;
- el `p50` con el presupuesto de tokens del volcado (~24) sería **2 543 ms**, no 9 717;
- el `max_tokens = 96` del arnés genera **91,72 tokens por tarea** porque el modelo llena el tope.

**Es decir: el ítem mide cuántos tokens se piden, no cuánto tarda el motor.** Con `max_tokens` libre,
un modelo verborrágico empeora el ítem aunque sea más eficiente. Eso no se arregla cambiando el arnés
—sería elegir el protocolo después de ver el resultado— sino **declarándolo**, que es lo que hace este
documento.

## 6 · Lo que NO se hace

- **No se cambia el `max_tokens`** para que el número salga bonito: sería elegir el protocolo después
  de ver el resultado.
- **No se cambia la meta** `META_P50_MS = 1430`.
- **No se declara `no medible`**: la diferencia es 14,9× la Δ mínima.
- **No se descarta la pasada del atasco de 539 761 ms**: se publica el `max` y la mediana lo absorbe.
- **No se declara artefacto.** El motor está mejor; el ítem mide otra cosa y lo dice con su cifra.

## 7 · Reproducirlo

```bash
.venv/Scripts/python.exe scripts/measure-latencia-v90.py
```

430 generaciones declaradas (R124), **74 min reales** (el estimado era 23; el error se publica en
`presupuesto-generacion-v90.md`). El script escribe los tres artefactos y la
referencia del volcado **calculada sobre las mismas 40 tareas**, no copiada del publicado.
