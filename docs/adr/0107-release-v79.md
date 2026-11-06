# ADR 0107 — Decisión de release de la ronda 79: `v4.2.1`

- **Fecha:** 2026-11-06
- **Estado:** aceptado
- **Reglas:** R28, R38, R51, R58, R59, R75 · relacionado con
  [ADR 0104](0104-fragile-or-artifact.md), [ADR 0106](0106-formulacion-cierre.md)

## 1 · La decisión

**Se publica `v4.2.1`, no `v4.3.0`.** El criterio del enunciado es explícito y no admite zona
intermedia:

| condición | ¿se cumple? |
| --- | --- |
| efecto real en los dos bancos ciegos **y** capacidad ≥ +2,00 contra `v4.1.0` → `v4.3.0` | **no**: el efecto es `artefacto` |
| efecto frágil **o** artefacto → `v4.2.1` | **sí** |
| falla R51 **o** la capacidad → `v4.2.1` | R51 y R38 **cumplen** |

**Una condición de las dos posibles para `v4.3.0` no se cumple, y la de `v4.2.1` sí.** Es `v4.2.1`.

## 2 · Las cinco cifras que sostienen la decisión

| # | cifra | valor |
| --- | --- | --- |
| 1 | **veredicto** | **artefacto** (`p = 0,125` y `p = 0,500` en dos bancos ciegos) |
| 2 | control negativo | alcanza el valor real en **los dos** bancos ciegos |
| 3 | capacidad | **74,41 %** (−0,11 por los bancos ciegos) |
| 4 | R38 contra `v4.1.0` | **+2,76** ≥ +2,00 → cumple |
| 5 | instrumento de latencia | Δ mínima **7,63 ms** (era 30,4 ms) |

## 3 · Por qué no se sube la versión menor aunque la capacidad suba

Porque la versión menor significa **capacidad nueva**, y esta ronda **no entrega una capacidad: retira
una afirmación**. Un `v4.3.0` con veredicto `artefacto` diría que el proyecto avanzó en la dirección
del objetivo cuando lo que ha hecho es **demostrar que una de sus afirmaciones centrales no estaba
sostenida**.

Lo que sí avanza es el **instrumento**: dos bancos ciegos sellados, un protocolo auditable, potencia
declarada antes de medir y un cronómetro que resuelve 7,63 ms. Eso va en el CHANGELOG de `v4.2.1`
como lo que es: **herramientas nuevas con resultado negativo**.

## 4 · R59 · Los dos resultados honestos, y cuál es este

R59 sólo admite dos resultados publicables:

| resultado | release | ¿es este? |
| --- | --- | --- |
| `p < 0,05` en los dos bancos ciegos + control negativo no alcanza | `v4.3.0` | **no** |
| un banco confirma y otro no, o ninguno → «frágil» con causa | `v4.2.1` | **sí** |

**Nota de precisión sobre la palabra:** R59 dice «frágil» para el segundo escenario, y R75 lo
subdivide en `frágil` (uno confirma) y `artefacto` (ninguno). **Ninguno de los dos bancos confirma**,
así que el veredicto de R75 es `artefacto` y la release de R59 es `v4.2.1`. **Las dos reglas coinciden
en la release y R75 precisa el veredicto.** No hay contradicción: hay una regla más fina dentro de la
más gruesa.

## 5 · Lo que la release incluye

| pieza | estado |
| --- | --- |
| dos bancos ciegos sellados con `sha256` | `examples/banco-ciego-{1,2}-v79.json` |
| protocolo de construcción ciega | [`construccion-ciega.md`](../architecture/construccion-ciega.md) |
| potencia declarada antes de medir | [`banco-v79-potencia.md`](../benchmarks/banco-v79-potencia.md) |
| genealogía de los siete bancos | [`genealogia-bancos.md`](../benchmarks/genealogia-bancos.md) |
| veredicto explícito | [`veredicto-v79.md`](../benchmarks/veredicto-v79.md) |
| ADR de cierre de formulaciones | [ADR 0106](0106-formulacion-cierre.md) |
| paper v3 con el resultado negativo | `paper/hecate-v4.3.0-draft.md` |
| instrumento de latencia a 7,63 ms | `scripts/measure-latency-floor.py` |
| 63 pasos de puerta | `scripts/verify.sh` |

## 6 · Lo que la release NO incluye, y se declara

| no incluido | motivo | ticket |
| --- | --- | --- |
| matriz A/B/C/D completa | **1 `Specialist`** en el pool (R76) | `propuesta_con_ADR` |
| `ttft` del sistema con el instrumento nuevo | la fase midió el instrumento, no el sistema | ronda 80 |
| un juez que separe señal de barajado | es la reconstrucción que ADR 0104 exige | ronda 80 |
| segundo `Specialist` | no hay candidato en disco | `propuesta_con_ADR` |

## 7 · Condiciones de reapertura de la línea cerrada

La línea de composición de respuestas se reabre cuando exista **un juez cuyo control negativo no
alcance el valor real**. Ese es el desbloqueo único y está medido: hoy el barajado empata en los dos
bancos ciegos.

## 8 · Consecuencias

- **Positivas:** el proyecto deja de publicar `p = 0,0078` como descubrimiento. El paper dice
  `artefacto` en el abstract. La puerta tiene cinco pasos que impiden repetir el error.
- **Negativas:** la estimación hasta hardware pasa del escenario A al B: **5–7 meses** en vez de
  3,5–5, porque hay que rediseñar antes de medir.
- **Neutras:** la capacidad baja 0,11 y R38 sigue cumpliendo. No hay release de emergencia.
