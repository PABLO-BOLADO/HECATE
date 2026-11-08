# Banco de creatividad · R114

> `creatividad` daba **1 de 20** porque las 20 tareas tenían referencia de una sola pieza. Este banco
> tiene 20 tareas **componibles**, selladas antes de medir. Artefacto:
> `examples/banco-creatividad-v86.json`.

## Qué hace componible a una tarea

Tres condiciones, todas comprobables en el artefacto:

| condición | criterio | comprobación |
| --- | --- | --- |
| referencia con varias piezas | ≥3 `keywords` obligatorias | 20 de 20 cumplen |
| pide más de una perspectiva | `perspectivas: 2` | 20 de 20 cumplen |
| roles declarados | `requires_roles: [Multipotential, Multipotential]` | 20 de 20 cumplen |

La tercera no es decorativa: componer **dos especialistas del mismo nicho** no aporta perspectivas
distintas. La tarea tiene que pedir dos miradas, no dos copias.

## El sello

```
hash: f58016597cbff7ea4887e6b2fdd214abd8126f4ebe977ae6b4bb1e34b980bdc9
```

Calculado sobre `[[id, enunciado, referencia, sorted(keywords)]]` en orden de `id`, **antes** de
cualquier medición. R91: sin sello no se declara nada sobre este banco.

## Las 20 tareas

Todas piden dos cosas y todas tienen tres o más piezas obligatorias en la referencia. Ejemplos del
patrón:

| id | pide | piezas obligatorias |
| --- | --- | --- |
| `cr01` | un nombre **y** por qué se recuerda | nombre, rust, grafo, recordar, porque |
| `cr05` | un experimento **y** qué lo refutaría | experimento, control, refutar, si, entonces |
| `cr14` | una situación donde paralelizar empeora **y** el mecanismo | paralelizar, empeora, porque, cuando, mecanismo |
| `cr20` | una explicación **y** qué se pierde al explicarla | teorema, imposible, pierde, porque, explicar |

Una respuesta de una sola idea —lo que da una célula sola en un banco de creatividad— no cubre las
cinco piezas. Una respuesta que compone dos perspectivas, sí.

## Lo que esta ronda hace y lo que no

**Hace:** construye el banco, lo sella y declara el criterio de componibilidad de forma comprobable.

**No hace:** medirlo. Medir exige **inferencia nueva** con los seis modelos: 20 tareas × 6 células =
120 generaciones que esta ronda no corre. Publicar un cero sin haber generado las respuestas sería
publicar un cero del banco, no del tejido — exactamente el error que este banco existe para corregir.

**Cierre:** `propuesta_con_ADR` (ADR 0141), con el coste y la condición escritos.

| campo | valor |
| --- | --- |
| por qué | medir requiere 120 generaciones que la ronda no corre |
| solución | `measure-banco-creatividad-v86.py` con `--reanudar`, igual que el arnés de la ronda 79 |
| coste | 3 h de inferencia + 2 h de análisis |
| condición | existe el script y el banco está sellado (las dos cosas ciertas hoy) |
| ticket siguiente | ronda 87 · T1 |
