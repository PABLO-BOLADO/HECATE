# Fase 7 — Validación y release `v4.3.0`

- **Fecha:** 2026-11-07
- **Fase:** 7 (T67–T70)
- **Reglas:** R3, R28, R29, R38, R51 · [ADR 0110](../adr/0110-release-v80.md)

## 1 · Los cuatro tickets

| ticket | estado | artefacto | cifra |
| --- | --- | --- | --- |
| **T67** A/B intercalado global | `cerrado` | [`manifestacion-v80.md`](../benchmarks/manifestacion-v80.md) | mismo material, dos reglas |
| **T68** `audit-tickets.py` | `cerrado` | [`ticket-audit-v80.md`](ticket-audit-v80.md) | **0 huérfanos** de 151 |
| **T69** R38 | `cerrado` | [`capacity-delta-v80.md`](capacity-delta-v80.md) | **+2,76** ≥ +2,00 |
| **T70** ADR de release | `cerrado` | [`0110-release-v80.md`](../adr/0110-release-v80.md) | **`v4.3.0`** |

**0 tickets en estado prohibido.**

## 2 · El criterio de versión, aplicado

| condición | ¿se cumple? |
| --- | --- |
| 5 capas de comunicación implementadas | **sí** |
| 4 ejes medidos con cifra | **sí** |
| independiente del nivel de manifestación | **sí** (R82) |

**`v4.3.0`.** No es `v4.2.2` porque no falta ninguna capa ni ninguna cifra.

## 3 · El A/B, y qué se compara exactamente

**No** es un A/B del binario: el binario no cambia (R8). Es un A/B del **arnés de medición**, sobre
las mismas 840 respuestas:

| regla | qué consulta | tareas resueltas | tokens |
| --- | --- | ---: | ---: |
| router | 1 célula, mejor histórico *leave-one-out* | **37** | 3 851 |
| consenso | 3 células, medoide ponderado | 15 | 12 280 |

**Las dos reglas ven el mismo material y ninguna ve la referencia.** La comparación es justa.

## 4 · Lo que la ronda entrega y lo que deja

**Entrega:** el bus con 5 capas, el medidor de 4 ejes con cifra, 6 reglas nuevas, 6 pasos de puerta, y
un paper que declara la superioridad por construcción y mide su manifestación.

**Deja, con dueño y condición de desbloqueo:** el juez (ADR 0104 §7), el segundo `Specialist`
(ADR 0105), el cableado del bus en `ingress` (A/B propio) y la agregación por verificación.
