# ADR 0094 · La composición es por paso: el tejido encadena pasos, no respuestas

- **Estado:** aceptado, **vinculante**
- **Fecha:** 2026-11-06
- **Cumple:** R69

## 1 · El hecho que obliga

La ronda 77 midió cuánto aporta concatenar las respuestas de dos células comparado con lo que aporta
la mejor de ellas sola. Resultado sobre 61 tareas:

| medida | valor |
| --- | --- |
| tareas en las que concatenar **ayuda** | **10 de 61** |
| tareas en las que concatenar **perjudica** | **51 de 61** |
| holgura mediana (`score_concat − score_mejor_celda`) | **−0,1619** |
| pasos del pool con material a `≥ 0,70` | **30 de 122** (máximo 1,0000) |

**La concatenación resta.** Y no por falta de material: el pool tiene pasos de calidad en el 25 % de
los casos. Resta porque unir dos explicaciones correctas produce un texto que **no es la respuesta a
la tarea compuesta**; es la suma de dos respuestas a dos tareas distintas.

La explicación obvia —que las respuestas son demasiado largas y se diluyen— **se falsificó**:
las respuestas son **8,72×** más largas que las referencias y truncarlas a 40 caracteres **empeora**
(7 → 1 de 59). Una explicación plausible del mecanismo no es una medición.

## 2 · La decisión

**La composición de HECATE es por paso, y se mide por paso.** Cuatro formulaciones, todas
implementadas y todas comparadas en A/B:

| | formulación | cómo compone | cómo se puntúa |
| --- | --- | --- | --- |
| **P1** | concatenar respuestas (la de la ronda 77) | `respuesta_1 + " " + respuesta_2` | el texto unido contra la referencia unida |
| **P2** | **componer y puntuar por paso** | cada paso toma la respuesta de la célula elegida | **cada respuesta contra la referencia de SU paso**, y se agrega |
| **P3** | componer por resultado | el paso 2 recibe el **resultado** del paso 1, no su explicación | el texto final contra la referencia final |
| **P4** | voto calibrado | cada paso lo responde la célula de mayor confianza para ese paso | igual que P2, con la confianza como desempate |

**P2 es la formulación que se adopta si gana**, y esto es lo importante: P2 no cambia qué responde el
sistema, cambia **qué se compara con qué**. La diferencia es la que hay entre preguntar «¿este texto
responde a las dos preguntas a la vez?» y preguntar «¿este texto responde a su pregunta?», dos veces.

**La comparación sigue siendo justa** porque **las dos políticas se puntúan con la misma regla**. Si
la célula sola se puntúa por paso, su nota también sube. Si P2 sube solo al tejido, es que hay un
sesgo en el agregado y se verá en el A/B.

## 3 · El criterio de victoria, escrito antes

`P2` se adopta si y solo si:

- **`score_tejido(P2) > score_tejido(P1) + 0,03`** en el banco ampliado, **y**
- **el número de tareas resueltas del tejido no baja**, **y**
- **no empeora en el banco de validación** (ADR 0093).

Si P2 gana en el ampliado y no en el de validación, se publica como frágil y **no se adopta**.
Si ninguna de las cuatro gana, se publica que la composición por respuesta y por paso, tal como están
implementadas, **no superan a la mejor célula**, y el tejido pierde su razón de ser en este banco.

## 4 · Lo que este ADR prohíbe

- **Prohibido llamar «composición» a concatenar.** La ronda 77 ya midió que resta.
- **Prohibido cambiar la regla de puntuación de una política y no de la otra.** Es el sesgo más fácil
  de introducir y el más difícil de ver en una tabla.
- **Prohibido truncar la respuesta para ver si así compone.** Se midió: empeora.

## Verificación

`python scripts/check-rules.py --solo-composicion`, paso 56 de `verify.sh`: exige que existan las
cuatro formulaciones en `measure-collective-intelligence.py`, que el A/B esté en el informe y que la
formulación adoptada lo esté **con su criterio declarado**.
