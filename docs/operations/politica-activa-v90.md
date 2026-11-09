# La política activa · qué celda corre de verdad (v90 · T22)

> **Artefacto de T22.** Cierra la pregunta que T19 dejó abierta: el ítem
> `calidad_del_banco` publica **una** nota, y hay seis celdas. ¿Cuál?
>
> Comando: `.venv/Scripts/python.exe scripts/measure-calidad-v90.py`
> Fuente: `examples/emergence-raw-v2.json` (840 respuestas, 140 tareas × 6 celdas).

## 1 · La respuesta, en una línea

**`qwen2.5-3b`**, y **no** porque sea la mejor: porque es la que sirve la petición. El ítem mide
lo que el sistema **entrega**, no lo que podría entregar si eligiera la mejor celda en cada tarea.

La fórmula lo dice de forma explícita en `scripts/compute-capacity.py:909`:

```python
"calidad_del_banco": (
    float(activa["nota"]),
    "examples/policies-ab-v39.json -> constante_qwen2.5-3b.nota",
),
```

`activa` es la política `constante_qwen2.5-3b`. La constante se resuelve en la línea anterior del
script y es, literalmente, la celda que el router deja correr.

## 2 · Las seis celdas, con el juez vigente

Umbral de acierto del juez: **0,70**. Denominador: **140 tareas** (7 categorías × 20).

| # | celda | nota antes | nota ahora | Δ | corrección | razonamiento | calibración | acierto | tokens/tarea |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | `llama-3.2-3b` | 0,4578 | **0,6180** | **+0,1602** | 0,6642 | 0,5056 | 0,7503 | 0,4000 | 41,33 |
| 2 | `qwen2.5-3b` | 0,5645 | **0,5265** | **−0,0380** | 0,6106 | 0,3634 | 0,6846 | 0,3143 | 20,21 |
| 3 | `qwen2.5-0.5b` | 0,4015 | 0,4890 | +0,0875 | 0,4966 | 0,3860 | 0,6798 | 0,2571 | 31,74 |
| 4 | `qwen2.5-coder-0.5b` | 0,4109 | 0,4638 | +0,0529 | 0,4537 | 0,3726 | 0,6666 | 0,2286 | 30,67 |
| 5 | `smollm2-360m` | 0,3748 | 0,4382 | +0,0634 | 0,3467 | 0,4305 | 0,6369 | 0,1857 | 42,02 |
| 6 | `smollm2-135m` | 0,2860 | 0,3443 | +0,0583 | 0,1814 | 0,4441 | 0,4702 | 0,0214 | 75,84 |

Cinco de las seis celdas **suben** con el juez de tres componentes. La única que baja es,
precisamente, la activa: **−0,0380**.

## 3 · Por qué el ítem no lee la mejor celda

Sería fácil leer 0,6180 en vez de 0,5265. Son **+0,366 puntos** de capacidad, y sería un número
falso por tres motivos, cada uno suficiente:

1. **No habría una sola celda que entregue eso.** El 0,6180 es el máximo **por tarea** sólo si el
   tejido elige celda en cada tarea. Eso es exactamente lo que mide el eje de capacidad
   (`capacidad_solo_tejido`) y lo que `cobertura_coste` cobra en tokens. Contarlo también aquí sería
   contar el mismo trabajo dos veces.
2. **`calidad_del_banco` es un ítem de cobertura, no de manifestación.** Su pregunta es «¿qué tan
   bueno es el banco que el sistema resuelve de verdad?», no «¿qué tan bueno podría ser el mejor
   banco?». Cambiar la pregunta sin cambiar el nombre es R123 al revés.
3. **El 0,6180 lo produce `llama-3.2-3b`, que gasta el doble de tokens** (41,33 frente a 20,21).
   Leer la mejor nota y no su coste es elegir el numerador y esconder el denominador.

Por eso el artefacto publica las seis y el ítem lee **una**. El hueco entre las dos cifras
(0,0915 = 0,6180 − 0,5265) es la medida de lo que el tejido **podría** ganar si eligiera bien, y
vive en el eje que le corresponde.

## 4 · Lo que el cambio de juez mueve, y no es la nota

Con el juez de una componente el orden era:

```
qwen2.5-3b > llama-3.2-3b > qwen2.5-coder-0.5b > qwen2.5-0.5b > smollm2-360m > smollm2-135m
```

Con el de tres componentes:

```
llama-3.2-3b > qwen2.5-3b > qwen2.5-0.5b > qwen2.5-coder-0.5b > smollm2-360m > smollm2-135m
```

**Cuatro de los seis puestos cambian**, en dos intercambios de vecinos:

| puesto | antes | ahora |
| --- | --- | --- |
| 1.º y 2.º | `qwen2.5-3b` ↔ `llama-3.2-3b` | intercambiados |
| 3.º y 4.º | `qwen2.5-coder-0.5b` ↔ `qwen2.5-0.5b` | intercambiados |
| 5.º y 6.º | `smollm2-360m`, `smollm2-135m` | sin cambio |

Esto **no** es un detalle: es la prueba de que el instrumento anterior no era sólo más blando,
era **otro instrumento**. Un juez de coseno con `all-MiniLM-L6-v2` premia la superposición léxica
con la referencia, y `qwen2.5-coder-0.5b` — que responde en el registro de la referencia — subía
por eso. El juez de tres componentes pregunta además si el razonamiento se sostiene y si la
confianza declarada se corresponde con el acierto, y ahí `llama-3.2-3b` gana (calibración 0,7503
frente a 0,6846).

## 5 · La consecuencia para la ronda, sin adornos

El enunciado del prompt 90 apoyaba su ruta A en que re-medir con el juez nuevo **subiría** la nota
(+0,0759). **Baja**: −0,0380. Son **−0,152 puntos** de capacidad, y P1 queda falsada (T23).

El `0,6404` del que salía ese `+0,0759` **no es una nota del banco**. Es `puntuar_una` sobre **las
50 primeras tareas** y **sin calibración**, que es exactamente como puntúa
`scripts/measure-specialist-v81.py` (línea 190: `juez.puntuar_una(...)`). Las tres magnitudes, con
el mismo juez de tres componentes:

| magnitud | tareas | calibración | `qwen2.5-3b` |
| --- | ---: | --- | ---: |
| `puntuar_una` (como mide `measure-specialist-v81.py`) | 50 | **no** | 0,6384 |
| `puntuar_tanda` sobre la muestra parcial | 50 | sí (de tanda) | 0,6946 |
| `puntuar_tanda` sobre el banco entero — **el ítem** | 140 | sí (de tanda) | **0,5265** |

Reproducir el `0,6404` declarado da **0,6384**: diferencia **+0,0020**, compatible con que la
ronda 81 puntuara un volcado de respuestas anterior. La causa gruesa no es la regeneración, es el
**método**: sin calibración el `_combinar` reparte el 0,20 de calibración 50/50 entre corrección y
razonamiento, y eso sube la nota de esta celda 0,1514 (0,6384 frente a 0,4870 sobre 140). Ese
reparto está documentado en `TaskJudge._combinar` y es legítimo cuando no hay confianzas; usarlo
como el número del ítem cuando **sí** las hay es cambiar el instrumento sin decirlo.

Por tanto la política activa **no se cambia** para recuperar la cifra. Cambiarla a
`llama-3.2-3b` porque ahora tiene mejor nota sería elegir la celda con el resultado ya visto, que
es el error de la ronda 80 con el denominador: se decide antes de medir o no se decide. La celda
activa la fija el router, y el router se mueve con una medición de latencia y tokens (fase 3), no
con una nota.

## 6 · Reproducirlo

```bash
.venv/Scripts/python.exe scripts/measure-calidad-v90.py
# -> examples/calidad-v90.json  (agregado, con el delta del instrumento separado)
# -> examples/notas-v90.json    (tarea a tarea, con la ganadora y el coste de cada una)
```

Cero generaciones nuevas (R124): el script **re-puntúa** respuestas que ya estaban volcadas.
