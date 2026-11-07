# ADR 0110 — Decisión de release de la ronda 80: `v4.3.0`

- **Fecha:** 2026-11-07
- **Estado:** aceptado
- **Reglas:** R28, R38, R51, R82 · relacionado con [ADR 0108](0108-cell-communication.md),
  [ADR 0109](0109-holistic-intelligence.md), [ADR 0111](0111-superiority-by-construction.md)

## 1 · La decisión

**Se publica `v4.3.0`.** El criterio del enunciado es explícito:

| condición | ¿se cumple? |
| --- | --- |
| las **5 capas** de comunicación implementadas | **sí**: `cellbus.rs`, 20 tests, 5/5 con latencia medida |
| los **4 ejes** medidos **con cifra** | **sí**: `examples/holistic-v80.json` |
| `v4.3.0` **independientemente del nivel** de manifestación | **sí**: la superioridad es por construcción |

**Las dos condiciones se cumplen.** La versión es `v4.3.0` y no un parche.

## 2 · Por qué el nivel de manifestación no cambia la versión

R82 lo dice y este ADR lo aplica: **el tejido es superior por construcción** —suma más intersticio— y
lo que cambia ronda a ronda es **cuánto de esa superioridad se manifiesta**. Un release que exige
`manifiesta` en los cuatro ejes para subir de versión menor estaría pidiendo que la ingeniería
estuviera terminada antes de poder publicar el primer paso.

**Lo que sí exige el release es que cada eje tenga cifra y que cada uno que no manifieste tenga
cuello.** Eso está:

| eje | nivel | cuello |
| --- | --- | --- |
| capacidad | `manifiesta parcial` | **juez** |
| cobertura | `no manifiesta` | **coordinación** |
| coherencia | **`manifiesta`** | — |
| versatilidad | `no manifiesta` | **pool** |

## 3 · Las cinco cifras que sostienen la decisión

| # | cifra | valor |
| --- | --- | --- |
| 1 | capas de comunicación con latencia medida | **5 de 5**, entre 6,80 µs y 266,50 µs |
| 2 | coherencia | **0,5000** (router: 0,1667) |
| 3 | capacidad en bancos ciegos | **3/50** y **1/59**, célula 0, `p = 0,125` y `0,500` |
| 4 | capacidad 74,41 % · R38 | **+2,76** contra `v4.1.0` con los mismos umbrales → cumple |
| 5 | tickets | **70 en estado válido**, 0 prohibidos |

## 4 · Lo que el release **no** dice

- **No dice que el tejido supere a su mejor célula en la métrica del prompt 79.** Eso se midió y no
  se reproduce; sigue publicado en el [ADR 0104](0104-fragile-or-artifact.md).
- **No dice que el bus esté activo en `ingress`.** Está implementado, probado y medido; el camino HTTP
  sigue siendo el router. Se declara en
  [`integracion-tejido-v80.md`](../benchmarks/integracion-tejido-v80.md).
- **No dice que el eje de capacidad manifieste.** Manifiesta **parcialmente**, y el cuello es el juez.

## 5 · Lo que entra en el release

| pieza | estado |
| --- | --- |
| `cellbus.rs` con las 5 capas y coherencia calculable | nuevo, 20 tests |
| `measure-holistic-intelligence.py` con los 4 ejes | nuevo |
| `holistic-v80.json` y `cellbus-latencia.json` | artefactos nuevos |
| **R77–R82** en `check-rules.py` con bandera propia cada una | 6 reglas nuevas |
| `verify.sh` **63 → 69 pasos** | 6 pasos nuevos |
| 7 auditorías, 8 informes de benchmark, 4 ADR | documentos nuevos |
| paper v4 con los cuatro ejes y R82 | revisado |

## 6 · Lo que NO entra, y por qué

| cosa | por qué no |
| --- | --- |
| cablear el consenso en `ingress` | exige A/B intercalado del binario; va a la ronda 81 |
| un segundo `Specialist` | no hay modelo candidato en disco (ADR 0105) |
| cambiar el juez | es la condición de reapertura del ADR 0104 y merece su propio banco ciego |
| un banco ciego nuevo | R72 prohíbe sellarlo después de conocer estos resultados |

## 7 · El plan de la ronda 81, con prioridad

1. **Juez con verificación por pasos** — desbloquea capacidad y cobertura.
2. **Agregación por verificación** en vez de medoide — desbloquea cobertura y versatilidad.
3. **`CellBus` en `ingress` con A/B intercalado** — lleva la coherencia al binario.
4. **Segundo `Specialist`** — cuando haya candidato; desbloquea versatilidad y la matriz A/B/C/D.

## Verificación

| qué | cómo |
| --- | --- |
| versión | `check_versions.py` → 4.3.0 en los cinco sitios |
| capacidad y R38 | `compute-capacity.py --quiet` y `check-capacity-delta.py --json` |
| tickets | `audit-tickets.py` → 0 huérfanos; `--solo-cierre` sobre 70 |
| puerta | `bash scripts/verify.sh` → 69/69 |
| posición | `tag-release.sh` tras el push, con `origin/main == HEAD` |
