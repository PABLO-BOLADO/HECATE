# Redistribución de pesos de la capacidad · T11

> **Qué decide este documento.** De dónde salen los **0,15** que R88 da a los cuatro ejes de
> manifestación, ítem por ítem, con el valor medido de cada uno. La suma de las 25 filas de `PESOS`
> sigue siendo **1,00 exacta** y el script la imprime.

## 1 · Los cuatro ítems que entran

| eje | ítem en `compute-capacity.py` | peso | fuente |
| --- | --- | ---: | --- |
| capacidad | `capacidad_solo_tejido` | **0,06** | `examples/eje-capacidad-v82.json` |
| cobertura/coste | `cobertura_coste` | **0,04** | `examples/eje-cobertura-v82.json` |
| coherencia | `coherencia` | **0,03** | `examples/eje-coherencia-v82.json` |
| versatilidad | `versatilidad` | **0,02** | `examples/eje-versatilidad-v82.json` |
| | **total** | **0,15** | |

Dimension nueva: **`Manifestacion`**, entre `Fiabilidad escalable` y `Diagnostico`.

## 2 · De dónde sale cada centésima

| ítem viejo | peso v81 | peso v82 | valor medido | coste | justificación |
| --- | ---: | ---: | ---: | ---: | --- |
| `acierto_del_banco` | 0,08 | **0,02** | 0,645 | −0,0387 | el juez de **una** componente que el ADR 0113 declaró insuficiente; `capacidad_solo_tejido` lo mide mejor, con banco ciego y célula cerrada |
| `tokens_por_tarea` | 0,06 | **0,03** | 0,743 | −0,0223 | coste **sin dividir por lo resuelto**: premia no trabajar. R79 lo corrigió con `cobertura_coste` |
| `cobertura_de_categorias` | 0,04 | **0,02** | 0,857 | −0,0172 | cuenta categorías **cubiertas**; `versatilidad` cuenta las **ganadas** |
| `calidad_del_banco` | 0,06 | **0,04** | 0,565 | −0,0113 | el mismo acierto que `acierto_del_banco`, agregado |
| `tareas_resueltas` | 0,02 | **eliminado** | 0,279 | −0,0056 | `cobertura_coste` lo contiene y lo divide por cómputo |
| **retirado** | **0,15** | | | **−0,0951** | |

**`tareas_compuestas_resueltas` no aparece en esta tabla, y es deliberado.** La primera versión de la
ronda lo bajó de **0,04 a 0,02** para financiar los ejes, y `verify.sh` paró en el paso 54:

```
[54/79] capacidad · el banco compuesto entra en la formula (R67)
  x regla 67: el item pesa 0.020 y R67 exige >= 0,04
```

El [ADR 0092](../adr/0092-capacity-includes-composite.md) le fija un **suelo de 0,04** porque el banco
compuesto es trabajo científico pagado. **Un umbral no se ablanda para que una suma cierre.**

## 3 · La regla que se aplicó, y la que se evitó

**Aplicada:** los 0,15 salen **solo** de ítems que miden lo mismo o peor que un eje nuevo, **nunca** de
los que están bajos.

**Evitada:** repartir desde `tareas_compuestas_resueltas`, que vale **0,029**. Quitarle peso casi no
costaba nada y el neto habría salido positivo. Eso habría sido **elegir el instrumento después de ver
el resultado**.

**Y la prueba de que no se eligió por conveniencia está en la aritmética:**

| tramo | puntos |
| --- | ---: |
| los cuatro ejes aportan | **+0,0547** |
| lo retirado costaba | **−0,0951** |
| **neto** | **−0,0404** |

Quitarle 0,02 a un ítem que vale **0,645** cuesta **0,0129**; quitárselos a uno que vale **0,029**
costaba **0,0006**. **La diferencia de 1,24 puntos entre 71,62 % y 70,38 % es exactamente eso.**

## 4 · La suma, que es lo que impide el fraude aritmético

`compute-capacity.py` imprime la columna `peso` sumada al pie. Si no vale **1,00**, la cifra no es una
capacidad: es una suma parcial disfrazada.

Fue esa columna la que delató el primer error de esta ronda: el reparto sumaba **0,17** y dejaba el
total en **0,98**. `check-rules.py --solo-capacidad-4ejes` **falla** si la suma se aparta de 1,00 en
más de 0,005, y también si falta un eje o si el peso total de los cuatro baja de 0,15.

## 5 · Las 25 filas

| # | ítem | peso |
| ---: | --- | ---: |
| 1 | `calidad_del_banco` | 0,04 |
| 2 | `tareas_compuestas_resueltas` | 0,04 |
| 3 | `tests_en_verde` | 0,05 |
| 4 | `supervivencia_al_fallo` | 0,05 |
| 5 | `estabilidad_de_la_politica` | 0,02 |
| 6 | `interfaces_de_primera` | 0,07 |
| 7 | `nodos_fisicos` | 0,05 |
| 8 | `tokens_por_tarea` | 0,03 |
| 9 | `latencia_p50` | 0,06 |
| 10 | `falsaciones_con_artefacto` | 0,06 |
| 11 | `cero_huerfanos` | 0,06 |
| 12 | `capacidad_solo_tejido` | 0,06 |
| 13 | `cobertura_coste` | 0,04 |
| 14 | `coherencia` | 0,03 |
| 15 | `versatilidad` | 0,02 |
| 16 | `ttft_p50` | 0,05 |
| 17 | `e2e_100` | 0,04 |
| 18 | `e2e_500` | 0,02 |
| 19 | `overhead_hecate` | 0,05 |
| 20 | `throughput` | 0,02 |
| 21 | `streaming_first` | 0,02 |
| 22 | `acierto_del_banco` | 0,02 |
| 23 | `calibracion` | 0,04 |
| 24 | `cobertura_de_categorias` | 0,02 |
| 25 | `robustez_en_dificil` | 0,04 |
| | **suma** | **1,00** |

## 6 · Cómo se comprueba

```bash
.venv/Scripts/python.exe scripts/compute-capacity.py | tail -3
.venv/Scripts/python.exe scripts/check-rules.py --solo-capacidad-4ejes
.venv/Scripts/python.exe scripts/check-rules.py --solo-capacidad-compuesta   # R67, el suelo de 0,04
```

## 7 · Lo que este documento no hace

- **No re-mide** lo que los ítems existentes miden. Solo cambia cuánto pesan.
- **No hace comparables** 74,41 % y 70,38 %: son fórmulas distintas y lo cubre el ADR 0120.
- **No sube la capacidad.** La baja, y la bajada está publicada.
