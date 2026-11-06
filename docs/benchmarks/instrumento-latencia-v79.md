# El instrumento de latencia: la palanca es la mediana interna, no la afinidad

- **Fecha:** 2026-11-06
- **Tickets:** T37, T38, T39, T40, T41
- **Regla:** R70 · [ADR 0097](../adr/0097-latency-resolution-ceiling.md)
- **Reproducir:** `python scripts/measure-latency-floor.py --corridas 20 --internas 25`
- **Datos:** `examples/latency-floor-v79.json`

## 1 · Qué se mide aquí, y qué NO

**Se mide el instrumento, no el sistema.** Un solo arranque de `llama-server` con
`qwen2.5-0.5b-instruct-q4_k_m.gguf`, un prompt fijo, `perf_counter` en el cliente, y `--corridas 20`
tandas. Lo que se publica es la **dispersión entre tandas**, que es el piso.

**Advertencia que hay que leer antes de comparar:** el **226,15 ms** de la ronda 78 y el **122,96 ms**
de esta no son la misma medida. La ronda 78 midió `ttft` sobre la API con `qwen2.5-3b` y un prompt de
tarea; aquí se mide un modelo de 0,5 B con un prompt corto. **Los dos números no se comparan entre
sí.** Lo que sí se compara es el **rango relativo y la Δ mínima** entre instrumentos sobre el mismo
montaje, y eso es lo que hace esta tabla.

## 2 · T37 · El piso de partida

| medida | valor |
| --- | ---: |
| corridas | 20 |
| **peticiones sueltas · mediana** | 123,51 ms |
| **peticiones sueltas · rango** | **44,61 %** |
| **peticiones sueltas · Δ mínima** | **55,1 ms** |
| tandas de 5 · mediana | 122,96 ms |
| tandas de 5 · rango | 16,75 % |
| tandas de 5 · Δ mínima | 20,6 ms |

**Con una petición por corrida, la Δ mínima es 55,1 ms.** Cualquier mejora menor que eso es
indistinguible de cero.

## 3 · T39 · La mediana interna: la palanca grande

| internas | mediana (tandas) | rango | **Δ mínima** |
| ---: | ---: | ---: | ---: |
| **1** (peticiones sueltas) | 123,51 ms | 44,61 % | **55,10 ms** |
| 5 | 122,96 ms | 16,75 % | **20,60 ms** |
| 15 | 129,86 ms | 7,30 % | **9,48 ms** |
| **25** | 126,38 ms | 6,04 % | **7,63 ms** |

**De 1 a 25 internas, la Δ cae de 55,1 a 7,63 ms: un factor de 7,2.** Y la mediana **no se mueve**
(123,5 → 126,4, un 2,3 %): lo que se elimina es ruido, no señal.

**Ese es el hallazgo del ticket:** el piso no baja porque la máquina sea más silenciosa, baja porque se
mide 25 veces y se reporta la mediana. El coste es **25 veces más peticiones por cifra publicada**.

## 4 · T38 · La afinidad de CPU: reduce el rango, no la Δ, y empeora la mediana

| | sin afinidad | **con afinidad a 8 núcleos** |
| --- | ---: | ---: |
| mediana | **122,96 ms** | **183,99 ms** |
| rango | 16,75 % | **10,39 %** |
| Δ mínima | 20,60 ms | **19,12 ms** |

Fijar el proceso a 8 de los 16 núcleos lógicos:

- **baja el rango** de 16,75 % a 10,39 % (menos migración, menos robo de tiempo);
- **sube la mediana un 49,6 %** (122,96 → 183,99) porque la mitad de la máquina no da el mismo
  rendimiento;
- **casi no mueve la Δ** (20,60 → 19,12 ms, un 7 %).

**La afinidad no es la palanca.** Si el objetivo fuera reducir la varianza, serviría; como el objetivo
es reducir la Δ sin empeorar la cifra, **se descarta**.

## 5 · T40 · El control térmico: no hay deriva térmica

| | frío | caliente | diferencia |
| --- | ---: | ---: | ---: |
| mediana | 120,13 ms | 120,29 ms | **0,14 %** |

**Muy por debajo del 5 % que el ticket fija como umbral de preocupación.** La temperatura no es una
fuente de ruido en este montaje: el modelo de 0,5 B no satura la CPU el tiempo suficiente para que la
frecuencia baje.

**Consecuencia:** no hace falta controlar la temperatura en las mediciones de este banco. Se documenta
para que nadie lo repita sin medir.

## 6 · T41 · La combinación y el resultado

**Se aplica la palanca que funciona (mediana interna) y se descarta la que no (afinidad).**

| | valor | criterio | ¿cumple? |
| --- | ---: | --- | --- |
| **Δ mínima con 25 internas** | **7,63 ms** | **< 10 ms** | **sí** |
| rango relativo | 6,04 % | — | — |
| mediana | 126,38 ms | — | — |
| coste por cifra | 25 peticiones | — | declarado |

**El piso baja de 10 ms.** Pero la comparación honesta con la ronda 78 no es «de 30,4 a 7,63»: son
montajes distintos. Lo que se puede afirmar es:

> **Con mediana interna de 25, el instrumento de esta ronda resuelve diferencias de 7,63 ms sobre una
> mediana de 126,38 ms. La ronda 78, con una corrida por cifra, resolvía 30,4 ms sobre 226,15 ms.**

En términos relativos: **6,04 % contra 13,45 %**. El instrumento nuevo tiene **la mitad de dispersión
relativa** que el anterior.

## 7 · T42 · Lo que cambia en la puerta y lo que no

**Cambia:** cualquier medición de latencia de esta ronda y las siguientes se publica con
`--internas 25`. Un valor sin su Δ mínima no entra en el informe.

**No cambia:** el umbral de `ttft_p50` sigue en **210 ms** (R70). Esta ronda **no renegocia el umbral**
porque no ha medido el `ttft` del sistema con este instrumento; solo ha medido el piso. Renegociar con
el piso de otro montaje sería exactamente el error que R70 prohíbe.

## 8 · Lo que este documento NO autoriza a decir

| no se puede decir | por qué |
| --- | --- |
| «el piso bajó de 30,4 a 7,63 ms» | son dos montajes distintos (modelo, prompt, endpoint) |
| «el `ttft` del sistema es 126,38 ms» | se midió con `qwen2.5-0.5b` y un prompt fijo, no con las tareas |
| «la afinidad no sirve» | sirve para reducir rango; no sirve para reducir la Δ sin coste en la mediana |
| «el umbral de 210 ms se cumple» | no se ha medido `ttft_p50` del sistema con este instrumento |
