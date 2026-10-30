# El tokenizador de subpalabras: qué hay, qué se implementa y por qué

> **Decisión del ticket 1 del prompt 44.** Antes de escribir un BPE había que saber si el entorno
> ya traía uno. La respuesta se midió, no se supuso.

## 1. Inventario: no hay librería

| Paquete | Estado | Comprobación |
| --- | --- | --- |
| `tokenizers` (HuggingFace) | **no instalado** | `python -c "import tokenizers"` → `ModuleNotFoundError` |
| `sentencepiece` | **no instalado** | idem |
| `tiktoken` | **no instalado** | idem |

Y `pyproject.toml` declara sólo cuatro dependencias de ejecución:

```toml
dependencies = [
    "torch>=2.4",
    "grpcio>=1.66",
    "protobuf>=5.28",
    "numpy>=1.26",
]
```

No están en `[dev]` tampoco. **La decisión es implementar**, y no por preferencia: sería la primera
dependencia nueva que pide un ADR según la regla del proyecto, y para lo que hay que demostrar —que
con unidades que se repiten el objetivo pasa a ser aprendible— un BPE de 120 líneas basta. Añadir
una dependencia para ahorrarse esas líneas sería cambiar la superficie de instalación del proyecto
por comodidad.

## 2. Qué se implementa

`python/hecate/ncm_tokenizer/subword.py`: un BPE sobre UTF-8 con los **256 bytes** como vocabulario
base y fusiones aprendidas por frecuencia de pares adyacentes.

Dos decisiones que no son obvias y que conviene dejar escritas:

1. **Los símbolos son `bytes`, no enteros.** `b"a" + b"b"` concatena; `97 + 98` suma. Con enteros,
   las fusiones saldrían sin sentido. En la primera versión del instrumento del prompt 43 me pasó
   exactamente eso y hubo que rehacerlo.
2. **La fusión aplicada es siempre la de menor rango disponible**, no la primera que se encuentre
   recorriendo la palabra. Es lo que hace el resultado determinista e independiente del orden de
   recorrido; es la definición del algoritmo, no una optimización.

## 3. Qué NO es

- **No hay pre-tokenización con expresiones regulares** al estilo GPT-2 ni *byte-pair dropout*.
- **No hay normalización Unicode** (NFKC) ni vocabulario especial (`<|endoftext|>`, `[UNK]`).
- **No hay *token desconocido*, y es deliberado.** Lo que no está fusionado se emite byte a byte,
  así que `decode(encode(texto)) == texto` **para cualquier texto**, no sólo para el del corpus.
  Hay un test por cada caso raro (emoji, acentos, espacios dobles, tabuladores) y uno con texto
  fuera del corpus. Esa propiedad es la que hace que, más adelante, la «recuperación de bytes» sea
  una búsqueda en tabla y la pregunta se traslade a la cabeza.

## 4. La decisión de diseño que sí cambia el experimento: **no hay VQ sobre las subpalabras**

El prompt 44 pedía, en su ticket 3, «reentrenar el `NcmTokenizer` sobre subpalabras» llamando a
`train_codebooks()`. Al ir a hacerlo, la premisa no se sostiene:

- Un **VQ sobre subpalabras** añade una segunda pérdida sobre símbolos que ya son discretos. Con
  `vocab_size=4096` cada token son **12 bits**; un libro de 32 centroides × 3 etapas gasta **15**,
  así que comprime peor y encima puede equivocarse de token al reconstruir.
- Peor: rompe la propiedad que el diagnóstico del prompt 43 usó para justificar todo el cambio. Si
  hay VQ, `decode(código)` ya no es una búsqueda en tabla, y «la recuperación es el top-1» deja de
  ser cierto.

**Por eso el vocabulario hace de libro de códigos.** El camino queda:

```text
texto --BPE--> ids --Embedding--> [N, d_model] --bloques congelados--> [N, d_model] --cabeza--> logits
```

y `NcmCodeHead` se configura con `codebook_size = vocab_size` y `num_stages = 1`. Es decir: la
cabeza es un clasificador sobre el vocabulario, y `top-1` **es** la recuperación de bytes.

Consecuencia honesta: `NcmTokenizer.train_codebooks()` **no se llama en este camino**, y el ticket 3
no se ejecuta como estaba escrito. La parte que sí se hace es la que tenía sentido: entrenar y
guardar el tokenizador, y medir la compresión real del corpus.

## 5. Lo que este cambio NO arregla

El fragmento (`NcmLayerFragment`) es un transformer **congelado e inicializado por semilla**: nunca
se ha entrenado, ni aquí ni antes (`requires_grad_(False)` en todos sus parámetros, y ningún punto
del repositorio los actualiza). Quitar el VQ arregla **el objetivo**; no arregla **el transformador**.
Lo que aprende en este experimento es el *embedding* de entrada y la cabeza. El número que salga hay
que leerlo como «qué se puede sacar de un transformador aleatorio», que es una pregunta más
estrecha —y más fácil de fallar— que «¿puede la NCM generar lenguaje?».

Esa distinción se documenta en `docs/benchmarks/ncm-head-v2-training.md` junto al resultado, porque
es la que decide cómo se interpreta.
