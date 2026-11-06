# Qué tareas gana el tejido, y con qué composición

- **Regla:** R57 · análisis de la composición.
- **Fuente:** `examples/collective-intelligence-v77.json` cruzado con `examples/composite-bank-v77.json`.
- **Pregunta:** de las 7 tareas que solo resuelve el tejido, ¿qué tienen en común?

## 1 · Las siete tareas, con su composición

| tarea | par de capacidades | tejido | mejor célula | margen |
| --- | --- | --- | --- | --- |
| **X-047** | creatividad + depuración | **0,7493** | 0,4948 | **+0,2545** |
| X-039 | conocimiento + depuración | 0,6729 | 0,5058 | +0,1671 |
| X-075 | depuración + razonamiento | 0,6602 | 0,5756 | +0,0846 |
| X-021 | código + razonamiento | 0,6484 | 0,5583 | +0,0901 |
| X-045 | creatividad + depuración | 0,6332 | 0,4970 | +0,1362 |
| X-057 | creatividad + razonamiento | 0,6253 | 0,5445 | +0,0808 |
| X-063 | creatividad + uso de herramientas | 0,6099 | 0,5923 | +0,0176 |

**El margen mediano es +0,0901.** La mejor (X-047, +0,2545) tiene un margen grande; la peor (X-063,
+0,0176) está tan cerca del umbral que un cambio de juez la movería.

## 2 · Qué pares funcionan

| par | tareas |
| --- | --- |
| **creatividad + depuración** | **2** |
| código + razonamiento | 1 |
| conocimiento + depuración | 1 |
| creatividad + razonamiento | 1 |
| creatividad + uso de herramientas | 1 |
| depuración + razonamiento | 1 |

**`creatividad` aparece en 4 de las 7 y `depuración` en 3.** No es casualidad y tiene una explicación
mecánica: la respuesta de una tarea creativa es **una frase corta y distinta de la del otro paso**, y
la de depuración es **una explicación concreta**. Concatenar dos respuestas de forma y longitud
distintas se parece más a la solución esperada —que también son dos textos distintos concatenados—
que concatenar dos respuestas de la misma familia.

**Esto es una propiedad del banco, no del tejido.** La solución esperada es la concatenación de las
dos referencias; un tejido que junta dos respuestas heterogéneas se acerca más a esa forma que una
célula sola, que responde a los dos pasos con el mismo estilo. **La ganancia medida puede ser, en
parte, una ganancia de formato.**

## 3 · Por qué esto importa para interpretar el 7 de 61

Si la ventaja viniera de que el tejido **compone conocimiento**, el par de capacidades daría igual:
sería «sabe las dos cosas a la vez». Si viene de que **el tejido produce dos textos heterogéneos**
—uno por paso—, entonces mide una propiedad de la concatenación.

Los datos no permiten decidir entre las dos explicaciones con lo que hay, y **por eso se publican las
dos**. Lo que sí dicen es que la explicación de formato es **compatible** con el resultado y con el
hecho de que la banda 0,70 solo se mueva una vez.

**La comprobación que haría falta** —y que se abre como ticket, no como promesa— es un banco donde
los dos pasos tengan **el mismo estilo de respuesta** (dos explicaciones, o dos frases). Si el tejido
sigue ganando ahí, la composición es real; si deja de ganar, la ganancia era de formato.

## 4 · Las diez tareas más cerca del umbral y no resueltas

| tarea | tejido | mejor célula |
| --- | --- | --- |
| X-003 | 0,5997 | 0,5997 |
| X-036 | 0,5790 | 0,5808 |
| X-081 | 0,5726 | 0,5108 |
| X-017 | 0,5643 | 0,5954 |
| X-031 | 0,5605 | 0,5661 |
| X-033 | 0,5458 | 0,5458 |

**X-003 y X-033 dan exactamente lo mismo para el tejido y para la célula (0,5997 y 0,5458).** Eso
ocurre cuando los dos pasos los gana la misma célula, y es la comprobación de que el banco contiene
tareas donde «componer» y «no componer» son la misma operación. **No es un defecto del banco** —la
tarea sigue siendo válida: ninguna célula llega a 0,60 sola— pero sí explica por qué el techo de la
banda 0,60 está donde está.

Y hay tres casos (**X-036, X-017, X-031**) donde **la célula sola puntúa MÁS que el tejido**. Es la
prueba de que componer no es monótono: a veces juntar dos respuestas correctas produce un texto que
se parece menos a la referencia que una respuesta sola.
