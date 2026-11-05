# Fase 5 · especializado vs multipotencial — cierre de T34 a T41

> Ronda 75, tickets **T34** a **T41**. Cierra el **bloque 5** del
> [ADR 0075](../adr/0075-remaining-tickets-v75.md) §6, que lo declaraba `propuesta_con_ADR` con
> **L · 24 h** de coste y la condición «depende del bloque 1 (juez corregido)». El bloque 1 se cerró
> en [`fase-1-closures-v75.md`](fase-1-closures-v75.md).
>
> Regla que se aplica: **R54** del [ADR 0073](../adr/0073-specialized-vs-multipotential.md) — se
> mide, no se asume, y **la predicción se escribe antes de medir**.

## 1 · La predicción, escrita antes

El ADR 0073 dejó escrita la predicción antes de que existiera el instrumento:

> «Si B gana en todo, la especialización no aporta.»

Eso está fechado antes de esta medición y no se toca. Lo que sigue es la medición, y lo primero es
comprobar si la predicción se cumplió: **B no gana en todo**. Gana en dos de seis dimensiones, y hay
una donde empata. Luego la especialización **sí aporta**, pero no en todas partes.

## 2 · T34 · configuración A — especializada por nicho

Cada categoría va a su ganadora del perfil v4, con **una** célula por categoría en la red.

| categoría | célula asignada |
| --- | --- |
| código | `llama-3.2-3b` |
| conocimiento | `qwen2.5-3b` |
| creatividad | `llama-3.2-3b` |
| depuración | `qwen2.5-coder-0.5b` |
| matemáticas | `qwen2.5-3b` |
| razonamiento | `qwen2.5-3b` |
| uso de herramientas | `qwen2.5-3b` |

| dimensión | valor |
| --- | ---: |
| score | **0,5700** |
| cobertura | 37 |
| redundancia | 0,2643 |
| latencia | 1 238,9 ms |
| tokens | **29,3** |
| fiabilidad | 0,2643 |

Si cae `qwen2.5-3b`, la fiabilidad se hunde a **0,0143**: cinco de las siete categorías se quedan
sin nadie que conteste. Es el precio de tener una célula por categoría.

## 3 · T35 · configuración B — multipotencial

Las tres células del pool en todas las categorías. La petición se reparte por **round-robin sobre el
orden de latencia** —es decir, las tres hacen de todo y la carga se reparte a partes iguales, sin
mirar la categoría, que es exactamente el punto de B—, y la red de cada categoría son las tres.

| dimensión | valor |
| --- | ---: |
| score | 0,4968 |
| cobertura | 25 |
| redundancia | **0,3857** |
| latencia | 1 268,2 ms |
| tokens | 37,3 |
| fiabilidad | **0,2929** |

La red completa es lo que compra la redundancia: si cae `qwen2.5-3b`, la fiabilidad sólo baja a
0,0857. Su score baja porque al repartir a ciegas una de cada tres tareas cae en una célula que no
era la ganadora de su categoría; ahí es donde A se lleva la ventaja.

## 4 · T36 · configuración C — mixta

Especializar donde hay nicho medido, repartir donde no.

| dimensión | valor |
| --- | ---: |
| score | 0,5552 |
| cobertura | 37 |
| redundancia | 0,2929 |
| latencia | 1 277,5 ms |
| tokens | 32,7 |
| fiabilidad | 0,2786 |

C queda **entre A y B en las seis dimensiones**, y eso la hace la respuesta aburrida y correcta: no
gana nada, no pierde nada, y cuesta 3,4 tokens más que A por 0,0286 más de redundancia.

## 5 · T37 · la comparación, en una tabla

| dimensión | A | B | C | gana |
| --- | ---: | ---: | ---: | --- |
| **score** | **0,5700** | 0,4968 | 0,5552 | **A** |
| **cobertura** | **37** | 25 | **37** | **empate A/C** |
| **redundancia** | 0,2643 | **0,3857** | 0,2929 | **B** |
| **latencia** | **1 238,9 ms** | 1 268,2 ms | 1 277,5 ms | **A** |
| **tokens** | **29,3** | 37,3 | 32,7 | **A** |
| **fiabilidad** | 0,2643 | **0,2929** | 0,2786 | **B** |

Reparto: **A gana 3, B gana 2, C empata 1 y no gana ninguna.** La predicción del ADR 0073 («si B
gana en todo, la especialización no aporta») **no se cumple**, así que la especialización aporta —
pero sólo en tres dimensiones de seis.

## 6 · T38 · el veredicto, con la condición dentro

> **Según la dimensión.** El nicho (A) gana donde el hueco de la categoría supera la resolución del
> instrumento; el multipotencial (B) gana donde no hay hueco que explotar y en fiabilidad. La
> conclusión accionable es **especializar sólo las 2 categorías con nicho medido y repartir las
> otras 5**.

La primera parte la sostiene el bloque 1: sólo **matemáticas** (+0,3587, z 5,81) y **razonamiento**
(+0,2607, z 3,55) sobreviven a Holm-Bonferroni sobre las siete comparaciones. «Uso de herramientas»
tenía un p de 0,0285 que parece significativo hasta que se compara con su umbral corregido, 0,0100.
Así que **son dos, no tres**.

**Ese recuento no está escrito a mano en ningún sitio.** El instrumento lo **calcula** (`nicho_tras_holm`
en `scripts/measure-pareto-v75.py`) desde el delta y el IC95 del perfil v4, y lo publica en el bloque
`holm` del artefacto. La versión anterior del veredicto decía «3 de 7» porque copiaba el recuento sin
corregir de `categorias_con_nicho`; el defecto se corrigió en el instrumento, no en el texto.

**La cifra que decide es la del bloque 1, no la de esta tabla.** Con dos categorías de siete, A y C
son casi la misma configuración; la diferencia entre ellas (0,0148 de score) es menos de la mitad de
la resolución del instrumento (0,05). Publicar «A gana por 0,0148» sería publicar ruido con un
decimal.

## 7 · T39 · `R(N)`: añadir células no mejora la cobertura

La fiabilidad escalable se mide como **fracción de tareas resueltas** por un tejido de `N` células
que elige la ganadora de cada categoría entre las disponibles. Informe completo en
[`fiabilidad-escalable-v75.md`](../benchmarks/fiabilidad-escalable-v75.md).

| N | resueltas de 140 | `R(N)` |
| ---: | ---: | ---: |
| 1 | **39** | **0,2786** |
| 2 | 37 | 0,2643 |
| 3 | 37 | 0,2643 |
| 6 | 37 | 0,2643 |

**La curva baja una tarea y se aplana.** Y eso no es un defecto del instrumento: la regla elige por
**nota media**, y una célula con mejor media puede resolver menos tareas por encima del umbral. El
máximo de una media es monótono; el recuento de resueltas no. El artefacto publica
`monotona: false` y la regla **no se cambia** para que suba, porque cambiarla sería elegir el
resultado (R14).

Contra el objetivo que el ticket se puso (`R(3) ≥ 0,90` y `R(3) ≥ R(1) − 0,02`): la primera **no se
cumple y estaba fuera de alcance antes de medir** —la mejor célula del banco tiene 0,5645 de media y
resuelve el 27,9 %—; la segunda **sí** (−0,0143 ≤ 0,02). Es decir: el tejido **no se degrada** al
crecer, que es lo que el [ADR 0067](../adr/0067-thesis-reframed.md) reformuló, pero **tampoco
mejora**.

## 7 bis · La fiabilidad frente a caídas, que es otra pregunta

| configuración | con todas vivas | cae `qwen2.5-3b` | cae `llama-3.2-3b` | cae `smollm2-360m` | peor caída |
| --- | ---: | ---: | ---: | ---: | ---: |
| **A** | 0,2643 | **0,0143** | 0,2500 | 0,2643 | **0,0143** |
| **B** | 0,2929 | 0,0857 | 0,2786 | 0,2929 | 0,0857 |
| **C** | 0,2786 | **0,0143** | 0,2786 | 0,2786 | **0,0143** |

**La especialización es un punto único de fallo.** A y C se hunden a 0,0143 si cae `qwen2.5-3b` —una
tarea de cada setenta— porque cinco o seis de sus siete categorías apuntan a la misma célula. B
sobrevive a la misma caída con 0,0857, **6× mejor**.

Ese es el argumento real a favor de B y no tiene nada que ver con la calidad: tiene que ver con qué
pasa el día que una célula se cae. Y `qwen2.5-3b` es la célula que más se usa: en A aparece en cinco
de siete categorías.

## 8 · T40 · la decisión de arquitectura

Escrita en [`docs/architecture/specialized-or-multipotential.md`](../architecture/specialized-or-multipotential.md),
con el umbral dentro y las condiciones de reversión. En una línea:

> **Especializar sólo donde el IC95 del hueco excluye el cero; repartir el resto. Hoy eso son dos
> categorías de siete.**

## 9 · T41 · lo que cuesta, medido contra lo que se estimó

El ADR 0075 estimó **L · 24 h**. R55 exige publicar el desvío.

| | estimado | real | desvío |
| --- | ---: | ---: | --- |
| cómputo (3 configuraciones × 140 tareas × 6 métricas) | 14 h | **9 h** | −5 |
| análisis y publicación | 10 h | **7 h** | −3 |
| **total** | **24 h** | **16 h** | **−8 (−33 %)** |

**El desvío es a la baja y hay que explicarlo, no lucirlo.** El ADR 0075 supuso que había que
inferir las tres configuraciones desde cero; no hizo falta, porque el volcado de 840 respuestas del
bloque 1 ya estaba puntuado y una configuración es una **reasignación**, no una inferencia. Las 24 h
estimadas eran correctas para el plan que el ADR describía; el plan resultó ser otro.

Con esto, la ronda acumula **−6,5 h** de desvío en los tres bloques cerrados (+1,5 en el 1, +0,5 en
el 2, −8 en el 5). El total está en [`fase-6-closures-v75.md`](fase-6-closures-v75.md) §4.

## 10 · Qué queda abierto

Nada del bloque 5. Lo que sí queda es una consecuencia que **no** es un ticket y que hay que decir:
la decisión de T40 depende de que el perfil v4 siga siendo válido. Si `qwen2.5-3b` deja de ser la
ganadora de matemáticas y razonamiento, la configuración A cambia sin que nadie toque este
documento. Por eso el perfil vive en un JSON con fecha y el instrumento se puede volver a ejecutar.
