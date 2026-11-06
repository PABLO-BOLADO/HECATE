# Validación de la banda 0,60 en un banco independiente — **no se reproduce**

- **Regla:** R57 y R59, más la obligación de la R63 de que la banda 0,60 se confirme **cada ronda**.
- **Artefactos:** `examples/composite-bank-v77-val.json` (49 tareas),
  `examples/collective-intelligence-v77-val.json`, `examples/negative-control-collective-v77-val.json`.
- **Reproducir:** `python scripts/measure-collective-intelligence.py --por-par 5 --desde 6 --invertir-pares --sufijo v77-val`

## 0 · La respuesta, antes que nada

| banco | tejido | mejor célula | solo tejido | `p` | veredicto |
| --- | --- | --- | --- | --- | --- |
| principal (61 tareas) | **7** | 0 | 7 | **0,0078** | confirmada |
| **validación (49 tareas)** | **1** | 0 | 1 | **0,5000** | **no confirmada** |

**La ventaja del tejido no se reproduce en un banco construido con otras tareas.** Con **una** tarea
a favor sobre 49, el test de pares discordantes da `p = 0,5` — exactamente el azar. Y hay un dato que
lo remacha: **el control negativo barajado alcanza 1 en su máximo, que es el valor real.** En el banco
principal el real (7) superaba el máximo de 20 barajados (3); aquí **empata con el máximo**.

## 1 · Qué es distinto en este banco, y qué no

| | banco principal | banco de validación |
| --- | --- | --- |
| tareas por par | 6 | 5 |
| tareas de origen | las 6 primeras de cada categoría | **las 5 siguientes** (salta las 6 primeras) |
| orden del par | `(a, b)` | **`(b, a)`** |
| respuestas de las células | las 840 medidas | **las mismas 840 medidas** |
| candidatas construidas | 84 | 70 |
| compuestas reales | 61 | **49** |
| descartadas por `celula_sola_puede` | 23 | 21 |

**Lo que cambia son las tareas y el orden de los pasos. Lo que no cambia es el pool de respuestas.**
Esto hay que decirlo porque acota lo que el experimento prueba: **no es un banco con modelos nuevos**,
es un banco con **tareas nuevas sobre las mismas respuestas ya medidas**. Es una validación del banco,
no del pool.

**Y por eso el resultado negativo es incómodo de una forma concreta:** si la ventaja viniera de la
composición —que es lo que la tesis afirma—, tendría que aparecer también con otras tareas del mismo
pool. No aparece.

## 2 · Las tres configuraciones, y el dato que nadie esperaba

| configuración | principal (61) | **validación (49)** |
| --- | --- | --- |
| **Specialist fijo** | 0,0000 · 0 resueltas | 0,0000 · 0 resueltas |
| **Multipotencial** | 0,4190 · 0 resueltas | **0,3923** · 0 resueltas |
| **Híbrido dinámico** | 0,4590 · **7** resueltas | **0,3909** · **1** resuelta |

**En el banco de validación el híbrido PIERDE el score contra la multipotencial: 0,3909 frente a
0,3923, una diferencia de −0,0014.** Gana en resueltas (1 frente a 0), pero eso es una tarea.

Esto es el resultado más importante de la ronda y hay que escribirlo sin adornos: **el criterio de la
R64 —el híbrido debe ganar a A y a B en ≥ 2 de 3 dimensiones con `p < 0,05`— no se cumple en este
banco.** Gana a Specialist fijo (0,0000, que no sirve ningún paso) y **no gana a la multipotencial**.

## 3 · Qué significa, sin elegir la interpretación cómoda

Hay tres lecturas y las tres se publican:

1. **El resultado del banco principal es frágil.** 7 de 61 con `p = 0,0078` en un banco y 1 de 49 con
   `p = 0,5` en otro del mismo pool. La lectura honesta es que **la ventaja depende de las tareas
   concretas**, no de una propiedad estable del tejido.
2. **La validación no es completamente independiente, y eso la hace más dura, no menos.** Al usar
   las mismas 840 respuestas, las tareas del banco de validación **no pueden** encontrar capacidades
   que el pool no tenga. Si la ventaja del banco principal viniera de que esas 7 tareas concretas
   caen en el hueco entre dos células, es esperable que otras tareas no caigan en ese hueco. Eso no
   rescata el resultado: lo **acota**.
3. **El banco principal no está mal construido.** Sus 61 tareas cumplen `celula_sola_puede = false`;
   el control negativo barajado no reproduce la ventaja. Lo que falla es la **generalización**, no la
   medición.

**Lo que NO se puede escribir:** que la inteligencia colectiva está confirmada y callar este banco.
La R63 exige que la banda 0,60 se confirme **cada ronda**, y esta ronda tiene dos mediciones que no
coinciden. Se publican las dos y el veredicto de la ronda es el que corresponde: **la banda 0,60 se
confirma en el banco principal y no se confirma en el de validación.**

## 4 · Consecuencia sobre el release

La R59 dice que solo hay dos resultados publicables y que el primero exige `p < 0,05` **sobre ≥ 20
tareas**. Aquí hay dos mediciones del mismo concepto con signos distintos, y eso **no es** un `sí`
sin matices: es un `sí` condicionado al banco.

Por tanto, y esto se decide en el ADR 0090 con la tabla delante:

- **no se puede publicar «inteligencia colectiva confirmada»** sin la frase «en el banco principal;
  no se reproduce en el banco de validación»;
- la R38 ya está incumplida por otras razones (ver `capacity-delta-v77.md`), así que el release es
  `v4.1.2` de todos modos;
- y la ronda 78 tiene una pregunta nueva y más importante que la banda 0,70: **¿por qué la ventaja no
  se reproduce?** Eso se abre como ticket con dueño, no como nota al pie.

## 5 · Lo que sí queda demostrado

1. **El instrumento funciona y sabe dar un no.** Un arnés que solo produce resultados favorables no
   es un instrumento; este acaba de producir un `p = 0,5` sobre el mismo código que produjo un
   `p = 0,0078`.
2. **El control negativo sigue siendo el guardián correcto.** En el banco principal el real supera
   el máximo de 20 barajados; en el de validación lo empata. Esa coincidencia entre «no significativo»
   y «el barajado lo alcanza» es la señal de que el cero es real y no un artefacto del test.
3. **La política «todo specialist fijo» vale 0,0000 en los dos bancos**, con un pool de un solo
   especialista. Ese dato sí es estable y sostiene una conclusión de diseño: **un pool con un único
   especialista no puede cubrir un banco que exige dos capacidades por tarea**, sirva o no la
   composición para ganar a la multipotencial.
