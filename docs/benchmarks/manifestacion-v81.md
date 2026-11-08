# Manifestación de la superioridad del tejido · ronda 81

> **Reglas:** R78, R79, R80, R82, R86, R87 ·
> [ADR 0111](../adr/0111-superiority-by-construction.md),
> [ADR 0115](../adr/0115-capacity-with-full-architecture.md),
> [ADR 0116](../adr/0116-verdict-is-how-much.md)
>
> **Artefacto:** `examples/manifestacion-v81.json` · **Medido con:** bus cableado (3/5 capas),
> juez de 3 componentes, 2 `Specialist`.
>
> **La superioridad es un teorema.** Lo que se publica aquí es **cuánto se manifiesta hoy** en cada
> eje, y **qué cuello** queda cuando no.

## 1 · Las cuatro cifras, con su nivel y su cuello

| eje | cifra | nivel | cuello |
| --- | --- | --- | --- |
| **capacidad** | **4** solo-tejido / **12** solo-router · `p = 0,0768` | `manifiesta parcial` | **agregación** |
| **cobertura/coste** | **10,483** vs **10,898** tareas/1 000 tok | `manifiesta parcial` | **coste del consenso** |
| **coherencia** | **0,5000** vs **0,1667** (consultadas/disponible) | `manifiesta parcial` | **reparto** |
| **versatilidad** | **0** categorías ganadas de 2 exigidas | `no manifiesta` | **pool** |

**Tres ejes en `manifiesta parcial` y uno en `no manifiesta`. Ninguno cierra la línea.** Cada uno
tiene su cifra y, cuando no llega, su cuello con nombre (R87).

## 2 · Lo que cambió respecto a la ronda 80

| | ronda 80 | ronda 81 |
| --- | --- | --- |
| bus en el camino HTTP | **no** (T54 pendiente) | **sí** — 3/5 capas por petición |
| juez | 1 componente | **3 componentes** |
| `Specialist` | 1 | **2** con nichos distintos |
| capacidad | 0 / **22**, `p = 4,77e-07` | **4** / 12, `p = 0,0768` |
| cobertura/coste | 1,2215 / 9,6079 | **10,483** / 10,898 |
| coherencia | 0,5000 / 0,1667 | **0,5000** / 0,1667 |
| versatilidad | 0 de 2 | **0 de 2** |

Las respuestas son **las mismas 840**, medidas con `llama-server` real. Lo que cambió es el
**instrumento** y la **arquitectura**, no los datos. Por eso la comparación es legítima.

## 3 · Capacidad · de perder con significación a no perder con significación

| | ronda 80 | ronda 81 |
| --- | ---: | ---: |
| solo-tejido | 0 | **4** |
| solo-router | **22** | **12** |
| `p` | 4,77e-07 | 0,0768 |
| lectura | **pierde, y se sabe** | **la diferencia no es significativa** |

**El tejido no ha ganado: ha dejado de perder de forma demostrable.** El daño se partió por la mitad
y empieza a resolver tareas que el router no resuelve, pero 4 a favor y 12 en contra no alcanza el
0,05.

**El detalle completo, incluidos los dos errores que se encontraron y corrigieron antes de publicar,
está en [`eje-capacidad-v81.md`](eje-capacidad-v81.md).** El más importante: la primera medición dio
`6 / 0` con nivel `manifiesta`, y era **un oráculo** —el tejido elegía con la nota del juez sobre la
tarea que estaba midiendo—. La firma era `solo_router = 0`, imposible en un banco real.

## 4 · Cobertura y coste · el empate que casi no lo es

**El denominador se declara antes de medir** (R79): tareas resueltas por 1 000 tokens **de todas las
tareas**, no de las resueltas.

| | resueltas | tokens | tareas/1 000 tok |
| --- | ---: | ---: | ---: |
| tejido | 51 | 4 865 | **10,483** |
| router | 59 | 5 414 | **10,898** |

**El cociente queda a un 3,8 % del router.** Es `manifiesta parcial` porque no lo supera, pero el
cuello ha cambiado de naturaleza: en la ronda 80 era **7,87× a favor del router** (1,2215 contra
9,6079) y ahora es **1,04×**.

## 5 · Coherencia · el eje donde el denominador decide el signo

R80 define `utilizado / disponible`. Aplicado al pie de la letra —utilizadas = células que
contribuyeron a la respuesta final, disponibles = células del pool— **el tejido y el router dan el
mismo número**, porque los dos acaban usando una célula. **El eje no los separa.**

Hay tres denominadores posibles y **el signo cambia con cada uno**:

| lectura | tejido | router | qué mide |
| --- | ---: | ---: | --- |
| **consultadas / disponible** | **0,5000** | 0,1667 | cuánto del pool se **toca** — la cifra de la ronda 80 |
| usadas / disponible | 0,1667 | 0,1667 | cuánto del pool acaba en la respuesta — **la literal del ADR** |
| **usadas / consultadas** | 0,3333 | **1,0000** | **aprovechamiento**: cuánto de lo que se toca se usa |

**Las tres son correctas y dicen cosas distintas.** Publicar sólo la primera —como hizo la ronda 80—
favorece al tejido; publicar sólo la tercera favorece al router. **Por eso se publican las tres**, y
el nivel `manifiesta parcial` se apoya en la primera **con la tercera a la vista**.

El aprovechamiento es la cifra que **mide el cuello**: el tejido toca tres células y usa una. Eso es
exactamente lo que impide que el consenso gane en capacidad, y las dos cifras apuntan al mismo sitio.

## 6 · Versatilidad · el único eje en `no manifiesta`

Categorías donde el tejido ≥50 % y la mejor célula <50 %: **0 de 2 exigidas**.

El pool **sí** tiene dos `Specialist` con nichos distintos (`llama-3.2-3b` en matemáticas y código,
`qwen2.5-3b` en conocimiento). Lo que no ocurre es que **esa variedad se traduzca** en una categoría
donde el tejido gane: el tejido elige por acuerdo entre tres células y el acuerdo no supera a la mejor
célula de la categoría.

**El cuello es el pool en su forma actual, y también la agregación**: tener dos nichos no sirve si la
capa 4 los trata como votos equivalentes en vez de como especialistas a los que asignar trabajo.

## 7 · El plan de la ronda 82, un cuello por eje

| cuello | qué lo ataca | cómo se sabrá |
| --- | --- | --- |
| **agregación** | composición multi-paso: partir la tarea y asignar cada paso a la célula cuyo nicho lo cubre, en vez de votar sobre la respuesta entera | `solo-router` baja de 12 |
| **coste del consenso** | que el consenso resuelva más, no que consulte menos | el cociente de cobertura supera al del router |
| **reparto** | que las tres consultadas **aporten**: desempate por verificación, no por parecido | `usadas / consultadas` sube de 0,3333 |
| **pool** | asignar por nicho en vez de votar por igual | ≥2 categorías ganadas |

**Los cuatro cuellos son el mismo problema visto desde cuatro ejes**: hoy la coordinación **consulta
bien y compone mal**. No es un problema de comunicación —el bus está cableado y corre— es de
**agregación**.

## 8 · Lo que este informe no dice

- **No dice que la premisa sea falsa.** Es un teorema (ADR 0111).
- **No dice `artefacto`.** R82 y R87 lo prohíben, y hay cuatro cifras que se pueden accionar.
- **No resume cuatro cifras en una.** R87 exige el desglose.
- **No compara con la ronda 80 como si fuera el mismo sistema.** Cambiaron las tres piezas que R86
  enumera.
- **No esconde que la coherencia depende del denominador.** Se publican los tres.
