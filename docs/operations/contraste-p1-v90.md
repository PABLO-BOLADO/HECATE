# P1 · el contraste, con la predicción escrita antes (v90 · T23)

> **Artefacto de T23.** R12 exige la hipótesis falsable **con sus predicciones escritas en el
> baseline**; R73 exige la potencia calculada antes de concluir. Las dos cosas están en
> `docs/operations/prompt90-baseline.md`, depositado en el commit `6bed948` — **antes** de esta
> medición, que se hizo después.
>
> Medición: `.venv/Scripts/python.exe scripts/measure-calidad-v90.py`
> Artefactos: `examples/calidad-v90.json`, `examples/notas-v90.json`

## 1 · La hipótesis, tal como se escribió

> **P1.** Re-medir `calidad_del_banco` con el juez de tres componentes (R84) sube la nota del ítem
> de **0,5645** a **≥ 0,62**.

| campo | valor escrito antes de medir |
| --- | --- |
| magnitud | `calidad_del_banco` = nota media de `qwen2.5-3b` sobre **140 tareas** |
| instrumento | `TaskJudge` de 3 componentes, calibración de tanda |
| valor de partida | **0,5645** (`policies-ab-v39.json`, juez de 1 componente) |
| predicción | **≥ 0,6200** |
| criterio de falsación | **< 0,6000** |
| lo que se mueve si acierta | `0,04 × (0,62 − 0,5645) × 100 = +0,22` puntos |

## 2 · La medición

| | valor |
| --- | ---: |
| instrumento anterior (1 componente, coseno) | 0,5645 |
| **instrumento vigente (3 componentes, con calibración)** | **0,5265** |
| Δ del instrumento | **−0,0380** |
| puntos de capacidad | **−0,152** |

Cuadra con la fórmula: `0,04 × (−0,0380) × 100 = −0,152`. Y la cifra de partida de la ronda
(68,92) pasa a **68,77** con este solo cambio.

## 3 · El veredicto

**P1 FALSADA.** No roza el umbral: queda **0,0935 por debajo** de la predicción y **0,0735 por
debajo** del criterio de falsación. No hay margen para discutir si el resultado es ruido.

Por R14, una falsación **no se re-mide** sin reabrir el ADR. Queda registrada como falsada y la
ronda sigue con las otras predicciones.

## 4 · La potencia, calculada antes (R73)

La predicción era «la nota sube de 0,5645 a ≥ 0,62», un salto de **+0,0555**. La pregunta que R73
obliga a contestar antes de concluir nada es: *¿cuántas de las 140 tareas tendrían que cambiar de
nota para que el salto se viera?*

Con el instrumento anterior se acertaba `0,5645 × 140 = 79` tareas. Con el nuevo, `0,5265 × 140 =
74`. La diferencia es de **5 tareas**, y va en la dirección **contraria** a la predicha. Para que P1
se cumpliera habrían tenido que cambiar **+8 tareas** en la dirección buena. Se observaron **−5**.

El signo es opuesto, así que la potencia no rescata nada: no es que faltara muestra, es que el
efecto va al revés. Con `n = 140` la resolución del ítem es `1/140 = 0,0071` de nota, muy por
debajo del efecto predicho (+0,0555): el instrumento **sí** podía distinguirlo, y distinguió lo
contrario. Esa es la diferencia entre «no medible» y «medido y falso».

## 5 · Por qué se equivocó la predicción, y qué enseña

La predicción se apoyaba en el `0,6404` de `pool-v81.json`, que el enunciado presentaba como «la
nota con el juez de tres componentes». Ese número existe y es reproducible, pero **no es la nota
del banco**:

| magnitud | tareas | calibración | valor |
| --- | ---: | --- | ---: |
| `puntuar_una` — como mide `measure-specialist-v81.py` | 50 | **no** | 0,6384 |
| `puntuar_tanda` sobre la muestra parcial | 50 | sí | 0,6946 |
| `puntuar_tanda` sobre el banco entero — **el ítem** | 140 | sí | **0,5265** |

El `0,6404` combina **dos** reducciones que empujan en la misma dirección:

1. **Quita 4 categorías de 7.** Las 50 primeras son `matematicas` 20 + `codigo` 20 +
   `conocimiento` 10; faltan `creatividad`, `razonamiento`, `depuracion` y `uso_herramientas`, que
   son justo donde esta celda va peor (razonamiento 0,3634 frente a corrección 0,6106).
2. **Quita la calibración.** El 0,20 de ese componente se reparte 50/50 entre corrección y
   razonamiento (`TaskJudge._combinar`), lo que sube la nota de esta celda **0,1514** (0,4870 →
   0,6384).

Es la lección de la ronda 80 otra vez, con otro disfraz: **un número que sube al cambiar de banco
no es un número que sube**, y aquí subía por cambiar de banco **y** de método a la vez. La defensa
es la que ya está escrita: declarar denominador e instrumento en el ADR **antes** de medir. El
baseline de esta ronda declaró los dos (140 tareas; 3 componentes con calibración de tanda), y por
eso la falsación es limpia aunque duela.

## 6 · Lo que NO se hace con este resultado

- **No se baja el umbral del ítem.** 0,5265 es lo que hay.
- **No se cambia la celda activa** a `llama-3.2-3b` (0,6180) para recuperar la cifra: sería elegir
  con el resultado a la vista.
- **No se re-mide** con otro corte para ver si «mejora» (R14).
- **No se declara artefacto.** El instrumento nuevo mide más cosas y mide mejor; que la cifra baje
  es información sobre el sistema, no un fallo del instrumento. R82 lo prohíbe expresamente.

## 7 · Qué queda por delante

La ruta A del enunciado perdía su premisa: **no había +2,55 esperando en este ítem**. Hay −0,15. La
cuenta de R38 sigue abierta en las fases 3, 4 y 5 (latencia, tokens, consulta adaptativa), y si no
compensan, el ADR de techo estructural (R46) se escribe **con la tabla de márgenes y sin mover el
umbral**. Es exactamente lo que el baseline dejó escrito antes de empezar.
