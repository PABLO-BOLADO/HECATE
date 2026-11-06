# La banda 0,70, atacada por causa — **la coordina la concatenación, y resta**

- **Regla:** R66 · «la banda 0,70 se ataca la causa, no la repetición».
- **ADR:** 0088, que declara las tres hipótesis y el orden de ejecución **antes** de medir.
- **Reproducir:** `python scripts/measure-band070-cause.py`
- **Datos:** `examples/composite-bank-v77.json` + `examples/collective-intelligence-v77.json` +
  `examples/emergence-rescored.json`. **Cero inferencia nueva**: los tres ya existían.

## 0 · La respuesta, antes que nada

| hipótesis | predicción | **resultado** | veredicto |
| --- | --- | --- | --- |
| **H1 · el banco no es componible a 0,70** | con 5 tareas componibles a 0,70, el tejido resuelve ≥ 2 | 6 tareas en [0,60, 0,70) y **1** en ≥ 0,70; máximo **0,7493** | **parcialmente cierta** |
| **H2 · el pool no alcanza 0,70** | ninguna célula llega a 0,60 sola | **30 de 122 pasos** con la mejor célula ≥ 0,70; máximo **1,0000** | **falsa** |
| **H3 · la coordinación no compone a 0,70** | el pool llega y el tejido no | **componer EMPEORA en 51 de 61 tareas**; holgura mediana **−0,1619** | **cierta, y es la causa** |

**La causa está identificada: no es el banco ni el pool. Es la política de composición.**

## 1 · H1 · El banco, medido

| rango del score del tejido | tareas |
| --- | --- |
| **≥ 0,70** | **1** |
| **[0,60, 0,70)** | **6** |
| [0,50, 0,60) | 16 |
| < 0,50 | 38 |
| **mediana** | **0,4622** |
| **máximo** | **0,7493** |

**La masa está justo debajo del umbral:** hay 7 tareas por encima de 0,60 y solo 1 por encima de
0,70. La caída de 0,60 a 0,70 es de 6 tareas a 1, y de ahí a 0,50 se derrumba.

**H1 es parcialmente cierta:** el banco contiene material componible a 0,60 y **casi nada** a 0,70.
Pero «casi nada» no es «nada»: **X-047 llega a 0,7493**, así que 0,70 **es alcanzable** con este
banco. El ADR 0088 decía que si el tejido resuelve ≥ 2 de 5 a 0,70, la banda no es cero estructural.
Resuelve **1 de 61**, que es menos de lo que su criterio pedía, pero **es distinto de cero**.

## 2 · H2 · El pool, medido — y **es falsa**

| mejor célula por paso | pasos |
| --- | --- |
| ≥ 0,70 | **30** |
| [0,60, 0,70) | 14 |
| < 0,60 | 78 |
| **mediana** | **0,5434** |
| **máximo** | **1,0000** |

**El pool sí tiene material de 0,70 y de 1,00.** En **30 de los 122 pasos** la mejor célula por sí
sola supera 0,70; el máximo es **1,0000**, es decir una respuesta idéntica a la referencia.

**H2 queda falsada**, y falsarla era el objetivo del ADR 0088 al ordenar las hipótesis por coste: si
el pool no tuviera material, no habría nada que componer y la ronda habría terminado aquí. Lo tiene.

## 3 · H3 · La coordinación, medido — **y aquí está la causa**

Para cada tarea se compara el score del tejido con la **media del mejor material de partida** de sus
dos pasos. Es la pregunta correcta: *¿componer aporta algo sobre lo que ya había?*

| | valor |
| --- | --- |
| tareas con material completo | **61** |
| **holgura mediana** | **−0,1619** |
| holgura máxima | +0,1350 |
| holgura mínima | **−0,4848** |
| **tareas donde componer AYUDA** | **10** |
| **tareas donde componer EMPEORA** | **51** |

**Componer resta en 51 de 61 tareas, con una mediana de −0,1619.** El tejido no es neutro: es
**activamente peor** que la media de sus partes en el 84 % de los casos.

### Por qué, y no es una opinión

La política de composición del proyecto es **concatenar** las respuestas de los dos pasos:

```python
" ".join(partes)  # respuesta del paso 1 + " " + respuesta del paso 2
```

Y la solución esperada es la **concatenación de las dos referencias**. Sobre el papel es coherente.
Lo que falla es que **las respuestas de las células no son las referencias**: son más largas, más
conversacionales, y arrastran relleno. Al concatenar dos respuestas verbosas, el texto resultante se
aleja del esperado —que son dos referencias escuetas— **más** de lo que se acercaba cada respuesta
por separado.

**Es un problema de la política, no del principio.** El tejido acierta cuando las dos células
responden en el registro de las referencias (una frase corta de creatividad + una explicación seca de
depuración) y falla cuando alguna de las dos se explaya.

## 4 · Lo que esto explica, y es lo más importante de la ronda

1. **Por qué la banda 0,60 se confirma: 7 tareas tienen la suerte del formato.** Las que ganan son
   las de `creatividad + depuración` y similares, donde los dos textos son cortos y distintos.
2. **Por qué la banda 0,70 está casi en cero: la concatenación diluye.** Para pasar de 0,60 a 0,70
   hace falta que el texto compuesto se parezca *mucho* a la referencia, y concatenar dos respuestas
   verbosas nunca da eso.
3. **Por qué la validación no reproduce el resultado:** si la ganancia depende de la forma del par,
   cambia con las tareas. Es exactamente lo que se midió en
   `collective-intelligence-validation-v77.md` (1 de 49, `p = 0,5`).

**Las tres piezas de la ronda encajan en una sola explicación.** Eso es un resultado, aunque sea
negativo para la tesis fuerte.

## 5 · La solución concreta, con su coste

El ADR 0088 exige que el desenlace incluya qué hacer.

| propuesta | qué haría | coste | estado |
| --- | --- | --- | --- |
| **P1 · truncar al registro de la referencia** | limitar cada respuesta a la longitud mediana de las referencias antes de concatenar | **S · 2–4 h** | **ejecutada y FALSADA** (§5.1) |
| **P2 · seleccionar por paso, no concatenar** | elegir la respuesta que más se parece a *su* referencia, no al conjunto | **M · 4–8 h** | pendiente, con dueño |
| **P3 · paso de síntesis** | una célula extra que reciba las dos respuestas y produzca una sola | **L · 16–24 h** | pendiente, necesita inferencia nueva |

### 5.1 · P1, ejecutada: **falsada**

El razonamiento que la justificaba era sólido y **la medición lo desmintió**. El desajuste de
longitud era real y grande:

| | mediana | media | máximo |
| --- | --- | --- | --- |
| referencias (122 pasos) | **15** caracteres | 14,3 | 36 |
| respuestas (840) | **72** caracteres | 124,6 | 531 |

**Las respuestas son 8,72× más largas que las referencias por término medio.** Todo apuntaba a que
el relleno era la causa. Se midió truncando cada respuesta a 40 caracteres —2,7× la mediana de la
referencia, con corte por palabra completa— sobre el mismo banco:

| | sin truncar | **truncado a 40** |
| --- | --- | --- |
| compuestas reales | **61** | 59 |
| tejido resuelve | **7 de 61** | **1 de 59** |
| score híbrido | **0,4590** | **0,4000** |
| score multipotencial | 0,4190 | 0,3586 |
| `p` | 0,0078 | 0,5000 |

**Truncar empeora las dos políticas y destruye la ventaja.** El híbrido baja 0,0590 y la
multipotencial 0,0604: el recorte quita, en proporción parecida, información útil y relleno. La
diferencia entre las dos políticas se mantiene (+0,0414 frente a +0,0400), lo que dice que **la
ventaja del híbrido no viene de la longitud** — si viniera de ahí, truncar la habría ampliado.

**Consecuencias, y no son cómodas:**

1. **La causa medida en §3 sigue en pie** (la concatenación resta en 51 de 61), pero **su
   explicación ya no es el relleno**. Concatenar resta por otra razón que este experimento no
   identifica.
2. **P2 y P3 pasan a ser las candidatas**, y P2 es la siguiente por coste. Sin embargo, la lección
   de P1 es que **una explicación plausible del mecanismo no es una medición**: la de P1 lo era y
   falló.
3. **No se propone P4 «subir el umbral» ni P5 «cambiar el juez».** Bajar el listón está prohibido
   por la R46 y cambiar el juez invalidaría los 140 × 6 registros de los que depende todo el
   proyecto.


## 6 · Qué cambia en el veredicto de la ronda

**La banda 0,70 no se renegocia todavía.** El ADR 0085 dice que se renegocia tras **dos rondas
consecutivas en cero**, y esta ronda **no está en cero**: está en 1 de 61, con el máximo en 0,7493 y
con la causa medida. Lo que corresponde es ejecutar P2 en la ronda 78 y volver a medir, que es medir
una formulación distinta y no re-medir (R14).

**Lo que sí se publica hoy, y sin matices:** la tesis fuerte —«el tejido compone y por eso supera a
sus células»— **no está demostrada**. Lo que está medido es que el tejido, **con la política de
concatenación actual, resta en el 84 % de las tareas compuestas**, que la composición solo gana en
las que tienen suerte con el formato, y que **la explicación del relleno es falsa**: truncar las
respuestas no mejora nada, lo empeora. Eso es lo que dice la cifra.

## 7 · Lo que la ronda 78 tiene que hacer, con dueño

| trabajo | dónde | coste | criterio de cierre |
| --- | --- | --- | --- |
| **P2 · seleccionar por paso** | `scripts/measure-collective-intelligence.py` | M · 4–8 h | holgura mediana > 0 en ≥ 20 tareas del banco de 61 |
| **banco de formato homogéneo** | `examples/composite-bank-v78.json` | S · 2–4 h | 20 tareas con los dos pasos del **mismo** estilo de respuesta |
| **por qué la validación no reproduce** | `docs/benchmarks/validation-cause-v78.md` | M · 4–8 h | causa identificada o propuesta con ADR |

El segundo es el que discrimina: **si el tejido sigue ganando con pasos del mismo estilo, la
composición es real; si deja de ganar, la ganancia era de formato.** Ese banco es tan barato como P1
y no depende de cambiar la política.

