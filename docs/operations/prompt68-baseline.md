# Prompt 68 · T1 — Baseline, y el ticket del gap que no cierra el gap

> El prompt 68 pide confirmar el estado y ataca el fallo de **0,0143 tokens** por su causa: cambiar
> `coste_de_la_cascada` a contabilidad incremental. **La causa es otra, y el cambio propuesto produciría
> un verde falso.** Se demuestra aquí, con aritmética, antes de escribir una línea de código.

## 1 · El estado, confirmado (con dos cifras que no coinciden)

| cifra del enunciado | medido | ¿coincide? |
| --- | --- | --- |
| `HEAD == origin/main`, `git describe --tags` = `v3.9.0` | **`942973d`, `v3.9.0`** | sí |
| árbol limpio | **0 ficheros** | sí |
| `verify.sh` 23/23 | **23 pasos**, verde (§5) | sí |
| 36,56 % | **36.56** | sí |
| 1312 tests Rust | **1315** | **no** (+3) |
| 776 tests Python | **776** | sí |
| 254 documentos | **264** | **no** (+10) |
| 41 ADR | **41** | sí |

Las dos desviaciones son del propio prompt 67 al escribir su enunciado antes de terminar: los dos
tests del ADR 0043 y los diez documentos de la `v4` se añadieron después.

## 2 · Los cuatro números

Medidos con `metrica_27_tesis`, `metrica_28_hibridos` y `metrica_29_frontera_de_la_cascada`, sobre
840 respuestas reales y el juez `EmbeddingJudge`:

| nombre | score | tokens | p50 (ms) |
| --- | ---: | ---: | ---: |
| `constante` (`qwen2.5-3b`) | 0,5645 | **11,7571** | **2859,1** |
| `utility_matching` | 0,5282 | 15,5 | 2602,8 |
| oráculo | 0,6154 | 25,1 | 4498,9 |
| **cascada, fracción 0,50** | **0,6009** | 21,2 | 3129,5 |
| cascada, fracción 0,52 (mínimo con 0,6009) | 0,6012 | 21,5 | 3129,5 |

**El gap de la Regla 17(b):** fracción 0,02 da **0,5652** con **11,7714** tokens, frente a 0,5645 con
**11,7571**. Diferencia: **+0,0143 tokens**.

## 3 · La premisa del prompt 68 que no se sostiene

> «si se resta el coste que la constante ya habría pagado, la cascada de 14,779 tokens **baja a ~11,7**
> (dentro del umbral de 11,757)»

Dos errores, y el segundo es el grave.

### 3.1 La resta está mal

```text
14,779 − 11,757 = 3,02
```

No 11,7. El «coste que la constante ya habría pagado» **no se resta de 14,779 para dar 11,7**: se
resta para dar **3,02**, que es el **sobrecoste** de la cascada. La cifra 11,7 es la que ya estaba
antes de restar nada.

### 3.2 El criterio de aceptación compara unidades distintas

> «**Criterio de aceptación:** `tokens_incremental ≤ 11,757` **Y** `score ≥ 0,5645`»

`tokens_incremental` es un **incremental** (Δ sobre la constante). `11,757` es un **total**. Compararlos
es como decir «mi maleta pesa 2 kg más que la tuya, y 2 ≤ 23, luego cabe en el avión».

La cuenta, con las filas reales de `metrica_29`:

| fracción | tokens cascada | incremental (Δ) | criterio de T21 (`Δ ≤ 11,757`) | criterio con la misma unidad (`Δ ≤ 0`) |
| ---: | ---: | ---: | :-: | :-: |
| 0,02 | 11,7714 | **+0,0143** | **CUMPLE** | no |
| 0,04 | 11,9000 | +0,1429 | **CUMPLE** | no |
| 0,12 | 14,7786 | +3,0215 | **CUMPLE** | no |
| 0,42 | 20,2000 | +8,4429 | **CUMPLE** | no |
| 0,52 | 21,5000 | +9,7429 | **CUMPLE** | no |

**El criterio de T21 lo cumple hasta la fila más cara.** Cualquier incremental pequeño gana a cualquier
total grande, así que el criterio no discrimina: se cumple siempre, incluida la cascada al 52 % que
cuesta 21,5 tokens. Un criterio que se cumple en todas las filas no es un criterio.

Y el criterio **con la misma unidad** (`Δ ≤ 0`) falla en las cinco. El gap no se cierra cambiando la
contabilidad: **se reformula, y sigue fallando.**

## 4 · Por qué el gap es real y no de contabilidad

`coste_de_la_cascada` suma todos los intentos **porque eso es lo que se paga**. La cascada genera la
respuesta barata (11,7571, idéntica a la constante) **y además** genera la verificación. Las dos
llamadas consumen cómputo, y el sobrecoste es exactamente lo que la segunda consumió.

Restar la primera del total no es «contabilidad justa»: es **dejar de contar una llamada que se hizo**.
El prompt 63 encontró el mismo defecto al restar dos jueces distintos, y el prompt 66 al medir una
cascada con la vara de las políticas de una respuesta. La regla que sale de los tres casos es la misma:

> **Dos números se pueden restar si comparten unidad. Un total y su incremento no la comparten.**

## 5 · Lo que sí se puede hacer con el gap, y se hace

El incremental **no cierra el gap**, pero **es la cifra correcta para otra pregunta**, y esa no se había
publicado nunca: *¿cuánto cuesta cada punto de score?* Un operador no decide con «21,5 tokens contra
11,75»; decide con «+0,0367 de score por +9,74 tokens». Eso es una curva de precio, y es información
nueva.

Se implementa como **`metrica_30_precio_del_score`** (ticket 21, reformulado): la frontera de Pareto
`Δscore` frente a `Δtokens`, con la condición correcta (`Δtokens ≤ 0`) y el precio marginal de cada
tramo. Ver [`cost-incremental-v40.md`](../benchmarks/cost-incremental-v40.md).

## 6 · Las otras dos vías, en una línea

| vía | estado real hoy | qué bloquea |
| --- | --- | --- |
| **B** | **nunca intentada** | nada de dinero: faltan dos procesos locales |
| **C** | bloqueada en `ring` | falta `aarch64-linux-gnu-gcc`; WSL existe sin distro |

La vía B es la que el prompt 67 dejó escrita como pendiente («no necesitaba dinero, necesitaba un
ticket») y se ataca en este prompt: `docs/operations/two-local-nodes.md`.

## 7 · Lo que este baseline NO dice

- **No dice que el gap sea irrelevante.** Dice que **no se cierra con contabilidad**. Cerrarlo exige una
  señal que acierte más fallos con la misma fracción verificada, y eso es la condición de reapertura
  del ADR 0042, no un cambio de fórmula.
- **No dice que la vía A esté muerta.** Dice que su objetivo (`0,6009` con `≤ 14,8` tokens) no se alcanza
  hoy, y que el mínimo real es 21,5.
- **No re-mide lo falsado.** El ADR 0043 cierra el routing y el test `no_hay_una_tercera_politica_de_reparto`
  lo impide; este documento lo cita y no lo toca (Regla 14).
