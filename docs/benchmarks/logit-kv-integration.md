# Integración del acceso a logits y KV cache: coste medido

> Ticket 13 del prompt 56. Requiere los tickets 10 y 11, ya en `main` (`bd39b4e`).

## Qué se mide y por qué

Desbloquear una señal no sirve de nada si su coste la hace inútil en el bucle del
organismo. Este informe mide las tres cosas que deciden si el acceso es usable:

1. **Cuánto tarda en cargar** — si son minutos, no entra en un bucle de decisión.
2. **Cuánto tarda en extraer** — es el coste por tarea, el que se paga mil veces.
3. **Cuánta memoria ocupa y cuánta devuelve** — decide cuántas células caben.

Se mide con `Qwen/Qwen2.5-0.5B` (494,0 M de parámetros), CPU, 65 tokens de entrada,
pesos ya en la caché local de HuggingFace.

## Tabla

| Medida | `float32` | `bfloat16` | Cociente |
| --- | ---: | ---: | ---: |
| Parámetros | 494,0 M | 494,0 M | — |
| Tokens de entrada | 65 | 65 | — |
| Carga (pesos cacheados) | 8,16 s | 7,92 s | 1,03× |
| **Extracción, por pasada** | **3,025 s** | **0,786 s** | **3,85×** |
| RSS base | 249 MB | 249 MB | — |
| RSS pico | 2435 MB | 1437 MB | 1,69× |
| RSS tras `liberar()` | 2389 MB | 399 MB | 5,99× |
| **Residual sobre la base** | **+2140 MB** | **+150 MB** | **14,3×** |
| KV cache, 65 tokens | 1,60 MB | 0,80 MB | 2,0× |

Comando que produce cada fila:

```bash
.venv/Scripts/python.exe scripts/measure-logit-kv-integration.py float32
.venv/Scripts/python.exe scripts/measure-logit-kv-integration.py bfloat16
```

## Los tres números que cambian decisiones

### 1. `bfloat16` es 3,85× más rápido, no solo más pequeño

Lo esperado era la mitad de memoria. Lo que no se esperaba es que la extracción pase de
3,025 s a 0,786 s. **No se ha aislado la causa.** La hipótesis más plausible es que el cuello
no sea el ancho de banda sino el conjunto de instrucciones que `torch` elige por precisión en
esta CPU, pero no se ha medido con un perfilador y por tanto queda como hipótesis, no como
hecho. Lo que sí es un hecho medido y reproducible es el cociente.

Consecuencia: **para el bucle del organismo, `float32` no es viable.** 3 s por pasada
multiplicado por 840 filas del banco son 42 minutos solo de extracción.

### 2. `liberar()` solo funciona en `bfloat16`

En `float32` se recuperan 55 MB de 2186. En `bfloat16`, 1047 de 1188. La diferencia no es
del código —es el mismo método— sino de cómo el sistema cuenta las páginas del fichero de
pesos. Está documentado en `docs/operations/logit-access.md` porque la primera versión del
docstring afirmaba lo contrario.

Consecuencia: **seis células simultáneas necesitan `bfloat16` (6 × 1,44 GB ≈ 8,6 GB) o
procesos separados con `float32`.** Dentro de un proceso en `float32` no caben.

### 3. `bfloat16` no es gratis en fidelidad

Medido con `scripts/measure-logit-fidelity.py`:

```text
max_abs=0.1891   media_abs=0.0346
top1_igual=True  top5_iguales=False
top5_f32 =[220, 481, 28286, 362, 3984]
top5_bf16=[220, 481, 28286, 362,  760]
```

La decisión de *qué token gana* se conserva. El *valor* del logit se mueve hasta 0,19.

## Regla operativa que se deriva

| Uso | Precisión | Motivo |
| --- | --- | --- |
| Elegir célula, enrutar, predecir | `bfloat16` | solo se compara el orden; 3,85× más rápido |
| Medir probabilidades, umbrales, cotas | `float32` | 0,19 de error absoluto invalida el umbral |
| Paridad exacta con el fixture | `float32` | `assert_eq!` no admite aproximaciones |

Esto no es una preferencia de estilo: el umbral de Clopper-Pearson publicado en la v3.7.0
es **0,9746** y la cota **0,2421**. Un error de 0,19 en el logit atraviesa ese umbral.

## Estado de los tickets de la fase C

| Ticket | Estado | Evidencia |
| --- | --- | --- |
| 10 · logits y estados ocultos | **Hecho** | `model_access.py`, 7 tests, cobertura 98 % |
| 11 · KV cache | **Hecho** | 24 capas, 24,0 KB por token, verificado a mano |
| 12 · MLA / FP8 | Pendiente | requiere las tres rutas de desbloqueo |
| 13 · benchmark de integración | **Hecho** | este documento |
