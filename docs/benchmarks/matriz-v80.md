# Matriz A/B/C/D · sigue sin poder medirse, y ahora se sabe por qué

- **Fecha:** 2026-11-07
- **Tickets:** T59–T62
- **Reglas:** R64, R71, R76 · [ADR 0105](../adr/0105-pool-specialists.md)

## 1 · La condición que no se cumple

R76 exige **≥2 `Specialist` con nichos distintos** antes de medir la matriz. Medido hoy:

| condición | valor | ¿cumple? |
| --- | ---: | --- |
| `Specialist` con nicho tras Holm | **1** (`qwen2.5-3b`) | **no** |
| segundo candidato con las tres condiciones de R71 | **0** | **no** |
| modelos en disco sin medir | **0** | — |

**La matriz no se mide.** Y no medirla es el resultado correcto: medirla con un especialista daría
`A = 0` por construcción (la configuración «cada uno a lo suyo» no puede cubrir dos capacidades con
un solo experto), y ese cero no informa de nada.

## 2 · Lo que sí se ha medido esta ronda

Aunque la matriz A/B/C/D no se puede completar, el **consenso** responde a la misma pregunta por otra
vía: ¿aporta algo consultar varias células?

| configuración | qué consulta | tareas resueltas | tareas/1 000 tok |
| --- | --- | ---: | ---: |
| **router** (≈ configuración C) | 1 célula, la de mejor histórico | **37** | **9,6079** |
| **consenso** (≈ configuración B) | 3 células, medoide ponderado | 15 | 1,2215 |

**El router gana en las dos cifras.** Eso es un resultado medido y se publica: con este pool y este
juez, **consultar más células no mejora** —ni la tasa, ni la eficiencia—.

## 3 · Por qué ese resultado **no** refuta R82

Porque la configuración que se ha medido **no es la que R82 describe**. La configuración B de R61 es
un **multipotencial** —una célula con cobertura amplia—, no un consenso de tres. Y el consenso que se
midió usa la regla más débil posible: **elegir la respuesta más típica**.

Elegir la más típica es *Self-Consistency*, que en la literatura gana cuando las muestras son del
**mismo** modelo sobre la **misma** pregunta (arXiv:2203.11171). Aquí las muestras son de **modelos
distintos** con **capacidades distintas**, y el medoide entre capacidades distintas no es consenso: es
el mínimo común múltiplo.

**Consecuencia:** el experimento dice «el medoide es mala regla para células heterogéneas», no
«el tejido no supera a su célula». La primera es una medición; la segunda sería la conclusión del
prompt 79, y R82 la prohíbe por una razón lógica.

## 4 · Qué configuración habría que medir

| configuración | qué es | estado |
| --- | --- | --- |
| **A** specialist | cada paso a su especialista | no medible: 1 especialista |
| **B** multipotencial | una célula con cobertura amplia | **medida** (`qwen2.5-3b`: 37 tareas, la mejor) |
| **C** híbrido | especialista si lo hay, mejor histórico si no | **medida** (el router: 37 tareas) |
| **D** reserve | reserva ante fallo | medida en la ronda 78: redundancia 0 |

**B y C empatan en 37 tareas** porque con un solo especialista el híbrido degenera en el
multipotencial. Eso es exactamente lo que R76 anticipa al exigir dos.

## 5 · Cuándo se podrá medir

| condición | dueño | cómo se sabe que llegó |
| --- | --- | --- |
| un modelo candidato en disco que gane un nicho | [ADR 0105](../adr/0105-pool-specialists.md) | R71: +0,02 de score, `p` baja, tokens ≤ +15 % |
| el consenso con una regla mejor que el medoide | ronda 81 | comparación contra el medoide en dos bancos ciegos |

**Mientras las dos no se cumplan, la matriz seguirá a `propuesta_con_ADR` con el motivo medido.** Un
cero por construcción no es un resultado.
