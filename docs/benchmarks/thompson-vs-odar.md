# Thompson Sampling contra ODAR: lo que cuesta averiguar si había algo que aprender

> Ticket 9 del prompt 69 (y ticket 3 del prompt 65, que lo llamaba «el ticket clave»). La variante
> `thompson` existía desde el prompt 66 detrás de `--routing-policy thompson` y **no se había
> medido**. Una capacidad enviada y no medida es exactamente lo que la Regla 8 prohíbe, así que este
> documento cierra el hueco con una cifra, no con una opinión.

- **Fecha:** 2026-11-02
- **Instrumento:** `metrica_27_tesis`, `crates/core/hecate-node/tests/four_metrics.rs`
- **Datos:** 140 tareas, 6 células, 840 respuestas ya volcadas, juez `EmbeddingJudge`
- **Semilla:** `SEMILLA_THOMPSON = 2026` (`xorshift` determinista: la cifra es reproducible)

## 1 · La medición

| política | score | tokens | p50 ms | Δ constante | desvíos |
| --- | ---: | ---: | ---: | ---: | ---: |
| constante (`qwen2.5-3b`) | **0,5645** | **11,8** | 2859,1 | +0,0000 | 0 |
| `ODAR` (`mu − λσ`, ciego a la tarea) | 0,5645 | 11,8 | 2859,1 | +0,0000 | **0** |
| **`ODAR-TS` (Thompson, explora)** | **0,4789** | **16,4** | 3292,9 | **−0,0857** | **54** |
| `utility_matching` (el organismo) | 0,5282 | 15,5 | 2602,8 | −0,0363 | 60 |
| oráculo | 0,6154 | 16,5 | 2140,8 | +0,0509 | 75 |

`ODAR-TS` son **dos** políticas y el nombre las confunde:

- `ODAR` es la cota pesimista `mu − λσ`. Es determinista y no explora nunca.
- `TS` es el muestreo de Box–Muller sobre el mismo posterior. Explora por construcción.

## 2 · Lo que dice la cifra

**Thompson Sampling pierde 8,57 puntos de score y paga 39,2 % más tokens que la constante.**

No es un fallo de implementación, y esa es la parte que importa. En 54 de las 140 tareas elige una
célula distinta de la mejor, y en esas 54 tareas cobra lo que cuesta la exploración: la respuesta de
una célula peor y sus tokens. Con la mejor célula siendo **la misma en las 140 tareas**
(`metrica_27_tesis`, 0 desvíos de `ODAR`), **no hay nada que aprender**, y una política que aprende
paga el aprendizaje entero sin llevarse nada.

La conclusión no es «TS es mala». Es que **la exploración no tiene premio cuando el tejido no tiene
diversidad por tarea**, y ese es el hallazgo del ADR 0042 por otra puerta: el margen de +0,0509 existe
(oráculo), pero no está en la señal previa a la respuesta.

## 3 · Por qué esto cierra el ticket y no lo deja «en observación»

El ticket pedía medir el delta de score entre `TS` y `ODAR`. Está medido, y el delta es **negativo**.
Eso lo convierte en un falsado con cifra, no en un pendiente. La condición de reapertura es la del
ADR 0042: que aparezca una señal por tarea con AUC > 0,80. Entonces `TS` sí tendría algo que aprender
y este documento habría que rehacerlo — que es la respuesta correcta, porque el número depende de la
señal, no de la regla.

## 4 · Lo que el test exige (para que no sea un verde que no compara nada)

`metrica_27_tesis` no afirma que la tesis se cumpla: afirma cosas que fallarían de verdad si el
instrumento se rompiera.

- El oráculo no puede puntuar por debajo de la constante.
- `utility_matching` tiene que desviarse en alguna tarea (si no, la comparación sería vacía).
- `ODAR` **no** puede desviarse: si un día lo hace, es que alguien le dio señal por tarea.
- `TS` **tiene** que desviarse: si deja de hacerlo, el muestreo está roto (semilla constante, `sigma`
  cero, `update` sin efecto) y la fila de la tabla estaría midiendo `ODAR` con otro nombre sin que
  nadie lo notara.
- Ninguna política puede superar al oráculo.

La aserción de `TS` es la que este ticket añade, y es también la que impide publicar en el futuro una
fila de Thompson que en realidad no muestrea.
