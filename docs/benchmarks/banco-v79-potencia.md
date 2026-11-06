# Potencia estadística de los bancos: la tabla que cambia tres conclusiones

- **Fecha:** 2026-11-06
- **Regla:** R73 · [ADR 0103](../../adr/0103-statistical-power.md)
- **Reproducir:** `python scripts/statistical-power.py`

## 1 · La corrección de la fórmula, antes de la tabla

El enunciado de la ronda propone `poder ≈ 1 − (1−p0)^N`. **Esa es la probabilidad de ver al menos un
acierto, no la potencia del test.**

La prueba que este proyecto usa es de **signos sobre pares discordantes**. Si la célula sola nunca
gana, con `d` pares discordantes todos del lado del tejido, `p = 2^{−d}`, y `p < 0,05` exige
**`d ≥ 5`**. La potencia es, por tanto:

$$\text{potencia}(N, r) = P(X \ge 5),\qquad X \sim \mathrm{Binomia}(N, r)$$

donde `r` es la proporción de tareas en que el tejido acierta y la mejor célula no.

## 2 · La tabla, calculada exacta

| `r` (tasa real asumida) | N=40 | N=61 | N=80 | N=90 | N=100 | N=150 | **N para potencia 0,80** |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0,02 | 0,001 | 0,008 | 0,022 | 0,036 | 0,051 | 0,183 | **335** |
| 0,05 | 0,048 | 0,189 | 0,371 | 0,458 | 0,564 | 0,874 | **134** |
| 0,08 | 0,213 | 0,545 | 0,777 | **0,830** | 0,910 | 0,994 | **83** |
| 0,1148 | 0,492 | 0,844 | 0,960 | **0,977** | 0,992 | 1,000 | **58** |
| 0,15 | 0,737 | 0,962 | 0,995 | 0,999 | 1,000 | 1,000 | **44** |

## 3 · Las tres conclusiones que cambia

### 3.1 · El banco de 61 **sí tenía** potencia suficiente

Con `r = 0,1148` —la tasa que el propio banco de 61 muestra— **N=61 da potencia 0,844**. Es decir: si
el efecto tuviera esa tasa, el banco lo habría visto con un 84 % de probabilidad.

**El banco de validación de 49 tenía la misma potencia de sobra** (≈ 0,65 con `r = 0,1148`).

### 3.2 · El fallo de validación **no es falta de potencia**: es una tasa distinta

Si la tasa fuera la del banco ampliado (0,1148), la probabilidad de observar **≤ 1 acierto en 49
tareas** es **`p = 0,0187`**. Está por debajo de 0,05.

**Conclusión:** la tasa del banco de validación **no es** la del banco ampliado. Los dos bancos no
miden lo mismo, y la diferencia es estadísticamente incompatible con una tasa común.

**Cuatro rondas han dicho «faltan tareas». La cuenta dice que no.**

### 3.3 · Pero un nulo con N=90 **no** prueba la ausencia de efecto

Con `N = 90` y `r = 0,02`, la potencia es **0,036**. Es decir: si la tasa real fuera del 2 %,
**observar cero victorias sería lo normal.**

**Un resultado nulo en esta ronda no descarta el efecto: descarta que la tasa llegue al 8 %.** Esa es
la frase que tiene que ir en el veredicto, y es la diferencia entre un «no» honesto y un «no» que se
pasa de largo.

## 4 · La decisión de diseño para los dos bancos ciegos

| parámetro | valor | por qué |
| --- | ---: | --- |
| tareas por banco (`N`) | **90** | potencia 0,830 con `r = 0,08`; 0,977 con `r = 0,1148` |
| tasa asumida (`r`) | **0,08** | conservadora: por debajo de las dos observadas (0,115 y 0,145) |
| potencia declarada | **0,830** | `statistical-power.py` |
| **lo que NO se puede descartar** | **una tasa ≤ 0,036** | con N=90, `r=0,02` da potencia 0,036 |
| pares discordantes necesarios | **≥ 5** | `2^{-5} = 0,031 < 0,05` |

**Y una advertencia que se publica por adelantado:** si los dos bancos ciegos de 90 tareas no
reproducen el efecto, el veredicto `artefacto` significará **«la tasa del efecto no llega al 8 %»** y
**no** «el efecto no existe en ninguna parte». Escribirlo ahora evita que se lea después como una
retirada mayor de la que es.

## 5 · Por qué no se construyen 335 tareas

Porque para descartar una tasa del 2 % harían falta **335 tareas por banco**, y con la capacidad de
inferencia de esta máquina eso son ~6 horas por banco y **no cambiaría la decisión**: si la tasa fuera
del 2 %, el efecto sería **indistinguible de cero para cualquier aplicación práctica** —haría falta un
banco de 335 tareas para verlo, y el producto no tiene 335 tareas.

**El umbral de relevancia práctica es el que declara R73, no el que la estadística permitiría.** Un
efecto del 2 % que exige 335 tareas para demostrarse no sostiene un producto.

## 6 · Lo que esta tabla no hace

- **No elige la `r` por conveniencia.** Se publican las cinco filas; la elegida (0,08) es la más
  conservadora de las dos observadas y se declara.
- **No sustituye a la medición.** Dice qué se podrá concluir **si** el resultado sale nulo, antes de
  que salga.
