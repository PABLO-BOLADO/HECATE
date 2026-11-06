# ADR 0103 · R73 · La potencia se declara antes del experimento

- **Estado:** aceptado, **vinculante**
- **Fecha:** 2026-11-06
- **Cumple:** R73 · corrige la fórmula propuesta en el enunciado de la ronda

## 1 · La corrección técnica, primero

El enunciado propone `poder ≈ 1 − (1−p0)^N`. **Esa no es la potencia del test que este proyecto usa.**

`1 − (1−p0)^N` es la probabilidad de ver **al menos un** acierto. La decisión no se toma con un
acierto: se toma con la prueba de **signos sobre pares discordantes**. Si la célula sola nunca gana,
con `d` pares discordantes todos del lado del tejido, `p = 2^{−d}`, y `p < 0,05` exige **`d ≥ 5`**.

Por tanto la potencia es:

$$\text{potencia}(N, r) = P\bigl(X \ge 5\bigr),\quad X \sim \mathrm{Binomia}(N, r)$$

donde `r` es la proporción de tareas en que **el tejido acierta y la mejor célula no**.

`python scripts/statistical-power.py` la calcula exacta, sin aproximación normal.

## 2 · La tabla, calculada

| `r` (tasa real) | N=40 | N=61 | N=80 | N=100 | N=150 | **N para 0,80** |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0,02 | 0,001 | 0,008 | 0,022 | 0,051 | 0,183 | **335** |
| 0,05 | 0,048 | 0,189 | 0,371 | 0,564 | 0,874 | **134** |
| 0,08 | 0,213 | 0,545 | 0,777 | 0,910 | 0,994 | **83** |
| 0,1148 | 0,492 | 0,844 | 0,960 | 0,992 | 1,000 | **58** |
| 0,15 | 0,737 | 0,962 | 0,995 | 1,000 | 1,000 | **44** |

**Leer la tabla con cuidado, porque cambia la conclusión de tres rondas:**

- **Un banco de 61 tareas con `r = 0,115` tiene potencia 0,844.** Es decir: **el banco de 61 SÍ tenía
  potencia suficiente.** El fallo de reproducción **no fue falta de potencia**.
- **Con `r = 0,02`, 80 tareas dan potencia 0,022.** Hacen falta **335** tareas. Si la tasa real fuera
  del 2 %, ningún banco razonable la vería.
- **La `r` que se usa para diseñar no puede ser la del banco que ya funcionó**, porque esa es
  precisamente la que está en duda. Ese razonamiento circular es lo que hace que cuatro rondas hayan
  dicho «faltan tareas» sin que nadie comprobara de qué tasa hablaba.

## 3 · La prueba de que no era potencia

Si la tasa del banco ampliado (`7/61 = 0,1148`) hubiera sido la real, la probabilidad de observar
**≤ 1 acierto en 49 tareas** es **`p = 0,0187`**.

**Eso está por debajo de 0,05.** No es que el banco de 49 fuera pequeño: es que **la tasa de los dos
bancos es distinta**, y la diferencia es estadísticamente incompatible con una tasa común.

**Conclusión que este ADR fija:** el fallo de reproducción **no se explica por potencia**. Se explica
porque las tareas del banco de validación no producen el efecto. Cualquier diagnóstico que empiece por
«el banco era demasiado pequeño» está sin hacer la cuenta.

## 4 · La decisión

**Antes de construir un banco se publica una fila con `N`, `r` asumida, potencia resultante y la
fuente del cálculo**, en `docs/benchmarks/banco-v79-potencia.md`. Y se declara explícitamente qué tasa
**no** se podría detectar con ese `N`.

**Para esta ronda:** `N = 90` por banco, con `r = 0,08` asumida → **potencia 0,83**.
`r = 0,115` → **potencia 0,98**. Y se publica la parte incómoda: **con `N = 90`, una tasa real del 2 %
se detectaría con potencia 0,036**, así que un resultado nulo **no probaría la ausencia de efecto**;
probaría que **la tasa no llega al 8 %**.

## 5 · Lo que este ADR prohíbe

- **Prohibido construir un banco sin declarar `N`, `r` y potencia antes.**
- **Prohibido interpretar un resultado nulo como «no hay efecto» sin decir qué tasas se podían
  descartar.** Un nulo con potencia 0,03 no descarta nada.
- **Prohibido subir `N` después de ver el resultado** para «confirmar mejor». Eso es repetir hasta que
  salga con otro nombre.
- **Prohibido usar `1 − (1−p0)^N` como potencia.** No es la potencia de la prueba de signos, y usarla
  infla la potencia aparente de bancos pequeños.

## Verificación

`python scripts/check-rules.py --solo-potencia`, **paso 60** de `verify.sh`: exige que
`docs/benchmarks/banco-v79-potencia.md` tenga una fila por banco con `N`, `r`, **potencia calculada** y
la tasa que no se puede descartar, y que los números coincidan con `scripts/statistical-power.py`.
