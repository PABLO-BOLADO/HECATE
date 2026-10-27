# Federación con un motor real: `llama.cpp` + motor en memoria

El [benchmark de la fase 2](backend-federation.md) probó la **política** de federación con tres
motores en memoria. Esta página añade lo que faltaba: un pipeline donde **un extremo es un binario
real** con un modelo cargado.

## Qué se midió y qué no

| | |
| --- | --- |
| **Sí** | Que el adaptador `LlamaCpp` habla con `llama-server` de verdad: ruta, cuerpo, respuesta, tiempos. |
| **Sí** | Que un pipeline puede mezclar un motor real y uno en memoria y producir texto en los dos saltos. |
| **No** | Que `vLLM` y `MLC` funcionen: no están instalados. |
| **No** | Que este pipeline sea representativo de un clúster: aquí hay **un** proceso de motor en **un** equipo. |

## El test que lo ejercita

`tests/rust/tests/backend_integration.rs`, seis casos tras `#[ignore]` porque exigen un binario
externo:

| Test | Qué comprueba |
| --- | --- |
| `the_real_engine_answers_health` | `/health` responde y la ruta declarada es `/completion` |
| `the_real_engine_generates_text_and_reports_timings` | texto no vacío **y** `timings.predicted_n` / `predicted_ms` presentes |
| `greedy_generation_is_reproducible` | temperatura 0 produce el mismo texto dos veces |
| `a_pipeline_mixes_a_real_engine_and_the_in_memory_one` | dos etapas, dos motores, un pipeline |
| `the_factory_builds_the_real_engine_the_same_way` | `from_kind` produce el mismo adaptador que la construcción directa |
| `an_unreachable_engine_is_reported_not_swallowed` | puerto cerrado → error de transporte tipado, no texto vacío |

Se ejecutan a propósito, nunca en `just check`:

```bash
HECATE_LLAMA_CPP_URL=http://127.0.0.1:8080 \
  cargo test -p mesh-integration-tests --test backend_integration -- --ignored --nocapture
```

Resultado del 2026-10-27: **6 de 6 en verde**, 2,36 s.

### Por qué no van en `just check`

Porque `just check` tiene que funcionar en una máquina sin `llama.cpp`. Un test obligatorio que
exige un binario de 18 MB, un modelo de 470 MB y un puerto escuchando fallaría en el primer clon
del repositorio por una razón ajena al cambio de quien lo clona. Están detrás de `#[ignore]` y de
una receta propia, y el motivo está escrito en la cabecera del fichero.

## Latencia: motor real frente a motor en memoria

Medido con `hecate-node bench-engine`, 1 etapa, concurrencia 1, host en reposo:

| Camino | p50 | p95 | p99 | tok/s equivalentes |
| --- | --- | --- | --- | --- |
| `llama.cpp` real, 16 tokens | **1 155,8 ms** | 1 175,5 ms | 1 183,7 ms | 0,9 req/s |
| `mock`, latencia declarada 2 ms/token | **18,3 ms** | 24,5 ms | 24,6 ms | 54,0 req/s |

La diferencia —**63×**— no es una comparación de rendimiento y no debe leerse como tal: el `mock`
duerme un tiempo declarado y el motor real ejecuta 0,5 B de parámetros en CPU. Lo que dice la
tabla es cuánto pesa el motor frente al plano de control, y por eso la página siguiente mide la
garantía de host **por separado en cada camino**.

### El detalle metodológico que hubo que corregir

`llama-server` cachea el prefijo del *prompt* (`kv_unified = true`). Repetir la misma cadena hace
que la segunda medición de un A/B sea más rápida **independientemente de la carga**, y el cociente
cargado/reposo sale por debajo de 1 sin significar nada. La primera medición dio 0,81× / 0,93× /
0,95× por esta razón.

`bench-engine` ahora incluye una sal en cada prompt —el instante de arranque de la pasada más el
índice de la petición—, de modo que dos pasadas nunca comparten prefijo. Con eso, la medición de
la garantía pasa a medir carga y no caché.

## Qué añade esto al proyecto

Antes de esta fase, el adaptador `LlamaCpp` estaba **verificado contra un servidor en proceso que
imitaba a `llama.cpp`**. Eso prueba el contrato tal como lo entiende quien escribió el mock, que es
una tautología: si el mock se equivoca en el método HTTP, el test pasa y el adaptador está mal.

Con el binario real, el adaptador se verificó contra el servidor que de verdad se va a usar, y
apareció un defecto (`POST` en `/health`) que ningún mock podía revelar. Ese es el valor de la
fase, y está en [`llama-cpp-setup.md`](llama-cpp-setup.md#hallazgo-la-salud-del-nodo-se-pedía-con-el-método-equivocado).
