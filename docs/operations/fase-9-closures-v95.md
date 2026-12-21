# Fase 9 · release y traspaso · cierre de T81–T86

**Ronda 95 · 6 tickets · 0 generaciones.**

La fase cierra la ronda: repasa la cascada de cifras en su orden, decide el número de release con la
cifra final, publica lo falsado y escribe el traspaso.

**El resultado, en una línea:** la capacidad sube **+0,75** (68,52 → **69,27**) y **no hay minor**,
porque R38 pide **+2,00** y el delta de **sistema** es **−2,38** con los umbrales de la `v4.1.0`.

## 1 · T81 · La cascada de cifras, en el orden exacto

```bash
git add -A
bash scripts/count-tests.sh            # recalcula examples/metrics.json
python scripts/build-corpus-split.py   # split del corpus del NCM
python scripts/sync_metrics.py         # propaga las cifras a la documentación
python scripts/check_metrics.py        # comprueba que dicen lo mismo
```

| paso | resultado |
| --- | --- |
| `count-tests.sh` | `verify_steps 145` · `docs_count 888` · `adr_count 205` |
| `build-corpus-split.py` | split recalculado |
| `sync_metrics.py` | 2-3 ficheros corregidos por fase |
| `check_metrics.py` | **«Cifras alineadas en STATUS, README, CITATION, CHANGELOG y roadmap»** |

**El orden no es decorativo:** `sync_metrics.py` lee `examples/metrics.json`, que lo escribe
`count-tests.sh`. Ejecutar el segundo antes del primero propaga las cifras de la ronda anterior, y
`check_metrics.py` no lo detecta porque las dos serían coherentes entre sí — **coherentes y viejas**.

## 2 · T82 · La decisión de release, con la cifra final

```
capacidad frente al release anterior · Regla 38
  linea base                 64.74 %  <- v4.1.0
  hoy, mismos umbrales       62.36 %
  hoy, umbrales del ADR 0066 69.27 %

  delta del SISTEMA          -2.38 puntos  (minimo 2.00)
  delta de DEFINICION        +6.91 puntos  (no cuenta para R38)
```

| condición del [ADR 0069](../adr/0069-release-policy.md) | exigido | medido | ¿cumple? |
| --- | --- | --- | :---: |
| **C1** · capacidad de sistema ≥ 70 % | 70,00 | **62,36** | **no** |
| C2 · `interfaces_de_primera` ≥ 0,60 | 0,60 | **1,000** | sí |
| C3 · `ttft` < 150 ms y cascada ≤ 25 tok | — | cumple | sí |

**C1 no se cumple y R38 tampoco.** El delta de **sistema** es **−2,38**: la cifra vigente (69,27) se
calcula con los umbrales del [ADR 0066](../adr/0066-thresholds-renegotiated.md), y con los de la `v4.1.0`
—los que R38 usa para comparar— el sistema vale **62,36**.

**Las dos cifras son correctas y miden cosas distintas:**

| qué | valor | qué dice |
| --- | ---: | --- |
| capacidad vigente | **69,27** | con los umbrales vigentes, la cifra de trabajo de esta ronda |
| capacidad con los umbrales de la `v4.1.0` | **62,36** | lo mismo medido con la vara del release anterior |
| **delta de definición** | **+6,91** | renegociar umbrales **no** es una mejora del binario |
| **delta de sistema** | **−2,38** | lo que el sistema ganó de verdad desde la `v4.1.0` |

**Un delta de definición positivo con un delta de sistema negativo es exactamente lo que R38 existe
para no premiar.**

## 3 · T83 · ADR 0216 · La decisión: `v4.3.13`

**`docs/adr/0216-release-decision.md`.** Un **parche** que publica lo que esta ronda hizo de verdad:

| qué se publica | cifra |
| --- | ---: |
| el eje de capacidad medido sobre el banco entero | **0,5000** (era 0,3750 sobre 8 tareas) |
| la capacidad, con los umbrales vigentes | **69,27** (+0,75) |
| las **nueve** palancas del formato, todas con neto negativo | **−0,158999** a **−0,274243** |
| el formato F3 sobre las 140, medido | **−0,219340** |
| la regla nueva | **R167** · el eje se cobra con la cobertura del banco entero |
| la regla nueva | **R164** · un neto no positivo no se cablea (paso 143) |

**Dos reglas nuevas y dos ADR (0213, 0214, 0215, 0216) en una ronda que no emite minor.** El número
del release mide **capacidad**, no trabajo hecho; el trabajo se publica en el `CHANGELOG`.

## 4 · T84 · Las falsadas, con su tabla

| predicción | qué decía | resultado | cifra |
| --- | --- | --- | ---: |
| **P2** | el formato corta los tokens ≥ 35 % | **falsada por el signo** | **−154,19 %** (los multiplica ×2,54) |
| **P4** | `razonamiento` ≤ +15 tokens | **falsada por los tokens** | **+175,50** con **+0,2867** de nota |
| **P5** | el neto sobre las 140 > 0 y Δ ≥ +0,30 | **falsada por las dos** | **−0,219340** y **0,00** |
| **P3** | la nota no cae | **cumplida** | **+0,1490** |

**Tres de cuatro falsadas, y las tres falsadas tienen el signo contrario al esperado.** El formato no
corta: multiplica. Un sistema que publica eso en vez de llamarlo «mejora de calidad» es lo que la
ronda se propuso.

### Y una predicción de la fase 5 que se cumplió

El acta de la fase 5 escribió, **antes** de leer el resultado: *«el neto será más negativo que
−0,159»*. La medición dio **−0,219340**. Acertó el signo y se quedó **corta en magnitud**, que es la
dirección en la que una predicción debe fallar.

## 5 · T85 · La puerta, desde el worktree, sobre el commit (R122/R127)

```bash
bash scripts/gate-worktree.sh --push
```

| qué | valor |
| --- | --- |
| pasos | **145** |
| último paso alcanzado | **`[145/145]`** |
| cierre | **`TODO EN VERDE — plano de datos (Python) y plano de control (Rust) verificados`** |
| `EXIT_GATE` | **0** |
| push | **`main -> main`** |
| árbol | **limpio** |

**La puerta corre sobre el commit inmóvil, no sobre el árbol móvil** (R122). Y desde la fase 6 el
`pre-push` vuelve a correr `verify.sh` entero: **dos pasadas completas por push**, que es el precio de
R127 y se paga.

**Dos incidentes que costaron el push a la fase 6, y su lección:**

1. **El formateador reescribió un documento mientras la puerta corría** (`|---|` → `| --- |`) y el
   `pre-push` rechazó el árbol sucio. Se resolvió aceptando la normalización y corrigiendo el título
   del paso 145, que había quedado con la formulación **anterior** de R167.
2. **Un `sed` mío sobre `check-rules.py` había dejado líneas de más de 100 columnas** y el preflight
   tardó tres pasadas en verlas todas porque `ruff` solo señala la primera de cada regla.

## 6 · T86 · El traspaso

**`docs/operations/traspaso-p95.md`**, con el estado en cinco líneas, la puerta, lo abierto con
dueño/fecha/criterio, y las cifras que la ronda 96 necesita para no volver a medirlas.

## 7 · El resumen de los seis tickets

| # | estado | artefacto | qué se hizo | cifra |
| --- | --- | --- | --- | --- |
| **T81** | cerrado | `scripts/count-tests.sh` | la cascada en su orden | **4 pasos · alineadas** |
| **T82** | cerrado | `scripts/check-capacity-delta.py` | la decisión con la cifra final | **delta sistema −2,38** |
| **T83** | cerrado | `docs/adr/0216-release-decision.md` | la decisión | **`v4.3.13`** |
| **T84** | cerrado | `docs/operations/fase-9-closures-v95.md` | las falsadas con su tabla | **3 de 4** |
| **T85** | cerrado | `scripts/gate-worktree.sh` | la puerta sobre el commit | **145/145 · EXIT 0** |
| **T86** | cerrado | `docs/operations/traspaso-p95.md` | el traspaso | **86 tickets** |

## 8 · Lo que la ronda 95 deja dicho

1. **Una cifra puede subir 0,75 y no ser un minor.** R38 mide el delta de **sistema**, y con los
   umbrales de la `v4.1.0` es **−2,38**. El +6,91 de definición no cuenta, y publicarlo al lado es lo
   único que impide que alguien lo cuente.
2. **El formato no corta: multiplica.** Tres predicciones falsadas por el signo, y la única que se
   cumplió lo hizo en la dirección en que una predicción debe fallar.
3. **Un ítem nombrado para el minor puede tener la fuente retirada.** Los dos que la ronda 94 nombró
   suman 3,8262 de margen y **ninguno se puede cobrar** (ADR 0214).
4. **Por primera vez el software supera al hardware en margen:** 3,9836 contra 3,3333, a 0 USD. La
   ronda 96 tiene ahí su palanca, y no está bloqueada por R10.
