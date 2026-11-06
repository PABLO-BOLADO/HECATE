# Desglose de `ttft` de la ronda 77 — **el umbral de 210 no se cumple**

- **Regla:** R39 (seis números), R44 (cinco capas), R47 (calentamiento).
- **Reproducir:** `python scripts/measure-api-latency.py --repeticiones 3`
- **Registro:** `examples/api-latency.json`

## 1 · Los seis números, con su umbral

| número | valor | umbral | ¿cumple? |
| --- | --- | --- | --- |
| **`ttft_ms`** | **222,8** | **210,0** (ADR 0083) | **NO** |
| `e2e_100_ms` | 9 963,4 | 11 000,0 | sí |
| `e2e_500_ms` | 51 725,0 | 56 000,0 | sí |
| **`overhead_ms`** | **33,23** | 50,0 | **sí**, y bajo |
| `throughput_t_s` | 9,7 | 40,0 | no (inalcanzable, ADR 0062) |
| **`streaming_first_ms`** | **222,8** | 200,0 | **NO** |

**El `ttft` sube a 222,8 ms y el umbral renegociado en la ronda 76 era 210.** El incumplimiento se
publica con la cifra y sin calificarlo de otra cosa.

## 2 · Las tres corridas, para que el lector juzgue el ruido

| corrida | `ttft_ms` | `overhead_ms` | `throughput` |
| --- | --- | --- | --- |
| 1 | 231,8 | 18,39 | 9,7 |
| 2 | 222,8 | 47,42 | 10,0 |
| 3 | 220,7 | 33,39 | 9,3 |
| **mediana** | **222,8** | **33,23** | **9,7** |
| **rango** | **4,79 %** | 61,22 % | 7,0 % |

**El rango del `ttft` es 4,79 %, muy por debajo del 21,2 %** que la ronda 76 midió entre tandas
idénticas. Eso significa que **este 222,8 no es el estado térmico de un momento: es lo que la máquina
da hoy en tres corridas consecutivas y coherentes.**

**Y a la vez**: la diferencia con los 208,4 de la ronda 76 es **+6,9 %**, que **está dentro de ese
21,2 % de variación entre tandas**. Las dos lecturas son ciertas y se publican juntas:

1. `ttft` = 222,8 ms **incumple** el umbral de 210.
2. La diferencia con la ronda anterior **no es una regresión demostrable**, porque es menor que la
   variación entre tandas del propio rig.

**Lo que no se puede escribir** es «el `ttft` empeoró» como si fuera un cambio del sistema, ni
«estamos dentro del umbral» como si la cifra fuera 208. **La cifra de hoy es 222,8 y el umbral es
210.**

## 3 · Las cinco capas (R44)

| capa | valor | cómo se mide |
| --- | --- | --- |
| `t_tokenizacion` | 16,07 ms | `GET /tokenize`, mediana de 7 |
| `t_red` | 0,80 ms | eco TCP local, mediana de 21 |
| `t_scheduling` | **0,00 ms** | residuo que el cliente ve por encima del servidor |
| **`t_inferencia`** | **344,50 ms** | `prompt_ms + predicted_ms` **declarados por el servidor** |
| `t_postproceso` | 16,36 ms | `POST /detokenize`, mediana de 7 |
| **Overhead HECATE** | **33,23 ms** | tokenización + scheduling + red + postproceso |

**La inferencia es el 94 % del coste total** y es lo único que manda. El envoltorio propio —lo que
HECATE añade— es **33,23 ms**, que es el 15 % del `ttft`. **Aunque el envoltorio fuera cero, el
`ttft` sería 189,6 ms**, todavía por encima de los 150 originales y por debajo de los 210.

**`t_scheduling` mide 0,00 ms y se publica como 0,00**, no se reparte entre las otras capas. La
ronda 73 retiró el reparto `resto / N` precisamente porque producía tres números idénticos de 61,98
ms que parecían mediciones.

## 4 · Por qué no se ataca con palancas en esta ronda

**Porque el instrumento no tiene resolución.** Ver `ttft-palancas-v77.md`: el rig varía **21,2 %**
entre corridas idénticas y las palancas mueven menos del 5 %. Una palanca del 5 % es indistinguible
del estado de la máquina.

**Y hay una comprobación que lo hace explícito:** en esta misma tanda, `overhead_ms` da **18,39 /
47,42 / 33,39** —un rango del **61,22 %**— mientras `ttft` da 4,79 %. **El envoltorio propio, que
debería ser lo más estable, es lo que más varía**, porque son 33 ms medidos con picos de sistema. Eso
acota la resolución del instrumento a decenas de milisegundos.

## 5 · Consecuencia sobre la capacidad

**La capacidad baja de 75,97 % a 75,52 %** (−0,45) porque el ítem `ttft_p50` (peso 0,05) deja de
valer 1,000 al incumplirse su umbral.

**Esa bajada se publica tal cual.** Es el segundo release consecutivo en que una cifra baja por una
medición honesta, y el primero en que la capacidad baja en vez de subir menos de lo pedido. La R11 lo
exige: «si una métrica baja, se publica la bajada».

## 6 · Qué haría falta para volver a cumplir

| camino | coste | por qué no se hace ahora |
| --- | --- | --- |
| **más reposo antes de medir** (la nota del ADR 0083 pide 5 min) | S | la tanda ya fue coherente (4,79 %); repetirla solo buscaría una cifra mejor, que es lo que la R47 prohíbe |
| **renegociar el umbral otra vez** | — | el ADR 0083 lo renegoció **en la ronda anterior**; volver a subirlo tras una sola medición sería mover el listón cada vez que molesta |
| **cambiar el motor o el modelo** | L | cambiaría el techo de todos los números, no solo este |

**La decisión correcta es dejarlo publicado y volver a medir en la ronda 78 con el mismo
procedimiento.** Si entonces sigue por encima de 210, el umbral del ADR 0083 se renegocia **con dos
mediciones consecutivas**, que es lo que la R46 pide.
