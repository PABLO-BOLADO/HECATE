# Acta de la fase 3 · latencia y tokens, con rango (T29–T38)

- **Ronda**: 90
- **Fase**: 3 de 8
- **Tickets**: 10 (T29–T38), todos `cerrado`
- **Estimado**: 9 h · **Real**: 3,0 h (de ellas **1 h 14 min** de medición en reloj)
- **Generaciones nuevas**: **430** (declaradas en T29, ejecutadas: 400 de medida + 30 de calentamiento)

## Lo que se hizo

Medir los dos ítems que faltaban del fichero retirado, con el protocolo que R139 exige: **5
repeticiones intercaladas**, `--warmup 3`, **mediana y rango**, y **Δ mínima detectable** calculada.

## Los artefactos

| ticket | estado | artefacto | qué es |
| --- | --- | --- | --- |
| **T29** · el presupuesto declarado | `cerrado` | [`presupuesto-generacion-v90.md`](presupuesto-generacion-v90.md) | 430 generaciones, con el estimado corregido después de medirlo |
| **T30** · el arnés de latencia | `cerrado` | [`measure-latencia-v90.py`](../../scripts/measure-latencia-v90.py) | 5 repeticiones, warmup, mediana, rango, Δ mínima y tokens |
| **T31** · la latencia de lo que corre hoy | `cerrado` | [`latencia-pool6-v90.json`](../../examples/latencia-pool6-v90.json) | mediana **9 717,2 ms**, rango **4,75 %** |
| **T32** · la latencia del pool de 2 | `cerrado` | [`latencia-pool2-v90.json`](../../examples/latencia-pool2-v90.json) | mediana **8 631,2 ms**, rango **4,37 %** |
| **T33** · contraste de P2 | `cerrado` | [`contraste-p2-v90.md`](contraste-p2-v90.md) | **P2 falsada**, y el motor es más rápido por token |
| **T34** · los tokens, en la unidad del ítem | `cerrado` | [`unidad-de-tokens-v90.md`](unidad-de-tokens-v90.md) | la identidad `2 829 + 5 786 = 8 615` |
| **T35** · los tokens del pool de 2 | `cerrado` | [`tokens-pool2-v90.json`](../../examples/tokens-pool2-v90.json) | 30,48 tokens/tarea entregados |
| **T36** · contraste de P3 | `cerrado` | [`contraste-p3-v90.md`](contraste-p3-v90.md) | **P3 falsada**: estado 0,4921 frente a ≥0,90 |
| **T37** · el artefacto agregado | `cerrado` | [`latencia-v90.json`](../../examples/latencia-v90.json) | las dos configuraciones y la referencia del volcado |
| **T38** · consolidar | `cerrado` | [`fase-3-closures-v90.md`](fase-3-closures-v90.md) | este acta |

## Los resultados que deciden, y ninguno es el que el enunciado esperaba

### P3 FALSADA: el pool de 2 no abarata la respuesta

| política de entrega | tokens/tarea | estado del ítem |
| --- | ---: | ---: |
| hoy (`qwen2.5-3b` constante) | 20,21 | 0,7423 |
| pool de 2, entregar la ganadora | 37,62 | 0,3987 |
| pool de 2, la más barata si empatan | **30,48** | **0,4921** |

Predicción ≥0,90, falsación <0,80. Medido **0,4921**: no roza ninguno. La causa es que la ganadora con
el juez vigente es `llama-3.2-3b`, que gasta **el doble** de tokens. **El pool mejora *qué* se entrega,
no *cuánto* cuesta entregarlo.**

### P2 FALSADA, y con la conclusión contraria a la que parecía

| | volcado (`v3.6.0`) | medido hoy |
| --- | ---: | ---: |
| `p50` sobre las mismas 40 tareas | **2 970,4 ms** | **9 717,2 ms** |
| tokens por tarea | 23,73 | 91,72 |
| **ms/token** | **125,20** | **105,94** |

En milisegundos el ítem **baja**: 0,5002 → **0,1472**, que son **−2,12 puntos**. En ms/token el motor
es **un 15,4 % más rápido**.

**Comparar 9 717 contra 2 970 sin mirar los tokens habría dicho «hemos empeorado 3,3×» cuando el motor
ha mejorado un 15,4 %.** Es la trampa de mezclar unidades que §8 del enunciado avisa, y en esta fase
estaba a un descuido de distancia.

### El rango del 4,75 % no es el 21,2 % del ADR 0097

| | `pool6_actual` | `pool2_llama` |
| --- | ---: | ---: |
| mediana | 9 717,2 ms | **8 631,2 ms** |
| rango | **4,75 %** | **4,37 %** |
| Δ mínima detectable | **461,8 ms** | 377,2 ms |

Intercalar (R3) y calentar (R47) eliminaron casi todo el ruido térmico que el ADR 0097 sufrió. Con Δ
mínima de 462 ms, **una diferencia de 6 858 ms es medible 14,9 veces por encima del umbral**.

**Y el pool de 2 sí mejora la latencia: un 11,2 % menos** (8 631 frente a 9 717), muy por encima de su
Δ mínima. Pero **empeora el coste por token** (117,35 frente a 105,94): entrega menos tokens y el motor
aprovecha peor el viaje.

## Un valor atípico que la mediana absorbió

La repetición 5 de `pool6_actual` tiene un `max` de **539 761 ms** — un atasco de nueve minutos de la
máquina. Su `p50` fue 9 784,8 ms, en línea con las otras cuatro.

**Con media, ese solo valor habría movido el resultado 100 s. Con mediana no entra.** Es literalmente
el motivo por el que R139 pide mediana y no media. La pasada **no se descarta**: se publica el `max`
para que se vea que el ruido existió y que el estadístico lo absorbió.

## El defecto del instrumento que esta fase encontró en sí misma

La primera corrida escribió `medible: false` y **dejó el `p50` en 2 859,1** con una diferencia de
−6 858 ms delante. La comprobación era `medible = diferencia >= delta_minima`, y con una diferencia
negativa y grande eso da `False`.

R139.4 dice *«no se afirma una MEJORA por debajo de la Δ mínima»*. Su motivo es no atribuir al sistema
lo que el ruido térmico puede producir, y **ese motivo no aplica a un empeoramiento grande**: no
publicarlo no es prudencia, es esconder la bajada, y R11 obliga a publicarla.

| comprobación | con `diferencia >= delta` | con `abs(diferencia) >= delta` |
| --- | --- | --- |
| diferencia de −6 858 ms | `no medible` → `p50` sigue en 2 859 | **`empeora`, medible** → 9 717 |

Corregido en `_decidir_si_es_medible`, con el caso en su docstring. **Un control que solo sabe callar
en una dirección no es un control: es un filtro que deja pasar lo que conviene.**

## La identidad que decidió la unidad de tokens (T34)

El enunciado contaba comparar `pool_de_dos.tokens` (61,54/tarea) con los 20,21 de la constante. **No
son la misma magnitud**, y la prueba es aritmética exacta:

```
2 829 (qwen2.5-3b) + 5 786 (llama-3.2-3b) = 8 615 = pool_de_dos.tokens
suma de las seis células                 = 33 854 = pool_completo.tokens
```

Contar **todas** las respuestas, incluidas las descartadas, es la firma de «gasto de decidir». El script
**verifica la pareja antes de medir** y aborta si no cuadra, porque medir sobre la pareja equivocada
daría un número con la forma correcta y el contenido de otra cosa.

## El presupuesto, con su error publicado (R60)

| | estimado | real | error |
| --- | ---: | ---: | --- |
| generaciones | 430 | 430 | ✔ |
| minutos | 23 | **74** | **×3,2** |

El estimado salió de **10,7 tok/s** de un artefacto de la ronda 88. Medido en esta máquina: **9 s por
generación**, 94 ms/token. El número estaba en un fichero y **no describía este hardware**.

**El conteo de generaciones —lo que R124 regula— era exacto.** Lo que estaba mal era el tiempo, y por
eso R124 pide generaciones y no minutos.

Costó una corrida: se mató una medición que parecía colgada a los 20 min y no lo estaba, porque el
`stdout` estaba tamponado y «sin salida» y «colgado» se parecían. Arreglado con `PYTHONUNBUFFERED=1`.

## Lo que la fase NO hace

- **No cambia `max_tokens`** para que el `p50` salga bonito: sería elegir el protocolo después de ver
  el resultado.
- **No cambia `META_P50_MS = 1430` ni `META_TOKENS = 15,0`.**
- **No descarta la pasada del atasco.** Se publica el `max` y la mediana lo absorbe.
- **No declara `no medible` donde sí es medible.** La diferencia es 14,9× la Δ mínima.
- **No adopta el pool de 2** porque mejora la latencia un 11,2 %: empeora tokens y calidad, y el neto
  está en `contraste-p3-v90.md`.

## La cuenta de la ronda, después de esta fase

| predicción | qué prometía | medido | puntos |
| --- | --- | ---: | ---: |
| **P1** | la nota sube a ≥ 0,62 | 0,5265 | **−0,152** |
| **P2** | `p50 ≤ 2 400 ms` | 9 717,2 | **−2,118** |
| **P3** | tokens a estado ≥ 0,90 | 0,4921 | **−0,752** |

**Las tres predicciones que el enunciado daba por buenas valen, juntas, −3,02 puntos** si se adoptan
los valores re-medidos. La ruta A del prompt se apoyaba en que re-medir subiría la cifra; re-medir con
el instrumento correcto da menos, porque el instrumento anterior estaba **inflando** tres ítems a la vez.

**Y aquí se miden, no se cobran.** La fórmula sigue leyendo `examples/policies-ab-v39.json`, que no se
ha tocado: `latencia_p50` sigue en **0,500**, `tokens_por_tarea` en **0,743** y `calidad_del_banco` en
**0,565** dentro de la cuenta. **La cifra no baja en esta fase**; lo que se gana es saber cuánto vale la
corrección, y ese precio queda escrito en `V90-1`. Cobrarla exige declarar el cambio de instrumento sin
reabrir el ADR 0097 (R14) y rompe la comparabilidad a mitad de ronda.

**Es el resultado más importante de la ronda y va en contra de su premisa.** Que se haya podido medir y
publicar es lo que la ronda 90 aporta: ahora se sabe cuánto miente la cifra y se dice, aunque no se
cobre todavía.

## La puerta

`scripts/measure-latencia-v90.py` **no añade paso a `verify.sh`**: arranca procesos y mide, y un paso
que hiciera eso en cada corrida de la puerta añadiría 67 minutos sin comprobar nada nuevo (R1). Su
artefacto lo lee `--solo-latencia-rango`, que sí comprueba la forma del artefacto.

Preflight al cerrar: **7,3 s**, seis comprobaciones en verde.
