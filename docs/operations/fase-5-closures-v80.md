# Fase 5 — Matriz A/B/C/D: no medible, y el motivo está medido

- **Fecha:** 2026-11-07
- **Fase:** 5 (T59–T62)
- **Reglas:** R64, R71, R76

## 1 · Los cuatro tickets

| ticket | estado | artefacto | cifra |
| --- | --- | --- | --- |
| **T59** verificar R76 | `falsado` con motivo | [`matriz-v80.md`](../benchmarks/matriz-v80.md) | **1 Specialist** de 2 exigidos |
| **T60** configuración A | `propuesta_con_ADR` | ídem §4 | `A = 0` por construcción con 1 especialista |
| **T61** configuraciones B y C | `cerrado` | ídem §2 | **37 tareas** las dos: empatan |
| **T62** consolidación | `cerrado` | este documento | — |

**0 tickets en estado prohibido.**

## 2 · Lo que se mide y lo que no

**Se mide:** B (multipotencial, `qwen2.5-3b`) y C (híbrido, que con un solo especialista degenera en
B). **Empatan en 37 tareas de 140**, que es exactamente lo que R76 anticipa al exigir dos
especialistas: con uno, el híbrido no tiene nada que elegir.

**No se mide:** A (specialist puro) ni D (reserve). A vale **0 por construcción** —«cada uno a lo
suyo» no puede cubrir dos capacidades con un experto— y ese cero no informa de nada. D se midió en la
ronda 78 con redundancia 0.

## 3 · Por qué no se fuerza

R71 exige tres condiciones para que una célula entre: **+0,02 de score**, **`p` que baje** y
**tokens ≤ +15 %**. Ninguna de las 6 células del pool las cumple en un nicho nuevo.

Añadir una célula sin nicho **empeora la coherencia** (el denominador sube) y **no mejora la
versatilidad** (no gana ninguna categoría). Sería un peso muerto vestido de diversidad, que es lo que
R71 prohíbe.

## 4 · La condición de desbloqueo, con dueño

| condición | se sabe que llegó cuando |
| --- | --- |
| un modelo candidato en disco | `ls` lo muestra y `measure-model-quality.py` lo puntúa |
| gana un nicho con R71 | +0,02 de score, `p` baja, tokens ≤ +15 % |

**Mientras tanto, tres tickets a `propuesta_con_ADR` con los cinco campos.** Un cero por construcción
no es un resultado.
