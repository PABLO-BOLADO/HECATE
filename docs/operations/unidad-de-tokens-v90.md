# La unidad de `tokens_por_tarea`, decidida con aritmética (v90 · T34)

> **Artefacto de T34.** El §8 del prompt 90 mezcla dos magnitudes que se llaman igual. Antes de
> comparar nada hay que decidir cuál es la del ítem, y eso no se opina: se calcula.
>
> No gasta generaciones: usa el volcado que ya existe.

## 1 · Las dos cifras que se llaman «tokens»

| artefacto | campo | qué cuenta |
| --- | --- | --- |
| `examples/policies-ab-v39.json` | `constante_qwen2.5-3b.tokens` | lo que la célula **entrega** en una generación |
| `examples/pool-marginal-v89.json` | `pool_completo.tokens` | lo que el sistema **consume** consultando seis células |
| `examples/pool-decision-1.5b-v89.json` | `pool_de_dos.tokens` | lo que **consume** consultando dos |

Una es la respuesta; las otras dos son el gasto de decidir cuál es la respuesta. **No son la misma
magnitud** y compararlas es el error que R123 prohíbe.

## 2 · La aritmética que lo decide

Con los tokens por tarea de cada célula y el gasto de dos células:

```
pool_de_dos.tokens / 140        =  61,54
suma de las dos células         =  61,54      ← 20,21 + 41,33
coinciden: True

pool_completo.tokens / 140      = 241,81
suma de las SEIS células        = 241,81      ← 20,21+41,33+31,74+30,67+42,02+75,84
```

**La igualdad es exacta.** Si `pool_de_dos` contara lo entregado y no lo consumido, no daría la suma de
las dos células: daría la de una. Contar las dos sin excepción es la firma de que cuenta **el gasto de
consultar**, incluidas las respuestas que se descartan.

## 3 · Y los tokens por célula se reproducen desde el volcado crudo

`emergence-raw-v2.json` guarda los `tokens` de las 840 respuestas. La media por célula coincide con lo
declarado hasta la centésima:

| célula | declarado | del volcado | |
| --- | ---: | ---: | --- |
| `llama-3.2-3b` | 41,30 | 41,33 | ✔ |
| `qwen2.5-0.5b` | 31,70 | 31,74 | ✔ |
| `qwen2.5-3b` | 20,20 | 20,21 | ✔ |
| `qwen2.5-coder-0.5b` | 30,70 | 30,67 | ✔ |
| `smollm2-135m` | 75,80 | 75,84 | ✔ |
| `smollm2-360m` | 42,00 | 42,02 | ✔ |

Las seis. Es la misma unidad, y está reproducida antes de usarla.

## 4 · Cuál lee el ítem

`scripts/compute-capacity.py` lee:

```python
"tokens_por_tarea": estado_por_meta(float(activa["tokens"]), META_TOKENS),
```

es decir `policies-ab-v39.json` → **la respuesta entregada, de una célula**. `META_TOKENS = 15,0`,
`estado_por_meta` vale `min(1, meta/tokens)` y con 20,21 da **0,7423**.

**El ítem mide lo que el sistema entrega por tarea, no lo que gasta en decidir.** Es coherente con su
nombre y con su peso (0,03): no es una medida del coste del tejido, es una medida del coste de la
respuesta. El coste del tejido lo cobra `cobertura_coste`, que divide por lo resuelto.

## 5 · La consecuencia, que ya está medida

Si el pool de 2 se adoptara, el ítem **no** leería los 61,54 consumidos: leería los tokens de la célula
entregada. Y ahí aparece el problema que el §8 no veía:

| política de entrega | tokens/tarea | estado del ítem | nota | calidad | tokens | neto |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| hoy (`qwen2.5-3b` constante) | 20,21 | 0,7423 | 0,5265 | — | — | — |
| pool de 2, entregar la ganadora | 37,62 | 0,3987 | 0,6454 | +0,475 | **−1,031** | **−0,555** |
| pool de 2, la más barata si empatan | **30,48** | **0,4921** | 0,6190 | +0,370 | **−0,750** | **−0,381** |

Con el juez de tres componentes la ganadora suele ser `llama-3.2-3b`, que gasta **el doble**. Entregar
sus respuestas **sube la calidad y encarece la respuesta**, y el ítem lo cobra.

La mejor de las dos políticas del pool **pierde 0,381 puntos** en los dos ítems que dependen de esto.
Es el número que T37 pone al lado de la calidad, y está en `contraste-p3-v90.md`.

**Y P3 se falsa**: la predicción era `estado ≥ 0,90` (≤ 16,67 tokens por tarea) y lo medido es
**0,4921**, por debajo incluso del criterio de falsación de 0,80.

## 6 · Lo que este documento NO afirma

- **No afirma que consultar dos células cueste 61,54 en el ítem.** Cuesta eso en cómputo real (3,05×
  la energía y el tiempo de una generación), y ese coste lo cobra `latencia_p50` y `cobertura_coste`,
  no `tokens_por_tarea`.
- **No propone cambiar el ítem.** Que el ítem mida lo entregado es correcto: si midiera lo consumido,
  un sistema que consulta cien células bajaría la nota **sin que su respuesta empeore**, y eso premiaría
  no trabajar (ADR 0118).

## 7 · Reproducirlo

```bash
.venv/Scripts/python.exe scripts/measure-calidad-v90.py   # emite los tokens por célula
.venv/Scripts/python.exe scripts/contraste-p3-v90.py      # el neto del pool de 2
```
