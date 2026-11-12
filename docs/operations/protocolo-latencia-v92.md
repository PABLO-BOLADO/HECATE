# Protocolo de latencia · ronda 92

> **R139 + R126** · el protocolo se declara **antes** de medir y cada cifra lleva su resolución.
> La fase 4 **no gasta generaciones**: reusa las 40 de la fase 3.

## 1 · Qué se mide

La latencia de ida y vuelta de `POST /v1/completions` contra `hecate-node serve`, medida por el
cliente con `time.perf_counter()` alrededor de la petición entera. Incluye: tokenización del motor,
prefill, decodificación de todos los tokens y el HTTP de vuelta. **No incluye** el arranque del nodo
ni la carga del modelo, que se hacen antes de la primera muestra.

| | |
| --- | --- |
| muestras por configuración | **20** (una por tarea) |
| configuraciones | 2 · con instrucción y sin instrucción |
| sesión | una sola, motor vivo, las dos configuraciones seguidas (R3) |
| percentil | interpolación lineal sobre la lista ordenada |
| motor | `qwen2.5-coder-1.5b-instruct-q4_k_m.gguf`, `--ctx-size 2048 --n-predict 96` |

## 2 · La resolución, calculada y no supuesta

**R126 exige declarar la resolución antes de afirmar nada.** La fórmula que se usa:

```
rango_relativo            = (max − min) / p50
Δ mínima detectable (ms)  = p50 × rango_relativo
```

Por debajo de esa Δ, dos corridas distintas no se distinguen de dos corridas iguales. El ADR 0097
aplicó el mismo criterio a `ttft` (226,15 ms, rango 13,45 %, **Δ = 30,4 ms**).

## 3 · El resultado, y por qué **no** se afirma la diferencia de latencia

| configuración | p50 | rango relativo | **Δ mínima** |
| --- | ---: | ---: | ---: |
| con instrucción | **771 ms** | **701,7 %** | **5 411 ms** |
| sin instrucción | **5 479 ms** | 19,0 % | 1 042 ms |

La Δ mínima del brazo con instrucción (**5 411 ms**) es **mayor que la diferencia que se quiere
afirmar** (5 479 − 771 = 4 708 ms). Por tanto:

> **La diferencia de latencia no se afirma con este instrumento.** No porque no exista —existe y es
> grande— sino porque la dispersión de las veinte muestras es mayor que ella.

Y la causa de esa dispersión no es ruido: es que **las veinte tareas no son la misma tarea**. En el
brazo con instrucción conviven respuestas de 2 tokens (168 ms) y de 96 tokens (5 579 ms). El rango
mide la variación entre tareas, no la repetibilidad del instrumento. **Para separar las dos hace
falta repetir la misma tarea**, que es exactamente lo que R139 pide con las cinco repeticiones y que
esta fase **no ha hecho**.

Se publica la Δ mínima igualmente porque es el número que dice qué haría falta: repetir.

## 4 · Lo que sí queda demostrado, y por qué

La latencia no necesita un instrumento estadístico para atarse a los tokens, porque **los tokens son
un recuento exacto**, no una medida con ruido. Y la ley de latencia ajustada por mínimos cuadrados
sobre las 40 muestras lo dice:

| configuración | ley | R² |
| --- | --- | ---: |
| con instrucción | `latencia ≈ 55,71 ms/token + 66,4 ms` | **0,9988** |
| sin instrucción | `latencia ≈ 74,91 ms/token − 1 666 ms` | 0,2399 |

**El R² de 0,9988 en el brazo con instrucción es el hallazgo.** Con veinte tareas que van de 2 a 96
tokens, el 99,88 % de la varianza de la latencia la explica el número de tokens. La latencia **no**
tiene una historia propia: es el recuento de tokens multiplicado por una constante.

Y el R² de 0,24 en el otro brazo **no contradice nada**: allí las veinte muestras están pegadas al
tope (19 de 20 entre 88 y 96 tokens), así que no hay variación en la abscisa contra la que ajustar.
Un ajuste sin rango en `x` no explica nada, y su R² bajo es la firma de la ausencia de variación, no
de una ley distinta.

**Conclusión honesta:** la instrucción baja los tokens (95,6 → 31,3, un recuento exacto) y la
latencia sigue a los tokens con una ley que explica el 99,88 % de su varianza. La latencia medida
baja de 5 479 a 771 ms de mediana, pero **esa diferencia concreta no se afirma** al nivel del
instrumento usado.

## 5 · Lo que la fase 4 deja pendiente, con su precio

Para afirmar la diferencia de latencia hacen falta **cinco repeticiones de la misma tarea** (R139).
El precio: 4 tareas × 5 repeticiones × 2 configuraciones = **40 generaciones**. El presupuesto de la
ronda pasaría de 120 a **160**, dentro del límite de 500 de R124.

No se hace en esta ronda porque **el presupuesto declarado en la fase 3 era de 120** y ampliarlo a
mitad de ronda para salvar una afirmación es exactamente el movimiento que R124 prohíbe. Queda
declarado como deuda con su comando y su precio para la ronda 93.

## 6 · P3 · no contrastable en las unidades en que está escrita

> *Predicción:* `latencia_p50` sube de 0,1342 a **≥ 0,59**.
> *Falsación:* `< 0,30` → la latencia no sigue a los tokens y R153 se falsa.

P3 está escrita en las **unidades normalizadas de la fórmula de capacidad**, que se obtienen
dividiendo la latencia por el suelo del motor. Esta fase no mide ese suelo, así que no puede
producir el número de P3 sin fabricarlo.

Lo que sí produce es el **cociente** sin/con = **7,11** sobre las medianas y **3,03** sobre las
medias. P3 y el cociente son la misma palanca leída al revés: más cociente es más ganancia.

La conversión a las unidades de la fórmula es la **fase 7**, donde se re-miden los seis ítems juntos
sobre el mismo contrato (R152). Declarar P3 «cumplida» con el cociente sería cambiar la unidad de la
predicción después de ver el número.

## 7 · Verificación

```bash
.venv/Scripts/python.exe scripts/analiza-latencia-v92.py         # escribe examples/latencia-v92.json
.venv/Scripts/python.exe scripts/analiza-latencia-v92.py --json  # lo imprime sin escribir
```
