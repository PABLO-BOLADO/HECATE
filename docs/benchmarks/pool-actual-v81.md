# El pool actual · dos `Specialist` con nichos distintos

> **Cifra:** **2** `Specialist` — `llama-3.2-3b` en **matemáticas** y **código**, y `qwen2.5-3b` en
> **conocimiento**.
>
> Fuente: `examples/pool-v81.json` · [ADR 0114](../../adr/0114-pool-two-specialists.md) (R85).

## 1 · Qué es un `Specialist` aquí

Una célula que **gana al menos un nicho** frente a todas las demás, medido con R71 en este banco y
con este juez. No es «la que mejor nota media tiene»: es la que **no tiene sustituto en algo**.

| célula | nicho | nota en su nicho | nota global |
| --- | --- | ---: | ---: |
| `llama-3.2-3b` | **matemáticas** | 0,7877 | **0,7270** |
| `llama-3.2-3b` | **código** | 0,7324 | 0,7270 |
| `qwen2.5-3b` | **conocimiento** | 0,6300 | 0,6404 |

## 2 · Las seis células, ordenadas

| célula | nota media |
| --- | ---: |
| `llama-3.2-3b` | **0,7270** |
| `qwen2.5-3b` | 0,6404 |
| `qwen2.5-0.5b` | 0,6159 |
| `qwen2.5-coder-0.5b` | 0,5505 |
| `smollm2-360m` | 0,5160 |
| `smollm2-135m` | 0,3523 |

## 3 · Lo que reveló el juez de tres componentes

Con el juez de **una** componente, el perfil del pool mostraba **un solo** `Specialist`: la nota
media aplastaba los nichos y `qwen2.5-3b` no se distinguía.

Con el de **tres** (corrección 40 %, razonamiento 40 %, calibración 20 %), `qwen2.5-3b` gana
**conocimiento** con 0,63 y entra. **El pool pasó de 1 a 2 sin cambiar de modelos.**

Ese es el argumento de R84 en una línea: un juez que no distingue **acuerdo** de **corrección** no
solo mide mal, **oculta estructura**. Lo que no se ve, no se puede usar.

## 4 · Un error de script que también ocultó un nicho

La primera versión de `measure-specialist-v81.py` filtraba los candidatos a `{candidato,
mejor_previo}` antes de buscar nichos. Con ese filtro, `qwen2.5-3b` no existía y el pool salía con
**1**. Se descubrió leyendo el detalle por categoría, no el total.

Corregido: **toda célula que gane ≥1 nicho es `Specialist`**. El filtro era una optimización que
cambiaba la respuesta.

## 5 · El cuello, que sigue en pie

Ganar nichos **no es ganar categorías**. El eje de versatilidad mide cuántas de las **2 categorías
exigidas** supera el tejido a la mejor célula, y la cifra es **0 de 2**:

| categoría | tejido | mejor célula | ¿gana? |
| --- | ---: | ---: | --- |
| matemáticas | 0,6916 | **0,7788** | no |
| código | 0,6364 | **0,7346** | no |
| conocimiento | 0,6050 | **0,6280** | no |
| creatividad | 0,3508 | **0,3579** | no |
| razonamiento | 0,5314 | **0,5650** | no |
| depuración | **0,6298** | 0,6109 | **sí** (pero no es de las exigidas) |
| uso de herramientas | 0,5881 | **0,6488** | no |

**El tejido gana 1 de 7 y ninguna de las 2 exigidas.** El pool tiene dos `Specialist` y el tejido no
los aprovecha: consulta tres células y elige por acuerdo, que es agregación, no composición.

## 6 · Cómo se reproduce

```bash
.venv/Scripts/python.exe scripts/measure-specialist-v81.py
jq '.especialistas' examples/pool-v81.json
```

`HC_SPECIALISTS` permite otro modelo; R71 exige **delta ≥ 0,02**, **p ≤ 0,05** y **tokens ≤ 1,5×**
las tres condiciones a la vez. Con dos de tres no entra.
