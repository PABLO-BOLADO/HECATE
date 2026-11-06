# ADR 0099 · No se añade ningún especialista, y la razón está medida

- **Estado:** aceptado, **vinculante**
- **Fecha:** 2026-11-06
- **Cumple:** R71, y el cierre del ticket `V77-3`

## 1 · La decisión

**No se añade ninguna célula al pool en esta ronda.** No es que no se haya buscado: se han evaluado
**veinte** sustituciones sobre las **cuatro** categorías sin nicho y **las veinte empeoran el
`score` del tejido**.

| condición | umbral | mejor candidata | veredicto |
| --- | --- | ---: | --- |
| **A** · Δ `score` | ≥ +0,02 | **−0,0007** | **no cumple ninguna** |
| **B** · Δ `p` | estrictamente menor | 1,0000 → 1,0000 | no cumple ninguna |
| **C** · Δ tokens | ≤ +15 % | +0,11 % | la cumple 16 de 20, **irrelevante sin A y B** |

La mejor candidata (`codigo` → `qwen2.5-coder-0.5b`) mejora en −0,0007, un efecto **veintiocho veces
menor** que el umbral y del mismo orden que el ruido del juez. No es una mejora pequeña: **es una no
mejora**.

## 2 · Por qué el pool no da más, medido

| | valor |
| --- | ---: |
| células | 6 |
| especialistas (ganan + Holm) | **1** (`qwen2.5-3b`, nichos: matemáticas, razonamiento) |
| categorías con nicho | 3 de 7 |
| cobertura del pool | **42 de 140 = 30,00 %** |

**Sustituir al ganador de una categoría por otra de las seis células empeora siempre.** Eso no es un
defecto del criterio: es el tamaño del pool. Para mover la configuración A haría falta un **modelo
que no está en la máquina**, y eso es hardware y descarga, no código.

## 3 · El hallazgo que sí importa: un punto único de fallo

La fiabilidad a fallo —tercera dimensión de R64, aproximada hasta hoy— medida retirando una célula:

| retirada | cobertura | tareas que se pierden |
| --- | ---: | ---: |
| `qwen2.5-0.5b` | 0,3000 | 0 |
| `qwen2.5-coder-0.5b` | 0,3000 | 0 |
| `smollm2-360m` | 0,3000 | 0 |
| `smollm2-135m` | 0,2929 | 1 |
| `llama-3.2-3b` | 0,2857 | 2 |
| **`qwen2.5-3b`** | **0,1071** | **27 (19,29 %)** |

**Tres células se pueden retirar sin perder ni una tarea; retirar `qwen2.5-3b` hunde la cobertura del
30,00 % al 10,71 %.**

Y el mismo especialista que hace falta para que A valga algo **es el punto único de fallo**. Ese doble
papel es un riesgo del sistema y se publica como tal, no como nota al pie.

**La redundancia del pool (mediana 0,2964) parece alta y es engañosa:** lo es porque la cola no
aporta cobertura. La redundancia del especialista es **0**.

## 4 · Lo que este ADR prohíbe, y lo que no

**Prohíbe:**

- **Añadir una célula que no cumpla las tres condiciones**, aunque «el pool esté desequilibrado».
  Está desequilibrado, y está medido: añadir de las seis empeora.
- **Subir el umbral de +0,02 hacia abajo para que alguna entre.** Es R46 al revés.
- **Contar como especialista una célula con margen < 0,10.** Ruido con nombre.
- **Declarar que el tejido «no funciona» porque A valga 0.** A vale 0 por el tamaño del pool.

**No prohíbe:**

- **Añadir un modelo nuevo cuando haya hardware.** Este ADR cierra la puerta a reordenar las seis
  células, no a crecer el pool con modelos que hoy no están.
- **Reabrir el ticket con un criterio distinto.** Se reabre con un modelo concreto y las tres
  condiciones vueltas a medir.

## 5 · El ticket `V77-3` queda cerrado

El criterio de cierre era «la comparación A/C informa (A deja de ser 0)». **No se cumple** y no se
puede cumplir con este pool: se cierra **falsado con la medición**, que es lo que R8 exige, y el
análisis del pool queda publicado con sus cifras.

## Verificación

`python scripts/check-rules.py --solo-especialistas`, paso 58 de `verify.sh`: al no haberse añadido
ninguna célula, exige que el **análisis del pool** esté publicado con sus cifras, y está
([`especialistas-v78.md`](../benchmarks/especialistas-v78.md)).
