# Prompt 89 · Baseline físico, cifras y predicciones

> **Escrito antes de tocar código** (R12). Todo lo que hay aquí se midió con el comando que se cita.
> Nada viene de memoria: la ronda 88 pagó una fase entera por escribir una tabla de márgenes de cabeza.

## 1 · Estado del repositorio

| comprobación | valor medido | comando |
| --- | --- | --- |
| `git describe --tags` | **`v4.3.6`** | `git describe --tags` |
| `git rev-parse HEAD` | **`67ba233696a2157d0e4d3b57eea2b1b763b943fa`** | `git rev-parse HEAD` |
| `git rev-parse 'v4.3.6^{commit}'` | **`67ba233…`** (coincide) | idem |
| `git ls-remote origin refs/heads/main` | **`67ba233…`** (coincide) | idem |
| `git status --porcelain` | **0 líneas** | idem |
| `Cargo.toml` → version | **`4.3.6`** | `grep '^version' Cargo.toml` |
| último ADR | **0159** → **0160 libre** | `ls docs/adr/` |

**Los tres coinciden.** `HEAD == origin/main == v4.3.6^{commit}`. Árbol limpio. Se puede empezar.

## 2 · Las cifras de capacidad y de banco

| cifra | valor | fuente |
| --- | ---: | --- |
| **capacidad** | **68,92** | `compute-capacity.py --quiet` |
| `capacidad_con_umbrales_base` | 62,02 | `check-capacity-delta.py --json` |
| `linea_base` (R38, `v4.1.0`) | 64,74 | idem |
| `delta_sistema` | **−2,72** · `cumple: false` | idem |
| `verify_steps` | **105** (100 / 98 / 93) | `examples/metrics.json` |
| `rust_tests` | **1413** (1407 ejecutados + 6 ignorados) | idem |
| `python_tests` | **878** | idem |
| `docs_count` | **656** | idem |
| `adr_count` | **150** | idem |
| tickets: total / huérfanos / abiertos | **151 / 0 / 4** | `audit-tickets.py --json` |

## 3 · Los tres hallazgos, confirmados con su comando (no con una opinión)

### H1 · La agregación no es neutral: cuesta entre 0,0912 y 0,1473 puntos

| configuración | matemáticas | razonamiento | fuente |
| --- | ---: | ---: | --- |
| **mejor célula sola** | **0,7446** | **0,5696** | `examples/eje-versatilidad-v88.json` |
| consenso, las 2 mejores | **0,5973** | 0,4867 | `docs/benchmarks/bancos-componibles-v88.md:124` |
| consenso, las 3 mejores | 0,6533 | 0,4431 | idem |
| consenso, las 6 | 0,6385 | 0,4327 | idem |

**Todas las configuraciones pierden contra la mejor célula.** El coste máximo del consenso de 2 es
`0,7446 − 0,5973 = 0,1473` en matemáticas, y el del tejido que la fórmula lee es
`0,7446 − 0,6533 = 0,0912`. En razonamiento el coste es `0,5696 − 0,4431 = 0,1265`.

**Y el documento dice, ocho líneas después de su propia tabla: «El cuello no está en cómo se
agrega».** La tabla dice lo contrario: **agregar vota en vez de verificar y la votación destruye**.
Eso es H1 y es lo que R134 manda corregir.

### H2 · La condición publicada del ítem es aritméticamente imposible

`compute-capacity.py::valor_del_banco_compuesto()`:

```
valor = (tejido_resuelve / tareas) × (confirman / 4)
```

Hoy: `(7/61) × (1/4) = 0,028689` → publicado como **0,029**.

Ejecutado para los cuatro escenarios:

| `k` bancos que confirman | valor con `base = 7/61` | **techo con `base = 1`** |
| ---: | ---: | ---: |
| 1 (hoy) | 0,028689 | **0,25** |
| 2 | 0,057377 | **0,50** |
| 3 | 0,086066 | **0,75** |
| 4 | 0,114754 | **1,00** |

**El ADR 0159 pidió que el ítem llegara a `0,53`.** Con 1 o 2 bancos confirmando el techo es
`0,25` y `0,50`: **ninguna base posible lo alcanza**, porque `base ≤ 1` por construcción
(`tejido_resuelve ≤ tareas`). Resolviendo `base × (k/4) = 0,53`:

| `k` | base necesaria | ¿existe? |
| ---: | ---: | --- |
| 1 | 2,12 | **no** (`base ≤ 1`) |
| 2 | 1,06 | **no** (`base ≤ 1`) |
| 3 | 0,7066 → **44/61 = 0,7213** | sí |
| 4 | 0,53 → **33/61 = 0,5410** | sí |

**La condición se escribió sin ejecutar la función del ítem.** Es el defecto que R133 cierra.

### H3 · Hay una diferencia publicada y desestimada con razón

`consenso_numerico` resuelve **11/20** en matemáticas contra **9/20** de la selección (**+2**), y
**6/20** en razonamiento contra **8/20** (**−2**).

El documento **la publica** (`bancos-componibles-v88.md:83`, «La mejor noticia del banco») y **la
desestima con el motivo correcto**: con un signo de 2 contra 0 y `n = 20`, el `p` bilateral es
**0,50**; se publica como `manifiesta parcial` (R59).

**Mantener la desestimación es lo honesto. Reclamarla como victoria sería el defecto que R73 evita.**
No hay nada que corregir en H3; hay algo que **no** hacer.

## 4 · Las cuatro capacidades del intersticio, y la que falta

| capacidad | ¿implementada? | cómo |
| --- | --- | --- |
| composición | sí | `composicion_por_pasos` — **falsada dos veces** (R14: no se re-mide) |
| consenso | sí | `consenso_numerico`, `consenso_textual` |
| fusión | sí | `fusion_conclusion`, `sintesis_por_tipo` |
| exploración paralela / unión | sí | `union_corroborada` |
| **corrección mutua** | **NO** | **el objeto de la ronda 89** |

Las seis estrategias de `python/hecate/runtime/agregacion.py` son **votación o selección**. Ninguna
**verifica**. Ninguna cruza células para **descartar**. Esa es la quinta capacidad y la única que
no destruye la respuesta buena, porque no promedia: descarta la que no se sostiene.

## 5 · Las seis predicciones, escritas ANTES de medir (R12, R73)

| # | predicción | criterio de falsación |
| --- | --- | --- |
| **P1** | `verificacion_cruzada` supera a `consenso_numerico` en matemáticas en **≥ +0,05** de nota media (0,6533 → ≥ 0,7033) | Δ < +0,02 → no hay efecto y el cuello es el pool |
| **P2** | el tejido **≥ mejor célula** en ≥1 categoría → **versatilidad 0,0000 → 0,5000** | sigue en 0 → batir 0,7446 exige mejor pool, no mejor agregación |
| **P3** | `tareas_compuestas_resueltas` sube de **0,029 a ≥ 0,10** | < 0,05 → la verificación no basta sobre el banco de 61 |
| **P4** | el efecto **se reproduce** en **≥2 de los 4** bancos | 1 de 4 → el ítem queda con techo 0,50 y R38 por esa vía es imposible (R133) |
| **P5** | el traspaso de sesión repite **0** fases y salta **0** | >0 → el ledger no sirve como libro de obra |
| **P6** | 74 tickets se cierran con **8 commits** y **≤ 8 h** de espera de puerta | >20 h → la cadencia no funcionó |

**P1 y P2 son independientes.** P1 mide si verificar es mejor que votar; P2 si eso basta para batir
a la mejor célula. Si P1 se cumple y P2 no, el resultado es «la agregación mejora y el pool sigue
siendo el techo», y se publica así.

## 6 · El techo declarado de la ronda, antes de trabajar

**La ruta C suma 1,79 y no llega sola a 2,00.** Versatilidad plena 0,5 (`+1,00`) + capacidad 7/8
(`+0,75`) + cobertura 1 tarea (`+0,04`) = **+1,79**, y R38 exige **+2,00**. Faltan **+0,21** que
tienen que venir del ítem del banco compuesto.

**Si P4 falla (1 de 4 bancos), ese ítem tiene techo 0,50 y la ruta se queda en 1,79: R38 tampoco se
cumple.** Se dice aquí, antes, no en el bloque de release.

## 7 · Techo de tickets (R132)

**`tickets_declarados: 74`**, techo duro 90. Reparto:

| fase | tickets | rango |
| --- | ---: | --- |
| 0 · baseline, reglas y libro de obra | 12 | T1–T12 |
| 1 · la condición derivada y la errata | 9 | T13–T21 |
| 2 · corrección mutua | 19 | T22–T40 |
| 3 · el pool medido por célula | 11 | T41–T51 |
| 4 · la reproducción en los 4 bancos | 11 | T52–T62 |
| 5 · re-medición, cierre y release | 12 | T63–T74 |
| **total** | **74** | |

**Suma exacta: 12 + 9 + 19 + 11 + 11 + 12 = 74.**

## 8 · Estimación de horas, declarada antes (R55)

| fase | est. h |
| --- | ---: |
| 0 | 8 |
| 1 | 7 |
| 2 | 16 |
| 3 | 8 |
| 4 | 8 |
| 5 | 9 |
| **total** | **56** |

## 9 · Lo que esta ronda NO va a mover, y se sabe de antemano

| ítem / eje | por qué no |
| --- | --- |
| `nodos_fisicos` (+3,33) | R41 + R10: hardware aparcado por política |
| `coherencia` (+3,00) | R121: su control negativo la retiró, el peso no se redistribuye |
| `latencia_p50` (+3,00) | Δ mínima detectable 30,4 ms (ADR 0097) |
| composición por pasos | **falsada dos veces** (86, 88); R14 prohíbe re-medirla sin reabrir el ADR |
| etiquetas del juez (21 filas) | **R125**: las pone una persona o el hueco sigue |

## Procedencia

| dato | comando |
| --- | --- |
| capacidad | `python scripts/compute-capacity.py --quiet` |
| delta contra la base | `python scripts/check-capacity-delta.py --json` |
| tickets | `python scripts/audit-tickets.py --json` |
| métricas | `examples/metrics.json` |
| los cuatro ejes | `examples/eje-*-v8[67].json` |
| estrategias | `examples/composicion-bancos-v88.json` |
| el coste del consenso por tamaño de grupo | `docs/benchmarks/bancos-componibles-v88.md:124` |
