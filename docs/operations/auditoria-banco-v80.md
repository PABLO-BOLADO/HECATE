# Auditoría del banco · qué hay y qué falta para medir los cuatro ejes

- **Fecha:** 2026-11-07
- **Ticket:** T5
- **Reglas:** R57, R72, R78–R81

## 1 · Los bancos que existen, con su forma

| banco | tareas | categorías | campos | origen |
| --- | ---: | ---: | --- | --- |
| `judge-tasks.json` | **140** | 7 × 20 | `categoria`, `herramienta`, `id`, `keywords`, `prompt`, `referencia` | original |
| `composite-bank-v76.json` | 40 | — | `requires`, `célula_sola_puede` | construido |
| `composite-bank-v77.json` | 61 | — | ídem | construido (contiene al de 40) |
| `composite-bank-v78-p1.json` | 61 | — | ídem | reconstrucción P1 |
| `banco-ciego-1-v79.json` | 98 → **50 reales** | 7 | `requires`, `célula_sola_puede`, `tarea_de_origen` | **ciego, sellado** |
| `banco-ciego-2-v79.json` | 98 → **59 reales** | 7 | ídem | **ciego, sellado** |

**Referencia mediana: 13 caracteres.** Eso importa para el juez (§3 de
[`auditoria-juez-v80.md`](auditoria-juez-v80.md)): una referencia de 13 caracteres hace que el coseno
sea muy sensible a cualquier sinónimo.

## 2 · Cobertura por eje: qué se puede medir **hoy** y qué no

| eje | ¿hay datos? | qué falta |
| --- | --- | --- |
| **capacidad** | **sí**: los dos bancos ciegos con `célula_sola_puede` | las 5 muestras por célula que R79 exige |
| **cobertura/coste** | **sí**: 840 respuestas con `tokens` y `ms` | nada: el cociente se calcula de lo medido |
| **coherencia** | **parcial**: se sabe cuántos tokens gastó **la célula elegida**; no se registra cuántas se consultaron | el contador de células consultadas por tarea, que introduce la capa de comunicación |
| **versatilidad** | **sí**: 7 categorías y 6 formatos en `judge-tasks.json` | nada |

**Dos ejes completos, uno parcial, uno completo.** El parcial es justo el que mide si el tejido
aprovecha su tamaño — y para completarlo hace falta **la pieza que esta ronda construye**.

## 3 · El defecto del banco que la ronda 79 descubrió, y que se hereda corregido

Los siete bancos anteriores eran **superconjuntos unos de otros** (`40 ⊆ 61 ⊆ 76`, `49 ⊆ 68`). Los dos
bancos ciegos de la ronda 79 son la única réplica independiente que existe.

**Esta ronda no construye bancos nuevos.** Motivo: R58 prohíbe re-medir la tesis falsada, y R72
prohíbe sellar un banco **después** de conocer los resultados de esta ronda. Los dos bancos ciegos de
la ronda 79 se sellaron antes de medir y se reutilizan **con los mismos hashes**:

| banco | `sha256` | tareas reales |
| --- | --- | ---: |
| `banco-ciego-1-v79.json` | `69c880a4…` | 50 |
| `banco-ciego-2-v79.json` | `32330d9a…` | 59 |

**Consecuencia honesta:** los cuatro ejes se miden sobre el **mismo material** que dio `p = 0,125` y
`p = 0,500`. Si un eje manifiesta, manifiesta sobre ese material. No se puede decir que «el banco
nuevo encontró el efecto» porque **no hay banco nuevo**, y eso es deliberado.

## 4 · El formato que falta para medir coherencia

Para `cómputo_utilizado / cómputo_disponible` hace falta saber, por tarea:

1. cuántas células se **consultaron** (no cuántas existen);
2. cuántos tokens gastó cada una;
3. cuántos tokens habría costado consultar a todas.

Los dos primeros los produce la capa de consenso que se construye en la Fase 1. El tercero se calcula:
`N_células × tokens_medios`. **Sin la capa 4 no hay eje de coherencia**, y por eso la Fase 1 va antes
que la Fase 3.
