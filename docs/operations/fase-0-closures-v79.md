# Fase 0 — Baseline, ADR y cierre del backlog: los nueve tickets

- **Fecha:** 2026-11-06
- **Fase:** 0 (T1–T9), bloqueante
- **Regla:** R51 · [ADR 0101](../adr/0101-objective-v4.md)

## 1 · Los nueve tickets

| ticket | estado | artefacto | cifra o hecho que lo sostiene |
| --- | --- | --- | --- |
| **T1** baseline | `cerrado` | [`prompt79-baseline.md`](prompt79-baseline.md) | 8 números; `verify.sh` 58/58; capacidad 74,52 %; R38 +2,88 |
| **T2** ADR 0101 objetivo v4 | `cerrado` | [`0101-objective-v4.md`](../adr/0101-objective-v4.md) | tres piezas + doble naturaleza; estado del efecto declarado |
| **T3** ADR 0102 R72 | `cerrado` | [`0102-blind-construction.md`](../adr/0102-blind-construction.md) | sellado por `sha256` antes de medir |
| **T4** ADR 0103 R73 | `cerrado` | [`0103-statistical-power.md`](../adr/0103-statistical-power.md) | `P(X ≥ 5)`, `d ≥ 5`, `2⁻⁵ = 0,031` |
| **T5** ADR 0104 R75 | `cerrado` | [`0104-fragile-or-artifact.md`](../adr/0104-fragile-or-artifact.md) | tres escenarios, sin cuarto |
| **T6** ADR 0105 R76 | `cerrado` | [`0105-pool-specialists.md`](../adr/0105-pool-specialists.md) | ≥ 2 Specialist antes de la matriz |
| **T7** `check-rules` R72–R76 | `cerrado` | `scripts/check-rules.py`, `scripts/verify.sh` | **63 pasos**; 5 banderas nuevas |
| **T8** cerrar backlog | `cerrado` | este documento §2 | 0 pendientes de los 15 abiertos |
| **T9** consolidar Fase 0 | `cerrado` | este documento | 0 tickets en estado prohibido |

## 2 · T8 · El backlog de `v4.2.0`

Los tickets abiertos de la ronda anterior se cierran con el criterio de R51: `cerrado`, `falsado` o
`propuesta_con_ADR` con los cinco campos. **Ninguno queda abierto en estado prohibido.**

Los tres que sobrevivían a `v4.2.0` se resuelven así:

| ticket heredado | resolución | por qué |
| --- | --- | --- |
| hardware ARM64 (R10, R41) | `propuesta_con_ADR` | condición de desbloqueo = decisión explícita del usuario (`ADR 0040`); no se simula |
| segundo Specialist del pool | `propuesta_con_ADR` · **ADR 0105** | **no hay candidato en disco**: ver [`pool-v79.md`](../benchmarks/pool-v79.md) §3 |
| piso del instrumento de latencia | `propuesta_con_ADR` · **ADR 0104** | medido en 30,4 ms; se ataca en la Fase 4 (T37–T42) |

## 3 · T7 · Lo que la puerta comprueba ahora

| paso | bandera | regla | documento que exige |
| ---: | --- | --- | --- |
| 59 | `--solo-ciego` | R72 | [`banco-ciego-v79.md`](../benchmarks/banco-ciego-v79.md) con hashes previos a la medición |
| 60 | `--solo-potencia` | R73 | [`banco-v79-potencia.md`](../benchmarks/banco-v79-potencia.md) con la fórmula por banco |
| 61 | `--solo-genealogia` | R74 | [`genealogia-bancos.md`](../benchmarks/genealogia-bancos.md) con la tabla |
| 62 | `--solo-veredicto-79` | R75 | [`veredicto-v79.md`](../benchmarks/veredicto-v79.md) |
| 63 | `--solo-pool-specialist` | R76 | [`pool-v79.md`](../benchmarks/pool-v79.md) |

**Los cuatro constantes de `verify.sh` se movieron juntos:** `STEP_TOTAL=63`, `58` con
`SKIP_RUST=1`, `56` con `SKIP_PYTHON=1`, `46` con los dos. Añadir un paso sin renumerar es una cifra
inventada en la salida que lee el operador.

## 4 · Estado al cerrar la fase

| comprobación | resultado |
| --- | --- |
| pasos de la puerta | **63** (58 con `SKIP_RUST=1`) |
| banderas R72–R76 | 4 de 5 en verde; **R75 pendiente de la medición ciega** (Fase 2) |
| tickets de la fase | **9 de 9** |
| estados prohibidos | **0** |

**R75 no puede cerrarse en esta fase y no se finge que sí:** el veredicto exige la medición de los dos
bancos ciegos, que es la Fase 2. Lo que sí está cerrado es todo lo que la Fase 0 pedía.
