# Presupuesto de generación · ronda 92

> **R124** · el presupuesto se declara **y se ejecuta**, o el ticket es `propuesta_con_ADR` con el
> comando literal. Prohibido abrir ronda con **> 500** generaciones pendientes.

## 1 · Lo declarado

| ticket | generaciones | células | estimado_min | real_min |
| --- | ---: | ---: | ---: | ---: |
| T29 · el binario con instrucción (fase 3) | 20 | 1 | 4 | **2,5** |
| T30 · el binario sin instrucción (fase 3) | 20 | 1 | 4 | **2,6** |
| T36–T39 · latencia y tokens (fase 4) | 0 | 1 | 0 | **0** |
| T46 · throughput con el protocolo de latencia (fase 5) | 0 | 1 | 0 | **0** |
| T54 · la curva de calidad desde el binario (fase 6) | 83 | 1 | 16 | **9** |
| T61–T64 · los seis ítems del contrato (fase 7) | 283 | 1 | 45 | — |
| **total** | **406** | | **61** | |

**406 ≤ 500.** La ronda no se abre con deuda de presupuesto.

### Las 283 de la fase 7, y por qué no son 0

El presupuesto de esta ronda declaró **0** para la fase 7 con la idea de que reusaría las 40 de la
fase 3. **No alcanza, y se corrige antes de medir**: `calidad_del_banco` y `acierto_del_banco` viven
en las **140 tareas** del banco canónico, no en 20. Medir 20 y llamarlo `calidad_del_banco` sería
publicar una cifra con otra muestra y el mismo nombre, que es el defecto que R123 persigue.

Son **140 tareas × 2 configuraciones = 280**, más **3 de calentamiento**. R152 exige que los seis
ítems del mismo contrato se re-midan **juntos**: una sola corrida da `calidad_del_banco`,
`acierto_del_banco`, `cobertura_de_categorias`, `latencia_p50`, `tokens_por_tarea` y `throughput`.
Medir cada uno por su lado sería seis sesiones y seis derivas térmicas distintas.

### Las 83 de la fase 6 son 80 medidas y 3 de calentamiento

La fase 6 mide **cuatro variantes × 20 tareas = 80**. Las otras tres son el calentamiento que R47
exige: se gastan, se imprimen y se **descartan**, así que no cuentan como medición pero sí como
generación. Escribir 80 y hacer 83 sería la clase de cifra que no cuadra al sumar; se declaran las
que se van a gastar.

### Las dos filas de la fase 4 y la 5 dicen cero a propósito

La fase 4 **reusa** las 40 muestras de la fase 3: se midieron con el mismo binario, el mismo motor
y la misma sesión, y cada una trae su `tokens` y su `latencia_ms`. Volver a medir lo mismo en otra
hora añadiría la deriva térmica como variable a cambio de nada. **Reusar no es ahorrar: es no añadir
una variable.** La fase 5 hace lo mismo con las mismas 40.

### Lo que sí se apunta por fila

`generaciones` es lo que se gasta, `células` cuántos motores a la vez (siempre 1: dos motores
compartiendo núcleos hacen que las latencias dejen de significar lo que dicen), `estimado_min` lo
que se creía que costaría y `real_min` lo que costó. La última columna se rellena **después**, y una
fila con `—` es una medición que aún no se ha hecho: no se rellena con lo que se espera.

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

La nota del banco —que sí necesita muestra grande— es P5, y se mide en la **fase 6** con 83
(80 medidas más el calentamiento). Mezclar las dos cosas en una sola corrida es el error que la
ronda 91 pagó: midió 140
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

- La nota del banco (P5): fase 6, 83 generaciones (80 medidas + 3 de calentamiento).
- El banco entero con el contrato nuevo: fase 7, 283 generaciones (280 medidas + 3).
- Cualquier medición de los ejes: fase 8.
- `tareas_compuestas_resueltas`: **244 generaciones sobre el banco compuesto**, fuera de este
  presupuesto y de la ronda (`V90-4`). Se declara y no se paga.

Ninguna de esas se adelanta aquí «aprovechando que el motor está arrancado». Un motor arrancado no
es un presupuesto: es una tentación, y la ronda 91 tiene anotado lo que cuesta confundirlos.
