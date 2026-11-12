# Presupuesto de generación · ronda 92

> **R124** · el presupuesto se declara **y se ejecuta**, o el ticket es `propuesta_con_ADR` con el
> comando literal. Prohibido abrir ronda con **> 500** generaciones pendientes.

## 1 · Lo declarado

| fase | qué mide | generaciones | estado |
| --- | --- | ---: | --- |
| 3 | el binario contra 20 tareas, con y sin instrucción | **40** | declarado |
| 4 | latencia y tokens desde el binario | **0** | reusa las 40 de la fase 3 |
| 5 | el `throughput` con el protocolo de la latencia | **0** | reusa las 40 de la fase 3 |
| 6 | la curva de calidad desde el binario | **80** | declarado |
| 7 | los seis ítems del contrato, re-medidos juntos | **0** | reusa la fase 6 |
| **total** | | **120** | |

**120 ≤ 500.** La ronda no se abre con deuda de presupuesto.

## 2 · El comando literal, y por qué este

```bash
.venv/Scripts/python.exe scripts/measure-binario-v92.py
```

Cuarenta generaciones: **20 tareas × 2 configuraciones**. La selección de las 20 se **sella antes
de medir** (R72) por el `sha256` del identificador de cada tarea y se escribe en el volcado antes de
la primera generación, así que cualquiera la puede recalcular desde el banco:

```bash
.venv/Scripts/python.exe scripts/measure-binario-v92.py --seco   # 0 generaciones, solo el sello
```

## 3 · Por qué 20 y no 140

Porque lo que la fase 3 tiene que decidir **no es una nota**: es si el binario dejó de escribir en
bucle. Eso se ve con veinte tareas y se ve en la primera. Medir las 140 costaría siete veces más y
no cambiaría el veredicto de P1 (`≤ 20` tokens) ni el de P2 (`≥ 85 %` de cumplimiento).

La nota del banco —que sí necesita muestra grande— es P5, y se mide en la **fase 6** con 80
generaciones. Mezclar las dos cosas en una sola corrida es el error que la ronda 91 pagó: midió 140
tareas para decidir una palanca y no midió ninguna contra el producto.

## 4 · Las dos configuraciones, y por qué las dos

| configuración | bandera | camino | qué representa |
| --- | --- | --- | --- |
| `con_instruccion` | *(ninguna)* | `messages` a `/v1/chat/completions` | **el producto desde la ronda 92** |
| `sin_instruccion` | `--sin-instruccion` | `prompt` a `/completion` | el producto **hasta la ronda 91** |

Las dos son **el mismo binario** (R3). No hay dos compilaciones y no hay dos sesiones: se miden en
la misma sesión y con el mismo `llama-server` vivo, para que la deriva térmica del portátil no se
convierta en una diferencia entre ellas.

Sin la segunda columna, «baja de 62,12 a ≤ 20 tokens» sería una comparación contra un número de otra
máquina y de otro mes, que es exactamente lo que R14 prohíbe.

## 5 · Lo que se apunta por generación

`configuracion`, `tarea`, `categoria`, `enunciado`, `referencia`, `texto`, `tokens`, `latencia_ms`,
`palabras`, `caracteres`. Los cuatro últimos son los que permiten contrastar P1 y P2 sin volver a
medir:

- **P1** — `tokens` por tarea en la configuración `con_instruccion` baja de 62,12 a **≤ 20**.
- **P2** — el texto **cumple el formato pedido** en **≥ 85 %** de las 20 tareas.

## 6 · El motor y el modelo

`qwen2.5-coder-1.5b-instruct-q4_k_m.gguf` — 1 066 MB, el mismo que usó la fase 1 para el
experimento de tres brazos, para que la comparación con el brazo C (6 tokens, 633 ms) sea con el
mismo modelo y no con uno «parecido».

`llama-server` con `--ctx-size 2048 --n-predict 96`, los mismos que `measure-emergence.py`. El tope
de 96 es el del arnés; el del producto es `DEFAULT_MAX_TOKENS = 64` y el cliente pide `max_tokens`
explícitamente. **Se usa 96 a propósito**: si el binario sigue escribiendo en bucle con el tope del
arnés, el defecto es del camino y no del tope.

## 7 · Lo que este presupuesto **no** paga

- La nota del banco (P5): fase 6, 80 generaciones.
- El `throughput` (P4): fase 5, reusa las 40 de esta fase medidas con el protocolo de latencia.
- La curva de tokens contra calidad: fase 6.
- Cualquier medición de los ejes: fase 8.

Ninguna de esas se adelanta aquí «aprovechando que el motor está arrancado». Un motor arrancado no
es un presupuesto: es una tentación, y la ronda 91 tiene anotado lo que cuesta confundirlos.
