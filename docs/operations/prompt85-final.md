# Cierre de la ronda 85

> Los 50 tickets se cierran en uno de tres estados, y **ninguno se queda en «no aplica»** (R51). Un
> ticket que no se ha podido cerrar con código se cierra **falsando su hipótesis con una medición**.

## Lo que la ronda entrega

| entrega | cifra | nivel |
| --- | --- | --- |
| síntesis de fragmentos | **64 resueltas frente a 58** (+6 de 140) | `efecto real` |
| ablación | 58, la declarada la supera | control superado |
| restricción (fusión sin enrutar) | 51, **−7** frente a la ablación | el enrutado compone |
| permutación (tipo rotado) | 54, **−4** frente a la ablación | el tipo declarado compone |
| dos bancos | **+3** y **+3** | el efecto no vive en uno |
| cobertura/coste | 4,9008 (era 4,4214) | `no manifiesta` — el router da 13,07 |
| coherencia | 0,3262 (era 0,3333) | no sube, y se declara |
| capacidad | **70,38**, Δ = **0,00** | **R38 no se cumple → `v4.3.3`** |

## Los cuatro ejes, con su cuello

| eje | cifra de la ronda 85 | nivel | cuello |
| --- | --- | --- | --- |
| capacidad | 4 solo-tejido / 5 solo-router, `p = 1,0000` | `manifiesta parcial` | el **juez** no distingue acuerdo de corrección cuando la referencia tiene varias piezas |
| cobertura/coste | 4,9008 contra 13,07 del router | `no manifiesta` | la **cobertura**, no la síntesis: el tejido paga 3 generaciones para dar 1 |
| coherencia | 0,3262 | `no manifiesta` | la síntesis **no** converge; el pool corrobora el error igual que el acierto |
| versatilidad | 0 categorías de 2 | `no manifiesta` | el **pool**: el segundo `Specialist` está bloqueado por hardware (R85) |

Un eje sigue igual, uno baja, uno sube. **Ninguno se cierra.** Lo que cambia es que la cobertura tiene
ahora una palanca con efecto medido, y por primera vez en cinco rondas el cuello no es «no sabemos
cómo».

## Lo que se falsó, con la tabla

| hipótesis de la ronda 85 | medición | veredicto |
| --- | --- | --- |
| «trocear la respuesta y concatenar sube la cobertura» | 82 de 140 empeoran, Δ medio −0,0965 | **falsado** |
| «exigir apoyo 2 para que un fragmento entre mejora la señal» | 119 de 140 empeoran, 0 mejoran | **falsado** |
| «la síntesis sube la coherencia» | 0,3262 frente a 0,3333 | **falsado** |
| «la síntesis sirve para todos los tipos» | 51 frente a 58, 16 pérdidas | **falsado** |
| «la síntesis sirve donde la referencia tiene partes» | +3 en `codigo`, +3 en `depuracion`, 7 a 1 | **confirmado** |
| «el efecto se explica por el banco» | +3 y +3 | **falsado** |
| «el efecto se explica por el azar» | `p = 0,0352`, potencia 0,989 | **falsado** |

**Cinco falsaciones y dos confirmaciones.** Es el reparto que la ronda tenía que producir: si todo se
confirma, el banco está construido sabiendo el resultado.

## Por qué se publica `v4.3.3` y no `v4.4.0`

`v4.4.0` significa capacidad nueva y **Δ ≥ +2,00**. Aquí Δ = **0,00**, porque la palanca se mide y no
se recablea en la misma ronda. La proyección con el eje recableado es **+0,12 puntos** (0,4205 →
0,4513), que tampoco alcanza. Las dos razones, juntas, hacen el `.3` obligatorio y no una elección de
prudencia ([ADR 0137](../adr/0137-release-v83-3.md)).

## Lo que queda abierto, con dueño

| hueco | dueño | criterio de cierre |
| --- | --- | --- |
| recablear `cobertura_coste` con la síntesis | `examples/eje-cobertura-v82.json` | Δ de capacidad medido contra `v4.3.3` en la ronda 86 |
| el juez no distingue acuerdo de corrección | `python/hecate/runtime/task_judge.py` | R84: 40/40/20 con calibración discriminante |
| segundo `Specialist` | hardware | **bloqueado**, declarado en ADR 0113 |
| `creatividad` en 1 de 20 | `examples/quality-bench-v80.json` | banco con referencia componible |

Cuatro huecos, todos con dueño, ninguno con «no aplica».
