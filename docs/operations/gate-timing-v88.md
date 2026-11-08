# Coste de la puerta, paso a paso

> Ronda 88, T17. Generado desde un log real con `python scripts/tabulate-gate.py`.
>
> **Este fichero no se escribe a mano.** La tabla sale de una corrida con `VERIFY_HOOK=1`, que es lo
> que enciende el cronómetro de cada paso en `scripts/verify.sh`. Si se escribe a mano, se puede
> inventar; si se regenera, no. La primera versión de este documento se tecleó, y nueve de cada diez
> filas decían otra cosa que el log: por eso ahora la tabla se copia tal cual.

## Cómo se regenera

```bash
SKIP_RUST=1 VERIFY_HOOK=1 bash scripts/verify.sh > /c/tmp/gate.log 2>&1
python scripts/tabulate-gate.py C:/tmp/gate.log --out /c/tmp/tabla.md
```

`--out` escribe **el fichero desde Python, en UTF-8**. Con redirección de la shell (`>`) el `·` se
guarda como `0xb7` en la página de códigos de la consola y el artefacto no se puede releer.

El log es **mixto**: `verify.sh` imprime UTF-8 y `pytest` vuelca texto en la página de códigos de
Windows por el mismo tubo. `tabulate-gate.py` decide la codificación **línea a línea**; decidirla por
fichero hacía que `✔` se leyera `âœ"` y la tabla saliera sin columna de veredicto, en silencio.

## El resumen de la corrida

| | valor |
| --- | ---: |
| pasos declarados | **100** (`SKIP_RUST=1`: solo plano de datos) |
| pasos medidos | **100** |
| suma de los medidos | **249,9 s** |
| el más caro | **125,3 s** (paso 4, `pytest`) |

Un solo paso no tiene número, y se dice cuál: el **22** termina por la rama que no imprime
cronómetro. No es un hueco de la tabla; es que ese paso no se midió en esta corrida.

## Los cinco más caros

| paso | qué comprueba | s |
| ---: | --- | ---: |
| 4 | `pytest` · suite del plano de datos | **125,3** |
| 3 | `mypy` · tipado estático | **49,3** |
| 15 | documentación · README y docs | 4,9 |
| 21 | capacidad · el documento coincide con el cálculo | 4,8 |
| 20 | inventario · cero tickets huérfanos | 4,3 |

**Tres cuartas partes del tiempo son dos pasos**, los dos del plano de datos. Ninguno de los 95
restantes llega a 5 s. Por eso `HECATE_JOBS` no cambia gran cosa —`pytest` no baja del fichero más
lento, que son 754 s— y por eso el preflight de 10,5 s cubre lo que de verdad se rompe al escribir.

## La tabla completa, tal cual salió del log

<!-- generado por scripts/tabulate-gate.py · no editar a mano -->

| paso | qué comprueba | ms | veredicto |
| ---: | --- | ---: | --- |
| 1 | ruff check · lint del plano de datos | 455 | sin avisos de lint |
| 2 | ruff format --check · formato de Python | 427 | formato consistente |
| 3 | mypy · tipado estático de src/hecate | 49.330 | tipado correcto (modo estricto) |
| 4 | pytest · suite del plano de datos (mínimo 70 %) | 125.275 | tests en verde y cobertura suficiente |
| 5 | contrato Protobuf · stubs de Python alineados con proto/ | 1.551 | los stubs generados coinciden con proto/hecate/mesh/v1/dataplane.proto |
| 6 | paridad de cuantización · el fixture coincide con el algoritmo de Python | 4.108 | el fixture de paridad de cuantización está al día |
| 7 | paridad de aceleración · el fixture coincide con el ADR 0001 | 3.887 | el fixture de paridad de aceleración está al día |
| 8 | versión · Cargo.toml como fuente única | 406 | versión alineada entre Rust, Python, CHANGELOG y CITATION |
| 9 | andamiaje · política, visibilidad y recetas | 3.547 | andamiaje completo |
| 10 | métricas · las cifras publicadas coinciden con el recuento | 641 | cifras alineadas en STATUS, README, CITATION, CHANGELOG y roadmap |
| 11 | git · sin stashes ni cambios invisibles | 510 | sin stashes pendientes |
| 12 | laboratorio Docker · coherencia estática (no se ejecuta) | 521 | laboratorio Docker coherente |
| 13 | router · la política de reparto no resta | 913 | la política no resta respecto de la mejor célula |
| 14 | bar oficial · el juez activo no puede perder contra la constante | 1.657 | el juez activo bate al ciego y la referencia cuesta menos de 1 punto |
| 15 | documentación · README y docs | 4.864 | documentación completa |
| 16 | release · las cifras declaran su procedencia | 593 | cifras con procedencia e índice de ADR completo |
| 17 | progreso real · el documento coincide con el cálculo | 938 | progreso 36.56 % (documento 36.56 %, tolerancia 2) |
| 18 | reglas · ADR 0040, cero stubs y puertas que no se erosionan | 843 | las once reglas del ADR 0040 en verde |
| 19 | backlog · quince abiertos como máximo, con dueño y fecha | 452 | el backlog cabe, y cada abierto declara dueno, fecha y criterios |
| 20 | inventario · cero tickets huerfanos, cada uno con su evidencia | 4.307 | ningun ticket huerfano y todos los verificadores pasan |
| 21 | capacidad · el documento coincide con el calculo de la Regla 33 | 4.798 | capacidad 68.92 % (documento 68.92 %, tolerancia 0.05, control negativo ok) |
| 22 | capacidad · sube al menos dos puntos frente al release anterior (R38) | — | la capacidad NO sube lo que la Regla 38 exige: sin leer |
| 23 | latencia · seis numeros, cinco capas y overhead que cuadra (R39 y R44) | 354 | seis numeros, cinco capas y overhead coherente |
| 24 | inteligencia · tres puntos con sus cuatro componentes (R40) | 371 | I(1), I(2) e I(3) con sus cuatro componentes y los pesos sumando 1 |
| 25 | casuisticas · veinte escenarios, ninguno medido en rojo (R43) | 329 | veinte escenarios, cada uno con su procedencia declarada |
| 26 | integridad · ningun umbral imposible se ignora (R46) | 395 | cada umbral imposible tiene su fila en el ADR con cifra nueva |
| 27 | integridad · los medidores calientan antes de contar (R47) | 407 | los cinco medidores declaran calentamiento y el registro lo dice |
| 28 | integridad · el A/B se intercala por mejora (R48) | 381 | los dos arneses miden la base junto a cada palanca |
| 29 | integridad · la metrica no reparte un resto (R49) | 396 | las cinco capas declaran su procedencia y ninguna es un resto |
| 30 | integridad · la ronda anterior cerro al 85 % o esta se declara de estabilizacion (R50) | 453 | el cierre de ronda esta declarado y se respeta |
| 31 | integridad · las cinco reglas anteriores saben fallar (control negativo) | 1.756 | cinco de cinco saben fallar |
| 32 | cierre · cada ticket del prompt esta cerrado, falsado o con ADR (R51) | 357 | 0 tickets en estado prohibido; las propuestas tienen ADR con los cinco campos |
| 33 | pareto · la tesis se mide con frontera, no con dominancia (R52) | 383 | el informe habla de frontera, no de dominancia |
| 34 | perfil · el perfil usa el mismo juez, latencia y sin fuga (R53) | 360 | perfil y evaluacion con el mismo instrumento |
| 35 | especializacion · especializado vs multipotencial, medido (R54) | 348 | las seis dimensiones con su ganador declarado |
| 36 | horas · cada ticket ejecutado declara estimado, real y desvio (R55) | 360 | estimado, real y desvio por ticket ejecutado |
| 37 | estimacion · el hardware tiene fecha y se revisa cada ronda (R56) | 396 | la estimacion de hardware declara ronda, semanas y fecha |
| 38 | objetivo · celulas autonomas, roles heterogeneos y emergencia (R0) | 313 | el ADR 0077 declara autonomia, heterogeneidad y emergencia |
| 39 | colectiva · el banco compuesto exige mas de una celula (R57) | 388 | el banco compuesto tiene tareas que ninguna celula sola resuelve |
| 40 | remedicion · la tesis falsada no se vuelve a medir (R58) | 393 | la tesis falsada no se ha re-medido |
| 41 | veredicto · la inteligencia colectiva se publica como si o como no (R59) | 342 | el veredicto es si o no, sin salidas intermedias |
| 42 | roles · especialista, multipotencial e hibrido, medidos (R61) | 332 | las tres configuraciones se miden y el ganador por dimension esta declarado |
| 43 | estimaciones · la fuente de cada cifra es un comando (R60) | 331 | cada estimacion declara un script como fuente |
| 44 | tejido · cada dimension separa intersticio de suma (R62) | 358 | las cinco dimensiones con su aportacion de intersticio y de suma |
| 45 | tejido · las dos bandas, la 0,60 y la 0,70 (R63) | 367 | banda 0,60 y banda 0,70 con su cifra y su interpretacion |
| 46 | roles · la matriz A/B/C/D completa (R64) | 369 | A, B, C y el control D medidos, con ganador por dimension |
| 47 | paper · las ocho secciones con referencias verificables (R65) | 456 | borrador completo, con el resultado negativo publicado |
| 48 | tejido · la banda 0,70 se ataca por causa (R66) | 377 | banco, pool y coordinacion: tres hipotesis con resultado |
| 49 | capacidad · el banco compuesto entra en la formula (R67) | 401 | peso 0,04, suma 1,0000 y delta de definicion publicado |
| 50 | tejido · el banco de validacion es independiente (R68) | 369 | dos bancos, cero tareas compartidas y las dos cifras con su p |
| 51 | tejido · la composicion es por paso (R69) | 382 | P1 a P4 implementadas, A/B publicado y la adoptada con criterio |
| 52 | latencia · el instrumento tiene resolucion (R70) | 350 | piso de ruido con rango y techo de resolucion declarado |
| 53 | roles · un especialista entra con criterio (R71) | 352 | score, p y tokens: las tres, o el analisis del pool publicado |
| 54 | bancos · la construccion es ciega y esta sellada (R72) | 422 | dos bancos ciegos, sha256 verificado y cero tareas de origen reutilizadas |
| 55 | bancos · la potencia se declaro antes de construir (R73) | 482 | N, tasa asumida, potencia y lo que el banco no puede descartar |
| 56 | bancos · la genealogia esta documentada (R74) | 528 | cada banco con su fuente, su fecha y lo que se sabia al construirlo |
| 57 | tesis · el veredicto es real, fragil o artefacto (R75) | 432 | un veredicto, dos cifras y ningun cuarto escenario |
| 58 | roles · la matriz exige dos especialistas (R76) | 357 | conteo de especialistas y, si no llega a 2, el motivo publicado |
| 59 | tejido · las cinco capas de comunicacion existen y se miden (R77) | 430 | cinco capas con su latencia medida y el entorno declarado |
| 60 | tejido · se miden los cuatro ejes y no uno (R78) | 424 | capacidad, cobertura, coherencia y versatilidad con cifra |
| 61 | tejido · la cobertura se mide por unidad de computo (R79) | 395 | cobertura por computo total y el requisito de cinco muestras |
| 62 | tejido · la coherencia se mide y tiene umbrales (R80) | 382 | utilizado/disponible con los dos umbrales publicados |
| 63 | tejido · la versatilidad se mide en categorias y formatos (R81) | 476 | categorias y formatos con el umbral de categoria cubierta |
| 64 | tesis · la superioridad es por construccion y se mide su manifestacion (R82) | 525 | suma + intersticio, nivel por eje, cuello y plan de la ronda siguiente |
| 65 | tejido · el bus corre en el camino de la peticion (R83) | 464 | cellbus dentro de ingress.rs, test HTTP real y A/B con HECATE_BUS=0 |
| 66 | juez · distingue acuerdo de correccion (R84) | 361 | tres componentes con pesos declarados y desglose publicado |
| 67 | pool · dos Specialist con nichos distintos (R85) | 394 | dos Specialist, dos nichos, medidos con R71 |
| 68 | capacidad · medida con la arquitectura completa (R86) | 352 | bus cableado, juez de tres componentes y dos Specialist junto a la cifra |
| 69 | veredicto · es cuanto, no si (R87) | 393 | cuatro ejes con cifra, nivel y cuello; ningun veredicto global |
| 70 | capacidad · los cuatro ejes pesan en la formula (R88) | 399 | 4 ejes con 0,15 · 25 pesos que suman 1,00 · cada artefacto reproducible desde sus valores |
| 71 | artefacto · la ruta pedida y lo entregado son dos campos (R89) | 421 | cada ticket con su ruta pedida; ninguna consolidacion sin ADR |
| 72 | R38 · la capacidad se compara contra el release donde cambio (R90) | 537 | delta con su release de referencia, su veredicto y la version que emite |
| 73 | bancos ciegos · dos, de fuentes distintas, sellados antes de medir (R91) | 360 | dos bancos con sello sha256 y fuentes distintas |
| 74 | control negativo · uno por eje, y puede tumbar el eje (R92) | 365 | cuatro ejes con su barajado y su desenlace declarado |
| 75 | coherencia · cuenta supervivientes y su suelo es cero (R93) | 348 | supervivientes / consultadas · suelo 0 · la seleccion da 1/3 y la ablacion lo demuestra |
| 76 | pool · cada Specialist aporta modelo y nicho unicos (R94) | 367 | especialistas con modelo distinto, nicho distinto y nota medida |
| 77 | agregacion · compone o se declara seleccion, con la cifra al lado (R95) | 361 | supervivientes, cobertura y tokens publicados; lo no medido va como propuesta |
| 78 | juez · verifica el hecho y declara cuando no puede (R96) | 355 | cuatro vias, fallback declarado y porcentaje verificado frente al 30 por ciento |
| 79 | bug raiz · se diagnostica antes de tocar pool o juez (R97) | 443 | causa raiz con cifra y bugs falsados declarados antes de tocar nada |
| 80 | errata · la cifra retractada se sustituye y queda publicada (R98) | 525 | cifra retractada, codigo citado y el informe afectado apunta a la errata |
| 81 | sintesis por tipo · compone solo donde la respuesta tiene partes (R105) | 3.935 | la lista de tipos indivisibles vive en el modulo y los indivisibles no se mueven |
| 82 | ablacion · quitar la sintesis tiene que quitar el efecto (R106) | 348 | la declarada supera a la ablacion y la restriccion no la alcanza |
| 83 | dos bancos · el efecto no vive en uno solo (R107) | 404 | delta positivo en los dos bancos ciegos |
| 84 | juez · lee la respuesta final, no el ultimo numero (R111) | 3.980 | deteccion por encima del 80 por ciento, con regresiones y falsos positivos publicados |
| 85 | composicion por pasos · cinco categorias medidas con veredicto (R112) | 417 | las cinco categorias medidas y su veredicto declarado |
| 86 | proyeccion · la cifra de la ronda 85 se verifica contra su causa (R113) | 363 | numerador recableado, denominador intacto y desvio explicado |
| 87 | banco de creatividad · veinte tareas componibles y selladas (R114) | 436 | veinte tareas con tres piezas obligatorias y sello previo a la medicion |
| 88 | ganancia por categoria · el total solo no distingue ganar de intercambiar (R115) | 425 | ganancia total y por categoria, con el criterio declarado cumplido o no |
| 89 | bancos componibles · ninguna pieza sola resuelve la tarea (R116) | 570 | dos bancos sellados, 3 piezas por tarea, 0 no componibles al re-auditar |
| 90 | composicion desde el banco · las piezas no se adivinan (R117) | 395 | piezas con paso/texto/referencia/keywords y fuente_de_piezas=banco |
| 91 | capacidad re-medida · mismo juez, mismos parametros congelados (R118) | 412 | ejes re-medidos con el juez corregido y el artefacto v82 conservado |
| 92 | creatividad medible · el sello se recalcula, no se cree (R119) | 400 | sello f5801659 recalculado igual y declaracion de medicion explicita |
| 93 | juez auditado · el acierto numerico no es correccion (R120) | 467 | auditoria externa declarada con su hueco y el limite del acierto numerico escrito |
| 94 | la formula respeta el control · un eje retirado no aporta (R121) | 398 | lee el flag, coherencia retirada con estado 0 y capacidad por debajo de 70.47 |
| 95 | la puerta corre en un worktree · el commit, no el arbol movil (R122) | 543 | gate-worktree.sh con worktree, reset --hard, PYTHON y autoprueba |
| 96 | un concepto, una cifra · el artefacto superado se marca y no se lee (R123) | 419 | cobertura con un solo artefacto vigente y el superado marcado con destino existente |
| 97 | presupuesto de generacion · declarado con numeros y por debajo de 500 (R124) | 398 | presupuesto declarado con generaciones, celulas, estimado y real |
| 98 | etiqueta humana · la hoja ciega no lleva la nota del juez (R125) | 434 | hoja ciega con 21 respuestas, semilla declarada y sin nota del juez |
| 99 | resolucion de los ejes · no se afirma nada por debajo del paso minimo (R126) | 441 | resolucion declarada por eje y la suma comparada con el umbral de R38 |
| 100 | cadencia de push · preflight por commit y push por fase (R127) | 419 | falta el preflight, o el documento de cadencia, o la prohibicion de HECATE_FAST en el push |

## Lo que esta tabla no dice

- **No dice si la puerta es rápida**: dice cuánto costó *esta* corrida en *esta* máquina, con
  `SKIP_RUST=1`. El plano de control añade los pasos de Rust, que aquí no se ejecutaron.
- **No dice nada de la latencia del sistema.** Los cronómetros son de la puerta, no del producto.
  La Δ mínima detectable de `ttft` (30,4 ms, ADR 0097) es otra medida y no se toca aquí.
- **No autoriza a optimizar por el orden de la tabla.** El paso 4 tarda porque ejecuta 878 tests;
  recortarlo es recortar la comprobación, y R9 prohíbe saltarse un test para ir más rápido.
