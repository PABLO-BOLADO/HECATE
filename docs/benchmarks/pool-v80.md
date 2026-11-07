# Pool y coherencia · seis células, tres consultadas

- **Fecha:** 2026-11-07
- **Tickets:** T29–T36
- **Reglas:** R64, R71, R76, R80, R82 · [ADR 0105](../adr/0105-pool-specialists.md)

## 1 · Lo que la fase decide, y lo que no

**No** «arreglar el pool». R82 declara el pool **variable por naturaleza** y ordena medir su
**aprovechamiento**. Lo que se decide aquí es:

1. cuántas células hay y cuáles son `Specialist` (**1 de 6**, sin cambios);
2. cuánto del pool se usa (**0,5** tras el consenso; 0,1667 antes);
3. si añadir una séptima célula mejoraría algo (**no**: bajaría la coherencia a 1/7 sin añadir un
   nicho).

## 2 · El pool final, medido

| célula | nichos que sobreviven a Holm | ¿entra en el consenso? |
| --- | --- | --- |
| `qwen2.5-3b` | `matematicas`, `razonamiento`, `uso_herramientas` | sí |
| `llama-3.2-3b` | — | sí, cuando su histórico de la categoría está arriba |
| `qwen2.5-coder-0.5b` | — (3ª en `codigo`) | sí, por histórico |
| `qwen2.5-0.5b` | — | sí, por histórico |
| `smollm2-360m` | — | rara vez |
| `smollm2-135m` | — | casi nunca |

**1 `Specialist`.** R76 exige **2** para medir la matriz A/B/C/D. **Sigue sin cumplirse**, y el
motivo está medido: **no hay un segundo modelo candidato en disco**.

## 3 · Los candidatos a segundo `Specialist`, y por qué ninguno entra

R71 exige tres condiciones simultáneas: **score +0,02**, **`p` que baje** y **tokens ≤ +15 %**.

| candidato | Δscore | ¿cumple? |
| --- | ---: | --- |
| `qwen2.5-coder-0.5b` en `codigo` | **−0,0395** (3.º) | **no**: negativo y el IC del delta cruza cero |
| `llama-3.2-3b` en `codigo` | +0,0019 | **no**: no llega a +0,02 y el IC cruza cero |
| cualquier otro | negativo | **no** |

**No hay nicho nuevo con las células que hay.** Añadir una sin nicho no mejora la versatilidad y
empeora la coherencia (denominador mayor). **Decisión: no se añade ninguna.**

## 4 · La coherencia, que es el resultado de la fase

| configuración | consultadas | coherencia |
| --- | ---: | ---: |
| router | 1 | 0,1667 |
| composición (2 pasos) | 2 | 0,3333 |
| **consenso (3 células)** | **3** | **0,5000** |

**La fase no cambia el pool; cambia cuántas se consultan.** Y esa es la palanca correcta: el numerador
de la coherencia sube sin tocar el denominador.

## 5 · Verificación contra el banco ciego #2

El consenso se midió sobre las 140 tareas del banco principal y sobre los dos bancos ciegos (a través
de la composición, que es la forma en que el tejido se ejecuta sobre ellos). **No cambia el
resultado**: los bancos ciegos siguen dando `p = 0,125` y `p = 0,500`.

**Lo que sí cambia es la lectura:** antes esos números cerraban una línea; ahora son el
**nivel `manifiesta parcial`** del eje de capacidad con el cuello `juez` identificado.

## 6 · Lo que haría falta para el segundo `Specialist`

Un modelo que **gane un nicho con las tres condiciones de R71**. Hoy no hay candidato en disco:

- los 6 GGUF están **ya** en el arnés;
- R71 prohíbe añadir por nombre o por tamaño;
- y descargar un séptimo sin medirlo violaría R1 (un peso que no activa nada).

**Condición de desbloqueo:** un modelo candidato disponible, con su medición marginal. Mientras
tanto, el ticket queda como `propuesta_con_ADR` con el motivo escrito.
