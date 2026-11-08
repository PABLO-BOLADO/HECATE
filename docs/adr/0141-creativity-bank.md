# ADR 0141 · El banco de creatividad tiene 20 tareas componibles

- **Estado**: aceptado (el banco); la medición queda como propuesta con ADR
- **Fecha**: 2026-11-09
- **Ronda**: 86
- **Reglas**: R114, R91

## Contexto

`creatividad` daba **1 de 20** con los seis métodos. No es que el tejido no sepa ser creativo: es que
las 20 tareas tenían una **referencia de una sola pieza**, y ahí no hay nada que componer. Una tarea
que una célula resuelve sola no distingue un tejido de una célula.

## Opciones consideradas

| opción | motivo del descarte |
| --- | --- |
| **A** · dejar el banco y declarar `creatividad` bloqueada por banco | correcto pero no avanza: el cuello queda sin plan |
| **B** · construir las 20 tareas y **medirlas** en esta ronda | exige 120 generaciones nuevas de inferencia; esta ronda no las corre |
| **C** · construir, sellar y declarar la medición con su ADR | **elegida** |

Publicar un cero sin haber generado las respuestas sería publicar un cero **del banco**, no del
tejido — exactamente el error que este banco existe para corregir.

## La decisión

20 tareas con tres condiciones comprobables en el artefacto:

| condición | criterio |
| --- | --- |
| referencia con varias piezas | ≥3 `keywords` obligatorias |
| pide más de una perspectiva | `perspectivas: 2` |
| roles declarados | `requires_roles: [Multipotential, Multipotential]` |

La tercera no es decorativa: componer **dos especialistas del mismo nicho** no aporta perspectivas
distintas. La tarea tiene que pedir dos miradas, no dos copias.

Sello `sha256` sobre `[[id, enunciado, referencia, sorted(keywords)]]` en orden de `id`, calculado
**antes** de cualquier medición: `f58016597cbff7ea4887e6b2fdd214abd8126f4ebe977ae6b4bb1e34b980bdc9`.

## La propuesta, con sus cinco campos

| campo | valor |
| --- | --- |
| **por qué** | medir exige 120 generaciones (20 tareas × 6 células) que la ronda no corre |
| **solución** | `scripts/measure-banco-creatividad-v86.py` con `--reanudar`, como el arnés de la ronda 79 |
| **coste** | 3 h de inferencia + 2 h de análisis |
| **condición** | el script existe y el banco está sellado — las dos cosas ciertas hoy |
| **ticket siguiente** | ronda 87 · T1 |

## Lo que no se sabe

- Si el banco es componible **medido**, o sólo por construcción. Las tres condiciones son necesarias;
  ninguna prueba que dos células juntas superen a la mejor sola.
- Si `creatividad` es la categoría correcta para el intersticio. Es la hipótesis que el banco existe
  para probar, no un resultado.
