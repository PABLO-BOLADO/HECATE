# Cierre de la fase 3 · ronda 93

- **Ronda:** 93 · **Fecha:** 2026-11-20 · **Fase:** 3 · **Tickets:** T27–T35
- **Presupuesto:** **175 generaciones** declaradas · **175 ejecutadas** · desvío **0**
- **Reglas:** R154, R156, R157 · **ADR:** [0199](../adr/0199-contract-three-params.md) · [0201](../adr/0201-truncated-arm.md)
- **Predicciones:** P2 **falsada** · P3 **cumplida**

## 1 · Qué se cierra

| ticket | estado | artefacto | qué se cierra |
| --- | --- | --- | --- |
| **T27** | cerrado | [presupuesto-v93.md](presupuesto-v93.md) | el presupuesto declarado antes de lanzar |
| **T28** | cerrado | [calidad-banco-v93.json](../../examples/calidad-banco-v93.json) | las 140 tareas del brazo sin instrucción |
| **T29** | cerrado | [calidad-banco-v93.json](../../examples/calidad-banco-v93.json) | las 35 de la cola del brazo con instrucción |
| **T30** | cerrado | [medida-tope256-v93.md](medida-tope256-v93.md) | la evidencia del tope intermedio, guardada |
| **T31** | cerrado | [calidad-banco-v93-analisis.json](../../examples/calidad-banco-v93-analisis.json) | el recuento con el tope nuevo |
| **T32** | cerrado | [calidad-banco-v93-analisis.json](../../examples/calidad-banco-v93-analisis.json) | P2 contrastada: **falsada** |
| **T33** | cerrado | [calidad-banco-v93-analisis.json](../../examples/calidad-banco-v93-analisis.json) | P3 contrastada: **cumplida** |
| **T34** | cerrado | [calidad-banco-v93-analisis.json](../../examples/calidad-banco-v93-analisis.json) | la intersección, calculada: **13 tareas** |
| **T35** | cerrado | [truncamiento-v93.md](truncamiento-v93.md) | el documento del truncamiento, actualizado |

## 2 · Los dos brazos, medidos

| brazo | n | truncadas | % | media tokens | nota | acierto |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `sin_instruccion` | 140 | **120** | **85,71 %** | 464,44 | 0,6044 | 0,4643 |
| `con_instruccion` | 35 | **0** | **0,00 %** | 46,11 | 0,6758 | 0,6571 |

**El brazo sin instrucción trunca el 85,71 % incluso en el techo del producto (512 tokens, que es
`MAX_TOKENS_CAP`).** El brazo con instrucción no trunca **ni una**.

## 3 · P2, falsada — y lo que significa

> **P2 decía:** con un tope que no corte, el brazo sin instrucción sube su nota **≥ +0,15**.
> Criterio de falsación: **< +0,05 → el truncamiento no explica la caída y la comparación de la
> ronda 92 era válida**.

| | |
| --- | ---: |
| nota sin instrucción en la ronda 92 (tope 96) | 0,5646 |
| nota sin instrucción en la ronda 93 (tope 512) | **0,6044** |
| **Δ** | **+0,0398** |

**+0,0398 está por debajo del +0,05 del criterio de falsación.** Es decir: el truncamiento **casi no
explica** la diferencia entre los dos brazos de la ronda 92. La comparación de la ronda 92 **era más
válida de lo que esta ronda suponía al abrirla**.

Esto va en contra de la hipótesis con la que se abrió la ronda, y se publica tal cual (R11). Lo que
sí queda establecido es lo contrario de lo que se buscaba: **el coste de acortar no era un artefacto
del corte**. El brazo sin instrucción es peor porque es peor, no porque se le cortara la respuesta.

Una salvedad que impide leerlo como una absolución: el brazo sigue truncado al **85,71 %**, así que su
nota es una **cota inferior** (R156). El +0,0398 es lo que sube la **cota**, no lo que subiría la nota.
Lo que la medición descarta es que hubiera **0,15 puntos** escondidos en el corte; no descarta que
haya algo.

## 4 · P3, cumplida

> **P3 decía:** el porcentaje truncado del brazo **con** instrucción es **≤ 25 %**.

**0,00 %** de 35 respuestas. Cumplida con holgura, y con una consecuencia para la ronda 92: la nota
del brazo bueno (0,5049) **no era una cota inferior**. Era un valor. El trade de la ronda 92 se midió
con un brazo limpio y uno cortado, no con dos cortados.

## 5 · El trade no se publica, y es la respuesta correcta

ADR 0201 fija las reglas **antes** de medir:

1. un brazo con más del **20 %** truncado es `no_comparable` → el sin instrucción lo es (85,71 %);
2. el trade se re-emite sobre la **intersección** de tareas sin truncamiento en ninguna rama;
3. si la intersección baja de **70 tareas**, el trade **no se publica** (R73: no hay potencia).

La intersección tiene **13 tareas**. Por debajo del suelo. **El trade de la ronda 92 no se re-emite**,
no porque dé un resultado incómodo, sino porque el instrumento disponible no puede sostenerlo: 13
tareas no distinguen un efecto de una casualidad.

## 6 · El hallazgo que sí queda

**El brazo sin instrucción no converge ni en el techo del producto.** Con tres topes medidos:

| tope | truncadas | % |
| ---: | ---: | ---: |
| 96 (ronda 92) | 139 de 140 | 99,29 % |
| 256 (parcial, 26 medidas) | 17 de 26 | **65,38 %** |
| **512** (el techo del binario) | **120 de 140** | **85,71 %** |

La tasa del tope 256 (65,38 %) es de una muestra de 26 y no es comparable con las otras dos; lo que
las tres juntas dicen es que **este brazo pide el techo del modelo en la mayoría de sus tareas**. No
es un problema de tope mal elegido: es que el brazo sin instrucción **no sabe cuándo parar**.

Eso es un hallazgo sobre el producto, no sobre el instrumento, y es lo que hay que mirar en la fase 4
cuando se decida el contrato definitivo.

## 7 · Presupuesto ejecutado

**175 de 175.** Cero desvío. La medición se interrumpió una vez (la sesión se suspendió tras 26
generaciones a tope 256); se conservó la evidencia, se subió el tope con esa medición delante y se
relanzó con **reanudación desde el volcado**, que se añadió al medidor para que una suspensión no
cueste lo hecho.

## 8 · El comando de verificación

```bash
.venv/Scripts/python.exe scripts/measure-banco-v93.py --tareas 140 --brazos sin_instruccion
.venv/Scripts/python.exe scripts/measure-banco-v93.py --tareas 35 --brazos con_instruccion
.venv/Scripts/python.exe scripts/analiza-banco-v93.py
.venv/Scripts/python.exe scripts/check-fase.py 3
```
