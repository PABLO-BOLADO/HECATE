# Veredicto del volumen — prompt 59

> Ticket 31. Aplica la **REGLA DE VOLUMEN REALISTA** del prompt 59.

## El recuento, ticket a ticket

### Fase 0 — La deuda del prompt 58 como camino crítico (4 de 4)

| # | Ticket | Estado | Cifra o artefacto |
| ---: | --- | --- | --- |
| 1 | El commit `e48740c` publicó un recuento falso | **hecho** | guardián en `count-tests.sh`; `check-corpus-drift.sh`; `docs/operations/prompt59-baseline.md` |
| 2 | Los empates bloquean la captura de margen | **falsado por medición** | **2,3 %** con `EmbeddingJudge` frente a **49,7 %** con `MockEvaluator`; **0 de 20** pares llega a 0,90 |
| 3 | El desempate en `fallback_policy` | **hecho** | tres contadores, Beta de parámetros semienteros, dos implementaciones cruzadas |
| 4 | El desempate mueve alguna métrica | **hecho** | `metrica_17` **idéntica**; `metrica_19` mixta (0,2442 / 0,2357 / 0,2369) |

### Fase 1 — La deuda de la NCM (7 de 7)

| # | Ticket | Estado | Cifra |
| ---: | --- | --- | --- |
| 5 | NCM por categoría | **falsado** | +0,65 % en λ=0,10 (umbral 10 %) |
| 6 | Residuo de la predicción | **falsado** | +0,51 % con xor, **+5,88 %** con rango (umbral 20 %) |
| 7 | NCM federada | **se cumple** | **60,45 %** de ahorro de tráfico; reconstrucción exacta **16/16** en muestra de 200 |
| 8 | Tokenizador para código | **se cumple** | **−40,31 %** de tokens sin pérdida; punto de equilibrio **6,2 MB** |
| 9 | Perplejidad como gauge | **falsado** | r = **−0,0656**; normalizador satura en **0 de 140** tareas |
| 10 | NCM-ComprExIT | **falsado** | precisión **37,06 % → 20,29 %** en el corte de 4× |
| 11 | Consolidación | **hecho** | `docs/benchmarks/ncm-efficiency-final-v2.md` |

### Fases 2, 3 y 4 — Opcionales (0 de 22)

| # | Ticket | Estado |
| ---: | --- | --- |
| 12 | NCM-Surprise-Router | **no empezado**; necesita el gauge con referencia **calibrada**, que es justo el defecto del ticket 9 |
| 13–21 | Invenciones | **no empezados** |
| 22–28 | Papers | **no empezados** |
| 29–30 | Validación (A/B intercalado, 1000 tareas) | **no empezados** |
| 31 | Este veredicto | **hecho** |
| 32 | ADR 0037 | **hecho** (`docs/adr/0037-release-v38.md`) |
| 33 | Release | **hecho**: `v3.8.0-rc1` en el commit `1db136d`, publicado y confirmado en `origin` |

## La regla aplicada, literalmente

La regla del prompt dice:

> Fases 0–1 completas (11/11) → tag **`v3.8.0-rc1`**.
> Fases 0–1 + ≥8 de Fases 2–4 (≥19/33) → tag **`v3.8.0`**.
> Fase 0 falla en un ticket → **no release**, documentar el motivo.

**Fase 0: 4/4. Fase 1: 7/7. Total: 11/33.**

- La primera condición **se cumple**. `v3.8.0-rc1` está autorizado.
- La segunda **no se cumple** (0 de las Fases 2–4). `v3.8.0` **no** está autorizado.
- La tercera no aplica: la Fase 0 no falló en ningún ticket.

## Qué entrega y qué no

**Entrega:** la NCM medida a fondo. Siete hipótesis, cinco falsadas con su cifra y dos confirmadas.
Las dos que se confirman son las dos que valen: compresión federada de documentos (60,45 %) y
tokenización guiada por la predicción (−40,31 % sin pérdida). Las cinco que se falsan están
publicadas con su número y con el defecto que las hundió, incluido un defecto de **medición** en el
ticket 10 que habría publicado un éxito falso.

**No entrega:** nada de las Fases 2–4. Ni el router de sorpresa, ni las invenciones, ni los papers,
ni la validación A/B. No es un olvido: es el 0 de 22 de la tabla.

## La deuda que el prompt 59 deja abierta

| Deuda | Por qué quedó | Qué la cierra |
| --- | --- | --- |
| Referencia del gauge de perplejidad | 0 de 140 tareas normalizan bajo 1,0 | calibrar contra este corpus, no contra el vocabulario uniforme |
| Decodificador de la variante relajada | 69,38 % medido pero inutilizable sin él | módulo que corrija un fallo por grupo |
| Reconstrucción del corpus completo | la muestra de 200 posiciones no lo prueba | decodificador con caché de prefijo |
| Coste en CPU del federado | 596 decodificaciones por paquete, sin medir | medir tiempo de pared, no sólo bytes |
| Umbral 0,90 de captura de margen | 0 de 20 pares lo alcanza con 20 tareas | más tareas por par, o bajar el umbral con su justificación |

## El ticket 33: hecho, y el defecto que hubo que arreglar para hacerlo

La cadena tocó siete ficheros y `verify.sh` la comprueba en orden:

1. `Cargo.toml` → `3.8.0-rc1` (la forma `-rc1` pasa el guardián; `-rc.1` lo rompe, medido en el
   ticket 2 del prompt 58).
2. `CITATION.cff` y `pyproject.toml` con la misma versión.
3. `CHANGELOG.md` con la sección `[3.8.0-rc1]`, porque `check_versions.py` la exige.
4. `docs/roadmap.md` y `examples/metrics.json` con la **siguiente** versión derivada, que al subir a
   `3.8.0-rc1` pasa a ser `3.9.0`.
5. `bash scripts/tag-release.sh`, que exige árbol limpio **y** `HEAD == origin/main`.

**El paso 4 falló la primera vez, y no por el contenido sino por la forma.** `scripts/check_metrics.py`
exigía `\d+\.\d+\.\d+` **sin sufijo** en seis patrones: `Published version`, `Next planned version`,
la cabecera del README, la nota de versionado, `CITATION.cff` y el encabezado del CHANGELOG. Un
release candidate habría fallado el paso 15 de `verify.sh` por llamarse `-rc1`.

Eso responde con medición a la pregunta que el prompt 58 dejó abierta: allí se comprobó que `-rc1` **no**
rompía `count-tests.sh`, y era cierto. Lo que rompía era `check_metrics.py`, que nadie había probado
con un sufijo. Los seis patrones admiten ahora `(?:-[A-Za-z0-9.]+)?`.

**Resultado:** `v3.8.0-rc1` creado sobre `1db136d`, publicado y confirmado en `origin` por
`tag-release.sh`, con las cuatro condiciones en verde.
