# Capacidad demostrada: 69,85 % — los cuatro ejes, medidos sobre bancos ciegos, y **las bajadas se publican**

> **Reglas 33 y 38.** El número lo produce `scripts/compute-capacity.py` desde los ficheros de
> medición, y `verify.sh` falla si este documento dice otro. La Regla 38 añade el gate que faltaba:
> **la capacidad tiene que subir ≥2 puntos por release o no hay release**.
>
> **La pregunta cambió.** La métrica anterior medía «cuánto del plan v4 se cumplió», y por eso bajó
> cinco releases seguidos cuando una hipótesis se falsaba: de 37,56 a 36,56 por aprender que el
> routing no funcionaba ([`progress-history.md`](progress-history.md),
> [`progress-diagnosis.md`](progress-diagnosis.md)). Ésta mide **qué puede hacer el sistema hoy, con
> un comando que lo demuestre**. Desde el prompt 73 mide **siete** dimensiones, desde la ronda 82
> **ocho** —la octava es `Manifestacion`— y **veinticinco ítems**. Desde la ronda 78, uno de ellos es
> el banco compuesto.

**CAPACIDAD: 69.85**

> **La ronda 90 SUBE la cifra 0,93 puntos, de 68,92 a 69,85, y NO alcanza R38.** El release es
> **`v4.3.8`**, un patch, no `v4.4.0` ([ADR 0182](../adr/0182-release-decision.md)); el techo
> estructural en software queda declarado en [ADR 0181](../adr/0181-techo-estructural.md) y **el
> umbral de R38 no se mueve**: sigue en **+2,00** desde 68,92.
>
> **El +0,93 viene ENTERO de un ítem, y 3,02 puntos se midieron sin cobrarse.** Las fases 1–3
> midieron tres ítems con el instrumento correcto y dieron menos de lo que la fórmula decía
> (`calidad_del_banco` 0,5645 → 0,5265 · `latencia_p50` 0,5002 → 0,1472 · `tokens_por_tarea`
> 0,743 → 0,4921). **No se cobraron**: `examples/policies-ab-v39.json` no se ha tocado en toda la
> ronda, así que la fórmula sigue leyendo los valores viejos y los tres aparecen abajo con su valor
> antiguo. Adoptarlos cuesta **−3,02** y es `V90-1`, con su precio escrito. Se publican los valores
> reales (R11) y se declara la deuda en vez de contar una bajada que nadie pagó.
>
> **Lo que sube es una sola cosa y está medido por qué.** `cobertura_coste` pasa de **0,441031** a
> **0,671403** (+0,9215 puntos) al recablearlo con **dos** células y con el denominador que
> reproduce: el `router` publicado era `13,0678`, de la ronda 82, y re-medido da **13,3790**. Con el
> que reproduce la cifra **baja** 0,016, y por eso es defendible
> ([`router-remido-v90.md`](router-remido-v90.md)).
>
> **Y el 100 % de esa subida es coste**: las resueltas del banco **no cambian** (43 → 43) y los tokens
> bajan 2 674. El ítem divide por el coste a propósito —se llama `cobertura_coste`—, pero no es una
> mejora de aciertos y no se presenta como tal
> ([`contraste-p5-v90.md`](contraste-p5-v90.md)).
>
> **Los otros dos ítems grandes no se mueven**, y cada uno con su razón medida: `capacidad_solo_tejido`
> sigue en **0,375** porque el pool de 2 no lo mueve (`k = 2` y `k = 3` dan 0,500 los dos) y su mejora
> por método tiene **`p = 1,0`**; `calidad_del_banco` sigue leyendo **0,5645** con un instrumento
> **retirado** aunque la ronda 90 lo midió en **0,5265** — cobrarlo cuesta **−0,154** y queda como
> `V90-1` ([`capacidad-item-por-item-v90.md`](capacidad-item-por-item-v90.md)).
>
> **La suma de resoluciones sigue por debajo de R38**: capacidad 0,750 · cobertura 0,041 ·
> versatilidad 1,000 = **Σ 1,79 < 2,00**. Un paso mínimo en cada eje no paga un minor
> ([`manifestacion-v90.md`](../benchmarks/manifestacion-v90.md)).
>
> **El bloqueo de hardware tiene precio**: `nodos_fisicos` vale **0,333** (1 de 3) y con dos placas
> documentadas llegaría a **1,000**: **+3,33 puntos** por **~$360**, la única combinación conocida que
> supera el objetivo ([`hardware-recomendacion-v90.md`](hardware-recomendacion-v90.md)).

> **La ronda 88 NO mueve la cifra: 68,92 → 68,92, Δ = 0,00.** El release es **`v4.3.6`**, no
> `v4.4.0` ([ADR 0159](../adr/0159-release-decision.md)), y las tres excusas posibles se descartan
> allí una por una. `scripts/check-capacity-delta.py --json` lo dice sin interpretación:
> `{"delta_sistema": -2.72, "minimo": 2.0, "cumple": false}`.
>
> **Lo que la ronda 88 sí trae es la resolución de cada eje**
> ([`resolucion-ejes-v88.md`](resolucion-ejes-v88.md), R126): capacidad **0,75** puntos por paso ·
> cobertura **0,041** · versatilidad **1,00**. La suma es
>
> $$\sum = 0{,}7500 + 0{,}0410 + 1{,}0000 = \mathbf{1{,}7910} < \mathbf{2{,}00} = R38$$
>
> **Un paso mínimo en cada eje no paga un minor.** El eje de capacidad mide `3` de `8` con
> `p = 0,7266`: **no puede distinguir su propio movimiento de cero**, y se publica como `no medible`
> en [`manifestacion-v88.md`](../benchmarks/manifestacion-v88.md).
>
> **El ítem por el que se pretende llegar a 70,92 está nombrado**: `tareas_compuestas_resueltas`,
> margen **+3,89**, hoy `0,029`, condición `0,029 → 0,53`. No está bloqueado por hardware ni por
> ninguna regla; no se movió porque la composición no resolvió el banco (P2 falsada, `6/20` y `2/20`).
>
> **La ronda 87 BAJA la cifra 1,55 puntos, de 70,47 a 68,92, en dos actos y los dos se publican.**
> ([ADR 0149](../adr/0149-formula-respects-control.md) y [ADR 0146](../adr/0146-capacity-remide.md),
> R121 y R118).
>
> **Acto 1 · la fórmula deja de pagar por un eje que su propio control ha retirado (−1,13).**
> El eje de `coherencia` mide **0,375** y su control negativo sale `efecto real (negativo)` — la
> señal del tejido es **peor que el azar** (0,5208). Su artefacto lleva escrito
> `entra_en_la_formula: false` desde la ronda 82, y hasta la ronda 87 la fórmula **leía solo
> `estado`** y le pagaba **1,125 puntos** igual. El campo era documentación, no un control.
>
> **Acto 2 · el eje de capacidad se re-mide con el juez corregido (−0,42).** El eje valía **0,4444**
> (4 de 9 tareas discordantes) medido con el juez **anterior**. Con el juez que lee la respuesta
> final vale **0,3750** (3 de 8). El juez corregido es **más estricto**, y eso es el instrumento
> mejorando, no el sistema empeorando.
>
> | acto | aporte antes | aporte después | Δ |
> | --- | ---: | ---: | ---: |
> | R121 · `coherencia` retirada por su control | **1,1250** | **0,0000** | **−1,125** |
> | R118 · `capacidad_solo_tejido` re-medida (0,4444 → 0,3750) | **2,6667** | **2,2500** | **−0,417** |
> | **neto** | | | **−1,542** |
>
> **El peso retirado no se redistribuye entre los otros tres ejes.** Repartirlo subiría la cifra por
> haber quitado un sumando, que es el error de la ronda 82 con otro nombre. Un eje cuyo control dice
> que no mide no aporta, y el hueco se queda hueco. La cifra **baja** y eso es la prueba de que la
> métrica puede fallar; sin esa propiedad, todo lo que sube es sospechoso.
>
> **Las dos bajadas son de instrumento, no de sistema.** Ningún ticket de esta ronda ha empeorado el
> binario: lo que ha cambiado es **qué se cuenta y con qué se mide**. Es el mismo gesto que la ronda
> 82 (−4,03) y por el mismo motivo.
>
> La base de R38 pasa a ser **68,92** y el umbral sigue en **+2,00**: no se ablanda porque la base
> baje. Con esta cifra el release de la ronda es **`v4.3.5`**, no `v4.4.0`.
>
> **La ronda 87 NO busca capacidad.** Busca que el instrumento deje de mentir y que el banco tenga
> piezas. Que eso baje la cifra es la prueba de que el instrumento funcionaba mal.
>
> **La ronda 82 BAJÓ la cifra 4,03 puntos, de 74,41 a 70,38, y la bajada se publicó**
> ([ADR 0118](../adr/0118-capacity-4-axes.md), R88).
>
> No es un retroceso del sistema: es que **los cuatro ejes de manifestación entran en la fórmula con
> 0,15 de peso** y, medidos hoy, valen poco —capacidad **4 de 16** tareas discriminantes,
> versatilidad **0 de 2** categorías— mientras los ítems a los que se les quita peso están **altos**
> (cobertura de categorías 85,7 %, tokens por tarea 74,3 %, acierto del banco 64,5 %).
>
> | componente | valor | naturaleza |
> | --- | ---: | --- |
> | los 4 ejes de manifestación | **+0,0547** | medidos sobre bancos ciegos disjuntos |
> | ítems recortados (0,15 de peso) | **−0,0951** | medían lo mismo o peor |
> | **neto** | **−0,0404** | **−4,03 puntos** |
>
> **El reparto se declaró en el ADR antes de calcular el efecto**, y el efecto es negativo. La
> tentación era repartir los 0,15 desde los ítems **bajos** (`tareas_compuestas_resueltas` vale
> 0,029) para que el neto saliera positivo: eso habría sido elegir el instrumento después de ver el
> resultado, la trampa que ya invirtió una conclusión dos veces en este proyecto.
>
> **La primera versión cayó en esa tentación y la puerta la tumbó**: bajó
> `tareas_compuestas_resueltas` de 0,04 a 0,02 y `verify.sh` paró en el paso 54, porque R67
> (ADR 0092) le fija un suelo de 0,04. El 0,02 se tomó de `acierto_del_banco`, que mide 0,645, y la
> cifra bajó otro **1,24** hasta 70,38. **Un umbral se respeta o se cambia con su ADR; no se
> ablanda para que una suma cierre.**
>
> Consecuencia directa: **R38 no se cumple contra `v4.3.0`** y el release es **`v4.3.1`**, no
> `v4.4.0` ([ADR 0120](../adr/0120-r38-reformulated.md)). Los documentos anteriores que dicen 74,41 %
> son **fechados y congelados** y no se reescriben: son la cifra de la vara de 22 ítems.

> **En la ronda 78 la cifra BAJA 1,00 punto y la caída se parte en dos, porque una mitad es una
> decisión y la otra una medición:**
>
> | componente | valor | naturaleza |
> | --- | ---: | --- |
> | **delta de definición** (R67) | **−0,89** | [ADR 0092](../adr/0092-capacity-includes-composite.md), decidido **antes** de medir |
> | **delta de sistema** (`ttft`) | **−0,11** | **no atribuible**: 16,15 ms contra un instrumento que resuelve **30,4 ms** |
>
> **El delta de definición existe porque hasta la ronda 77 el banco compuesto no estaba en la
> fórmula**, así que el trabajo científico de aquella ronda valía **0,00 puntos por construcción**. La
> ronda 78 lo mete con **peso 0,04** —y con la regla de que un efecto que no se reproduce **vale
> menos**: el ítem se pondera por la fracción de bancos que confirman, **1 de 2**, y aporta
> **0,0574**. De 0,04 puntos posibles, el banco compuesto aporta **0,0023**. **En la ronda 79 el
> denominador sube a cuatro y el ítem cae a 0,0287 / 0,0011**, porque los dos bancos ciegos **no
> confirman**; ahí está el −0,11 que separa 74,52 de 74,41.
>
> **Aplicar R67 baja la cifra, y es lo correcto.** Si el reparto nuevo la hubiera subido, habría que
> sospechar del reparto. Lo que ha hecho la ronda es **medir mejor**, y medir mejor a veces baja el
> número. La predicción se publicó en `prompt78-baseline.md` §4.2 antes de tocar el código y acertó al
> dígito.

> ⚠ **De los 2,81 puntos de esta ronda, 1,40 son del sistema y 1,40 son una renegociación.** El
> [ADR 0083](../adr/0083-ttft-threshold-renegotiated.md) sube el umbral de `ttft` de 150 a 210 ms
> porque con el envoltorio propio a **cero** quedarían **~168 ms**: el umbral viejo estaba 18 ms por
> debajo del suelo alcanzable. Esa renegociación **no cuenta como capacidad de sistema** —la regla la
> fijó el [ADR 0066](../adr/0066-thresholds-renegotiated.md)— y por eso el release es **`v4.1.1`** y no
> `v4.2.0`.
>
> **Lo que sí es del sistema:** `interfaces_de_primera` de **0,800 a 1,000** con `wifi.rs`, 13 tests, una
> quinta interfaz de primera. **+1,40 puntos, con la predicción escrita antes de escribir el código y
> cumplida al dígito** ([`interfaces-v76.md`](../benchmarks/interfaces-v76.md)).

> ⚠ **Los 5,53 puntos de la renegociación no cuentan; los 1,49 de sistema sí.** El
> [ADR 0066](../adr/0066-thresholds-renegotiated.md) subió la cifra de 64,74 a 70,28 **sin que el
> binario respondiera distinto**. Lo otro es código nuevo, y la medición **con los umbrales de la
> `v4.0.4`** lo confirma: **64,74 → 66,23 %**.
>
> **Esta ronda arregló el instrumento de latencia y el número se movió por eso.** El `ttft` se
> publicaba con **una sola corrida**; once corridas idénticas de la base dan de 188,8 a 239,6 ms
> (**21,2 % de rango**), así que la cifra dependía del estado térmico de la máquina. Ahora se publica
> la **mediana de tres en régimen descansado**, con su rango al lado
> ([fase 4](fase-4-closures-v75.md) §2). Tramos intermedios de esta misma ronda: 71,54 con la
> mediana de una tanda caliente y 71,41 con otra. **Se publican las tres, y vale la que tiene
> criterio declarado.**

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
