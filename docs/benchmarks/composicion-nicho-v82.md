# Composición por nicho · T48 · el ataque que degeneró en el router

> **Resultado: `artefacto`.** La regla que se midió da `solo_router = 0` en el banco grande, y esa es
> **la firma del oráculo**: una regla que nunca pierde contra el router no compite con él, **es** él.
> El artefacto está en `examples/composicion-v82.json`.

## 1 · El ataque

La regla de la fase 3 —voto plano— consulta las tres células de mejor nota y elige la respuesta más
repetida. El ataque pedía algo distinto: **preguntar primero al `Specialist` del nicho**.

| regla | qué hace |
| --- | --- |
| **A · voto plano** | las tres células, gana la respuesta más repetida |
| **B · nicho** | si la categoría tiene `Specialist` en el pool, se usa **su** respuesta; si no, voto plano |

Los tres valores que hacen comparable la medida son **los mismos que en la fase 3**: el pool
(`examples/pool-v81.json`), las tres consultadas y el umbral `0,70`.

## 2 · El resultado

| banco | A · voto plano | B · nicho | delta | ¿firma de oráculo? |
| --- | ---: | ---: | ---: | --- |
| ciego 1 (80) | **0,4444** (4 / 5) | **1,0000** (1 / 0) | +0,5556 | **sí** |
| ciego 2 (60) | **0,5714** (8 / 6) | **0,5714** (8 / 6) | 0,0000 | no |

**A reproduce exactamente la cifra de la fase 3** —0,4444 y 0,5714—, que es la comprobación de que la
regla base no se tocó al añadir el ataque.

**B da 1,0000 en el banco grande con `solo_router = 0`.** Una regla de tejido que **nunca** pierde
contra el router en 80 tareas no es una buena regla: es la misma regla.

## 3 · Por qué degenera

El pool tiene dos `Specialist` con nicho, y sus nichos son:

| Specialist | nichos | nota global |
| --- | --- | ---: |
| `llama-3.2-3b` | `codigo`, `matematicas` | **0,727** ← la mejor del pool |
| `qwen2.5-3b` | `conocimiento` | 0,6404 |

**El router elige la célula de mejor nota global, o sea `llama-3.2-3b`.** Y el nicho de `codigo` y
`matematicas` es **la misma célula**. Así que en esas dos categorías —40 de las 80 tareas del banco
grande— «componer por nicho» y «seguir al router» producen **la misma respuesta**, y por construcción
el tejido no puede perder.

En el banco 2 el especialista de `conocimiento` (`qwen2.5-3b`) **no** es el mejor global, así que ahí
sí compite… y **no cambia la cifra**: 8 / 6 antes y después.

> **El `solo_router = 0` no es una mejora: es el detector de que el ataque no era un ataque.**

## 4 · La lección, que ya estaba escrita en el paper

§5.1(a) del [borrador del paper](../../paper/hecate-v4.4.0-draft.md) documenta el mismo error en la
ronda 81: un script que elegía con la nota del juez sobre la misma tarea daba `6 ganadas / 0 perdidas`
y la firma era `solo_router = 0`, «imposible en un banco real, y exactamente lo que produce una
selección que ve la respuesta».

**Aquí no había oráculo: había identidad.** El efecto es el mismo y la guarda es la misma. El script
**detecta** la firma y cambia el desenlace a `artefacto` en vez de publicar 1,0000 como si fuera una
mejora:

```python
cifras[clave]["sospecha_oraculo"] = (
    cifras[clave]["solo_router"] == 0 and cifras[clave]["solo_tejido"] > 0
)
```

**Esa guarda es el resultado más útil del ticket.** Sin ella, la ronda habría publicado un +0,5556 que
no existe.

## 5 · Qué haría falta para que el ataque fuera real

Un `Specialist` cuyo nicho **no** sea el de la célula de mejor nota global. Es decir: un pool con
células **peores en general y mejores en algo**. Con el pool actual, la composición por nicho no tiene
nada que componer.

El diagnóstico completo del cuello, con los cuatro candidatos descartados, está en
[`cuello-capacidad-v82.md`](../operations/cuello-capacidad-v82.md) §3.

## 6 · Cómo se comprueba

```bash
.venv/Scripts/python.exe scripts/measure-composicion-v82.py
```

Salida esperada: `A 0.4444 -> B 1.0000` en el banco 1 y `desenlace: artefacto`.

## 7 · Lo que este documento no hace

- **No oculta el 1,0000.** Lo publica y explica por qué no vale.
- **No declara que la composición por nicho sea inútil** en general. Declara que **con este pool** no
  se distingue del router.
- **No mueve el umbral** para que el ataque parezca mejor.
