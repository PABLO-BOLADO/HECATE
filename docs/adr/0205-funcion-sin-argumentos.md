# ADR 0205 · La función que decía convertir y no miraba sus argumentos (R160)

- **Fecha:** 2026-11-13
- **Ronda:** 94
- **Estado:** aceptado
- **Reabre:** [ADR 0200](0200-meta-units.md) (la unidad de la meta, ronda 93)

## 1 · Qué se publicó

El [ADR 0200](0200-meta-units.md) cerró un defecto real: el ítem `throughput` dividía **0,5534
tareas/s** entre una meta de **40 tokens/s**, un cociente entre magnitudes distintas. La corrección
separó la unidad y la capacidad subió **+0,84** (de 68,23 a 69,07).

Y publicó, en `examples/throughput-v92.json` y en el acta de la ronda 93, este número:

    throughput_en_tokens_por_segundo(0.5534, 28.60) = 17.2919 tok/s

con la explicación de que era «el agregado sobre las 20 muestras, leído del artefacto».

## 2 · Qué medía de verdad

La función tenía esta forma:

```python
def throughput_en_tokens_por_segundo(tareas_por_s, tokens_por_tarea) -> float:
    ruta = EJEMPLOS / "throughput-v92.json"
    if ruta.is_file():
        return float(datos["por_configuracion"]["con_instruccion"]["throughput_agregado_t_s"])
    if tokens_por_tarea <= 0:
        return 0.0
    return tareas_por_s * tokens_por_tarea
```

**Los dos argumentos no intervenían.** Medido en la ronda 94, con el artefacto presente:

| llamada | devuelve |
| --- | ---: |
| `T(0.5534, 28.60)` | **17.2919** |
| `T(0.9, 40.0)` | **17.2919** |

**Una función cuyos argumentos no cambian su salida no es un instrumento: es una constante con dos
argumentos decorativos.** Y no había ningún test que lo viera, porque el test que existía comprobaba
el **valor** de la salida, no su **dependencia** de la entrada.

Es la misma clase de defecto que la ronda 87 encontró tres veces: un campo que se publica y no se lee.
Aquí el campo era el argumento, y el que no se leía era el **parámetro**.

## 3 · Cuánto valía el error

El arreglo **baja** la cifra, y eso hay que decirlo antes que nada:

| lectura | tokens/s | estado | procedencia |
| --- | ---: | ---: | --- |
| lo que la fórmula cobraba | **17,2919** | 0,432297 | constante del artefacto v92, leída sin mirar argumentos ni ronda |
| la conversión honesta | **15,8272** | 0,395681 | `0,5534 tareas/s × 28,60 tok/tarea`, del mismo artefacto v92 |

**Δ = −0,07 puntos.** La ronda 93 se había regalado una décima leyendo un artefacto caducado: el
`17,2919` era más favorable que el cociente real de sus propios argumentos.

### Y hay una tercera lectura, que NO se cobra

| lectura | tokens/s | estado | n | modelo declarado |
| --- | ---: | ---: | ---: | --- |
| medición con el contrato v93 (tope 512, `completion-crudo`) | **44,7366** | **1,000000** (saturada) | **35** | **no lo declara** |

**Cobrarla ahora sería hacer con el `throughput` exactamente lo que H1 denuncia con la nota:** tomar
un subconjunto de 35 tareas como si fuera el banco. Y hay un segundo motivo, que el §8 del prompt 94
anticipaba: **el artefacto v93 no declara el modelo** mientras el v92 declara
`qwen2.5-coder-1.5b-instruct-q4_k_m.gguf`. R142 exige que el instrumento se parezca al producto: sin
el modelo declarado **no se puede afirmar que sea el mismo sistema**.

**Lo que falta, con su cifra:** si la fase 4 mide las 140 tareas canónicas con el contrato v94 **y el
modelo declarado**, y la lectura de 44,74 tok/s se confirma, el ítem pasa de 0,395681 a 1,000000 y
gana **+1,2086 puntos**. Se publica como pendiente, no como cobrado.

## 4 · Qué cambia

1. **`throughput_en_tokens_por_segundo` convierte, nada más.** `tareas_por_s × tokens_por_tarea`, con
   cero explícito si el factor no es positivo. Es un instrumento.
2. **La lectura del artefacto es otra función**: `_artefacto_de_throughput()` **solo** devuelve un
   fichero de la ronda vigente (`throughput-v{RONDA_ACTUAL}.json`). Un artefacto de otra ronda no se
   devuelve: es una fuente caducada (R123, R159).
3. **`ronda_del_artefacto_de_throughput()` y `fuente_del_throughput()`** publican qué se leyó y de
   dónde. El ítem `throughput` escribe la fuente en su campo `fuente`, así que la cifra ya no puede
   aparecer sin procedencia.
4. **`examples/throughput-v94.json`** publica las **tres** lecturas con su `n`, su ronda, su modelo y
   su comparabilidad, y declara cuál es la vigente **con el criterio escrito antes de mirar cuál es la
   cómoda**: la única que usa el mismo banco (140 tareas) que el resto de los ítems del contrato.
5. **R160 con dientes:** `tests/python/test_compute_capacity_throughput.py` (6 tests) y el paso
   `--solo-funcion-con-args` de la puerta, que exige **dos entradas distintas** en el test de cada una
   de las tres funciones de conversión. Se demostró en rojo: `EXIT=1` con
   «`estado_por_meta_inversa` aparece 0 vez/veces en el test».

## 5 · Qué conclusión se reabre, y con qué precio (R158)

**La conclusión de la ronda 93 «el `throughput` recupera su unidad: 0,013835 → 0,432297» se reabre.**

| qué se dijo | qué se sostiene |
| --- | --- |
| «el ítem dividía tareas entre tokens y ahora no» | **se sostiene**: el defecto de unidad era real y está cerrado |
| «el margen cobrado es +0,8369» | **se sostiene en su mayor parte**, pero **0,07 de esos puntos venían de un artefacto caducado** |
| «0,432297 es el cociente de sus argumentos» | **no se sostiene**: era una constante del fichero de la ronda 92 |

**El precio de haberlo publicado sin comprobarlo: 0,07 puntos de capacidad que no estaban medidos.** No
es una cifra grande; el defecto sí lo es, porque **el mismo patrón puede estar en cualquier función de
conversión del repositorio** y esta ronda solo ha mirado tres.

**Y la corrección se publica en la dirección incómoda.** Una ronda que arregla un instrumento y
publica una subida no ha arreglado nada: ha cambiado la regla de medida a su favor. Esta lo arregla,
**baja 0,07** y lo escribe antes de buscar la palanca que la suba.

## Consecuencias

1. **La fuente vigente del `throughput` es la conversión**, no el agregado de una ronda anterior.
2. **La subida de +1,2086 queda pendiente de la fase 4** y su condición está escrita:
   140 tareas canónicas, contrato v94, modelo declarado.
3. **`examples/throughput-v92.json` queda marcado `superado_por`** (R123) y la fórmula ya no lo abre:
   las dos únicas menciones que quedan en `compute-capacity.py` son docstrings que explican el defecto.
