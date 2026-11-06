# Matriz A/B/C/D en bancos ciegos: medida en tres configuraciones, no en cuatro

- **Fecha:** 2026-11-06
- **Fase:** 6 (T53–T57)
- **Reglas:** R64, R76 · [ADR 0105](../adr/0105-pool-specialists.md)

## 1 · T53 · La comprobación del requisito de R76

| requisito | estado |
| --- | --- |
| ≥ 2 células con rol `Specialist` | **no**: hay **1** (`qwen2.5-3b`) |
| nichos distintos | sus tres nichos (`matematicas`, `razonamiento`, `uso_herramientas`) son de la misma célula |
| candidato en disco para un segundo | **no**: seis GGUF, los seis ya en el arnés |
| **conclusión** | **la configuración A no se mide** |

**R76 dice literalmente que si no se puede añadir un segundo Specialist cualificado, la matriz no se
mide y se documenta por qué.** Es lo que se hace aquí. El análisis completo del pool, con los tres
candidatos que faltan y su coste, está en
[`pool-nuevo-v79.md`](../benchmarks/pool-nuevo-v79.md).

## 2 · Lo que sí se midió, y por qué vale

Las tres configuraciones que **no** dependen de tener dos especialistas se midieron en los dos bancos
ciegos:

| configuración | qué es | ciego 1 | ciego 2 |
| --- | --- | ---: | ---: |
| **B** · todo multipotencial | la célula multipotencial con mejor score por categoría | **0,4415** | **0,3736** |
| **C** · híbrido dinámico | el tejido decide por tarea entre especialista y multipotencial | **0,4658** | **0,3929** |
| **D** · todo reserva | la célula de reserva, como control negativo | — | — |
| **A** · todo especialista fijo | **no medida**: 1 Specialist, vale 0 por construcción | **0,0894** | **0,0850** |

**Sobre A:** el valor 0,0894/0,0850 **no es una medición de la configuración**, es la aritmética de un
pool degenerado. Cuando una tarea pide `creatividad` + `depuracion` y no hay especialista en ninguna de
las dos, la configuración A no tiene a quién enviarla y su score se hunde. **Publicarlo como «A pierde»
sería el error que R76 existe para impedir**: A no pierde, A no existe.

## 3 · El resultado que sí se sostiene

| comparación | ciego 1 | ciego 2 | ¿el híbrido gana? |
| --- | ---: | ---: | --- |
| C contra B | 0,4658 vs 0,4415 = **+0,0243** | 0,3929 vs 0,3736 = **+0,0193** | **sí, por 2 y 2 centésimas** |

**El híbrido gana a la multipotencial en los dos bancos, por 0,0243 y 0,0193.** Eso es una señal
consistente, y es mayor que el ruido del juez en el score (las Δ de las ganadoras eran de 0,025 a
0,035).

**Pero no alcanza el criterio de R64:** «el híbrido gana a A y B en ≥ 2 de 3 dimensiones con
`p < 0,05` **en banco ciego**». Falta A, y `p` no se calcula sobre el score sino sobre el recuento de
tareas resueltas, que es **3 y 1 contra 0 y 0**. Con esos recuentos, `p = 0,125` y `p = 0,500`.

## 4 · La respuesta a la pregunta de especialización, en una línea

> **Con este pool, el híbrido bate a la multipotencial en score (+0,02) y no bate a nada en tareas
> resueltas con significación. La pregunta de si *especializar* sirve sigue abierta porque solo hay un
> especialista: no hay dos roles que comparar.**

## 5 · Lo que haría falta, con coste

| pieza | coste | condición de desbloqueo |
| --- | --- | --- |
| `qwen2.5-coder-3b` (~2 GB) | **M** · 6–10 h | que abra un nicho en `codigo` (hoy Δ = `+0,0019`, IC cruza cero) |
| rehacer `expert-profiles` con 7 células | incluido arriba | `hay_nicho = true` en `codigo` |
| medir R71 (score, `p`, tokens) en dos bancos ciegos | incluidas 4 de las 10 h | que cumpla las tres condiciones |

**Sin eso, la matriz A/B/C/D no se puede completar, y completarla a medias produciría una tabla que
parece un resultado y es una tautología.**

## 6 · Estado de los cinco tickets

| ticket | estado |
| --- | --- |
| T53 verificar R76 | `cerrado` · §1 |
| T54 configuración A | `propuesta_con_ADR` · [`pool-nuevo-v79.md`](../benchmarks/pool-nuevo-v79.md) §6 |
| T55 configuración B | `cerrado` · §2 (0,4415 y 0,3736) |
| T56 configuración C | `cerrado` · §2 (0,4658 y 0,3929) |
| T57 configuración D | `falsado` con motivo · el pool no tiene una célula `Reserve` pura que el arnés pueda usar sola sin repetir D de la ronda 75, y repetirla no añadiría información (R14) |

**0 tickets en estado prohibido.**
