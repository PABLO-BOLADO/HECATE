# Fase 0 — Auditoría: el tejido no coordina, y por eso no manifiesta

- **Fecha:** 2026-11-07
- **Fase:** 0 (T1–T10)
- **Reglas:** R0, R77, R82

## 1 · Los diez tickets

| ticket | estado | artefacto | cifra |
| --- | --- | --- | --- |
| **T1** baseline | `cerrado` | [`prompt80-baseline.md`](prompt80-baseline.md) | 8 números; 74,41 %; R38 +2,76 |
| **T2** código del tejido | `cerrado` | [`auditoria-codigo-v80.md`](auditoria-codigo-v80.md) | **5 de 5 capas ausentes** |
| **T3** literatura | `cerrado` | [`25-multi-agent-references-v80.md`](../research/25-multi-agent-references-v80.md) | 13 fuentes, 12 verificables |
| **T4** juez | `cerrado` | [`auditoria-juez-v80.md`](auditoria-juez-v80.md) | 2 de 4 ejes inmunes al umbral |
| **T5** banco | `cerrado` | [`auditoria-banco-v80.md`](auditoria-banco-v80.md) | 140 tareas, ref mediana **13 chars** |
| **T6** pool | `cerrado` | [`auditoria-pool-v80.md`](auditoria-pool-v80.md) | **1 Specialist**, coherencia 23/138 = **0,167** |
| **T7** transporte | `cerrado` | [`auditoria-transporte-v80.md`](auditoria-transporte-v80.md) | 3 de 5 capas no necesitan transporte nuevo |
| **T8** job queue | `cerrado` | [`diagnostico-jobqueue-v80.md`](diagnostico-jobqueue-v80.md) | 5 pasos, **0 segundas consultas** |
| **T9** ADR 0108 | `cerrado` | [`0108-cell-communication.md`](../adr/0108-cell-communication.md) | 5 capas con objetivo de latencia |
| **T10** ADR 0111 | `cerrado` | [`0111-superiority-by-construction.md`](../adr/0111-superiority-by-construction.md) | suma + intersticio, 4 ejes |

**0 tickets en estado prohibido.**

## 2 · El hallazgo que ordena la ronda

```bash
grep -rln 'hypothesis\|blackboard\|consensus\|state_sync' crates/core/*/src/*.rs
# (sin resultados)
```

**Cero capas de comunicación.** El «tejido» es `ingress.rs`: elige un par con
`calidad_ajustada_de` y le reenvía la petición entera. Sin segunda consulta, sin comparación, sin
revisión.

Por eso la ronda 79 midió lo que midió: **un conmutador no puede superar a su mejor destino** porque
nunca usa dos a la vez. Eso no refuta la premisa del proyecto — la deja sin ejecutar.

## 3 · Las tres cifras que se llevan a la Fase 1

| cifra | valor | de dónde |
| --- | ---: | --- |
| cómputo disponible por tarea | **138 tokens** (6 × 23) | `emergence-raw-v2.json` |
| cómputo utilizado hoy | **23 tokens** (1 célula) | ídem |
| coherencia de partida | **0,167** | cociente |

R80 marca 0,3 como «esto no es un router». **Se parte por debajo, y por construcción.**
