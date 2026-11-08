# ADR 0118 · R88 · Los cuatro ejes entran en la fórmula de capacidad

- **Estado:** aceptado, **vinculante**
- **Fecha:** 2026-11-07
- **Cumple:** R88 · relacionado con [ADR 0109](0109-holistic-intelligence.md),
  [ADR 0111](0111-superiority-by-construction.md), [ADR 0120](0120-r38-reformulated.md)

## 1 · El defecto estructural

La ronda 81 entregó el bus cableado, el juez de tres componentes, dos `Specialist` y los cuatro ejes
medidos. **La capacidad se quedó en 74,41 %, exactamente igual que en la ronda 80.**

El motivo no es que el trabajo no se hiciera: es que **`compute-capacity.py` no lo mira**. Sus 22
ítems miden cobertura, robustez, disponibilidad, eficiencia, latencia, velocidad y fiabilidad, y
**ninguno de los cuatro ejes nuevos** está entre ellos.

> **El trabajo se hizo, pero la métrica no lo vio.** Un instrumento que no mide una dimensión no
> puede decir nada sobre ella, y su cifra se vuelve inmune a la mejora de esa dimensión.

## 2 · La decisión

**Los cuatro ejes entran en la fórmula con un peso total de 0,15**, tomado de los ítems que miden lo
mismo o peor.

### Lo que entra

| eje | ítem | peso | fuente |
| --- | --- | ---: | --- |
| capacidad | `capacidad_solo_tejido` | **0,06** | `examples/eje-capacidad-v82.json` |
| cobertura/coste | `cobertura_coste` | **0,04** | `examples/eje-cobertura-v82.json` |
| coherencia | `coherencia` | **0,03** | `examples/eje-coherencia-v82.json` |
| versatilidad | `versatilidad` | **0,02** | `examples/eje-versatilidad-v82.json` |

### De dónde sale: solo de lo redundante o de lo peor medido

| ítem viejo | peso v81 | peso v82 | justificación |
| --- | ---: | ---: | --- |
| `acierto_del_banco` | 0,08 | **0,02** | mide acierto con el juez de **una** componente; el ADR 0113 lo declaró insuficiente, y `capacidad_solo_tejido` lo mide mejor sobre banco ciego |
| `calidad_del_banco` | 0,06 | 0,04 | el mismo acierto, agregado |
| `tokens_por_tarea` | 0,06 | 0,03 | coste **sin dividir por lo resuelto**: premia no trabajar. R79 lo corrigió |
| `cobertura_de_categorias` | 0,04 | 0,02 | cuenta categorías **cubiertas**; la versatilidad cuenta las **ganadas** |
| `tareas_resueltas` | 0,02 | 0,00 | eliminado: `cobertura_coste` lo contiene y lo corrige |

**Total liberado: 0,06 + 0,02 + 0,03 + 0,02 + 0,02 = 0,15.** La suma de los 25 ítems sigue siendo
1,00.

> **`tareas_compuestas_resueltas` no aparece en esta tabla, y es el punto entero de §4.2.** La
> primera versión de la ronda lo bajó de 0,04 a 0,02 para cuadrar la aritmética y **R67 lo tumbó**:
> el ADR 0092 le fija un suelo de 0,04 porque el banco compuesto es trabajo científico pagado. Un
> umbral no se ablanda para que una suma cierre.

## 3 · La regla que evita el fraude evidente

**Los 0,15 se toman de los ítems que miden lo mismo o peor, nunca de los que están bajos.**

La tentación es repartir desde `tareas_compuestas_resueltas`, que vale 0,029, para que el neto salga
positivo. Eso sería **elegir el instrumento después de ver el resultado**, que es la trampa que ya
invirtió una conclusión dos veces en este proyecto.

**El reparto se declara en este ADR antes de calcular el efecto**, y el efecto se publica sea cual
sea. Y es **negativo**: ver §4.

## 4 · El efecto, que es negativo y se publica

| | capacidad |
| --- | ---: |
| `v4.3.0` (fórmula de 22 ítems) | **74,41 %** |
| `v4.3.1` (fórmula de 25 ítems) | **70,38 %** |
| **delta** | **−4,03** |

Los 4 ejes aportan **+0,0547**. Lo retirado costaba, a los precios de `v4.3.0`:

| ítem | peso v81 | peso v82 | valor medido | coste |
| --- | ---: | ---: | ---: | ---: |
| `acierto_del_banco` | 0,08 | 0,02 | 0,645 | **−0,0387** |
| `tokens_por_tarea` | 0,06 | 0,03 | 0,743 | **−0,0223** |
| `cobertura_de_categorias` | 0,04 | 0,02 | 0,857 | **−0,0172** |
| `calidad_del_banco` | 0,06 | 0,04 | 0,565 | **−0,0113** |
| `tareas_resueltas` | 0,02 | eliminado | 0,279 | **−0,0056** |
| **retirado** | **0,15** | | | **−0,0951** |

**0,0547 − 0,0951 = −0,0404**, que el script publica como **−4,03** porque redondea la capacidad
final a dos decimales (`0,7038`). La tabla es la que manda: cada coste es `peso retirado × valor
medido`, y se puede reproducir con `compute-capacity.py` sobre las dos versiones de `PESOS`.

**Baja porque los 4 ejes, medidos hoy sobre bancos ciegos, valen poco**: capacidad 4 de 9
tareas discriminantes = 0,4444, cobertura 0,4205, coherencia 0,3750, versatilidad 0 de 2 = 0. Y sube el coste porque los ítems redundantes están
**altos** (cobertura de categorías 85,7 %, tokens por tarea 74,3 %).

> **Un instrumento más honesto baja la cifra cuando el sistema no cumple.** Eso es exactamente lo
> que el proyecto quiere de un instrumento. Y por eso el release es `v4.3.1` y no `v4.4.0`
> ([ADR 0120](0120-r38-reformulated.md)).

### 4.0 · El paso intermedio, para que se vea de dónde sale cada punto

La primera versión de la ronda publicó **71,62 %** con `acierto_del_banco` en **0,04**. La puerta la
tumbó (ver §4.2), el 0,02 extra salió del mismo ítem, y la cifra bajó otros **1,24 puntos**:

| tramo | capacidad publicada |
| --- | ---: |
| `v4.3.0`, fórmula de 22 ítems | 74,41 % |
| `v4.3.1` con `acierto_del_banco` en 0,04 | 71,62 % |
| `v4.3.1` con `acierto_del_banco` en 0,02 (R67 obliga) | **70,38 %** |
| **delta total** | **−4,03** |

Ese tramo de −1,24 es `0,02 × 0,645`: quitarle dos centésimas a un ítem que mide **0,645** cuesta
casi el doble que quitárselas a uno que mide **0,279**. **Si el reparto se hubiera elegido después
de ver el resultado, ese tramo no existiría.**

### 4.1 · Por qué la cifra publicada no es la que este ADR estimó

La versión anterior de esta tabla decía **−3,52 (70,89 %)**. Ese número era una **estimación hecha
antes de escribir el código**, y al escribirlo aparecieron dos errores que la cambiaron:

1. **El reparto sumaba 0,17, no 0,15.** Al aplicar los recortes, la suma de pesos quedó en **0,98** —
   la fórmula ya no era una probabilidad. Es un error aritmético, no una decisión, y se corrigió
   reajustando `tokens_por_tarea` a 0,03 y `acierto_del_banco` a 0,02. La suma de pesos vuelve a
   ser **1,00 exacta**, y el script lo imprime para que se vea. El primer intento de corrección
   tocó `tareas_compuestas_resueltas` y R67 lo tumbó: ver §4.2.
2. **La estimación normalizaba los ejes de memoria.** El script de medición escribe `estado` en
   `[0, 1]` con una fórmula declarada en el propio artefacto (`scripts/build-ejes-v82.py`), y esas
   fórmulas no coinciden con lo que yo había supuesto: capacidad es `4 / (4 + 12) = 0,25` y no
   `4 / 140 = 0,0286`, porque el eje mide **dónde las dos arquitecturas difieren**, no cuánto
   acierta el tejido en total.

**Las dos correcciones van en la dirección de medir mejor, no de que la cifra suba.** La cifra
sube de 70,89 a 72,99 en la medición de la ronda 81, y al pasar a los bancos ciegos baja a 70,38,
**siempre negativa**. Una estimación se sustituye por una medición y se dice por qué; lo que no se
hace es elegir la estimación que dé el número que conviene.

### 4.2 · La puerta tumbó el primer reparto, y tenía razón

La primera versión de este cambio bajaba `tareas_compuestas_resueltas` de 0,04 a **0,02** para
financiar los ejes con su 0,02. `verify.sh` paró en el **paso 54**:

```
[54/79] capacidad · el banco compuesto entra en la formula (R67)
  x regla 67: el item pesa 0.020 y R67 exige >= 0,04
```

**Y eso vuelve a bajar la cifra**, que es la prueba de que el reparto no se eligió por conveniencia:
el tramo de −1,24 de §4.0 sale de quitarle peso a un ítem que valía 0,645 en lugar de uno que valía
0,279.

**R67 no es un umbral que se pueda negociar aquí.** El ADR 0092 lo puso en 0,04 porque el banco
compuesto es trabajo científico pagado, y una ronda que lo baja a 0,02 «para que la aritmética
cuadre» está exactamente haciendo lo que R46 y R90 prohíben: mover el instrumento hasta que el
número pase.

**El 0,02 se tomó de `acierto_del_banco`, no del ítem que estorbaba.** Ese ítem mide 0,645 con el
juez de una componente que el ADR 0113 declaró insuficiente, y es justo lo que
`capacidad_solo_tejido` vuelve a medir con banco ciego y célula cerrada. Quitarle peso no pierde
información: la duplica en un instrumento mejor.

> **Corolario que se queda para la próxima ronda:** un suelo de peso es una decisión científica
> registrada en un ADR, y la aritmética de la fórmula es la que se ajusta a él, nunca al revés.

### 4.3 · La suma de pesos, que es lo que impide el fraude aritmético

`compute-capacity.py` imprime la columna `peso` sumada al pie. Si no vale **1,00**, la cifra no es
una capacidad: es una suma parcial disfrazada. Fue precisamente esa columna la que delató el error
de 0,17. **El chequeo no es opcional**: `check-rules.py --solo-capacidad-4ejes` falla si la suma
de pesos se aparta de 1,00 en más de 0,005.

## 5 · Cómo se comprueba

- `compute-capacity.py --json` devuelve los cuatro valores y su aportación.
- `docs/operations/capacity-v82.md` con la tabla `ítem | peso antiguo | peso nuevo | justificación`.
- `check-rules.py --solo-capacidad-4ejes` falla si falta un eje, si el peso total de los cuatro es
  menor que 0,15, o si la suma de pesos de la fórmula no es 1,00.
- `scripts/build-ejes-v82.py` es el único sitio donde se normaliza un eje, y cada artefacto lleva
  escrita su `formula`. Si un `estado` no se puede reproducir desde su `valores`, el artefacto
  miente y se ve.

## 6 · Cuando un eje no está medido

Si un eje no tiene artefacto, **se declara `no medido` y su peso no se suma**: la capacidad se
calcula sobre la suma de los pesos presentes y se publica cuánto falta. Inventar un estado para que
la fórmula cuadre sería peor que publicar una cifra con denominador incompleto declarado.

## 7 · Lo que este ADR no hace

- **No sube la capacidad.** La baja, y la baja está declarada.
- **No cambia los umbrales** de ningún otro ítem.
- **No re-mide** lo que los ítems existentes miden; solo cambia cuánto pesan.
- **No hace comparables 74,41 % y 70,38 %.** Son cifras de instrumentos distintos, y R90 lo cubre.
