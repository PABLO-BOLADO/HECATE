# Cierre de la fase 5 · ronda 94 · H1 bis

- **Ronda:** 94 · **Fase:** 5 · **Tickets:** T37–T46
- **Presupuesto:** **0 generaciones**. Esta fase **no genera**: lee el artefacto que la fase 4 midió.
- **Reglas:** R11, R14, R73, R121, R147, R148, R159, R160, R161 · **ADR:**
  [0205](../adr/0205-funcion-sin-argumentos.md)

## 1 · Qué se cierra

| ticket | estado | artefacto | qué se cierra |
| --- | --- | --- | --- |
| **T37** | cerrado | `scripts/compute-capacity.py` | `medida_del_contrato_vigente()` lee la ronda vigente, **no la escribe** |
| **T38** | cerrado | `tests/python/test_fuente_vigente.py` | **4 tests en rojo** antes del arreglo, verdes después |
| **T39** | cerrado | `scripts/compute-capacity.py` | los **6 ítems** del contrato leen `calidad-banco-v94-analisis.json` |
| **T40** | cerrado | `scripts/check-rules.py` | **R159** con su paso de puerta y **los cuatro números renumerados** |
| **T41** | cerrado | [real-progress.md](real-progress.md) | capacidad **68,61** · Δ **−0,46** frente a 69,07 |
| **T42** | cerrado | [real-progress.md](real-progress.md) | **−0,0718** de instrumento + **−0,3834** de cableado: **0,00 de mejora** |
| **T43** | cerrado | [real-progress.md](real-progress.md) | la bajada se publica **entera**, con su signo y su causa |
| **T44** | cerrado | [real-progress.md](real-progress.md) | cabecera y línea `**CAPACIDAD:**` a **68.61** |
| **T45** | cerrado | [techo-v94.md](techo-v94.md) | techo **31,39** · alcanzable **21,0518** · **sube 0,46 y es deuda** |
| **T46** | cerrado | [techo-v94.md](techo-v94.md) | recomendación **no comprar** · 108,00 USD/punto · condición A en **3 de 4** |

## 2 · El defecto que cierra la fase: la fórmula cobraba un contrato que el producto ya no ejecutaba

`medida_v92_del_producto()` —nombre incluido— devolvía la medida del banco de la **ronda 92**. El
producto lleva **dos rondas** ejecutando otro contrato: la instrucción
`«Responde de forma breve y directa.»` y un banco de **140** tareas medido en la fase 4 de esta misma
ronda. La fórmula no lo sabía.

**Se mide antes de arreglar**, que es lo único que convierte esto en una falsación y no en una
promesa:

| ítem | peso | cobraba (v92) | mide (v94) | Δ puntos |
| --- | ---: | ---: | ---: | ---: |
| `calidad_del_banco` | 0,04 | 0,504900 | 0,508200 | **+0,0132** |
| `acierto_del_banco` | 0,02 | 0,350000 | 0,350000 | 0,0000 |
| `cobertura_de_categorias` | 0,02 | 0,857100 | 0,857100 | 0,0000 |
| `tokens_por_tarea` | 0,03 | 0,524476 | 0,380325 | **−0,4325** |
| `latencia_p50` | 0,06 | 1,000000 | 1,000000 | 0,0000 |
| `throughput` | 0,02 | 0,395681 | 0,413622 | **+0,0359** |
| **total** | | | | **−0,3834** |

**P3 pedía una banda de [+1,00, +2,20] y el valor cae fuera por abajo: P3 FALSADA de nuevo**, esta vez
por el signo. El mecanismo es el mismo que en la fase 4: **el contrato v94 escribe 39,44 tokens por
tarea donde el v92 escribía 28,60**. `tokens_por_tarea` pesa 0,03 y eso son −0,4325 puntos; la nota
gana +0,0132 de aportación y el `throughput` +0,0359. **No compensa, y no debe compensar: lo que se
publica es lo que hay.**

## 3 · La cifra, y la resta que la descompone (T42)

| paso | capacidad | Δ | causa |
| --- | ---: | ---: | --- |
| apertura de la ronda | 69,07 | — | cifra publicada en la ronda 93 |
| **fase 3** · la función de throughput mira sus argumentos | **68,9982** | **−0,0718** | [ADR 0205](../adr/0205-funcion-sin-argumentos.md) |
| **fase 5** · el contrato se lee de la ronda vigente | **68,6149** | **−0,3834** | esta fase · R159 |
| **publicado** | **68,61** | **−0,46** | 0,00 de mejora, 0,46 de instrumento |

**La resta está ejecutada, no estimada:** `69,07 − 0,0718 − 0,3834 = 68,6148`, y la suma de las
`aportacion` de los 25 ítems da **0,686149**. Los dos caminos coinciden al sexto decimal.

**Ninguno de los 0,46 puntos es una mejora del sistema.** Una ronda que arregla dos instrumentos y
publica una **subida** no ha arreglado nada: ha cambiado la regla de medida a su favor (R11, R14). Por
eso la cifra de la ronda **baja** y la del objetivo **se aleja**: faltan **+2,31** para 70,92 donde
antes faltaban 1,85.

## 4 · R159 · el control que faltaba, y el defecto que lo cazó a él primero

**R159** exige que los seis ítems del contrato **nombren el fichero de la ronda vigente**, los seis
desde **un solo fichero**, y que no exista ninguna función llamada `medida_v\d+_` —un nombre con el
número de la ronda dentro envejece sin que nadie lo note, que es exactamente lo que pasó.

**Y el control se cazó a sí mismo.** La primera versión del paso de puerta usaba la bandera
`fuente-vigente`… que **ya existía**: era la de **R136** («fuente vigente · ningún ítem se alimenta de
un instrumento retirado»). Dos reglas con la misma bandera **no son dos comprobaciones**:
`regla_con_hueco` ejecuta la que el diccionario tiene registrada y la otra se queda **sin ejecutar**
mientras el recuento de reglas no sube.

**Lo cazó el contador**: al añadir el paso, los pasos pasaron de 139 a 140 y las reglas **siguieron en
110**. La bandera se renombró a **`contrato-de-la-ronda`**, que dice lo que comprueba, y entonces el
recuento subió a **111** (70 literales + 41 por `regla_con_hueco`). **Un control que existe y no
gobierna no es un control**, y esta vez el que lo demostró fue el propio instrumento de recuento.

## 5 · La puerta

| cifra | valor |
| --- | ---: |
| pasos | **140** |
| `STEP_TOTAL` | **140** |
| reglas en verde | **111** (70 + 41) |
| con `SKIP_RUST=1` | **135** |
| con `SKIP_PYTHON=1` | **133** |
| con las dos | **128** |

Los cuatro números viajan juntos y el cuarto se **deriva** (`140 − 5 − 7 = 128`): escrito a mano se
quedó en 107 cuando eran 108 y tumbó un push.

## 6 · Lo que la fase deja pendiente, con nombre y cifra

| qué | cifra | dónde se cobra |
| --- | ---: | --- |
| `tokens_por_tarea` aporta **0,0114** de los 0,06 que podría | margen **1,8590** | fase 7 (formato por categoría) |
| `calidad_del_banco` aporta **0,0203** de 0,04 | margen **1,9672** | fase 7 |
| `cobertura_de_categorias` está en **0,8571**: falta `creatividad` | margen **0,2858** | fase 6 |
| `tareas_compuestas_resueltas` en **0,0287** | margen **3,8852** | fase 8 · H5 |

**No se rellena ningún hueco con un número.** `creatividad` midió **0 de 20 correctas** y su nota es
**0,2190**; el ítem no sube por publicarlo, sube si la fase 6 encuentra una palanca que lo mueva, y si
no la encuentra se cierra **falsado con su tabla**, no con «no aplica» (R51, §6).

## 7 · El comando

```bash
python scripts/compute-capacity.py --json
python scripts/check-rules.py --solo-contrato-de-la-ronda
python scripts/check-rules.py --solo-funcion-con-args
python scripts/check-rules.py --solo-cifra-unica
python scripts/check-fase.py 5
```
