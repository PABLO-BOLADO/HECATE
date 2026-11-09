# El protocolo del verificador cruzado (T22)

> La quinta capacidad del intersticio: **corrección mutua**. Las otras cuatro —composición,
> consenso, exploración paralela, auto-corrección— se han implementado como votación. Esta **no
> vota**: descarta.

## 1 · Qué hace, en una frase

Una candidata **A** se acepta si **su propia respuesta se sostiene** y **alguna otra célula la
confirma sin que la corrijan**. No se promedia nada y no se elige por nota.

## 2 · Las tres condiciones, y por qué las tres son obligatorias

| condición | qué impide | qué pasaría sin ella |
| --- | --- | --- |
| `verifica_interno(A)` | que se acepte una respuesta que se contradice a sí misma | se aceptaría una cuenta que no cierra |
| `corroboraciones >= 1` | que esto sea una selección con un filtro | sería `seleccion` con otro nombre |
| la candidata **no queda en minoría** | que gane la de mayor confianza aunque la corrijan | la confianza declarada se convierte en verdad |

La tercera condición se midió y **cambió el diseño**. La primera versión pedía unanimidad
(`contradicciones == 0`), y con tres células —dos que coinciden, una que discrepa— la discrepante
contradice a **las dos correctas**, así que **ninguna** candidata podía tener cero contradicciones y
la única salida era el fallback. Un mecanismo que solo puede devolver el fallback no es un mecanismo.

La condición honesta es de **mayoría contando el voto de la propia candidata**:

```
corroboraciones >= 1   y   corroboraciones >= contradicciones
```

| reparto | ¿compone? | por qué |
| --- | --- | --- |
| 1 corrobora, 0 contradicen | **sí** | contraste real |
| 2 corroboran, 1 contradice | **sí** | la mayoría corrige a la discrepante |
| 1 corrobora, 1 contradice | **no** | un empate no es una corrección |
| 0 corroboran, cualquiera | **no** | no hay contraste: es selección |

## 3 · Las tres cosas que el verificador no puede hacer

| prohibido | por qué | cómo se comprueba |
| --- | --- | --- |
| leer `referencia` de la tarea | sería un **oráculo**: acertaría en el banco y no trasladaría nada | test que lee el **texto** de `verificador*.py` y exige 0 coincidencias, con la palabra construida por concatenación para que no se acuse a sí mismo |
| leer `keywords` de la tarea | idem | idem, un caso por palabra |
| devolver la respuesta de una célula y llamarlo intersticio | viola R95 | `celulas_usadas` se publica **por tarea** y vale **1** cuando no hubo contraste |

**El control tiene control**: un test escribe en `tmp_path` un fichero que sí nombra la palabra
prohibida y comprueba que el detector lo encuentra. Sin eso, el control podría estar mirando una ruta
que no existe y pasar siempre.

## 4 · Qué comprueba cada verificador

### `verificador_matematicas.py`

Tres imposibles que se ven **desde dentro**, sin conocer el resultado:

1. **La cuenta no cierra.** `3 x 5 + 2 = 20` — se recalcula la izquierda.
2. **El valor sale de rango.** Un porcentaje de `140 %`.
3. **El reparto no cuadra.** «cinco cajas de treinta» implica 150; si concluye 100, se contradice.

El evaluador es un **descenso recursivo** con precedencia y paréntesis. **No usa `eval`**: la
respuesta es texto de entrada y no hace falta ejecutarla para sumar cinco números.

**Dos defectos que se encontraron midiendo:**

- El patrón del reparto pedía **dígitos**, así que «cinco cajas de treinta» **pasaba el control por
  no poder leerla**. Un instrumento que no ve el caso que debe cazar no lo caza. Se añadió la
  conversión de numerales escritos.
- `_evaluar` trataba `x` como multiplicación pero la igualdad `3 x 5 + 2 = 17` **no tenía marcador de
  conclusión** y se descartaba por no concluir. Una igualdad aritmética **es** una conclusión: se
  añadió `=` a los marcadores.

### `verificador_razonamiento.py`

1. **No concluye.** Sin marcador de conclusión no hay nada que verificar.
2. **Universal contra negativo sobre el mismo sujeto.** «todos los nodos responden» y «ningún nodo
   responde».
3. **Conclusión circular.** La conclusión no añade ninguna palabra de contenido.

**Dos defectos que se encontraron midiendo:**

- Partía frases solo por puntuación, así que dos cuantificadores unidos por «y» caían en la **misma
  frase** y el cruce de contenidos salía no vacío **por construcción**: toda respuesta con un
  universal y un negativo en la misma oración se descartaba. Se parte también por conjunciones.
- Comparaba palabras exactas, así que «todos los **nodos** responden» contra «ningún **nodo**
  responde» —la contradicción más obvia que existe— **no se veía**. Se compara por raíz, con suelo de
  tres letras.

## 5 · El alcance, declarado

Solo **matemáticas** y **razonamiento** tienen una comprobación que se sostenga sin oráculo. En
código, conocimiento y creatividad no existe: comprobar que un programa compila exige ejecutarlo, y
comprobar que un dato es cierto exige consultarlo.

**Esas categorías quedan fuera del alcance del método y no componen.** Se declara en el artefacto, no
se rellena. La versión anterior las dejaba caer a `False` porque el control general pide una cifra
afirmada: el resultado era el mismo **por casualidad**, y un acierto por casualidad no se puede
publicar como criterio.

## 6 · El artefacto que lo hace verificable

`examples/verificacion-v89.json`, una fila por tarea, con `celulas_usadas` **entero**:

| campo | qué es |
| --- | --- |
| `celulas_usadas` | cuántas células **sostienen** la respuesta aceptada. Vale **1** si no compone |
| `celulas_contrastadas` | cuántas se **miraron**. No suma, y va aparte para que la diferencia se vea |
| `corroboraciones` / `contradicciones` | el reparto del contraste |
| `verifica_interno` + `motivo_interno` | el veredicto de la comprobación y **por qué** |
| `resuelta` | si el valor aceptado coincide con la referencia. Se puntúa **después**, nunca para verificar |

`celulas_usadas` y `celulas_contrastadas` son **dos columnas distintas a propósito**. Publicar 3 en
una fila cerrada por `seleccion_fallback` haría que `resueltas_con_2_o_mas_celulas` contase tareas que
el método no resolvió contrastando: sería el cociente con el denominador elegido después de ver el
numerador, que es el error de la ronda 80.

## 7 · La tabla de cierre, con sus dos columnas

| columna | qué cuenta |
| --- | --- |
| `resueltas_totales` | lo que el método resuelve, con una célula o con varias |
| **`resueltas_con_2_o_mas_celulas`** | lo que resuelve **contrastando**: lo único que cuenta para R95 |

La segunda **puede ser menor** que la primera, y la diferencia se publica: es la medida de cuánto del
resultado es tejido y cuánto es router.

## 8 · Lo que se midió, y salió negativo

Sobre las **respuestas reales** de `examples/emergence-raw.json` (100 tareas × 3 células):

| política | resueltas |
| --- | ---: |
| `seleccion` | **37** |
| `verificacion_cruzada` | **37** |
| `consenso_numerico` | 35 |

**Y la ablación que decide** —quitar el verificador— **no degrada: 37 → 37**. Por R106, eso significa
que **el verificador no hace nada en este banco**, y así se publica: `veredicto: fragil`.

Que la ablación de una sola célula sí baje (37 → 35) mide el **pool**, no el método: tener tres
células acierta más que la mejor sola, y eso es la mitad de «suma» del teorema. Confundir las dos
cosas sería atribuir al intersticio lo que aporta la unión.
