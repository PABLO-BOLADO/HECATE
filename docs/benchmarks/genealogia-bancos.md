# Genealogía de los bancos: seis ficheros, dos familias, cero replicaciones independientes

- **Fecha:** 2026-11-06
- **Regla:** R74 · [ADR 0101](../../adr/0101-objective-v4.md)
- **Reproducir:** `python scripts/analyze-bank-genealogy.py`

## 1 · La tabla, con lo que se sabía al construir cada banco

| banco | fuente | fecha | conocimiento previo | tareas | origen | números de origen | `sha256` |
| --- | --- | --- | --- | ---: | ---: | --- | --- |
| `composite-bank-v76.json` | `judge-tasks.json`, `--por-par 4`, sin sufijo | 2026-11-06 (ronda 76) | **ninguno**: primera medición del efecto | **40** | 26 | 1-4 | no sellado |
| `composite-bank-v77.json` | ídem, `--por-par 6` | 2026-11-06 (ronda 77) | **se sabía que 6 de 40 ganaban** | **61** | 39 | 1-6 | no sellado |
| `composite-bank-v77-val.json` | ídem, `--por-par 5 --desde 6 --invertir-pares` | 2026-11-06 (ronda 77) | **se sabía que 7 de 61 ganaban** | **49** | 35 | **7-11** | no sellado |
| `composite-bank-v78.json` | ídem, `--por-par 6`, P2 | 2026-11-06 (ronda 78) | **se sabía todo lo anterior** | **76** | 42 | 1-6 | no sellado |
| `composite-bank-v78-val.json` | ídem, `--por-par 5 --desde 6 --invertir-pares`, P2 | 2026-11-06 (ronda 78) | **se sabía todo lo anterior** | **68** | 35 | 7-11 | no sellado |
| `composite-bank-v78-p1.json` | ídem, `--por-par 6`, P1 | 2026-11-06 (ronda 78) | ídem | **61** | 39 | 1-6 | no sellado |
| `composite-bank-v78-hom.json` | ídem, `--por-par 6 --formato-homogeneo` | 2026-11-06 (ronda 78) | ídem | **25** | 26 | 1-6 | no sellado |

**Ninguno de los siete está sellado.** Ninguno se construyó sin conocer los resultados anteriores. Y
**ninguno** se construyó desde una fuente distinta de `judge-tasks.json`.

## 2 · Lo que el solapamiento de pares revela

Dos tareas compuestas son «la misma» si componen el mismo par de tareas de origen. Contando pares
compartidos:

| banco A | banco B | tareas de origen comunes | **pares comunes** |
| --- | --- | ---: | ---: |
| `v76` (40) | `v77` (61) | 26 | **40 de 40** |
| `v76` (40) | `v78` (76) | 26 | **40 de 40** |
| `v77` (61) | `v78` (76) | 39 | **61 de 61** |
| `v77` (61) | `v78-p1` (61) | 39 | **61 de 61** |
| `v77-val` (49) | `v78-val` (68) | 35 | **48 de 49** |

### 2.1 · El banco de 61 **contiene entero** al de 40

**Los 40 pares del banco de la ronda 76 están los 40 dentro del banco de la ronda 77.** El de 61 añade
21 pares nuevos.

**Por tanto «6 de 40 → 7 de 61» no es una replicación: es el mismo banco con 21 tareas más.** Lo que
subió fue el numerador en 1 y el denominador en 21, y el `p` mejoró de 0,0156 a 0,0078 **porque el
denominador crece más deprisa que el numerador**.

### 2.2 · El banco de 76 contiene entero al de 61

**Los 61 pares del banco de P1 están en el banco de P2.** P2 añade 15 pares y con ellos 4 victorias
(7 → 11).

Eso confirma, a nivel de par y no de recuento, el hallazgo de la ronda 78: **el progreso era el banco
creciendo.** Aquí está el mecanismo exacto: **superconjunto estricto.**

### 2.3 · El «banco de validación» de la ronda 78 es el de la ronda 77 con 1 par cambiado

`v77-val` tiene 49 pares y `v78-val` tiene 68; **comparten 48**. Cambia **uno** de los 49 pares, más
los 19 que añade la regla más blanda de P2.

**Así que las «dos mediciones independientes en validación» de la ronda 78 son la misma medición dos
veces.** Es exactamente la conclusión a la que llegó el baseline por otra vía.

## 3 · El veredicto de la genealogía

> **Hay seis ficheros de banco y solo dos familias de tareas: los números 1-6 de cada categoría y los
> números 7-11. Dentro de cada familia todos los bancos son superconjuntos unos de otros.**
>
> **No existe en el repositorio una sola replicación independiente del efecto.**

Y eso explica **todo** lo observado sin necesidad de ninguna otra teoría:

| observación | explicación por genealogía |
| --- | --- |
| 6/40 → 7/61 «mejora» | superconjunto: +21 tareas, +1 victoria |
| 7/61 → 11/76 «mejora» | superconjunto: +15 tareas, +4 victorias |
| 1/49 y 0/68 «no reproducen» | familia **distinta** (números 7-11) |
| el control barajado empata en validación | en una familia sin victorias, el azar también da ~0 |

**La conclusión del baseline se refuerza:** el efecto vive en las tareas de origen número 3 (números
1-6 incluye el 3; números 7-11 no lo incluye). **La validación no podía reproducirlo por
construcción.**

## 4 · Qué exige esto para la ronda 79

1. **Dos bancos de dos fuentes neutrales distintas**, no dos cortes de `judge-tasks.json`.
2. **Cero pares compartidos** con los siete bancos anteriores — comprobado por `tarea_de_origen` y
   **también por par**.
3. **Sellados con `sha256` antes de medir.**
4. Y una consecuencia incómoda que hay que aceptar de antemano: **si los dos bancos nuevos tampoco
   reproducen el efecto, no se podrá culpar a la potencia** (R73 lo descarta) **ni a la falta de
   independencia** (esta vez sí la hay). El veredicto será `artefacto`, sin atenuantes.

## 5 · Lo que esta genealogía **no** dice

- **No dice que los resultados anteriores fueran fraude.** Nadie declaró que los bancos fueran
  independientes cuando no lo eran; el informe de la ronda 77 dice literalmente «lo que NO cambia es
  el pool de respuestas, y eso se declara en el informe: no es un banco con modelos nuevos, es un
  banco con tareas nuevas». **La declaración existía; lo que faltaba era la comprobación.**
- **No dice que el efecto sea falso.** Dice que **nunca se ha puesto a prueba de verdad**.

## Verificación

`python scripts/check-rules.py --solo-genealogia`, paso 61 de `verify.sh`.
