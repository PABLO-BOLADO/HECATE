# Métrica de capacidad (Regla 33)

> Ticket T3 del prompt 72. Sustituye a `compute-progress.py` como medida del proyecto.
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

## 2 · Las cinco dimensiones

| dimensión | peso | por qué ese peso |
| --- | ---: | --- |
| **Cobertura** | **0,30** | lo primero que se le pide a un organismo de inferencia es que conteste bien |
| **Robustez** | **0,25** | que siga contestando cuando algo falla |
| **Disponibilidad** | **0,25** | por cuántos caminos distintos puede contestar |
| **Eficiencia** | **0,10** | a qué coste en tokens y en tiempo |
| **Diagnóstico** | **0,10** | cuánto se sabe de lo que **no** funciona — peso positivo a propósito (R33) |

Los pesos se declaran **una vez** y no se ajustan al resultado. La §6 publica la sensibilidad para que
cualquiera pueda comprobar que no están elegidos para producir un número.

$$\text{capacidad} = \sum_i \text{peso}_i \times \text{estado}_i \qquad \text{estado}_i \in [0,1]$$

## 3 · Los 12 ítems

Cada estado va en `[0,1]`. La columna `fuente` es el fichero del que sale, y ese fichero declara el
script que lo produjo.

### Cobertura · 0,30

| ítem | peso | estado | fuente |
| --- | ---: | --- | --- |
| `calidad_del_banco` | 0,15 | nota media de la política activa = **0,5645** | `examples/policies-ab-v39.json` → `constante_qwen2.5-3b.nota` |
| `tareas_resueltas` | 0,15 | $\dfrac{\text{resueltas}}{\text{total}} = \dfrac{39}{140} = 0{,}2786$ | `examples/emergence-rescored.json` → `metricas["0.7"].resueltas_mejor_celda` |

`calidad_del_banco` se deja **absoluta**, sin normalizar contra el oráculo. Normalizarla contra 0,6154
daría 0,917 y diría «vamos al 92 % de lo posible», que es cierto y a la vez oculta que la respuesta
media solo comparte el 56 % del contenido con la referencia. Se publica el número incómodo.

`tareas_resueltas` usa la **mejor célula** (39) y no la unión (42) porque HECATE enruta, no fusiona:
lo que entrega es la respuesta de una célula, no la combinación de todas.

### Robustez · 0,25

| ítem | peso | estado | fuente |
| --- | ---: | --- | --- |
| `tests_en_verde` | 0,10 | **1,0** si la puerta pasa entera, **0,0** si no | `examples/metrics.json` + `scripts/verify.sh` |
| `supervivencia_al_fallo` | 0,10 | $1 - \text{pérdida} = 1 - 0{,}0143 = 0{,}9857$ | `examples/route-d-failover.json` → `corridas[0].peticiones_perdidas / tareas` |
| `estabilidad_de_la_politica` | 0,05 | $\mathrm{clamp}\left(1 - \dfrac{\sigma - 0{,}02}{0{,}08}, 0, 1\right) = 0{,}904$ con σ = 0,0277 | `metrica_30` (5 semillas: 0,4331 … 0,5154) |

`supervivencia_al_fallo` usa la **pérdida de peticiones** (1,43 %) y no la pérdida de calidad (11,12 %),
porque la segunda está en Cobertura: son cosas distintas y sumarlas dos veces inflaría el efecto.

### Disponibilidad · 0,25

| ítem | peso | estado | fuente |
| --- | ---: | --- | --- |
| `interfaces_de_primera` | 0,15 | $\dfrac{2}{5} = 0{,}40$ (Ethernet y loopback sí; WiFi, Bluetooth y móvil no) | `crates/core/mesh-worker-net/src/` → fichero con `impl TransportStream for` |
| `nodos_fisicos` | 0,10 | $\dfrac{1}{3} = 0{,}333$ (esta máquina; Jetson y segunda laptop pendientes) | `docs/operations/jetson-formateado.md` y `laptop-formateado.md` con `uname -a` real |

El denominador 5 sale de R34: WiFi, Bluetooth, Ethernet, móvil y loopback.

**La detección exige `impl TransportStream for` en el fichero, no la aparición de la palabra.** La
primera versión buscaba `bluetooth` con un regex y contaba como presente un comentario que dice
«**No implementado**: sólo declarado». Ese falso positivo valía **3 puntos** de capacidad, y es
exactamente el defecto que este documento denuncia: contar lo declarado como si fuera lo que funciona.

### Eficiencia · 0,10

| ítem | peso | estado | fuente |
| --- | ---: | --- | --- |
| `tokens_por_tarea` | 0,05 | $\min\left(\dfrac{15}{20{,}2}, 1\right) = 0{,}743$ | `policies-ab-v39.json` → `tokens` |
| `latencia_p50` | 0,05 | $\min\left(\dfrac{1\,430}{2\,859}, 1\right) = 0{,}500$ | `policies-ab-v39.json` → `p50_ms` |

La meta de 15 tokens es la de `D1`; la de 1 430 ms es la de la vía B. Si un ítem mejora por debajo de
la meta, el estado se queda en 1,0: **no se premia pasar de la meta**, solo alcanzarla.

### Diagnóstico · 0,10

| ítem | peso | estado | fuente |
| --- | ---: | --- | --- |
| `falsaciones_con_adr` | 0,05 | $\dfrac{10}{10} = 1{,}0$ falsados que tienen su ADR | `docs/operations/ticket-inventory.json` |
| `cero_huerfanos` | 0,05 | $1 - \dfrac{0}{151} = 1{,}0$ | `python scripts/audit-tickets.py --solo-recuento` |

## 4 · Ejemplos numéricos

| ítem | peso | estado | aportación |
| --- | ---: | ---: | ---: |
| `calidad_del_banco` | 0,15 | 0,5645 | 0,0847 |
| `tareas_resueltas` | 0,15 | 0,2786 | 0,0418 |
| `tests_en_verde` | 0,10 | 1,0000 | 0,1000 |
| `supervivencia_al_fallo` | 0,10 | 0,9857 | 0,0986 |
| `estabilidad_de_la_politica` | 0,05 | 0,9040 | 0,0452 |
| `interfaces_de_primera` | 0,15 | **0,4000** | **0,0600** |
| `nodos_fisicos` | 0,10 | 0,3333 | 0,0333 |
| `tokens_por_tarea` | 0,05 | 0,7426 | 0,0371 |
| `latencia_p50` | 0,05 | 0,5002 | 0,0250 |
| `falsaciones_con_artefacto` | 0,05 | 1,0000 | 0,0500 |
| `cero_huerfanos` | 0,05 | 1,0000 | 0,0500 |
| **capacidad** | **1,00** | | **0,6257 = 62,57 %** |

## 5 · Cómo se lee esta cifra, y cómo no

**Sí dice:** el software que existe funciona (robustez 0,99), está bien entendido (diagnóstico 1,00) y
le faltan caminos y calidad de respuesta (disponibilidad 0,47, calidad 0,56).

**No dice:** «el producto está al 65 %». Un ítem de peso 0,15 puede estar a 1,0 mientras el 28 % de las
tareas se resuelven. Por eso la tabla de la §4 se publica **entera** y no solo la suma.

**No es comparable con el 36,56 % anterior.** Son cantidades distintas: aquélla era «fracción del plan
cumplido» con techo 65; ésta es «capacidad demostrada» con techo 100. Poner las dos en la misma línea
del tiempo sería el error que `progress-diagnosis.md` denuncia.

**La dimensión `Diagnóstico` está saturada hoy** (1,00 en sus dos ítems). Eso son 10 puntos que
actualmente dicen «el registro de lo que sabemos está en orden» y que solo pueden **bajar**, si
aparece un huérfano o una falsación sin artefacto. Es una elección deliberada: son guardas, no
diales, y su valor es que existen y están probadas a la inversa.

## 6 · Sensibilidad: los pesos no están elegidos para el resultado

Mismos estados, cinco repartos de peso distintos:

| reparto | capacidad |
| --- | ---: |
| **declarado** (0,30 / 0,25 / 0,25 / 0,10 / 0,10) | **62,57 %** |
| igual a las cinco dimensiones (0,20 cada una) | 67,83 % |
| centrado en disponibilidad (0,50) | 55,83 % |
| centrado en cobertura (0,50) | 57,52 % |
| centrado en robustez (0,50) | 76,89 % |

El recorrido va de **55,83 % a 76,89 %**: **21,06 puntos** de horquilla. Quien quiera sostener que los
pesos están sesgados tiene que decir **en qué dirección**, porque el reparto declarado no es ni el que
más sube (76,89) ni el que más baja (55,83): está en el medio.

## 7 · Control negativo

La métrica tiene que **bajar cuando algo se rompe**, o no es una métrica. Las cuatro pruebas:

1. Un test en rojo → `tests_en_verde` a 0 → **−10,00 puntos** (62,57 → 52,57).
2. Un ticket huérfano → `cero_huerfanos` a 0,9934 → **−0,03 puntos** (62,57 → 62,54).
3. Pérdida de peticiones del 50 % → `supervivencia_al_fallo` a 0,5 → **−4,86 puntos** (62,57 → 57,71).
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

1. **Auditor con código 1 y JSON en la salida** → el recuento se lee y la métrica baja sus 0,03
   puntos. Medido: `huerfano: 4` → capacidad **62,44** en vez de 62,57. No tumba nada.
2. **Auditor mudo (sin JSON)** → `SystemExit`. Es el único caso en que no hay medición.
