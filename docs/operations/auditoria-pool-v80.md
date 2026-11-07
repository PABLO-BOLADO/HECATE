# Auditoría del pool · seis células, una se usa

- **Fecha:** 2026-11-07
- **Ticket:** T6
- **Reglas:** R64, R76, R80, R82 · relacionado con [ADR 0105](../../adr/0105-pool-specialists.md)

## 1 · El pool, medido

`examples/emergence-raw-v2.json` — **840 filas = 6 células × 140 tareas**. Todas con respuesta real
de `llama-server`.

| célula | tareas | nichos que sobreviven a Holm |
| --- | ---: | --- |
| `qwen2.5-3b` | 140 | `matematicas`, `razonamiento`, `uso_herramientas` |
| `llama-3.2-3b` | 140 | — (`codigo` por +0,0019, IC cruza cero) |
| `qwen2.5-coder-0.5b` | 140 | — (3.ª en `codigo`: 0,4511 vs 0,4906) |
| `qwen2.5-0.5b` | 140 | — |
| `smollm2-360m` | 140 | — |
| `smollm2-135m` | 140 | — |

**Un `Specialist` de seis.** Es el hallazgo de la ronda 79 y sigue vigente: el nombre del fichero no
crea especialista (`qwen2.5-coder-0.5b` es tercera en su propio nicho).

## 2 · El cómputo disponible, que es lo que mide R80

| cifra | valor | de dónde |
| --- | ---: | --- |
| tokens por célula (mediana) | **23** | `emergence-raw-v2.json` |
| tokens por célula (máximo) | 96 | ídem |
| **tokens totales del pool** | **33 854** | suma de las 840 filas |
| **tiempo total del pool** | **5 211,8 s** | suma de `ms` |
| latencia mediana por respuesta | 2 975,2 ms | ídem |

**Cómputo disponible por tarea = 6 células × 23 tokens ≈ 138 tokens.**
**Cómputo utilizado hoy = 23 tokens** (la célula elegida).

$$\text{coherencia} = \frac{\text{utilizado}}{\text{disponible}} = \frac{23}{138} = 0{,}167$$

## 3 · La lectura de R82, que es la que manda

R82 dice: **el pool es variable por naturaleza; no hay que «arreglarlo», hay que medir su
aprovechamiento.** La cifra de arriba es la respuesta antes de construir nada:

> **El tejido usa el 16,7 % de lo que tiene.** Eso no es un defecto del pool: es un límite del
> router. Un conmutador no puede usar más de una célula por definición.

Con 6 células y una consulta, la coherencia máxima alcanzable es `1/6 = 0,167`. R80 marca el umbral
en **0,3** para decir «esto no es un router». **Hoy está por debajo por construcción.**

## 4 · Lo que **no** se va a hacer, y por qué

| tentación | por qué no |
| --- | --- |
| añadir un séptimo modelo para «tener más diversidad» | R71 exige contribución marginal medida (score +0,02, p baja, tokens ≤ +15 %). Sin eso, es un peso muerto: el pool pasa a 7 y la coherencia **baja** a 1/7. |
| declarar que `qwen2.5-coder-0.5b` es especialista en `codigo` porque se llama así | las tres condiciones de R71 están medidas y **no las cumple**. El nombre no crea el nicho. |
| igualar el tamaño de las respuestas para que el consenso sea «justo» | cambiaría el significado de las 840 respuestas ya medidas (R14). |

**El plan correcto:** no tocar el pool. **Consultar a más de una célula**, que es lo que sube el
numerador de la coherencia sin tocar el denominador. Eso es exactamente lo que hace la capa de
consenso de R77.

## 5 · Predicción para la Fase 4

Si el consenso consulta **3 células** de 6 en la mitad de las tareas y **1** en la otra mitad:

$$\text{coherencia} = \frac{0{,}5 \times 3 + 0{,}5 \times 1}{6} = \frac{2}{6} = 0{,}333$$

**Por encima de 0,3.** Si consulta 3 en todas: `3/6 = 0,5`, justo en el umbral de «manifiesta» de
R78.

**Predicción escrita: coherencia entre 0,33 y 0,50 tras la Fase 4.** Si sale por debajo de 0,3, el
cuello es la capa de consenso y se publica como tal.
