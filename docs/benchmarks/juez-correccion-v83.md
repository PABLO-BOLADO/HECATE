# El juez verifica el hecho · ronda 83

- **Ticket**: T41 del prompt 83
- **Reglas**: R84, R96
- **ADR**: [`0128-judge-correction-vs-agreement.md`](../adr/0128-judge-correction-vs-agreement.md)
- **Código**: `python/hecate/runtime/task_judge_components/correccion.py`

## 1 · La afirmación que se comprueba

El prompt 83 declara: «**el juez mide acuerdo, no corrección. Es un `EmbeddingJudge` con un solo
componente**».

**Ninguna de las dos mitades se sostiene.** El juez es de **tres componentes** con pesos
`correccion 0,4 / razonamiento 0,4 / calibracion 0,2`, y la corrección **no** usa embeddings salvo
como último recurso declarado.

## 2 · Las seis vías, en orden

`puntuar()` recorre estas ramas y **devuelve en la primera que aplica**:

| orden | vía | qué hace | ¿verifica el hecho? |
| ---: | --- | --- | --- |
| 1 | `exacta` | texto normalizado idéntico | **sí** |
| 2 | `exacta` | `numeros_de()`: compara el **último** número de la respuesta con el de la referencia | **sí** |
| 3 | `contencion` | la referencia aparece dentro de la respuesta (1,0) o la respuesta dentro de la referencia (0,5) | **sí** |
| 4 | `contencion` | keywords obligatorias: fracción presente | **sí** |
| 5 | `coseno` | similitud semántica, con el detalle *«no verifica corrección»* | **no** |
| 6 | `sin_referencia` | nota 0 y se declara | **no** |

El comentario del propio código sobre el orden numérico:

> *«Un número: se compara el ÚLTIMO número de la respuesta, que es donde una cadena de pasos deja el
> resultado. Comparar el primero daría por buena una respuesta que empieza con el dato y acaba en
> otra cifra.»*

## 3 · La medición, sobre los dos bancos ciegos

| banco | tareas | con referencia | con keywords | `exacta` | `contencion` | **verificación factual** | `coseno` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ciego-1 | 80 | 80 | 80 | 33 (41,2 %) | 47 (58,8 %) | **80/80 = 100 %** | 0 |
| ciego-2 | 60 | 60 | 60 | 18 (30,0 %) | 42 (70,0 %) | **60/60 = 100 %** | 0 |
| **total** | **140** | **140** | **140** | **51 (36,4 %)** | **89 (63,6 %)** | **140/140 = 100 %** | **0** |

**R96 exige que al menos el 30 % de las tareas usen verificación factual. Se cumple con el 100 %.**

**Cero tareas caen al coseno. Cero tareas se quedan sin referencia.** El `EmbeddingJudge` **no se usa
ni una vez** en estos dos bancos.

## 4 · La debilidad real, que sí existe y es otra

**`contencion` da 1,0 cuando la referencia es una subcadena de la respuesta.** En 89 de las 140
tareas (63,6 %) la nota depende de eso, y **premia la verbosidad**: una respuesta que repite la
referencia y añade una frase incorrecta puntúa **1,0** igual que la respuesta correcta.

> Ejemplo construido sobre la forma del banco: referencia `4`; la respuesta «2 + 2 = 4, aunque podría
> ser 5» **contiene** `4` y puntúa 1,0.

**Ese es el defecto que hay que arreglar, y no es «mide acuerdo».** Es: **la vía de contención no
distingue contener de ser.** Su arreglo es una penalización por material sobrante, y su medición es
un A/B sobre las 89 tareas de esa vía. Queda declarado como el siguiente trabajo del juez, no como un
bug de esta ronda.

## 5 · Qué implica para la ronda

**Ningún cambio en el juez.** R97 prohíbe tocarlo antes de cerrar el diagnóstico de coherencia, y el
diagnóstico dice que el cuello es la composición. Cambiar el juez ahora habría sido tocar la pieza
que **ya funciona** porque un prompt decía que no funcionaba.

| afirmación del prompt | veredicto | evidencia |
| --- | --- | --- |
| «el juez es un `EmbeddingJudge` de un componente» | **falsado** | tres componentes, pesos 40/40/20 en `PESOS` |
| «el juez mide acuerdo, no corrección» | **falsado** | 100 % de verificación factual, 0 % coseno |
| «los ataques fallaron porque el juez no detecta el acierto» | **no sostenido** | el juez detecta el acierto; lo que no hay es composición que detectar |
