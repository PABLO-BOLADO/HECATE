# Capacidad demostrada: 15,62 % — solo lo medido en las últimas tres rondas o en este árbol; el resto paga 0 (saneamiento de 2026-12)

> **Saneamiento de 2026-12 (fase 2).** La fórmula aplica ahora tres reglas que antes no aplicaba:
> un ítem con la fuente declarada `retirada` aporta 0; un ítem `stale` (más de
> `ANTIGUEDAD_STALE = 3` rondas) aporta 0; un artefacto que declara `medible: false` aporta 0.
> `tests_en_verde` lee `examples/tests-verdes.json` en vez del literal `1.0`,
> `falsaciones_con_artefacto` es `falsado / total` en vez de `falsado / max(falsado, 1)` e
> `interfaces_de_primera` cuenta solo el medio ejercido (ethernet y loopback: 0,400). Los 25 ítems
> y sus pesos siguen donde estaban (R67, R88); lo que cambia es cuánto paga cada uno. La cifra
> anterior, **70,43 %**, queda como cifra histórica y no es la capacidad de hoy. Lo encontrado y
> la reparación están en [`saneamiento-2026-12.md`](saneamiento-2026-12.md).
>
> **Reglas 33 y 38.** El número lo produce `scripts/compute-capacity.py` desde los ficheros de
> medición, y `verify.sh` falla si este documento dice otro. La Regla 38 (subir ≥2 puntos por
> release) está retirada por el ADR 0273 y el paso 27 de `verify.sh` es un aviso, no una puerta.
>
> **La pregunta cambió.** La métrica anterior medía «cuánto del plan v4 se cumplió», y por eso bajó
> cinco releases seguidos cuando una hipótesis se falsaba: de 37,56 a 36,56 por aprender que el
> routing no funcionaba ([`progress-history.md`](progress-history.md),
> [`progress-diagnosis.md`](progress-diagnosis.md)). Ésta mide **qué puede hacer el sistema hoy, con
> un comando que lo demuestre**. Desde el prompt 73 mide **siete** dimensiones, desde la ronda 82
> **ocho** —la octava es `Manifestacion`— y **veinticinco ítems**. Desde la ronda 78, uno de ellos es
> el banco compuesto.

**CAPACIDAD: 15.62**

### Lo que paga cada ítem en la ronda 104

| ítem | peso | estado | aporta | qué dice la fuente |
| --- | ---: | ---: | ---: | --- |
| `calidad_del_banco` | 0.04 | 0.000 | 0.00 | medido en la ronda 94: `stale`, aporta 0 |
| `tareas_compuestas_resueltas` | 0.04 | 0.000 | 0.00 | medido en la ronda 78: `stale`, aporta 0 |
| `tests_en_verde` | 0.05 | 0.000 | 0.00 | `examples/tests-verdes.json` declara `medido: false`: la puerta no ha dejado medición en esta ronda |
| `supervivencia_al_fallo` | 0.05 | 0.000 | 0.00 | medido en la ronda 72: `stale`, aporta 0 |
| `estabilidad_de_la_politica` | 0.02 | 0.000 | 0.00 | medido en la ronda 71: `stale`, aporta 0 |
| `interfaces_de_primera` | 0.07 | 0.400 | 2.80 | fuente viva: 5 módulos con `impl TransportStream for`, 2 con medio ejercido (ethernet, loopback) |
| `nodos_fisicos` | 0.05 | 0.333 | 1.67 | fuente viva: esta máquina + 0 documentadas con `uname -a` real (objetivo 3) |
| `tokens_por_tarea` | 0.03 | 0.000 | 0.00 | medido en la ronda 94: `stale`, aporta 0 |
| `latencia_p50` | 0.06 | 0.000 | 0.00 | fuente retirada en `PROCEDENCIA` (ronda 51): aporta 0 |
| `falsaciones_con_artefacto` | 0.06 | 0.065 | 0.39 | fuente viva: `audit-tickets.py` → 10 falsados de 155 |
| `cero_huerfanos` | 0.06 | 1.000 | 6.00 | fuente viva: `audit-tickets.py` → 0 huérfanos de 155 |
| `ttft_p50` | 0.05 | 0.000 | 0.00 | medido en la ronda 77: `stale`, aporta 0 |
| `e2e_100` | 0.04 | 0.000 | 0.00 | medido en la ronda 77: `stale`, aporta 0 |
| `e2e_500` | 0.02 | 0.000 | 0.00 | medido en la ronda 77: `stale`, aporta 0 |
| `overhead_hecate` | 0.05 | 0.000 | 0.00 | medido en la ronda 77: `stale`, aporta 0 |
| `streaming_first` | 0.02 | 0.000 | 0.00 | medido en la ronda 77: `stale`, aporta 0 |
| `throughput` | 0.02 | 0.000 | 0.00 | medido en la ronda 77: `stale`, aporta 0 |
| `acierto_del_banco` | 0.02 | 0.000 | 0.00 | medido en la ronda 94: `stale`, aporta 0 |
| `calibracion` | 0.04 | 0.648 | 2.59 | `retirados-v102.json` → 0,6483 [0,6192; 0,6783], veredicto `no_separable` |
| `cobertura_de_categorias` | 0.02 | 0.000 | 0.00 | medido en la ronda 94: `stale`, aporta 0 |
| `robustez_en_dificil` | 0.04 | 0.544 | 2.18 | `retirados-v102.json` → 0,5441 [0,4712; 0,6098], veredicto `no_separable` |
| `capacidad_solo_tejido` | 0.06 | 0.000 | 0.00 | `eje-capacidad-v103.json` declara `medible: false`: aporta 0 |
| `cobertura_coste` | 0.04 | 0.000 | 0.00 | retirado por su control (`entra_en_la_formula: false`) y `stale` (ronda 91) |
| `coherencia` | 0.03 | 0.000 | 0.00 | retirado por su control (`desenlace: efecto real (negativo)`) y `stale` (ronda 87) |
| `versatilidad` | 0.02 | 0.000 | 0.00 | retirado por su control (`entra_en_la_formula: false`, ronda 103) |

La suma sin redondear es **15,6196**, que la fórmula publica como **15,62**; la columna «aporta»
redondeada a dos decimales suma 15,63 (2,80 + 1,67 + 0,39 + 6,00 + 2,59 + 2,18) por el redondeo de
cada fila.

> **La ronda 103 baja 0,01 puntos publicados, de 70,44 a 70,43, y la bajada se publica porque es
> cierta.** No es una regresión del producto: es una corrección de instrumento. `calibracion` y
> `robustez_en_dificil` (0,08 de peso) se cobraban con un juez que R84/R96 retiraron; ahora leen la
> remedición de la ronda 102, que trae juez de tres componentes, intervalo al 95 % y veredicto
> `no_separable`. La resta cruda es
> `0,04·(0,6483−0,6701) + 0,04·(0,5441−0,5255) = −0,0128` **`puntos_de_capacidad`** (ó **−0,000128**
> en fracción: la misma cantidad) — capacidad exacta **70,4393 → 70,4265**
> —, y el valor publicado cruza una centésima porque la cifra sin redondear estaba a 0,0007 del
> borde. Queda dentro de la banda **±0,01** declarada al abrir la ronda. Ver
> [`instrumento-retirado-v103.md`](instrumento-retirado-v103.md) y el ADR 0266.
>
> **«No separable» no es un cero.** El valor publicado en la ronda 72 (0,6701 para calibración) cae
> dentro del intervalo de la remedición [0,6192; 0,6783]: los dos números no se distinguen a esta
> resolución (R126). Se cobra el de la remedición porque viene del instrumento vivo, no porque sea
> mejor ni peor.
>
> **El reloj de la fórmula ya no está parado.** Hasta esta ronda `compute-capacity.py` decía
> `RONDA_ACTUAL = 94` con el árbol en la 103, y cada ítem medido en la 94 publicaba `antiguedad: 0`
> —nueve rondas de menos—. Ahora la ronda se **deriva** de `examples/ronda-vigente.json`, que escribe
> `scripts/ronda-vigente.py` desde `Cargo.toml` y el ADR de release (ADR 0265). `calidad_del_banco`
> pasa de edad **0** a **9**, y con `ANTIGUEDAD_STALE = 3` **los 25 ítems quedan `stale`**: la
> lectura anterior, con ocho fuentes aparentemente frescas, era el artefacto de un reloj parado.
>
> **Ningún eje entra por omisión.** El eje de capacidad cobraba **3,00 puntos** porque su artefacto
> no declaraba `entra_en_la_formula`; `versatilidad` seguía declarándose dentro después de que el ADR
> 0257 la retirara. Los artefactos v103 declaran el flag, y la ausencia aporta 0 y pone la puerta en
> rojo con el nombre del fichero (ADR 0267).

> **La ronda 99 sube 1,17 puntos, de 69,27 a 70,44, y sube encendiendo hardware por primera vez.**
> El binario con CUDA contesta `--list-devices` con `CUDA0: NVIDIA RTX PRO 500 Blackwell
> Generation Laptop GPU (6085 MiB, 5050 MiB free)` donde el de CPU contestaba `(none)`, y sobre
> las mismas 140 tareas hace **10,4945×** lo que hace en CPU (18,18 → 190,80 tok/s, medianas de
> cinco corridas alternadas). El ítem `throughput` pasa de **0,4136** a **1,0000**: peso 0,02,
> **+1,1728 puntos**, y son los 1,17 que la fórmula decía que pagaría. `latencia_p50` **no se movió
> y no podía**: ya estaba en 1,0000 (1 298,1 ms contra una meta de 1 430,0), y D99-S4 lo predijo
> antes de medir — las dos lecturas comparten denominador, así que un acelerón mueve las dos y la
> que no tenía sitio se quedó quieta. **Una palanca, no dos.**
>
> **R38 no se paga: 70,44 contra 70,92, faltan 0,48.** Los 0,48 son de la composición y la
> composición no se puede cablear, por tres puertas cerradas y cada una con su cifra. La que
> cruzará el objetivo es `corroborada+marcador` — 15 de 22, +0,7792, **71,2192**, con 0,30 de
> margen — y **destruye 7 de los 11 aciertos que las células ya tenían** (`preserva_los_aciertos`
> 0,3636): R172 lo prohíbe con esas palabras. La única que preserva los 11 es `confianza+marcador`
> — 20 de 22, cero destruidos, +2,1453, **72,5853** — y no se cablea porque el contrato no
> transporta la confianza. Añadir ese campo **es una ronda**, y el documento lo dice en vez de
> empezarla a la mitad. El veredicto completo, con las cinco estrategias y sus cuatro cifras, está
> en [`silicio-v99.md`](silicio-v99.md).
>
> **El umbral de 19 victorias de la ronda 98 no es la condición que ata, y decirlo importa.** La
> ronda 98 rechazó `corroborada` por sacar 15 contra un umbral de 19, y ese umbral era del coste
> condicional. La condición que de verdad lo prohíbe es la **preservación**, y ningún recuento de
> victorias la levanta: ganar 15 de 22 destruyendo 7 de los 11 que ya se acertaban es cambiar
> aciertos por otros aciertos, no añadirlos.

> **Round 98 does not move the figure either: 69,27 → 69,27, Δ +0,00, and both causes are named.**
> The round tried two software levers and both are published with their tables. **Phase 3** measured
> every base the binary *can* choose: the aggregation only wins (20 of 22) with the base ordered by
> the declared `confianza`, and `CompletionResponse` does not carry a per-answer confidence, so that
> base **cannot be wired**. The best wireable one is `corroborada`, 15 of 22 → **70,0492**, 0,87 short
> ([`base-que-el-binario-puede-elegir-v98.json`](../../examples/base-que-el-binario-puede-elegir-v98.json),
> [ADR 0232](../adr/0232-the-base-the-binary-cannot-choose.md)). **Phase 5** is worth **0** without a
> human signature: `creatividad` scores 0,2190 against an instrument ceiling of 0,6000 and a threshold
> of 0,7000, so no answer can be correct, and withdrawing the category would have raised the figure by
> 0,2858 points without the system knowing anything new
> ([ADR 0234](../adr/0234-withdrawing-a-category-is-not-fixing-it.md)). **Σ mínimum steps = 1,2727**
> against the 2,00 of R38: one step in each axis, all at once, **does not pay a minor**
> ([`resolucion-ejes-v98.md`](resolucion-ejes-v98.md), [ADR 0236](../adr/0236-the-state-of-the-manifestation.md)).
> The delta that governs is the **system** one and it is **−2,38** (R103); the +6,91 is a different
> definition of the same formula and the +0,35 compares against the base written in R38.

> **La ronda 97 tampoco mueve la cifra: 69,27 → 69,27, Δ +0,00, y la causa está nombrada.** La ronda
> se abrió con la hipótesis de que *componer no puede perder lo que sus células ya aciertan*, y la fase
> 2 midió la composición que **no** pierde: `preservacion_sin_descarte` convierte **9 de 11** y solo
> pierde 3 → 17 de 22, **+1,6364 puntos**. Lo que la hundió fue el precio: **×4,93 tokens** restan
> **−0,9094** en la misma fórmula, y el neto **+0,7270** deja la capacidad en **69,9970** — por debajo
> de 70,92. **Preservar empata; convertir paga; y convertir arrastrando tres células se lo cobra a sí
> mismo** ([`fase-2-closures-v97.md`](fase-2-closures-v97.md), [ADR 0224](../adr/0224-route-a-closes-falsado.md)).
>
> **Lo que nadie había calculado y la ronda publica:** si las 71 tareas que **ninguna célula** resuelve
> se resolvieran por el lado del tejido, el eje pasaría de 11 de 22 a 82 de 93 — **71,5603**, que cruza
> el release por +0,6403 y queda **1,0430 por debajo** de los dos nodos. **Incluso el software perfecto
> paga menos que el hardware**, y además no se alcanza: la mejor célula resuelve **2 de 71**
> ([`fase-4-closures-v97.md`](fase-4-closures-v97.md), [ADR 0226](../adr/0226-the-decision-with-a-date.md)).
>
> **Σ resoluciones = 1,2727 < 2,00 = R38.** Frente a la ronda 96 (`0,6727`) **sube**, y la subida se
> publica: la 96 leía versatilidad como `1/5` cuando su fórmula es `ganadas / 2 exigidas`, y con `1/2`
> un paso vale **1,0000** en vez de `0,4000`. Son los mismos cero leídos con el denominador que la
> fórmula declara — el eje sigue en `ganadas = []` de 2 categorías. Frente a la ronda 88 (`1,7910`)
> **baja**, porque el eje de capacidad pasó de `n = 8` a `n = 22` y dos ejes fueron retirados por sus
> propios controles. Las dos direcciones viajan con la cifra que las produjo
> ([`resolucion-ejes-v97.md`](resolucion-ejes-v97.md), [ADR 0227](../adr/0227-the-four-axes-each-with-its-verdict.md)).
>
> **La ronda 96 NO MUEVE la cifra: 69,27 → 69,27, Δ +0,00, y esa es la noticia.** La ronda se abrió
> con un disparo que se puede leer sin adjetivos —*«que el tejido gane al router en al menos 60 de
> 140 tareas, o que se publique con tabla que no puede»*— y lo segundo es lo que pasó: **cinco
> estrategias de agregación medidas contra su ablación y ninguna bate al router.**
>
> **Lo que la ronda sí cambia es el diagnóstico, y llevaba tres rondas mal puesto.** La ronda 94 dijo
> que el cuello del eje era **el banco** (ocho tareas emparejadas). La 95 lo midió sobre 140 y salió
> un empate. La 96 mide cinco agregaciones y encuentra el cuello de verdad:

| estrategia | compone | tejido | router | ventaja | `p` | tokens |
| --- | :---: | ---: | ---: | ---: | ---: | ---: |
| `seleccion` (ablación) | no | 11 | 11 | **+0** | 1,0 | 2 366 |
| `consenso_numerico` | sí | 10 | 10 | **+0** | 1,0 | 2 459 |
| `consenso_textual` | sí | 11 | 11 | **+0** | 1,0 | 2 381 |
| `union_corroborada` | sí | 8 | 19 | **−11** | 0,0522 | 1 879 |
| `fusion_conclusion` | sí | 7 | 14 | **−7** | 0,1892 | 7 442 |

> **La que compone y la que selecciona empatan; las dos que componen de verdad PIERDEN.** El cuello
> no es el banco, ni la potencia estadística, ni el juez: es **la agregación**. Eso está nombrado con
> su tabla y su causa (R169), y **nada se cablea** porque no hay neto positivo que cablear (R164).
>
> **Lo que la ronda sí deja dicho, y no se puede volver a aplazar:** el software disponible con
> instrumento válido suma **0,335** puntos (`tareas_compuestas_resueltas` 0,0492 +
> `cobertura_de_categorias` 0,2858) y faltan **1,65** para un minor. La compra de dos nodos cruza
> R38 (**72,6033 ≥ 70,92**) y **no** cruza la condición A del ADR 0061 (**72,6033 < 80,00**). Las dos
> cifras se publican juntas y **la decisión se eleva al titular**
> ([`techo-v96.md`](techo-v96.md), [ADR 0220](../adr/0220-dos-condiciones.md), R171).
>
> **Σ pasos mínimos = 1,2727 < 2,00 = R38** en la ronda 97 (`0,6727` en la 96, y la subida está
> explicada arriba). Un paso mínimo en cada eje no paga un minor, y el eje de capacidad paga 0,2727
> por paso con un techo de 3,0000 que exige ganar **las 22** discordantes
> ([`resolucion-ejes-v97.md`](resolucion-ejes-v97.md) §2).

> **La ronda 95 SUBE 0,75 puntos, de 68,52 a 69,27, y sube por la razón más incómoda de todas: la
> cifra anterior era la de una octava parte del banco.** Cuatro rondas midieron el eje de capacidad
> sobre **8** tareas cuando el banco sellado tenía **140** desde la ronda 79. Con 8, el reparto
> `3-5` parecía «el tejido pierde»; sobre las 140 es un **empate 11-11** (`p = 1,0`).
>
> **No es un banco nuevo.** Los dos sellos (`a64c19bf…` y `40b883d4…`) son los mismos que cuando se
> midió sobre 8 tareas; lo que cambió es cuánto del banco se leyó. `0,3750 → 0,5000` con peso
> `0,06` son `(0,5000 − 0,3750) × 0,06 × 100 = +0,75` exactos, y la cifra que se cobra es la del
> banco entero ([ADR 0211](../adr/0211-el-eje-mide-empate.md) §4, R167).
>
> **Lo que NO se puede leer de esta subida:** el tejido no supera a la mejor célula. Empata 11-11 y
> pierde en las 7 categorías, entre −0,0466 y −0,1162
> ([`resolucion-ejes-v95.md`](resolucion-ejes-v95.md) §6). **El +0,75 es haber medido bien un
> empate, no haber ganado nada.**

> **La fase 8 BAJA la cifra otros 0,09 puntos, de 68,61 a 68,52, y la bajada es la más incómoda de
> las tres: el ítem que llevaba tres rondas nombrado como «la palanca del minor» no tenía
> instrumento.** `tareas_compuestas_resueltas` se cobraba con `acierta()`, que compara **la última
> cifra** de la respuesta con la de la referencia.
>
> **El tejido parafrasea.** En la tarea `X-002` la respuesta compuesta es
> *«En Rust, se declara una constante con la palabra clave `const` … `const MY_CONSTANT: i32 = 42;`.
> Júpiter es el planeta más grande del sistema solar.»* — resuelve la tarea, y los **tres**
> comparadores léxicos dicen que no:
>
> | comparador | qué mide | X-002 | sobre 61 tareas |
> | --- | --- | :---: | ---: |
> | `A_publicado` | la última cifra coincide | no | **8** |
> | `B_contencion` | la referencia aparece literal | no | **0** |
> | `C_compuesto` | piezas literales + final correcto | no | **0** |
>
> **Un comparador léxico no puede leer una respuesta parafraseada**, y 25 de 61 tareas del volcado
> de la ronda 89 no tienen **ni una sola pieza literal** presente. Con el instrumento que sí puede
> —la nota semántica que el banco ya trae, medida con `EmbeddingJudge`— el tejido resuelve
> **1 de 61**, no 7. **El ítem estaba sobrevalorado 7 veces.**
>
> | | antes | ahora |
> | --- | ---: | ---: |
> | base | `7/61` = 0,114754 | **`1/61` = 0,016393** |
> | valor (1 de 4 bancos) | 0,028689 | **0,004098** |
> | aporta | 0,1148 puntos | **0,0164 puntos** |
> | techo (4 de 4, base 1) | 0,0656 puntos | **0,0656 puntos** |
>
> **Y su techo no paga un minor ni siendo perfecto.** Aunque el tejido resolviera las 61 tareas y
> los cuatro bancos confirmaran, el ítem aporta **0,0656 puntos** de los **+2,00** que R38 pide.
> La condición `0,029 → 0,53` que el [ADR 0159](../adr/0159-release-decision.md) escribió era, además
> de aritméticamente imposible ([ADR 0165](../adr/0165-condition-derivation.md)), **la condición
> equivocada del ítem equivocado**: la `a` salía del margen que hacía falta para el minor, no de una
> rampa. La condición derivada es **`0,004098 → 0,016393`** con 4 de 4
> ([ADR 0206](../adr/0206-condicion-con-rampa.md), R162).
>
> **La resta de la ronda, entera:** `69,07 − 0,0718` (la función de throughput) `− 0,3834` (el
> contrato) `− 0,0984` (este ítem) `= 68,5064`. **Ninguna de las tres es una mejora del sistema:**
> las tres son instrumentos que dejaron de mentir, y las tres dejan la cifra **más baja y más
> verdadera**.
>
> **El ítem nombrado como sustituto es `calidad_del_banco`** —mayor margen con instrumento válido,
> 1,9672 puntos, con las 140 tareas y el juez de tres componentes—, y su condición derivada es
> `0,5082 → 1,0000`. **Tampoco basta sola:** el mayor techo individual del tablero son 1,9672 y R38
> pide 2,00. **Hacen falta dos**, que es lo que el [ADR 0157](../adr/0157-axis-resolution.md) ya
> había derivado por el otro camino.
>
> Comando: `python scripts/compute-capacity.py --json`.

> **La fase 5 de la ronda 94 BAJÓ la cifra otros 0,39 puntos, de 69,00 a 68,61, y la bajada vuelve a
> ser del instrumento, no del sistema.** El ítem `calidad_del_banco` se calculaba con una **tabla
> escrita a mano** que nombraba `calidad-banco-v92` para seis de sus componentes. El producto llevaba
> dos rondas ejecutando un contrato de generación **distinto**: la instrucción
> `«Responde de forma breve y directa.»` y un banco de 140 tareas medido en la ronda 94. La fórmula
> seguía cobrando el banco viejo.
>
> **Los seis ítems del contrato leían un artefacto de la ronda 92.** Se recablean al análisis de la
> ronda vigente —`examples/calidad-banco-v94-analisis.json`— y el efecto se mide: **−0,3834 puntos**.
> El desglose, con su signo:
>
> | ítem | antes | ahora | aporta |
> | --- | --- | --- | --- |
> | `calidad_del_banco` | 0,5645 | **0,5082** | +0,0132 |
> | `acierto_del_banco` | 0,4143 | **0,3500** | 0,0000 |
> | `cobertura_de_categorias` | 0,8571 | **0,8571** | 0,0000 |
> | `tokens_por_tarea` | 0,5016 | **0,3803** | −0,4325 |
> | `latencia_p50` | 1,0000 | **1,0000** | 0,0000 |
> | `throughput` | 0,3794 | **0,4136** | +0,0359 |
> | **suma** | | | **−0,3834** |
>
> **La predicción P3 decía +1,84 y el signo es el contrario.** El presupuesto esperaba que el
> throughput honesto —16,5449 tok/s sobre 140 tareas, medido cinco veces— subiera los ítems de
> eficiencia. Sube, sí: +0,0359. Lo que hunde la suma son los **tokens por tarea**, que pasan de
> 0,5016 a 0,3803 porque el banco de la ronda **no** es el de la 92 y sus tareas gastan **39,44**
> tokens donde el viejo declaraba **28,60** con un denominador que ya no es el mismo. P3 se cierra
> **falsada** ([`fase-4-closures-v94.md`](fase-4-closures-v94.md)).
>
> **Las dos bajadas de la ronda suman −0,46 y ninguna es una mejora del sistema:** −0,0718 de la
> función de throughput que no miraba sus argumentos ([ADR 0205](../adr/0205-funcion-sin-argumentos.md))
> y −0,3834 del contrato que la fórmula cobraba y el producto ya no ejecutaba. **69,07 − 0,0718 −
> 0,3834 = 68,6148**, que es la suma de las aportaciones al sexto decimal (0,686149). Una ronda que
> arregla dos instrumentos y publica **una subida** no ha arreglado nada: ha cambiado la regla de
> medida a su favor (R11, R14).
>
> **Lo que esto deja a la vista es el hueco, no el progreso.** Faltan **+2,31** para el objetivo
> 70,92 de R38 y **+2,00** para el minor, y ahora se sabe dónde: `tokens_por_tarea` aporta **0,0114**
> de los 0,06 que podría, y `calidad_del_banco` aporta **0,0203** de 0,04. La palanca nombrada para
> la ronda 95 sigue siendo `tareas_compuestas_resueltas` —hoy 0,0287, margen hasta 0,53— y **no está
> bloqueada por hardware**. No se cobra nada aquí: se publica.
>
> Comando: `python scripts/compute-capacity.py --json`.

> **La fase 3 de la ronda 94 BAJÓ la cifra 0,07 puntos, de 69,07 a 69,00, y la bajada es la prueba de que el
> arreglo era real.** El ítem `throughput` se calculaba con una función que **recibía dos argumentos y
> no miraba ninguno**: `throughput_en_tokens_por_segundo(0,5534; 28,60)` devolvía `17,2919` —un campo
> del artefacto de la ronda 92— y `throughput_en_tokens_por_segundo(0,9; 40,0)` devolvía **el mismo
> número**. Era una constante con dos argumentos decorativos.
>
> Con la conversión honesta son **15,8272 tok/s** (0,5534 × 28,60), no 17,2919: el estado pasa de
> **0,432297** a **0,395681** y el ítem pierde **0,07 puntos**. La ronda 93 se había regalado una
> décima leyendo un artefacto caducado sin comprobar la ronda.
>
> **Se publica la bajada entera y sin repartirla**, y se publica antes de buscar la palanca que la
> suba. Una ronda que arregla un instrumento y publica una **subida** no ha arreglado nada: ha
> cambiado la regla de medida a su favor ([ADR 0205](../adr/0205-funcion-sin-argumentos.md)).
>
> **Y lo que queda pendiente está medido, no prometido:** la medición de la ronda 93 da
> **44,7366 tok/s** (estado 1,000000, saturado contra la meta de 40) y valdría **+1,2086** puntos,
> pero **no se cobra**: su banco es de **35** tareas y su artefacto **no declara el modelo**, mientras
> el v92 sí. R142 exige que el instrumento se parezca al producto. La fase 4 mide las 140 tareas
> canónicas con el modelo declarado, y entonces se cobrará o no.
>
> **La ronda 93 SUBIÓ la cifra 0,84 puntos, de 68,23 a 69,07, y no por una mejora del sistema: por una
> unidad.** El ítem `throughput` dividía **0,5534 tareas/s** entre una meta de **40 tokens/s**. Un
> cociente entre magnitudes distintas no es una razón de avance, y llevaba cinco rondas dentro de la
> fórmula puntuando el 0,07 % de un sistema que estaba al 43 % de su meta.
>
> El factor que faltaba son los **tokens por tarea** (31,3), y lo publicaba el propio artefacto del
> throughput en un campo que el ítem no abría: **626 tokens / 20 muestras**. Con la misma unidad arriba
> y abajo, el estado pasa de **0,013835** a **0,432297** (`17,2919 tokens/s ÷ 40`). Δ = +0,8369 puntos.
>
> Es la misma clase de corrección que la ronda 87 hizo con los ejes: **el instrumento dejó de mentir**.
> Se publica la subida entera con su causa al lado, y no se reparte en cuatro mejoras que no existen.
>
> **La cifra sigue por debajo de la base de R38** (68,92, faltan +0,69 menos que antes) y del objetivo
> 70,92. R38 son **+2,00** sobre 68,92 y esta corrección no los da: da lo que el instrumento estaba
> escondiendo.

> **La ronda 92 SUBIÓ la cifra 4,77 puntos, de 63,46 a 68,23, y aun así NO cumplió R38** (la base es
> 68,92 y el objetivo 70,92). Lo que sube es real y lo que falta también: el presupuesto de la ronda
> calculaba **+8,58** para esta palanca y valió **+4,77**, porque dos de los seis ítems **bajaron**.
>
> **La divergencia está cerrada.** El banco mandaba `«Responde de forma breve y directa.»` y el
> binario no mandaba nada: **62,12 tokens frente a 20,21**, un factor de 3,07. Desde la ronda 92 el
> producto manda la instrucción, la publica por `/health` con su `sha256`, y hay un test de extremo a
> extremo que arranca el binario y comprueba que viaja. **Todo lo que se midió antes describía un
> sistema que el operador no podía ejecutar.**
>
> **Y al medirlo de verdad, dos ítems bajaron.** Sobre las 140 tareas del banco canónico, con el
> contrato: nota **0,5049** y acierto **0,35**. Sin instrucción: **0,5646** y **0,4143**. Es decir,
> acortar **cuesta** 0,06 de nota y 0,06 de acierto, y el `throughput` medido aquí (**0,5534 t/s**)
> no se parece al **9,4 t/s** que publicaba `api-latency.json` desde la ronda 13. Los tres ítems de
> calidad y el de `throughput` pierden **−1,27** puntos; los dos de eficiencia ganan **+6,04**.
> `calidad_del_banco` **no** se queda en el 0,5645 de la fuente retirada, y el número se publica tal
> cual (R11, R87).
>
> **Lo que no se mueve, y se dice.** `capacidad_solo_tejido` y `tareas_compuestas_resueltas` miden el
> tejido contra una célula sola sobre el banco compuesto: una célula sola no puede medirlos. Conservan
> su valor y su contrato viejo, y `examples/capacity-contratos-v92.json` publica los sub-totales por
> contrato de generación para que la suma no mezcle dos sistemas a escondidas (R152).
>
> **El detalle, ítem por ítem:** `latencia_p50` **+5,195** (10 657,3 → 987,9 ms) · `tokens_por_tarea`
> **+0,849** (62,12 → 28,60) · `cobertura_de_categorias` **0,000** · `calidad_del_banco` **−0,238** ·
> `acierto_del_banco` **−0,590** · `throughput` **−0,442**. Suma: **+4,774**.
>
> **La ronda 91 bajó la cifra 6,39 puntos, de 69,85 a 63,46, y la bajada se publicó (R11).** No fue un
> retroceso del sistema: fue el precio de que el número significara algo. La ronda encontró dos cosas
> que el árbol daba por buenas y las dos restaban.
>
> **`V90-3` · un eje premiaba acertar menos.** `cobertura_coste` tenía una curva estrictamente
> decreciente en `k` mientras las resueltas **subían**: estado **0,860460** con `k = 1` y 37
> resueltas, **0,174266** con `k = 6` y 45. La métrica mejoraba **consultando menos**. R144 y
> [ADR 0185](../adr/0185-inverted-axis.md) lo retiran, [ADR 0189](../adr/0189-cobertura-coste-correction.md)
> lo ejecuta: **−2,6856**. El peso **no se redistribuye** (R121). De los +0,93 que la ronda 90 se
> anotó con este ítem, **+0,9215** salían de este cociente.
>
> **`V90-1` · dos ítems se alimentaban de un instrumento retirado.** `tokens_por_tarea` y
> `latencia_p50` se calculaban desde `policies-ab-v39.json`, de la `v3.9.0`. La ronda 91 los volvió a
> medir sobre el producto real: **62,12 tokens por tarea** (no los 20,20 que suponía el estado
> 0,742574) y **10 657,3 ms de mediana** (no los 2 859 que suponía el 0,500157). Cobrarlos cuesta
> **−1,5033** y **−2,1959**. [ADR 0190](../adr/0190-retired-instruments-charged.md) los cobra porque
> la medición nueva existe y tiene su resolución declarada. **Los otros cinco ítems de juez retirado
> no se tocan**: re-medirlos es trabajo de otra ronda y cobrarlos con una cifra estimada sería peor
> que no cobrarlos.
>
> **Lo que NO se cobra es la palanca del formato corto, y es deliberado.** La fase 3 midió que pedir
> brevedad lleva la respuesta de **47,26 a 10,25 tokens** (−83,5 %) y vale **+6,15** puntos de
> eficiencia, con **−2,03** de nota. T43 decide adoptarla, pero `ingress.rs` **todavía no envía la
> instrucción**, así que el binario sigue escribiendo 62,12 tokens y no se cobra (R8). La proyección
> está publicada y marcada como proyección.
>
> **R38 no se alcanza y no se mueve el umbral.** Sigue en **+2,00** desde la base. La ronda 91 no
> puede emitir un minor con esta cifra; el ADR de release decide con ella.

| dimensión | peso | estado | aporta | con umbrales de la `v4.0.4` |
| --- | ---: | ---: | ---: | ---: |
| Cobertura | 0,12 | **0,3392** | **0,0407** | igual |
| Robustez | 0,12 | 0,9150 | 0,1098 | igual |
| **Disponibilidad** | **0,12** | **0,7225** | **0,0867** | **0,3725 → 0,0447** |
| Eficiencia | 0,12 | 0,6217 | 0,0746 | igual |
| **Velocidad** | **0,20** | **0,8940** | **0,1788** | **0,5750 → 0,1150** |
| **Fiabilidad escalable** | **0,20** | **0,6685** | 0,1337 | igual |
| Diagnóstico | 0,12 | 1,0000 | 0,1200 | igual |
| | | | **0,7441** | **0,6750** |

**Cobertura baja de 0,4217 a 0,3392 —0,3483 al cerrar la ronda 78 y 0,3392 con la 79—, y no porque
empeore el sistema:** el 0,12 de la
dimensión se reparte ahora en **tres** ítems y `tareas_resueltas` baja de peso 0,06 a 0,02 para darle
0,04 al banco compuesto ([ADR 0092](../adr/0092-capacity-includes-composite.md)). El ítem nuevo vale
**0,0287** —7 de 61 ponderado por **1 de 4** bancos que confirman— y aporta **0,0011 puntos**.
En la **ronda 79** los dos bancos ciegos entran en el denominador: el ítem pasa de **1 de 2** a
**1 de 4** confirmaciones, la capacidad baja de **74,52 % a 74,41 %** y la bajada **se publica**
por R11 ([`capacity-delta-v79.md`](capacity-delta-v79.md)). Dejar fuera dos mediciones que
desmienten la tesis sería quedarse con la evidencia que conviene, que es justo lo que esa ronda
investiga.

**Velocidad baja de 0,9000 a 0,8940** porque el `ttft` pasa de 222,8 a **226,15 ms** con la mediana de
diez corridas, y ese movimiento (−0,11 puntos de capacidad) está **por debajo de la resolución del
instrumento**: los 30,4 ms de `Δ` mínima frente a los 16,15 ms de diferencia (ADR 0097).

**Y Disponibilidad no se movió en esta ronda; la fila estaba obsoleta.** El documento arrastraba
`0,6688` / `0,0803` desde antes de que el `wifi.rs` llevara `interfaces_de_primera` a **1,000** en la
ronda 76 —que fue **+1,40 puntos de sistema** y sí están contados en la capacidad total—. Con el valor
vigente de la interfaz la fila es **0,7225 / 0,0867**, y se corrige aquí. **Lo que no cambia es la
cifra que importa: `nodos_fisicos` sigue en 1 de 3.**

Dos filas se mueven y por dos motivos distintos: **Disponibilidad** sube porque hay un transporte
nuevo de verdad (`interfaces_de_primera` 0,400 → 0,600), y **Velocidad** porque el ADR 0066
renegoció `e2e_100` y `e2e_500`. Solo la primera es una mejora del sistema.

### La subida, con su procedencia

| tramo | capacidad | qué la movió |
| --- | ---: | --- |
| `v4.0.3`, cinco dimensiones | 62,57 % | — (definición anterior) |
| prompt 73 T5, siete dimensiones | 40,72 % | velocidad e inteligencia entran **a cero** |
| prompt 73, dos dimensiones medidas | 58,95 % | +18,23 puntos de medición real |
| prompt 73, capas y calentamiento corregidos | 65,51 % | +6,56: el overhead real es 45,7 ms, no 187,1 |
| prompt 73, failover medido con el motor real | **64,74 %** | −0,77: la pérdida al caer el primario es 16,7 %, no 1,4 % |
| prompt 74, umbrales del ADR 0066 | 70,28 % | **+5,54 de definición**, no de sistema |
| prompt 75, transporte móvil (T23) | 71,68 % | +1,40 de sistema: `interfaces_de_primera` 0,400 → 0,600 |
| prompt 75, fase 4: mediana de 3 en régimen descansado | 71,76 % | +0,08: el `ttft` medido con criterio, no con una corrida suelta |
| prompt 75, transporte bluetooth (T24) | 73,16 % | **+1,40 de sistema: `interfaces_de_primera` 0,600 → 0,800** |
| prompt 76, transporte wifi (T11) | 74,56 % | **+1,40 de sistema: `interfaces_de_primera` 0,800 → 1,000** |
| prompt 76, ADR 0083 (ttft 150 → 210) | 75,97 % | **+1,40 de definición, no de sistema** |
| prompt 77, `ttft` medido en 222,8 ms | **75,52 %** | **−0,45: el `ttft` incumple su umbral de 210** |
| **prompt 78, R67: el banco compuesto en la fórmula** | **74,52 %** | **−0,89 de DEFINICIÓN: el 0,04 sale de `tareas_resueltas`; el efecto no se reproduce en un banco de dos** |
| **prompt 79, los dos bancos ciegos en la fórmula** | **74,41 %** | **−0,11: el ítem compuesto pasa de 1 de 2 confirmaciones a 1 de 4; ninguna de las dos confirma** |
| **prompt 82, los cuatro ejes en la fórmula, medidos sobre bancos ciegos** | **70,38 %** | **−4,03 de DEFINICIÓN: 0,15 de peso tomados de ítems que medían lo mismo o peor; los ejes, medidos hoy, valen poco y se publica. Incluye −1,24 por respetar el suelo de 0,04 de R67** |

**Y la lectura que manda para R38 no es la de la ronda, es la del release.** Con la vara de
`v4.1.0` —**mismos umbrales**— el sistema pasa de **64,74 %** a **67,50 %**: **+2,76 ≥ +2,00**, y ese
número **ya absorbe el −0,89 de R67 y el −0,11 de la ronda 79**. Por eso el release es **`v4.2.1`**
y no un parche ([ADR 0107](../adr/0107-release-v79.md) §1).

**Las dos cifras son ciertas a la vez:** la ronda baja 1,11 puntos porque **entra en la fórmula algo
que antes valía cero por construcción** (−0,89 en la 78) y porque **se admiten dos mediciones que
no confirman** (−0,11 en la 79), y el ciclo del release sube 2,76 porque el sistema, medido de la
misma manera que hace tres releases, es mejor que entonces.

**La subida de sistema de esta ronda es +1,40**, y la R38 pide +2,00: **no se cumple sin contar la
renegociación**. Por eso el release es **`v4.1.1`**. La cifra de 75,97 % se publica porque es la que
produce el script con los umbrales vigentes; **lo que no se publica es que sea toda del sistema.**

### Lo que falta para el 100 %, y de dónde sale

| ítem | peso | estado | si llegara a 1,00 |
| --- | ---: | ---: | ---: |
| `versatilidad` | 0,02 | **0,000** | **+2,00 puntos** |
| `tareas_compuestas_resueltas` | 0,04 | 0,029 | **+3,88 puntos** |
| `throughput` | 0,02 | 0,235 | +1,53 puntos |
| `nodos_fisicos` (a 3) | 0,05 | 0,333 | +3,33 puntos |
| `coherencia` | 0,03 | 0,375 | **retirado por su control (R121)**: 0,00 |
| `cobertura_coste` | 0,04 | 0,421 | +2,32 puntos |
| `capacidad_solo_tejido` | 0,06 | 0,375 | +3,75 puntos |
| `latencia_p50` | 0,06 | 0,500 | +3,00 puntos |
| `robustez_en_dificil` | 0,04 | 0,525 | +1,90 puntos |
| `calidad_del_banco` | 0,04 | 0,565 | +1,74 puntos |
| `ttft_p50` | 0,05 | 0,720 | +1,40 puntos |
| `interfaces_de_primera` | 0,07 | **1,000** | **0,00 — ya está al máximo** |

**La R38 ya no es la pregunta de esta ronda**, porque la respuesta es que **no cumple** (−4,03 contra
+2,00) y el release emitido es `v4.3.1`, no `v4.4.0`. Lo que manda ahora es la lista de arriba, y el
ítem más caro **no se arregla con código**:
`tareas_compuestas_resueltas` en 0,029 —el organismo no resuelve ninguna de las 140 tareas— sigue
siendo el suelo, y **`versatilidad` en 0,000 con 0 de 2 categorías** es la única fila que puede
duplicarse sin tocar el motor: basta un segundo `Specialist` con nicho distinto (R85).

El techo de `tareas_compuestas_resueltas` está medido en
[`thesis-v75.md`](../benchmarks/thesis-v75.md) y en
[`collective-intelligence-v76.md`](../benchmarks/collective-intelligence-v76.md) §3: ni una de las 40
compuestas supera el umbral de 0,70.

**Las subidas y las bajadas, cada una con su porqué:**

1. **+18,23** al añadir velocidad e inteligencia con sus medidas.
2. **+6,56** al descubrir que dos cifras publicadas eran artefactos del instrumento:
   - las tres capas de 62,0 ms cada una eran `resto / 3.0` — un reparto con nombre de medición;
   - el ítem `overhead_hecate` leía `overhead_ms` (la latencia de una petición mínima **entera**,
     con el prefill del motor dentro) cuando el ADR 0062 define el overhead como la suma de las
     cuatro capas propias.
3. **−0,77** al re-medir el failover con el motor real: la supervivencia baja de 0,986 a 0,833
   porque la pérdida al caer el primario es del 16,7 %, no del 1,4 % que declaraba la corrida
   anterior. **Es una bajada, y se publica** (Regla 11).

Con las cinco capas medidas de verdad contra `/tokenize`, `/detokenize` y los `timings` del servidor,
**el overhead es 40,5 ms y el umbral de 50 se cumple**. Además se añadió una corrida de
calentamiento descartada, sin la cual la primera medición paga la carga de 2 GB desde disco: eso
llevó el `ttft` de 386,6 a **208,4 ms** (estado 0,720, umbral 150) y el throughput de 5,8 a
**10,4 t/s**.

1. **+0,08** al pasar el instrumento de una corrida a la mediana de tres **en régimen descansado**
   (fase 4, §2): once arranques idénticos del mismo binario dan el `ttft` entre 188,8 y 239,6 ms
   (**21,2 % de rango**), así que la cifra dependía del estado térmico. Los tramos intermedios de
   esta ronda (71,54 y 71,41) son tandas calientes y se publican igual, con su criterio al lado.

**Dos de los seis números de velocidad cumplen ya su umbral** (`overhead` 1,00 y `streaming_first`
0,945). Los cuatro que no: `ttft` 0,709, `e2e_100` 0,084, `e2e_500` 0,063 y `throughput` 0,263.

**Ninguna subida viene de tocar la fórmula.** Los pesos son los mismos del T5; lo que cambió es que
hay medición donde había un reparto, y calentamiento donde había caché frío.

**Cómo se lee:** el software que existe **funciona** (robustez 0,9271: la puerta pasa, 16,7 % de
pérdida al caer el primario, σ 0,0277) y está **bien entendido** (diagnóstico 1,00: 151 tickets con
verificador, 0 huérfanos). Lo que falta es **calidad de respuesta** (0,5645 de nota media, 28 % de
tareas resueltas), **caminos** (2 de 5 interfaces, 1 de 3 placas) y **velocidad**: 0,5716 mide que
cuatro números están lejos de su umbral y dos ya lo cumplen.

**Cómo NO se lee:** no significa «el producto está al 65 %». La tabla completa, con la justificación
de cada peso y la sensibilidad, está en
[`../architecture/capacity-metric.md`](../architecture/capacity-metric.md).

> **Tampoco es comparable con el 36,56 % de la métrica retirada.** Son cantidades distintas: aquélla
> era «fracción del plan cumplido» con techo 65 (el 35 % del peso era hardware a cero).

> **La cifra retirada, por si alguna herramienta la cita.** El cálculo viejo sigue existiendo para no
> romper la cadena de `progress-inputs.json`, y da **PORCENTAJE: 36.56**. Se conserva como registro de
> lo que se medía antes, no como medida del proyecto.

## Las tres cifras del prompt que la medición desmiente

Antes de la tabla, esto. El prompt 63 traía una tabla de «estado verificado» y **tres de sus filas no
se sostienen** al medirlas contra `main`.

## Round 101 · the versatility axis is retired, and the capacity does not move

Round 101's phase 1 measured the one item that could reach R38 without a new bank, and the answer is
**no**. The tissue loses to a single cell in both categories, and its negative control — exercised
for the first time since round 87, because with 0 of 2 there was never a signal to shuffle — comes
out `artefacto`.

| category | best cell | note | tissue, no new cell | tissue, with it | Δ without | Δ with | min. detectable |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `matematicas` | `llama-3.2-3b` | 0,7157 | 0,5190 | 0,3160 | **−0,1967** | **−0,3997** | 0,1995 / 0,1256 |
| `razonamiento` | `llama-3.2-3b` | 0,5057 | 0,3153 | 0,2995 | **−0,1903** | **−0,2062** | 0,2003 / 0,1335 |

**Capacity 70,44 → 70,44.** The item's margin is 2,00 points and the round collects **zero**. R121
retires the axis (`entra_en_la_formula: false`) and its 0,02 weight **is not redistributed**
([ADR 0257](../adr/0257-the-versatility-axis-is-retired-by-its-own-control.md)).

**What moves is the ceiling, and it moves down.** The collectable bound falls from **22,56** to
**20,56**, which is the number `examples/techos-v101.json` published under
`techo_cobrable_si_el_control_no_separa` **before this control ran**. The instrument predicted its
own brake, and the publication keeps both figures so the fall is readable.

Three figures that the measurement corrects, and they are published as corrections:

- **Round 88's deltas did not reach their own resolution.** It published −0,0912 and −0,1265; the
  minimum detectable delta on this bank is **0,1995** and **0,2003**. The direction held and the
  magnitude never did.
- **The judge that runs today is not the one that produced round 88's figures.** Re-scoring round
  88's own answers gives 0,7446 → **0,7157** for the bar and 0,6533 → **0,5190** for the tissue. The
  ranking is preserved and the absolute notes are not; that is a change of instrument and it is
  declared (R14), not silently re-measured.
- **The bar did not rise.** The trap declared at open was that adding a cell also improves the best
  cell, so a win could be bought by lifting it. `llama-3.2-3b` stays at **0,7157** and **0,5057**
  with the pool at seven. The loss is the composition's: a seventh voter with a different answer
  distribution breaks majorities that six used to reach, and `matematicas` falls 0,5190 → 0,3160.

**What would unblock it** is a bank whose answer–task pairing cannot be shuffled: on the current
banks the shuffled signal is not zero for any composition, so no amount of cell-building makes this
axis pay. The brake is in the instrument, not in the product, and that is written down with a date
in [`fase-1-closures-v101.md`](fase-1-closures-v101.md) §6.

### 1. El margen sin capturar no es +0,1513: es +0,0509

El prompt resta `oráculo 0,7158 − constante 0,5645 = +0,1513`. Esa resta **mezcla dos jueces**:

| fila | con qué juez | constante | oráculo | margen |
| --- | --- | --- | --- | --- |
| `metrica_7_router_oraculo` | `matriz()` — juez **viejo** | 0,5918 | 0,7158 | **+0,1240** |
| `metrica_26` (nuevo) | `matriz_juez_nuevo()` — juez **activo** | 0,5645 | **0,6154** | **+0,0509** |

`metrica_7` usa el juez antiguo, y su propio `println` dice «margen del oráculo sobre la mejor
constante: +0.1240». El 0,7158 pertenece a esa vara. Con el juez que corre en producción el oráculo
baja a **0,6154** y el margen a **+0,0509**.

Es el mismo defecto que el ticket 5 del prompt 62: restar números medidos con varas distintas. Y no es
un detalle, porque **el margen es tres veces menor** de lo que el prompt supone. Eso hace que la tesis
central sea más difícil, no más fácil: no hay 0,15 de margen esperando a un router, hay 0,05.

El número correcto ya estaba publicado: `metrica_21` imprime «oráculo supera a la constante por
+0.0509» desde el prompt 61.

### 2. La redundancia no empeoró: 5 de 6 células son quitables

El prompt dice «5/6 células esenciales (empeoró de 4/6 quitables a 1/6 quitable)». `metrica_23` dice
lo contrario, en su propia línea:

```text
redundancia: 5 de 6 células quitables sin perder >5 %
```

Cinco quitables significa **una** esencial. La redundancia del tejido es buena, no mala.

### 3. No hay célula débil: `smollm2-135m` gana 5 tareas

El prompt dice que `smollm2-135m` «nunca gana (razonamiento 0,00 < mínimo 0,30)». Medido con el juez
activo:

```text
célula débil (nunca gana): []
```

La lista está **vacía**: ninguna célula se queda sin ganar. Y el reparto del oráculo de `metrica_26`
lo confirma: `smollm2-135m` gana **5 tareas** de 140. La afirmación era cierta antes de activar el
juez; con el juez por embeddings deja de serlo.

## La tabla de capacidad, con fuente por fila

El desglose completo lo imprime `python scripts/compute-capacity.py`. Cada estado sale de un fichero
con `generado_por` detras:

| item | peso | estado | fuente |
| --- | ---: | ---: | --- |
| `calidad_del_banco` | 0,15 | 0,5645 | `policies-ab-v39.json` → nota de la constante |
| `tareas_resueltas` | 0,15 | 0,2786 | `emergence-rescored.json` → 39 de 140 con umbral 0,7 |
| `tests_en_verde` | 0,10 | 1,000 | `verify.sh` completo |
| `supervivencia_al_fallo` | 0,10 | 0,9857 | `route-d-failover.json` → 1 de 70 perdidas |
| `estabilidad_de_la_politica` | 0,05 | 0,904 | `stability-v41.json` → sigma 0,0277 |
| `interfaces_de_primera` | 0,15 | 0,400 | Ethernet y loopback si; WiFi, BT y movil no |
| `nodos_fisicos` | 0,10 | 0,333 | 1 de 3 placas con `uname -a` real |
| `tokens_por_tarea` | 0,05 | 0,743 | `policies-ab-v39.json` → 20,2 tokens frente a meta 15 |
| `latencia_p50` | 0,05 | 0,500 | `policies-ab-v39.json` → 2 859 ms frente a meta 1 430 |
| `falsaciones_con_artefacto` | 0,05 | 1,000 | `audit-tickets.py` → 10 falsados, 10 con artefacto |
| `cero_huerfanos` | 0,05 | 1,000 | `audit-tickets.py` → 0 de 151 |

### Lo que esta tabla dice y la anterior no

- **Investigar no resta.** Las diez falsaciones valen 0,05 **a favor**. En la metrica vieja, descubrir
  que una via no funcionaba bajaba la nota.
- **Lo que falta esta a la vista.** Las dos filas mas bajas son `tareas_resueltas` (0,279) y
  `nodos_fisicos` (0,333): calidad y segunda placa. No hay una fase entera a cero.
- **Nada es `juicio`.** La metrica vieja tenia 4,42 puntos de opinion en el titular; esta no tiene
  ninguno, porque R2 exige un comando detras de cada estado.

## Cómo se mantiene esto honesto

1. Cada cifra de `examples/progress-inputs.json` declara `fuente` y `tipo`. El script **sale con
   código 1** si falta alguna: una cifra sin el comando que la produce no entra.
2. Los pesos de fase suman 1 o el script se niega a calcular.
3. `verify.sh` compara este documento con lo que da el script, con tolerancia de ±2 puntos.
4. El histórico está en `git log -- docs/operations/real-progress.md`: cada release añade una fila, no
   reescribe la anterior.

## La tesis, medida: 0,5645 contra 0,5645

El prompt 66 pidió un solo número, y existe: `metrica_27_tesis`. Compara el organismo con la
constante **al mismo coste**, y el resultado es que ninguna política que exista hoy gana.

| política | score | tokens | p50 (ms) | desvíos de la constante |
| --- | ---: | ---: | ---: | ---: |
| constante (`qwen2.5-3b`) | 0,5645 | 11,8 | 2859 | 0 |
| `ODAR` (`mu - sigma`, ciego a la tarea) | 0,5645 | 11,8 | 2859 | **0** |
| organismo (`utility_matching`) | 0,5282 | 15,5 | 2603 | 60 |
| oráculo (mejor célula por tarea) | 0,6154 | 16,5 | 2141 | 75 |

**Veredicto: la tesis se falsa.** El margen disponible es **+0,0509** y está fuera del alcance del
enrutado actual, porque la única señal que la política mira —el perfil de la tarea— mide *parecido*
y no *acierto*. El análisis completo, con lo que se falsó y lo que no, está en
[`docs/benchmarks/thesis-v39.md`](../benchmarks/thesis-v39.md).

## La vía A, medida: la cascada no se puede abaratar bajando la fracción

El prompt 67 pidió cerrar el coste de la cascada. `metrica_29_frontera_de_la_cascada` barre 50 puntos
de la fracción verificada y el resultado cierra la vía con una cifra:

| configuración | score | tokens | p50 (ms) |
| --- | ---: | ---: | ---: |
| constante | 0,5645 | **11,757** | **2859,1** |
| cascada, fracción 0,12 | 0,5711 | **14,779** | 2877,3 |
| cascada, fracción 0,52 | **0,6012** | **21,500** | 3129,5 |
| oráculo (fracción 0,92) | 0,6154 | 25,100 | 4498,9 |

**Ninguna fila da `0,6009` con `≤ 14,8` tokens.** El mínimo de tokens para ese score es **21,5**, y la
fila que llega al objetivo de coste se queda en 0,5711. La tabla es monótona: no hay punto escondido.

Y la tesis por la puerta de atrás (Regla 17 b) falla por **0,0143 tokens**: escalar 2 de 140 tareas da
0,5652 de score con 11,7714 tokens frente a 11,7571. No es mala suerte — `coste_de_la_cascada` suma
todos los intentos, así que verificar aunque sea una tarea pone el coste por encima.

## Lo que este documento NO dice

No dice que el organismo supere a la mejor célula. **La tesis está falsada** (0,5645 con el juez
activo; `ODAR` elige la misma célula en las 140 tareas) y la línea de enrutado está **cerrada** por el
[ADR 0043](../adr/0043-routing-line-closed.md). La cascada captura el 71 % del margen del oráculo
pero **no puede bajar de 21,5 tokens** con ese score. Esta tabla no maquilla nada de eso: la fase 1
está al 54 % precisamente porque las dos vías que dependen de software han dicho que no, y la tercera
—hardware— sigue al 0 %.
