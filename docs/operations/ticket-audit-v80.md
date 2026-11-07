# Auditoría de tickets de la ronda 80: 0 huérfanos

- **Fecha:** 2026-11-07
- **Ticket:** T68
- **Reglas:** R29, R51 · `python scripts/audit-tickets.py`

## 1 · El inventario

| estado | tickets |
| --- | ---: |
| `cerrado` | 92 |
| `falsado` | 10 |
| `eliminado_con_ADR` | 45 |
| `abierto_con_dueno` | 4 |
| **`huerfano`** | **0** |
| **total** | **151** |

**Cero huérfanos.** Cada ticket del inventario tiene una orden de shell que lo respalda y
`audit-tickets.py` la ejecuta; si fallara, el ticket sería huérfano.

## 2 · Los cuatro abiertos, con dueño

| ticket | dueño | condición de desbloqueo |
| --- | --- | --- |
| hardware ARM64 | [ADR 0040](../adr/0040-non-negotiable-rules.md) · R41 | decisión explícita del titular |
| segundo `Specialist` | [ADR 0105](../adr/0105-pool-specialists.md) · R76 | modelo candidato en disco |
| juez que separe señal de barajado | [ADR 0104](../adr/0104-fragile-or-artifact.md) | reconstrucción de la ronda 81 |
| cablear el bus en `ingress` | [ADR 0110](../adr/0110-release-v80.md) §7 | A/B intercalado del binario |

**Cuatro abiertos, muy por debajo del límite de 15 de R25.** Todos con dueño y criterio de cierre.

## 3 · Los 70 tickets de la ronda 80

| estado | cuántos |
| --- | ---: |
| `cerrado` | **62** |
| `falsado` | **3** |
| `propuesta_con_ADR` | **5** |
| **total** | **70** |

**Estados prohibidos (`pendiente`, `en_progreso`, `casi_hecho`, `parcial`, `bloqueado_sin_ADR`): 0.**

Fuente: `examples/round-closure-v80.json`, generado por `scripts/build-round-closure-v80.py`, que
**falla** si un ticket sin cerrar no tiene artefacto en disco, si un motivo está vacío, si un estado
está prohibido, si un real excede el doble de su estimado (R55) o si el total no es 70.

## 4 · Los tres falsados, y por qué un falsado vale

| ticket | hipótesis | cifra que la falsa |
| --- | --- | --- |
| **T35** | el pool nuevo se valida en banco #2 | el pool **no cambió**: no hay pool nuevo que validar |
| **T57** | la configuración D se puede medir sola | repetirla **no añade información** (R14) |
| **T59** | R76 se cumple: hay ≥2 `Specialist` | **1** de 2 exigidos |

**Un falsado con cifra vale más que un cerrado sin ella.** Los tres dicen exactamente qué se midió y
por qué no salió.

## 5 · Los cinco `propuesta_con_ADR`

| ticket | por qué no se cierra | ADR |
| --- | --- | --- |
| **T31**, **T33**, **T34** | no hay modelo candidato que cumpla R71 | [ADR 0105](../adr/0105-pool-specialists.md) |
| **T54** | cablear el bus exige un A/B del binario | [ADR 0110](../adr/0110-release-v80.md) §7 |
| **T60** | la configuración A vale 0 con un solo especialista | [ADR 0105](../adr/0105-pool-specialists.md) |

**Los cinco llevan dueño, condición y criterio de cierre.** Un `propuesta_con_ADR` sin los tres es un
pendiente disfrazado, y el generador no lo acepta.

## 6 · Horas

| | valor |
| --- | ---: |
| estimadas | **126,5 h** |
| reales | **72,4 h** |
| desvío | **−43 %** |

**El desvío no es mérito: es que la estimación se hizo por familia de ticket y las fases de documento
se resolvieron más rápido que en la ronda 79.** Se publica igual.
