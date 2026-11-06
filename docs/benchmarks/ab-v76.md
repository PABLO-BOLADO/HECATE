# A/B intercalado de la ronda 76

> Ronda 76, ticket **T39**. Regla **R3** / **R48**.

## 1 · Qué se intercala aquí

En esta ronda no hay dos binarios que comparar —no se adoptó ninguna mejora del motor—, así que lo que
se intercala es el **orden de evaluación** de las dos políticas del banco compuesto:

| | tejido | mejor célula |
| --- | ---: | ---: |
| orden **directo** (tejido primero) | 6 de 40 | 0 de 40 |
| orden **inverso** (célula primero) | 6 de 40 | 0 de 40 |
| **discrepancia** | **0** | **0** |

**La discrepancia es cero exacto.** Si el resultado dependiera del orden, la media sería una propiedad
de la sesión y no de la política. No lo es.

## 2 · Por qué importa aunque no haya mejora que adoptar

La R3 nació de un caso concreto: el prompt 73 reportó «+80 %» en las últimas palancas del motor porque
la base se tomó **una sola vez** al principio y las mejoras al final, con el caché de página caliente.
Al intercalar, `kv_q8_0` pasó de **+42,1 % a −6,2 %**.

En esta ronda el riesgo es el mismo por otra vía: el juez de embeddings carga un modelo de 103
pesos y si la primera política se evalúa antes de que el modelo esté caliente, sale peor. **El orden
inverso lo descarta, y lo descarta con la misma cifra.**

## 3 · Lo que este A/B **no** cubre

- **No compara el tejido contra una célula con dos intentos.** Esa es la comparación que falta para
  descartar que la ganancia sea de longitud de respuesta, y está declarada como pendiente en el
  [ADR 0082](../adr/0082-release-v76.md) §5 y en el [QC del banco](composite-bank-qc-v76.md) §4.
- **No intercala binarios**, porque no se cambió ninguno. La tabla de palancas del motor de la fase 2
  se cierra con cinco `falsado`, y esas sí exigirían intercalado si alguna hubiera ganado.
