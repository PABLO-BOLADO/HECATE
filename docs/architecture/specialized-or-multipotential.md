# La regla publicada: cuándo especializar y cuándo multipotencial

> Ronda 75, ticket **T40**. Cierra la pregunta de la fase 5 con el umbral dentro.
> Sostenida por [`pareto-frontier-v75.md`](../benchmarks/pareto-frontier-v75.md) §4 y
> [`specialized-vs-multipotential-v75.md`](../benchmarks/specialized-vs-multipotential-v75.md).

## La regla, en una línea

> **Especializa una categoría solo si el hueco supera la resolución del instrumento *después* de
> corregir por comparaciones múltiples. Si no, reparte: la red vale más que el nicho falso.**

## Los tres umbrales, y de dónde sale cada uno

| umbral | valor | de dónde sale |
| --- | ---: | --- |
| resolución del perfil | **0,05** | 1 / 20 tareas por categoría (T01) |
| corrección por comparaciones múltiples | **p ≤ 0,05/7** para la primera | Holm sobre 7 categorías (T15) |
| ruido irreducible del juez | **MAE 0,3834** | T11: el juez se aleja 0,38 de la referencia graduada |

**El tercero es el que manda y es el que casi nadie mira.** Un delta de 0,05 es *un* paso del perfil
y a la vez **una octava parte** del error del juez. Por eso la regla no se apoya en el delta: se
apoya en que el **IC95 excluya el cero** y en que **sobreviva a la corrección**.

## Aplicada a las siete categorías de este banco

| categoría | delta | IC95 excluye el cero | sobrevive a Holm | **decisión** |
| --- | ---: | --- | --- | --- |
| matemáticas | +0,3587 | sí | **sí** | **nicho** |
| razonamiento | +0,2607 | sí | **sí** | **nicho** |
| uso de herramientas | +0,0698 | sí | **no** (p 0,0332 > 0,0100) | **reparto** |
| conocimiento | +0,0447 | no | no | **reparto** |
| creatividad | +0,0243 | no | no | **reparto** |
| depuración | +0,0067 | no | no | **reparto** |
| código | +0,0019 | no | no | **reparto** |

**Dos de siete** son nicho. Las otras cinco se reparten, y repartir es lo que da **red**: el A/B/C
del T06 midió que la configuración multipotencial gana en redundancia (0,3857 frente a 0,2643) y en
fiabilidad (0,2929 frente a 0,2643).

## Por qué esto no es «especializar poco»

Hay una lectura fácil y falsa: «entonces especializa menos». La correcta es la contraria en dos
categorías y **la opuesta** en las otras cinco.

- En **matemáticas y razonamiento** el nicho no es una preferencia: es un hueco de **0,36 y 0,26**
  con un t y 5,91 y 3,57. Ahí especializar es obligatorio, y el T06 midió que A gana en score por
  0,0732 sobre B.
- En **código** el «especialista» (`qwen2.5-coder-0.5b`) queda **tercero** y el hueco es de
  **0,0019**. Especializar ahí no es una decisión conservadora: es elegir con menos de una
  vigésima parte de tarea.

La regla no dice «especializa poco»: dice **dónde**, y prohíbe hacerlo donde el dato no lo sostiene.

## Lo que invalidaría esta regla

Se revisa si ocurre cualquiera de estas tres, y se publica la revisión:

1. **Cambia la vara.** El T12 midió que el coseno y Jaccard **no ordenan igual**: con Jaccard el
   primer puesto es `llama-3.2-3b`. Si la vara cambia, el conjunto de nichos se vuelve a calcular
   antes de aplicar la regla.
2. **Se amplía el banco.** El T13 midió que hacen falta **152 tareas** para detectar el margen de
   0,0509 con potencia 0,80 y hay 140. Con 160 tareas los intervalos se estrechan y alguna categoría
   con delta 0,0447 podría pasar a nicho.
3. **Entra un modelo nuevo al pool.** El criterio está escrito: **+0,02 de oráculo y ≤ +15 % de
   tokens**. Un modelo que gane una categoría por 0,30 crea un nicho que hoy no existe.
