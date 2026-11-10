# `capacidad_solo_tejido` con el pool de 2: el pool no lo mueve, y aparece otra cosa (v90 · T56)

> **Artefacto de T56.** El ítem vale **0,375** y está declarado **no medible** (3 de 8, `p = 0,7266`).
> La fase 5 lo re-deriva a cada tamaño de consulta. El resultado: **el pool no lo mueve**, y en el
> camino aparece una inconsistencia de método que se documenta y **no se cobra**.

## 1 · Qué mide

```
estado = solo_tejido / (solo_tejido + solo_router)
```

sobre las tareas **discordantes**: aquellas en las que el tejido y el router **no coinciden** en si
resuelven o no. Se mide sobre el mismo banco ciego (`ciego-1-v82.json`, 80 tareas, sello
`a64c19bf…`).

## 2 · La tabla, a cada tamaño de consulta

| `k` | solo_tejido | solo_router | discordantes | **estado** | `p` |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 0 | 6 | 6 | 0,0000 | 0,031 |
| **2** | **3** | **3** | **6** | **0,5000** | **1,000000** |
| 3 | 3 | 3 | 6 | 0,5000 | 1,000000 |
| 6 | 4 | 2 | 6 | 0,6667 | 0,687500 |

**`k = 2` y `k = 3` dan exactamente el mismo resultado.** El pool de 2 **no mueve este eje**: la
tercera célula no cambia quién gana en ninguna de las 80 tareas de este banco.

## 3 · Lo que aparece: el eje se midió con un método que el sistema ya no usa

`ejes-ciegos-v87.json` —de donde sale el 0,375— tiene:

```
"resueltas_tejido": 41,
"resueltas_router": 43,
"solo_tejido": 3,
"solo_router": 5,
```

Las **41** resueltas del tejido son con **`seleccion`**. Con **`sintesis_por_tipo`** —el método que
R113 recableó en la ronda 86 para `cobertura_coste`— el tejido resuelve **43**, y dos de las cinco
tareas «solo router» pasan a «ambas»:

```
"resueltas_tejido": 43,
"resueltas_router": 43,
"solo_tejido": 3,
"solo_router": 3,
```

Es decir: **el eje de capacidad nunca se re-derivó después de R113.** Es una tercera instancia de la
familia «trabajo medido que no llega al número» (N1, N2 del baseline).

## 4 · Y por eso NO se cobra: la mejora sería un paso con `p = 1,0`

Si se adoptara el método nuevo, el estado pasaría de **0,375 a 0,500**, es decir **+0,750 puntos** de
capacidad. **No se adopta**, y las razones son tres:

**Primera: el delta es exactamente un paso de la resolución.** Con 8 discordantes, el paso es
1/8 = **0,125**, y el delta es **exactamente 0,125**. R126 prohíbe afirmar nada en el borde de la
resolución, y esto está *en* el borde, no por encima.

**Segunda: la evidencia empeora al subir la cifra.** `p` pasa de **0,7266 a 1,000000**. El punto
estimado se acerca al 0,5 del azar y la significación se hace nula. **Un número que sube mientras su
evidencia desaparece no es una mejora**, es el defecto que esta ronda documenta en otros dos sitios.

**Tercera: es un cambio de método de composición, y R106 exige ablación.** Cambiar de `seleccion` a
`sintesis_por_tipo` en este eje es un cambio de composición. No se ha corrido ninguna ablación que lo
valide, así que no hay veredicto posible.

## 5 · Lo que se publica en su lugar

| | |
| --- | --- |
| el pool de 2 **no** mueve el eje | medido: 0,500 en `k = 2` y en `k = 3` |
| el eje sigue **no medible** | `p = 1,0` con 3 contra 3 |
| la inconsistencia de método | **documentada aquí**, con las dos cifras al lado |
| el estado que la fórmula lee | **0,375, sin cambio** |
| qué haría falta para cobrarlo | un ADR que recablee el numerador del eje de capacidad **y** una ablación que lo valide |

El estado **0,375** se mantiene. No es un hueco rellenado: es un número que no se mueve porque no hay
evidencia para moverlo, y eso es un estado legal.

## 6 · El control negativo

Barajar la tarea (semilla 90), a cada tamaño:

| `k` | real | barajado | desenlace |
| ---: | ---: | ---: | --- |
| 1 | 0,0000 | 0,0000 | `artefacto` |
| **2** | **0,5000** | **0,0000** | **`efecto real`** |
| 3 | 0,5000 | 0,0000 | `efecto real` |
| 6 | 0,6667 | 0,0000 | `efecto real` |

En `k = 1` el desenlace es `artefacto` porque el valor real ya es 0: no hay señal que pueda caer. Es
el mismo caso que el eje de versatilidad con 0 victorias — un eje en el suelo no se puede falsar.

En `k = 2` la señal cae de 0,5 a 0 y el desenlace es `efecto real`: **lo que el eje mide es la
correspondencia entre respuesta y tarea**. Lo que no puede hacer es distinguir 3 contra 3 del azar.

## 7 · Lo que este documento no afirma

- **No afirma** que el tejido no sea superior en capacidad. Afirma que **este eje, con 80 tareas y 6
  discordantes, no lo puede demostrar** — y eso ya estaba escrito en el estado de la ronda.
- **No afirma** que 0,500 sea falso. Es lo que da el método que el sistema usa; lo que falta es la
  evidencia y el ADR.
- **No mueve el estado.** Queda en 0,375 con la inconsistencia declarada.

## 8 · Reproducirlo

```bash
.venv/Scripts/python.exe scripts/build-eje-capacidad-v90.py
```
