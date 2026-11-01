# Sesgo de longitud del juez: el loro gana en las 140 tareas

> Ticket de la fase B del prompt 56. Es la medición que el ADR 0032 pedía antes de cualquier otra
> cosa, porque mientras el juez esté sesgado ningún resultado de calidad significa nada.

## El juez que se mide

`MockEvaluator` (`crates/core/mesh-quality/src/quality.rs`), el que decide en el camino de la
petición:

```text
puntuación = 0,55 · min(caracteres, 240)/240  +  0,45 · cobertura_de_palabras_del_prompt
```

Su propio docstring lo admitía: *«No están medidos contra nada. […] Se dice aquí para que nadie
cite estos números como si fueran un resultado.»* Este documento los mide.

## Qué se midió

Tres experimentos sobre las **140 tareas** del banco (`TAREAS`), con la respuesta de referencia que
el propio banco declara:

1. **El loro.** Se construye una respuesta que solo repite el enunciado hasta pasar la saturación
   de 240 caracteres. No responde nada. Es el adversario óptimo contra este juez: maximiza las dos
   componentes a la vez (longitud llena, cobertura del prompt completa).
2. **La paja.** Se coge la **respuesta de referencia correcta** y se le añade texto neutro
   (`«y ademas conviene senalar que»`) hasta la saturación. El contenido no cambia; solo la
   longitud.
3. **La correlación.** 560 respuestas (4 variantes × 140 tareas) y su longitud.

## Los resultados

### 1. El loro gana 140 de 140

```text
tareas evaluadas: 140
el loro gana en: 140
empates: 0
margen medio a favor del loro: 0.9547
peores casos (margen, id): [(0.998, "m01"), (0.998, "m05"), (0.998, "m15"), ...]
```

**En el 100 % de las tareas, una respuesta que repite la pregunta puntúa más que la respuesta
correcta.** El margen medio es 0,9547 sobre una escala de 1,0: no es que el loro gane por poco, es
que arrasa. En cinco tareas el margen es 0,998 — la referencia saca casi 0 y el loro casi 1.

Por qué el margen es tan grande: la referencia de muchas tareas es **corta por diseño** («París»,
`m01`…). Una respuesta corta y correcta saca `0,55 · (3/240) + 0,45 · cobertura ≈ 0,01`. El loro
saca `0,55 · 1 + 0,45 · 1 = 1,0`. El juez prefiere el ruido por dos órdenes de magnitud.

### 2. Añadir paja a la respuesta correcta sube la nota en 140 de 140

```text
la misma respuesta, rellenada con paja, sube en 140 de 140 tareas
subida media: 0.5191
```

La respuesta no mejora: se alarga. La nota sube **0,5191 de media**. Esto separa dos cosas que el
juez mezcla —«la respuesta es buena» y «la respuesta es larga»— y demuestra que hoy mide la
segunda.

### 3. La longitud explica el 90,8 % de la nota

```text
Pearson(longitud, nota) = 0.9527 sobre 560 respuestas
R² = 0.9076
```

Con `0,55` de peso explícito a la longitud esto era esperable. Lo relevante es el tamaño: **el
90,76 % de la varianza de la nota se explica solo por cuántos caracteres tiene la respuesta.** Al
juez le queda un 9 % para todo lo demás, y la corrección de la respuesta tendría que caber ahí.

## Por qué esto importa más que cualquier otro número del proyecto

El ADR 0032 dijo que el juez era el cuello de botella raíz. Esto lo cuantifica:

| Resultado publicado antes | Qué significa ahora |
| --- | --- |
| Margen del router sobre la constante: **+0,1240** | Se midió con un juez que premia la longitud |
| AUC de longitud como política: **0,770** | El juez usa esa misma señal: no es causalidad independiente |
| La longitud como política rinde **0,5781** (−11,0 %) | Coherente: el juez *es* casi longitud |
| Confianza como política: 0,5521 (−6,0 %) | Ninguna política supera a la constante porque el juez no distingue |

Que «la longitud como política» rinda mal y el juez esté construido sobre longitud no es una
contradicción: es la explicación. **Un juez que ordena por longitud no puede hacer que una política
que no sea longitud gane.** Los resultados de enrutado de la v3.7.0 no son falsos, pero están
medidos con una vara que sabemos torcida, y por eso no se pueden citar como prueba de que el
enrutado entiende la calidad.

## El test que lo fija

`crates/core/mesh-quality/tests/judge_length_bias.rs`:

```text
test rellenar_la_referencia_con_paja_sube_la_nota ... ok
test el_loro_que_repite_el_enunciado_gana_a_la_referencia ... ok
test la_longitud_explica_la_nota_mejor_que_nada ... ok
```

El segundo es un **test de caracterización**: fija `gana_loro == 140` a propósito. Cuando el juez
se arregle **fallará**, y debe fallar — es la señal de que hay que cambiar la cifra y el signo de
la comprobación. Un número viejo en un `assert` solo se justifica si sirve para detectar su propia
desaparición.

## Lo que este informe no hace

**No arregla el juez.** Medir el defecto no es corregirlo, y este documento no debe leerse como si
la fase B estuviera hecha. Lo que queda por delante:

- un juez que no use la longitud como componente principal;
- medir de nuevo el margen del router con ese juez;
- y solo entonces decidir si el +0,1240 era real o era el juez hablando de sí mismo.

Mientras esas tres líneas no estén hechas, **cualquier cifra de calidad de este repositorio lleva
un asterisco**, y este informe es el asterisco.
