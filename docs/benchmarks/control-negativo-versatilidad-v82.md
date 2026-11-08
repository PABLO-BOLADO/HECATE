# Control negativo · versatilidad

> **Real:** **0,0000**. **Con el supuesto destruido:** **0,0000**. **Desenlace: `fragil`.**
>
> Banco: [`ciego-1-v82.json`](../../../examples/ciego-1-v82.json) · sello `a64c19bf…` · 80 tareas.
> Regla: **R92** · [ADR 0122](../../adr/0122-negative-control-v82.md).

## 1 · El supuesto que el eje hace

> *«El tejido supera a la mejor célula en categorías distintas porque **generaliza**; si las
> categorías se asignaran al azar, esa ventaja desaparecería.»*

## 2 · Cómo se destruye

**Permutar las categorías de las tareas.** Las respuestas no cambian y las notas no cambian; lo que
cambia es a qué categoría pertenece cada tarea.

## 3 · Las cifras

| | valor |
| --- | ---: |
| categorías ganadas | **0 de 2 exigidas** |
| señal real | **0,0000** |
| señal con el supuesto destruido | **0,0000** |
| caída | 0,0000 |
| **desenlace** | **`fragil`** |

## 4 · Por qué `fragil` y no `artefacto`

Un eje que ya vale **0** no puede caer. Un barajado que lo deje en 0 no prueba nada: el eje está en
el suelo antes de tocar nada.

Por eso la versatilidad **invierte la comprobación**: lo que se prueba no es que la señal caiga, sino
que el barajado **no fabrique victorias**. Si al permutar categorías el tejido «ganara» alguna, esas
victorias serían ruido, y el eje sería un artefacto.

| condición | resultado |
| --- | --- |
| ¿el barajado fabrica victorias? | **no** (sigue en 0) |
| ¿hay alguna victoria que perder? | **no** |
| **desenlace** | **`fragil`** |

## 5 · La lectura

El eje **no está roto**: está **vacío**. El tejido no gana ninguna de las dos categorías exigidas, y
con 0 no hay nada que un control pueda tumbar.

Y hay un dato de contexto que importa: el tejido **sí gana una categoría** en el banco de la ronda
81 —depuración, por 0,0189—, que **no es de las exigidas**. La versatilidad no está en cero porque el
sistema no sepa ganar: está en cero porque **no gana donde se le exige**.

### El cuello, con nombre

**El pool tiene dos `Specialist` y el tejido no los aprovecha.** `llama-3.2-3b` domina matemáticas y
código, `qwen2.5-3b` domina conocimiento, y el consenso elige por mayoría en lugar de preguntar al
especialista de la categoría.

## 6 · Qué haría falta para que este control fuera `efecto real`

Que el tejido **ganara al menos una categoría exigida**. En ese momento habría una victoria que
perder y el barajado sería informativo.

**Es el mismo plan que el cuello pide**: composición por categoría en lugar de voto plano. Cuando el
eje se mueva de 0, su control pasa a tener algo que medir.

## 7 · Cómo se reproduce

```bash
.venv/Scripts/python.exe scripts/measure-ejes-v82.py
jq '.ejes.versatilidad' examples/control-negativo-v82.json
```
