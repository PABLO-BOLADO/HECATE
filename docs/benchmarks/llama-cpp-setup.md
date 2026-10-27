# Motor real: `llama.cpp` instalado, compilado y verificado

Todo lo de esta página se ejecutó en esta máquina el **2026-10-27**. Lo que no se pudo hacer está
marcado como tal, con el motivo.

## Qué se instaló

| Elemento | Valor |
| --- | --- |
| Repositorio | `https://github.com/ggml-org/llama.cpp` |
| Commit | `19cce6919992fdffd92e0ac152caaf1e2b8f254e` |
| Fecha del commit | `2026-10-27T17:06:40+01:00` |
| Versión que reporta el binario | `0.7.0-dev (build 1, commit 19cce69)` |
| Compilador | GNU 16.2.0 (MinGW-W64 x86_64-msvcrt-posix-seh) para Windows AMD64 |
| Backend | **CPU** (sin CUDA: no hay toolkit en esta máquina) |
| Binario | `llama-server.exe`, 18,5 MB |

Se instaló **fuera del repositorio**, en `C:\hecate-engines\`, para no arrastrar 4 000 ficheros al
árbol de HECATE ni a OneDrive.

## Comando de compilación

```bash
git clone --depth 1 https://github.com/ggml-org/llama.cpp C:/hecate-engines/llama.cpp
cd C:/hecate-engines/llama.cpp

cmake -B build -DCMAKE_BUILD_TYPE=Release \
    -DGGML_NATIVE=OFF -DLLAMA_BUILD_TESTS=OFF -DLLAMA_BUILD_EXAMPLES=OFF -DLLAMA_CURL=OFF \
    -DCMAKE_CXX_FLAGS="-D_WIN32_WINNT=0x0A00 -DWINVER=0x0A00 -DNTDDI_VERSION=0x0A000000" \
    -DCMAKE_C_FLAGS="-D_WIN32_WINNT=0x0A00 -DWINVER=0x0A00 -DNTDDI_VERSION=0x0A000000"

cmake --build build --config Release --target llama-server -j 16
```

### El fallo que hubo que resolver

El primer intento falló:

```
vendor/cpp-httplib/httplib.cpp:1708:9: error: '::CreateFile2' has not been declared;
did you mean 'CreateFileW'?
```

`cpp-httplib` llama a `CreateFile2` sin guarda de versión. En MinGW-w64 esa función sólo se declara
si `_WIN32_WINNT >= 0x0602`. Definirlo a `0x0A00` (Windows 10) resuelve el problema sin tocar el
código del proveedor. **No se parcheó ningún fichero de `llama.cpp`**: se pasó el define por
`CMAKE_CXX_FLAGS`.

## Modelo

| Elemento | Valor |
| --- | --- |
| Modelo | `Qwen2.5-0.5B-Instruct-GGUF` |
| Cuantización | `Q4_K_M` |
| URL | `https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/main/qwen2.5-0.5b-instruct-q4_k_m.gguf` |
| Tamaño | **468,6 MB** |
| SHA256 | `74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db` |

Se eligió el modelo más pequeño que sigue siendo un transformer real con tokenizador real: 0,5 B
en 6 GB de VRAM y 64 GB de RAM sobra, y lo que se quiere verificar es el **contrato de cableado**,
no la calidad. Un modelo mayor sólo añadiría minutos por petición sin cambiar ninguna conclusión.

## Arranque

```bash
llama-server -m models/qwen2.5-0.5b-instruct-q4_k_m.gguf \
    --port 8080 --host 127.0.0.1 -c 2048 --no-webui -t 6
```

Salida relevante:

```
srv    load_model: loading model 'models\qwen2.5-0.5b-instruct-q4_k_m.gguf'
srv  server_on_li: listening on http://127.0.0.1:8080
```

## Contrato verificado

| Ruta | Método | Resultado |
| --- | --- | --- |
| `/completion` | POST | `content` + `timings.predicted_n` + `timings.predicted_ms` |
| `/v1/completions` | POST | dialecto OpenAI: `choices[0].text`, `usage.completion_tokens` |
| `/health` | **GET** | `{"status":"ok"}` |
| `/health` | POST | **404** ← ver el hallazgo de abajo |

Ejemplo real de `/completion` con `n_predict: 20`:

```
content:  ¿Cómo te va? ¿Qué te ha pasado? ¿Qué te espera? ¿Qué te espera
tokens:   20
ms:       1486.998
```

---

## Hallazgo: la salud del nodo se pedía con el método equivocado

Este es el resultado más valioso de instalar el motor, y no se habría encontrado sin él.

`LlamaCpp::health()` hacía `POST /health`. El servidor real contesta **404** a un `POST` en esa
ruta, porque `/health` se sirve como `GET`. Un 404 es **indistinguible** de «el motor no está»: el
nodo se habría declarado caído estando perfectamente sano, y el orquestador habría reintentado
contra un motor que funcionaba.

Por qué no lo detectó nada antes: el `mock` en proceso aceptaba cualquier método HTTP en cualquier
ruta. La prueba de salud «pasaba» contra un mock que no tenía opinión sobre el método. Es
exactamente el tipo de defecto que un doble de pruebas puede ocultar durante años.

**Corregido:** se añadió `http::get` al cliente, `LlamaCpp::health()` lo usa, y hay dos tests de
regresión —uno que comprueba que la petición empieza por `GET` y otro que documenta que un `POST`
en esa ruta da 404—. El mismo defecto estaba en `openai.rs` (`POST /v1/models`); allí se corrigió
por especificación, no por medición, porque `vLLM` y `MLC` no están instalados.

## Qué queda sin medir aquí

| Pendiente | Motivo |
| --- | --- |
| Backend CUDA | no hay CUDA toolkit en esta máquina |
| Un modelo que no quepa en CPU | el de 0,5 B cabe entero; el régimen de memoria no se ejerce |
| Calidad de generación | fuera de alcance: se verifica el cableado, no el modelo |
| `vLLM` y `MLC` reales | no instalados; su contrato se verifica contra servidores en proceso |

Los resultados de latencia con este motor están en
[`backend-federation-real.md`](backend-federation-real.md) y
[`host-guarantee.md`](host-guarantee.md).
