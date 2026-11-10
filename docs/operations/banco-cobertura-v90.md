# El banco de cobertura, y por qué su curva baja con `k` (v90 · T51)

> **Artefacto de T51.** El eje `cobertura_coste` se mide sobre `examples/ciego-1-v82.json`: un banco
> ciego, sellado antes de medir, de **80 tareas** y 8 categorías. Este documento describe el banco y
> publica lo que la re-derivación de la fase 5 ha encontrado en él.

## 1 · El banco

| | |
| --- | --- |
| fichero | `examples/ciego-1-v82.json` |
| tareas | **80** |
| sello | `a64c19bf7e6bce694f3807e32d3474a627495d62425602dde576777b3f999045` |
| criterio de reparto | índice **par** de la categoría en el orden alfabético (el impar es `ciego-2`) |
| ciego | sí: el reparto se hizo en la ronda 82 antes de medir nada (R72) |

No se ha vuelto a sellar ni a repartir. Un banco que se reconstruye sabiendo el resultado encuentra
el resultado.

## 2 · La fórmula, con el denominador declarado antes

```
estado = min(1, tejido / router)
tejido = resueltas_por_sintesis / (tokens_tejido / 1000)
router = 13,3790   (una sola célula, la primera del orden, sobre el mismo banco)
```

**El denominador es fijo y no depende de `k`.** Si dependiera, mover `k` movería las dos partes del
cociente y la cifra no diría cuál la movió. Esta es la defensa que la ronda 80 pagó cara: *un
cociente con el denominador elegido después de ver el numerador da la respuesta contraria*.

El valor **13,3790 es el re-medido en esta ronda**; el `13,0678` que la fórmula leía **no reproducía**
(§ `router-remido-v90.md`). Usar el que reproduce **baja** el estado 0,016: no se eligió el
denominador que sube la cifra.

## 3 · Lo que se ha encontrado: la curva, completa

| `k` | resueltas | tokens | tokens/tarea | tejido | **estado** |
| ---: | ---: | ---: | ---: | ---: | ---: |
| **1** | 37 | 3 214 | 40,17 | 11,5121 | **0,8605** |
| **2** | 43 | 4 787 | 59,84 | 8,9827 | **0,6714** |
| **3** | 43 | 7 461 | 93,26 | 5,7633 | **0,4308** ← lo medido, publicado como 0,4410 |
| **6** | 45 | 19 301 | 241,26 | 2,3315 | **0,1743** |

**La curva es monótona decreciente en `k`.** No hay un máximo interior: el máximo está en `k = 1`,
una sola célula.

## 4 · Por qué eso es un hallazgo y no un detalle

El ítem divide por el coste a propósito —se llama `cobertura_coste`— y por eso **premia consultar
menos**. La consecuencia aritmética es que su máximo no está donde el sistema resuelve más, sino
donde gasta menos:

- con `k = 1` el tejido resuelve **37** tareas y el eje vale **0,8605**;
- con `k = 2` resuelve **43** tareas —seis más— y el eje vale **0,6714**.

El eje puntúa **mejor** la configuración que resuelve **peor**. Es la misma familia de defecto que
el ADR 0118 documentó para `tokens_por_tarea` («coste sin dividir por lo resuelto: premia no
trabajar»), sólo que aquí **sí** está dividido por lo resuelto y el problema persiste, porque los
tokens crecen más deprisa que las resueltas.

**No se corrige el ítem en esta ronda.** Corregirlo exige reabrir ADR 0118 y cambiar la fórmula, y
eso no es lo que la fase 5 pide. Lo que se hace es **publicarlo**, que es lo que R11 exige, y no
presentar el +0,246 como si fuera el óptimo alcanzable.

## 5 · Entonces, ¿por qué `k = 2` y no `k = 1`?

Porque la decisión **no la toma este eje**. La tomó la fase 4 con otra magnitud y otro banco:

| | `k = 1` | `k = 2` |
| --- | ---: | ---: |
| resueltas en el banco mixto (140 tareas) | 59 | **63** |
| estado de `cobertura_coste` (80 tareas) | **0,8605** | 0,6714 |

El pool de 2 se eligió por **resueltas** en el banco mixto, donde `k = 1` pierde 4 tareas. El eje de
cobertura prefiere `k = 1`; el cómputo de tareas prefiere `k = 2`. **Son dos ejes en conflicto y se
elige un punto, no un óptimo.** Eso es exactamente lo que R78 pide: cuatro ejes, y ninguno manda
sobre los otros tres.

Si alguien propusiera `k = 1` para subir este eje, tendría que explicar por qué acepta resolver 6
tareas menos en el banco de cobertura y 4 menos en el mixto. La cifra está publicada para que la
discusión se pueda tener.

## 6 · El control negativo, medido a cada `k`

Barajar la tarea (las respuestas de otra tarea, la referencia se queda) con la semilla 90:

| `k` | real | barajado | caída | desenlace |
| ---: | ---: | ---: | ---: | --- |
| 1 | 0,8605 | 0,0000 | 0,8605 | `efecto real` |
| 2 | 0,6714 | 0,0000 | 0,6714 | `efecto real` |
| 3 | 0,4308 | 0,0000 | 0,4308 | `efecto real` |
| 6 | 0,1743 | 0,0039 | 0,1704 | `efecto real` |

La señal cae a cero en los cuatro casos: lo que el eje mide **es** la correspondencia entre respuesta
y tarea, y no un artefacto del instrumento.

**El control de `eje-cobertura-v86.json` se midió con `k = 3` y no se hereda.** Copiarlo a un
artefacto que declara `k = 2` sería un control que existe y no gobierna, que es el defecto que esta
ronda documenta tres veces. Aquí se mide a cada tamaño.

## 7 · Lo que este documento no afirma

- **No afirma** que `k = 2` sea el óptimo de este eje. No lo es: el óptimo es `k = 1`.
- **No afirma** que la fórmula esté bien. Está publicada y su sesgo identificado; corregirla exige
  reabrir ADR 0118.
- **No re-sella el banco.** Se usa el de la ronda 82 tal y como se selló.

## 8 · Reproducirlo

```bash
.venv/Scripts/python.exe scripts/build-eje-cobertura-v90.py
```
