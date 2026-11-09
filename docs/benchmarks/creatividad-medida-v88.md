# La creatividad, medida · P4 cumplida, y el tejido no supera a la mejor célula

> Ronda 88, fase 3 (T35–T42). **R119**, **R124** ([ADR 0147](../adr/0147-creativity-measured.md)).
>
> 120 generaciones reales sobre el banco de creatividad sellado en la ronda 86. Es la primera vez
> que ese banco se mide, después de dos rondas con `medido: false`.

## Lo que se midió

| | valor |
| --- | --- |
| banco | `examples/banco-creatividad-v86.json` |
| sello | `f58016597cbff7ea…` — **recalculado y cuadra** |
| tareas | 20 |
| células | 6 |
| generaciones | **120** |
| volcado | `examples/creatividad-raw-v87.json` (120 filas, 0 huecos) |

El adaptador (`scripts/measure-banco-creatividad.py`) verifica el sello **antes** de medir. El sello
se recalcula con `separators=(",", ":")` — la construcción del ADR 0141 — porque con los separadores
por defecto no reproduce el valor publicado y entonces no sería un sello, sería un número escrito a
mano.

## P4 · cumplida

> Declarada en el baseline: «el tejido llega a ≥0,70 en ≥3 de 20 tareas».

**Medido: 8 de 20.** Pedía 3.

| estrategia del tejido | nota media | aciertos ≥0,70 |
| --- | ---: | ---: |
| `seleccion` | 0,6148 | **8/20** |
| `consenso_numerico` | 0,6148 | **8/20** |
| `consenso_textual` | 0,6148 | **8/20** |
| `union_corroborada` | 0,5968 | 7/20 |

El cero de la ronda 86 **no era del banco**: era que no se había medido. Con generaciones reales, el
tejido resuelve el 40 % de las tareas de creatividad.

## Pero el tejido NO supera a la mejor célula

| célula | nota media | aciertos |
| --- | ---: | ---: |
| **`llama-3.2-3b`** | **0,6434** | **7/20** |
| `qwen2.5-3b` | 0,5892 | 3/20 |
| `qwen2.5-0.5b` | 0,5390 | 2/20 |
| `qwen2.5-coder-0.5b` | 0,5074 | 2/20 |
| `smollm2-360m` | 0,4205 | 0/20 |
| `smollm2-135m` | 0,4004 | 0/20 |

**El tejido gana a la mejor célula en `0 de 20` tareas.** Y esto hay que leerlo con cuidado:

- por **aciertos**, el tejido saca 8 contra los 7 de `llama-3.2-3b` → **+1**;
- por **nota media**, el tejido saca 0,6148 contra 0,6434 → **−0,0286**.

Es decir: el tejido cruza el umbral una vez más, pero su nota media es **peor**. La lectura honesta
es que **el tejido y la mejor célula están empatados dentro del ruido**, y que el tejido no
demuestra superioridad en este banco.

`0 de 20` tareas con `Δ > 0` tarea a tarea es un dato duro: **en ninguna tarea concreta el tejido
mejora a la mejor célula**. Cuando el tejido acierta donde la célula no, es porque la célula elegida
por confianza no era la mejor en esa tarea — no porque la composición aporte.

## Lo que esto significa para el eje de creatividad

La creatividad **no es uno de los cuatro ejes** de la fórmula (capacidad, cobertura, coherencia,
versatilidad). Se mide porque R114 la exige como banco independiente, y porque R59 pide un nivel por
eje. Su nivel:

| criterio de R59 | este caso |
| --- | --- |
| `manifiesta` | `p<0,05` en dos bancos ciegos |
| `manifiesta parcial` | diferencia medible con `p>0,05`, o un solo banco |
| **`no manifiesta`** | sin diferencia + cuello + plan |

Con **un solo banco** (el de creatividad no tiene réplica independiente) y con el tejido empatado
con la mejor célula, el nivel es **`manifiesta parcial`**: hay 8 de 20 resueltas, pero no hay
diferencia demostrable contra la mejor célula.

**No se puede declarar `manifiesta`**: haría falta un segundo banco de creatividad sellado, y no
existe. Construirlo es trabajo de la ronda 89, no de esta.

## El cuello, con nombre

El mismo que en matemáticas y razonamiento: **la calidad del pool**.

`smollm2-360m` y `smollm2-135m` sacan **0 de 20** cada una. `llama-3.2-3b` saca 7. Cuando cuatro de
las seis células están por debajo de 0,51 de media, componer entre ellas no puede superar a la que
acierta: solo puede diluirla.

Es el hallazgo que une las fases 2 y 3: **en los tres bancos medidos esta ronda, el cuello es el
mismo y no es el hardware.**

## Los dos defectos del instrumento, encontrados midiendo

1. **El adaptador de creatividad no traducía `categoria`.** `measure-emergence.py` la exige y el
   banco la trae por ítem, así que la corrida de 120 murió con `KeyError: 'categoria'` **antes de la
   primera generación**. Arreglado en el traductor, no en el medidor: el medidor tiene razón en
   exigirla.
2. **`--reanudar` no protegió del fallo anterior.** El `KeyError` ocurría en `cargar_tareas`, antes
   del bucle de reanudación, así que no había nada que reanudar. Es correcto: un fallo de carga del
   banco no se reanuda, se arregla.

## Lo que no mueve

**La capacidad sigue en 68,92.** La creatividad no entra en la fórmula. Lo que cambia es que el
banco deja de estar `medido: false` — dos rondas después.
