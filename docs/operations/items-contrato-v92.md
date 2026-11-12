# Los seis ítems del contrato, re-medidos juntos

> **Ronda 92 · fase 7** · T61–T67 · **283 generaciones** (280 medidas + 3 de calentamiento) · 18 min
> R152: un ítem de un contrato se re-mide con los demás o no se cobra ninguno

## 1 · Por qué las 140 tareas y no las 20 de la fase 3

La fase 6 midió 20 tareas para decidir **una curva**. Esta fase decide **la nota del banco y el
acierto**, y esas dos cifras viven en las 140: `calidad_del_banco` es la nota media de las 140 y
`acierto_del_banco` cuenta cuántas pasan el umbral de 0,70. Medirlas sobre 20 sería publicar una cifra
con otra muestra y el mismo nombre — el defecto que R123 persigue, aplicado a la muestra en lugar de
a un fichero.

El presupuesto de la ronda declaró **0 generaciones** para esta fase con la idea de reusar las 40 de
la fase 3. **No alcanza, y se corrigió antes de medir** (123 → 406 declaradas, por debajo del límite
de 500).

## 2 · El banco entero, los dos brazos, la misma sesión

| | con el contrato | sin instrucción |
| --- | ---: | ---: |
| nota del banco | **0,5049** | **0,5646** |
| acierto (nota ≥ 0,70) | **0,3500** | **0,4143** |
| categorías cubiertas | 6 de 7 | 6 de 7 |
| tokens · media | **28,60** | 95,97 |
| latencia · p50 | **987,9 ms** | 5 755,4 ms |
| throughput | **0,5534 t/s** | 0,1724 t/s |

**El contrato acorta 3,36× y acelera 5,83×, y a la vez baja la nota 0,06 y el acierto 0,06.**

Esto **contradice la lectura de la fase 6**, y hay que decir por qué con el nombre del defecto: allí
se concluyó «acortar no cuesta nota» con **20 tareas**; aquí, con **140**, cuesta. No es que una de
las dos mediciones esté mal: es que **un banco de 20 no tenía potencia para ver una caída de 0,06**.
Es R126 aplicado al tamaño de muestra, y el motivo por el que R152 exige medir los ítems del contrato
**juntos y sobre el banco completo**.

## 3 · El delta por ítem, en puntos de la fórmula

Los estados de partida **se leyeron de `compute-capacity.py --json`**, no de memoria: cuatro de los
seis no coinciden con lo que uno recordaría, y rellenarlos a ojo habría dado un delta que no es el
delta.

| ítem | peso | antes | ahora | delta |
| --- | ---: | ---: | ---: | ---: |
| `latencia_p50` | 0,06 | 0,13418 (10 657,3 ms) | **1,00000** (987,9 ms) | **+5,195** |
| `tokens_por_tarea` | 0,03 | 0,241468 (62,12 tok) | **0,52448** (28,60 tok) | **+0,849** |
| `cobertura_de_categorias` | 0,02 | 0,857100 | 0,857100 | **0,000** |
| `calidad_del_banco` | 0,04 | 0,564500 | **0,504900** | **−0,238** |
| `acierto_del_banco` | 0,02 | 0,644900 | **0,350000** | **−0,590** |
| `throughput` | 0,02 | 0,235000 (9,4 t/s) | **0,013835** (0,5534 t/s) | **−0,442** |
| **suma** | **0,19** | | | **+4,774** |

**63,46 + 4,77 = 68,23.** El presupuesto de la ronda calculaba **+8,58** y valió **+4,77**: la
diferencia son los 1,27 puntos que los tres ítems de calidad y el `throughput` **restan**.

### El `throughput` es el hallazgo incómodo

`api-latency.json` publicaba **9,4 tareas/s** desde la **ronda 13**. Medido aquí, con este equipo y
este modelo, el producto hace **0,5534 t/s** con el contrato y **0,1724** sin él. **Un factor de 17.**

No es que la ronda 13 mintiera: midió otro sistema — otro modelo, otro banco, otra máquina. Lo que
esto demuestra es que **un ítem que decide si R38 se cumple no puede leerse de un artefacto de 79
rondas de antigüedad**, que es literalmente lo que R153 exigía comprobar.

Con el número real, el `throughput` **resta** 0,442 puntos en vez de sumar 1,53.

## 4 · La ley de latencia se sostiene, con diez veces más muestra

| | pendiente | ordenada | R² | muestras |
| --- | ---: | ---: | ---: | ---: |
| fase 4 | 55,7081 ms/token | 66,43 ms | 0,9988 | 20 |
| **fase 7** | **60,6103 ms/token** | **73,47 ms** | **0,9984** | **140** |

**+8,8 % de pendiente y 138 de 140 tareas dentro del 15 %.** La ley es real y describe el camino de
chat con diez veces más datos.

**La primera versión de este análisis decía que la ley fallaba** (cociente 0,595) porque comparaba el
`p50` de latencia con la **media** de tokens: el `p50` es la tarea mediana y la media la suben las que
llegan al tope. Es el defecto de mezclar unidades otra vez, y se corrigió antes de publicar.

## 5 · T62 · `capacidad_solo_tejido` no se mueve, y se dice por qué

Mide **el tejido contra una célula sola** sobre el banco compuesto: la pregunta es si tres células
coordinadas resuelven lo que ninguna resuelve por separado. **Una sola célula no puede medir eso**, por
mucha instrucción que se le añada: los brazos «tejido» y «célula sola» **son** la variable del
experimento.

Sigue en **0,375000 con `p = 0,7266`**, que R126 declara **no medible** (3 de 8 tareas). No se toca,
no se rellena y no se cobra.

## 6 · T63 · `tareas_compuestas_resueltas` tampoco, y su precio está escrito

Mide cuántas tareas del banco compuesto resuelve el tejido **que ninguna pieza resuelve sola**: **244
generaciones** sobre el banco compuesto, fuera del presupuesto de esta ronda (`V90-4`). Queda
`propuesta_con_ADR` y conserva el valor del contrato viejo, **declarado** (R152.3).

## 7 · T65 · La coherencia: dos contratos, publicados

Como dos ítems no se pudieron re-medir, la fórmula **mezcla dos contratos de generación**. R152 no
prohíbe mezclarlos: prohíbe mezclarlos **sin decirlo**.

`examples/capacity-contratos-v92.json`:

| contrato | ítems | aporta |
| --- | ---: | ---: |
| `v92-chat` | 6 | 7,2615 |
| `v91-continuacion` | 2 | 2,3648 |
| `no_aplica` | 17 | 53,8349 |
| **suma** | **25** | **68,23** |

`contratos_distintos: true` con los sub-totales publicados y su suma comprobada contra la capacidad.
**`no_aplica` no es un tercer contrato**: es la ausencia de contrato. Los ítems que no se miden
generando no pueden mezclar dos sistemas, y contarlos como contrato distinto impediría publicar la
cifra para siempre.

## 8 · T64 · Por categoría, y dónde duele

| categoría | nota | correctas | acierto |
| --- | ---: | ---: | ---: |
| matemáticas | **0,6872** | 17/20 | **0,8500** |
| código | 0,6323 | 9/20 | 0,4500 |
| depuración | 0,6260 | 8/20 | 0,4000 |
| conocimiento | 0,4550 | 3/20 | 0,1500 |
| razonamiento | 0,4546 | 6/20 | 0,3000 |
| uso de herramientas | 0,4317 | 6/20 | 0,3000 |
| creatividad | **0,2472** | **0/20** | **0,0000** |

**Creatividad da 0 de 20 con el contrato.** El juez de creatividad puntúa por longitud condicionada a
que haya al menos una palabra de la referencia: con 28,6 tokens de media la respuesta se queda corta y
la nota se hunde. Es el juez penalizando la brevedad que el contrato pide — el mismo efecto que la
fase 6 detectó en `m02` y `m10`, aquí con la categoría entera. **Se declara y no se retoca** (R14: si
cambia el instrumento, es otro sistema).

## 9 · Lo que se cobra, y por qué se cobra

**Se cobran los seis.** La medición existe, está hecha en el binario, con el contrato y sin él, en la
misma sesión, sobre el banco completo. Cobrarlos no es optimismo: los valores anteriores describían
**un sistema que el operador no podía ejecutar** (R142), y mantenerlos sería publicar la cifra de otro
sistema.

**Lo que se cobra es +4,774, no +8,58.** El presupuesto de la ronda se equivocó al suponer que la nota
del banco no caería y que el `throughput` subiría. Se publica la cifra que hay.

`verbosidad_instruccion_sistema` pasa a **`cableada`** con su `puntos_cobrados` y su test de extremo a
extremo, que existe desde la fase 2 (`crates/core/hecate-node/tests/instruccion_generacion.rs`).

## 10 · Verificación

```bash
.venv/Scripts/python.exe scripts/measure-banco-v92.py --seco   # 0 generaciones, el plan
.venv/Scripts/python.exe scripts/measure-banco-v92.py          # las 283, 18 minutos
.venv/Scripts/python.exe scripts/analiza-banco-v92.py          # la nota, el delta, la ley
.venv/Scripts/python.exe scripts/build-capacity-contratos-v92.py   # el reparto por contrato
.venv/Scripts/python.exe scripts/compute-capacity.py --quiet   # CAPACIDAD: 68.23
```
