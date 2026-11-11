# Contraste de P3, y las dos mitades del ítem (v91 · T15, T17, T18)

**P3 se falsa.** Este documento publica el contraste con su criterio, la separación entre lo que movió
el instrumento y lo que movió el sistema, y el delta del ítem calculado contra **el valor que la
fórmula tiene cargado**, leído del árbol.

No hay una sola cifra escrita a mano: todas salen de
`python scripts/analiza-latencia-v91.py`, que a su vez lee `examples/latencia-v91.json` y
`scripts/compute-capacity.py --json`.

---

## 1 · P3, con su criterio delante

| | |
| --- | --- |
| **la predicción** | re-medida con el protocolo de R142, `latencia_p50` da **≥ 0,55** |
| **el criterio de falsación** | `< 0,30` → la medición de 9 717 ms **sí era representativa** y H1 se falsa |
| **lo medido** | `p50 = 10 657,3 ms` → estado **0,1342** |
| **veredicto** | **FALSADA**: 0,1342 < 0,30 |

**Y no es un artefacto del ruido.** Las cinco pasadas del brazo del producto dieron:

| pasada | p50 (ms) | estado |
| ---: | ---: | ---: |
| 1 | 6 714,2 | 0,2130 |
| 2 | 6 020,3 | 0,2375 |
| 3 | 10 657,3 | 0,1342 |
| 4 | 10 736,8 | 0,1332 |
| 5 | 10 678,7 | 0,1339 |

**La más favorable de las cinco da 0,2375, que sigue por debajo de 0,30.** P3 se falsa en todo el
rango medido, no en la mediana. Es la única forma de que una falsación valga: si se hubiera publicado
la mediana sola, alguien podría decir que con otra pasada se habría salvado. Con las cinco, no.

### 1.1 · Qué significa falsar P3

P3 decía que la cifra mejoraría porque el instrumento medía otro trabajo. **Falsarla significa que el
producto, medido con su propia configuración, es tan lento como el instrumento de la ronda 90**: 10 657
ms frente a 9 717 ms, un **9,7 % más lento**, no un 4,5× más rápido.

> **H1 se falsa con P3, y por una razón que el prompt no previó:** el producto **también llena su tope**.
> Escribe **62,12** tokens con un tope de 64, que es el **97,1 %** del tope. El instrumento de la ronda
> 90 escribía 91,72 con un tope de 96, el **95,5 %**. Los dos llenan su tope; lo que los separa es
> **96 − 64 = 32 tokens**, y la diferencia medida es **91,72 − 62,12 = 29,60**.

Es decir: la afirmación del prompt —*«el producto emite 20,21 tokens»*— **no se sostiene contra el
código**. 20,21 no es lo que el producto emite; es lo que emite un volcado que **sí** llevaba una
instrucción de brevedad por mensaje de sistema, y que el producto **no manda**
(`docs/operations/configuracion-del-producto-v91.md`).

**El instrumento de la ronda 90 era, en latencia, casi exacto.** Su error no estaba en el tamaño del
trabajo medido: estaba en atribuirle el tope del producto. La cifra de 9 717 ms describe bien lo que
tarda el producto en contestar sin que nadie le pida brevedad.

---

## 2 · T17 · Cuánto es instrumento y cuánto es sistema

Los cuatro brazos, con sus dos cifras y su estado. **La tabla es la descomposición de la ronda 90**, y
no hace falta ninguna estimación: cada fila es una medición sobre las **mismas 40 tareas**, con la
**misma semilla** y `temperature = 0`.

| medición | tokens | p50 (ms) | estado del ítem | qué movió |
| --- | ---: | ---: | ---: | --- |
| **el producto, medido** | **62,12** | **10 657,3** | **0,1342** | la referencia: crudo, sin sistema, tope 64 |
| + plantilla de chat | 46,30 | 6 275,8 | 0,2279 | **la plantilla sola** (−25 %) |
| + instrucción de brevedad | 21,98 | 1 487,9 | **0,9611** | **la instrucción de entrega** (−53 %) |
| el volcado, reproducido | 23,73 | 1 595,5 | 0,8963 | nada: **reproduce los 23,73 del volcado de la v3.6.0** |
| la ronda 90 (citada, R14) | 91,72 | 9 717,2 | 0,1472 | **el tope a 96** |

### 2.1 · Las dos palancas, medidas por separado

$$\text{tope: } 91{,}72 \to 62{,}12 \quad = \quad \frac{91{,}72}{62{,}12} = \mathbf{1{,}48\times}$$

$$\text{instrucción: } 62{,}12 \to 21{,}98 \quad = \quad \frac{62{,}12}{21{,}98} = \mathbf{2{,}83\times}$$

$$\text{producto de las dos: } 1{,}48 \times 2{,}83 = \mathbf{4{,}18\times} \quad\text{frente al } 4{,}54\times \text{ del prompt}$$

**El 4,54× del prompt se descompone en un 1,48× de tope y un 2,83× de instrucción.** La instrucción es
**casi el doble** de palanca que el tope, y es la que el producto no tiene.

> **La afirmación central de la ronda se sostiene, pero no por el camino que el prompt decía.** El cuello
> es la verbosidad —62,12 tokens donde caben 15,0— y la palanca no es «medir mejor»: es **una línea que
> está en los medidores y no está en el camino de la petición**. La frase del prompt 62 se aplica al
> revés: aquí la capacidad está en los **instrumentos** y no en el **producto**.

### 2.2 · El quinto brazo no es una medición nueva

La fila «la ronda 90» **no se re-mide** (R14): se cita de `examples/latencia-v90.json`. Está en la tabla
porque es el punto de partida de la descomposición, y una descomposición sin su punto de partida no se
puede comprobar.

### 2.3 · Dónde está el ruido, y dónde no

| magnitud | ¿es determinista? | evidencia |
| --- | --- | --- |
| **tokens por tarea** | **sí** | 62,12 / 46,30 / 21,98 / 23,73 **idénticos en las tres corridas** de la ronda |
| latencia p50 | **no** | rango del **44,26 %** en la mediana de 5 pasadas; Δ mínima **4 716,5 ms** |

**Eso no es un defecto del instrumento: es su resolución declarada** (R126). El delta mínima de 4 716,5
ms significa que este instrumento **no puede distinguir** dos configuraciones que difieran en menos de
4,7 s. Y por eso la tabla de §2 compara **tokens**, que sí distingue, y usa la latencia solo para los
saltos que la superan.

**El salto que sí la supera:** de 10 657,3 a 1 487,9 ms hay **9 169,4 ms**, casi el doble de la Δ
mínima. La instrucción de brevedad baja la latencia de forma **medible**. El salto del tope (10 657 →
6 276 = 4 381,5 ms) **no** la supera: está dentro del ruido, y por eso **no se afirma**.

> Esta es la lección del ADR 0097 aplicada por segunda vez en la ronda: **un instrumento sin resolución
> declarada no mide**, y uno con resolución declarada **solo mide lo que supera su resolución**. Lo
> demás se publica como `no medible`, aunque el signo sea el que conviene.

---

## 3 · T18 · El ítem, antes y después

### 3.1 · `latencia_p50`, peso 0,06

| | |
| --- | ---: |
| valor que la fórmula tiene cargado | **0,500157** (leído de `compute-capacity.py --json`) |
| valor medido con el producto | **0,134180** |
| Δ de estado | **−0,365977** |
| **en puntos** | **−2,196** |
| Δ mínima en puntos | 0,247 |
| ¿supera la resolución? | **sí** |

### 3.2 · `tokens_por_tarea`, peso 0,03

| | |
| --- | ---: |
| valor que la fórmula tiene cargado | **0,742574** (de 20,21 tokens, `policies-ab-v39.json`) |
| valor medido con el producto | **0,241468** (de 62,12 tokens) |
| Δ de estado | **−0,501106** |
| **en puntos** | **−1,503** |

### 3.3 · El total, y el contraste con P5

| ítem | puntos |
| --- | ---: |
| `latencia_p50` | **−2,196** |
| `tokens_por_tarea` | **−1,503** |
| **total de los dos** | **−3,699** |

**P5 decía −1,07 ± 0,30.** La banda es `[−1,37, −0,77]`. Lo medido es **−3,699**, que está
**2,33 puntos por debajo del límite inferior**: **P5 se falsa**, y el motivo es el mismo de §1.

**P5 se falsó porque su premisa era la del prompt.** El −1,07 se calculó suponiendo que el valor
honesto de los tokens era el de la ronda 90 (`0,492149`, de 20,21 tokens). El valor honesto medido es
**0,241468**, porque el producto escribe **62,12**. La diferencia entre los dos estados de tokens,
`0,492149 − 0,241468 = 0,250681`, por el peso 0,03 y por 100, son **0,752 puntos** más de caída; y la
latencia honesta cae **2,196** en vez de los **2,118** que declaró V90-1.

### 3.4 · El `Δ del instrumento` aparte del `Δ del sistema` (R138)

| causa | qué compara | puntos |
| --- | --- | ---: |
| **Δ del instrumento** | medir con el tope del producto (64) en vez del tope de la ronda 90 (96) | **−0,078** |
| **Δ del sistema** | no tener instrucción de entrega frente a tenerla | **−6,20** |

El segundo se calcula con las dos filas medidas del §2 y **no se suma al primero como si fuera uno
solo**: son dos preguntas distintas. El instrumento **apenas** movió la cifra (−0,078 puntos); lo que la
mueve es que **el producto no pide brevedad**.

> **Pero hay un tercer movimiento, y es el que de verdad cambia la ronda:** el ítem de tokens no se
> mueve por el instrumento de latencia, se mueve porque **la fuente que lo alimentaba medía otro
> sistema**. De `0,742574` a `0,241468` hay **−1,503 puntos** que no son ni instrumento ni sistema: son
> **una cifra que nunca fue del producto**. Se publican aparte por eso.

---

## 4 · Lo que esta fase deja, en tres frases

1. **El instrumento de latencia de la ronda 90 no estaba midiendo otro trabajo**: 9 717 ms frente a
   10 657 ms es un 9,7 % de diferencia, y las dos configuraciones llenan su tope. H1 se falsa.
2. **El valor de 20,21 tokens nunca fue el del producto.** El producto escribe **62,12** porque nadie
   le pide brevedad. El ítem de tokens cae **1,50 puntos** solo por corregir la fuente.
3. **La palanca existe y es grande —la instrucción de brevedad baja de 62,12 a 21,98 tokens, −64,6 %—**
   pero no se adopta aquí: se adopta en la fase 3 con la nota delante (R143). Y el salto de latencia que
   produce **sí supera la resolución** del instrumento; el del tope, no.

## 5 · Lo que este documento NO hace

- **No adopta la instrucción de brevedad.** Fase 3, con ablación (R106) y con la nota (R143).
- **No afirma el salto de latencia del tope.** 4 381 ms está por debajo de la Δ mínima de 4 716,5 ms.
- **No re-mide la falsación de P3.** Se falsó una vez, con las cinco pasadas publicadas (R14).
- **No suma los deltas de §3.4 como si fueran uno.** Son tres preguntas distintas y se publican
  separadas.

## 6 · Verificación

```bash
.venv/Scripts/python.exe scripts/analiza-latencia-v91.py
```

La salida trae el contraste de P3 con su criterio, la tabla de §2, el delta de los dos ítems **leídos
del árbol**, y la separación por causa. Nada de eso está escrito en este documento a mano.
