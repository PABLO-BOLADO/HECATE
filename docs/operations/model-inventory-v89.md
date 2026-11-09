# El inventario de modelos, leído del disco (T46–T47)

> **Se lee del disco, no de una lista escrita a mano.** Un modelo que está y no se usa es una
> **decisión pendiente**, no un recurso. Y un inventario que se copia de una tabla puede mentir sin que
> nadie lo note.

## 1 · Lo que hay

`C:/hecate-engines/models`, leído por `scripts/measure-pool-v89.py`:

| fichero | GiB | ¿en el arnés? | rol |
| --- | ---: | --- | --- |
| `Llama-3.2-3B-Instruct-Q4_K_M.gguf` | 1,88 | sí | `Multipotential` |
| `qwen2.5-3b-instruct-q4_k_m.gguf` | 1,96 | sí | **`Specialist`** |
| `qwen2.5-coder-1.5b-instruct-q4_k_m.gguf` | **1,04** | **no** | — |
| `qwen2.5-0.5b-instruct-q4_k_m.gguf` | 0,46 | sí | `Reserve` |
| `qwen2.5-coder-0.5b-instruct-q4_k_m.gguf` | 0,46 | sí | `Reserve` |
| `SmolLM2-360M-Instruct-Q4_K_M.gguf` | 0,25 | sí | `Reserve` |
| `SmolLM2-135M-Instruct-Q4_K_M.gguf` | 0,10 | sí | `Reserve` |
| **total** | **6,15 GiB** | 6 de 7 | — |

**Un fichero fuera del arnés.** Se mide en §3; no se declara fuera sin medirlo.

## 2 · El binario

```
C:/hecate-engines/llama.cpp/build/bin/llama-server.exe
version: 0.7.0-dev (build 1, commit 19cce69), GNU 16.2.0, Windows AMD64
```

**No se descarga nada** (R41, R10). El inventario **documenta** lo que hay, no pide lo que falta.

## 3 · La célula que estaba en disco y no en el arnés (T47)

`qwen2.5-coder-1.5b`: 1,04 GiB, presente desde el 7 de noviembre, **fuera de `CELULAS`**.

**Se midió**, con el protocolo **copiado** del arnés para que la fila sea comparable (R3): mismo
`system`, temperatura 0, semilla 7, mismos `max_tokens` 96, misma confianza `exp(media logprob)`.
**140 generaciones**, dentro del presupuesto de R124.

| medición | valor |
| --- | ---: |
| aciertos sola | **53 / 140** |
| tokens que aporta | 4 122 |
| latencia media | 286,7 ms |
| generaciones | **140** |
| errores | **0** |

### La decisión

| configuración | aciertos | componen | tokens |
| --- | ---: | ---: | ---: |
| pool de 2 (`llama-3.2-3b` + `qwen2.5-3b`) | **63** | 8 | 8 615 |
| pool de 2 **+ `qwen2.5-coder-1.5b`** | **60** | **20** | 12 737 |
| Δ | **−3** | **+12** | **+4 122** |

**Queda fuera.** Acierta 53 —más que tres de las seis células del arnés— y **empeora el pool**.

**Y la fila enseña lo que la ronda entera documenta:** `componen` sube **12** mientras los aciertos
bajan **3**. Una célula que hace componer más puede empeorar el resultado. Contar contribuciones
supervivientes no es contar aciertos.

**El criterio se declaró antes de mirar el resultado:** entra si **sube los aciertos del pool de 2**.
`componen` no cuenta. Si el criterio se hubiera elegido después, la decisión habría sido la contraria.

## 4 · Por qué no se reasigna el rol para poder medir la matriz

`llama-3.2-3b` acierta **59** y `qwen2.5-3b` **58**. La tentación es declarar `Specialist` al primero
para tener dos y poder medir la matriz A/B/C/D.

**No se hace.** R94/R100 piden par `(modelo, nicho)` **único y medido**: un rol se gana con la
evidencia de un nicho, no con el recuento global. R76 dice que con menos de dos `Specialist` la matriz
es **degenerada** y **no se mide**, y reasignar el rol para saltarse R76 sería rellenar un hueco con
una etiqueta.

## 5 · Reproducir

```bash
.venv/Scripts/python.exe scripts/measure-pool-v89.py       # inventario desde el disco
.venv/Scripts/python.exe scripts/measure-celula-1.5b-v89.py   # 140 generaciones
.venv/Scripts/python.exe scripts/decide-pool-1.5b-v89.py      # la decisión, con la cifra
```
