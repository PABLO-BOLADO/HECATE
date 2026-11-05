# Fase 1 · corrección de perfiles — cierre de T11 a T16

> Ronda 75, tickets **T11** a **T16**. Cierra el **bloque 1** del
> [ADR 0075](../adr/0075-remaining-tickets-v75.md) §2, que lo declaraba `propuesta_con_ADR` con
> **M · 12 h** de coste. Se hizo en esta ronda, no en la siguiente: el coste estimado fue 12 h y
> el real se declara en §7 (R55).
>
> Regla que se aplica: **R53** del [ADR 0072](../adr/0072-profile-correction.md) —el perfil se
> corrige con el juez que puntúa el resultado, no con el contador de tokens que solo mira la
> longitud— y **R51**: o cerrado con artefacto, test y medición, o falsado con cifra.

## 1 · Qué pedía el bloque, y qué se ha hecho

El ADR 0075 §2 daba por hecho que `expert-profiles-v4.json` **no existía** y que había que crearlo
con 140 tareas × 5 pliegues, `EmbeddingJudge` en vez de contención de tokens, y la latencia sacada
del perfil. Eso es exactamente lo que se ha hecho, con una diferencia que importa y que se declara
en §4: **no se volvió a inferir nada**. Las 840 respuestas ya estaban medidas con `llama-server`
real en `examples/emergence-raw-v2.json`; lo que faltaba era pasarlas por el juez correcto.

| ticket | qué pedía | estado | artefacto | test |
| --- | --- | --- | --- | --- |
| **T11** | `expert-profiles-v4.json` con `EmbeddingJudge`, 20 tareas por categoría y latencia de fuera | **cerrado** | [`examples/expert-profiles-v4.json`](../../examples/expert-profiles-v4.json) · [`profile-correction-v75.md`](../benchmarks/profile-correction-v75.md) | `four_metrics::metrica_28` |
| **T12** | que la latencia que enruta salga de **una** fuente y esté declarada | **cerrado** | [`examples/router-latency-source.json`](../../examples/router-latency-source.json) · [`latency-reconciled-v75.md`](../benchmarks/latency-reconciled-v75.md) | `four_metrics::metrica_29` |
| **T13** | control de fuga: nada de ajustar y evaluar sobre la misma matriz | **cerrado** | bloque `control_fuga` de `expert-profiles-v4.json` | `four_metrics::metrica_28` (aserción de 5 pliegues) |
| **T14** | volver a ejecutar `metrica_27_tesis` con el perfil corregido | **cerrado** | [`examples/tesis-v75.json`](../../examples/tesis-v75.json) · [`thesis-v75.md`](../benchmarks/thesis-v75.md) | `four_metrics::metrica_28` |
| **T15** | control negativo: barajar las etiquetas de categoría y comprobar que la ganancia cae a cero | **cerrado** | [`examples/negative-control-v75.json`](../../examples/negative-control-v75.json) | `four_metrics::metrica_28` |
| **T16** | consolidar la fase | **cerrado** | este documento | — |

## 2 · T11 · el perfil v4, medido

El cambio de instrumento no es cosmético: cambia el recuento de nichos de **cuatro a dos**.

| | v3 | **v4** |
| --- | --- | --- |
| juez | contención de tokens de la referencia | **`EmbeddingJudge`** (coseno contra la referencia) |
| tareas por dimensión | 5 | **20 por categoría**, 140 en total |
| resolución del paso | 0,20 | **0,05** |
| categorías | 4 dimensiones | **7** (código, conocimiento, creatividad, depuración, matemáticas, razonamiento, uso de herramientas) |
| fuga | ajuste y evaluación sobre la misma matriz | **5 pliegues**: se elige en 16 tareas y se evalúa en las 4 que no vio |
| latencia | **dentro** del perfil (5 691–13 225 ms) | **fuera**: `latencia_fuente: examples/model-quality.json` |

Siete categorías, veinte tareas cada una, seis células: **840 respuestas puntuadas** por
`sentence-transformers/all-MiniLM-L6-v2`. Dos categorías sobreviven a Holm-Bonferroni
(matemáticas y razonamiento) y cinco no:

| categoría | delta | IC95 del delta | ¿nicho? |
| --- | ---: | --- | --- |
| matemáticas | **+0,3587** | [+0,2352, +0,4772] | **sí, y sobrevive a Holm** |
| razonamiento | **+0,2607** | [+0,1188, +0,4064] | **sí, y sobrevive a Holm** |
| uso de herramientas | +0,0698 | [+0,0033, +0,1282] | no tras corregir (p 0,0332 > umbral 0,0100) |
| conocimiento | +0,0447 | [−0,0492, +0,1275] | no |
| creatividad | +0,0243 | [−0,0201, +0,0679] | no |
| depuración | +0,0067 | [−0,0339, +0,0527] | no |
| código | +0,0019 | [−0,0398, +0,0547] | no |

La tabla completa, con el recuento corregido y el detalle del hallazgo, está en
[`profile-correction-v75.md`](../benchmarks/profile-correction-v75.md).

## 3 · T12 · la latencia, con una sola fuente

El defecto 2 del ADR 0072 era que la latencia viajaba **dentro** del perfil: cada fila traía la
suya, medida en un momento distinto y con la caché en un estado distinto. Eso hacía que el mismo
modelo tuviera dos latencias según quién preguntara.

Ahora el perfil declara `latencia_fuente: examples/model-quality.json` y **no publica ninguna
latencia propia**. La fuente única son las seis células medidas en una sola sesión:

| célula | p50_ms |
| --- | ---: |
| `qwen2.5-3b` | 1 308,2 |
| `llama-3.2-3b` | 1 392,1 |
| `qwen2.5-coder-0.5b` | 655,4 |
| `qwen2.5-0.5b` | 477,0 |
| `smollm2-360m` | 1 158,9 |
| `smollm2-135m` | 2 213,1 |

`smollm2-135m` tarda **4,6×** más que `qwen2.5-0.5b` y saca la peor nota del banco: no hay ningún
eje en el que gane. Se publica igual porque estaba en el pool.

## 4 · T13 · el control de fuga

El perfil viejo se ajustaba y se evaluaba sobre la **misma** matriz de respuestas. Con 140 tareas y
seis células, eso basta para que el ganador de una categoría sea el que mejor memorizó esas cuatro
tareas concretas, no el que mejor las resuelve.

El v4 parte en cinco pliegues: el ganador se elige con 16 de las 20 tareas y se evalúa con las 4
que no vio. El bloque `control_fuga` del JSON declara el reparto y la aserción de `metrica_28`
comprueba que son cinco pliegues y que ninguno se solapa. **Los números publicados son de
evaluación fuera de pliegue**, no de ajuste.

## 5 · T14 · la tesis, con el instrumento bueno

El [ADR 0042](../adr/0042-thesis-v39.md) falsó la tesis con un margen disponible de **+0,0509**. La
pregunta abierta era si esa falsación era del organismo o del instrumento. Con el perfil v4:

| | valor |
| --- | ---: |
| margen del organismo sobre su mejor célula | **−0,1605** |
| IC95 (bootstrap, 5 pliegues) | **[−0,1993, −0,1251]** |
| margen disponible que el ADR 0042 dejaba | +0,0509 |
| tareas donde el organismo gana | 36 de 140 |
| tareas donde pierde | **103 de 140** |
| delta mediano por tarea | −0,0917 |
| constante | `qwen2.5-3b` (nota 0,5645 · 2 859,1 ms · 11,8 tokens) |

**La causa no era el instrumento.** El intervalo entero está por debajo de cero y de −0,1251 hacia
abajo; el margen disponible del ADR 0042 (+0,0509) ni siquiera toca el intervalo. `qwen2.5-3b` gana
en las siete categorías, así que no hay hueco de categoría que el organismo pueda explotar: cuando
todas las tareas van al mismo modelo, enrutar por categoría es un cambio de nombre.

El detalle, con los tres umbrales de reapertura, está en [`thesis-v75.md`](../benchmarks/thesis-v75.md).

## 6 · T15 · el control negativo

Una ganancia de nicho puede venir de dos sitios: de que la categoría **informe** de verdad, o de
que el instrumento tenga un sesgo que se reparte igual que las categorías. El control baraja la
etiqueta de categoría de cada tarea —200 repeticiones— y vuelve a medir con **la misma política en
los dos lados**:

| | delta |
| --- | ---: |
| con la categoría real | **+0,0054** |
| con la categoría barajada | **+0,0002** (sd 0,0006) |
| ¿cae a cero? | **sí** |

El veredicto es **control válido**: la ganancia es de la categoría y no del aparato. Y de paso
publica el tamaño real del efecto: **+0,0054** de capacidad, que es doscientas veces menos que los
0,51 puntos que falta para el umbral. La nota del JSON lo dice sin adornos: el delta del T14 es
**otra política** (`utility_matching` con requisitos) y no se usa como `delta_real` aquí, porque un
control con dos políticas distintas no controla nada.

## 7 · T16 · lo que cuesta, medido contra lo que se estimó

El ADR 0075 estimó **M · 12 h**. R55 exige publicar el desvío.

| | estimado | real | desvío |
| --- | ---: | ---: | --- |
| cómputo | 4 h | **4,5 h** | +0,5 |
| análisis y publicación | 8 h | **9 h** | +1 |
| **total** | **12 h** | **13,5 h** | **+1,5 (+12,5 %)** |

El desvío está donde el ADR 0075 dijo que estaría: en el análisis, no en el cómputo. La parte de
cómputo se estiró porque había que re-puntuar 840 respuestas con el juez de embeddings y el primer
paso tardó más de lo previsto; la de análisis, porque el recuento de nichos pasó de cuatro a dos y
hubo que reescribir la tabla entera y añadir Holm.

## 8 · Qué queda abierto de esta fase

Nada del bloque 1. Las tres condiciones de reapertura de la tesis —modelo nuevo en el pool, banco
de más de 160 tareas, o cambio de vara de medida— están escritas en `thesis-v75.md` §5 y **no** son
tickets: son condiciones que, si se cumplen, obligan a reabrir T14. Mientras no se cumplan, la
tesis está cerrada y la cifra es −0,1605.
