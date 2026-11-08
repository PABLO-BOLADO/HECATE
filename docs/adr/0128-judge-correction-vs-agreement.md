# ADR 0128 · El juez mide corrección cuando puede verificarla, y declara cuándo no

- **Estado**: aceptado, **vinculante**
- **Fecha**: 2026-11-08
- **Reglas**: R84, R96
- **Refuerza**: [`0116-judge-multi-component.md`](0116-judge-multi-component.md)
- **Ticket**: T5 de la ronda 83

## 1 · El estado real del juez

El juez es de **tres componentes** con pesos declarados (**corrección 40 %, razonamiento 40 %,
calibración 20 %**), que es lo que R84 exige y lo que `--solo-juez-multi` comprueba. **Eso no está
roto.**

Lo que falta es lo que R96 pide: **que la componente de corrección verifique el hecho cuando el hecho
es verificable**. Hoy la corrección se estima por **similitud contra la referencia**, y dos respuestas
pueden tener la misma similitud semántica con una referencia y ser una correcta y la otra no. Un
ejemplo del propio banco:

> Tarea `m01`, referencia `4`. Respuestas «2 + 2 = 4» y «2 + 2 = 4, aunque podría ser 5»: la segunda
> contiene la primera como subcadena, así que **una similitud la puntúa igual de bien** y es peor.

## 2 · La clasificación de verificabilidad, que es el núcleo del ADR

Cada tarea del banco se clasifica en una de cuatro clases, **antes** de medir:

| clase | cómo se verifica | cuándo aplica |
| --- | --- | --- |
| `numerica` | se extrae el número de la respuesta y se compara con el de la referencia | la referencia es un número o una tupla de números |
| `ejecutable` | se ejecuta el código contra los tests de la tarea | la tarea trae `tests` |
| `estructurada` | se comprueba la forma (número de pasos, orden, campos obligatorios) | la referencia declara `pasos` o un esquema |
| `semantica` | **no hay verificación factual**: se usa el `EmbeddingJudge` | todo lo demás |

**La cuarta clase existe y se declara.** R96 exige que **al menos el 30 %** de las tareas del banco
caigan en las tres primeras. El porcentaje medido se publica en `docs/benchmarks/juez-correccion-v83.md`
con el desglose por clase, y **si no llega al 30 % el check falla** en vez de rebajar el umbral.

## 3 · Lo que este ADR prohíbe

- **Prohibido llamar «corrección» a una similitud de embeddings.** Se llama acuerdo y se escribe.
- **Prohibido añadir el `EmbeddingJudge` como si fuera verificación.** Es el *fallback* declarado.
- **Prohibido subir el peso de la corrección** por encima de 40 % mientras la verificación factual
  no cubra el 30 % de las tareas: subiría el peso de lo que no verifica.
- **Prohibido usar la nota del juez para elegir la respuesta** que luego se puntúa (el oráculo de la
  ronda 81).

## 4 · Relación con el resto de la ronda

**Este ADR no se aplica todavía.** R97 exige que el diagnóstico de coherencia esté cerrado antes de
tocar el juez, y el diagnóstico (ADR 0125) dice que **el cuello de la coherencia es la composición,
no el juez**. La verificación factual queda como la siguiente palanca **después** de la composición,
con su medición, y no como un cambio que se hace porque el prompt lo pida.
