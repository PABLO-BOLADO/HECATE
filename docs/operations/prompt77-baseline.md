# Baseline del prompt 77 · la emergencia del tejido heterogéneo

- **Fecha:** 2026-11-06
- **Punto de partida:** `v4.1.1` en `9bfe838`, `HEAD == origin/main`, árbol limpio.
- **Qué se comprobó aquí:** los ocho números de partida y **una premisa del enunciado que no se
  sostiene** (§4). Se escribe antes de abrir el primer ticket, no después.

## 1 · Los ocho números de partida, cada uno con su comando

| # | cifra | valor | de dónde sale |
| --- | --- | --- | --- |
| 1 | versión | **`4.1.1`** | `git describe --tags` → `v4.1.1`; `Cargo.toml` |
| 2 | puerta | **48 de 48** | `bash scripts/verify.sh` (verde el 2026-11-06) |
| 3 | capacidad | **75,97 %** | `python scripts/compute-capacity.py` |
| 4 | inteligencia colectiva (banda 0,60) | **6 de 40** vs 0 de 40, `p = 0,0156` | `examples/collective-intelligence-v76.json` |
| 5 | inteligencia colectiva (banda 0,70) | **0 de 40** y 0 de 40 | el mismo fichero, `umbral_resuelta` |
| 6 | transportes de primera | **5 de 5** (`interfaces_de_primera` = 1,000) | `compute-capacity.py` |
| 7 | `ttft` | **208,4 ms** (umbral renegociado a 210, ADR 0083) | `examples/api-latency.json` |
| 8 | tests | **1374 Rust** (1368 ejecutados, 6 ignorados) · **815 Python** · 380 docs · 81 ADR | `bash scripts/count-tests.sh` |

**Puerta y hook:** `pre-push` **instalado** y sin `.sample` en
`C:/Users/josep/Projects/hecate-git/hooks/`. **Aviso medido:** ese hook ejecuta `verify.sh` completo
en cada push, así que un push tarda ~50 min y **parece colgado** sin estarlo.

## 2 · Backlog al abrir la ronda

`python scripts/audit-tickets.py` → **151 tickets**: 92 `cerrado` · 10 `falsado` ·
45 `eliminado_con_ADR` · **4 `abierto_con_dueno`** · 0 huérfanos.

Los cuatro abiertos son **el mismo bloqueo** y es hardware (`C3`, `C4`, `P68-16`, `P68-20`, todos
`bloqueado_decisión` con deadline «cuando A o B», ADR 0061). **Backlog: 4 de 15.** No hay nada de
software pendiente de la ronda anterior: la 76 cerró **45/45**, que es el 100 % que la R50 pide.

## 3 · Las cinco puertas, una por una

| puerta | resultado |
| --- | --- |
| `bash scripts/verify.sh` | 48/48, «TODO EN VERDE — plano de datos (Python) y plano de control (Rust) verificados» |
| `python scripts/check-rules.py` | **12/12** (11 de ADR 0040 + el recuento del banco compuesto) |
| `python scripts/check_metrics.py` | cifras alineadas en STATUS, README, CITATION, CHANGELOG y roadmap |
| `bash scripts/tag-release.sh --check` | la etiqueta de la versión existe y apunta a `HEAD` |
| `python scripts/audit-tickets.py` | 0 huérfanos sobre 151 tickets |

## 4 · La premisa del enunciado que no se sostiene

El enunciado de la ronda 77 supone que las fases 1 a 4 —ampliar el banco compuesto de 40 a 60,
construir un banco de validación independiente, atacar la banda 0,70 y la matriz A/B/C/D— **mueven
la capacidad** hacia el objetivo de la R38 (≥ 77,97 %). **No la mueven, y se puede demostrar
leyendo la fórmula, no opinando.**

`compute-capacity.py` calcula el ítem `tareas_resueltas`, peso **0,06**, así:

```python
"tareas_resueltas": (
    metrica["resueltas_mejor_celda"] / metrica["total"],
    "examples/emergence-rescored.json -> metricas['0.7'].resueltas_mejor_celda / total",
)
```

Es decir: **lee el banco de 140 tareas**, no el banco compuesto. Su valor actual es
39 / 140 = **0,279**, y aporta 0,0167 de los 75,97 puntos. El banco compuesto
(`examples/composite-bank-v76.json`) **no aparece en ningún ítem de la fórmula.**

**Consecuencia, y hay que decirla antes de trabajar, no después:** ampliar el banco a 60 tareas,
validarlo con un segundo banco, medir la banda 0,70 y construir la matriz A/B/C/D **pueden cambiar
el resultado científico y no van a mover la cifra de capacidad ni una décima**. Lo mismo el paper:
no es un ítem de la fórmula.

**De dónde podría salir el +2,00 de la R38**, con los márgenes máximos reales del cálculo:

| ítem | peso | estado | margen máximo |
| --- | --- | --- | --- |
| `tareas_resueltas` | 0,06 | 0,279 | +0,0433 |
| `latencia_p50` | 0,06 | 0,500 | +0,0300 |
| `acierto_del_banco` | 0,08 | 0,645 | +0,0284 |
| `calidad_del_banco` | 0,06 | 0,565 | +0,0261 |
| `robustez_en_dificil` | 0,04 | 0,525 | +0,0190 |
| `tokens_por_tarea` | 0,06 | 0,743 | +0,0154 |
| `throughput` | 0,02 | 0,260 | +0,0148 |
| `nodos_fisicos` | 0,05 | 0,333 | **bloqueado por R41** (hardware) |

Todo lo que no está en esa tabla ya vale 1,000 (tests en verde, interfaces, `ttft`, `e2e`, overhead,
sin huérfanos, falsaciones con artefacto). **El +2,00 exige mover latencia, throughput, tokens o
calidad de banco de verdad** — exactamente las palancas que la ronda 76 midió y **falsó** contra el
ruido del rig (21,2 % de rango entre corridas idénticas, ADR 0083).

**Predicción publicada antes de medir:** la ronda 77 terminará en **`v4.1.2`**, no en `v4.2.0`,
salvo que T34–T38 encuentren una palanca de latencia o de calidad que supere el ruido medido. Si
acaba en `v4.2.0` sin esa palanca, la cifra estará mal y este párrafo es la prueba de que se sabía.

Esto no invalida la ronda: la R59 admite **dos resultados honestos** y la R62–R66 piden trabajo
científico que no se mide en puntos de capacidad. Lo que invalida es **fingir que el trabajo movió
la barra**.

## 5 · Lo que la ronda 77 se propone, con la cifra delante

| objetivo | criterio | de dónde se lee |
| --- | --- | --- |
| banda 0,60 aguanta al ampliar el banco | `p < 0,05` con `n_tejido > n_celula` en 60 tareas | `collective-intelligence-v77.md` |
| la confirmación no es sobreajuste | `p < 0,05` en un **segundo banco** de 30 tareas no derivadas | `collective-intelligence-validation-v77.md` |
| la banda 0,70 se ataca por causa | 3 hipótesis con umbral, la más barata primero | `banda-070-causa-v77.md` |
| la matriz A/B/C/D está completa | híbrido ≥ A y B en ≥2 de 3 dimensiones, `p < 0,05` | `specialized-vs-multipotential-final.md` |
| el paper existe | 8 secciones, ≥10 referencias, 1 tabla de resultados y 1 figura de diseño | `paper/hecate-v4.2.0-draft.md` |
| la R38 se cumple o se dice que no | capacidad ≥ 77,97 % **o** `v4.1.2` | `capacity-delta-v77.md` |
