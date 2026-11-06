# El instrumento de latencia: qué mide, qué no, y la cifra que los separa

- **Fecha:** 2026-11-06
- **Regla:** R70 · [ADR 0095](../../adr/0095-latency-instrument.md) · [ADR 0097](../../adr/0097-latency-resolution-ceiling.md)
- **Reproducir:** `python scripts/measure-api-latency.py --repeticiones 10`
- **Artefacto:** [`examples/api-latency.json`](../../../examples/api-latency.json)

## 1 · El piso de ruido, medido con diez corridas idénticas

Diez arranques del mismo motor, el mismo binario, las mismas tareas, **un proceso por corrida** y
sin nada más corriendo en la máquina.

| corrida | `ttft_ms` | `overhead_ms` | `e2e_100_ms` | `throughput_t_s` |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 233,5 | 29,06 | — | — |
| 2 | 217,6 | 31,19 | — | — |
| 3 | **211,1** | 29,33 | — | — |
| 4 | 237,1 | 30,11 | — | — |
| 5 | 239,7 | 28,65 | — | — |
| 6 | 224,1 | 33,05 | — | — |
| 7 | 215,5 | 32,27 | — | — |
| 8 | 243,9 | 46,26 | — | — |
| 9 | 243,9 | 40,74 | — | — |
| 10 | 213,2 | 47,06 | — | — |
| **mediana** | **226,15** | **35,94** | 10 439,1 | 9,4 |
| **rango** | **13,45 %** | **39,12 %** | 14,10 % | **82,83 %** |

Los valores completos de cada número y cada corrida están en el artefacto; la tabla de arriba
reproduce la columna que hace falta para el argumento.

## 2 · Las cinco fuentes de ruido, una por una

| fuente | qué se hizo | qué se midió |
| --- | --- | --- |
| **arranque en frío** | `calentar()` antes de medir, en cada corrida | sin él, la primera corrida sale hasta un **45 %** peor y mide el caché de página, no la latencia |
| **contención de CPU** | un proceso por corrida, sin paralelismo | el `overhead_ms` varía **39,12 %**: es el número menos estable de los seis |
| **caché de pesos del SO** | el motor se reinicia en cada corrida | las corridas 1-2 no son sistemáticamente peores que 3-10, así que no se descarta ninguna |
| **térmica** | se mira la deriva dentro de la tanda | **no hay deriva monótona**: los valores suben y bajan, así que la mediana es válida |
| **el propio arnés** | se mide aparte y se publica el residuo | `t_tokenizacion` 15,41 ms + `t_postprocesado` 14,70 ms = **30,11 ms** de los 35,94 |

**La quinta es la incómoda:** de los 35,94 ms de envoltorio, **30,11 son dos llamadas HTTP propias**
(`GET /tokenize` y `POST /detokenize`). El envoltorio de HECATE, en el camino de la petición, es
esencialmente eso.

## 3 · El techo de resolución

$$\Delta_{\min} = \text{rango} \times \text{mediana} = 0{,}1345 \times 226{,}15\ \text{ms} = \mathbf{30{,}4\ \text{ms}}$$

**Cualquier mejora de velocidad menor que ~30 ms es indistinguible de cero con este instrumento.**

La distancia al techo estructural del ADR 0083 (`~168 ms` con el envoltorio a cero) es de
**58,15 ms**, un **25,7 %**: **está por encima del piso y por tanto es certificable**, pero solo
midiendo con este mismo protocolo. Quitar solo el envoltorio completo son 35,94 ms (**15,9 %**), que
está **2,5 puntos por encima** del piso: certificable y al límite.

## 4 · Lo que sí es señal

**Las diez corridas superan los 210 ms.** Mínimo **211,1**, máximo 243,9.

De ahí salen dos afirmaciones distintas que hay que separar:

1. **El incumplimiento del umbral es real.** No es un valor que oscile alrededor de 210; **nunca
   baja**. Diez de diez por encima.
2. **La magnitud del incumplimiento no es fiable.** 226,15 contra 210 son 16,15 ms, y el instrumento
   resuelve 30,4. El ítem `ttft_p50` resta puntos por una diferencia que su propio instrumento no
   distingue de cero.

Y una tercera, sobre la ronda anterior: **222,8 → 226,1 es +1,5 %, muy por debajo del piso**. No es
una regresión y no se publica como tal. La ronda 77 hizo bien en no declararla.

## 5 · El caso patológico

| número | rango | mínimo | máximo |
| --- | ---: | ---: | ---: |
| `e2e_500_ms` | **83,23 %** | 50 382,8 ms | **300 392,6 ms** |
| `throughput_t_s` | **82,83 %** | **1,7 tok/s** | 9,9 tok/s |

Una de las diez corridas tardó **300 segundos** y cayó a **1,7 tok/s**; las otras nueve están entre
50 y 53 s. La mediana de diez lo absorbe (53 215,4 ms, 9,4 tok/s, ambos dentro de las nueve buenas),
**y aun así se publica**: un instrumento con dos números al 83 % de rango tiene un problema que hay
que ver, y quien lea el artefacto sin este párrafo creerá que los rangos son todos del 13 %.

## 6 · Qué no se puede medir aquí, y por qué

| lo que se quería medir | por qué no se puede |
| --- | --- |
| una palanca de 10 ms | por debajo de la Δ mínima de 30,4 ms |
| el efecto de quitar una capa HTTP (15,41 ms) | por debajo de la Δ mínima: **aunque funcione, no se verá** |
| «HECATE es más rápido que la ronda anterior» | el piso entre tandas es del **21,2 %** (ADR 0083) |
| el efecto de la caché de pesos | se controla (calentamiento), no se mide como palanca |

## 7 · Lo que haría falta para bajar del 5 %

Medido, no propuesto:

1. **Un motor más determinista** — la varianza está en el motor, no en el arnés.
2. **Una máquina sin vecinos** — dieciséis núcleos lógicos compartidos con el escritorio.
3. **Aislar núcleo o fijar frecuencia** — no está hecho y **no se simula** (R10).

**Ninguna de las tres se declara hecha.** El techo es 30,4 ms y toda la ronda se mide contra él.
