# Inventario de modelos · qué hay en el disco y qué cuesta cada uno

> Ticket T3 del prompt 71. Generado por `scripts/measure-model-inventory.py` →
> `examples/model-inventory.json`, sobre los GGUF de `C:\hecate-engines\models\`.
>
> Regla 22: un modelo cuenta como inferencia real si se arranca, contesta y se mide. Un modelo que
> carga pero no contesta **se publica como tal**, sin inventarle una latencia.

## 1 · Los seis modelos

| modelo | bytes | carga | 10 tokens | tok/s |
| --- | ---: | ---: | ---: | ---: |
| `qwen2.5-3b-instruct-q4_k_m.gguf` | 2 104 932 768 | 2,19 s | 1 132,2 ms | 8,8 |
| `Llama-3.2-3B-Instruct-Q4_K_M.gguf` | 2 019 377 696 | 2,19 s | 1 064,7 ms | 9,4 |
| `qwen2.5-coder-0.5b-instruct-q4_k_m.gguf` | 491 400 064 | 0,93 s | 486,4 ms | 20,6 |
| `qwen2.5-0.5b-instruct-q4_k_m.gguf` | 491 400 032 | 0,93 s | 486,7 ms | 20,5 |
| `SmolLM2-360M-Instruct-Q4_K_M.gguf` | 270 590 880 | 0,50 s | **no contesta** | — |
| `SmolLM2-135M-Instruct-Q4_K_M.gguf` | 105 454 432 | 0,51 s | 399,5 ms | 25,0 |

**Cinco de seis contestan.** El sexto es un dato, no un fallo del script: `SmolLM2-360M` carga, abre
`/health` y devuelve `content` vacío con `tokens_predicted = 0` a `/completion`, **tres intentos
seguidos**, con el proceso vivo y el modelo cargado. Se publica con `ms_10_tokens: null`.

## 2 · Un fallo de medición que había que arreglar antes de creerse nada

La primera pasada abortó entera en el cuarto modelo con
`RuntimeError: el modelo devolvio texto vacio`. Dos correcciones:

1. **`/health` en llama.cpp significa «modelo cargado», no «grafo caliente».** La primera completion
   puede llegar antes y devolver cero tokens. Se reintenta tres veces, y se publica el tiempo del
   intento que **sí** generó, para no inflar la latencia con la espera del reintento.
2. **Un modelo que no contesta no aborta el inventario.** Se registra con `ms_10_tokens: null` y se
   sigue con los demás. Abortar convertía un dato en un hueco de cinco filas.

Comprobación manual de que el fallo era de carrera y no del binario: `Llama-3.2-3B` arrancado a mano
devolvió `content=[ 2 + 2 = 4\nLa] stop=limit tokens=10`. Con el reintento, el script da 1 064,7 ms.

## 3 · Lo que este inventario decide para la vía D

El secundario de la vía D se eligió de aquí, y la medición de
[`../benchmarks/route-d-v41.md`](../benchmarks/route-d-v41.md) dice lo que costó: `qwen2.5-0.5b` es
3,8 veces más rápido (335,6 ms frente a 1 283,6 ms de p50) y pierde **11,12 %** de nota
(IC95 [0,78 %, 20,83 %]).

Con estos seis modelos, **no hay ningún candidato que sea a la vez rápido y tan bueno como el 3B**:
`Llama-3.2-3B` tiene el mismo tamaño y la misma latencia, así que sustituir no arregla la pérdida;
`SmolLM2-135M` es 2,8 veces más rápido y 20 veces más pequeño, pero no es de la misma familia y su nota
no se ha medido contra el banco. Esa medición —la nota de cada modelo sobre las 140 tareas— es la que
decidiría el secundario de verdad, y **no se ha hecho**: este documento publica latencias, no notas de
calidad.
