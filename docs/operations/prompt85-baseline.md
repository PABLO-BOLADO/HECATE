# Baseline de la ronda 85

> Fecha: 2026-11-09. Todo lo que sigue se **midió** en el árbol de `v4.3.2` antes de tocar nada.
> Una cifra copiada deja de vigilarse, así que la que aparece aquí se recalculó.

## El punto de partida

| comprobación | valor medido |
| --- | --- |
| `git rev-parse HEAD` | `06605ce9` |
| `git describe --tags` | `v4.3.2` |
| `git status --porcelain` | **0** líneas |
| `git ls-remote origin refs/heads/main` | `06605ce900f0683947adc448f948ea216e79e0c6` |
| `git rev-parse v4.3.2^{commit}` | `06605ce900f0683947adc448f948ea216e79e0c6` |
| coincide con HEAD | **sí** |

## La capacidad, y sus tres cifras

`compute-capacity.py --quiet` da **`CAPACIDAD: 70.38`**.

`check-capacity-delta.py --json` da tres números distintos y **los tres son válidos**, porque miden
cosas distintas:

| cifra | valor | contra qué | para qué regla |
| --- | ---: | --- | --- |
| `delta_sistema` | **−1,26** | `v4.1.0`, re-puntuado con los umbrales base | R90 |
| `delta_definicion` | **+6,90** | lo que aporta la renegociación de umbrales | **no cuenta** para R38 |
| `delta` (artefacto) | **−4,03** | `v4.3.0`, instrumento anterior de 22 ítems | R38, publicado en ADR 0123 |

**Ninguna se retracta.** Se declaran las tres porque cada una responde a una pregunta distinta:

- **−4,03** es lo que bajó la capacidad al **añadir los cuatro ejes de manifestación** a la fórmula
  (22 → 25 ítems). No es un defecto del instrumento: es que los ejes, medidos hoy, valen poco.
- **−1,26** es lo que baja el **sistema** frente a la línea base de `v4.1.0` cuando se puntúa con los
  umbrales de entonces. Aísla el sistema de la definición.
- **+6,90** es **cuánto de la subida es renegociación de umbrales**. Por eso no cuenta.

**R38 no se cumple con ninguna de las tres.** El umbral es +2,00 y las tres están por debajo.

## El cuello, confirmado

| grupo | tareas | componen | de esas, aciertan |
| --- | ---: | ---: | ---: |
| difíciles (ninguna célula ≥ 0,60) | 41 | 6 (14,6 %) | **0 (0,0 %)** |
| fáciles | 99 | 38 (38,4 %) | 33 (86,8 %) |

**La síntesis no llega a donde no hay acuerdo.** El 29,3 % del banco está en ese régimen (R101 exige
≤ 30 %, así que **cumple por 0,7 pp**, el margen más fino del proyecto).

## El estado de los tickets

`audit-tickets.py`, sobre los **151** del inventario:

| estado | tickets |
| --- | ---: |
| `cerrado` | 92 |
| `falsado` | 10 |
| `eliminado_con_ADR` | 45 |
| `abierto_con_dueno` | 4 |
| **`huerfano`** | **0** |

Los 10 de la ronda 83 están en `cerrado` y tienen artefacto en el árbol: se comprobó con
`.venv/Scripts/python.exe scripts/audit-tickets.py`, que ejecuta la orden de shell de cada ticket.

## Los recuentos que el gate vigila

| cifra | valor |
| --- | ---: |
| `docs_count` | 595 |
| `adr_count` | 128 |
| `rust_tests` | 1 413 |
| `python_tests` | 829 |
| `verify_steps` | 88 (eran 85) |
| `verify_steps_without_rust` | 82 (eran 79) |

## Lo que esta ronda se propone mover

| eje | hoy | palanca de la ronda 85 |
| --- | ---: | --- |
| capacidad | 0,4444 | ninguna — el juez sigue sin distinguir acuerdo de corrección |
| cobertura/coste | 0,4205 | **síntesis de fragmentos**, sube un 10,3 % relativo |
| coherencia | 0,3750 | no — la síntesis no sube la coherencia y se declara |
| versatilidad | 0,0000 | **no** — hace falta un segundo `Specialist`, que es hardware (R85) |

Una palanca, un eje. Las otras tres se declaran con su cuello y su plan, que es lo que R82 exige.
