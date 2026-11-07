# Versatilidad · categorías y formatos donde el tejido gana

- **Fecha:** 2026-11-07
- **Tickets:** T47–T48
- **Reglas:** R81 · [ADR 0109](../adr/0109-holistic-intelligence.md)
- **Reproducir:** `python scripts/measure-holistic-intelligence.py`
- **Datos:** `examples/holistic-v80.json`

## 1 · Las dos dimensiones, y el umbral

La versatilidad tiene **dos dimensiones** y ninguna es «más tareas resueltas»:

| dimensión | definición | umbral |
| --- | --- | --- |
| **categorías** | categorías donde el tejido cubre ≥ **50 %** de las tareas y la mejor célula **no** | ≥2 para manifestar |
| **formatos** | formatos (respuesta corta, JSON, código, prosa, tabla, lista) donde el tejido cubre ≥50 % y la célula no | ≥2 para manifestar |

**El umbral del 50 % define «categoría cubierta».** Sin él, la cifra es un recuento sin significado:
un tejido que resuelve 1 de 20 en las 7 categorías tendría «7 categorías tocadas» y ninguna cubierta.

## 2 · Las cifras por categoría

| categoría | tejido | mejor célula | ¿gana el tejido? |
| --- | ---: | ---: | --- |
| `codigo` | 0,40 | **0,55** | no |
| `conocimiento` | **0,70** | 0,65 | **sí en tasa, no en el criterio** |
| `creatividad` | 0,25 | 0,30 | no |
| `depuracion` | 0,25 | 0,25 | empate |
| `matematicas` | 0,30 | **0,80** | no |
| `razonamiento` | 0,50 | **0,70** | no |
| `uso_herramientas` | 0,50 | **0,65** | no |

**Categorías ganadas: 0.** Se exigen 2. **Nivel: `no manifiesta`.**

### 2.1 · El caso `conocimiento`, que parecía una victoria

El tejido saca **0,70** frente a los **0,65** de la mejor célula. Es la única categoría donde el
tejido supera a la mejor célula en tasa. **Y no cuenta**, porque el criterio no es «gana» sino
«cubre el 50 % mientras la célula no»: las dos superan el 50 %, así que no hay categoría ganada.

**Ese matiz importa.** Si el criterio fuera «tasa mayor», el eje manifestaría con una categoría y un
margen de 0,05 que está dentro del ruido del juez. El criterio del 50 % es más honesto y **más
exigente**, y aquí es el que decide.

## 3 · Los formatos: no medidos, y por qué

El banco tiene 6 formatos declarados (`respuesta corta`, `JSON`, `código`, `prosa`, `tabla`, `lista`)
en el campo `herramienta` de `judge-tasks.json`. **Pero las respuestas medidas no están etiquetadas
por formato**, solo por categoría. Medir formatos exigiría etiquetar las 840 respuestas a mano o
re-generarlas con el formato como variable.

**Se declara `no medida`, no se estima.** Un eje con una dimensión medida y otra declarada vale lo
que vale la medida: **0 categorías, nivel `no manifiesta`**.

## 4 · El cuello, y por qué es el pool

En 5 de 7 categorías el router elige una célula que **supera al consenso**. La conclusión no es «el
pool es malo»: es que **con un solo `Specialist` (`qwen2.5-3b`) y cinco células que no ganan en
nada**, el consenso solo puede promediar mediocridades.

R82 lo dice: el pool es variable por naturaleza y lo que se mide es su aprovechamiento. Aquí el
aprovechamiento es real (coherencia 0,5) y **el rendimiento no**, porque no hay diversidad que
aprovechar. **Cuello: pool.**

## 5 · Qué lo cerraría

| hipótesis | cómo se probaría |
| --- | --- |
| un segundo `Specialist` real daría categorías ganadas | R71: contribución marginal +0,02, `p` baja, tokens ≤ +15 % |
| el consenso necesita una regla mejor, no más células | comparar medoide contra voto por verificación (ronda 81) |

**Las dos son ingeniería, no premisa.** Y la primera no se puede hacer sin hardware: no hay un
segundo modelo candidato en disco (ADR 0105).
