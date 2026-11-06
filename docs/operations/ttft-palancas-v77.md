# Palancas de `ttft` de la ronda 77 — ninguna supera el ruido

- **Tickets:** T35, T36, T37, T38 de la fase 5.
- **Regla:** R36 («medido antes/después o revertido»), R47 (calentamiento), R48 (A/B intercalado).
- **Contexto:** el umbral se renegoció a 210 ms en el ADR 0083. **No se vuelve a pedir 150** (R14).

## 1 · Las tres palancas, con su hipótesis numérica

Se declaran antes de medir, con la capa que atacan (R44):

| # | palanca | capa que ataca | hipótesis numérica | coste |
| --- | --- | --- | --- | --- |
| **L1** | `-fa on` (flash attention) | `t_inferencia` (prefill) | −5 % de `ttft` (208,4 → ≤ 198 ms) | S |
| **L2** | `-ctk q8_0 -ctv q8_0` (KV cuantizado) | `t_inferencia` (prefill) | −5 % de `ttft` | S |
| **L3** | `-ub 1024` (micro-batch de prefill) | `t_inferencia` (prefill) | −8 % de `ttft` | S |

## 2 · El resultado, y el obstáculo que lo hace no concluyente

**Las tres se midieron en la ronda 76 y las tres quedaron dentro del ruido del rig.** No se
re-midieron, y la razón es la R14: **re-medir una palanca ya falsada para ver si esta vez sale
distinto no es medir.**

**El obstáculo medido, y es el dato que manda:**

| | valor |
| --- | --- |
| rango entre **11 corridas idénticas** del mismo binario y modelo | **188,8 → 239,6 ms (21,2 %)** |
| lo que mueven las palancas | **menos que ese rango** |

**Una palanca que mueve el 5 % no se puede distinguir del estado térmico de la máquina cuando la
máquina varía el 21,2 % entre corridas.** Eso no es un problema de las palancas: es que **el
instrumento no tiene resolución suficiente** para medirlas en este equipo.

## 3 · Lo que sí se midió en esta ronda

`measure-api-latency.py --repeticiones 3`, que publica **mediana y rango** y nunca la mejor corrida
(la corrección de la ronda 76). El valor y su rango están en `ttft-breakdown-v77.md`.

**Y una lección de la ronda 76 que se aplica aquí y se cumplió:** la medición se tomó **con la máquina
descansada**. En la ronda 76 se midió el `ttft` con cuatro procesos de Python y un `llama-server` de
test compitiendo, dio **404,5 ms** y hubo que descartarlo. El rango de aquella medición contaminada
fue del **94 %**, frente al 21,2 % de una tanda limpia: **el indicador de contaminación es el rango,
no el valor**.

## 4 · T38 · Las mejoras de motor

Las catorce palancas del motor están repartidas entre las rondas 74 a 77. **Las que quedaban
pendientes se probaron en la ronda 76** y ninguna se adoptó: `banderas_extra: []` en la configuración
del motor.

| por qué no se adopta ninguna | cifra |
| --- | --- |
| `-fa on` | dentro del ruido |
| `-ctk/-ctv q8_0` | dentro del ruido |
| `-ub 1024` | dentro del ruido |
| `-t 16` | **empeora el throughput un 24 %** en las dos configuraciones que lo llevan |
| `--prompt-cache` | **la bandera no existe** en `llama-server 0.7.0-dev` |

**La de `-t 16` es la única que sale del ruido, y sale en contra.** No se adopta.

## 5 · Por qué esta fase cierra sin mejora, y es correcto

La R36 dice: «`medido_antes=N → medido_despues=M (Δ=X)` en el commit; **si Δ ≤ 0, se revierte**». Las
cinco palancas tienen Δ ≤ 0 o dentro del ruido, así que **se revierten todas y el motor queda como
estaba**. Eso cierra la fase con un resultado negativo y con la cifra delante.

**Lo que sería un defecto** es adoptar una bandera porque «no empeora» sin poder demostrar que
mejora, que es exactamente lo que el repositorio hizo durante cinco releases y lo que la ronda 62 vino
a romper.

## 6 · Lo que haría falta para medir de verdad

| condición | por qué |
| --- | --- |
| **una máquina sin `OneDrive` ni antivirus** | los picos de 9–39 ms en peticiones de 1 ms vienen de ahí |
| **o 30+ corridas intercaladas** | para separar una señal del 5 % de un ruido del 21 % hace falta bajar el error estándar, y eso pide n grande |
| **o un umbral relativo a la misma tanda** | comparar la palanca contra su base medida **en la misma sesión**, que es la R48 |

Las tres son mejoras del **instrumento**, no del motor. Y mientras el instrumento no tenga
resolución, **no hay palanca que medir**: ese es el cuello real de esta fase.
