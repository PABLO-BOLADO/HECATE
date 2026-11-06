# El pool no tiene dos especialistas, y por eso la matriz A/B/C/D no se mide

- **Fecha:** 2026-11-06
- **Regla:** R76 · [ADR 0105](../adr/0105-pool-specialists.md) · T29 y T34
- **Reproducir:** `python scripts/check-rules.py --solo-pool-specialist`

## 1 · La conclusión, en una línea

**Hay 1 Specialist en un pool de 6 células.** R76 exige 2 con nichos distintos, así que **la matriz
A/B/C/D no se mide** en esta ronda. Lo que sigue es por qué, y qué haría falta.

## 2 · El pool, célula por célula

El rol no se declara a mano: se **deriva** del perfil de expertos y del bloque `holm` del artefacto
A/B/C, que es donde vive el p-valor corregido. Una célula es `Specialist` si gana al menos una
categoría que **sobrevive a la corrección de Holm**; si no, es `Multipotential` o `Reserve`.

| célula | fichero | rol derivado | nichos que sobreviven a Holm |
| --- | --- | --- | --- |
| `qwen2.5-3b` | `qwen2.5-3b-instruct-q4_k_m.gguf` | **Specialist** | `matematicas`, `razonamiento` |
| `llama-3.2-3b` | `Llama-3.2-3B-Instruct-Q4_K_M.gguf` | Multipotential | — |
| `qwen2.5-coder-0.5b` | `qwen2.5-coder-0.5b-instruct-q4_k_m.gguf` | Multipotential | — |
| `qwen2.5-0.5b` | `qwen2.5-0.5b-instruct-q4_k_m.gguf` | Multipotential | — |
| `smollm2-360m` | `SmolLM2-360M-Instruct-Q4_K_M.gguf` | Reserve | — |
| `smollm2-135m` | `SmolLM2-135M-Instruct-Q4_K_M.gguf` | Reserve | — |

**Especialistas medidos: 1.**

## 3 · Qué categorías sobreviven a Holm, y cuáles no

| categoría | ganador | ¿sobrevive a Holm? |
| --- | --- | :---: |
| `matematicas` | `qwen2.5-3b` | **sí** |
| `razonamiento` | `qwen2.5-3b` | **sí** |
| `codigo` | `llama-3.2-3b` | no |
| `creatividad` | `llama-3.2-3b` | no |
| `conocimiento` | `qwen2.5-3b` | no |
| `depuracion` | `qwen2.5-coder-0.5b` | no |
| `uso_herramientas` | `qwen2.5-3b` | no |

Las dos categorías que sobreviven las gana **la misma célula**. Por eso el conteo de especialistas
es 1 y no 2: la regla no cuenta nichos, cuenta **células con al menos un nicho**.

## 4 · Por qué la matriz no se mide

La configuración A es «todo Specialist fijo»: cada paso va solo a la célula con rol `Specialist` de
su dimensión. Si el pool tiene **una** Specialist con dos nichos, entonces:

- En `matematicas` y `razonamiento`, A puede servir el paso.
- En las otras cinco dimensiones, A **no tiene a quién mandar el paso**, y la tarea queda sin
  resolver.

Con 7 categorías emparejadas de dos en dos, la mayoría de los pares incluye al menos una dimensión
sin Specialist. Medir A en esa situación no contesta «¿sirve especializar?», contesta «¿cuántos pares
evitan las dos categorías que una sola célula cubre?». **Es una pregunta distinta y más fácil, y
publicarla como si fuera la primera sería el error que R76 existe para impedir.**

Además, `especialistas-v78.json` ya midió la contribución marginal de 20 candidatas y **ninguna de
las 20 entra** (R71). Un segundo Specialist no aparece por declararlo.

## 5 · Qué modelo haría falta, y por qué no está

Para que la matriz se pueda medir hace falta un segundo Specialist con un nicho **distinto** de
`matematicas`/`razonamiento`. Los candidatos razonables son de código o de herramientas:

| candidato | categoría que atacaría | estado |
| --- | --- | --- |
| `qwen2.5-coder-1.5b` | `codigo` | **falta**: no está en disco |
| `qwen2.5-coder-3b` | `codigo` | **falta**: no está en disco |
| `deepseek-coder-1.3b` | `codigo` | **falta**: no está en disco |
| `qwen2.5-1.5b` | `uso_herramientas` | **falta**: no está en disco |

**Los seis modelos que hay son los seis que ya están en el pool.** `C:\hecate-engines\models`
contiene exactamente seis GGUF, y los seis están medidos. Añadir un séptimo exige descargarlo
(~1 GB) y volver a medir el perfil completo de las 7 categorías con las 7 células, porque el
ganador por categoría y el bloque de Holm **cambiarían** al entrar una célula nueva: no es añadir
una fila, es rehacer la tabla.

Y no basta con que exista: R71 exige que la candidata **cumpla las tres condiciones** — score
`+0,02`, p-valor que baje y tokens que no suban más del 15 %. Una candidata que gane `codigo` sin
mover el score del tejido no es un Specialist, es una célula más.

## 6 · Lo que esto deja abierto, y con qué condición se cierra

| campo | valor |
| --- | --- |
| **por qué no se cierra** | el pool no tiene 2 Specialist y añadir uno exige descargar un modelo y rehacer el perfil completo |
| **solución concreta** | descargar `qwen2.5-coder-1.5b`, medir el perfil de 7 categorías con 7 células, recalcular Holm, y si gana `codigo` con margen, declararla Specialist |
| **coste** | **M** · ~6 h (descarga + 7 categorías × 140 tareas × 1 célula nueva + recálculo de Holm y de los dos bancos ciegos) |
| **condición de desbloqueo** | que la candidata gane `codigo` con `p` corregida por Holm por debajo de 0,05 y cumpla R71 en el banco ciego 1 |
| **ticket siguiente** | T30 de la ronda 80, con la candidata ya descargada |

## 7 · Lo que sí se puede afirmar con el pool actual

Nada sobre especialización. **Sí** se puede afirmar, y es lo que mide esta ronda:

- el efecto de banda 0,60 en dos bancos ciegos, con el pool tal como está;
- que la configuración «híbrido dinámico» gana o no gana a «multipotencial fijo», que **sí** tiene
  a quién mandar cada paso;
- que la composición por paso supera o no a la concatenación.

La pregunta «¿especializar o no?» **sigue abierta**, y ahora se sabe exactamente por qué: no por
falta de tesis, por falta de la segunda célula.
