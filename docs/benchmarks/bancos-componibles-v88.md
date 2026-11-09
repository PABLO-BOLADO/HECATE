# Los 240 sobre banco componible · P2 y P3 falsadas, y el cuello tiene nombre

> Ronda 88, fase 2 (T21–T34). **240 generaciones reales** con siete modelos locales, sobre los dos
> bancos que la ronda 87 selló y nunca midió.
>
> Este documento publica un resultado que **no conviene**: la composición por pasos pierde, el
> consenso pierde contra la mejor célula, y P3 se falsa. Se publica igual.

## Lo que se midió, y cómo

| banco | tareas | células | generaciones | sello |
| --- | ---: | ---: | ---: | --- |
| `banco-matematicas-v87.json` | 20 | 6 | **120** | `70886bcd…` |
| `banco-razonamiento-v87.json` | 20 | 6 | **120** | `f7323aca…` |

Los dos sellos se **recalcularon antes de medir** y cuadraron. Los modelos:
`qwen2.5-0.5b`, `qwen2.5-coder-0.5b`, `smollm2-360m`, `qwen2.5-3b`, `smollm2-135m`, `llama-3.2-3b`.

**Integridad del volcado** (T25, script, no inspección visual):

```
generaciones-matematicas-v88.json
  filas=120 (esperadas 120)  tareas=20  celdas=6
  duplicados (tarea,celda)=0  huecos=0
  con error=0  respuestas vacias=0            VEREDICTO: INTEGRO
generaciones-razonamiento-v88.json
  filas=120 (esperadas 120)  tareas=20  celdas=6
  duplicados (tarea,celda)=0  huecos=0
  con error=0  respuestas vacias=0            VEREDICTO: INTEGRO
```

Coste real: **7,1 min** de generación en matemáticas, **6,2 min** en razonamiento. La diferencia con
los 11 min estimados por banco es que la sonda midió con la caché fría.

## Las cinco estrategias

`resueltas / 20` con el umbral de siempre (0,70) y el juez de tres componentes:

| estrategia | matemáticas | razonamiento | ¿compone? |
| --- | ---: | ---: | --- |
| `seleccion` (3 generaciones, la de más confianza) | 9 | 8 | no |
| `consenso_numerico` | **11** | 6 | sí |
| `sintesis_por_tipo` | 9 | 8 | sí |
| `composicion_por_pasos` (con conclusión) | 6 | 2 | sí |
| `composicion_por_pasos` **sin** conclusión | **0** | **0** | sí |

**La última fila es la lección del día.** La primera versión de la composición por pasos emitía
solo la cadena de valores intermedios (`canicas de Ana = 12; …`) y **no respondía la pregunta**. Dio
0 de 20 en los dos bancos. El defecto era del instrumento, no de la hipótesis: una composición que
no concluye no es una respuesta. Se corrigió añadiendo la conclusión de la mejor célula al final, y
se publican **las dos variantes** porque la diferencia mide cuánto aporta la cadena.

## P2 · falsada

| banco | gana | pierde | discordantes | p | harían falta |
| --- | ---: | ---: | ---: | ---: | ---: |
| matemáticas | **0** | 3 | 3 | 1,0000 | 4 |
| razonamiento | **0** | 6 | 6 | 1,0000 | 6 |

**Ninguna categoría da `composición > selección`.** La predicción P2 decía «≥1 categoría». Cero.

Y no es que no haya datos: hay 9 discordantes, y **todos los 9 van en contra**. Cuando la
composición cambia el resultado, empeora.

## Las tres ablaciones (R106, T30)

| ablación | matemáticas | razonamiento |
| --- | ---: | ---: |
| base (`composicion_por_pasos`) | 6/20 | 2/20 |
| **quitar una pieza** | 6/20 (**Δ 0**) | 2/20 (**Δ 0**) |
| **quitar una célula** | 6/20 (**Δ 0**) | 2/20 (**Δ 0**) |
| **permutar el orden** | 1/20 (**Δ −5**) | 0/20 (**Δ −2**) |

**Las dos primeras no discriminan y la tercera sí, y eso no salva la composición.** Quitar una
pieza no cambia nada: las piezas **no aportan**. Quitar una célula tampoco: el contenido que
sobrevive no viene de la tercera. Permutar el orden sí degrada — pero lo que se pierde es
**legibilidad del texto**, no información, porque la conclusión deja de estar al final y el juez
lee peor. Es la misma razón por la que la variante sin conclusión da 0.

Según R106, esto no valida la composición: la valida solo si quitarla **quita el efecto**, y aquí
quitar piezas y células no quita nada.

## La mejor noticia del banco: `consenso_numerico` en matemáticas

`11/20` contra `9/20` de la selección. **+2 tareas.** Es una diferencia real pero **no
significativa** con este `n`: con 20 tareas y un signo de 2 contra 0, el `p` bilateral es 0,50.
Se publica como **`manifiesta parcial`** (R59: diferencia medible con `p > 0,05`), no como hallazgo.

En razonamiento el consenso **pierde** (6 contra 8): votar la última cifra en una sucesión no
ayuda. Los dos bancos van en direcciones opuestas, así que el efecto no vive en los dos.

## Las dos mitades ciegas (R91, T31)

12 + 8, disjuntas, semilla **88** declarada:

| banco | mitad | n | selección | composición | Δ |
| --- | --- | ---: | ---: | ---: | ---: |
| matemáticas | A | 12 | 4 | 4 | **0** |
| matemáticas | B | 8 | 5 | 2 | **−3** |
| razonamiento | A | 12 | 6 | 2 | **−4** |
| razonamiento | B | 8 | 2 | 0 | **−2** |

El efecto **no vive en las dos mitades**: en una es cero y en tres es negativo. Veredicto `frágil`
por R91.

## P3 · falsada, y el cuello tiene nombre

La versatilidad es `categorías ganadas / 2`, y una categoría se gana si
`nota_media(tejido) > nota_media(mejor_célula)`:

| categoría | mejor célula | nota | tejido (consenso) | Δ | ¿gana? |
| --- | --- | ---: | ---: | ---: | --- |
| matemáticas | `llama-3.2-3b` | **0,7446** | 0,6533 | **−0,0912** | no |
| razonamiento | `llama-3.2-3b` | **0,5696** | 0,4431 | **−0,1265** | no |

**`ganadas = []`. El eje sigue en 0,0000.** P3 pedía 0,5000.

### El cuello no es el tamaño del grupo

Se probó a cambiar cuántas células votan, por si el problema fuera el grupo:

| células en el consenso | matemáticas | razonamiento |
| --- | ---: | ---: |
| las 2 mejores | 0,5973 | 0,4867 |
| las 3 mejores | 0,6533 | 0,4431 |
| las 6 | 0,6385 | 0,4327 |

**Ninguna configuración alcanza a la mejor célula.** El cuello no está en cómo se agrega: está en
que **cuatro de las seis células están por debajo de 0,50 en matemáticas**. Votar entre células
que se equivocan no produce la respuesta de la que acierta.

La ronda 87 atribuyó este cero a «el pool / hardware». **La mitad era falsa**: el pool existe —seis
modelos, dos familias, 135M a 3B— y la medición se ha hecho. Lo que falta no es hardware: es que la
mayoría del pool acierte.

## Potencia (R73, T32)

| n | aciertos necesarios para `p < 0,05` | `p` con el mínimo |
| ---: | ---: | ---: |
| 8 | **7** | 0,0703 |
| 12 | **10** | 0,0386 |
| 20 | **15** | 0,0414 |

Con `n = 20` harían falta **15 de 20**. El mejor resultado observado es 11. **Ninguna de las
diferencias de esta fase es demostrable con estos bancos**, y se dice antes de sacar conclusiones,
no después. Es exactamente la lección de R126 aplicada a la composición.

## Lo que queda y lo que no

| cerrado con medición | declarado |
| --- | --- |
| 240 generaciones: volcados íntegros, 0 huecos | la segunda célula de 3B (ronda 89) |
| P2 falsada (0 ganadas, 9 perdidas) | la calibración del juez, que sigue bloqueada |
| P3 falsada (0,0000) con el cuello medido | |
| las tres ablaciones hechas, dos no discriminan | |
| las dos mitades, efecto no estable | |

## Dos defectos del instrumento encontrados midiendo

1. **Un timeout perdía 20 filas.** La sexta célula agotó su `TIMEOUT_S` en una tarea de veinte y
   `RuntimeError` subió hasta `main`: se perdieron **las veinte**, no la una que falló. Ahora la
   tarea que no responde deja una fila **con el error escrito** y el bucle sigue. Eso no es
   rellenar: la fila declara el fallo y cuenta como no resuelta.
2. **El cronómetro mentía.** Dos filas salieron con `ms = 19 358 080` y `1 699 060` —5,4 h y
   28 min— comiendo 58 y 54 tokens de respuesta real. Sumados, la suma de `ms` decía **357 min**
   donde la generación real fueron **6,2 min**. Ahora el `ms` se acota al techo de una generación
   y cuando se acota se declara con `ms_acotado: true`. Las respuestas y los tokens no se tocan.
