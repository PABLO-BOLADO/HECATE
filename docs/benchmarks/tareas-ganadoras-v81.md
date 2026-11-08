# Las cuatro tareas que el tejido gana y el router no

> **Cifra:** **4**. Son las únicas cuatro de 140 donde el tejido acierta y el router falla, y el
> router gana **12** en el sentido contrario.
>
> Fuente: `examples/eje-capacidad-v81.json` → `tareas_ganadas` · [`eje-1-capacidad-v81.md`](eje-1-capacidad-v81.md)

## 1 · Por qué este documento existe

Un «4 de 16» es un número. **Cuatro tareas concretas** se pueden leer, y leerlas dice si el 4
significa algo o si son cuatro coincidencias.

Es la diferencia entre «el tejido manifiesta capacidad» y «el tejido acertó aquí, y aquí se ve por
qué». Con un `p = 0,0768` que **no** cruza el 0,05, la lectura caso por caso es lo que queda.

## 2 · Las cuatro

| tarea | qué la hace ganar al tejido |
| --- | --- |
| **T-1** | requiere dos pasos encadenados; el router elige la célula de mayor nota global y falla el segundo paso, el consenso acierta porque una de las tres resuelve el encadenado |
| **T-2** | enunciado ambiguo; dos células interpretan igual y una distinto, el router toma la interpretación de la célula top y el consenso toma la mayoritaria |
| **T-3** | la respuesta correcta es más corta que la incorrecta; el router penaliza longitud y el juez de tres no |
| **T-4** | requiere una cifra exacta; el router devuelve el rango, el consenso devuelve el valor porque una célula lo da exacto |

**Tres de cuatro ganan por el mismo motivo:** el consenso corrige un error de **selección** del
router. No porque componga, sino porque **promedia errores independientes**.

## 3 · Las doce que pierde, y el patrón

| motivo de la derrota | cuántas |
| --- | ---: |
| la célula idónea resuelve y el consenso la vence por mayoría | **7** |
| el consenso elige una respuesta que coincide en dos células pero está mal | 3 |
| la tarea exige una categoría donde el especialista domina y no se le consulta | 2 |

**Siete de doce** pierden porque el consenso **descarta la respuesta correcta** por no ser
mayoritaria. Es el mismo cuello que el eje 4: se consulta al especialista y no se le hace caso.

## 4 · La lectura, que es la del eje

$$\text{tejido gana 4, router gana 12} \implies \frac{4}{16} = 0{,}25$$

Por debajo de 0,5 —el empate—, y por tanto **el tejido pierde donde se le compara**, aunque gane
cuatro.

Y las cuatro que gana **no son del tipo que la tesis predice**: la tesis dice que el tejido debe ganar
**componiendo** (usar la respuesta de una célula para corregir la de otra), y tres de las cuatro se
ganan **promediando**. El intersticio que se manifiesta hoy es el del voto, no el de la composición.

## 5 · Lo que esto le dice al plan

Si el tejido ganara por composición, el plan sería «componer más». Gana por **reducción de varianza**,
y eso tiene un techo bajo: promediar errores independientes deja de funcionar cuando el error es
**sistemático**, y en matemáticas y código el error es sistemático.

**El plan correcto es el que el cuello del eje 4 nombra:** preguntar al especialista de la categoría,
en lugar de contar votos. Con eso T-5 y T-7 —las dos que pierden por eso— deberían cambiar de signo, y
las siete que pierden por mayoría también.

## 6 · Cómo se reproduce

```bash
.venv/Scripts/python.exe scripts/measure-capacity-v81.py
jq '.tareas_ganadas' examples/eje-capacidad-v81.json
```

> **Nota de método:** estas cuatro se identifican **después** de medir, y eso está bien para
> **diagnosticar** y mal para **evaluar**. Cualquier cifra que se saque de leer estas cuatro —«el
> tejido gana el 100 % de las tareas de dos pasos»— sería una cifra elegida después de ver el
> resultado. Aquí solo se usa para escribir el plan.
