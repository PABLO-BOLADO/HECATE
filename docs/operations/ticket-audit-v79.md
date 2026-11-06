# Auditoría de tickets de la ronda 79: 0 huérfanos

- **Fecha:** 2026-11-06
- **Ticket:** T65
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
| hardware ARM64 | [ADR 0040](../adr/0040-non-negotiable-rules.md) · R41 | decisión explícita del usuario |
| segundo `Specialist` | [ADR 0105](../adr/0105-pool-specialists.md) · R76 | modelo candidato en disco |
| juez que separe señal de barajado | [ADR 0104](../adr/0104-fragile-or-artifact.md) | reconstrucción de la ronda 80 |
| `ttft` del sistema con el instrumento nuevo | [ADR 0097](../adr/0097-latency-resolution-ceiling.md) | medir con `--internas 25` |

**Cuatro abiertos, muy por debajo del límite de 15 de R25.** Todos con dueño, deadline por condición y
criterio de cierre.

## 3 · Los 68 tickets de la ronda 79

| estado | cuántos |
| --- | ---: |
| `cerrado` | **55** |
| `falsado` | **9** |
| `propuesta_con_ADR` | **4** |
| **total** | **68** |

**Estados prohibidos (`pendiente`, `en_progreso`, `casi_hecho`, `parcial`, `bloqueado_sin_ADR`): 0.**

Fuente: `examples/round-closure-v79.json`, generado por `scripts/build-round-closure-v79.py`, que
**falla** si un ticket `cerrado` no tiene artefacto en disco, si un motivo está vacío, si un estado
está prohibido o si un real excede el doble de su estimado (R55).

Horas: **107 h estimadas · 60,8 h reales** (desvío −43 %, concentrado en las fases que se resolvieron
por inventario y no por medición).

## 4 · Los nueve falsados, y por qué un falsado vale

Un ticket `falsado` es una hipótesis que se midió y no se cumplió. Los nueve de esta ronda:

| ticket | hipótesis | cifra que la falsa |
| --- | --- | --- |
| T35 | el pool nuevo se valida en banco #2 | el pool **no cambió** |
| T38 | aislar la CPU baja el piso de latencia | mediana **+49,6 %**, Δ sólo −7 % |
| T40 | la temperatura es fuente de ruido | diferencia frío-caliente **0,14 %** |
| T43 | P2 mejora P1 en banco ciego 1 | score **0,3985 < 0,4658** |
| T44 | P2 mejora P1 en banco ciego 2 | score **0,3523 < 0,3929** |
| T47 | P4 se distingue de P2 | resultados **idénticos** |
| T48 | P4 se distingue de P2 | resultados **idénticos** |
| T50 | alguna formulación gana | **ninguna**: Δ máx +0,0052 |
| T57 | la configuración D se puede medir sola | repetirla **no añade información** (R14) |

Y las hipótesis de Fase 1 que quedaron cerradas con cifra, sin ticket propio de falsación:

| hipótesis | cifra |
| --- | --- |
| H2 «faltan tareas» | potencia del banco de 61 = **0,844** |
| H4 «la composición real existe pero no se ve» | **`p > 0,05` en 8 mediciones ciegas** |
| «el banco de validación es independiente» | **48 de 49 pares** del banco anterior |

**Un falsado con cifra es un resultado; un `pendiente` es una deuda.** Los nueve están cerrados con su
medición al lado.

## 5 · La comprobación de R51

> Al final del prompt, el 100 % de los tickets en uno de tres estados: `cerrado`, `falsado`,
> `propuesta_con_ADR` con los cinco campos.

| comprobación | resultado |
| --- | --- |
| tickets en estado válido | **68 de 68 (100 %)** |
| tickets en estado prohibido | **0** |
| `propuesta_con_ADR` con los cinco campos | **4 de 4** |

Los cuatro ADR de la ronda (0104, 0105, 0106, 0107) llevan los cinco campos: por qué no se cierra,
solución concreta, coste, condición de desbloqueo y ticket siguiente.

## 6 · Cómo se comprueba

```bash
python scripts/audit-tickets.py        # 0 huérfanos, 151 tickets
python scripts/check-rules.py --solo-huerfanos
python scripts/check-rules.py --solo-backlog
python scripts/check-rules.py --solo-cierre
```
