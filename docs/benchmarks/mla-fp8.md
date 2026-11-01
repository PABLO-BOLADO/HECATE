# MLA y FP8: las tres rutas, probadas

> Ticket 12 del prompt 56. Regla aplicada: *«el bloqueado por entorno se admite una sola vez
> por ticket, y solo si se demuestra que las tres rutas de desbloqueo han fallado»*.

## La premisa del ticket es falsa

El ticket pedía:

```bash
cmake -DLLAMA_MLA=ON -DLLAMA_FP8=ON
```

Se ejecutó, con el toolchain real de esta máquina. La respuesta de CMake:

```text
CMake Warning (unused-cli):
  Manually-specified variables were not used by the project:
    LLAMA_FP8
    LLAMA_MLA
```

**Las dos banderas no existen en llama.cpp.** No es que falte un compilador —`cmake`,
`ninja` y `g++` (MinGW64) están instalados y configuraron el proyecto en 9,8 s— es que el
proyecto no tiene esas opciones. Compilar con ellas produce exactamente el mismo binario.

Búsqueda que lo confirma:

```text
grep -ri 'LLAMA_MLA|option(.*MLA' CMakeLists.txt cmake/   → sin resultados
llama-server --help | grep -i 'mla|fp8'                   → sin resultados
```

## MLA

### Ruta A — llama.cpp precompilado

Existe un binario ya construido en `/c/hecate-engines/llama.cpp/build/bin/llama-server.exe`:

```text
version: 0.7.0-dev (build 1, commit 19cce69)
built with GNU 16.2.0 for Windows AMD64
```

Sus tipos de KV cache admitidos son `f32, f16, bf16, q8_0, q4_0, q4_1, iq4_nl, q5_0, q5_1`.
No hay opción de MLA y no hay FP8. **Falla.**

### Ruta B — build local con la bandera de MLA

Intentada y registrada arriba: la bandera no existe. **Falla, y la premisa queda refutada.**

### Ruta C — `transformers`, que sí implementa MLA

`transformers` 5.22.1 trae `DeepseekV2Config` / `DeepseekV2ForCausalLM`. Se instanció una
configuración diminuta (2 capas, `hidden_size=128`, `kv_lora_rank=32`, `v_head_dim=16`,
`qk_rope_head_dim=8`) y se leyó el KV cache **real**:

```text
capas=2 secuencia=16
capa0 keys=(1, 1, 16, 32)  values=(1, 1, 16, 8)
capa1 keys=(1, 1, 16, 32)  values=(1, 1, 16, 8)
mla_bytes_medido=5120
mha_bytes_equivalente=32768
ahorro_mla_pct=84.4
```

MLA no guarda K y V por cabeza: guarda un **latente** de rango `kv_lora_rank=32` más la
parte RoPE de 8 dimensiones. Frente a MHA con las mismas cabezas y dimensión, el KV cache
es 5 120 B contra 32 768 B: **84,4 % menos**.

**Funciona.** Y ojo con el número: la primera versión de `scripts/measure-mla-fp8.py`
calculaba el ahorro con una fórmula que contaba K y V por separado para MLA y daba **75 %**.
El tensor real da **84,4 %**. Se corrigió el script para calcular sobre lo medido.

### Lo que la ruta C **no** demuestra

Los pesos son aleatorios. El ahorro de MLA es estructural —depende de la arquitectura, no
del entrenamiento— así que el *cociente* es cierto. Que la calidad se mantenga **no se ha
medido y no se puede concluir de aquí**. Eso exige un checkpoint entrenado con MLA, y el más
pequeño disponible (DeepSeek-V2-Lite, 15,7 B) ocupa unos 31 GB, más de la RAM libre de esta
máquina (31,3 GB de 63,5 GB).

## FP8

### Ruta A — llama.cpp precompilado

La lista de tipos de KV cache no incluye FP8. `q8_0` es cuantización de bloque entera, **no**
es coma flotante de 8 bits: no tiene el mismo rango dinámico ni el mismo error. **Falla.**

### Ruta B — build con la bandera de FP8

La bandera no existe (misma advertencia de CMake). **Falla.**

### Ruta C — `torch.float8_e4m3fn` sobre el KV cache real

Se cogió el KV cache de `Qwen2.5-0.5B` (98 304 elementos) y se cuantizó a `float8_e4m3fn`:

| Medida | Sin escala | Con escala por tensor |
| --- | ---: | ---: |
| Bytes | 98 304 (de 393 216) | igual |
| Ahorro | **75,0 %** | 75,0 % |
| Error absoluto máximo | 7,9559 | 7,6900 |
| Error absoluto medio | **0,0333** | 0,0346 |
| Valores saturados | 0 | 0 |

Rango de los datos: mínimo −217,48, máximo 149,08. El máximo representable de `e4m3` es 448,
así que **los datos ya cabían**: no hay saturación que corregir.

**El escalado por tensor empeora el error** (0,0346 frente a 0,0333). Empujar los valores
hacia el techo del rango gasta mantisa sin ganar nada. Es un número incómodo porque la
receta habitual dice «escala siempre»; aquí no.

Error relativo medio: **2,68 %**.

## Veredicto del ticket 12

| Objetivo | Ruta A | Ruta B | Ruta C | Estado |
| --- | --- | --- | --- | --- |
| MLA | Falla | Falla (bandera inexistente) | **Funciona** (84,4 % menos KV) | **Desbloqueado** |
| FP8 | Falla | Falla (bandera inexistente) | **Funciona** (75 % menos, 2,68 % error) | **Desbloqueado** |

Ninguno de los dos queda bloqueado. El ticket se cerró por la ruta C, no por las que pedía.

## Lo que sigue sin medirse

- Si un 2,68 % de error relativo en el KV cambia **decisiones** de enrutado o de juicio. Eso
  es trabajo de los tickets 26, 31 y 33, y no se puede afirmar desde aquí.
- La calidad real de MLA con pesos entrenados.

Estas dos frases existen para que nadie cite este documento como prueba de que «FP8 es
suficiente». Prueba que **cabe en 8 bits a ese coste de error**, y nada más.

## Reproducir

```bash
.venv/Scripts/python.exe scripts/measure-mla-fp8.py mla
.venv/Scripts/python.exe scripts/measure-mla-fp8.py fp8
```
