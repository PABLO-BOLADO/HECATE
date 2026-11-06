# ADR 0082 · Release `v4.1.1` — la inteligencia colectiva se mide, y aparece en la banda 0,60–0,70

- **Estado:** aceptado
- **Fecha:** 2026-11-06
- **Cumple:** R38 (capacidad), R51 (cierre), R59 (dos resultados honestos), R61 (roles).

## 1 · La decisión

> **La ronda emite `v4.1.1`, no `v4.2.0`.**

Dos condiciones del prompt no se cumplen:

| condición | exigido | medido | ¿se cumple? |
| --- | ---: | ---: | --- |
| capacidad (R38) | **≥ 75,16 %** | **74,56 %** | **no, faltan 0,60** |
| `ttft` | **< 150 ms** | **208,4 ms** | **no** |

`v4.2.0` exigía las dos. Ninguna se cumple, así que el número es `v4.1.1`. **No es un castigo: es la
R38 aplicada con la misma vara que la `v4.0.5` del prompt 75.**

## 2 · Lo que sí entra, y es lo importante de la ronda

### La inteligencia colectiva, medida por primera vez

| | valor |
| --- | ---: |
| banco compuesto | **40 tareas** (de 56 construidas, 16 descartadas) |
| tejido resuelve (≥ 0,60) | **6 de 40** |
| mejor célula resuelve (≥ 0,60) | **0 de 40** |
| solo-tejido | **6** |
| **p (signos sobre discordantes)** | **0,0156** |
| control negativo (20 barajados) | 0,7 de media, **máx 1** ← ver §4 |

**Veredicto R59: `sí`.** Con el umbral de 0,60 del ADR 0079, el tejido resuelve seis tareas que
ninguna célula sola resuelve, con p < 0,05.

### Los roles heterogéneos, declarados y medidos (R61)

| configuración | score medio | resueltas |
| --- | ---: | ---: |
| `specialist` fijo | 0,0000 | 0 |
| `multipotencial` | 0,4236 | 0 |
| **`hibrido` dinámico** | **0,4673** | **6** |

El híbrido gana a las dos en score y en tareas resueltas. **R61 se cumple:** la emergencia no es un
eslogan, es seis tareas de cuarenta.

### `interfaces_de_primera` a 1,000

`wifi.rs`, 13 tests, MTU de 1 500 B, `radio_ejercida() == false`. El ítem pasa de **0,800 a 1,000** y
aporta **+1,40** puntos: la predicción de [`wifi-gap.md`](../operations/wifi-gap.md) §3 era +1,40 y
la cifra medida es +1,40. **La R60 se cumple por primera vez sin desvío.**

## 3 · Lo que falta para 75,16 %, con nombre

| de dónde saldría | cuánto | por qué no está |
| --- | ---: | --- |
| `ttft_p50` a 1,00 (de 208,4 a 150 ms) | **+1,40** | el margen está en el prefill; el envoltorio a cero deja 168 ms |
| `tareas_resueltas` de 0,279 a 0,30 | +0,13 | exige que el organismo resuelva, y no resuelve |
| `throughput` de 0,260 a 0,35 | +0,18 | el motor da 10,4 t/s y el umbral pedía 40 |

**Faltan 0,60 y ninguno de los tres está al alcance de esta ronda.** El más cercano es el `ttft`, y
la §2 de [`ttft-breakdown-v76.md`](../benchmarks/ttft-breakdown-v76.md) demuestra con aritmética que
el envoltorio propio a cero no llega.

## 4 · El control negativo, y por qué no invalida el resultado

El control baraja la etiqueta de cada paso y mide cuántas tareas «gana» el tejido por azar:

| | valor |
| --- | ---: |
| solo-tejido real | **6** |
| solo-tejido con etiquetas barajadas, media de 20 | **0,7** |
| máximo de las 20 | **1** |

**El real (6) queda muy por encima del máximo barajado (1).** El control valida el instrumento: la
ganancia viene de que las etiquetas **dicen la verdad** sobre qué capacidad hace falta, no del
aparato.

## 5 · Lo que este release **no** dice

1. **No dice que el organismo resuelva.** En el banco de 140 sigue en **0 de 140** con el umbral de
   resolución 0,70, y en el banco compuesto resuelve **0 de 40** con ese mismo umbral. Las seis
   tareas están en la banda 0,60–0,70.
2. **No dice que el tejido gane en la banda de resolución.** A 0,70, tejido y célula empatan a cero.
   Se publican las dos filas en [`roles-heterogeneos-v76.md`](../benchmarks/roles-heterogeneos-v76.md) §4.1.
3. **No dice que `ttft` haya mejorado.** Sigue en 208,4 ms, y la medición de esta ronda se **descartó**
   por estar tomada con la máquina cargada (404,5 ms, rango del 94 % frente al 21 % de la ronda
   anterior).
4. **No dice que la tercera dimensión de R61 esté medida.** La fiabilidad a fallo no se midió en el
   banco compuesto.

## 6 · Condiciones de la etiqueta

Las cuatro de siempre: `verify.sh` en verde con los **48** pasos anunciados y ejecutados (esta ronda
pasó de 42 a 48 al añadir las seis comprobaciones nuevas), árbol limpio,
`Cargo.toml`/`CHANGELOG.md`/`CITATION.cff` con la misma versión, y `origin/main` a la altura.

**Y una quinta que esta ronda añade por necesidad:** el tag `v4.1.0` **no se creó** aunque la versión
se publicó (el `git describe` de partida era `v4.0.4-7-gc339a72`). Se crea ahora, sobre `c339a72`,
antes de etiquetar la `v4.1.1`. Un release sin tag no es un release.
