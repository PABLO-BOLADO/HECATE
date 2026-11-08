# ADR 0127 · La agregación compone o no es agregación, y el tejido consulta tres y usa una

- **Estado**: aceptado, **vinculante**
- **Fecha**: 2026-11-08
- **Reglas**: R42, R49, R82, R95
- **Medido por**: `docs/benchmarks/agregacion-v83.md`
- **Ticket**: T4 de la ronda 83

## 1 · El hecho, medido

Cinco políticas de agregación, **el mismo juez de tres componentes**, **los mismos dos bancos ciegos**,
las **840 respuestas ya volcadas** en `examples/emergence-raw-v2.json`. Ninguna llamada a ningún modelo.

| política | ciego-1 resueltas | tokens | cobertura | ciego-2 resueltas | tokens | cobertura |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `router` (1 generación) | 42 | 3 214 | **13,0678** | 15 | 2 572 | **5,8320** |
| `seleccion` (la de hoy) | 41 | 7 461 | 5,4952 | 17 | 5 598 | 3,0368 |
| `rango_ponderado` 1/0,6/0,6 | 42 | 7 461 | 5,6293 | 15 | 5 598 | 2,6795 |
| `competencia` (nota global) | 42 | 7 461 | 5,6293 | 15 | 5 598 | 2,6795 |
| `adaptativa` (consulta condicional) | 42 | 5 422 | 7,7462 | 15 | 4 688 | 3,1997 |

**Contribuciones que sobreviven en la respuesta final: 1 en las cinco políticas.**

## 2 · Los tres hechos y su lectura

1. **Ninguna política bate al router en cobertura.** La mejor, `adaptativa`, alcanza **0,59×** y
   **0,55×** la cobertura del router.
2. **Todas pagan entre 1,69× y 2,32× los tokens** del router por entre **−1** y **+2** tareas resueltas.
3. **Sobrevive una contribución de tres consultadas, siempre.**

El hecho 3 es la causa de los hechos 1 y 2. **No hay un segundo bug.** Consultar tres células y
quedarse con una es pagar tres generaciones por el valor de una; la cobertura lo refleja sin remedio,
porque el denominador son los tokens y los tokens se gastaron.

**Los votos ponderados no cambian nada** (1,0000 → 1,0000 en contribuciones, cobertura 5,6293 frente
a 5,4952) porque **ponderar una respuesta no la fusiona**: se sigue emitiendo el texto de una célula.

## 3 · La regla

**R95 · Una agregación compone si y sólo si el contenido de al menos dos respuestas sobrevive en la
final.** Métodos que componen:

| método | cómo sobrevive más de una | coste |
| --- | --- | --- |
| fusión de pasos | se concatenan los pasos intermedios de las células y se elige el camino | **+1 generación** de síntesis |
| consenso iterativo | cada célula ve las respuestas de las otras y reescribe | +N generaciones |
| drafting-colaborativo | una redacta, otra critica, la primera corrige | +1 generación |

**Elegir, votar y desempatar por confianza no componen.** Son selección, y se declaran como tal.

## 4 · Lo que se adopta ahora, y lo que queda como propuesta

**Se adopta `adaptativa`** —consulta 3 sólo si la célula líder declara confianza por debajo de la
mediana del banco— porque es **una mejora medida del coste sin pérdida de acierto**:

| banco | tokens selección | tokens adaptativa | multiplicador |
| --- | ---: | ---: | ---: |
| ciego-1 | 7 461 | **5 422** | 2,32× → **1,69×** |
| ciego-2 | 5 598 | **4 688** | 2,18× → **1,82×** |

**Resueltas idénticas en ciego-2 (15) y una más en ciego-1 (42 frente a 41).** Es honesto: mejora el
coste, no la composición. **La cobertura sigue por debajo del router y se publica así.**

**La fusión de pasos queda `propuesta_con_ADR`**: cuesta una generación de síntesis por tarea y su
efecto sobre la cobertura **no está medido**. Se declara con la ruta, el coste y la condición de
desbloqueo; no se presenta como éxito.

## 5 · Lo que este ADR prohíbe

- **Prohibido llamar «agregación» a elegir una respuesta.** Se llama selección y se escribe.
- **Prohibido publicar una cobertura sin el multiplicador de tokens al lado.** Un acierto más por
  tres veces el cómputo no es una mejora: es un cambio de unidad.
- **Prohibido atribuir la brecha al pool** cuando el patrón de brechas es uniforme. La firma de un
  pool sin especialistas es una brecha **grande y desigual**; la que se midió es **pequeña y en las
  siete categorías**, que es la firma de una agregación que resta.
