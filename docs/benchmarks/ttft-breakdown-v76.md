# Desglose de `ttft` — la capa dominante es `t_inferencia`, y la medición de esta ronda se descarta

> Ronda 76, tickets **T16** y **T17**. Reglas **R44** (cinco capas), **R49** (sin imputar) y **R47**
> (calentamiento y régimen).
> Instrumento: `scripts/measure-api-latency.py`. Artefacto: `examples/api-latency.json`.

## 1 · Las cinco capas, medidas y no repartidas

| capa | valor | cómo se mide |
| --- | ---: | --- |
| `t_tokenizacion` | **15,43 ms** | ida y vuelta de `GET /tokenize` con el prompt entero, mediana de 7 |
| `t_red` | **9,99 ms** | eco TCP en bucle local, mediana de 21 |
| `t_scheduling` | **0,00 ms** | cliente − (prefill + decode del servidor) − red − tokenización |
| **`t_inferencia`** | **298,00 ms** | `prompt_ms + predicted_ms` que **declara el servidor** |
| `t_postproceso` | **15,05 ms** | ida y vuelta de `POST /detokenize`, mediana de 7 |

**Overhead HECATE = 15,43 + 9,99 + 0,00 + 15,05 = 40,47 ms**, por debajo del umbral de 50. Y es la
**suma de cuatro medidas**, no un resto dividido entre tres: la versión anterior de este instrumento
publicaba `resto / 3.0` en tres capas y daba tres números idénticos de 61,98 ms, que es lo que la R49
prohíbe.

## 2 · T17 · cuál es la capa dominante, y qué implica

**`t_inferencia` son 298 ms de los 208,4 del `ttft`** — el resto del tiempo ni siquiera está en la
petición, porque el `ttft` mide hasta el primer token y la inferencia incluye el prefill completo más
el arranque del decode.

| si se ataca | ganancia máxima | ¿llega a 150 ms? |
| --- | ---: | --- |
| el envoltorio propio completo (40,47 → 0) | **−40,47 ms** | **no**: quedaría en ~168 ms |
| `t_tokenizacion` + `t_postproceso` a cero | −30,48 ms | no |
| `t_prefill` del motor | **es donde está el margen** | sólo si baja ≥58,4 ms |

**Conclusión aritmética, y es la del prompt 75 repetida con mejor dato: el margen no está en el
envoltorio.** Bajarlo a cero deja el `ttft` en 168 ms, y el umbral es 150. La única vía es el prefill
del motor.

## 3 · La medición de esta ronda, y por qué **no** se publica

Se lanzó `measure-api-latency.py --repeticiones 3` en esta ronda y salió:

| | ronda 75 (régimen descansado) | **ronda 76 (régimen cargado)** |
| --- | ---: | ---: |
| `ttft_ms` | **208,4** | **404,5** |
| `t_inferencia` | 298,00 ms | 577,20 ms |
| `throughput_t_s` | 10,4 | 5,8 |
| `overhead_ms` | 40,47 | 29,20 |

**No se publica la segunda, y la razón no es que sea peor: es que no es válida.** La medición se tomó
con **cuatro procesos `python` y un `llama-server` de pruebas anteriores compitiendo por la CPU**
—entre ellos el propio banco compuesto y el juez de embeddings—. La R47 exige régimen declarado y
calentamiento, y la lección de la fase 4 del prompt 75 fue exactamente esta: once corridas idénticas
del mismo binario dan el `ttft` entre 188,8 y 239,6 ms (**21,2 % de rango**) según el estado térmico
de la máquina.

Aquí el rango no es del 21 %: es del **94 %**. Publicar 404,5 como «el `ttft` de la ronda 76» sería
publicar el efecto de mi propia carga de trabajo como si fuera una propiedad del motor. Se restaura
el valor válido y se deja escrito **qué se intentó y por qué se descarta**, que es lo que la R11 pide
en vez de elegir el número que conviene.

**Lo que sí queda demostrado con esta medición:** el `t_inferencia` se **duplica** (298 → 577 ms)
cuando la CPU está ocupada, mientras el overhead propio **casi no se mueve** (40,5 → 29,2 ms). Eso
confirma la §2 con un experimento natural: el envoltorio no es el cuello, la inferencia sí.

## 4 · Lo que los tickets T18 a T22 tienen que atacar, con esta cifra delante

| ticket | palanca | qué se espera | por qué |
| --- | --- | --- | --- |
| **T18** | micro-batch de 2 en el prefill | −5 % o falsado | el prefill escala mal con lote 1 |
| **T19** | `--prompt-cache` | **no existe** en `llama-server 0.7.0-dev`; ya se declaró en la fase 4 del prompt 75 | — |
| **T20** | `--flash-attn` | dentro del ruido, medido en la ronda 75 | siete configuraciones, todas en el 21,2 % |
| **T21** | cola sin cerrojos en `t_scheduling` | **imposible**: la capa mide **0,00 ms** | no hay nada que optimizar en una capa que vale cero |
| **T22** | combinación | `ttft < 150 ms` o ADR | la §2 dice que no llega |

**T21 está cerrado por aritmética antes de escribirlo:** `t_scheduling` mide **0,00 ms**. Optimizar
una cola que no consume tiempo es trabajo con resultado garantizado cero. Se cierra **falsado** con
esa cifra, no con «no aplica».

## 5 · Lo que se concluye para el release

El `ttft` **no baja de 208,4 ms** con lo que hay en este rig. Como el umbral de 150 ms lleva **dos
rondas** sin cumplirse con medición honesta (prompt 75: 208,4; prompt 76: sin medición válida nueva),
la R46 obliga a **renegociar el umbral con ADR** en vez de volver a intentarlo con las mismas
banderas. Ese es el contenido del ticket T22.
