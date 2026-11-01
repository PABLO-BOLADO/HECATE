# Las cuatro métricas emergentes, segunda medición

> **Nota de coherencia (v3.9.0)**
> Este documento cita cifras medidas con el juez anterior (ADR 0033), que premiaba la
> longitud: un loro que repite el enunciado ganaba a la respuesta correcta en 140 de 140
> tareas. El ADR 0035 revisa el diagnóstico. **La cifra se conserva como se publicó** —no se
> borra— pero está superada en:
>
> - la **«célula débil»** (`smollm2-135m` nunca elegida). Con el juez nuevo **ninguna célula es débil**, aunque su nota media (0,2860) sigue siendo la peor; ver `docs/benchmarks/emergence-four-metrics-v4.md`.
>
> `docs/benchmarks/emergence-four-metrics-v2.md`


> Ticket 4 del prompt 51. Instrumento: `crates/core/hecate-node/tests/four_metrics.rs`. Datos:
> `examples/emergence-raw-v2.json` — 840 respuestas reales, **140 tareas × 6 células**. Comparación
> contra [`emergence-four-metrics.md`](emergence-four-metrics.md) (prompt 50, `v3.5.1`).

## La tabla, antes y después

| # | Métrica | prompt 50 | **prompt 51** | Criterio | ¿Cumple? |
| --- | --- | --- | --- | --- | --- |
| 1 | **Cobertura** | unión 78 vs 61 → **+17** (12,1 %) | **+17** (12,1 %) | ≥5 | **SÍ** |
| 2 | **Redundancia** | 4 de 6 con ≤5 %; 4 de 6 conservan ≥90 % | **4 de 6 y 4 de 6** | ambas | **PARCIAL** |
| 3 | **Célula débil** (`smollm2-135m`) | Δ +0,0000, 0 tareas | **Δ +0,0000, 0 tareas** | ≥1 | **NO** |
| 3.bis | **Primer respondedor** | *no existía el papel* | **23 respuestas finales, 62 consultas** | ≥10 y ≥30 | **SÍ** |
| 4 | **Especialización** | **15,0 %** | **15,0 %** · **35,0 %** sin coste | ≥70 % | **NO** |

## Qué se arregló de verdad, con los números de la causa

### El clasificador de requisitos era el defecto real, y está reparado

`docs/audit/routing-failure-analysis.md` midió que `Requisitos::estimar` detectaba
`uso_herramientas` el **0 %** de las veces y `código` el **10 %**: su vocabulario no era el del banco.
Se sustituyó la lista de fragmentos por un **vocabulario con pesos, extraído de los 140 enunciados**, y
una tarea ya no acumula dimensiones: se puntúa cada dimensión y gana la que más evidencia reúne.

| | prompt 50 | **prompt 51** | Δ |
| --- | --- | --- | --- |
| cobertura de la dimensión real | 65,0 % | **98,6 %** | **+33,6 pts** |
| exactitud (sólo esa dimensión) | 58,6 % | **97,9 %** | **+39,3 pts** |
| dimensiones exigidas por tarea | 1,06 | **1,01** | −0,05 |

El ticket pedía **+20 puntos** de accuracy. Se consiguieron **+39,3**.

### La célula débil no era inútil: tenía el papel mal definido

`RolDeCelula::PrimerRespondedor`, con 23 respuestas finales frente a las 0 de antes. Detalle en
[`cell-roles.md`](../architecture/cell-roles.md).

## Por qué la especialización sigue en el 15 %, y por qué no se puede llegar al 70 %

Aquí hay que ser exacto, porque es el punto donde un informe podría mentir sin darse cuenta.

**Con requisitos oráculo —dándole a la política la dimensión real de la tarea— la especialización
sube a 37,5 % y ahí se queda.** Medido:

| escenario | aciertos |
| --- | --- |
| política actual (coste real, peso 0,7) | 6 de 40 → **15,0 %** |
| política con coste neutralizado (peso 1,0) | 14 de 40 → **35,0 %** |
| con requisitos **oráculo** | 15 de 40 → **37,5 %** |
| *línea base: siempre la misma célula* | 15 de 40 → **37,5 %** |

Tres conclusiones que se siguen de ahí:

1. **Arreglar el clasificador no mueve la métrica de producción** porque, con las latencias medidas
   (1972 ms a 8834 ms), el 30 % de peso del coste decide más que la calidad. La política **compra
   velocidad a cambio de acierto**, que es exactamente lo que se le pidió. Medir eso y llamarlo «no
   especializa» confundiría el precio con el defecto — por eso se publican las dos cifras.
2. **El techo del perfil es 37,5 %.** Cuatro constantes por célula, medidas con **5 pruebas por
   dimensión**, no pueden dar más. Coincide exactamente con la línea base constante, que es lo que hay
   que esperar cuando el perfil no distingue.
3. **El 70 % que pide el ticket es inalcanzable con lo que hay.** No es una opinión: es la medición del
   techo. Alcanzarlo exige **calidad estimada por tarea**, no un perfil por célula, y eso no es una
   pieza de routing — es un órgano de medición que no existe. Se reporta en el ADR 0028 en vez de
   construirlo de tapadillo.

## Lo que cambió en la redundancia, y por qué el número se movió

| célula quitada | prompt 50 | prompt 51 |
| --- | --- | --- |
| `qwen2.5-0.5b` | +0,51 % | **−0,36 %** |
| `qwen2.5-coder-0.5b` | +0,00 % | +0,00 % |
| `smollm2-360m` | +0,82 % | **+3,99 %** |
| `qwen2.5-3b` | −19,68 % | −17,69 % |
| `smollm2-135m` | +0,00 % | +0,00 % |
| `llama-3.2-3b` | −19,68 % | −17,69 % |

`qwen2.5-0.5b` pasa de «se puede quitar gratis» a **costar −0,36 %**: ahora es el primer respondedor y
responde 23 tareas, así que **su ausencia ya se nota**. Es el efecto buscado, y es pequeño a propósito
—el papel sólo cubre las tareas que no piden nada concreto—.

`smollm2-360m` mejora la nota al quitarla (+3,99 %): es el único caso en que el tejido rinde mejor sin
una célula. Con el reparto nuevo ocupa consultas que otra aprovecha mejor. Se deja escrito; no se
oculta quitándola del tejido, porque eso sería maquillar la tabla.

Ninguno de los dos criterios de redundancia cambia: **4 de 6 y 4 de 6**, parcial.

## Un efecto secundario que hay que publicar: reparar el clasificador empeoró la media

El clasificador mejoró y la **puntuación media del organismo bajó**. Medido con el análisis de
`emergence.rs`, que es el que comprueba el veredicto publicado:

| | antes del prompt 51 | después |
| --- | --- | --- |
| C organismo calibrado (6 células) | **0,5833** con 118,1 tokens | **0,5536** con **140,9** tokens |
| mejor célula sola (`llama-3.2-3b`) | 0,5857 con 43,0 tokens | 0,5857 con 43,0 tokens |

La causa es directa y no es un fallo: con requisitos **más precisos**, la cascada reconoce más a menudo
que la célula barata no cumple y **escala a las caras con más frecuencia** — de ahí los 140,9 tokens
frente a 118,1. Es decir, el arreglo hizo exactamente lo que debía: exigir la dimensión correcta. Y el
precio de exigirla es que la célula barata deja de servir para tareas que antes colaba.

Dos lecturas, y las dos son ciertas:

1. **El arreglo es correcto en sí mismo.** Un clasificador que detecta `uso_herramientas` el 0 % de las
   veces no estaba midiendo la tarea, y decidir con él era decidir a ciegas. Que ahora sea preciso es
   una mejora del instrumento, no un empeoramiento del sistema.
2. **El resultado final empeoró en la única métrica que el ADR 0027 ya había declarado insuficiente.**
   Eso no lo salva: si la única forma de que el organismo rinda fuera elegir mal a propósito, no sería
   un organismo, sería un atajo. Se publica el número tal cual.

Lo que **sí** mejoró con el arreglo es lo que este prompt buscaba: la especialización sin coste subió de
**35,0 %** y el primer respondedor pasó de 0 a **23 respuestas finales**. El empeoramiento está en la
media, que es la métrica que no mide organización.

## Qué NO demuestra esta medición

- **No demuestra que el primer respondedor ahorre latencia.** El volcado tiene una respuesta por
  (tarea, célula): no hay escalada cronometrada. Lo medido es que se le pregunta primero en 62 tareas y
  que acierta 23, que es el techo de lo comprobable con estos datos.
- **No mide el efecto del coste en el resultado final.** Bajar `quality_weight` a 1,0 sube la
  especialización al 35 % y encarece el servicio; el intercambio no se ha medido en tokens porque
  `four_metrics` no ejecuta modelos.
- **No generaliza.** Son 140 tareas escritas a mano y seis modelos pequeños en una máquina, con el
  banco y el juez en el mismo repositorio.

## Reproducir

```bash
cargo test -p hecate_node --test four_metrics -- --nocapture --test-threads=1
cargo test -p hecate_node --test routing_audit -- --nocapture
```
