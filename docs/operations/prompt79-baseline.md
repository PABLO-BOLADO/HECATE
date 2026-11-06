# Baseline del prompt 79 — ¿efecto real, frágil o artefacto?

- **Fecha:** 2026-11-06
- **Punto de partida:** ronda 78 commiteada en `fc2157e`; `origin/main` en `4641943` (`v4.1.2`) con el
  push en curso.
- **Qué se comprueba aquí:** los ocho números de partida, **la corrección de la tabla del enunciado** y
  **el diagnóstico más barato del no-efecto, ejecutado antes de construir ningún banco nuevo**.

## 1 · Los ocho números de partida

| # | cifra | valor | de dónde sale |
| --- | --- | --- | --- |
| 1 | versión en `Cargo.toml` | **`4.2.0`** | `examples/metrics.json` |
| 2 | puerta | **58 de 58** | `bash scripts/verify.sh` |
| 3 | capacidad vigente | **74,52 %** | `compute-capacity.py --quiet` |
| 4 | capacidad con umbrales de `v4.1.0` | **67,62 %** | `compute-capacity.py --quiet --umbrales-base` |
| 5 | **delta de sistema (R38)** | **+2,88** ≥ +2,00 → **cumple** | `check-capacity-delta.py --json` |
| 6 | documentos / ADR | **419 / 97** | `metrics.json` |
| 7 | tests | **1374 Rust · 815 Python** | `metrics.json` |
| 8 | crates del plano de control | **10** | `metrics.json` |

**Estado del push de la ronda 78:** el hook `pre-push` está ejecutando la puerta completa sobre
`fc2157e`. **El tag `v4.2.0` no se ha creado todavía y no se creará hasta que ese push termine** — es
la regla que el proyecto ya incumplió una vez con `v3.9.0-rc1` y no se repite.

## 2 · Corrección de la tabla del enunciado: dos filas que no existen

El enunciado presenta este diagnóstico:

| banco | N | tejido | célula | p | veredicto |
| --- | ---: | ---: | ---: | ---: | --- |
| P76 40 tareas | 40 | 6 | 0 | 0,0156 | efecto |
| P77 61 ampliado | 61 | 7 | 0 | 0,0078 | efecto |
| P77 49 independiente | 49 | 1 | 0 | 0,50 | no efecto |
| **P78 P2 val** | **68** | **0** | **0** | **1,00** | **no efecto** |
| **P78 P3 val** | **68** | **0** | **0** | **1,00** | **no efecto** |
| **P78 P4 val** | **76** | **2** | **0** | **~0,5** | **no efecto** |

**Las dos últimas filas no corresponden a ninguna medición.** Los artefactos que existen son:

| fichero | qué mide |
| --- | --- |
| `collective-intelligence-v78-val.json` | P2 en el banco de validación · **0 de 68** · `p = 1,0` |
| `collective-intelligence-v78-val-p1.json` | P1 en el banco de validación · **1 de 49** · `p = 0,50` |
| `collective-intelligence-v78-p3.json` | P3 en el banco **ampliado** · 5 de 61 · `p = 0,0313` |
| `collective-intelligence-v78-p4.json` | P4 en el banco **ampliado** · **2 de 76** · `p = 0,25` |

**No existe ningún `-val-p3` ni `-val-p4`.** El `2 de 76` que el enunciado atribuye a «P4 val» es
**P4 sobre el banco ampliado**, y el `0 de 68` de «P3 val» no tiene artefacto detrás.

**Por qué importa y no es un detalle de etiquetas:** el argumento del enunciado es «el efecto
desaparece en los bancos construidos DESPUÉS». Con las filas corregidas, lo que hay es:

- **tres** mediciones sobre el banco de validación real (`P77-val` P1, `P78-val-p1` P1, `P78-val` P2);
- **una** de ellas (`P78-val-p1`) es **la misma medición que `P77-val`** —mismo banco, misma
  formulación, mismas tareas de origen—, así que **no es una replicación independiente**;
- las otras dos comparten **las mismas tareas de origen** (7-11 de cada categoría) y solo cambian la
  regla de puntuación.

**En rigor hay UN banco de validación, medido dos veces de forma distinta, y las dos veces sin
efecto.** Eso sigue siendo un problema serio, pero no son «cuatro fallos independientes», y publicarlo
como si lo fueran sería inflar la evidencia igual que se infló el efecto.

## 3 · El diagnóstico más barato, ejecutado antes de construir nada (T15)

R14 prohíbe re-medir la hipótesis falsada, pero **no prohíbe analizar los datos que ya existen**. Antes
de gastar una ronda en dos bancos ciegos, se ataca la hipótesis más barata: **que el efecto sea un
artefacto del umbral de 0,60.**

### 3.1 · Las siete ganadoras están todas pegadas al umbral

| tarea | tejido | mejor célula | **margen** |
| --- | ---: | ---: | ---: |
| `X-047` | 0,7493 | 0,4948 | +0,2545 |
| `X-039` | 0,6729 | 0,5058 | +0,1671 |
| `X-075` | 0,6602 | 0,5756 | +0,0846 |
| `X-021` | 0,6484 | 0,5583 | +0,0901 |
| `X-045` | 0,6332 | 0,4970 | +0,1362 |
| `X-057` | 0,6253 | 0,5445 | +0,0808 |
| **`X-063`** | **0,6099** | **0,5923** | **+0,0176** |

**La última gana por 0,0176.** Con un juez de embeddings, eso no es una capacidad: es redondeo.

### 3.2 · Las siete usan la misma tarea de origen

| banco | tareas de origen de las ganadoras |
| --- | --- |
| P1 · 61 tareas | `c03, d03, d05, h03, k03, r03, x03, x05` |
| P2 · 76 tareas | `c03, d03, h03, m03, r03, x03` |

**Las 7 del banco de 61 y las 11 de P2 usan todas la tarea número 3** (y dos, la 5). El banco cubre
los números 1 a 6 de forma pareja —16, 18, 18, 28, 16, 26 pasos—, así que **no es un sesgo del
banco: es que solo la tarea 3 de cada categoría produce la puntuación que cruza el umbral.**

Y el banco de validación usa los números **7-11**. **Por construcción, el banco de validación no
puede reproducir el efecto**: jamás contiene una tarea número 3.

### 3.3 · La sensibilidad al umbral, que es la prueba

`python scripts/analyze-threshold-sensitivity.py`

| umbral | tejido | célula | solo tejido | solo célula | `p` |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 0,450 | 34 | **43** | 3 | 12 | 0,996 |
| 0,500 | 23 | **27** | 4 | 8 | 0,927 |
| 0,550 | 12 | 11 | 5 | 4 | 0,500 |
| 0,575 | 9 | 7 | 5 | 3 | 0,363 |
| **0,600** | **7** | **0** | **7** | **0** | **0,0078** |
| 0,625 | 6 | 0 | 6 | 0 | 0,0156 |
| 0,650 | 3 | 0 | 3 | 0 | 0,125 |
| 0,700 | 1 | 0 | 1 | 0 | 0,500 |

**El efecto existe en una ventana de 0,05 de ancho.** Bajando el umbral **0,025** —de 0,60 a 0,575— el
`p` pasa de 0,0078 a 0,363. Bajando 0,05, **la célula sola gana 43 a 34**.

**Y el «la mejor célula resuelve 0» es él mismo un artefacto del umbral:** a 0,575 las células resuelven
7 tareas de las mismas 61. No es que no puedan; es que puntúan 0,57 en vez de 0,60.

### 3.4 · El banco de validación, con la misma vara

| umbral | tejido | célula | `p` |
| ---: | ---: | ---: | ---: |
| 0,500 | 9 | **22** | 1,000 |
| 0,550 | 3 | **11** | 0,997 |
| 0,575 | 1 | **5** | 0,984 |
| 0,600 | 1 | 0 | 0,500 |

**En el banco de validación la célula sola gana en todos los umbrales por debajo de 0,60.** No hay
ventana: no hay nada que la abra.

## 4 · La hipótesis que este baseline deja viva

**H1 · artefacto de umbral y de tarea de origen.** El «efecto» son 7-11 tareas concretas cuyas
puntuaciones caen en una franja de 0,05 alrededor de un umbral elegido a mano, y cuyo margen sobre la
mejor célula baja hasta 0,0176. No es composición: es un corte.

**Esta hipótesis no se declara cierta aquí.** El baseline la hace **falsable**, que es lo que R12
exige: si es cierta, dos bancos construidos **ciegamente** desde fuentes neutrales no la reproducirán;
si es falsa, la reproducirán. Eso es exactamente la Fase 2.

## 5 · Lo que este baseline **no** hace

- **No re-mide el banco de 61 ni el de 49** (R14, R58).
- **No declara el veredicto.** El veredicto es de R75 y sale de los dos bancos ciegos, no de este
  análisis. Un artefacto demostrado en los datos viejos y un efecto que se reproduce en bancos ciegos
  son compatibles: significaría que el banco viejo estaba mal construido y el fenómeno es real.
- **No cuenta la sensibilidad al umbral como una medición nueva.** Es el **mismo** dato leído con otra
  vara, y así se publica.
