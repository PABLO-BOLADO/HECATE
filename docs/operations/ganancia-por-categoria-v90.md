# Ganancia por categoría: el tejido pierde las cuatro, y por cuánto (v90 · T64)

> **Artefacto de T64.** La regla de la ganancia por categoría exige **≥3 categorías con ≥+6 puntos**.
> Esta ronda **no la cumple**, y este documento publica el margen exacto de cada categoría en vez de
> resumirlo en un «no».

## 1 · La tabla, sobre el banco ciego

`examples/ciego-1-v82.json`, 80 tareas, sello `a64c19bf…9045`, **20 tareas por categoría**. El «tejido»
compone con `sintesis_por_tipo` sobre **dos** células; la «mejor célula» es la primera del orden sola.

| categoría | tejido | mejor célula | **Δ** | ¿≥ +6? |
| --- | ---: | ---: | ---: | :---: |
| matemáticas | 0,7903 | **0,8452** | **−0,0549** | no |
| código | 0,7235 | **0,7986** | **−0,0752** | no |
| creatividad | 0,3382 | **0,4126** | **−0,0744** | no |
| uso de herramientas | 0,6538 | **0,7004** | **−0,0466** | no |

**El tejido pierde las cuatro.** No hay ninguna categoría en la que gane, y por tanto la regla
(≥3 con ≥+6) se incumple en su primera condición.

Ninguna diferencia llega a **+6 puntos**; las cuatro están entre −4,66 y −7,52 puntos **por debajo**.
El eje de versatilidad vale **0,0000** por esto, y su desenlace es `fragil` porque su barajado tampoco
fabrica victorias.

## 2 · Lo que esta tabla NO dice, y es importante

**No dice que el tejido sea peor que una célula.** Dice que **en este banco y con esta composición**
puntúa por debajo de la mejor célula sola en las cuatro categorías.

La diferencia con las otras mediciones de la ronda es de **métrica**, no de sistema:

| medición | qué cuenta | resultado |
| --- | --- | --- |
| esta tabla (nota media del juez) | la **nota** de cada respuesta, promediada | el tejido pierde 4,7–7,5 pts |
| `verificacion_cruzada` sobre 140 tareas | **tareas resueltas** (nota ≥ 0,70) | el pool de 2 resuelve **63**, la mejor célula sola **59** |

Un tejido puede tener **nota media más baja** y **más tareas resueltas**: la media castiga los casos
donde la composición estropea una respuesta que ya era buena, y no premia los casos donde rescata una
que la célula sola fallaba. Las dos cifras son ciertas y miden cosas distintas.

**No se elige la favorable.** Se publican las dos y se dice cuál lee cada ítem: `versatilidad` lee la
de esta tabla (nota por categoría) y vale 0; `cobertura_coste` lee tareas resueltas y vale 0,6714.
R123 —un concepto, una cifra— se respeta porque **no son el mismo concepto**: una es la nota, la otra
es el recuento de resueltas.

## 3 · El margen que haría falta

Para cumplir la regla hacen falta **3 categorías con ≥ +6 puntos**. Hoy las cuatro están en negativo.
El recorrido mínimo sería:

| categoría | Δ actual | hace falta | recorrido |
| --- | ---: | ---: | ---: |
| matemáticas | −5,49 | +6,00 | **+11,49 pts** |
| uso de herramientas | −4,66 | +6,00 | **+10,66 pts** |
| creatividad | −7,44 | +6,00 | **+13,44 pts** |
| código | −7,52 | +6,00 | **+13,52 pts** |

**Tres categorías tendrían que mejorar más de diez puntos cada una.** Eso no es un ajuste de política
de consulta: es otro modelo, o un corpus distinto. Y explica por qué `versatilidad` vale 0 y no se
mueve en esta ronda: su resolución declarada es **1,00 punto de capacidad por categoría**, y no hay
ninguna a un paso.

## 4 · Por qué no se mueve en esta ronda

- **No hay generaciones** en el presupuesto para volver a correr 140 tareas con otro corpus.
- **Cambiar la composición** para favorecer categorías concretas sería elegir la política mirando el
  resultado de la política, y las cuatro categorías tienen la misma `n = 20`: no hay una muestra
  pequeña que esté distorsionando una fila.
- **El banco no se re-sella.** Es el de la ronda 82, y re-sellarlo con estas cifras delante sería
  construir el banco sabiendo el resultado (R72).

## 5 · Lo que este documento no afirma

- **No afirma** que el tejido no pueda ganar por categoría. Afirma que hoy no gana en ninguna.
- **No afirma** que `sintesis_por_tipo` sea peor que `seleccion` en nota: no se ha corrido esa
  comparación por categoría en esta ronda.
- **No cambia la regla.** Sigue en ≥3 categorías con ≥+6 puntos; no se ablanda.

## 6 · Reproducirlo

```bash
.venv/Scripts/python.exe scripts/measure-ejes-v82.py     # emite ejes-ciegos-v87.json
```

El campo `bancos["ciego-1-v82.json"].por_categoria` es la fuente literal de la tabla del §1.
