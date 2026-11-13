# Cierre de la fase 1 · H1 · dónde se van los tokens

> **Ronda 95** · fase 1 · tickets **T9–T16** · 8 de 8 cerrados · **0 generaciones** · preflight
> en verde en **3,2 s**.
>
> Artefactos: [`formatos-v95.json`](../../examples/formatos-v95.json) ·
> [`latencia-cola-v95.json`](../../examples/latencia-cola-v95.json) · [ADR 0209](../adr/0209-el-coste-esta-en-dos-categorias.md).
> Fuente única: `examples/calidad-banco-v94.json` (280 generaciones del contrato v94, **ya en
> disco**).

## 1 · Los ocho tickets

| ticket | estado | artefacto | qué mide | cifra |
| --- | --- | --- | --- | ---: |
| **T9** | cerrado | [`formatos-v95.json`](../../examples/formatos-v95.json) | la tabla por categoría, ejecutada | **73,66 %** en 2 de 7 |
| **T10** | cerrado | [`formatos-v95.json`](../../examples/formatos-v95.json) | dónde, dentro de la respuesta | preámbulo+repetición **6,2 %** |
| **T11** | cerrado | [`formatos-v95.json`](../../examples/formatos-v95.json) | la primera frase contra el resto | **+0,1014** de nota después |
| **T12** | cerrado | [`latencia-cola-v95.json`](../../examples/latencia-cola-v95.json) | la cola que el p50 esconde | p95 **9,21×** la meta |
| **T13** | cerrado | [`formatos-v95.json`](../../examples/formatos-v95.json) | la hipótesis del formato, con su aritmética | corte admisible **≥ 35 %** |
| **T14** | cerrado | [`formatos-v95.json`](../../examples/formatos-v95.json) | el diagnóstico con su procedencia | 0 cifras sin fuente |
| **T15** | cerrado | [ADR 0209](../adr/0209-el-coste-esta-en-dos-categorias.md) | el coste está en dos categorías | aceptado, con fila 0209 |
| **T16** | cerrado | [`formatos-v95.json`](../../examples/formatos-v95.json) | cerrar H1 con su tabla | **H1 cerrado** |

## 2 · El reparto del gasto (T9) y P1

| categoría | n | tokens/tarea | total | cuota | nota | nota/token |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `depuracion` | 20 | 112,00 | 2 240,0 | **40,57 %** | 0,6415 | 0,00573 |
| `codigo` | 20 | 91,35 | 1 827,0 | **33,09 %** | 0,6465 | 0,00708 |
| `uso_herramientas` | 20 | 22,45 | 449,0 | 8,13 % | 0,4359 | 0,01942 |
| `creatividad` | 20 | 15,25 | 305,0 | 5,52 % | 0,2190 | 0,01436 |
| `matematicas` | 20 | 14,20 | 284,0 | 5,14 % | 0,7122 | **0,05015** |
| `conocimiento` | 20 | 12,85 | 257,0 | 4,65 % | 0,4475 | 0,03482 |
| `razonamiento` | 20 | 7,95 | 159,0 | 2,88 % | 0,4546 | 0,05718 |
| **total** | **140** | **39,44** | **5 521,0** | 100 % | 0,5082 | — |

**P1 · cumplida.** Criterio `≥ 0,70`; medido **0,7366**. El criterio de falsación (`< 0,60`) no se
toca. **La ratio de nota por token entre la más barata y la más cara es 8,75×.**

## 3 · Dónde dentro de la respuesta (T10 y T13)

| dónde | tokens | cuota |
| --- | ---: | ---: |
| preámbulo | 157,7 | 2,9 % |
| bloque de código | 1 189,7 | 21,5 % |
| repetición del enunciado | 180,9 | 3,3 % |
| **útiles** | **3 992,7** | **72,3 %** |

**No hay relleno que quitar: preámbulo y repetición suman 6,2 %** y el corte necesario es ≥ 35 %.
Lo que se come el gasto es texto que **sí sirve**, y está en las dos categorías caras.

**La banda del formato (T13)**, a partir de la sensibilidad de §0.2 del prompt:

| corte | Δ `tokens_por_tarea` | **Δ nota admisible** (neto ≥ 0) |
| ---: | ---: | ---: |
| 35 % | **+0,397** | ≥ **−0,0993** |
| 50 % | +0,666 | ≥ −0,1665 |
| 70 % | +1,215 | ≥ −0,3038 |

## 4 · El hallazgo de la fase (T11): la nota después de la primera frase

| variante | nota | Δ |
| --- | ---: | ---: |
| primera frase | 0,4068 | **−0,1014** |
| dos frases | 0,4670 | −0,0412 |
| completa | 0,5082 | — |

**El resto del texto aporta 0,1014 de nota: no es coste puro.** Esto **acota la ronda**: un formato
que trunque a una frase paga 0,1014 y solo paga si ahorra ≥ 35 % (admisible: −0,0993). **Un formato
estructurado tiene que demostrar que corta sin pagar eso**, y si no, **no se cablea** (R164).

**Declarado como cota, no como medida del formato:** truncar a la primera frase **no es** el formato
`solo-resultado`; el modelo regeneraría con otra instrucción. T11 mide **una cota inferior del coste**
(R60).

## 5 · La cola que el p50 esconde (T12, R163)

| categoría | p50 | **p95** | ratio p95/meta | etiqueta |
| --- | ---: | ---: | ---: | --- |
| `codigo` | 4 270,1 | **13 168,1** | **9,21** | `no_cobrado_por_el_item` |
| `depuracion` | 5 294,2 | **12 404,0** | **8,67** | `no_cobrado_por_el_item` |
| `uso_herramientas` | 941,3 | 3 735,9 | 2,61 | `no_cobrado_por_el_item` |
| `matematicas` | 250,6 | 3 513,0 | 2,46 | `no_cobrado_por_el_item` |
| `creatividad` | 899,0 | 1 642,5 | 1,15 | `no_cobrado_por_el_item` |
| `conocimiento` | 801,7 | 1 208,9 | 0,85 | `bajo_la_meta` |
| `razonamiento` | 470,7 | 1 312,2 | 0,92 | `bajo_la_meta` |

**El ítem se llama `latencia_p50` y mide p50: no se cambia** (R163 punto 4). Lo que cambia es lo que
el lector sabe, y ahora son trece segundos en `codigo`.

## 6 · R163 entra en la puerta

| qué | antes | después |
| --- | ---: | ---: |
| banderas `--solo-*` | 110 | **111** |
| comprobaciones del registro | 110 | **111** |
| `regla_con_hueco` en `verify.sh` | 42 | **43** |
| `STEP_TOTAL` | 141 | **142** |
| los cuatro números | 141 / 136 / 134 / 129 | **142 / 137 / 135 / 130** |

**R163 demostrada en rojo:** borrando el `p95` de `codigo` del artefacto, la comprobación sale con
`codigo: falta p50 o p95` y `reglas en rojo: 1 de 1`. Restaurado, verde.

## 7 · Un defecto del propio instrumento, corregido dentro de la fase

La primera versión de `inventaria-reglas-v95.py` clasificaba una regla como «ejecutada» si su número
aparecía **en cualquier script**. Al citar las nueve reglas sin control dentro del docstring de
`cuenta-reglas.py`, **cinco de ellas pasaron a contarse como ejecutadas**: el detector se contaminó
con su propia documentación. Corregido a tres clases —`registro`, `puerta`, `sin_control_mecanico`—
y con una columna `citada_tambien_en` que muestra dónde más aparecen **sin que eso sea un control**:

| regla sin control en la puerta | citada además en |
| --- | --- |
| R12, R42, R99, R100, R101, R102, R103, R104, R108 | — (solo ADRs) |
| R15 | `compute-capacity.py` |
| R36 | `measure-motor-levers.py` |
| R109 | `gate-worktree.sh` |

**Doce, no nueve.** La cifra de la fase 0 era **baja porque el detector estaba contaminado**; se
publica la corrección (R11) y la deuda sube a doce con dueño en el traspaso.

## 8 · Lo que la fase 2 tiene en la mano

- **la nota es `(corrección + razonamiento)/2`** y `razonamiento` vale **0,4108**;
- **dos categorías tienen techo 0,6000** contra umbral 0,70 y `depuracion` aparece **cubierta** con 8
  correctas en el mismo artefacto: **una de las dos cifras es falsa**;
- la calibración no se mide y su 20 % se reparte: **hay que publicar el precio de la ausencia**.
