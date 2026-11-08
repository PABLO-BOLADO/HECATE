# ADR 0148 · El juez se audita contra un humano que no ha visto su nota

- **Estado**: aceptado
- **Fecha**: 2026-11-09
- **Ronda**: 87
- **Reglas**: R120, R84, R111

## Contexto

La ronda 86 arregló el juez y mide **92,02 %** de acierto contra 263 referencias numéricas. Pero ese
92 % se mide **con el propio juez**: se comprueba que su respuesta final coincide con la referencia,
que es la definición de su trabajo. Un juez que se comprueba a sí mismo confirma su criterio, no su
corrección.

R84 exige que el juez distinga **acuerdo** de **corrección**: corrección 40 %, razonamiento 40 %,
calibración 20 %. Hoy solo la primera tiene una medición contra algo externo, y ese algo externo es
aritmética, no un juicio.

## Opciones consideradas

| opción | motivo del descarte |
| --- | --- |
| **A** · confiar en el 92,02 % porque el cálculo es exacto | mide acierto numérico, no corrección de razonamiento |
| **B** · usar un modelo grande como juez de referencia | sustituye un juez por otro sin suelo declarado |
| **C** · 21 respuestas etiquetadas a mano, a ciegas | **elegida** |

## La decisión

**21 respuestas etiquetadas a mano**: 3 por categoría × 7 categorías.

El procedimiento tiene tres condiciones que lo hacen valioso:

| condición | por qué |
| --- | --- |
| el humano **no ve la nota del juez** antes de decidir | si la ve, la etiqueta se ancla y mide acuerdo |
| la etiqueta es **corrección**, no coincidencia con la referencia | `correcta` / `incorrecta` / `parcial`, con el razonamiento a la vista |
| las 21 se eligen **por sorteo con semilla declarada**, no a mano | elegir las dudosas infla la discrepancia; elegir las fáciles la esconde |

El artefacto publica:

- la tabla de las 21 con `veredicto_humano`, `veredicto_juez` y `coincide`;
- **la matriz de confusión**, no solo el porcentaje: un juez que dice «correcta» siempre y acierta el
  70 % no distingue nada;
- el **acuerdo observado** y el **kappa**, porque el acuerdo bruto se infla cuando una clase es
  mayoritaria.

## Consecuencias

- Si el kappa es bajo, **el juez no se usa para decidir capacidad** y la ronda lo declara: es un
  cuello con nombre, no un número que se esconde.
- Los 21 juicios se guardan con su fecha. Re-etiquetar después de ver la nota del juez invalida la
  auditoría.
- R84 queda con sus tres partes: corrección (esta auditoría), razonamiento (40 % del peso del juez),
  calibración (20 %). La tercera sigue sin medición externa y se declara.
