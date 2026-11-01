# Acceso a logits y estados ocultos sin el servidor HTTP

> Tickets 10 y 11 del prompt 56. Cierra el bloqueo que el ADR 0032 registró como
> «bloqueado por entorno» en la v3.8.0.

## La premisa que había que comprobar antes de escribir código

El ADR 0032 clasificó diez tickets como bloqueados porque la API HTTP de `llama-server` no
devuelve logits. La premisa implícita era: *si el transporte no los da, no hay forma de
obtenerlos*. **Esa premisa es falsa.**

El bloqueo era del transporte, no del backend:

```text
llama-server  →  HTTP  →  solo tokens generados y usage
transformers  →  Python  →  logits, hidden_states, past_key_values
```

## Lo que también era falso

El encargo del prompt 56 daba por hecho que `transformers` estaba instalado. No lo estaba:

```text
ModuleNotFoundError: No module named 'transformers'
```

Se instaló (`transformers` 5.22.1 sobre `torch` 2.15.0+cpu) y se comprobó que HuggingFace es
accesible desde esta máquina. Sin esa comprobación el desbloqueo no existiría: la ruta A
era «usar el backend que ya tienes», y había que descargar los pesos.

## El módulo

`python/hecate/runtime/model_access.py`:

```python
from hecate.runtime.model_access import AccesoAlModelo

acceso = AccesoAlModelo()                     # float32 por omisión
salida = acceso.analizar("Cuanto es 2 + 2?")

salida.logits            # (1, 9, 151936)  distribución del siguiente token por posición
salida.estados_ocultos   # 25 tensores (1, 9, 896)  embeddings + 24 bloques
salida.claves            # 24 tensores (1, 2, 9, 64)  una K por capa
salida.valores           # lo mismo para V
salida.tokens            # los ids de entrada, para cruzar con la respuesta
```

La única sorpresa de API fue el KV cache. En `transformers` 5.x `past_key_values` es un
`DynamicCache`, **no una tupla de tuplas**, y no es subindexable:

```text
out.past_key_values[0][0]
TypeError: 'DynamicCache' object is not subscriptable
```

La forma que funciona es iterar las capas:

```python
claves = tuple(capa.keys for capa in salida.past_key_values.layers)
```

## Coste medido

`Qwen/Qwen2.5-0.5B`, 494,0 M de parámetros, CPU, pesos ya en caché local:

| Medida | Valor |
| --- | --- |
| Carga (pesos cacheados) | 6,79 s |
| Extracción, 65 tokens, caliente | 1,736 s |
| RSS antes de cargar | 249 MB |
| RSS con el modelo cargado | 2436 MB |
| Logits | `(1, 65, 151936)` |
| Capas ocultas | 25 (la última `(1, 65, 896)`) |
| Capas de KV | 24 |
| KV cache, 65 tokens | 1,60 MB → 24,0 KB por token |

## El número incómodo: `liberar()` no libera

La primera versión de `liberar()` decía en su docstring que *«suelta el modelo para
recuperar la memoria»*. Se midió y es falso en `float32`:

```text
base=249  pico=2436  tras_liberar=2378  recuperado=58  residual=2129
```

Se recuperan 58 MB de 2187. El método suelta las referencias; el sistema operativo no
reclama las páginas del fichero de pesos. **La premisa «cargar seis células una detrás de
otra en el mismo proceso» no se sostiene** con `float32`: seis células son ~13 GB.

En `bfloat16` la misma medición da:

```text
base=250  pico=1446  tras_liberar=396  recuperado=1050  residual=146
```

| Precisión | Pico sobre la base | Residual tras `liberar()` |
| --- | --- | --- |
| `float32` | +2187 MB | +2129 MB |
| `bfloat16` | +1196 MB | +146 MB |

## Pero `bfloat16` no es gratis

Se compararon los logits del último token contra `float32` con
`scripts/measure-logit-fidelity.py`:

```text
max_abs=0.1891
media_abs=0.0346
top1_igual=True
top5_iguales=False
top5_f32 =[220, 481, 28286, 362, 3984]
top5_bf16=[220, 481, 28286, 362,  760]
```

El top-1 y los cuatro primeros coinciden; el quinto ya no, y los logits se mueven hasta
0,19 en valor absoluto.

**Regla que se deriva de esto:** `bfloat16` sirve para *elegir*, no para *medir*. Cualquier
cifra que dependa del valor del logit —temperaturas, umbrales de probabilidad, la cota de
Clopper-Pearson de 0,2421— tiene que salir de `float32`. Lo que solo necesite saber qué
token gana puede correr en `bfloat16` y ahorrarse 1 GB por célula.

## Qué desbloquea

Estos tickets dejan de estar bloqueados porque ya existe la señal que necesitan:

| Ticket | Necesita | Señal |
| --- | --- | --- |
| 26 | NCM sobre KV cache | `claves`, `valores` |
| 29 | ConsRoute: predecir la célula sin generar | `estados_ocultos` |
| 30 | TaMP: extraer la respuesta del grande | `logits` |
| 31 | SnapMLA | `claves`, `valores` |
| 32 | DASD | `logits` |
| 33 | Compresión de contexto | `claves`, `valores` |

## Cómo se comprueba

```bash
.venv/Scripts/python.exe -m pytest tests/python/test_model_access.py -q
```

7 tests en 17 s. Se marcan como `slow` y **se saltan solos** si el modelo no se puede
descargar (sin red y sin caché), para que la suite del plano de datos corra sin 1 GB de RAM.
Cobertura del módulo: 98 %; cobertura global: 93,93 % (umbral 70 %).
