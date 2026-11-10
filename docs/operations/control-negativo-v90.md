# Control negativo de la ronda 90 (v90 · T63)

> **Artefacto de T63.** Los controles negativos de los ejes se **re-midieron a cada tamaño de
> consulta** en vez de heredarse del artefacto anterior. Un control que se copia del artefacto que se
> sustituye es un control que existe y no gobierna.

## 1 · Por qué se re-miden y no se heredan

El `control_negativo` de `eje-cobertura-v86.json` se midió con **tres** células. El artefacto de esta
ronda declara **dos**. Copiar el bloque habría dejado un control medido sobre una configuración que ya
no se usa, y nadie lo habría notado porque el campo existe y está relleno.

**Ese es exactamente el defecto que la ronda 87 encontró tres veces** y que R139 y R140 existen para
cerrar. Aquí se corrige por construcción.

## 2 · Cómo se baraja

| | |
| --- | --- |
| qué se baraja | la **tarea** de la que vienen las respuestas |
| cómo | desplazamiento sobre la lista de ids, `ids[(i + d) % n]` |
| por qué desplazamiento y no sorteo | sorteando por tarea, algunas caen en sí mismas y el barajado se diluye |
| semilla | **90**, fija y publicada |
| qué se conserva | la referencia de la tarea original y el número de células consultadas |
| qué se destruye | la correspondencia entre respuesta y tarea |

Si lo que un eje mide es la correspondencia entre respuesta y tarea, el barajado tiene que llevar la
señal a cero. Si no la lleva, el eje mide otra cosa.

## 3 · Cobertura, a cada tamaño

| `k` | real | barajado | caída | desenlace |
| ---: | ---: | ---: | ---: | --- |
| 1 | 0,8605 | 0,0000 | 0,8605 | `efecto real` |
| **2** | **0,6714** | **0,0000** | **0,6714** | **`efecto real`** |
| 3 | 0,4308 | 0,0000 | 0,4308 | `efecto real` |
| 6 | 0,1743 | 0,0039 | 0,1704 | `efecto real` |

La señal cae a cero en los cuatro. El eje mide la correspondencia, no el instrumento.

## 4 · Capacidad, a cada tamaño

| `k` | real | barajado | desenlace |
| ---: | ---: | ---: | --- |
| 1 | 0,0000 | 0,0000 | `artefacto` |
| **2** | **0,5000** | **0,0000** | **`efecto real`** |
| 3 | 0,5000 | 0,0000 | `efecto real` |
| 6 | 0,6667 | 0,0000 | `efecto real` |

En `k = 1` el desenlace es `artefacto` porque el valor real **ya es 0**: no hay señal que pueda caer.
Es el mismo caso que la versatilidad con 0 victorias — un eje en el suelo no se puede falsar, y
llamarlo `artefacto` ahí es correcto: no hay nada medido.

En `k = 2` la señal cae de 0,5 a 0 y el desenlace es `efecto real`. **Lo que el eje mide es real; lo
que no puede es distinguir 3 contra 3 del azar**, y eso se dice con `p = 1,0`, no con el desenlace.

## 5 · Los controles que **no** se re-midieron, y por qué

| eje | artefacto | por qué se cita |
| --- | --- | --- |
| coherencia | `eje-coherencia-v87.json` | su barajado es **otro** (`uso`, no `tarea`): es una proporción estructural |
| versatilidad | `eje-versatilidad-v87.json` | cuenta de victorias por categoría; su control comprueba que el barajado **no fabrique** victorias |

Los dos están medidos sobre el mismo banco sellado y **no dependen del tamaño de la consulta del
tejido**: coherencia es `usadas/consultadas`, y versatilidad cuenta categorías ganadas. Cambiar `k` no
cambia su control. Se citan, y se dice por qué.

## 6 · El control que sí es una cuenta

Los cuatro bancos compuestos (`BANCOS_COMPUESTOS`) traen `p_binomial` y su propio `control_negativo`
con 20 barajados y semilla 76. El ítem `tareas_compuestas_resueltas` pondera por cuántos **confirman**
(`p < P_CONFIRMA`), y hoy confirma **1 de 4**: 7/61 × 1/4 = 0,0287.

Ese control **no se toca** en esta ronda: el banco compuesto exige generaciones y no están en el
presupuesto.

## 7 · Lo que este documento no afirma

- **No afirma** que el barajado de tarea sea el único válido. Para coherencia y versatilidad se usan
  otros dos, y están justificados en `desenlace()` de `measure-ejes-v82.py`.
- **No afirma** que un desenlace `efecto real` signifique que el eje es útil. Capacidad lo es y sigue
  siendo **no medible** por tamaño de muestra: son dos preguntas distintas.
- **No re-mide** los bancos compuestos.

## 8 · Reproducirlo

```bash
.venv/Scripts/python.exe scripts/build-eje-cobertura-v90.py   # control a los cuatro tamaños
.venv/Scripts/python.exe scripts/build-eje-capacidad-v90.py   # ídem para capacidad
```

El campo `control_negativo_por_tamano` de los dos artefactos lleva la tabla entera.
