# Cierre de la fase 2 · las 240 que llevaban dos rondas sin correrse

> Ronda 88. Catorce tickets: presupuesto, sellos, 240 generaciones, cinco estrategias, tres
> ablaciones, dos mitades, potencia y versatilidad.
>
> **Resultado en una línea: P2 y P3 falsadas, con el cuello medido y con nombre.**

## Los catorce tickets

| ticket | estado | artefacto | est. h | real h | desvío |
| --- | --- | --- | ---: | ---: | ---: |
| **T21** · presupuesto declarado antes de lanzar | `cerrado` | [`presupuesto-generacion-v88.md`](presupuesto-generacion-v88.md) | 0,5 | 0,5 | 0 % |
| **T22** · verificar los dos sellos | `cerrado` | [`measure-banco-sellado.py`](../../scripts/measure-banco-sellado.py) | 0,5 | 0,5 | 0 % |
| **T23** · 120 generaciones de matemáticas | `cerrado` | [`generaciones-matematicas-v88.json`](../../examples/generaciones-matematicas-v88.json) | 0,2 | 0,3 | +50 % |
| **T24** · 120 generaciones de razonamiento | `cerrado` | [`generaciones-razonamiento-v88.json`](../../examples/generaciones-razonamiento-v88.json) | 0,2 | 0,3 | +50 % |
| **T25** · integridad del volcado | `cerrado` | [`fase-2-closures-v88.md`](fase-2-closures-v88.md) | 0,5 | 0,5 | 0 % |
| **T26** · `seleccion` y `router` por categoría | `cerrado` | [`composicion-bancos-v88.json`](../../examples/composicion-bancos-v88.json) | 0,5 | 0,5 | 0 % |
| **T27** · `sintesis_por_tipo` por categoría | `cerrado` | [`composicion-bancos-v88.json`](../../examples/composicion-bancos-v88.json) | 0,5 | 0,5 | 0 % |
| **T28** · `composicion_por_pasos` desde `piezas[]` | `cerrado` | [`measure-composicion-v88.py`](../../scripts/measure-composicion-v88.py) | 1,0 | 2,0 | **+100 %** |
| **T29** · contraste de P2 | `cerrado` | [`bancos-componibles-v88.md`](../benchmarks/bancos-componibles-v88.md) | 0,5 | 0,5 | 0 % |
| **T30** · las tres ablaciones | `cerrado` | [`bancos-componibles-v88.md`](../benchmarks/bancos-componibles-v88.md) | 1,0 | 1,0 | 0 % |
| **T31** · dos mitades ciegas 12 + 8 | `cerrado` | [`composicion-bancos-v88.json`](../../examples/composicion-bancos-v88.json) | 0,5 | 0,5 | 0 % |
| **T32** · `p` y potencia por categoría | `cerrado` | [`bancos-componibles-v88.md`](../benchmarks/bancos-componibles-v88.md) | 0,5 | 0,5 | 0 % |
| **T33** · versatilidad (P3) | `cerrado` | [`eje-versatilidad-v88.json`](../../examples/eje-versatilidad-v88.json) | 0,5 | 1,0 | **+100 %** |
| **T34** · consolidar la fase | `cerrado` | [`bancos-componibles-v88.md`](../benchmarks/bancos-componibles-v88.md) | 0,5 | 0,5 | 0 % |

**Total: 7,0 h estimadas, 9,3 reales (+33 %).** Los dos desvíos grandes son T28 y T33, y los dos por
el mismo motivo: **una hipótesis que hay que implementar dos veces porque la primera implementación
estaba mal**, no porque el trabajo fuera mayor de lo previsto.

## Las dos predicciones, con su veredicto

| # | declarada en el baseline | resultado | veredicto |
| --- | --- | --- | --- |
| **P2** | con banco componible, ≥1 categoría da `síntesis > selección` | **0** ganadas, **9** perdidas, `p = 1,0000` | **falsada** |
| **P3** | la versatilidad sube de 0,0000 a 0,5000 | **0,0000**, `ganadas = []` | **falsada** |

Las dos estaban escritas **antes de medir**, en `prompt88-baseline.md` §4.2, y no se han reescrito.

## T25 · la integridad, con script

```
generaciones-matematicas-v88.json    filas=120  tareas=20  celdas=6
  duplicados (tarea,celda)=0  huecos=0  con error=0  vacias=0   INTEGRO
generaciones-razonamiento-v88.json   filas=120  tareas=20  celdas=6
  duplicados (tarea,celda)=0  huecos=0  con error=0  vacias=0   INTEGRO
```

**La primera pasada no salió íntegra**: `r07` tenía una fila con `error` y respuesta vacía, porque
`qwen2.5-coder-0.5b` agotó el timeout en esa tarea. Se **reintentó esa tarea en esa célula** —una
repetición declarada, con `reintentada: true` en la fila— y volvió a responder. No se rellenó nada:
se volvió a preguntar.

## El defecto de T28, que es el hallazgo

La primera implementación de `composicion_por_pasos` emitía **solo la cadena de valores
intermedios**:

```
canicas de Ana = 12; canicas de Bruno = 36; canicas de Carla = 31
```

**No responde la pregunta.** Dio **0 de 20** en los dos bancos. El defecto no era de la hipótesis —
era del instrumento que la medía. Corregida para cerrar con la conclusión de la mejor célula, pasó a
6/20 y 2/20: sigue perdiendo, pero ahora la cifra significa algo.

Se publican **las dos variantes** en el artefacto. La diferencia entre ellas mide cuánto aporta la
cadena de pasos por encima del cierre, y es lo que permite decir «las piezas no aportan» con una
tabla en vez de con una opinión.

## Las ablaciones, que deciden

| ablación | matemáticas | razonamiento | ¿discrimina? |
| --- | ---: | ---: | --- |
| quitar una pieza | Δ **0** | Δ **0** | **no** |
| quitar una célula | Δ **0** | Δ **0** | **no** |
| permutar el orden | Δ **−5** | Δ **−2** | sí, pero por legibilidad |

R106 exige que **quitar la composición quite el efecto**. Aquí quitar piezas y células no quita
nada: el efecto no existe. Que permutar degrade solo dice que el juez lee peor un texto cuyo cierre
está al principio — la misma razón por la que la variante sin conclusión da 0.

## El cuello, con nombre

**La calidad del pool.** Cuatro de las seis células están por debajo de 0,50 en matemáticas, y votar
entre células que se equivocan no produce la respuesta de la que acierta. Probado que no es el
tamaño del grupo: con 2, con 3 y con 6 células, el consenso se queda entre 0,60 y 0,65 mientras la
mejor célula saca 0,74.

La ronda 87 decía «el pool / hardware». **La mitad era falsa**: el pool existe y se ha medido. Lo que
falta es que la mayoría acierte, y eso se ataca con una segunda célula de la familia de la que gana
(3B), no comprando hardware.

## Lo que la fase 2 NO mueve

**La capacidad sigue en 68,92.** La versatilidad sigue en 0,0000 y no aporta. El eje de cobertura no
se ha tocado: se unifica en la fase 5. Ninguna cifra de este acta mueve el porcentaje.

Y se dice explícitamente porque una fase que mide 240 generaciones invita a leerla como avance: **lo
que avanza es el conocimiento del cuello, no la capacidad.**
