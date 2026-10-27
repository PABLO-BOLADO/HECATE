# Benchmarks consolidados · 1.3.0

Tabla única de todo lo que el proyecto ha **medido**, con el documento donde está el detalle. El
orden es el de las fases, no el de la importancia.

## Regla de esta tabla

Un número entra aquí sólo si:

1. sale de ejecutar el código de este repositorio en esta máquina, y
2. el comando que lo produce está escrito en el documento de su fase.

Lo que es **predicción** está en su propia sección, separado. Lo que **no se ha podido medir**
tiene su tercera sección con el motivo. Mezclar las tres sería el fallo que este proyecto lleva
ocho fases evitando.

## Medido

| Fase | Magnitud | Valor | Dónde |
| --- | --- | --- | --- |
| 0 | Sitios con la versión alineada | **8 de 8** | `verify.sh` paso 18 |
| Residual | Cadena métrica→guardián→compuerta→socket | probada | `supervisor.rs`, `service_gate.rs` |
| 1 | Tiempo de planificación (Halda) | 0,6–0,9 µs | `benchmarks/halda.md` |
| 2 | Aceptación especulativa | 0,646–0,991 | `benchmarks/backend-federation.md` |
| 2 | Desviación frente a `Σ min(p,q)` | **0,009** | ídem |
| 2 | Mediana con federación frente a sólo `llama.cpp` | menor o igual | `backend_federation.rs` |
| 3 | Compresión de KV (Rust, int8/bloque) | **3,56×** | `benchmarks/moe-sharding.md` |
| 3 | Afinidad de sesión: sesiones movidas al quitar un nodo | sólo las suyas | `session_hash.rs` |
| 4 | Entrenamiento LoRA: mejora de validación | **17,7 %** en 12 épocas | `benchmarks/telomerase.md` |
| 4 | Fusión de tareas compatibles | **0,0 %** degradación, **44,5 %** mejora | ídem |
| 4 | Fusión de tareas opuestas | **−87,6 %** (rechazada) | ídem |
| 5 | Crecimiento en profundidad: olvido | **0,0 %** | `benchmarks/growth.md` |
| 5 | Crecimiento en profundidad: ganancia | **95,7 %** con 144 parámetros | ídem |
| 5 | Composición frente al mejor especialista | 1,054 frente a 1,110 | ídem |
| 6 | Compresión de KV (Python, bits por bloque) | **3,556×** y **4,741×** | `benchmarks/transport.md` |
| 6 | Error relativo de esa compresión | 0,0011 y 0,0021 | ídem |
| 7 | Contraste predictor ↔ simulador (6 perfiles) | error máximo **14,8 %**, medio 7,6 % | `portability-matrix.md` |
| 7 | Memoria usable declarada por perfil | 48 / 16 / 16 / 4 / 8 / 256 GB | ídem |
| 7 | Coste secuencial del banco de hilos | 47,72 ms (4 bloques) | `benchmarks/free-threading.md` |
| 8 | Test de integración contra motor real | **6 de 6** en 2,1 s | `backend-federation-real.md` |
| 8 | p50 por 16 tokens, `llama.cpp` Qwen2.5-0,5B `Q4_K_M` | **1 155,8 ms** | `backend-federation-real.md` |
| 8 | Lo mismo con el motor en memoria (2 ms/token) | 18,3 ms | ídem |
| 8 | p95 bajo carga, plano de control (6 pares) | mediana **1,52×** a c32, rango 1,24–2,31× | `benchmarks/host-guarantee.md` |
| 8 | p95 bajo carga, motor real (4 pares) | mediana **2,47×** a c8, rango 0,97–2,84× | ídem |
| Todo | Suite de verificación | **563 tests Rust + 193 Python** | `just check` |

## Predicho (no medido)

| Magnitud | Valor | Por qué es predicción |
| --- | --- | --- |
| TPOT con Halda frente a uniforme | 1,00× / 6,97× / 9,77× | sale del modelo de coste, no de dos máquinas |
| Ganancia de la decodificación especulativa | `tokens_per_pass` | depende del cociente entre pasada del borrador y del objetivo, no medido |
| Coste por token de `vLLM` / `MLC` | declarado | motores no instalados |
| `llama.cpp` como motor representativo del clúster | el medido corre en **un** equipo con **un** modelo de 0,5 B |
| TPOT de los seis perfiles de la matriz | sale del modelo de coste: ningún perfil está medido |

## No medido

| Pendiente | Motivo |
| --- | --- |
| Garantía de latencia ≤ 2× | **promesa retirada en `v1.3.0`**: el `2,31×` era una muestra alta; con 6 pares la mediana es 1,52× y el máximo 2,14–2,31×, así que no se puede certificar un factor |
| Perfiles de Geekom, T14 y ThinkPad antiguo | sin acceso de red |
| Laboratorio Docker | sin Docker (recomprobado el 2026-10-23) |
| OLMoE en dos contenedores | sin Docker y sin pesos |
| p50/p95 de QUIC | sin pila QUIC en el proyecto |
| Motores `vLLM` y `MLC` reales | no instalados: `llama.cpp` sí está y se midió; los otros dos sólo tienen el contrato verificado contra servidores en proceso |
| `TensorRT-LLM` frente a `vLLM` | no instalado y sin acceso al Geekom; decisión en el [ADR 0011](../adr/0011-tensorrt-decision.md) |
| Calidad de generación con KV cuantizada | sin modelo de lenguaje cargado |
| Free-threading de Python | intérprete 3.14.6 **estándar con GIL** (`Py_GIL_DISABLED` no declarado, `sys._is_gil_enabled()` → `True`); requiere build `3.14t` y `torch` para ella. Decisión en el [ADR 0010](../adr/0010-free-threading-decision.md) |
| Reparto de operadores dentro de un nodo | **resultado negativo**: con anchos de banda realistas la política uniforme siempre gana; el test lo documenta |

## Cómo se comprueba

```bash
just check    # fmt, clippy, allows, ruff, mypy, tests, enlaces, laboratorio Docker estático
just audit    # versiones en 8 sitios, cifras, llms.txt, verify.sh completo
```

Los dos salen en verde en esta release. El segundo incluye `verify.sh`, el mismo que ejecuta el
hook `pre-push`.
