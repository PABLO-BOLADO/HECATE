# Cierre de la fase 1 · los cuatro ejes en la fórmula · T20

> **Qué cierra.** La fase 1 del prompt 82, que pedía meter los cuatro ejes de manifestación en la
> fórmula de capacidad para que el trabajo de la ronda 81 **se vea en la métrica**. Está hecho, medido
> y con su efecto publicado: **la capacidad baja de 74,41 % a 70,38 %**.

## 1 · Los diez tickets

| ticket | qué pedía | artefacto | estado |
| --- | --- | --- | --- |
| T11 | diseñar la redistribución de pesos | [`docs/architecture/pesos-capacidad-v82.md`](../architecture/pesos-capacidad-v82.md) | `cerrado` |
| T12 | implementar los cuatro ítems en `PESOS` | [`scripts/compute-capacity.py`](../../scripts/compute-capacity.py) | `cerrado` |
| T13 | implementar los lectores | [`scripts/build-ejes-v82.py`](../../scripts/build-ejes-v82.py) | `cerrado` |
| T14 | probar con 1,0 y 0,0 | `check-rules.py --solo-capacidad-4ejes` | `cerrado` |
| T15 | re-medir la capacidad con los cuatro ejes | [`capacity-v82.md`](capacity-v82.md) | `cerrado` |
| T16 | verificar que **cambia** | 74,41 → **70,38** | `cerrado` |
| T17 | declarar `no medido` si un eje falta | `medida_de_manifestacion()` devuelve `fuente_ausente()` | `cerrado` |
| T18 | test del lector de artefactos | [`capacity-delta-v82.md`](capacity-delta-v82.md) | `cerrado` |
| T19 | integrar con `check-capacity-delta.py` | [`examples/capacity-delta-v82.json`](../../examples/capacity-delta-v82.json) | `cerrado` |
| T20 | consolidar la fase | este documento | `cerrado` |

## 2 · La fórmula, antes y después

| | v4.3.0 | v4.3.1 |
| --- | ---: | ---: |
| ítems | 22 | **25** |
| dimensiones | 7 | **8** (`Manifestacion` entra) |
| peso de los ejes de manifestación | **0,00** | **0,15** |
| suma de `PESOS` | 1,00 | **1,00** |

## 3 · El efecto, que es negativo y se publica

| tramo | puntos |
| --- | ---: |
| los cuatro ejes aportan (0,06·0,4444 + 0,04·0,4205 + 0,03·0,3750 + 0,02·0,0000) | **+0,0547** |
| lo retirado costaba, a precios de v4.3.0 | **−0,0951** |
| **neto** | **−0,0404** → publicado **−4,03** |

**Por qué baja:** los cuatro ejes, medidos sobre bancos ciegos, valen poco —capacidad 0,4444, cobertura
0,4205, coherencia 0,3750, versatilidad 0,0000— mientras los ítems a los que se les quita peso están
**altos** (cobertura de categorías 0,857, tokens por tarea 0,743, acierto del banco 0,645).

> **Un instrumento más honesto baja la cifra cuando el sistema no cumple.** Subirla habría sido cambiar
> la vara y apuntarse el resultado.

## 4 · Lo que se rompió por el camino, y cómo se arregló

1. **El reparto sumaba 0,17** y dejaba `PESOS` en 0,98. Lo delató la columna `peso` al pie del
   desglose. Corregido a 1,00 exacto, y ahora un check lo exige.
2. **`tareas_resueltas` a 0,00 rompía un test** (`0,0 < peso < 1,0`). Se **eliminó** el ítem en vez de
   dejarlo a cero: «un peso cero es la forma más silenciosa de conservar un ítem que sobra».
3. **R67 tumbó el primer reparto.** Bajar `tareas_compuestas_resueltas` a 0,02 viola su suelo de 0,04.
   El 0,02 se tomó de `acierto_del_banco` y la cifra bajó otro 1,24.
4. **`TaskJudge.puntuar_una`** recibía el tercer posicional como confianza cuando es `referencia`.
   Corregido en el ataque de la fase 4.

## 5 · Lo que la fase 1 **no** consigue

- **No sube la capacidad.** La baja 4,03 puntos, y eso es el resultado.
- **No mejora ningún eje.** Meter un eje en la fórmula no lo mueve; solo hace que cuente.
- **No cierra R38.** −4,03 contra un umbral de +2,00 es un incumplimiento, y por eso la versión es
  `v4.3.1`.

## 6 · Cómo se comprueba

```bash
.venv/Scripts/python.exe scripts/compute-capacity.py --quiet          # 70.38
.venv/Scripts/python.exe scripts/check-rules.py --solo-capacidad-4ejes
.venv/Scripts/python.exe scripts/check-rules.py --solo-capacidad-compuesta
```
