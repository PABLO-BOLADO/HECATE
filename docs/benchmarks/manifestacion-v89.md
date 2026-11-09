# Manifestación de los cuatro ejes · ronda 89 (T63–T64)

> **Σ resoluciones = 0,7500 + 0,0410 + 1,0000 = 1,7910 < 2,00 = R38.** Un paso mínimo en cada eje no
> paga un minor. **La cifra canónica no se movió: 68,92 → 68,92.**

## 1 · Los cuatro ejes, con su nivel, su cuello y su resolución

| eje | artefacto | estado | peso | resolución (1 paso) | control | nivel | ¿cuenta? |
| --- | --- | ---: | ---: | ---: | --- | --- | --- |
| capacidad | `eje-capacidad-v87.json` | **0,375000** (3 de 8, `p = 0,7266`) | 0,06 | 0,7500 | `efecto real` | **no manifiesta** | sí, **no medible** (`n = 8`) |
| cobertura/coste | `eje-cobertura-v87.json` | **0,441031** | 0,04 | 0,0410 | `efecto real` | manifiesta parcial | sí |
| coherencia | `eje-coherencia-v87.json` | 0,375000 · `entra_en_la_formula: false` | 0,03 | — | **`efecto real (negativo)`** | **retirada** | **no** (R121) |
| versatilidad | `eje-versatilidad-v89.json` | **0,200000** (1 de 5) | 0,02 | 1,0000 | `fragil` | **no manifiesta** | sí, da 0,2 |

## 2 · La versatilidad: 0,0000 → 0,2000, y hay que mirar por qué

El eje pasó de **0,000000** a **0,200000**. **No es un avance de la inteligencia del tejido: es un
cambio de banco.**

- La ronda 88 midió versatilidad sobre **2 categorías** (matemáticas y razonamiento) con la nota del
  juez, y el tejido no ganó ninguna → **0,0000**.
- La ronda 89 la mide sobre **5 categorías** (código, conocimiento, creatividad, matemáticas,
  razonamiento) con **aciertos contra referencia**, y el método compone y acierta en **1** de ellas
  (matemáticas) → **0,2000**.

**Un número que sube al cambiar de banco no es un número que sube.** El 0,2 se publica porque es el
valor del artefacto nuevo, y **no se compara con el 0,0000 anterior**: son dos instrumentos distintos
(R14, R123). Lo que se puede decir es lo que el banco nuevo mide:

| categoría | tareas | resueltas | componen | resueltas componiendo |
| --- | ---: | ---: | ---: | ---: |
| matemáticas | 20 | **18** | 3 | **3** |
| conocimiento | 20 | 11 | 0 | 0 |
| razonamiento | 20 | 5 | 0 | 0 |
| código | 20 | 3 | 0 | 0 |
| creatividad | 20 | **0** | 0 | 0 |

**Cuatro de cinco categorías no tienen tejido porque no tienen comprobación interna posible**, no
porque el método falle (documentado en `verificador-protocolo-v89.md` §5).

## 3 · La coherencia: se midió, y **no vuelve a la fórmula**

| campo | valor |
| --- | --- |
| `supervivientes / consultadas` por tarea resuelta con tejido | **3/100 = 0,03** |
| ¿vuelve a la fórmula? | **no** |
| motivo | cambia el **denominador**: tareas del banco en vez de células consultadas |

R121 permitiría devolverla a la fórmula escribiendo el flag en `build-ejes-v82.py`. **No se hace**, y
el motivo no es prudencia: `0,03` con denominador «tareas del banco» y `0,3750` con denominador
«células consultadas» **no son la misma magnitud**, y poner la nueva en la fórmula sin declarar el
cambio de denominador sería el defecto de la ronda 80 —un cociente con el denominador elegido después
de ver el numerador—.

**La coherencia sigue retirada, con su control negativo en `efecto real (negativo)`.** Un eje retirado
por su propio control no se rescata porque un artefacto nuevo dé un número más alto.

## 4 · El ítem compuesto: sube, y no mueve la capacidad

| campo | valor |
| --- | ---: |
| base | 8/61 = 0,131148 (antes 7/61 = 0,114754) |
| bancos que confirman | **1 de 4** |
| valor del ítem | **0,032787** (antes 0,028689) |
| **capacidad resultante** | **68,92** (sin cambio) |

**Por qué no se mueve la capacidad:** `compute-capacity.py` lee el valor del ítem de los **artefactos
publicados** de los cuatro bancos, no de la medición nueva. Reescribir ese artefacto para que recoja mi
8/61 sería **cambiar el registro de la ronda 78** para que la cifra suba: exactamente lo que R123 y el
§11 del encargo prohíben.

**Y además no habría movido nada:** `0,032787 − 0,028689 = 0,0041` de estado, con peso ≈0,06, son
**0,025 puntos** de capacidad. Publicarlo como avance sería dar por medido lo que no se distingue de
cero.

## 5 · La aritmética de R38, otra vez

$$\sum \text{resolución} = 0{,}7500 + 0{,}0410 + 1{,}0000 = \mathbf{1{,}7910} < \mathbf{2{,}00}$$

**Faltan 0,209.** La ruta C del ADR 0168 lo decía antes de medir, y la fase 4 lo confirmó: con el
ítem confirmando 1 de 4, la ruta C **no llega**.

| eje | resolución | ¿qué haría falta para un segundo paso? |
| --- | ---: | --- |
| capacidad | 0,7500 | `n` mayor: con 8 tareas la Δ mínima detectable es 0,42 puntos |
| cobertura | 0,0410 | 1 tarea más de 43; **sí es alcanzable** |
| versatilidad | 1,0000 | ya está a techo: no puede dar más |

**El eje que puede dar el paso que falta es cobertura** (0,041 por tarea), y haría falta **5 tareas**
más para 0,209. Eso es trabajo de la ronda 90 y no se hace aquí.

## 6 · El control negativo por eje (R92), uno por uno

| eje | control | veredicto |
| --- | --- | --- |
| capacidad | barajar el reparto entre células | `efecto real` |
| cobertura | barajar el coste | `efecto real` |
| coherencia | barajar los supervivientes | **`efecto real (negativo)`** → retirada |
| versatilidad | barajar la categoría ganada | `fragil` |

**Ningún eje se declara `artefacto`**: R82 lo prohíbe como veredicto global, y aquí ninguno lo es —el
de coherencia es un efecto **negativo** medido, no un artefacto—.

## 7 · Reproducir

```bash
.venv/Scripts/python.exe scripts/compute-capacity.py --quiet
.venv/Scripts/python.exe scripts/compute-capacity.py --json
.venv/Scripts/python.exe scripts/check-capacity-delta.py --json
```
