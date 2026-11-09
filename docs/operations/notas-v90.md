# La nota por célula con el juez vigente (T21)

- **Ronda**: 90 · **Fase**: 2 · **Reglas**: R84, R96, R123, R136

## El artefacto

`examples/calidad-v90.json`, generado por `scripts/measure-calidad-v90.py` con **0 generaciones
nuevas** sobre las 840 respuestas de `examples/emergence-raw-v2.json`.

## Nota por célula · 140 tareas · 7 categorías × 20

| célula | nota | corrección | razonamiento | calibración |
| --- | ---: | ---: | ---: | ---: |
| `llama-3.2-3b` | **0,6180** | 0,6642 | 0,5056 | 0,7503 |
| `qwen2.5-3b` | **0,5265** | 0,6106 | 0,3634 | 0,6846 |
| `qwen2.5-0.5b` | 0,4890 | 0,4966 | 0,3860 | 0,6798 |
| `qwen2.5-coder-0.5b` | 0,4638 | 0,4537 | 0,3726 | 0,6666 |
| `smollm2-360m` | 0,4382 | 0,3467 | 0,4305 | 0,6369 |
| `smollm2-135m` | 0,3443 | 0,1814 | 0,4441 | 0,4702 |

**`qwen2.5-3b` falla en razonamiento (0,3634)**, y eso es lo que la hunde: su corrección es 0,6106
—segunda mejor del pool— pero el componente de razonamiento le pesa un 40 %.

`smollm2-135m` es el caso simétrico: **razonamiento 0,4441, por encima de `qwen2.5-3b`**, y corrección
0,1814. El juez de una componente no podía ver esa diferencia.

## Nota por categoría · el dato que decide

| célula | código | conoc. | creativ. | depurac. | matem. | razon. | herram. |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `llama-3.2-3b` | **0,7560** | **0,6294** | **0,3593** | **0,6123** | **0,7802** | 0,5385 | **0,6503** |
| `qwen2.5-3b` | 0,6364 | 0,5609 | 0,2926 | 0,4863 | 0,6623 | **0,5650** | 0,4823 |
| `qwen2.5-0.5b` | 0,6125 | 0,4613 | 0,3183 | 0,5354 | 0,6973 | 0,3431 | 0,4552 |
| `qwen2.5-coder-0.5b` | 0,5891 | 0,3411 | 0,3224 | 0,5644 | 0,6747 | 0,3354 | 0,4200 |
| `smollm2-360m` | 0,6442 | 0,2751 | 0,3082 | 0,5277 | 0,5826 | 0,3354 | 0,3944 |
| `smollm2-135m` | 0,5639 | 0,2440 | 0,2906 | 0,3682 | 0,2660 | 0,3544 | 0,3227 |

### La mejor célula por categoría

| categoría | mejor | nota |
| --- | --- | ---: |
| `codigo` | `llama-3.2-3b` | 0,7560 |
| `conocimiento` | `llama-3.2-3b` | 0,6294 |
| `creatividad` | `llama-3.2-3b` | 0,3593 |
| `depuracion` | `llama-3.2-3b` | 0,6123 |
| `matematicas` | `llama-3.2-3b` | 0,7802 |
| `razonamiento` | **`qwen2.5-3b`** | 0,5650 |
| `uso_herramientas` | `llama-3.2-3b` | 0,6503 |

**`llama-3.2-3b` gana 6 de 7 categorías.** La séptima la gana `qwen2.5-3b` por 0,0265 —y esa es la
única en la que la política activa es la mejor del pool.

## Lo que esto dice de la política activa

El sistema corre `constante_qwen2.5-3b`: **la misma célula para todas las tareas**. Con el instrumento
vigente, esa célula es la mejor en **1 de 7** categorías y la segunda en la media.

**No es que esté «mal ordenada»: es que la política no aprovecha el pool en ninguna categoría salvo
una.** Y el pool tiene un `Specialist` declarado en matemáticas y código (`llama-3.2-3b`, R94) que gana
justo en esas dos.

## Las comparaciones que NO se hacen (R123)

| cifra | banco | ¿se compara con la de arriba? |
| --- | ---: | --- |
| 0,6404 de `pool-v81.json` | **50 tareas · 3 categorías · sin calibración** | **no** |
| 0,6946 de esta muestra parcial | 50 tareas · 3 categorías · con calibración | no |
| 0,6180 de esta tabla | 140 tareas · 7 categorías · con calibración | es la de referencia |
| 0,5645 de `policies-ab-v39.json` | 140 tareas · 7 categorías, **juez retirado** | sí, como «antes» |

El detalle de la primera fila, en [`contraste-p1-v90.md`](contraste-p1-v90.md): **las 50 primeras
tareas son matemáticas, código y conocimiento, y nada más**; y `measure-specialist-v81.py` puntúa con
`puntuar_una`, que reparte el 0,20 de calibración 50/50 y sube la nota de esta célula 0,1514.
