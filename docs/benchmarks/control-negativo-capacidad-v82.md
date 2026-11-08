# Control negativo · capacidad

> **Real:** **0,4444**. **Con el supuesto destruido:** **0,0000**. **Desenlace: `efecto real`.**
>
> Banco: [`ciego-1-v82.json`](../../../examples/ciego-1-v82.json) · sello `a64c19bf…` · 80 tareas.
> Regla: **R92** ([ADR 0122](../../adr/0122-negative-control-v82.md)).

## 1 · El supuesto que el eje hace

> *«La tarea informa la respuesta: una célula que acierta en la tarea `m07` acierta porque entendió
> `m07`, y ese acierto es lo que el tejido puede aprovechar que el router no.»*

## 2 · Cómo se destruye

**Emparejar cada tarea con las respuestas de otra tarea.** El juez sigue puntuando contra la
referencia correcta y las células siguen respondiendo; lo que se rompe es la correspondencia. Si el
eje mide lo que dice, nadie debe acertar.

El desplazamiento es **fijo y con semilla** (`SEMILLA = 82`), no un sorteo por tarea: sortear dentro
del bucle deja tareas emparejadas consigo mismas y el barajado se diluye.

## 3 · Las cifras

| | valor |
| --- | ---: |
| señal real | **0,4444** |
| señal con el supuesto destruido | **0,0000** |
| caída | **+0,4444** |
| caída mínima para `efecto real` | 0,05 |
| **desenlace** | **`efecto real`** |

## 4 · La lectura

El eje **mide**. Cuando la respuesta deja de corresponder a la tarea, la ventaja del tejido
desaparece **por completo**: de 4 tareas ganadas a **0**.

Y ese 0 es informativo por sí solo: confirma que las 4 victorias no eran azar del banco. Si el
barajado hubiera dejado 2 o 3, la mitad del eje sería ruido.

## 5 · Lo que este control no prueba

- **No prueba que el tejido sea mejor.** Prueba que el eje distingue. La cifra, 0,4444, está por
  **debajo del empate** de 0,5: el tejido **pierde** donde se le compara.
- **No prueba causalidad.** Dice que la correspondencia tarea↔respuesta participa; no que sea la
  única causa de las 4 victorias.

## 6 · Cómo se reproduce

```bash
.venv/Scripts/python.exe scripts/measure-ejes-v82.py
jq '.ejes.capacidad' examples/control-negativo-v82.json
```
