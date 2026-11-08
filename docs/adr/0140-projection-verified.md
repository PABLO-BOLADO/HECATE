# ADR 0140 · La proyección de capacidad se verifica, y resultó optimista

- **Estado**: aceptado
- **Fecha**: 2026-11-09
- **Ronda**: 86
- **Reglas**: R113, R38, R90

## Contexto

`v4.3.3` declaró una proyección de **+0,12 puntos** de capacidad con `cobertura_coste` recableado, y
**no la verificó**. No recablear en la misma ronda en que se mide la palanca era correcto (R38: medir
y calificar a la vez es el defecto que la regla impide). Verificarlo la ronda siguiente es lo que
cierra el hueco.

## La decisión

1. El **numerador** del eje pasa a contar `sintesis_por_tipo` en vez de `seleccion`.
2. El **denominador no se toca**: los tokens son los mismos, porque la síntesis no llama a ningún
   modelo.
3. La **referencia del router no se toca**: es la misma medición de `eje-cobertura-v82.json`.

Mover sólo el numerador es el punto del ejercicio. Si se hubieran movido los dos, la cifra no diría
cuál la movió.

## La medición

| concepto | selección | síntesis | Δ |
| --- | ---: | ---: | ---: |
| resueltas (banco 1) | 41 | **43** | +2 |
| tokens (banco 1) | 7 461 | 7 461 | 0 |
| tejido (tareas/1 000 tok) | 5,4952 | **5,7633** | +0,2681 |
| router | 13,0678 | 13,0678 | 0 |
| estado del eje | 0,4205 | **0,4410** | +0,0205 |

Con peso 0,04: **Δ capacidad = +0,0821 puntos**.

## El contraste, y la causa del desvío

| concepto | valor |
| --- | ---: |
| proyección declarada | +0,12 |
| medido | **+0,0821** |
| desvío | **−0,0379** |
| ¿cumple? | **no** |

**La causa no es un descuido de la aritmética: es el defecto que R111 corrige.** La proyección
contaba **44 resueltas**, que es lo que daba la síntesis con el juez anterior. Con el juez corregido
son 43. Ese acierto de diferencia era `c05/qwen2.5-0.5b`, cuyo 1,00 venía de que el último número de
su texto (32) coincidía con el `32` de `i32`.

Es decir: **el desvío de la proyección es exactamente el acierto que el juez corregido retira.** Las
dos cosas son la misma. Eso convierte el error en información en vez de en descuido.

## Consecuencias

| concepto | valor |
| --- | ---: |
| capacidad de `v4.3.3` | 70,38 |
| capacidad con el eje recableado | **70,47** |
| Δ | **+0,09** |
| R38 exige | +2,00 → **no cumple** |
| release | **`v4.3.4`** |

## Lo que no se sabe

- Si el eje seguirá midiendo bien cuando la cobertura suba por otra vía (más células, menos tokens).
  El cociente es estable mientras el denominador sea el mismo; cambiar el número de consultadas lo
  cambiaría todo.
- Si la diferencia entre +0,09 y +0,12 importa operativamente. Para R38 no: las dos están a dos
  órdenes de magnitud del umbral.
