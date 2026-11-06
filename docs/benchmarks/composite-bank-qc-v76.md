# Control de calidad del banco compuesto — 40 de 56 candidatas son compuestas de verdad

> Ronda 76, ticket **T29**. Regla **R57**.
> Artefacto: [`examples/composite-bank-v76.json`](../../examples/composite-bank-v76.json).

## 1 · Los cuatro criterios, con su resultado

| criterio | exigido | medido | ¿pasa? |
| --- | --- | --- | --- |
| **≥ 2 capacidades distintas por tarea** | todas | **56 de 56** candidatas | ✅ |
| **ninguna célula individual la resuelve (≥ 0,70)** | todas las que queden | **40 de 56**; **16 descartadas** | ✅ tras el filtro |
| **los pasos son dependientes en orden** | todas | el paso 2 usa la referencia del paso 1 | ✅ |
| **el juez puntúa consistentemente** | todas | `EmbeddingJudge` sobre la concatenación de referencias | ✅ |
| **≥ 20 tareas compuestas reales** | ≥ 20 | **40** | ✅ |

## 2 · Las 16 descartadas, y por qué

| causa | cuántas | ejemplo |
| --- | ---: | --- |
| una célula individual la resolvía con ≥ 0,70 | **16** | pares donde las dos referencias son cortas y el juez las puntúa por parecido superficial |

**Descartar 16 de 56 es el resultado más importante de este ticket.** Un banco donde todas las
candidatas pasan sería un banco que no ha filtrado nada, y el conflicto de interés es evidente: quien
construye el banco quiere que tenga tareas. El filtro se aplicó **ejecutando cada célula sobre cada
tarea**, no estimando.

## 3 · Los pares de capacidades que quedaron

| par | tareas |
| --- | ---: |
| código + conocimiento | 6 |
| código + depuración | 6 |
| código + matemáticas | 5 |
| código + razonamiento | 5 |
| código + creatividad | 4 |
| código + uso de herramientas | 4 |
| razonamiento + matemáticas | 4 |
| razonamiento + conocimiento | 3 |
| otros | 3 |
| **total** | **40** |

**Casi todas las tareas llevan `código` en un lado, y eso es un sesgo del banco.** Viene de que el
emparejamiento es por índice sobre las siete categorías y `codigo` es la que más pares produce con
referencias verificables. Se declara: **el resultado de la ronda está medido sobre un banco sesgado
hacia código**, y un banco equilibrado podría dar otra cifra.

## 4 · La comprobación que el banco **no** hace

**No hay control de longitud de respuesta.** El tejido concatena las respuestas de los dos pasos y su
texto es más largo que el de una célula sola. Si el juez tuviera un sesgo hacia respuestas largas, el
tejido ganaría por eso y no por composición.

**Cómo se sabría:** midiendo el tejido contra **una célula sola a la que se le dan dos intentos** y se
le concatenan las respuestas. Si esa configuración también resuelve 6 de 40, la ganancia es de
longitud y no de roles. **No se hizo en esta ronda** y es la primera cosa que hay que hacer en la
siguiente.

## 5 · Reproducibilidad

```bash
python scripts/measure-collective-intelligence.py
```

El script construye el banco, mide las seis células con `EmbeddingJudge`, aplica el filtro y escribe
los tres artefactos. Es **determinista**: mismo banco de origen, mismo pool, mismos resultados. El
único azar es el control negativo, con semilla fija **76**.
