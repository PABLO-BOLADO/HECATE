# ADR 0143 · Release de la ronda 86: `v4.3.4`

- **Estado**: aceptado
- **Fecha**: 2026-11-09
- **Ronda**: 86
- **Reglas**: R2, R4, R11, R38, R86, R90

## La decisión

La ronda 86 se publica como **`v4.3.4`**, no como `v4.4.0`.

## Por qué

R38 exige **Δ ≥ +2,00** frente `v4.3.3`. La capacidad pasa de **70,38 a 70,47**: Δ = **+0,09**.

| concepto | valor |
| --- | ---: |
| capacidad de `v4.3.3` | 70,38 |
| capacidad de la ronda 86 | **70,47** |
| Δ | **+0,09** |
| umbral R38 | +2,00 |
| ¿cumple? | **no** |

## Qué entrega la ronda

| entrega | cifra | estado |
| --- | --- | --- |
| juez que lee la conclusión (R111) | **92,02 %** de detección, umbral 80 % | **cumple** |
| proyección de capacidad verificada (R113) | **+0,0821** frente a +0,12 declarado | **no cumple**, causa medida |
| composición por pasos (R112) | 2 de 7 categorías | **falsado** con tabla |
| banco de creatividad (R114) | 20 tareas selladas | artefacto entregado, medición propuesta |
| ganancia por categoría (R115) | 2 categorías, +3 y +2 | **no cumple** el ≥3 |

**Una regla cumple, tres no, una entrega artefacto con la medición declarada.** No se mueve ningún
umbral para convertir los «no» en «sí».

## Por qué esto es progreso y no una ronda fallida

Los tres defectos que `v4.3.3` dejó declarados están ahora **medidos**:

| defecto | estado anterior | estado ahora |
| --- | --- | --- |
| A · el juez lee el último número | declarado | **corregido y medido**: 92,02 % |
| B · cinco categorías con referencia única | declarado | **falsada la vía de composición**, con tabla, y el cuello nombrado: el banco |
| C · la proyección no verificada | declarado | **verificada**: +0,0821, y el desvío es exactamente el acierto que R111 retira |

Un defecto medido y cerrado vale más que un umbral alcanzado renegociándolo.

## Lo que cambió en el árbol

| artefacto | qué es |
| --- | --- |
| `correccion.py` | `referencia_es_numero`, `respuesta_final`, `plano_con_signos`, contención reordenada |
| `examples/juez-final-v86.json` | la medición de detección |
| `examples/fragmentos-v86.json` | la síntesis con el juez corregido, por categoría |
| `examples/eje-cobertura-v86.json` | el eje recableado |
| `examples/banco-creatividad-v86.json` | 20 tareas selladas |
| pasos 89–93 del gate | R111, R112, R113, R114, R115 |

## Versionado

`Cargo.toml`, `CITATION.cff`, `pyproject.toml`, `examples/metrics.json` y `CHANGELOG.md` suben a
**`4.3.4`**. El siguiente declarado sigue siendo `4.4.0`.

## Lo que esta decisión **no** dice

- No dice que la síntesis esté resuelta: funciona en 2 de 7 categorías.
- No dice que la composición por pasos sea imposible: dice que **estos bancos** no la admiten.
- No dice que la creatividad del tejido sea nula: dice que el banco no la podía medir.
