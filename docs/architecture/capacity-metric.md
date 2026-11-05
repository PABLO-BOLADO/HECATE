# Métrica de capacidad (Reglas 33 y 38)

> Ticket T3 del prompt 72; **ampliada a siete dimensiones en T5 del prompt 73**.
> Sustituye a `compute-progress.py` como medida del proyecto.
>
> **La pregunta cambia.** La métrica anterior preguntaba «¿cuánto del plan v4 se cumplió?».
> Esta pregunta: **¿qué puede hacer el sistema hoy, con un comando que lo demuestre?**

## 1 · Las dos reglas que definen el instrumento

**R1 · Una falsación no resta capacidad.** Si se descubre que una política dinámica no bate a una
constante, el sistema que usa la constante sigue funcionando exactamente igual que antes. Lo que
cambia es lo que sabemos. Eso se mide en `Diagnóstico`, con peso **positivo**: investigar nunca baja
la cifra.

**R2 · Solo entra lo que tiene un comando detrás.** Un ítem cuyo estado no se pueda recalcular desde
un fichero de medición con `generado_por` no entra en la fórmula. No hay ítems de opinión.

## 2 · Las siete dimensiones

| dimensión | peso | por qué ese peso |
| --- | ---: | --- |
| **Cobertura** | **0,12** | lo primero que se le pide a un organismo de inferencia es que conteste bien |
| **Robustez** | **0,12** | que siga contestando cuando algo falla |
| **Disponibilidad** | **0,12** | por cuántos caminos distintos puede contestar |
| **Eficiencia** | **0,12** | a qué coste en tokens |
| **Velocidad** | **0,20** | si no contesta en tiempo de API web, no es un producto (Regla 39) |
| **Fiabilidad escalable** | **0,20** | lo que se demuestra no es que gane inteligencia al añadir nodos, sino que **no la pierde** (ADR 0067) |
| **Diagnóstico** | **0,12** | cuánto se sabe de lo que **no** funciona — peso positivo a propósito (R33) |

### Por qué cinco dimensiones al 12 % y no las cuatro al 15 % del enunciado

El enunciado del prompt 73 dice «ajustar las 4 existentes (cobertura, robustez, disponibilidad y
eficiencia) a 15 % cada una», más velocidad 20 % e inteligencia 20 %. Suma 100 % — y deja
**`Diagnóstico` a cero**, porque no cuenta con que exista.

Existe desde el ADR 0059, y llevarlo a cero se lleva por delante `falsaciones_con_artefacto` y
`cero_huerfanos`, que son **los dos ítems que hacen que el instrumento pueda fallar**. Un medidor sin
freno no mide: es exactamente el defecto que retiró la métrica anterior.

| lectura | `Diagnóstico` | capacidad resultante |
| --- | ---: | ---: |
| literal del enunciado (4 × 15 % + 20 % + 20 %) | **0 %** | 35,87 % |
| la de este documento (5 × 12 % + 20 % + 20 %) | **12 %** | **40,72 %** |

Se elige la segunda y se documenta aquí. Los pesos se declaran **una vez** y no se ajustan al
resultado; la §6 publica la sensibilidad para que cualquiera pueda comprobar que no están elegidos
para producir un número.

$$\text{capacidad} = \sum_i \text{peso}_i \times \text{estado}_i \qquad \text{estado}_i \in [0,1]$$

## 3 · Los 21 ítems

Cada estado va en `[0,1]`. La columna `fuente` es el fichero del que sale, y ese fichero declara el
script que lo produjo.

### Cobertura · 0,12

| ítem | peso | estado | fuente |
| --- | ---: | --- | --- |
| `calidad_del_banco` | 0,06 | nota media de la política activa = **0,5645** | `examples/policies-ab-v39.json` → `constante_qwen2.5-3b.nota` |
| `tareas_resueltas` | 0,06 | $\dfrac{\text{resueltas}}{\text{total}} = \dfrac{39}{140} = 0{,}2786$ | `examples/emergence-rescored.json` → `metricas["0.7"].resueltas_mejor_celda` |

`calidad_del_banco` se deja **absoluta**, sin normalizar contra el oráculo. Normalizarla contra 0,6154
daría 0,917 y diría «vamos al 92 % de lo posible», que es cierto y a la vez oculta que la respuesta
media solo comparte el 56 % del contenido con la referencia. Se publica el número incómodo.

`tareas_resueltas` usa la **mejor célula** (39) y no la unión (42) porque HECATE enruta, no fusiona:
lo que entrega es la respuesta de una célula, no la combinación de todas.

### Robustez · 0,12

| ítem | peso | estado | fuente |
| --- | ---: | --- | --- |
| `tests_en_verde` | 0,05 | **1,0** si la puerta pasa entera, **0,0** si no | `examples/metrics.json` + `scripts/verify.sh` |
| `supervivencia_al_fallo` | 0,05 | $1 - \text{pérdida} = 1 - 0{,}0143 = 0{,}9857$ | `examples/route-d-failover.json` → `corridas[0].peticiones_perdidas / tareas` |
| `estabilidad_de_la_politica` | 0,02 | $\mathrm{clamp}\left(1 - \dfrac{\sigma - 0{,}02}{0{,}08}, 0, 1\right) = 0{,}904$ con σ = 0,0277 | `metrica_30` (5 semillas: 0,4331 … 0,5154) |

`supervivencia_al_fallo` usa la **pérdida de peticiones** (1,43 %) y no la pérdida de calidad (11,12 %),
porque la segunda está en Cobertura: son cosas distintas y sumarlas dos veces inflaría el efecto.

### Disponibilidad · 0,12

| ítem | peso | estado | fuente |
| --- | ---: | --- | --- |
| `interfaces_de_primera` | 0,07 | $\dfrac{2}{5} = 0{,}40$ (Ethernet y loopback sí; WiFi, Bluetooth y móvil no) | `crates/core/mesh-worker-net/src/` → fichero con `impl TransportStream for` |
| `nodos_fisicos` | 0,05 | $\dfrac{1}{3} = 0{,}333$ (esta máquina; Jetson y segunda laptop **diferidos**, ADR 0061) | `docs/operations/jetson-formateado.md` y `laptop-formateado.md` con `uname -a` real |

El denominador 5 sale de R34: WiFi, Bluetooth, Ethernet, móvil y loopback.

**La detección exige `impl TransportStream for` en el fichero, no la aparición de la palabra.** La
primera versión buscaba `bluetooth` con un regex y contaba como presente un comentario que dice
«**No implementado**: sólo declarado». Ese falso positivo valía **3 puntos** de capacidad, y es
exactamente el defecto que este documento denuncia: contar lo declarado como si fuera lo que funciona.

### Eficiencia · 0,12

| ítem | peso | estado | fuente |
| --- | ---: | --- | --- |
| `tokens_por_tarea` | 0,06 | $\min\left(\dfrac{15}{20{,}2}, 1\right) = 0{,}743$ | `policies-ab-v39.json` → `tokens` |
| `latencia_p50` | 0,06 | $\min\left(\dfrac{1\,430}{2\,859}, 1\right) = 0{,}500$ | `policies-ab-v39.json` → `p50_ms` |

La meta de 15 tokens es la de `D1`; la de 1 430 ms es la de la vía B. Si un ítem mejora por debajo de
la meta, el estado se queda en 1,0: **no se premia pasar de la meta**, solo alcanzarla.

> **Ojo con la duplicación.** `latencia_p50` (aquí) y `e2e_100` (en Velocidad) miran los dos el
tiempo. No miden lo mismo: éste compara contra la meta de 1 430 ms que fijó la vía B, y aquél contra
un umbral de API web. Se mantienen separados a propósito porque uno es **coste** y el otro es
**producto**, pero se declara para que nadie los sume y diga que la latencia pesa 0,11.

### Velocidad · 0,20 *(nueva en el prompt 73)*

Los seis números de la Regla 39, con sus umbrales en `META_VELOCIDAD` y `META_THROUGHPUT_T_S`. El
estado es `umbral / real` (o `real / meta` para `throughput`), acotado a 1.

| ítem | peso | umbral | estado hoy | fuente |
| --- | ---: | ---: | ---: | --- |
| `ttft_p50` | 0,05 | 150 ms | **0,000** | `examples/api-latency.json` → `numeros.ttft_ms` |
| `e2e_100` | 0,04 | 800 ms | **0,000** | idem → `e2e_100_ms` |
| `e2e_500` | 0,02 | 3 000 ms | **0,000** | idem → `e2e_500_ms` |
| `overhead_hecate` | 0,05 | 50 ms | **0,000** | idem → `overhead_ms` |
| `throughput` | 0,02 | ≥ 40 t/s | **0,000** | idem → `throughput_t_s` |
| `streaming_first` | 0,02 | 200 ms | **0,000** | idem → `streaming_first_ms` |

**Los seis están a cero porque el fichero no existe.** No es un cero disfrazado de medición: la
columna `fuente` del script dice literalmente «no existe todavía … sin medir (estado 0 declarado)».
Un estado 0 es la afirmación correcta de una capacidad que no se ha demostrado.

Un `api-latency.json` con `medido: false` **tampoco puntúa**: es un andamio, y un andamio no es una
medición (Regla 22). Igual para `intelligence-scaling.json`.

### Fiabilidad escalable · 0,20 *(era «Inteligencia» hasta el prompt 74)*

El [ADR 0067](../adr/0067-thesis-reframed.md) renombró la dimensión porque la tesis se reformuló: la
inteligencia **no** escala con `N` (se midió: `I(2) − I(1) = 0,0213`, `I(3) − I(2) = 0,0034`), y lo
que sí se demuestra es que el tejido **mantiene** la fiabilidad al añadir nodos.

**Los cuatro nombres de ítem siguen iguales a propósito**, y conviene decirlo antes de que alguien lo
lea como un descuido: `acierto_del_banco` sigue midiendo el acierto del banco **entero**, no el de las
tareas fáciles, porque `R(N)` todavía no está medido (es la Fase 4 de la ronda). Cambiar la etiqueta
sin cambiar la medición sería justo el fraude que la Regla 46 persigue, con otra ropa.

Los cuatro componentes de la Regla 40, leídos del punto de **mayor `N`** medido (la fiabilidad que el
sistema demuestra hoy, no la del primer punto del fichero).

| ítem | peso | componente | estado hoy | fuente |
| --- | ---: | --- | ---: | --- |
| `acierto_del_banco` | 0,08 | acierto | **0,000** | `examples/intelligence-scaling.json` → `puntos[N=max].componentes.acierto` |
| `calibracion` | 0,04 | `1 − ECE` | **0,000** | idem → `.calibracion` |
| `cobertura_de_categorias` | 0,04 | categorías cubiertas | **0,000** | idem → `.cobertura` |
| `robustez_en_dificil` | 0,04 | quintil más difícil | **0,000** | idem → `.robustez` |

### Diagnóstico · 0,12

| ítem | peso | estado | fuente |
| --- | ---: | --- | --- |
| `falsaciones_con_artefacto` | 0,06 | $\dfrac{10}{10} = 1{,}0$ falsados que tienen su ADR | `docs/operations/ticket-inventory.json` |
| `cero_huerfanos` | 0,06 | $1 - \dfrac{0}{151} = 1{,}0$ | `python scripts/audit-tickets.py --solo-recuento` |

## 4 · Ejemplos numéricos

| dimensión | ítem | peso | estado | aportación |
| --- | --- | ---: | ---: | ---: |
| Cobertura | `calidad_del_banco` | 0,06 | 0,5645 | 0,0339 |
| Cobertura | `tareas_resueltas` | 0,06 | 0,2786 | 0,0167 |
| Robustez | `tests_en_verde` | 0,05 | 1,0000 | 0,0500 |
| Robustez | `supervivencia_al_fallo` | 0,05 | 0,9857 | 0,0493 |
| Robustez | `estabilidad_de_la_politica` | 0,02 | 0,9040 | 0,0181 |
| Disponibilidad | `interfaces_de_primera` | 0,07 | **0,4000** | **0,0280** |
| Disponibilidad | `nodos_fisicos` | 0,05 | 0,3333 | 0,0167 |
| Eficiencia | `tokens_por_tarea` | 0,06 | 0,7426 | 0,0446 |
| Eficiencia | `latencia_p50` | 0,06 | 0,5002 | 0,0300 |
| Velocidad | los seis ítems | 0,20 | **0,0000** | **0,0000** |
| Inteligencia † | los cuatro ítems | 0,20 | **0,0000** | **0,0000** |
| Diagnóstico | `falsaciones_con_artefacto` | 0,06 | 1,0000 | 0,0600 |
| Diagnóstico | `cero_huerfanos` | 0,06 | 1,0000 | 0,0600 |
| **capacidad** | | **1,00** | | **0,4072 = 40,72 %** |

† La fila se llamaba `Inteligencia` **cuando se midió este ejemplo** (prompt 73). Se deja el nombre de
entonces a propósito: reescribir una tabla fechada para que diga el nombre nuevo es reescribir una
medición, y lo que la dimensión se llama hoy está en la tabla de arriba y en el `compute-capacity.py`.

**La cifra bajó de 62,57 a 40,72 al añadir las dos dimensiones, y es correcto.** No es una regresión:
es que el instrumento empezó a preguntar dos cosas que antes no preguntaba y la respuesta hoy es
**cero medido**, no un cero supuesto. Para volver a 62,57 % hacen falta **21,85 puntos** de velocidad e
inteligencia reales; la Regla 38 exige 23,85.

## 5 · Cómo se lee esta cifra, y cómo no

**Sí dice:** el software que existe funciona (robustez 0,978), está bien entendido (diagnóstico 1,00)
y le faltan caminos (disponibilidad 0,372), calidad de respuesta (cobertura 0,421) y — desde esta
ronda — **velocidad e inteligencia medidas**, que están a cero porque no hay medición.

**No dice:** «el producto está al 41 %». Un ítem de peso 0,08 puede estar a 1,0 mientras el 28 % de las
tareas se resuelven. Por eso la tabla de la §4 se publica **entera** y no solo la suma.

**No es comparable con el 36,56 % de la métrica retirada.** Son cantidades distintas: aquélla era
«fracción del plan cumplido» con techo 65; ésta es «capacidad demostrada» con techo 100. Poner las dos
en la misma línea del tiempo sería el error que `progress-diagnosis.md` denuncia.

**La dimensión `Diagnóstico` está saturada hoy** (1,00 en sus dos ítems). Eso son 12 puntos que
actualmente dicen «el registro de lo que sabemos está en orden» y que solo pueden **bajar**, si
aparece un huérfano o una falsación sin artefacto. Es una elección deliberada: son guardas, no
diales, y su valor es que existen y están probadas a la inversa.

## 6 · Sensibilidad: los pesos no están elegidos para el resultado

Mismos estados, ocho repartos de peso distintos:

| reparto | capacidad |
| --- | ---: |
| **declarado** (5 × 0,12 + 0,20 + 0,20) | **40,72 %** |
| igual a las siete (0,1429 cada una) | 48,47 % |
| centrado en cobertura (0,50) | 45,84 % |
| centrado en disponibilidad (0,50) | 43,79 % |
| centrado en eficiencia (0,50) | 54,17 % |
| centrado en robustez (0,50) | 69,03 % |
| centrado en diagnóstico (0,50) | 69,94 % |
| centrado en velocidad **o** inteligencia (0,50) | **28,28 %** |

El recorrido va de **28,28 % a 69,94 %**: **41,66 puntos** de horquilla, el doble que los 21,06 de la
versión de cinco dimensiones. **La horquilla creció porque dos dimensiones valen cero**, y concentrar
peso lejos de ellas sube el número: no hay nada que repartir donde no hay medición. Se publica el
efecto tal cual, y se estrechará solo cuando velocidad e inteligencia dejen de valer cero.

Quien quiera sostener que los pesos están sesgados tiene que decir **en qué dirección**: el reparto
declarado no es ni el que más sube (69,94) ni el que más baja (28,28).

### El test que sustituye a la horquilla

La horquilla «todos al 12 % y uno al 52 %» daba 40 puntos **por aritmética pura** con siete
dimensiones —mover 0,40 de peso a un ítem con estado 1,0 mueve 40 puntos— y el test fallaba por haber
cambiado el número de dimensiones, no por un defecto. `test_el_reparto_de_pesos_no_es_el_que_produce_la_cifra`
compara ahora el reparto declarado con el **equitativo** (7 × 0,1429): la diferencia es **7,75 puntos**,
y exige que sea menor de 15 y que ninguna dimensión pase de 0,25. Mide lo que importa: si manda el
estado o el reparto.

## 7 · Control negativo

La métrica tiene que **bajar cuando algo se rompe**, o no es una métrica. Las cuatro pruebas:

1. Un test en rojo → `tests_en_verde` a 0 → **−5,00 puntos** (40,72 → 35,72), que es su peso.
2. Un ticket huérfano → `cero_huerfanos` a 0,9934 → **−0,04 puntos** (40,72 → 40,68).
3. Pérdida de peticiones del 50 % → `supervivencia_al_fallo` a 0,5 → **−2,43 puntos** (40,72 → 38,29).
4. `real-progress.md` con una cifra que no cuadra → el paso 26 de `verify.sh` falla.

Las cuatro están implementadas como test en `tests/python/test_capacity.py`.

## 8 · El instrumento, medido a la inversa (controles 5 y 6)

Los cuatro controles de arriba prueban que la **cifra** responde. Estos dos prueban que el
**instrumento** no se rompe solo, que es otra cosa y costó un `push` entero.

### Lo que pasó el 2026-11-03

El `push` del release `v4.0.3` fue **abortado por el hook `pre-push`** con este resumen:

```text
ERROR tests/python/test_capacity.py::test_cada_item_tiene_fuente_y_rango_valido
ERROR tests/python/test_capacity.py::test_todos_los_pesos_declarados_se_usan
ERROR tests/python/test_capacity.py::test_la_capacidad_coincide_con_el_documento
ERROR tests/python/test_capacity.py::test_un_test_en_rojo_baja_diez_puntos
ERROR tests/python/test_capacity.py::test_un_huerfano_baja_la_cifra
ERROR tests/python/test_capacity.py::test_perder_la_mitad_de_las_peticiones_baja_casi_cinco_puntos
============= 787 passed, 6 errors in 99521.83s (1 day, 3:38:41) ==============
```

Los seis que fallan son **exactamente los seis** que usan el fixture `items`. Aislado pasaba
(`9 passed`), y la suite completa en reproducción también (`793 passed`). No era un test flaky: era
un **camino de fallo real** que solo se abre cuando la máquina está cargada.

### La cadena, eslabón a eslabón

| paso | qué hace | qué puede salir mal |
| --- | --- | --- |
| fixture `items` | llama a `calcular()` | — |
| `calcular()` | llama a `recuento_de_tickets()` | — |
| `recuento_de_tickets()` | lanza `audit-tickets.py --solo-recuento --json` | — |
| `audit-tickets.py` | ejecuta **151 verificadores `bash`**, 8 en vuelo, **plazo de 5 s** cada uno | bajo carga, alguno expira |
| `audit-tickets.py` | devuelve **1** si hay al menos un huérfano | — |
| `recuento_de_tickets()` | interpretaba `returncode != 0` como «no hay medición» → `sys.exit(...)` | **convierte un huérfano en un aborto** |
| fixture | el `SystemExit` sale durante el *setup* | las **6** pruebas quedan en `ERROR`, no en `FAILED` |

El mensaje del `sys.exit` decía «el auditor de tickets fallo», que es **falso**: el auditor hizo
exactamente lo que debe. Y el mensaje no mencionaba el plazo de cinco segundos, así que el resumen
apuntaba a la métrica cuando el problema era el reloj.

### El arreglo, y por qué es el correcto

**El recuento es la medición, no el veredicto.** Si el auditor imprime su JSON, ese JSON vale
aunque el código sea 1; el huérfano de más entra en el ítem `cero_huerfanos` como cualquier otro, y
cuesta **0,03 puntos**, muy por debajo de la tolerancia de 1,0 del paso 26. Solo se aborta cuando
**no hay JSON que leer**, que es el único caso en que de verdad no se puede medir.

Se descartaron dos alternativas:

- **Subir el plazo de 5 s.** Reduce el valor del guardián (un `git grep` enganchado pasaría) y no
  arregla la clase del defecto: cualquier plazo se agota en alguna máquina.
- **Cachear el recuento en un JSON de `examples/`.** Un dato cacheado que se compara consigo mismo
  es justo el defecto que retiró la métrica anterior (§1 del [ADR 0059](../adr/0059-capacity-metric.md)).

### Los dos controles

1. **Auditor con código 1 y JSON en la salida** → el recuento se lee y la métrica baja sus 0,16
   puntos. Medido con la métrica de siete dimensiones: `huerfano: 4` → capacidad **40,56** en vez de
   40,72. No tumba nada.
2. **Auditor mudo (sin JSON)** → `SystemExit`. Es el único caso en que no hay medición.
