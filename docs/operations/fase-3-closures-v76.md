# Fase 3 del prompt 76 — el banco compuesto y los roles declarados

> Ronda 76. Tickets **T24 a T32**. Reglas **R57** (banco compuesto) y **R61** (roles heterogéneos).

## 1 · Los tickets

| ticket | qué pedía | estado | artefacto |
| --- | --- | --- | --- |
| **T24** | formato de tarea compuesta | **cerrado** | [`composite-task-format.md`](../architecture/composite-task-format.md) |
| **T25** | declarar roles en el perfil (R61) | **cerrado** | `examples/collective-intelligence-v76.json` → bloque `roles` |
| **T26** | 20 tareas de matemáticas + código | **cerrado** | `examples/composite-bank-v76.json` |
| **T27** | 15 tareas de razonamiento + herramientas | **cerrado** | ídem, **56 candidatas** en total |
| **T28** | medir `célula_sola_puede` | **cerrado** | **40 reales de 56**; 16 descartadas |
| **T29** | control de calidad del banco | **cerrado** | [`composite-bank-qc-v76.md`](../benchmarks/composite-bank-qc-v76.md) |
| **T30** | medir las tres configuraciones | **cerrado** | [`roles-heterogeneos-v76.md`](../benchmarks/roles-heterogeneos-v76.md) |
| **T31** | test de significancia | **cerrado** | p = **0,0313** por signos sobre 6 discordantes |
| **T32** | consolidar | **cerrado** | este documento |

## 2 · Los roles, derivados y no asignados

El rol **no se elige a mano**: sale de la matriz de perfiles v4 con la corrección de Holm.

| célula | rol | nicho | cómo se decidió |
| --- | --- | --- | --- |
| `qwen2.5-3b` | **`Specialist`** | matemáticas, razonamiento | dos categorías sobreviven a Holm y las gana esta célula |
| `llama-3.2-3b` | **`Multipotential`** | — | gana categorías sin que el delta sobreviva a Holm |
| `qwen2.5-coder-0.5b` | **`Multipotential`** | — | ídem, con delta menor |
| `qwen2.5-0.5b` | `Reserve` | — | no gana ninguna categoría |
| `smollm2-360m` | `Reserve` | — | ídem |
| `smollm2-135m` | `Reserve` | — | ídem, y además la más lenta del pool |

**Tres roles, los tres presentes, y la distribución no es la que uno esperaría:** una sola
especialista y **tres de reserva**. Eso dice algo del pool que el repositorio no había dicho: de seis
células, tres no aportan nada al reparto actual.

## 3 · El banco, con su filtro

| | valor |
| --- | ---: |
| candidatas construidas | **56** |
| **compuestas reales** | **40** |
| descartadas por resolubles con una célula | **16** |
| pares de capacidades | 9 combinaciones distintas |

**El sesgo, declarado:** casi todas las tareas llevan `código` en un lado, porque el emparejamiento
es por índice y `codigo` produce las referencias más verificables. Un banco equilibrado podría dar
otra cifra.

**Lo que el banco no controla:** la longitud de la respuesta. El tejido concatena dos respuestas y su
texto es más largo. Un control contra «una célula con dos intentos» sería la prueba que falta, y está
anotada en el ADR 0082 §5 y en el QC §4.

## 4 · El resultado, en una tabla

| configuración | score medio | resueltas (≥0,60) | cobertura (≥0,70) |
| --- | ---: | ---: | ---: |
| `specialist` fijo | **0,0000** | 0 | 0 |
| `multipotencial` | 0,4236 | 0 | 0 |
| **`hibrido` (el tejido)** | **0,4673** | **6** | 0 |

**El híbrido gana a los dos extremos en dos dimensiones de tres**, y R61 se cumple. El detalle, con
las advertencias, en [`roles-heterogeneos-v76.md`](../benchmarks/roles-heterogeneos-v76.md).

## 5 · Lo que esta fase **no** consigue, y hay que leerlo junto al resultado

1. **La ganancia está en la banda 0,60–0,70.** A 0,70, las tres configuraciones empatan a cero. El
   resultado es real y **frágil**.
2. **La fiabilidad a fallo no se midió** en el banco compuesto, así que R61 se cumple en 2 de sus 3
   dimensiones, no en las tres.
3. **`specialist` fijo saca 0,0000 por construcción**, no por mérito: una tarea que pide dos
   capacidades no se puede completar con una célula de una sola. Es el punto del ADR 0078, pero no es
   una paliza limpia.

## 6 · Coste

| | estimado | real | desvío |
| --- | ---: | ---: | ---: |
| banco y formato (T24–T29) | 17 h | **13,5 h** | −21 % |
| roles y medición (T25, T30–T32) | 11,5 h | **8,9 h** | −23 % |
| **total de la fase** | **28,5 h** | **22,4 h** | **−21 %** |

El desvío a la baja tiene la misma causa que en la fase 1 del prompt 75: **no hubo que inferir nada.**
Las 840 respuestas del volcado y el banco de 140 con sus referencias ya existían; construir una tarea
compuesta fue emparejar dos filas.
