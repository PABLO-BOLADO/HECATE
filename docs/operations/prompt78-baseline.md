# Baseline del prompt 78 · la composición que resta y el instrumento que miente

- **Fecha:** 2026-11-06
- **Punto de partida:** `v4.1.2` en `4641943`, `HEAD == origin/main`, árbol limpio.
- **Qué se comprueba aquí:** los números de partida, **el recálculo de la capacidad al aplicar R67
  (§4, hecho antes de implementarla)** y las dos consecuencias que ordenan toda la ronda.

## 1 · Los números de partida, cada uno con su comando

| # | cifra | valor | de dónde sale |
| --- | --- | --- | --- |
| 1 | versión | **`4.1.2`** | `git describe --tags` |
| 2 | puerta | **53 de 53** | `bash scripts/verify.sh` |
| 3 | capacidad | **75,52 %** | `python scripts/compute-capacity.py` |
| 4 | banda 0,60 · banco ampliado | **7 de 61**, `p = 0,0078` | `collective-intelligence-v77.json` |
| 5 | banda 0,60 · banco independiente | **1 de 49**, `p = 0,5000` | `collective-intelligence-v77-val.json` |
| 6 | banda 0,70 | **1 de 61** | idem |
| 7 | `ttft` | **222,8 ms** (rango intra-tanda 4,79 %) | `examples/api-latency.json` |
| 8 | backlog | **8 de 15** abiertos (4 hardware + 4 de la ronda 77) | `grep` sobre `backlog.md` |

**Puerta y hook:** `pre-push` instalado. **Aviso medido:** ese hook ejecuta `verify.sh` completo
(~55 min) en cada push, así que un push tarda mucho y **parece colgado** sin estarlo.

## 2 · Las tres cosas que la ronda 77 dejó sobre la mesa

| # | hallazgo | cifra | qué obliga |
| --- | --- | --- | --- |
| 1 | **el efecto no se reproduce** en un banco independiente | 7/61 (`p = 0,0078`) vs **1/49 (`p = 0,50`)**; el control negativo barajado **alcanza el valor real** | R68: el efecto válido exige `p < 0,05` en **los dos** bancos |
| 2 | **la composición resta** | concatenar empeora en **51 de 61** tareas (holgura mediana −0,1619) mientras el pool tiene **30 de 122** pasos a ≥ 0,70 | R69: composición por paso, no por respuesta |
| 3 | **el instrumento de latencia no tiene resolución** | rango intra-tanda 4,79 % pero **21,2 % entre corridas idénticas** | R70: arreglar el instrumento antes de optimizar |

## 3 · El defecto estructural que R67 corrige

`compute-capacity.py` calcula el ítem `tareas_resueltas` (peso 0,06) así:

```python
"tareas_resueltas": (
    metrica["resueltas_mejor_celda"] / metrica["total"],
    "examples/emergence-rescored.json -> metricas['0.7'].resueltas_mejor_celda / total",
)
```

Es decir: lee el **banco de 140**. El banco compuesto **no aparece en ningún ítem**. La ronda 77 lo
demostró antes de trabajar y por eso su trabajo científico valió **0,00 puntos por construcción**.

**R67 lo corrige con un ítem nuevo.** Este baseline calcula el efecto **antes** de escribirlo, para
que nadie pueda decir después que se eligió el reparto que convenía.

## 4 · El reparto elegido, y por qué ese

**El reparto:** la dimensión `Cobertura` vale **0,12** y no se toca. Dentro de ella, los 0,12 se
reparten ahora en **tres** ítems en vez de dos:

| ítem | antes | **después** |
| --- | ---: | ---: |
| `calidad_del_banco` | 0,06 | 0,06 |
| `tareas_resueltas` (banco de 140) | 0,06 | **0,02** |
| **`tareas_compuestas_resueltas`** (banco compuesto) | — | **0,04** |
| **total `Cobertura`** | **0,12** | **0,12** |

**Por qué se toma de `tareas_resueltas` y de ningún otro sitio:** los dos ítems miden lo mismo
—«cuántas tareas se resuelven»— sobre bancos distintos. Quitarle peso a uno para dárselo al otro es
el único reparto que **no cambia el peso de ninguna otra dimensión** y que no favorece a un ítem que
esté alto.

**Por qué no se reescala todo por 0,96:** bajaría todos los ítems un 4 % y la capacidad caería ~3
puntos de golpe sin que nada hubiera empeorado. Eso no sería un arreglo, sería un cambio de escala
disfrazado de medición.

**Por qué no se toma de un ítem que vale 1,000** (`tests_en_verde`, `cero_huerfanos`): quitarle peso
a un ítem que está en su máximo y dárselo a uno que vale 0,11 **baja** la cifra, y el incentivo
perverso sería que alguien lo deshiciera. Se toma del ítem análogo y punto.

### 4.1 · El valor del ítem nuevo, con la regla de R67

R67 dice: «Si el banco compuesto confirma en banco ampliado pero no en validación independiente, el
valor se pondera por la fracción de bancos que confirman.»

| | valor |
| --- | --- |
| `n_tejido / total` en el banco ampliado | 7 / 61 = **0,1148** |
| `n_tejido / total` en el banco independiente | 1 / 49 = **0,0204** |
| bancos que confirman (`p < 0,05`) | **1 de 2** |
| **valor del ítem** | 0,1148 × (1/2) = **0,0574** |

### 4.2 · El efecto sobre la capacidad, calculado a mano ANTES de implementar

| ítem | peso | valor | aporta antes | aporta después |
| --- | ---: | ---: | ---: | ---: |
| `tareas_resueltas` | 0,06 → 0,02 | 0,279 | 0,01674 | **0,00558** |
| `tareas_compuestas_resueltas` | — → 0,04 | 0,0574 | — | **0,00230** |
| | | | **0,01674** | **0,00788** |

**Delta de definición: −0,00886 → capacidad 75,52 % → ≈ 74,63 %.**

**Y esto hay que decirlo con claridad: aplicar R67 BAJA la capacidad 0,89 puntos.** No es un error y
no es un efecto colateral: es el precio de medir lo que de verdad se ha conseguido. La ciencia de
esta ronda dice `7 de 61` con un banco que no reproduce, y **eso vale menos que los 39 de 140** del
banco viejo, que sí se reproduce en todos los bancos. Si el reparto nuevo subiera la cifra, sería
porque el reparto está elegido para subirla.

**Consecuencia sobre R38:** el objetivo de esta ronda pasa a ser **≥ 77,52 %** pero **medido con la
fórmula nueva**, que arranca en ≈ 74,63 %. Es decir: la ronda tendría que subir **+2,89 puntos** para
cumplir R38, de los cuales **+0,89 son de definición** (recuperar lo que R67 quitó, lo que exige que
el banco compuesto empiece a confirmar en los dos bancos). **Lo publico aquí para que no parezca
después una excusa.**

**Predicción escrita antes de medir:** si P2 (composición por paso) no sube el número de tareas
resueltas del tejido, **la capacidad queda por debajo de 74,63 % y el release sería `v4.1.3`**.

> **Corrección al cerrar la ronda (2026-11-06).** La primera mitad se cumple: P2 **no** sube las
> resueltas sobre las mismas tareas (7 → 6) y la capacidad queda en **74,52 %**. La segunda mitad
> **no**: R38 **no se mide ronda a ronda**, se mide contra el último release y con los mismos
> umbrales, y con esa vara el sistema sube **+2,88** desde `v4.1.0`. **El release es `v4.2.0`**
> ([ADR 0100](../adr/0100-release-v78.md) §1.1). Se deja la predicción original sin borrar: es lo que
> se escribió antes de medir, y el error está identificado.

## 5 · Lo que la ronda 78 se propone, con el criterio delante

| objetivo | criterio | dónde se lee |
| --- | --- | --- |
| R67 aplicada | ítem con peso ≥ 0,04 y valor calculado del banco compuesto | `capacity-delta-v78.md` |
| el instrumento de latencia tiene resolución | piso de ruido **< 5 %** o techo declarado con ADR | `instrumento-latencia-v78.md` |
| la composición por paso gana | `score_tejido(P2) > score(P1) + 0,03` | `composicion-por-paso-v78.md` |
| el efecto se reproduce o se declara frágil | `p < 0,05` en **los dos** bancos | `collective-intelligence-v78.md` |
| especialistas con criterio | A (score +0,02) **y** B (p baja) **y** C (tokens ≤ +15 %) | `especialistas-v78.md` |
| paper v2 con la fragilidad dentro | 8 secciones, ≥15 referencias, las dos cifras | `paper/hecate-v4.2.0-draft.md` |
