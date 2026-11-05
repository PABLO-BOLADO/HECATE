# Registros de decisión de arquitectura (ADR)

Cada cambio de **política** del sistema —no de implementación— se documenta aquí antes de
escribir código. Una política es una regla que cambia qué decide HECATE para todas las
máquinas a la vez: la variante que recibe un nodo, cuándo se pausa un worker, qué se
garantiza en latencia. Los arreglos locales, las optimizaciones y las correcciones de
errores no necesitan ADR.

## Formato

Se usa el formato de Nygard, con dos añadidos: las **opciones descartadas** se escriben
junto a la elegida y con el motivo del descarte, y cada decisión declara qué **no** se sabe
todavía. Un ADR que sólo dice lo que se decidió es propaganda; uno que dice qué se midió y
qué se supuso se puede auditar.

```
# NNNN. Título en una línea

## Estado
Propuesto | Aceptado | Sustituido por NNNN | Rechazado

## Contexto
Qué se observó, con las cifras que se midieron y de dónde salieron.

## Opciones consideradas
A / B / C, cada una con su coste y su motivo de descarte.

## Decisión
La regla, en términos que se puedan comprobar con un test.

## Consecuencias
Qué mejora, qué empeora, qué queda abierto y qué habría que medir para cerrarlo.
```

## Índice

| ADR | Título | Estado |
| --- | --- | --- |
| [0001](0001-acceleration-ratio.md) | El ratio de aceleración distingue clase de acelerador y penaliza su ausencia | Aceptado |
| [0002](0002-host-guarantee.md) | El guardián de host mide el sistema, no sólo el proceso | Aceptado |
| [0003](0003-halda-scheduling.md) | El reparto de capas iguala tiempos de etapa en lugar de capacidades | Aceptado |
| [0004](0004-backend-federation.md) | El motor de inferencia se elige por nodo, y la decodificación especulativa usa muestreo por rechazo | Aceptado |
| [0005](0005-moe-sharding.md) | El tronco se replica en todos los nodos y la sesión se fija con rendezvous hashing | Aceptado |
| [0006](0006-telomerase.md) | Una fusión de adaptadores se acepta o se rechaza con un informe por tarea | Aceptado |
| [0007](0007-growth.md) | Crecer por profundidad exige residual, arranque en cero y no linealidad | Aceptado |
| [0008](0008-transport.md) | La política de QUIC se implementa; QUIC no, porque la pila no está | Aceptado con bloqueo |
| [0009](0009-transport-decision.md) | Se cierra la decisión de transporte: sin pila QUIC, con la condición de reapertura escrita | Aceptado |
| [0010](0010-free-threading-decision.md) | No se instala intérprete free-threaded mientras no haya una tarea medida que lo justifique | Aceptado |
| [0011](0011-tensorrt-decision.md) | `TensorRT-LLM` no entra: la condición es un nodo de ≥ 24 GB que no existe | Aceptado |
| [0012](0012-signed-gossip.md) | Los anuncios de gossip se firman con ed25519; HMAC no resuelve la suplantación | Aceptado |
| [0013](0013-quic-emulated-measurement.md) | QUIC sigue sin entrar: el obstáculo ya no es medir, es que el trait es de un solo flujo | Aceptado |
| [0014](0014-multi-stream-transport.md) | Transporte por flujos y motor QUIC implementados; opcionales, y 4,23× más lentos que TCP en loopback | Aceptado |
| [0015](0015-verdict-no-multiplexing.md) | QUIC no sustituye a TCP en la salida: el bloqueo de cola que iba a resolver nunca existio, y TCP gana 20-60x | Aceptado |
| [0016](0016-skill-moe-routing.md) | El especialista declarado gana al generalista, y `--skill-top-k` recluta `k` modelos distintos; la inferencia de skill sigue siendo una tabla de palabras | Aceptado (una parte rechazada, con evidencia) |
| [0017](0017-compact-codec.md) | Códec de trama compacto de 16 B + TLV para LoRa/BLE: 123 → 54 B por cabecera, opcional y apagado por omisión | Aceptado |
| [0018](0018-transport-frame-length.md) | El transporte escribe su propia longitud de 4 B: el códec deja de estar acoplado al framing y `compact` funciona sobre TCP y QUIC | Aceptado (cambio de cable) |
| [0019](0019-peer-verification-and-aggregation.md) | Sondear el par antes de reenviar (sólo con un destino) y elegir entre especialistas por longitud, sin fingir una fusión | Aceptado (una parte rechazada, con evidencia) |
| [0020](0020-ncm-decision.md) | La NCM se renombra como lo que es —un andamio de transporte de activaciones— y el entrenamiento se aplaza con tres condiciones de reapertura medidas | Propuesto |
| [0021](0021-tls-ingress.md) | TLS en el ingress con `tokio-rustls`, y un `400` en claro para quien se equivoca de esquema | Aceptado |
| [0022](0022-pipeline-failover.md) | El plano de control empuja varias direcciones por capa y el worker las prueba en orden sin salir de su sitio: un salto deja de ser punto único de fallo | Aceptado (B2 implementado en la `v3.3.0`) |
| [0023](0023-four-modes-disposition.md) | Los cuatro modos del roadmap eran tres estados del nodo y una transición del plan; Growth se reclasifica y el autónomo deja de prometer que entrena solo | Aceptado |
| [0024](0024-ncm-vs-llm.md) | La NCM no reemplaza a un LLM en esta escala, y no está demostrado que pueda: se acepta como compresión y predicción local, no como motor de lenguaje | Aceptado |
| [0025](0025-ncm-final-decision.md) | HECATE es un orquestador de LLMs y la NCM es un compresor de bytes: reducir arquitectura y ampliar corpus alejan el umbral en vez de acercarlo | Aceptado **sólo como cierre de la NCM** (sustituye a 0020; su frase de identidad la revisa el 0027) |
| [0026](0026-pluricellular-ontology.md) | HECATE es un organismo pluricelular y el orquestador es un órgano: la unidad de diseño es la combinación, y la propiedad emergente se mide o no existe | **Restaurado por 0027**, con la condición de reapertura enmendada |
| [0026.bis](0026-bis-pluricellular-ontology-v2.md) | Segunda medición del organismo: cinco células de 135 M a 3 B fallan la emergencia, y el fallo se localiza en la cascada, no en la ontología | Sustituido por 0026.ter |
| [0026.ter](0026-ter-third-and-final-measurement.md) | Tercera y última medición: medida cada célula sola, el organismo calibrado hace 0,5833 contra 0,5857 de la mejor célula, con 2,75× tokens; y el signo se invierte al añadir una célula, así que no era una propiedad del organismo | **Superado por 0027** (midió con el instrumento equivocado) |
| [0027](0027-category-error-and-restoration.md) | Las tres mediciones anteriores midieron puntuación media, que no ve ninguna de las cuatro propiedades que el ADR 0026 promete; medida cada una por separado, la cobertura se cumple (+17 tareas), la redundancia a medias, y la célula débil y la especialización fallan (el reparto acierta 15 % donde una constante acierta 37,5 %) | Aceptado (restaura 0026 y enmienda su condición de reapertura) |
| [0028](0028-next-phase.md) | La especializacion tiene un techo medido del 37,5 % porque la calidad se estima por celula y no por tarea; el siguiente organo es conectar las tres piezas que ya existen, no anadir una cuarta | Aceptado |
| [0029](0029-ceiling-is-policy-not-bank.md) | El techo no es del banco: es de la política. Medido oráculo, constante y router sobre las mismas tareas, el margen que queda es de la política de reparto | Aceptado |
| [0031](0031-fallback-does-not-capture.md) | El fallback no resta y no captura: con paridad exacta y 0 desviaciones en los cuatro modos, `%_margen_capturado = 0,0 %`; el límite está en el juez | Aceptado (superado en su diagnóstico por 0033 y 0034) |
| [0032](0032-what-was-built-and-what-cannot-be.md) | Lo que se construyó, lo que se falsó y lo que no se puede construir aquí; el juez se declara cuello de botella raíz | Aceptado |
| [0033](0033-judge-length-bias.md) | El juez que decide está construido sobre la señal que dice medir: un loro que repite el enunciado gana a la respuesta correcta en 140 de 140 tareas y `R² = 0,9076` de la nota lo explica la longitud | Aceptado (cerrado por 0034) |
| [0034](0034-judge-choice.md) | `EmbeddingJudge` es el juez oficial de medición (`R²` 0,0372, loro 0/140) y `MockEvaluator` sigue en el camino de la petición porque es el único que no necesita referencia: el bloqueo no era el juez, era que no hay con qué juzgar | Aceptado |
| [0035](0035-diagnosis-revised.md) | El diagnóstico de los cuatro releases se revisa: tres cifras publicadas dejan de poder citarse como prueba de calidad porque se compararon contra una alternativa elegida por el mismo juez sesgado que las medía | Aceptado |
| [0036](0036-organization-state.md) | El estado del organismo en la `v3.10.0`: las tres grietas estructurales (corpus que deriva, sufijo de versión, juez que no dice qué mide) quedan cerradas con puerta propia, y lo que sigue abierto se nombra sin adornos | Aceptado |
| [0037](0037-release-v38.md) | La release de la NCM: dos hipótesis aguantan (federada 60,45 %, tokenizador −40,31 %) y cinco se falsan con su cifra; un resultado negativo se publica con su defecto, y un defecto de medición vale tanto como uno de código | Aceptado |
| [0040](0040-non-negotiable-rules.md) | Las once reglas no negociables entran en el repositorio con su porqué y su comando, porque una regla que solo vive en un prompt externo no se cumple: la `v3.9.0-rc1` se etiquetó sin volver a pasar la verificación y dejó cuatro tests rojos en `main`. La comprobación de la regla 10 se corrige: buscar «simulado» castigaba los 8 usos honestos que la regla exige | Aceptado |
| [0042](0042-thesis-v39.md) | La tesis se falsa con una sola métrica que mide las tres condiciones a la vez: `utility_matching` pierde 6,4 % pagando 32 % más tokens y `ODAR` elige la misma célula en las 140 tareas, con un margen de +0,0509 fuera del alcance de cualquier señal previa a la respuesta. La línea de enrutado se cierra; Thompson Sampling se conserva apagado por omisión | Aceptado |
| [0043](0043-routing-line-closed.md) | La linea de enrutado por senal previa se **cierra**: `ODAR` elige la misma celula en las 140 tareas y la cascada no baja de 21,5 tokens con 0,6009 de score. Condicion de reapertura en tres clausulas comprobables, guard que falla si aparece una tercera politica, y `#[deprecated]` descartado con la medicion del gate (`-D warnings` implica `-D deprecated`, 122 usos) | Aceptado |
| [0044](0044-route-unblock-plans.md) | Las tres vias tienen plan: la A **no** se cierra con contabilidad (el criterio de T21 compara un incremental contra un total y se cumple hasta en la fila mas cara), la B **ya no esta sin intentar** (dos procesos reales, 11 comprobaciones, +0,5 ms de overhead, y tres defectos que la dejaban rota), y la C tiene sus tres rutas con su dependencia exacta | Aceptado |
| [0045](0045-backlog-is-finite.md) | El backlog pasa a tener limite duro de quince abiertos con dueno, fecha y criterios, los abandonos se documentan con ADR, y el release se emite con el backlog gestionado en vez de con una via cumplida. Sustituye la Regla 24, que ataba publicar el estado del proyecto a un experimento de investigacion | Aceptado |
| [0046](0046-route-c-ring-and-arm64.md) | La via C se queda con tres rutas y una sola intentable: `ring` es la unica dependencia C y el error esta citado (`ToolNotFound: aarch64-linux-gnu-gcc`), con `rustls` diferido y QEMU o placa bloqueados | Aceptado |
| [0047](0047-route-a-hidden-states.md) | La senal oculta del prefill da **AUC 0,7563** con IC95 [0,6605, 0,8449]: hay senal, pero no llega a 0,80 y el intervalo cruza el umbral. No se activa, y la via A no se reabre sin una senal que supere el umbral **con el intervalo entero** | Aceptado |
| [0048](0048-papers-applied-and-closed.md) | De los papers leidos, **2 estan aplicados**, **0 son aplicables** con una senal disponible y **15 se eliminan**: un ticket sobre un paper sin senal no es deuda tecnica, es una nota de lectura con numero | Aceptado |
| [0049](0049-capacities-that-never-existed.md) | Catorce variantes de cascada y enrutado con nombre propio (`CascadaLazy`, `CascadaCache`, `VerificationCache`, *early exit*, Pareto...) no tienen una sola linea de codigo: se eliminan porque todas son reglas mejores para la misma senal que `metrica_29` ya declaro monotona | Aceptado |
| [0050](0050-route-b-scope.md) | La via B queda en cinco trabajos ordenados por dependencia, con `B4` (dos `llama-server` reales) como unica entrada, y se declara lo que **no** se hace: comprar sin cifra y usar `mesh-net-emulator` como si fuera hardware | Aceptado |
| [0051](0051-hardware-is-not-simulated.md) | El emulador de red no sustituye al hardware y se elimina como validacion; el laboratorio Docker queda bloqueado, no eliminado, porque le falta el motor y no una idea | Aceptado |
| [0052](0052-release-v40.md) | La `v4.0.0` se emite por la Regla 28: 11 abiertos con dueno y fecha, 102 cerrados, falsados o eliminados con ADR, y **ninguna via cumplida**, que es lo que la regla permite y lo que el proyecto puede afirmar sin mentir | Aceptado |

| [0053](0053-route-b-falsified.md) | La via B se mide **por primera vez con inferencia real** y se falsa: 2186 ms de p50 frente a 1430, con una ganancia de -4,7 % (IC95 [-169, -23] ms) que demuestra que repartir hilos de la misma maquina no anade computo. `B1` y `B3` atacaban el reparto de CPU cuando el cuello medido es la memoria | Aceptado |
| [0054](0054-route-c-nature-changed.md) | El bloqueo de la via C **no era `ring`**: era no haber probado un compilador cruzado que no exige una distro WSL. Con zig 0.17 y `cargo-zigbuild` el binario ARM64 existe (7 247 808 B, `e_machine = 0xb7`) y el bloqueo pasa de software a hardware | Aceptado |
| [0055](0055-no-orphan-tickets.md) | El inventario deja de ser un documento: **151 tickets con una orden de shell por fila**, ejecutadas por el paso 25. Cuatro estados excluyentes, cero huerfanos, control negativo probado, y el recuento corregido a 151 en vez de los 158 del enunciado | Aceptado |
| [0056](0056-release-v401.md) | Se emite **`v4.0.1`**: inventario cerrado (0 huerfanos de 151) y **ninguna via cumplida**, que es lo que la regla 31 permite. Lo que avanzo es la capacidad de saber donde esta el proyecto, no lo que el binario responde | Aceptado |
| [0057](0057-route-d.md) | Se abre **una** via nueva, la D: disponibilidad medida con inferencia real (`RTO`, `MTTR`, perdida). Es la unica que el software puede atacar sin comprar hardware, y la unica que este release puede mover | Aceptado |
| [0058](0058-release-v402.md) | Se emite **`v4.0.2`**: la via D se mide y **falla la perdida** (11,12 %), el RTO no se puede medir en una placa y se declara asi, y la puerta tenía el contador de los modos parciales tres unidades por debajo en los tres casos | Aceptado |
| [0059](0059-capacity-metric.md) | La cifra mide **capacidad demostrada**, no fraccion del plan: cinco releases bajando por un solo item que decia «linea cerrada». Una falsacion **no resta**, lo aprendido puntua en `Diagnostico` con peso positivo. 62,57 % y cuatro controles negativos | Aceptado |
| [0060](0060-release-v403.md) | Se emite **`v4.0.3`**, no `v4.1.0`: la cifra no subio, **cambio de definicion**. De las tres condiciones que el prompt 72 ato a `v4.1.0`, solo una se cumple (la metrica); el motor multi-transporte y el Jetson no. Un cambio de instrumento es un parche | Aceptado |
| [0061](0061-hardware-deferred.md) | El hardware se **aparca por politica, no por falta de acceso**: con `p50` 2 859 ms, 0 de 14 mejoras del motor y 2 de 5 transportes, mover el software a un Orin traslada el cuello de botella en vez de resolverlo. Sustituye la Regla 35 y fija las condiciones A (producto) y B (decision del titular) | Aceptado |
| [0062](0062-web-api-latency.md) | La velocidad se mide con **seis numeros** y **cinco capas**, y el ADR publica el **techo fisico medido**: `E2E_100` exige 125 tok/s y el mejor modelo da 25, y `p50 < 500 ms` con la tarea media exige 40,4 tok/s aunque el overhead fuera cero. Los umbrales no se rebajan; se mide, se publica y se declara inalcanzable con prueba aritmetica | Aceptado |
| [0063](0063-intelligence-scaling.md) | La inteligencia se mide con **cuatro componentes** (acierto 40 %, calibracion 20 %, cobertura 20 %, robustez 20 %) y pesos **fijados antes de medir**. Dos correcciones al enunciado: `N` son **celulas, no placas** (el hardware esta diferido), y el umbral de 0,05 en `I(2)` es inalcanzable solo con acierto porque el margen oraculo es 0,0509 y pesa 0,40 | Aceptado |
| [0064](0064-r38-not-met-v411.md) | Se emite **`v4.1.1`, no `v4.1.0`**: al medir velocidad e inteligencia por primera vez, la capacidad **baja** de 62,57 % a 58,95 % (−3,62). El 62,57 % no incluia las dos dimensiones donde el sistema falla. Se publica la bajada (Regla 11) en vez de rebajar el umbral, y se desglosa de donde saldrian los +5,62 puntos que faltan | Aceptado |
| [0065](0065-r38-met-v410.md) | Se emite **`v4.1.0`**: la capacidad queda en **64,74 %** (+2,17) y la R38 **se cumple**. La conclusion del 0064 era correcta con la medicion que habia; lo que estaba mal era la medicion. Tres defectos del instrumento: tres capas eran `resto/3.0`, el item `overhead_hecate` leia el campo equivocado, y faltaba calentamiento. El overhead real es **45,7 ms** y su umbral **se cumple** | Aceptado |
| [0066](0066-thresholds-renegotiated.md) | Los **seis umbrales imposibles** se renegocian con su aritmetica al lado: `e2e_100` 11,69×, `e2e_500` 15,58×, `rto` 1,14×, `cascada` 1,39×, `delta_i_2_1` 0,43× y `delta_i_3_2` 0,11×. `ttft` **no se toca** aunque incumple (1,41×) porque su techo si esta al alcance. Corrige dos cifras del enunciado: la cascada no son 20,5 tokens sino **20,8**, y el techo de `I` es **empirico**, no `0,0509 × 0,40`, porque ese cociente no se reproduce con los ficheros | Aceptado |
| [0067](0067-thesis-reframed.md) | La tesis se reformula: de «el organismo supera a su mejor celula» a **«el tejido mantiene la fiabilidad con mas nodos, aunque no gane inteligencia absoluta»**, con una metrica nueva `R(N)` (acierto en faciles 0,60 · calibracion 0,20 · cobertura 0,10 · no degradacion 0,10) y dos condiciones: `R(3) >= 0,90` y `R(3) >= R(1) - 0,02` | Aceptado |
| [0068](0068-metric-integrity.md) | **Cinco reglas nuevas (R46–R50)** que impiden repetir los cuatro defectos de instrumento del prompt 73, cada una con su comprobacion en la puerta y su control negativo. Una regla escrita despues del defecto no lo evita; una regla con `check` que sabe fallar, si | Aceptado |
| [0069](0069-release-policy.md) | La **politica de release se fija antes de medir**: `v4.2.0` si capacidad de sistema ≥ 70 % **y** `E1` cerrado **y** `ttft` < 150 ms con cascada ≤ 25 tok; `v4.1.1` si ≥ 32 de 48; `v4.0.4` si menos o `E1` abierto. Declara que la **`v4.1.0` del ADR 0065 nunca se emitio** y no la resucita: una etiqueta puesta hoy afirmaria que ese commit paso la puerta de hoy, y no la paso | Aceptado |
| [0070](0070-close-every-ticket.md) | **R51**: un ticket del prompt se cierra antes de terminar el prompt, en uno de tres estados (`cerrado` con artefacto+test+cifra, `falsado` con medicion, `propuesta_con_ADR` con cinco campos). `pendiente`, `en_progreso`, `casi_hecho` y `parcial` se prohiben por nombre. Seis rondas dejando 15-30 abiertos con la metrica sin subir son el motivo | Aceptado |
| [0071](0071-thesis-interstice-sum.md) | **R52**: la tesis es **«intersticio + suma»**, no dominancia. El tejido vive a la vez en lo que existe **entre** las celulas (routing, consenso, disponibilidad) y en lo que existe **como union** (cobertura, redundancia, transporte). Se mide con **frontera de Pareto** en cinco dimensiones, y el informe no puede decir «domina» ni «supera»: ese vocabulario es la tesis ya falsada por el ADR 0042 | Aceptado |
| [0072](0072-profile-correction.md) | **R53**: un perfil no decide si no usa el **mismo juez**, la **misma fuente de latencia** y **sin fuga** (5-fold, scaler y clasificador dentro del pliegue). Los tres defectos del perfil v3 -juez distinto, latencia 5,8× distinta, sin control de fuga- invalidaban la conclusion del ADR 0042. Tres resultados posibles de re-medir, ninguno escrito de antemano | Aceptado |
| [0073](0073-specialized-vs-multipotential.md) | **R54**: ¿especializar los nodos o hacerlos multipotenciales? Se mide con tres configuraciones (A por nicho, B todos-todo, C mixta) en seis metricas, con la **prediccion escrita antes de medir** y contrastada despues. Si B gana en todo, la especializacion no aporta | Aceptado |
| [0074](0074-hours-and-hardware-estimate.md) | **R55 y R56**: cada ticket declara horas (S/M/L) **antes** de abrirse y publica su desvio; la estimacion de hardware se publica al inicio de cada ronda y se revisa al final. Dos escenarios medidos: **4-6 meses** si R51 se respeta, **10-14** si se sigue dejando deuda | Aceptado |
| [0075](0075-remaining-tickets-v75.md) | Los **41 tickets que la ronda 75 no cierra**, agrupados en siete bloques con los **cinco campos** de R51 cada uno: por que no se cierra hoy, solucion concreta, coste en horas, condicion de desbloqueo y ticket siguiente. La deuda no desaparece: queda con fecha, coste y dueno | Aceptado |
| [0076](0076-release-v75.md) | **Release `v4.1.0`.** La capacidad cierra en **73,16 %** y el delta de la ronda es **+2,88**, sobre los +2,00 que exige R38; el criterio del [ADR 0075](0075-remaining-tickets-v75.md) §8 («≥ 72,28 % → `v4.1.0`») se escribió **antes** de medir. A mitad de ronda la decisión era `v4.0.5` y el análisis que la sostenía estimó el segundo transporte en **+0,0070** cuando aportó **+1,40**: el error está publicado. El release entra por la **disponibilidad**, no por la tesis, que sigue en −0,1605 | Aceptado |
> **Los números `0030`, `0038`, `0039` y `0041` no existen.** Los reservaron los prompts 51, 62, 63 y
> 64 y nunca se usaron. Este índice salta del `0037` al `0040` y del `0044` al `0045` a propósito: los
> huecos están declarados aquí para que nadie los busque ni los reutilice por error.
