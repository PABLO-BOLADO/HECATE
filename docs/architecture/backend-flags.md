# Las palancas de memoria del motor, y las dos que no existen

> Tickets 7 y 8 del prompt 47. Implementación: `crates/core/mesh-worker-net/src/kv_cache_type.rs`
> (12 tests). Argumento del nodo: `--kv-cache-type`.
>
> El ticket pedía añadir `--mla` y `--fp8` a `WorkerConfig` y pasarlas a `backend/llama_cpp.rs` y
> `backend/vllm.rs`. **Las tres cosas son imposibles en este repositorio**, y se comprobó antes de
> escribir código. Lo que sí existe se implementa, y es la misma palanca.

## 1. `--mla` no es una opción de motor

*Multi-head Latent Attention* es una **arquitectura del modelo**, no un interruptor. DeepSeek V2 y V3
la traen en sus pesos; un `.gguf` de Qwen o SmolLM no la trae y no hay forma de pedirla.

```console
$ llama-server.exe --help | grep -i mla
(sin resultados)
```

No es que falte el flag: es que **no puede existir**. Un modelo se entrenó con MLA o sin MLA, y eso
se decide descargando otro modelo. Añadir `--mla` a `WorkerConfig` habría creado una opción que no
hace nada, que es peor que no tenerla: el operador creería haber activado algo.

## 2. `--fp8` no existe en este build de `llama.cpp`

Los tipos de caché KV que el motor acepta, leídos de su propio `--help`:

```console
$ llama-server.exe --help | grep -A 2 "cache-type-k TYPE"
-ctk,  --cache-type-k TYPE              KV cache data type for K
                                        allowed values: f32, f16, bf16, q8_0, q4_0, q4_1, iq4_nl, q5_0, q5_1
```

**No hay `fp8`.** `vLLM` sí lo tiene (`--kv-cache-dtype fp8`), pero:

```console
$ python -c "import vllm"
ModuleNotFoundError: No module named 'vllm'
```

Y FP8 en `vLLM` exige GPU Hopper o Ada. Esta máquina no tiene ninguna de las dos.

## 3. Los backends son clientes HTTP, no lanzadores

```rust
// crates/core/mesh-worker-net/src/backend/llama_cpp.rs
pub fn new(url: &str, timeout: Duration) -> Result<Self, BackendError>
```

```rust
// crates/core/mesh-worker-net/src/backend/vllm.rs
pub fn new(url: &str, timeout: Duration) -> Result<Self, BackendError>
```

Los dos construyen un cliente contra un servidor **que ya está corriendo**. No hay `Command::new`, no
hay argumentos que pasar, porque **el nodo no arranca el motor**. «Pasar las flags al backend» no
tiene destino: el destino es el `docker-compose`, el script de arranque o la línea de órdenes del
operador.

## 4. Lo que sí existe: cuantizar el caché KV

`llama.cpp` permite `--cache-type-k` y `--cache-type-v`. Es la misma palanca que busca FP8 —menos
bytes por token guardado— con tipos que el motor soporta hoy. Y el ahorro es real:

| Tipo | Bytes por elemento | Ahorro frente a `f16` | Contexto en la misma VRAM |
| --- | --- | --- | --- |
| `f16` (omisión) | 2,0000 | 0 % | 1,00× |
| `q8_0` | 1,0625 | **46,9 %** | **1,88×** |
| `q4_0` | 0,5625 | **71,9 %** | **3,56×** |

Un caché `q8_0` deja **casi el doble** de contexto en la misma tarjeta. Un `q4_0`, más de el triple.

### El nodo declara, no pasa

```console
hecate-node serve ... --kv-cache-type q8_0
```

Ese argumento **no se envía al motor**. Se guarda en `WorkerConfig::kv_cache_type` y el nodo lo
publica, para que el plano de control sepa cuánto contexto cabe en esa célula. Quien arranca el motor
sigue siendo responsable de pasar `--cache-type-k q8_0 --cache-type-v q8_0`.

**Por qué declarar en vez de adivinar.** El nodo no puede saber qué caché usa un servidor al que sólo
le habla por HTTP: la API de `llama.cpp` no lo reporta. Adivinar sería peor que preguntar, porque el
plano de control planificaría contexto sobre una memoria que no existe.

### El coste de cuantizar no se mide aquí

`q8_0` y `q4_0` **pierden precisión** en el caché KV, y por tanto algo de calidad de generación. Medir
cuánto exige dos máquinas con distinta VRAM y una tanda de tareas por configuración. **Este ticket no
lo mide**: declara la palanca y el ahorro de memoria, que es aritmética, y deja la curva
calidad/memoria al prompt 48, como pedía el propio encargo.

Lo que sí se puede afirmar sin medir es la **dirección**: cuantizar el caché KV nunca mejora la
calidad, sólo la conserva o la empeora. Por eso el valor por omisión es `Auto`, que no cambia nada.

## 5. Qué combinación hace, y qué propiedad aparece

Toma el tipo de caché declarado (este ticket) y el compresor de contexto del ticket 5, que calcula un
presupuesto de términos para la célula receptora.

Aislado, el tipo de caché es una línea de configuración del motor. Aislado, el compresor reduce texto
a un presupuesto fijo. Juntos permiten algo que ninguno sabe: **el presupuesto de contexto depende de
la VRAM efectiva, y la VRAM efectiva depende del tipo de caché**.

```text
célula A: f16,  8 GB de caché  ->  contexto base 32 768 tokens
célula B: q8_0, 8 GB de caché  ->  contexto efectivo 61 600 tokens (1,88x)
```

Con el compresor del ticket 5 (que conserva el 100 % del recall con el 10 % del contexto), la célula B
puede recibir **casi el doble de documentos** por el mismo precio de memoria. El tejido no cambia de
forma: cambia lo que cada célula puede tragar, y el presupuesto se adapta porque es una propiedad del
receptor.

## 6. Lo que este ticket deja abierto

- **Nadie comprueba que el operador diga la verdad.** Si declara `q8_0` y arrancó el motor con `f16`,
  el plano de control planificará sobre memoria que no existe. Una comprobación exigiría que
  `llama.cpp` publicara su configuración de caché, y hoy no lo hace.
- **`MLA` queda como capacidad del modelo, no del nodo.** Si algún día se sirve un DeepSeek V3, la
  detección tendría que salir de los metadatos del `.gguf`, no de un flag.
- **La curva calidad/memoria de `q8_0` y `q4_0` no está medida.** Es el trabajo del prompt 48, y sin
  ella el operador no sabe si el ahorro le cuesta más de lo que gana.
- **`fp8` se implementaría con un `KvCacheType::Fp8`** en cuanto hubiera una GPU Hopper y `vLLM`
  instalado. El enum está preparado para ello: añadir una variante no rompe nada porque el valor por
  omisión es `Auto`.
