# Baseline de la ronda 86

> Fecha: 2026-11-09. Todo lo que sigue se **midió** en el árbol de `v4.3.3` antes de tocar nada.

## El punto de partida

| comprobación | valor medido |
| --- | --- |
| `git rev-parse HEAD` | `abcac5d` |
| `git describe --tags` | `v4.3.3` |
| `git status --porcelain` | **0** |
| `git ls-remote origin refs/heads/main` | `abcac5dff…` — coincide |
| `git ls-remote --tags origin` | `v4.3.3` → `923fc82` → `abcac5d` |
| gate de la ronda anterior | **`[88/88]` + TODO EN VERDE** |
| `compute-capacity.py --quiet` | **70,38** |

## Las tres cifras del delta, que no se retractan

| cifra | valor | contra qué | para qué |
| --- | ---: | --- | --- |
| `delta_sistema` | −1,26 | `v4.1.0` con umbrales base | R90 |
| `delta_definicion` | +6,90 | lo que aporta renegociar umbrales | **no cuenta** |
| `delta` del artefacto | −4,03 | `v4.3.0`, instrumento de 22 ítems | R38 |

Ninguna se retracta: miden preguntas distintas y las tres dicen «no cumple».

## Los tres defectos que `v4.3.3` dejó declarados

| defecto | qué es | confirmado en esta ronda |
| --- | --- | --- |
| **A · el juez lee el último número** | `correccion.py` comparaba `numeros_de(respuesta)[-1]` | **sí**, y su coste es **15 respuestas** con el dato dentro y **1 falso positivo** si se arregla mal |
| **B · cinco categorías con referencia única** | fragmentar no compone nada ahí | **sí**, y **ninguno de los 6 métodos** lo arregla |
| **C · la proyección +0,12 no se verificó** | la síntesis estaba implementada sin recablear | **medida: +0,0821**, no +0,12 |

## Lo que se propone mover esta ronda

| eje | hoy | palanca de la ronda 86 |
| --- | ---: | --- |
| capacidad | 0,4444 | nada — sigue siendo el juez |
| cobertura/coste | 0,4205 | **recable con la síntesis** → 0,4410 |
| coherencia | 0,3750 | no — la síntesis no la sube |
| versatilidad | 0,0000 | no — bloqueada por hardware |

Una palanca, un eje, y una proyección que resultó optimista. Las otras tres se declaran con cuello.
