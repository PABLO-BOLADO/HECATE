# Resolución de los ejes · por qué R38 no se paga con los cuatro

> **`superado_por: docs/operations/resolucion-ejes-v97.md`** (R123, R170). Este documento sigue
> siendo verificable con los instrumentos de su ronda —y `scripts/check-rules.py` lo usa como
> retroceso cuando la ronda vigente aún no ha publicado el suyo—, pero **la cifra vigente es
> Σ = 1,2727, no Σ = 1,7910**: el eje de capacidad pasó de `n = 8` a `n = 22` y dos ejes fueron
> retirados por sus propios controles. Un concepto, una cifra: se lee el `v97`.
>
> Ronda 88, T53 y T54. **R126** ([ADR 0157](../adr/0157-axis-resolution.md)).
>
> **La cifra que ordena esta ronda: Σ = 1,7910 < 2,00 = R38.** Ningún eje puede afirmar un
> movimiento por debajo de su propia resolución, y la suma de las resoluciones no alcanza el
> umbral del minor. Se dice aquí, no al final.

## Qué es la resolución de un eje

Cuántos **puntos de capacidad** mueve un **paso mínimo** de su magnitud:

$$\Delta\text{capacidad} = \Delta\text{estado} \times \text{peso} \times 100$$

Y `pasos_significativos` = cuántos pasos harían falta para que un signo fuera significativo
(`p < 0,05` con `p₀ = 0,5`). Es la lección del ADR 0097 —Δ mínima detectable de `ttft` = 30,4 ms—
aplicada a los ejes.

## Los cuatro ejes

| eje | Δestado por paso | peso | **puntos por paso** | `n` | pasos para `p<0,05` | ¿cuenta? |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| **capacidad** | 1/8 = 0,125000 | 0,06 | **0,7500** | 8 | **7 de 8** (`p = 0,0352`) | sí |
| **cobertura** | 0,441031/43 = 0,010257 | 0,04 | **0,0410** | 43 | **28 de 43** (`p = 0,0330`) | sí |
| **coherencia** | 1/8 = 0,125000 | 0,03 | 0,3750 | 8 | — | **no: retirada** |
| **versatilidad** | 0,5 = 0,500000 | 0,02 | **1,0000** | 2 | **2 de 2** | sí |

$$\sum \text{resolución (los que cuentan)} = 0{,}7500 + 0{,}0410 + 1{,}0000 = \mathbf{1{,}7910}$$

**`1,7910 < 2,00`.** R38 exige `+2,00` para emitir un minor.

## Por qué Δestado **no** es 1/N en todos los ejes

Es el error que se cometió **escribiendo el ADR que lo prohíbe**, y conviene tenerlo escrito:

| eje | su estado es… | Δestado correcto | Δestado = 1/N |
| --- | --- | ---: | ---: |
| capacidad | `solo_tejido / (solo_tejido + solo_router)` | **1/8** | 1/8 ✓ |
| cobertura | `tejido / router` (una **razón** entre dos magnitudes) | **estado/43** | 1/43 ✗ |
| versatilidad | `ganadas / 2` | **1/2** | 1/2 ✓ |

**Cuando el denominador del estado es N, Δ = 1/N. Cuando el estado es una razón entre dos
magnitudes distintas, Δ = estado/N.** Aplicar 1/N a cobertura daba `Σ = 1,84` (con 1/43) o
`Σ = 1,80` (con 1/80): los dos **inflados**, y los dos habrían dejado creer que R38 estaba cerca.

## Los tres intentos, y por qué se publican

| intento | Δestado de cobertura | Σ | resultado |
| --- | ---: | ---: | --- |
| 1º · 1/80 (tareas del banco) | 0,012500 | 1,80 | mal |
| 2º · 1/43 (resueltas) | 0,023256 | 1,84 | mal |
| **3º · estado/43** | **0,010256** | **1,79** | **bien** |

Los dos primeros se publican porque el error es informativo: los dos **subían** la suma, y una
suma que sube al equivocarse el cálculo es exactamente el patrón que esta ronda persigue.

## Lo que cada eje puede y no puede afirmar

| eje | resolución | puede afirmar | **no** puede afirmar |
| --- | ---: | --- | --- |
| capacidad | 0,75 | «subió ≥0,75 puntos» | «subió 0,42 puntos» — **no medible con este eje** |
| cobertura | 0,04 | «subió ≥0,04 puntos» | nada por debajo de 0,04 |
| versatilidad | 1,00 | «ganó una categoría» | «mejoró un 30 %» |

**Aplicación inmediata:** el eje de capacidad `0,3750` se midió con `n = 8` y dio **3 de 8**
(`p = 0,7266`). Con `n = 8` la significación exige **7 de 8**. Por tanto el eje **no puede probar
que se movió**, y ninguna ronda debe presentar su variación como una mejora.

## T54 · La consecuencia para R38, dicha ahora

**R38 (+2,00) no es alcanzable moviendo solo los ejes.** Ni siquiera dando un paso mínimo completo
en los tres que cuentan:

| escenario | Δ capacidad | ¿paga R38? |
| --- | ---: | --- |
| 1 paso en capacidad | +0,75 | no |
| 1 paso en capacidad + 1 en cobertura | +0,79 | no |
| **1 paso en los TRES que cuentan** | **+1,79** | **no** |
| 1 paso en los tres + 1 paso en versatilidad | +2,79 | sí |

La última fila es aritméticamente cierta y **no es un plan**: el paso de capacidad y el de cobertura
ya se dieron esta ronda y no se movieron (`p = 0,7266`). Lo que dice es que **la versatilidad es el
eje más rentable del tablero** —un paso vale 1,00— y que **no se movió**: fase 2, `ganadas = []`,
estado 0,0000.

### El margen real, leído del artefacto

`compute-capacity.py --json` publica los 25 ítems con peso y estado. El margen de cada uno es
`peso × (1 − estado) × 100`:

| ítem | peso | estado | margen | ¿alcanzable? |
| --- | ---: | ---: | ---: | --- |
| `tareas_compuestas_resueltas` | 0,04 | 0,029 | **+3,89** | **sí · es el ítem nombrado** |
| `capacidad_solo_tejido` | 0,06 | 0,375 | +3,75 | sí, exige `n` mayor |
| `nodos_fisicos` | 0,05 | 0,333 | +3,33 | **no · bloqueado por R41/R10** |
| `latencia_p50` | 0,06 | 0,500 | +3,00 | sí |
| `coherencia` | 0,03 | 0,000 | +3,00 | **no · congelado por R121** |
| `cobertura_coste` | 0,04 | 0,441 | +2,24 | sí, 43 pasos |
| `versatilidad` | 0,02 | 0,000 | +2,00 | sí, ganando las 2 categorías |
| `robustez_en_dificil` | 0,04 | 0,525 | +1,90 | sí |
| `calidad_del_banco` | 0,04 | 0,565 | +1,74 | sí, exige mejor pool |
| `throughput` | 0,02 | 0,235 | +1,53 | sí |
| `calibracion` | 0,04 | 0,670 | +1,32 | sí |
| *(resto: 14 ítems)* | | | **+3,38** | sí |
| **margen total publicado** | | | **31,08** | |
| **in alcanzable (bloqueado + congelado)** | | | **−6,33** | |
| **alcanzable** | | | **24,75** | |

**Las cifras de esta tabla se leen de `compute-capacity.py --json`, nunca de memoria.** Una primera
redacción de este documento las puso de memoria: dio a `interfaces_de_primera` peso 0,03 y estado
3/5 (margen +1,20 disponible) cuando el artefacto dice **peso 0,07 y estado 1,000 — margen 0,00**;
y a `nodos_fisicos` 0 de 4 cuando dice **1 de 3**. Las dos correcciones **suben** el margen total,
que es el sentido en el que un número de memoria siempre se equivoca.

### El ítem nombrado: `tareas_compuestas_resueltas`

Es el mayor margen **no bloqueado** del tablero (+3,89) y es exactamente lo que mide el banco
compuesto de esta ronda: hoy **0,029**. Un ítem que vale 3,89 puntos y está a 0,029 no necesita que
nadie mueva un umbral; necesita que el tejido resuelva tareas compuestas, que es el objeto del
proyecto.

**La condición, escrita:** subir `tareas_compuestas_resueltas` de 0,029 a **0,53** aporta
`0,04 × (0,53 − 0,029) × 100 = 2,00` puntos, que es exactamente R38. Hoy no se sube: la fase 2
midió `6/20` en matemáticas y `2/20` en razonamiento con la mejor estrategia, y **P2 quedó falsada**.
Es decir:

> **R38 no se cumple en la ronda 88 (`68,92`).** El ítem por el que se pretende llegar está nombrado
> (`tareas_compuestas_resueltas`, +3,89 disponibles, condición 0,029 → 0,53), **no** está bloqueado
> por hardware, y **no** se movió esta ronda porque la estrategia de composición no resolvió el banco.
> La release es **`v4.3.6`**, no `v4.4.0`.

## El techo sin hardware

| fuente | disponible | bloqueada por |
| --- | ---: | --- |
| `tareas_compuestas_resueltas` | +3,89 | nada — exige que la composición resuelva |
| `capacidad_solo_tejido` | +3,75 | exige `n` mayor para ser detectable |
| `latencia_p50` | +3,00 | nada |
| `cobertura_coste` | +2,24 | 43 pasos |
| `versatilidad` | +2,00 | ganar las 2 categorías (hoy 0) |
| `robustez` + `calidad_del_banco` + `throughput` + `calibracion` | +6,49 | nada |
| **suma** | **+21,37** | |
| `nodos_fisicos` | +3,33 | **R41 + R10: no se toca** |
| `coherencia` | +3,00 | **R121: aporta 0 y el peso no se redistribuye** |

**Sin hardware el techo es alto (+21,37), y esa es precisamente la razón de que R38 sea un umbral y
no una promesa.** Lo que falta no es margen: es que la composición resuelva. El margen lleva tres
rondas ahí y la cifra lleva tres rondas en 68,92.
