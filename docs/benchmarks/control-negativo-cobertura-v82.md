# Control negativo · cobertura por unidad de cómputo

> **Real:** **0,4205**. **Con el supuesto destruido:** **0,0000**. **Desenlace: `efecto real`.**
>
> Banco: [`ciego-1-v82.json`](../../../examples/ciego-1-v82.json) · sello `a64c19bf…` · 80 tareas.
> Regla: **R92** · [ADR 0122](../../adr/0122-negative-control-v82.md).

## 1 · El supuesto que el eje hace

> *«Los tokens gastados producen los aciertos que producen: si el tejido gasta 5,4952 tareas por
> 1 000 tokens y el router 13,0678, la diferencia es de la arquitectura y no del azar.»*

## 2 · Cómo se destruye

**Emparejar cada tarea con las respuestas de otra tarea**, igual que en capacidad. Los **tokens se
quedan**: son los reales que gastó cada arquitectura. Lo que se rompe es que los aciertos
correspondan a la tarea que se está midiendo.

> El primer intento **intercambiaba** los tokens de las dos arquitecturas, y el resultado fue
> **1,0000**: le daba al tejido el cómputo del router y convertía su desventaja en ventaja. Un
> intercambio no es un barajado. Se corrigió y está documentado en el ADR 0122 §7.

## 3 · Las cifras

| | valor |
| --- | ---: |
| tejido | **5,4952** tareas / 1 000 tokens |
| router | **13,0678** tareas / 1 000 tokens |
| razón | **0,4205** |
| señal con el supuesto destruido | **0,0000** |
| caída | **+0,4205** |
| **desenlace** | **`efecto real`** |

## 4 · La lectura

El eje **mide**. Sin correspondencia entre tarea y respuesta, la cobertura cae a 0 en las dos
arquitecturas y la razón no tiene nada que comparar.

Y la cifra real es **mala**: el tejido cubre **el 42 %** de lo que cubre el router por unidad de
cómputo. Consulta tres células y resuelve casi lo mismo, así que paga el triple por el mismo
resultado. Es el cuello del **coste del consenso**.

## 5 · Lo que este control no prueba

- **No separa coste de acierto.** Un eje de cobertura siempre mezcla las dos cosas; lo que se
  comprueba es que la mezcla depende del banco.
- **No dice cuál de las dos arquitecturas gasta mejor.** Dice que en este banco el tejido gasta más
  por lo mismo.

## 6 · Cómo se reproduce

```bash
.venv/Scripts/python.exe scripts/measure-ejes-v82.py
jq '.ejes.cobertura_coste' examples/control-negativo-v82.json
```
