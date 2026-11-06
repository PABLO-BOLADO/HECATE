# Control negativo en bancos ciegos: el barajado reproduce la señal en los dos

- **Fecha:** 2026-11-06
- **Ticket:** T27
- **Reglas:** R57, R68, R75 · [ADR 0104](../adr/0104-fragile-or-artifact.md)

## 1 · Qué prueba el control negativo

El control baraja la etiqueta `requires` de cada tarea — qué categoría pide cada paso— y repite toda
la medición. Si el instrumento mide **composición real**, el barajado tiene que destruir la señal: el
tejido ya no recibe las respuestas de las células adecuadas, y el recuento cae a lo que el azar dé.

Si el barajado **reproduce** el recuento real, el instrumento no está midiendo composición: mide algo
que el barajado también produce.

## 2 · La medición, en los dos bancos ciegos

| banco | formulación | real | media del barajado | **máximo del barajado** | ¿alcanza? |
| --- | --- | ---: | ---: | ---: | --- |
| ciego 1 | P1 | 3 | 1,5 | **3** | **sí, empata** |
| ciego 1 | P2 | 0 | 0,0 | 0 | — |
| ciego 1 | P3 | 3 | 1,0 | **3** | **sí, empata** |
| ciego 1 | P4 | 0 | 0,0 | 0 | — |
| ciego 2 | P1 | 1 | 0,15 | **1** | **sí, empata** |
| ciego 2 | P2 | 1 | 0,1 | **1** | **sí, empata** |
| ciego 2 | P3 | 1 | 0,15 | **1** | **sí, empata** |
| ciego 2 | P4 | 0 | 0,1 | **1** | **el barajado gana** |

**Veinte barajados. En seis de las ocho mediciones el máximo del barajado alcanza el valor real, y en
una lo supera.**

## 3 · Cómo se leía esto en las rondas anteriores

En la ronda 77 el control negativo alcanzó **3** frente a los **7** reales, y se publicó así: «el
control negativo no alcanza el valor real». Era cierto. Pero **el criterio de R68 es más fuerte que
«no alcanza»**: exige que el barajado **no** alcance el valor real. Un barajado que llega a 3 de 7 no
está destruyendo la señal; está llegando al 43 % de ella.

**La ronda 79 añade la comparación que faltaba:** en los bancos ciegos el barajado no baja al 43 %,
**llega al 100 %**.

## 4 · La lectura

Un instrumento cuyo barajado empata con la señal **no distingue señal de ruido**. Eso no significa que
el tejido no componga: significa que **`EmbeddingJudge` a umbral 0,60 no puede decirlo**, porque la
misma maquinaria que puntúa una composición real puntúa igual una composición con las categorías
cruzadas.

Es la hipótesis **H5** de [`hipotesis-no-efecto-v79.md`](hipotesis-no-efecto-v79.md), y el control
negativo de los dos bancos ciegos la deja como la explicación más probable del no-efecto:

| hipótesis | estado final |
| --- | --- |
| H1 sesgo de construcción | **confirmada** (contención 100 % entre bancos) |
| H2 baja potencia | **falsada como causa** (el banco de 61 tenía potencia 0,844) |
| H3 pool sin material compositivo | **evidencia a favor** (P2 −0,0529 contra P1) |
| H4 composición real no medida | **falsada** (`p > 0,05` en las ocho mediciones ciegas) |
| **H5 el juez no distingue composición** | **confirmada** (el barajado empata en 6 de 8) |

## 5 · La consecuencia para la reconstrucción

El orden de ADR 0104 no es arbitrario: **primero el juez**. Si el barajado empata, cualquier banco
nuevo medido con el mismo juez dará el mismo resultado, sea cual sea la fuente. Construir un tercer
banco ciego antes de arreglar el juez sería repetir esta ronda con otro fichero y otro sello.
