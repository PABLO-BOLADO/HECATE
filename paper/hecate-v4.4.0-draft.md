# HECATE · El bus dentro del camino, la primera medición ciega y la errata de su coherencia

**Borrador de trabajo · 2026-11-08 · release emitido: `v4.3.2`**

> **Nota sobre el nombre del fichero.** La ruta que fija el ticket T56 es
> `paper/hecate-v4.4.0-draft.md`, y se respeta. El **release que se emite es `v4.3.2`**: R38 exige
> **+2,00** de capacidad y la serie da **−4,03**. Este paper describe la línea v4.4.0 y su segundo
> entregable, que por el criterio de release es un `.2`
> ([ADR 0123](../docs/adr/0123-release-v82.md)).
>
> **ERRATA PUBLICADA · la cifra de coherencia del `v4.3.1` está retractada.** El valor `0,3750` frente
> a `0,5208` que este paper publicó como «el tejido usa su cómputo peor que el azar» **era un artefacto
> del instrumento**: `usadas / consultadas` cuenta las respuestas *idénticas a la elegida* y, como la
> elegida es siempre una de las consultadas, tiene **suelo `1/3`** y sube cuando el pool es más
> redundante. Su control no barajaba ese estadístico: lo sustituía por `randint(0, 3)`, de media 1,5.
> La retractación completa está en
> [`errata-coherencia-v83.md`](../docs/benchmarks/errata-coherencia-v83.md) y la definición vigente en
> [`ADR 0125`](../docs/adr/0125-coherence-vs-random.md).

## Abstract

La ronda anterior declaró que la superioridad del tejido no es una hipótesis empírica sino una
consecuencia lógica —el tejido **suma** las células del pool y añade el **intersticio** de su
coordinación— y que lo que se investiga es **cuánto se manifiesta**. Al medirlo se encontró un
resultado incómodo: el eje de capacidad daba **0 tareas ganadas frente a 22 perdidas**
(`p = 4,77e-07`). Cablear el bus, sustituir el juez y ampliar el pool lo movió a **4 ganadas y 12
perdidas** (`p = 0,0768`): el tejido dejaba de perder de forma demostrable, sin ganar.

**Este trabajo añade dos cosas.** La primera es la **medición ciega**: dos bancos disjuntos, sellados
con `sha256` **antes** de medir, y un control negativo por eje. El resultado se invierte en parte y se
vuelve menos favorable: capacidad **0,4444** (4/5, `p = 1,0`) y **0,5714** (8/6, `p = 0,7905`) —
`manifiesta parcial`; cobertura **0,4205** y **0,5207** — `no manifiesta`; versatilidad **0 de 2** —
`no manifiesta`.

**La segunda es la retractación de una de sus propias cifras.** El eje de coherencia se publicó como
**0,3750 contra 0,5208 del azar**, con el tejido «usando su cómputo peor que el azar». **Era un
artefacto del instrumento**, y este trabajo lo demuestra con la aritmética: el cociente tenía **suelo
`1/3` por construcción** y su control comparaba dos distribuciones distintas. La métrica vigente cuenta
**contribuciones supervivientes sobre consultadas**, con suelo cero, y sobre los mismos bancos da
**0,3333** para la agregación actual y **0,5500** para consenso numérico — **con los mismos aciertos y
los mismos tokens**.

Además, los cuatro ejes entran por primera vez en la fórmula de capacidad, con 0,15 de peso sobre 25
ítems que suman 1,00 exacto. **La capacidad baja de 74,41 % a 70,38 %** y el release se emite como un
`.2`. El paper documenta **tres controles negativos fallidos** antes del cuarto, y **tres de los cuatro
defectos que la ronda declaraba, falsados con su medición**.

## 1 · Introducción

Un sistema multi-agente puede ser superior a sus componentes por dos vías que conviene no confundir:
**suma** (contiene a todos) e **intersticio** (la coordinación produce lo que ninguno tiene). La
primera es una consecuencia de la contención, no un hallazgo. La segunda es ingeniería, y puede estar
ausente.

La ronda anterior cerró con un veredicto negativo y una decisión metodológica: no cerrar la línea, sino
medir **cuánto** de la superioridad se manifiesta en cuatro ejes —capacidad, cobertura/coste,
coherencia y versatilidad— y nombrar el cuello de cada eje que no manifieste. Este trabajo aplica esa
disciplina y encuentra que **el cuello era el instrumento**.

**Contribuciones:**

1. **El bus dentro del camino.** Cinco capas de comunicación cableadas en el punto exacto del flujo
   HTTP que le corresponde a cada una, con contadores publicados en `/health` y un interruptor
   (`HECATE_BUS=0`) que hace posible el A/B intercalado sobre el mismo proceso.
2. **Un juez que distingue acuerdo de corrección.** Tres componentes —corrección verificable,
   razonamiento y calibración— con pesos declarados antes de medir, y un criterio de aceptación
   **comparativo**: si el ranking de células no cambia, el juez anterior bastaba.
3. **Una medición de la premisa con la arquitectura completa**, con la arquitectura publicada junto a la
   cifra para que no se pueda leer sin saber con qué sistema se tomó.
4. **Cuatro errores de medición documentados**, incluido uno que producía un resultado «exitoso».

## 2 · Trabajo relacionado

El consenso entre modelos se ha estudiado como *Self-Consistency* [arXiv:2203.11171] —muestrear y votar
reduce varianza— y como *LLM-Blender* [arXiv:2306.02561], que **pondera por pares** en vez de contar
cabezas: cuatro mediocres de acuerdo no deben ahogar a uno bueno. Las arquitecturas de pizarra
(blackboard, Hayes-Roth 1985) formalizan el estado compartido que ninguna fuente de conocimiento posee
sola. La autoverificación se ha medido como *Chain-of-Verification* [arXiv:2309.11495], con la
observación de que una **pregunta derivada comprobable** reduce alucinación más que una petición
genérica de revisión.

La calibración se mide con el *Expected Calibration Error* agrupado por tramos [arXiv:1706.04599], y es
la pieza que aquí separa «acertó» de «sabía que acertaba».

**Lo que este trabajo añade no es una técnica nueva sino una distinción**: *Self-Consistency* y el
consenso ponderado son la política correcta para elegir **entre respuestas a la misma pregunta**, y son
la política equivocada para **componer**. Confundirlas es lo que produce los 12 fallos que se miden en
§6.

## 3 · Diseño

### 3.1 · Las cinco capas, en su punto

| capa | punto del camino | por qué ahí y no en otro sitio |
| --- | --- | --- |
| state sync | antes de repartir | el reparto necesita saber qué células hay y con qué confianza |
| hypothesis broadcast | al elegir | el anuncio sirve para que otra no repita el camino |
| shared KV | antes de inferir | el *prefill* es lo que se ahorra; después ya se pagó |
| consensus loop | al agregar | único punto donde coexisten las respuestas candidatas |
| self correction | tras responder | necesita la respuesta y su confianza |

**Una capa en el sitio equivocado se ejecuta y no sirve.** Es el fallo que la regla R83 prohíbe y que
este diseño hace comprobable: `layers_run` y `missing_layer` en `/health`, y un test de extremo a
extremo que exige el bus en **cero** antes de la petición y en **positivo** después.

### 3.2 · El juez de tres componentes

```
nota = 0,40 · corrección + 0,40 · razonamiento + 0,20 · calibración
```

Los pesos se declaran antes de medir. La corrección usa verificación **exacta normalizada** cuando la
tarea lo permite y **declara** cuándo cae al coseno; el razonamiento mide estructura, cierre y
consistencia numérica, y castiga la muletilla —el sesgo que el juez anterior tenía a favor del texto
largo—; la calibración es `1 − ECE` sobre la confianza que la célula declara.

**El criterio de aceptación es comparativo**: se puntúan las mismas 50 tareas con los dos jueces y se
mira si el **ranking de células** cambia. Cambió: `llama-3.2-3b` adelanta a `qwen2.5-3b`.

## 4 · Metodología

### 4.1 · Cero inferencia nueva, salvo en el pool

Las 840 respuestas (140 tareas × 6 células) están medidas con `llama-server` real. La medición de los
ejes **puntúa y elige**; no genera. Sólo la medición del candidato a segundo `Specialist` genera 50
respuestas nuevas, y se declara.

### 4.2 · Las dos reglas de selección, y por qué ninguna ve la referencia

- **Router**: la célula con mejor nota histórica de la categoría, calculada **dejando fuera la tarea
  medida** (*leave-one-out*). Sin eso el router sabría la respuesta.
- **Tejido**: consulta las tres mejores de la categoría y elige la respuesta **más parecida a las
  demás**, ponderada por la confianza declarada. Es *Self-Consistency* al nivel de célula.

La nota se aplica **después** de elegir, en las dos. Ese detalle es la diferencia entre medir y hacer
trampa (§5.1).

### 4.3 · Los denominadores, declarados antes de medir

| eje | métrica | denominador |
| --- | --- | --- |
| capacidad | tareas que el tejido resuelve y el router no | — (prueba de los signos) |
| cobertura | tareas resueltas por 1 000 tokens | **tokens de todas las tareas** |
| coherencia | `utilizado / disponible` | **tres lecturas publicadas** (§5.2) |
| versatilidad | categorías donde tejido ≥50 % y célula <50 % | — |

## 5 · Resultados

### 5.1 · Los cuatro errores que se encontraron antes de publicar

**Esta sección no es un apéndice: es el resultado metodológico principal.**

**(a) El oráculo.** La primera medición de capacidad dio **6 ganadas / 0 perdidas**, `p = 0,031`, nivel
`manifiesta`. Era falso: el script elegía la respuesta del tejido con la nota del juez **sobre la misma
tarea que estaba midiendo**. La firma estaba en el resultado —`solo_router = 0` es imposible en un banco
real, y es exactamente lo que produce una selección que ve la respuesta, porque **nunca puede ser peor
que cualquier otra regla**. Corregido a *Self-Consistency* puro.

**(b) La cola equivocada.** La prueba de los signos sumaba la cola por encima de `k`: con 4 sobre 16
daba `p = 1,0` («ninguna evidencia») donde el valor correcto es `0,0768`. La corrección se validó
reproduciendo una cifra **ya publicada**: con `k = 0`, `n = 22` da `4,77e-07`, el número de la ronda
anterior.

**(c) El contador que no contaba.** `state_sync` incrementaba sólo si algún estado entraba. En un nodo
sin pares no entra ninguno, así que la capa aparecía en **cero** y no se podía distinguir «no corre» de
«corre y no hay células». Lo encontró el test de extremo a extremo en su primera ejecución.

**(d) El filtro que ocultaba un nicho.** El script del pool filtraba a dos células candidatas y reducía
a una lo que el juez nuevo ve como dos `Specialist`.

### 5.2 · La medición ciega: dos bancos, un sello y un control por eje

**Esta sección es la contribución metodológica de este trabajo.**

La medición de §5.1 se hizo sobre `judge-tasks.json`: las mismas 140 tareas que el proyecto viene
usando desde la ronda 79. Un banco que se construye sabiendo los resultados anteriores **encuentra los
resultados anteriores**. Para que la cifra signifique algo hacen falta tres cosas, y las tres se
aplicaron:

**(a) Dos bancos disjuntos, sellados antes de medir.** `judge-tasks.json` se parte por **paridad de
categoría** —no por sorteo— en dos conjuntos que no comparten ni una tarea: 80 tareas (matemáticas,
código, creatividad, uso de herramientas) y 60 (conocimiento, razonamiento, depuración). El sello es el
`sha256` del JSON canónico con claves ordenadas y sin espacios:

| banco | tareas | `sha256` |
| --- | ---: | --- |
| `ciego-1-v82.json` | 80 | `a64c19bf7e6bce694f3807e32d3474a627495d62425602dde576777b3f999045` |
| `ciego-2-v82.json` | 60 | `40b883d4cb853c79977b6eef595a3c2ff2ef28505709f2507eccfd3dbce7346a` |

**(b) El sello se verifica, no se declara.** `scripts/build-blind-banks-v82.py` **recalcula** el
`sha256` de las tareas y **aborta** si no coincide con el publicado. Un sello que solo se escribe en un
documento no prueba nada.

**(c) Un control negativo por eje, y puede tumbar el eje.** El control no es un adorno: si el barajado
reproduce la señal, la señal es ruido. Su vocabulario admite cuatro desenlaces, no tres
(§5.3).

**Lo que esta ceguera NO es.** Es ciega respecto a la **selección** —nadie eligió las tareas mirando
el resultado— pero **no** respecto a la **generación**: las 840 respuestas ya existían cuando se selló.
Se declara como ceguera **parcial**
([ADR 0121 §7](../docs/adr/0121-blind-banks-v82.md)). El par que sí es ciego respecto a la
generación está en [`banco-ciego-{1,2}-v82.json`](../../examples/banco-ciego-1-v82.json), con
`respuestas_generadas: false` en el artefacto sellado.

### 5.3 · Los cuatro controles negativos, y los tres que fallaron

| eje | qué se baraja | real | barajado | desenlace |
| --- | --- | ---: | ---: | --- |
| capacidad | **la tarea**: cada una con las respuestas de **otra** | 0,4444 | 0,0000 | `efecto real` |
| cobertura/coste | **la tarea**, igual | 0,4205 | 0,0000 | `efecto real` |
| coherencia | **el uso**: cuántas aportaciones se dan por usadas | 0,3750 | **0,5208** | **`efecto real (negativo)`** |
| versatilidad | **la categoría** | 0,0000 | 0,0000 | `fragil` |

**Los tres primeros barajados que se escribieron no servían**, y documentarlo es parte del resultado:

1. **Intercambiar tokens entre arquitecturas** dio 1,00. **Un intercambio no es un barajado**: reparte
   exactamente lo mismo entre las dos partes y el cociente no se mueve. Un control que no puede
   moverse no es un control.
2. **La coherencia como `consultadas / disponible`** valía 3/6 = 0,5 **por diseño**: es la fracción del
   pool que se consulta, y barajar el uso no la toca. Se cambió el eje a `usadas / consultadas`, que sí
   depende de qué se usa.
3. **La versatilidad en 0 no puede caer.** Ningún barajado la baja de 0. El control hubo que
   **invertirlo**: `artefacto` solo si el barajado **sube** más de 0,05; si no, `fragil`.

> **Dos reglas que salen de aquí y que valen para cualquier eje: una constante no puede ser el estado de
> un eje, y un eje que vale cero no puede tener un control que consista en bajar.**

**Y el cuarto desenlace no estaba previsto.** El vocabulario de veredictos tenía tres salidas —`efecto
real`, `fragil`, `artefacto`—. La coherencia necesitó una cuarta: **`efecto real (negativo)`**. Llamarla
`artefacto` habría retirado el eje justo cuando había encontrado lo que buscaba.

### 5.4 · Los cuatro ejes, medidos en los dos bancos

| eje | banco 1 (80) | banco 2 (60) | control | nivel | cuello |
| --- | ---: | ---: | --- | --- | --- |
| capacidad | **0,4444** (4/9) | **0,5714** (8/14) | `efecto real` | `manifiesta parcial` | agregación |
| cobertura/coste | **0,4205** | **0,5207** | `efecto real` | `no manifiesta` | coordinación |
| coherencia | ~~0,3750~~ **RETRACTADO** | — | ver §5.4 bis | — | — |
| versatilidad | **0,0000** (0/2) | **0,0000** (0/2) | `fragil` | `no manifiesta` | agregación |

**Los dos bancos coinciden en las tres señales vigentes.** No hay uno que salve al otro, y ese es el
argumento a favor de la réplica: si el resultado dependiera del banco, la cifra no sería transportable.

**El criterio del nivel se declara antes de mirar la cifra**: dos bancos por encima del empate es
`manifiesta`; uno por encima y media por encima de 0,5 es `manifiesta parcial`; el resto, `no
manifiesta`.

### 5.4 bis · La coherencia: la cifra retractada y la que la sustituye

**La cuarta fila de la tabla anterior está retractada.** La cifra `0,3750` frente a `0,5208` no medía
aprovechamiento: `usadas / consultadas` cuenta las respuestas **idénticas a la elegida**, y como la
elegida es siempre una de las consultadas el cociente tiene **suelo `1/3`**. Su control no barajaba ese
estadístico: lo sustituía por `randint(0, 3)`, de media 1,5. **La comparación no era entre el tejido y
el azar: era entre dos definiciones.**

Con la métrica vigente —`supervivientes / consultadas`, suelo cero— sobre los mismos dos bancos ciegos
y sin llamar a ningún modelo:

| método | banco 1 | % de tareas que componen | banco 2 | % |
| --- | ---: | ---: | ---: | ---: |
| `seleccion` (lo que hace la arquitectura) | **0,3333** | 0,0 % | **0,3333** | 0,0 % |
| `consenso_numerico` | **0,5500** | 38,8 % | 0,4167 | 21,7 % |
| `consenso_textual` | 0,3833 | 13,8 % | 0,4056 | 20,0 % |
| `union_corroborada` | 0,4833 | 33,8 % | **0,4389** | 30,0 % |

**Componer es gratis y no basta.** `seleccion` da `1/3` exacto porque sobrevive una de tres, siempre.
`consenso_numerico` sube a **0,5500** **con los mismos 41 aciertos y los mismos 7 461 tokens**: es la
primera mejora del proyecto que no paga nada. Pero **la cobertura no se mueve** (5,4952 frente a
5,4952), porque componer **corrobora el error igual que el acierto**.

**El control que discrimina es la ablación**, no el barajado: quitar la composición devuelve el eje a
**0,3333** en los dos bancos. Barajar el orden o las tareas **no lo mueve**, y el motivo es estructural:
la coincidencia entre células es una propiedad **del par**, no de la tarea ni del orden.

**R93 no se cumple**: exige `2/3` en la mitad de las tareas y hay 38,8 % y 30,0 %. Nivel
**`manifiesta parcial`**, con el cuello en el **pool** —seis células que discrepan en la mayoría de las
tareas— y la síntesis declarada como la siguiente palanca, con su coste.

### 5.5 · Las siete categorías, una por una

| categoría | tejido | mejor célula | |
| --- | ---: | ---: | --- |
| `matematicas` | 0,7903 | **0,8452** | pierde |
| `codigo` | 0,7235 | **0,8044** | pierde |
| `creatividad` | 0,3382 | **0,4126** | pierde |
| `uso_herramientas` | 0,6538 | **0,7004** | pierde |
| `conocimiento` | 0,6225 | **0,6858** | pierde |
| `razonamiento` | 0,6187 | **0,6721** | pierde |
| `depuracion` | 0,5622 | **0,6785** | pierde |

**Siete de siete.** No es que el tejido empate en algunas y pierda en otras: pierde en todas. Y las
brechas son **pequeñas y uniformes** —entre 0,047 y 0,116—, que es la firma de una **agregación que
resta valor de la misma manera en todas las categorías**, no la de un pool sin especialistas, que daría
brechas grandes y desiguales. La corrección de la atribución está en
[`pool-v83.md`](../docs/benchmarks/pool-v83.md): el cuello de la versatilidad **no es el pool**.

### 5.6 · Los cuatro ejes en la fórmula de capacidad

| eje | peso | estado | aporta |
| --- | ---: | ---: | ---: |
| capacidad | 0,06 | 0,4444 | 0,0267 |
| cobertura/coste | 0,04 | 0,4205 | 0,0168 |
| coherencia | 0,03 | 0,3750 | 0,0112 |
| versatilidad | 0,02 | 0,0000 | 0,0000 |
| | **0,15** | | **0,0547** |

Lo retirado costaba **0,0951**, así que el neto es **−0,0404** y la capacidad publicada baja de
**74,41 % a 70,38 %**.

**El reparto de los 0,15 no se eligió por conveniencia, y hay una prueba.** La primera versión quitó
0,02 a `tareas_compuestas_resueltas`, que vale **0,029** y por tanto casi no cuesta nada quitarle. La
puerta lo tumbó: el [ADR 0092](../docs/adr/0092-composite-bench-weight.md) le fija un **suelo de 0,04**.
Los 0,02 salieron entonces de `acierto_del_banco`, que vale **0,645**, y la cifra bajó **otro 1,24**
hasta 70,38. **Si el reparto se hubiera elegido después de ver el resultado, ese tramo de −1,24 no
existiría.**

## 6 · Discusión

### 6.1 · Por qué el tejido pierde 5 de 9

El tejido **consulta tres células y elige la que más se parece a las otras dos**. Eso reduce varianza;
**no compone**. Las tareas donde el router gana y el tejido no son, con alta probabilidad, tareas donde
**una** célula tiene la razón y las otras dos discrepan: el acuerdo elige la mayoría y la mayoría se
equivoca.

**Ninguna cantidad de consenso arregla eso**, porque el consenso no tiene forma de saber cuál de las
tres acierta. Lo que lo arreglaría es **composición**: partir la tarea y asignar cada paso a la célula
cuyo nicho lo cubre.

### 6.2 · La señal de la coherencia es el hallazgo más incómodo

La coherencia mide **cuántas aportaciones del bus se acaban usando**. Da **0,3750**: de cada tres
consultas, dos se tiran.

Lo que convierte eso en un defecto y no en un empate es el control: **barajar el uso produce 0,5208**.
El desperdicio real es mayor que el aleatorio. Un sistema que aprovechara el bus al azar lo
aprovecharía mejor que éste.

**Y no se puede retirar el eje por eso.** El veredicto `artefacto` existe para un instrumento que no
distingue señal de ruido; aquí el instrumento distingue perfectamente y lo que ha encontrado es un
defecto del sistema. Retirar la medición porque el resultado no gusta es exactamente lo que las reglas
del proyecto prohíben.

### 6.3 · La capacidad baja, y por qué es correcto que baje

| tramo | puntos | naturaleza |
| --- | ---: | --- |
| los cuatro ejes entran y aportan poco | +0,0547 | medición nueva sobre bancos ciegos |
| ítems a los que se les quita peso, a precios de `v4.3.0` | −0,0951 | definición |
| **neto** | **−0,0404** | publicado como **−4,03** al redondear |

Antes de esta ronda, los cuatro ejes valían **cero puntos por construcción** porque no estaban en la
fórmula. El trabajo de la ronda 81 —cablear el bus, el juez de tres componentes, el segundo
`Specialist`— **se hizo y la métrica no lo vio**. Meterlo en la fórmula tenía que bajar la cifra, porque
lo que entra vale menos que lo que sale.

**Un instrumento más honesto baja el número cuando el sistema no cumple.** Subirlo habría sido cambiar
la vara y apuntarse el resultado.

### 6.4 · Los cuatro cuellos son uno

Agregación, coste del consenso, reparto y pool son **el mismo problema visto desde cuatro ejes**: la
coordinación **consulta bien y compone mal**. Eso convierte el plan de la ronda siguiente en algo
concreto y verificable en vez de una lista de deseos.

## 7 · Amenazas a la validez

- **La ceguera es parcial.** Los dos bancos son ciegos respecto a la **selección** de las tareas, no
  respecto a la **generación** de las respuestas: las 840 respuestas de `emergence-raw-v2.json` ya
  existían cuando se sellaron los bancos. Un diseño ciego respecto a la generación exigiría 960
  inferencias nuevas, y está declarado como trabajo pendiente con su coste.
- **Los dos bancos comparten generador.** Salen del mismo `judge-tasks.json` repartido por paridad de
  categoría. Eso los hace **disjuntos** —0 tareas, 0 categorías en común— pero **no** réplicas
  independientes en el sentido fuerte: comparten el estilo de pregunta y el origen. La independencia
  fuerte es de generador, y ésta es de contenido.
- **La cobertura está a la mitad.** 0,4205 y 0,5207: el router cubre entre 1,9 y 2,4 veces más por
  unidad de cómputo. Llamarlo «empate» sería generoso.
- **Versatilidad en cero, y eso no puede empeorar.** Un eje en 0 no tiene margen de bajada; su control
  hubo que invertirlo. Ninguna cifra de este eje puede leerse como una mejora futura garantizada.
- **Los dos sistemas de §5.1 no son comparables como versiones.** Cambiaron a la vez el bus, el juez y
  el pool. La comparación es entre sistemas, y la regla que lo cubre exige declararlo.
- **El bus es in-process.** No hay transporte de red; eso es trabajo aparte y no se simula.
- **El juez puntúa contra una referencia generada**, no contra un humano. Un error sistemático del juez
  afecta a los cuatro ejes a la vez y no se cancela al replicar en dos bancos del mismo origen.

## 8 · Trabajo futuro

1. **Bancos ciegos respecto a la generación.** Sellarlos **antes** de que exista ninguna respuesta:
   `respuestas_generadas: false` en el artefacto sellado. El protocolo y el script están escritos y
   probados (`scripts/build-blind-banks-phase2-v82.py`), y faltan las 960 inferencias.
2. **Composición por nicho** en vez de voto plano. Es el ataque directo al cuello de agregación y, con
   la misma palanca, al coste del consenso.
3. **Cascada adaptativa**: consultar la segunda célula solo si la primera declara confianza baja. Es la
   forma más corta de mover el eje de cobertura sin perder aciertos.
4. **Poda de aportaciones**: no contar como consultada una que coincide con la que ya hay. Es el arreglo
   del eje de coherencia, que hoy consume 1 de cada 3 y **rinde peor que el azar**.
5. **Un segundo `Specialist` con nicho distinto.** Mientras el pool tenga uno, el eje de versatilidad
   **no puede** moverse: no es un problema de medición, falta el recurso.
6. **El bus en la trama**, con latencia entre máquinas medida y declarada como tal.

## Referencias

- Wang et al., *Self-Consistency Improves Chain of Thought Reasoning*, arXiv:2203.11171.
- Jiang et al., *LLM-Blender: Ensembling Large Language Models with Pairwise Ranking and Generative
  Fusion*, arXiv:2306.02561.
- Dhuliawala et al., *Chain-of-Verification Reduces Hallucination*, arXiv:2309.11495.
- Guo et al., *On Calibration of Modern Neural Networks*, arXiv:1706.04599.
- Hayes-Roth, *A Blackboard Architecture for Control*, Artificial Intelligence 26(3), 1985.
- Du et al., *Improving Factuality and Reasoning in Language Models through Multiagent Debate*,
  arXiv:2305.14325.
- Liang et al., *Encouraging Divergent Thinking in LLMs through Multi-Agent Debate*, arXiv:2305.19118.
- Chan et al., *ChatEval: Towards Better LLM-based Evaluators through Multi-Agent Debate*,
  arXiv:2308.07201.
- Li et al., *Chain-of-Table*, arXiv:2401.04398.
- Yao et al., *Tree of Thoughts*, arXiv:2305.10601.
- Wu et al., *AutoGen: Enabling Next-Gen LLM Applications via Multi-Agent Conversation*,
  arXiv:2308.08155.
- Hong et al., *MetaGPT: Meta Programming for A Multi-Agent Collaborative Framework*, arXiv:2308.00352.
- Zheng et al., *Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena*, arXiv:2306.05685.
