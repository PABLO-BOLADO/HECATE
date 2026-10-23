# ADR 0004 · Federación de motores por nodo, no por clúster

- **Estado:** aceptado
- **Fecha:** 2026-10-23
- **Fase:** 2 del roadmap (`v0.10.0`)

## Contexto

HECATE no ejecuta tensores en Rust: pide capas al plano de datos. Pero «el plano de datos» no
es uno solo:

| Motor | Dónde gana | Dónde pierde |
| --- | --- | --- |
| `llama.cpp` | portátil sin GPU, cuantización agresiva, un solo usuario | concurrencia: el *batching* es básico |
| `vLLM` | tarjeta grande, muchas peticiones simultáneas | despliegue pesado; con 6 GB no tiene con qué llenar el lote |
| `MLC-LLM` | NPU y plataformas nativas; compila el modelo | ecosistema más pequeño, menos modelos listos |

Elegir uno para todo el clúster obliga a usar el que funciona en el peor nodo, que es el que
peor aprovecha al mejor. El enjambre del proyecto tiene justo las tres clases.

## Decisión

**Un trait, tres adaptadores, elección por nodo.**

- `mesh-worker-net/src/backend/` define `InferenceBackend` con cuatro implementaciones reales:
  `LlamaCpp` (`POST /completion`), `Vllm` (`POST /v1/completions`), `Mlc`
  (`POST /v1/chat/completions`) y `MockBackend` (en memoria, determinista).
- `mesh-orchestrator/src/backend_selector.rs` elige con el perfil medido:

| Situación | Motor | Umbral |
| --- | --- | --- |
| VRAM ≥ 12 GB | `vLLM` | `VLLM_VRAM_THRESHOLD_GB` |
| VRAM > 0 | `llama.cpp` | — |
| Sin VRAM, con NPU | `MLC-LLM` | `npu_tops > 0` |
| Sin acelerador | `llama.cpp` | — |

- **No se reescribe ningún motor.** Se le habla por su API. Reescribir `vLLM` sería un proyecto
  en sí mismo y competiría con el equipo que mejor lo mantiene.

### Por qué 12 GB

Es el punto a partir del cual una tarjeta sostiene varias secuencias de un modelo de 7B
cuantizado a la vez. Por debajo, el *batching* continuo no tiene con qué llenarse y `vLLM` sólo
añade complejidad de despliegue. **Es política, no medición**, y por eso vive en una constante
con nombre: cambiarla exige otro ADR.

### Decodificación especulativa: sí, pero con la regla correcta

`mesh-orchestrator/src/speculative.rs` implementa el muestreo por rechazo
—aceptar con probabilidad `min(1, p/q)`—, no «aceptar si coincide». La diferencia no es de
estilo: sin esa regla la distribución de salida **deja de ser la del modelo objetivo** y el
sistema genera un texto que ningún modelo produjo. Ese cambio sería invisible en los tests y
visible en producción.

No se añade `rand`: el módulo trae un xorshift64* con semilla, que es reproducible y no
incorpora una dependencia más.

## Consecuencias

**Buenas.**

- El mismo clúster puede tener tres motores y una sola política. El test
  `a_heterogeneous_pipeline_runs_with_one_engine_per_node` lo ejecuta de punta a punta.
- Elegir por nodo no empeora la mediana: `choosing_the_engine_per_node_does_not_worsen_the_median`
  lo compara A/B intercalado contra `llama.cpp` en todos los nodos.
- La aceptación especulativa medida coincide con `Σ min(p, q)` en todo el barrido, lo que
  valida el muestreo y no sólo su resultado.

**Malas.**

- **El cliente HTTP no habla TLS.** Los motores se alcanzan en `localhost` o en la red local.
  Un motor remoto tras TLS necesita otra cosa, y está escrito en el módulo en vez de fingir que
  sirve.
- **La latencia por motor es declarada.** Los adaptadores se prueban contra servidores HTTP en
  proceso: se verifica el contrato de cableado —ruta, cuerpo, respuesta, errores—, no el
  rendimiento. `docs/benchmarks/backend-federation.md` separa las dos cosas.
- **Cuatro dependencias nuevas de superficie**: `async-trait` ya estaba; no se añade ninguna
  más. El coste real es de mantenimiento: cada motor puede cambiar su API menor.

## Verificación

- `backend/` — 19 tests, incluidos servidores HTTP en proceso para las tres rutas.
- `backend_federation.rs` — 4 tests de integración del pipeline heterogéneo.
- `speculative.rs` — 6 tests, uno de ellos contra la aceptación teórica.
- `hecate-node speculative --rounds N` — barrido reproducible con semilla fija.
