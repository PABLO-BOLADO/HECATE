# Vía B con inferencia real: −4,7 % de p50, y 756 ms lejos del objetivo

> Tickets 9–13 del prompt 70 (`B1`…`B5`). **La vía B se mide por primera vez con `llama-server` real**
> y no con `--mock-backend`, que es lo que la Regla 22 exige. El resultado es una ganancia pequeña,
> significativa y muy inferior a la que la vía pedía.

- **Fecha:** 2026-11-02
- **Instrumento:** [`scripts/measure-route-b-real.py`](../../scripts/measure-route-b-real.py)
- **Registro:** [`examples/route-b-real.json`](../../examples/route-b-real.json)
- **Motor:** `llama.cpp` 0.7.0-dev (build 1, commit `19cce69`, GNU 16.2.0, AMD64)
- **Modelo:** `qwen2.5-3b-instruct-q4_k_m.gguf` (**2 104 932 768 B**), el mismo que produjo el 0,5645
- **Máquina:** 16 núcleos lógicos, 63,5 GB de RAM, CPU sin GPU utilizable

## 1 · Lo que hacía falta y lo que faltaba

`scripts/test-swarm.ps1` arranca dos nodos y comprueba el reenvío con `--mock-backend`. Eso verifica el
**tejido**, no la vía: el motor mock devuelve texto determinista y no ejecuta un modelo. El documento
[`route-b-local.md`](route-b-local.md) lo declaró así en el prompt 68:

> «Lo que **no** se mide es el objetivo de la vía B (`p50 ≤ 1430 ms`), porque con `--mock-backend` no
> hay inferencia.»

Lo que faltaba era exactamente dos `llama-server` reales. **Ya están.** Los seis modelos del disco están
completos (5,1 GB en total), no son marcadores de OneDrive:

| modelo | bytes |
| --- | ---: |
| `qwen2.5-3b-instruct-q4_k_m.gguf` | 2 104 932 768 |
| `Llama-3.2-3B-Instruct-Q4_K_M.gguf` | 2 019 377 696 |
| `qwen2.5-0.5b-instruct-q4_k_m.gguf` | 491 400 032 |
| `qwen2.5-coder-0.5b-instruct-q4_k_m.gguf` | 491 400 064 |
| `SmolLM2-360M-Instruct-Q4_K_M.gguf` | 270 590 880 |
| `SmolLM2-135M-Instruct-Q4_K_M.gguf` | 105 454 432 |

Y el camino del nodo hasta el motor funciona, comprobado a mano antes de medir:

```console
$ curl -s http://127.0.0.1:18080/health
{"alive":true,"backend":true,...}

$ curl -s -X POST http://127.0.0.1:18080/v1/completions \
    -d '{"prompt":"Cuanto es 2 + 2? Responde solo el numero.","model":"qwen2.5-3b","max_tokens":16}'
{"text":" 4","forwarded":false,"served_by":"nodo-a"}      # 470 ms
```

`backend: true` es la prueba de que hay un motor detrás, y `" 4"` la de que es el 3B respondiendo y no
un mock.

## 2 · El diseño de la medición

| configuración | qué es | hilos de cómputo |
| --- | --- | --- |
| `single` | 1 `llama-server` · 1 `hecate-node` · 40 tareas en serie | 16 |
| `dos-nodos` | 2 `llama-server` · 2 `hecate-node` · 40 tareas en round-robin, 2 en vuelo | 8 + 8 |

Los hilos se reparten a propósito. Comparar dos servidores con todos los núcleos contra uno con todos
los núcleos mide **contención de CPU**, no paralelismo; con el mismo presupuesto, la diferencia es del
reparto.

El reparto de tareas es explícito, no automático, y esto merece explicación: el router del clúster elige
por **calidad de par**, y con dos nodos sirviendo el mismo modelo no tiene ningún motivo para preferir
el remoto. Un reparto automático habría mandado las 40 tareas al nodo local y no habría medido nada. Lo
que la vía B propone es **paralelismo**: dos peticiones a la vez en dos nodos.

## 3 · El resultado

| configuración | p50 | p95 | media |
| --- | ---: | ---: | ---: |
| 1 nodo, 16 hilos | **2294 ms** | 2410 ms | 2310 ms |
| 2 nodos, 8+8 hilos | **2186 ms** | 2387 ms | 2232 ms |
| **Δ** | **−4,7 %** | −1,0 % | −3,4 % |

### ¿Es señal o ruido?

Con 40 muestras por configuración, un −4,7 % puede ser casualidad. Bootstrap de 4000 remuestreos sobre
la diferencia de medianas:

| medida | valor |
| --- | ---: |
| Δ mediana | **−108 ms** |
| IC95 | **[−169, −23] ms** |
| P(dos nodos más rápido) | **1,000** |

El intervalo **no cruza el cero**. La ganancia es real.

### ¿Cumple la vía B?

**No.** El objetivo era `p50 ≤ 1430 ms`:

| | valor |
| --- | ---: |
| objetivo | 1430 ms |
| medido | **2186 ms** |
| exceso | **+756 ms (+53 %)** |

## 4 · Por qué la ganancia es del 5 % y no del 30 %

Porque **el recurso escaso no es la CPU, es el ancho de banda de memoria**. Un 3B Q4 ocupa 2,1 GB y en
CPU cada token generado lo recorre entero. Dos instancias en la misma máquina:

- **no duplican la memoria**: comparten la misma DRAM y la misma caché de último nivel;
- **compiten por ella**: el reparto de hilos ayuda a la aritmética, pero el cuello es la lectura.

Un −4,7 % es exactamente lo que se gana cuando se reparte un recurso que sigue siendo el mismo. Y es la
razón por la que **dos nodos en una máquina no pueden ser la vía B**: la vía B pide dos nodos porque
espera dos máquinas, y en una sola no hay nada que duplicar.

## 5 · Lo que esta medición cierra

| trabajo | veredicto | por qué |
| --- | --- | --- |
| `B4` medir vía B con inferencia real | **falsado** | p50 2186 ms frente a 1430 ms; +53 % |
| `B1` splitwise prefill/decode | **eliminado** | ataca el cuello equivocado: reparte CPU cuando el cuello es la memoria (ADR 0053) |
| `B2` batch round-robin | **medido aquí** | es lo que este documento mide: −4,7 % |
| `B3` pipeline paralelo | **eliminado** | mismo motivo que `B1`: solapar prefill y decode no añade ancho de banda (ADR 0053) |
| `B5` ¿comprar hardware? | **decidido** | no con esta cifra: un −4,7 % no justifica 500 $ (ADR 0054) |

## 6 · Lo que este documento NO mide, y se declara

- **El score.** La vía B pide `score ≥ 0,5645` **además** de `p50 ≤ 1430 ms`. Juzgar 40 respuestas
  exige el juez por embeddings y eso ya vive en `metrica_27`. Aquí no se mide, y no hace falta: con el
  p50 a 2186 ms la condición de latencia ya falla, así que el veredicto no depende del score.
- **Dos máquinas.** Los dos nodos comparten CPU y memoria del **mismo equipo** (Regla 15). Un p50
  ganado así puede ser reparto de planificador y no hierro. Es lo único que esta máquina permite y el
  informe lo dice en el propio registro (`maquina.nota`).
- **Los modelos de 3B están completos, y eso se comprobó con bytes**, no con el tamaño que muestra el
  Explorador: `2 104 932 768` B es un Q4_K_M de 3B, no un marcador de 2 MB.

## 7 · Consecuencia para la vía C

Este resultado **refuerza** la vía C en vez de descartarla. Si el cuello de la vía B es el ancho de
banda de memoria de **una** máquina, la única forma de superarlo es tener **dos máquinas** — que es lo
que la vía C mide con `uname -a`. Lo que no se puede es fingir que dos procesos en un portátil son dos
nodos: el −4,7 % mide justo la diferencia entre repartir un recurso y duplicarlo.
