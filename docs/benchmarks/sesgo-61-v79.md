# El sesgo de construcción del banco de 61: no es un banco nuevo, es el de 40 con 21 pares más

- **Fecha:** 2026-11-06
- **Ticket:** T12 · Fase 1
- **Regla:** R74 · [ADR 0102](../adr/0102-blind-construction.md)
- **Reproducir:** `python scripts/analyze-bank-genealogy.py`

## 1 · La pregunta

El efecto de banda 0,60 aparece en el banco de 40 (`6/40`, `p = 0,0156`) y en el de 61
(`7/61`, `p = 0,0078`), y **desaparece en los dos bancos de validación** (`1/49`, `0/68`). Si el
banco de 61 fuera un banco nuevo, el efecto habría tenido dos oportunidades independientes de
desaparecer y no lo hizo. Si el banco de 61 **contiene** al de 40, esas no son dos oportunidades:
son la misma.

## 2 · La medición

| banco | tareas | orígenes | números de tarea |
| --- | ---: | ---: | --- |
| `composite-bank-v76.json` | 40 | 26 | 1–4 |
| `composite-bank-v77.json` | 61 | 39 | 1–6 |
| `composite-bank-v78-p1.json` | 61 | 39 | 1–6 |
| `composite-bank-v78.json` | 76 | 42 | 1–6 |
| `composite-bank-v77-val.json` | 49 | 35 | 7–11 |
| `composite-bank-v78-val.json` | 68 | 35 | 7–11 |

**Contención, medida par a par (no por `id`: los `id` colisionan entre bancos):**

| relación | pares compartidos | pares del menor | ¿contiene? |
| --- | ---: | ---: | --- |
| 40 ⊆ 61 | **40** | 40 | **sí, entero** |
| 61 ⊆ 76 | **61** | 61 | **sí, entero** |
| 49 ⊆ 68 (validación) | **48** | 49 | **sí, salvo un par** |

Y por **tareas de origen**, que es la unidad que no colisiona:

| relación | orígenes comunes | orígenes del menor |
| --- | ---: | ---: |
| v76 → v77 | 26 | 26 |
| v77 → v78 | 39 | 39 |
| **v77-val → v78-val** | **35** | **35** |

## 3 · La consecuencia, sin rodeos

**El banco de 61 contiene al de 40 entero. El banco de 76 contiene al de 61 entero. Y el banco de
validación de 68 contiene al de 49 salvo un par, con las 35 mismas tareas de origen.**

Eso significa que las cinco mediciones del proyecto no son cinco intentos independientes de
reproducir el efecto. Son **dos bancos** —el ampliado y el de validación— medidos varias veces con
más tareas cada vez:

- El «segundo intento» del ampliado (61) **incluye el primero** (40), así que confirmar en 61 no
  confirma nada que 40 no hubiera dicho ya.
- El «segundo intento» de validación (68) **incluye el primero** (49), así que el `0/68` y el `1/49`
  son la misma medida contada dos veces, no dos negativas independientes.
- Los números de tarea de los dos grupos **no se solapan**: validación usa 7–11 y el ampliado 1–6.
  Un banco de validación **no puede** contener una tarea número 3 por construcción.

## 4 · Por qué esto no invalida las cifras publicadas, pero sí su lectura

Las cifras son correctas: `7/61` con `p = 0,0078` es lo que da el test. Lo que no se sostiene es
leerlas como **replicaciones**. R74 existe por esto: un banco que crece no es un banco que se
replica, y hasta esta ronda nadie había comprobado la contención.

**La cuenta honesta, antes de esta ronda: cero replicaciones independientes en el repositorio.**

Esa es la razón de R72. No basta con construir otro banco: hay que construirlo **desde una fuente que
no contenga nada de los anteriores**, y sellarlo antes de mirar el resultado. Los dos bancos ciegos
de la Fase 2 se construyen sobre `examples/blind/temas-a.json` y `temas-b.json`, con **cero tareas de
origen compartidas** con `judge-tasks.json` y **cero compartidas entre sí**.
