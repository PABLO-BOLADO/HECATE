# Manifestación del tejido · los cuatro ejes con su resolución

> **`superado_por: manifestacion-v93.md`** (R123). Este documento **no se reescribe** —es un registro
> fechado de la ronda 88 y sigue siendo válido para lo que mide— pero para la pregunta «cuánto se
> manifiesta el tejido hoy» la fuente viva es
> [`manifestacion-v93.md`](manifestacion-v93.md), que añade el control negativo re-hecho eje por eje y
> los 0,40 de versatilidad que este documento todavía cuenta como presentes.
>
> Ronda 88, T55. **R78** (cuatro ejes), **R82** (la superioridad es por construcción), **R126**
> (cada eje declara su resolución).
>
> Los cuatro artefactos, uno por línea, con el banco, el control negativo, el nivel alcanzado, el
> cuello y —lo que faltaba en las rondas anteriores— **cuánto tiene que moverse cada eje para que el
> movimiento signifique algo**.

## La tabla

| eje | banco | control negativo | **nivel** | **cuello** | **resolución** | ¿cuenta? |
| --- | --- | --- | --- | --- | ---: | --- |
| **capacidad** | `examples/ciego-1-v82.json` · sello `a64c19bf…9045` · 80 tareas | señal 0,3750 → barajado 0,0000 · **`efecto real`** | **0,3750** (`3` de `5+3`) | muestra: `n = 8`, hacen falta **7 de 8** | **0,75 pts** | **no medible** |
| **cobertura** | `examples/ciego-1-v82.json` · mismo sello | señal 0,4205 → barajado 0,0000 · **`efecto real`** | **0,4410** | 43 tareas compuestas | **0,04 pts** | sí |
| **coherencia** | `examples/ciego-1-v82.json` · mismo sello | señal 0,3750 → barajado **0,5208** · **`efecto real (negativo)`** | ~~0,3750~~ | **su propio control la refuta** | — | **RETIRADA** |
| **versatilidad** | bancos sellados v88 | señal 0,0000 → barajado 0,0000 · **`fragil`** | **0,0000** | **calidad del pool** | **1,00 pts** | sí (y da 0) |

Cada fila cita su artefacto. Los tres primeros comparten sello porque comparten banco, y eso es
correcto: **el mismo banco ciego, tres preguntas distintas**. El cuarto tiene banco propio porque
la versatilidad se pregunta por categorías, no por tareas.

## Lo que dice cada fila

### Capacidad · `0,3750`, y **no medible**

`3` tareas a favor del tejido, `5` a favor del router, `8` discordantes, `p = 0,7265625`. Con `n = 8`
la significación exige **7 de 8**. El eje **no puede probar que se movió**, ni hacia arriba ni hacia
abajo. Se publica el número porque es el estado, y se publica `no medible` porque es la verdad.

> Una ronda que presentara `0,3750` como «el tejido resuelve el 37,5 % de lo que difiere» estaría
> afirmando algo que su propia muestra no sostiene. Este documento no lo hace.

### Cobertura · `0,4410`, `efecto real`

Razón entre magnitudes: `5,7633` tareas resueltas por 1000 tokens del tejido frente a `13,0678` del
router. **El control negativo decide**: barajar las tareas lleva la señal a `0,0000`. Es el único eje
de los cuatro que pasa su control **y** tiene resolución útil.

El numerador es `sintesis_por_tipo`, que es la palanca de R104: la síntesis no llama a ningún modelo,
así que no gasta tokens; lo único que se movió fue cuántas tareas resuelve. Existe una segunda
definición de este eje con `seleccion` como numerador (`0,410737`, `examples/eje-cobertura-coste-v87.json`)
marcada `superado_por`. **Las dos se publican** en
[`examples/eje-cobertura-definiciones-v88.json`](../../examples/eje-cobertura-definiciones-v88.json)
con su diferencia de **0,121 puntos**, para que nadie tenga que elegir el numerador después de ver el
resultado.

### Coherencia · retirada, y por qué se retira

La señal real es `0,3750`. **Barajar el uso sube la señal a `0,5208`.** Es decir: el eje mide algo
que **mejora cuando se rompe**. Un control que se dispara contra su propio eje no lo valida, lo
desmiente.

`entra_en_la_formula: false` y, por R121, **aporta 0 y el peso no se redistribuye**. Los 3,00 puntos
de margen que este ítem enseña en `compute-capacity.py --json` son **margen congelado**: no existe
camino para cobrarlos sin reabrir el ADR. Que se retirara un eje **bajó** la cifra; publicarlo es
parte de la cifra.

### Versatilidad · `0,0000` y el cuello, nombrado

`estado = 0,0000`, `ganadas = []`. El control negativo da **`fragil`**: señal y barajado valen los
dos `0,0000`, así que no hay nada que el barajado pueda destruir.

Y el cuello está **medido**, no supuesto:

| evidencia | valor |
| --- | --- |
| mejor célula sola, matemáticas (`llama-3.2-3b`) | **0,7446** |
| tejido, matemáticas | 0,6533 |
| mejor célula sola, razonamiento | **0,5696** |
| tejido, razonamiento | 0,4431 |
| consenso con las 2 mejores, matemáticas | 0,5973 |
| consenso con las 6, matemáticas | 0,6385 |

La lectura: **votar entre células que se equivocan no supera a la que acierta.** Bajar el tamaño del
grupo a 2 lo empeora (`0,5973`); subirlo a 6 tampoco lo arregla (`0,6385`). Cuatro de las seis
células están por debajo de `0,50`. El cuello es **la calidad del pool**, y ninguna estrategia de
agregación lo tapa.

## Σ resoluciones = 1,79 < 2,00

| eje | puntos por paso |
| --- | ---: |
| capacidad | 0,7500 |
| cobertura | 0,0410 |
| versatilidad | 1,0000 |
| **Σ** | **1,7910** |

**Un paso mínimo en cada eje no paga un minor.** Hacen falta dos pasos, o un ítem que no sea un eje.
El desarrollo completo, con los tres intentos de cálculo y la consecuencia para R38, está en
[`docs/operations/resolucion-ejes-v88.md`](../operations/resolucion-ejes-v88.md).

## Lo que este documento se niega a decir

| no se dice | por qué |
| --- | --- |
| «el tejido es superior» en global | **R82**: la superioridad es por construcción; se mide cuánto se manifiesta, no si existe |
| «capacidad mejoró» | `p = 0,7266`; por debajo de la resolución de 0,75 puntos |
| «coherencia vale 0,3750» | su control la refuta; el valor está tachado arriba a propósito |
| «versatilidad es frágil porque el sistema es frágil» | es `fragil` porque su señal es 0; el cuello medido es la calidad del pool |
| «Σ = 1,79 está cerca de 2,00» | 1,79 es el **máximo detectables**, no lo logrado; lo logrado en versatilidad es 0,0000 |

## Procedencia

| dato | comando |
| --- | --- |
| los cuatro estados y sus controles | `python scripts/compute-capacity.py --json` |
| las dos definiciones de cobertura | `examples/eje-cobertura-definiciones-v88.json` |
| el cuello de versatilidad | `examples/eje-versatilidad-v88.json` |
| la resolución de cada eje | `docs/operations/resolucion-ejes-v88.md` |
| la cifra canónica | `docs/operations/real-progress.md` |
