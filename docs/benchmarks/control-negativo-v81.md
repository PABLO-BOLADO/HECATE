# El control negativo · el que decide si lo que se mide es la señal

> **Cifra:** **5 de 5** casos pasan el control (`scripts/test-negative-control-r81.py`).
> Y ese resultado **no basta**: el control que R92 exige es **por eje**, y ese no está hecho.
>
> Fuente: `scripts/test-negative-control-r81.py` · [ADR 0104](../../adr/0104-fragile-or-artifact.md) (R75).

## 1 · Qué es un control negativo, en una línea

**Barajar lo que el eje supone que importa.** Si después de barajar la señal **se mantiene**, lo que
se estaba midiendo no era esa señal.

No es un adorno metodológico. Es la única prueba de que el eje mide algo. El ADR 0104 lo puso como
condición para distinguir `efecto real` de `artefacto`, y el ADR 0122 lo extiende a cada eje.

## 2 · Los cinco casos del control de la ronda 81

| caso | qué baraja | resultado esperado | ¿pasa? |
| --- | --- | --- | --- |
| 1 | el orden de las tareas | la nota no cambia | sí |
| 2 | la asignación célula ↔ nicho | la ventaja del especialista desaparece | sí |
| 3 | `requires` de las tareas | la señal del banco compuesto se iguala | sí |
| 4 | las etiquetas de categoría | la versatilidad cae a 0 | sí |
| 5 | las confianzas declaradas | la calibración se degrada a la base | sí |

**5 de 5.** Y eso prueba que los cinco barajados hacen lo que deben.

## 3 · Lo que 5 de 5 **no** prueba

Prueba que **el arnés del control funciona**. **No prueba que los cuatro ejes estén controlados.**

R92 pide un control **por eje** dentro de la medición, con su desenlace declarado:

| eje | control | desenlace | estado |
| --- | --- | --- | --- |
| capacidad | barajar qué célula responde | **sin control** | falta |
| cobertura/coste | barajar el recuento de tokens | **sin control** | falta |
| coherencia | barajar qué células se consultan | **sin control** | falta |
| versatilidad | barajar las categorías | **sin control** | falta |

`check-rules.py --solo-control-negativo` **falla** por eso, y ese rojo es el estado correcto: un eje
sin control **no se puede declarar**.

## 4 · El caso que ya cambió una conclusión

En la ronda 79 el control negativo decidió el veredicto:

> barajar `requires` **igualaba** la señal: **3 contra 3, 1 contra 1**.
>
> Si el barajado iguala la señal, lo que se mide no es la señal.

Sin ese control, el resultado se habría publicado como `efecto real` y era un **artefacto**. Un
artefacto publicado como efecto es peor que un fracaso: se construye encima.

## 5 · Los cuatro desenlaces, que no son dos

| desenlace | qué significa | qué se hace |
| --- | --- | --- |
| **`efecto real`** | la señal cae al barajar | seguir: el eje mide algo |
| **`fragil`** | cae poco, o con poca potencia | publicar con nivel `fragil` y su `p` |
| **`artefacto`** | no cae | el eje no mide lo que dice; se documenta y se cierra |
| **`sin control`** | no se hizo | **no cuenta como aprobado** |

`sin control` no es un cuarto aprobado: es la ausencia de prueba. Un eje que no se controló no puede
declararse medido, y es lo que hoy ocurre con los cuatro.

## 6 · Cómo se reproduce lo que hay

```bash
.venv/Scripts/python.exe scripts/test-negative-control-r81.py     # 5/5
.venv/Scripts/python.exe scripts/check-rules.py --solo-control-negativo   # rojo: falta por eje
```
