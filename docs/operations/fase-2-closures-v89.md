# Acta de la fase 2 · Corrección mutua en vez de votación (T22–T40)

- **Ronda**: 89
- **Fase**: 2 de 6
- **Tickets**: 19 (T22–T40), todos `cerrado`
- **Estimado**: 16 h · **Real**: 11,5 h (−28 %)

## Lo que se hizo

Implementar la **quinta capacidad del intersticio**, la única que no existía, y medirla sobre
respuestas reales con **cero generaciones nuevas** (R124).

## Los artefactos, uno por uno

| ticket | estado | artefacto | qué es | est. h | real h | desvío |
| --- | --- | --- | --- | ---: | ---: | ---: |
| **T22** · el protocolo del verificador | `cerrado` | [`verificador-protocolo-v89.md`](verificador-protocolo-v89.md) | las tres condiciones, el alcance y las prohibiciones | 0,75 | 0,5 | −33 % |
| **T23** · verificador de matemáticas | `cerrado` | [`verificador_matematicas.py`](../../python/hecate/runtime/verificador_matematicas.py) | cuenta, rango y reparto, sin `eval` | 1,50 | 1,5 | 0 % |
| **T24** · verificador de razonamiento | `cerrado` | [`verificador_razonamiento.py`](../../python/hecate/runtime/verificador_razonamiento.py) | conclusión, contradicción, circularidad | 1,50 | 1,5 | 0 % |
| **T25** · la séptima estrategia | `cerrado` | [`agregacion.py`](../../python/hecate/runtime/agregacion.py) | `verificacion_cruzada` en la agregación | 1,50 | 0,75 | −50 % |
| **T26** · test del verificador | `cerrado` | [`test_verificador_v89.py`](../../tests/python/test_verificador_v89.py) | 4 acepta, 4 rechaza, 4 ambiguos | 1,25 | 1,0 | −20 % |
| **T27** · el control del oráculo | `cerrado` | [`test_verificador_v89.py`](../../tests/python/test_verificador_v89.py) | 0 lecturas de la referencia, probado a la inversa | 0,50 | 0,25 | −50 % |
| **T28** · el control de R95 | `cerrado` | [`test_verificador_v89.py`](../../tests/python/test_verificador_v89.py) | `celulas_usadas == 1` no compone | 0,50 | 0,25 | −50 % |
| **T29** · medir sobre respuestas reales | `cerrado` | [`verificacion-v89.json`](../../examples/verificacion-v89.json) | 100 tareas × 3 células, 0 generaciones | 0,75 | 1,0 | +33 % |
| **T30** · las tres políticas por categoría | `cerrado` | [`composicion-bancos-v89.json`](../../examples/composicion-bancos-v89.json) | selección, consenso y verificación | 0,75 | 0,5 | −33 % |
| **T31** · ¿adoptar el consenso por categoría? | `cerrado` | [`0169-consenso-por-categoria.md`](../adr/0169-consenso-por-categoria.md) | no: no gana en ninguna | 0,75 | 0,5 | −33 % |
| **T32** · contraste de P1 | `cerrado` | [`composicion-bancos-v89.json`](../../examples/composicion-bancos-v89.json) | Δ 0 contra el consenso | 0,75 | 0,5 | −33 % |
| **T33** · contraste de P2 | `cerrado` | [`eje-versatilidad-v89.json`](../../examples/eje-versatilidad-v89.json) | versatilidad 0,2 (1 de 5) | 0,75 | 0,5 | −33 % |
| **T34** · las tres ablaciones | `cerrado` | [`ablaciones-verificacion-v89.json`](../../examples/ablaciones-verificacion-v89.json) | la que decide degrada 0 → `fragil` | 1,25 | 1,5 | +20 % |
| **T35** · dos mitades disjuntas | `cerrado` | [`mitades-verificacion-v89.json`](../../examples/mitades-verificacion-v89.json) | el empate se reproduce | 0,75 | 0,5 | −33 % |
| **T36** · la coherencia con descartes | `cerrado` | [`verificacion-v89.md`](../benchmarks/verificacion-v89.md) | cambia el denominador: no vuelve | 0,75 | 0,5 | −33 % |
| **T37** · la corrección del verificador | `cerrado` | [`verificacion-v89.md`](../benchmarks/verificacion-v89.md) | 3 acepta componiendo, 3 correctas | 1,00 | 0,5 | −50 % |
| **T38** · la tabla de las dos columnas | `cerrado` | [`verificacion-v89.md`](../benchmarks/verificacion-v89.md) | 37 y 3, diferencia 34 | 0,75 | 0,5 | −33 % |
| **T39** · P1 y P2 no se cumplen | `cerrado` | [`0170-verificacion-adoptada.md`](../adr/0170-verificacion-adoptada.md) | el mecanismo entra, la afirmación no | 0,75 | 0,5 | −33 % |
| **T40** · consolidar la fase 2 | `cerrado` | [`fase-2-closures-v89.md`](fase-2-closures-v89.md) | acta, preflight, commit y push | 0,75 | 0,5 | −33 % |

## Las cifras de la fase

| medición | valor |
| --- | --- |
| tareas medidas | **100** × 3 células, respuestas reales |
| `seleccion` / `consenso_numerico` / `verificacion_cruzada` | **37 / 35 / 37** |
| `resueltas_totales` | **37** |
| **`resueltas_con_2_o_mas_celulas`** | **3** |
| diferencia (router, no tejido) | **34** |
| ablación `sin_verificador` | **37 → 37, degradación 0** |
| versatilidad | **0,2000** (1 de 5 categorías) |
| mitades A / B | 20/20 y 17/17 · **se reproduce** |
| generaciones nuevas | **0** |

## Los seis defectos que se encontraron ejecutando

Todos son del instrumento y todos dejaban la cifra **alta** o **a cero** por el motivo equivocado.

1. **`aserciones()` no devolvía el orden del texto.** Acumulaba recorriendo la tupla de marcadores, así
   que «el primer paso es 10 y el segundo es 20, por tanto 30» devolvía `["30","10","20"]` y
   `valor_final` contestaba **20**, un paso intermedio. El fallo estaba tapado porque ningún caso de
   prueba mezclaba dos marcadores de distinta prioridad.

2. **El comparador solo entendía referencias numéricas.** 60 de las 100 tareas tienen referencia de
   texto (`Paris`, `Socrates es mortal`), así que salían **cero resueltas en las tres políticas**: el
   artefacto publicaba un empate perfecto que era del comparador, no del método. Un instrumento que no
   sabe leer el caso deja el resultado a cero y **parece un hallazgo**.

3. **El reparto no se comprobaba si la cifra iba en letras.** El patrón pedía dígitos, así que «cinco
   cajas de treinta… el total es 100» **pasaba el control por no poder leerla**.

4. **La igualdad aritmética no contaba como conclusión.** `3 x 5 + 2 = 17` se descartaba por «no
   concluye», siendo la conclusión más explícita que hay.

5. **`se_contradice` no partía por conjunciones.** «todos los nodos responden **y** ninguna petición se
   pierde» era una sola frase con los dos cuantificadores, y el cruce salía no vacío **por
   construcción**: toda respuesta con un universal y un negativo en la misma oración se descartaba.
   Es un falso positivo que solo aparece en ese caso, y por eso no lo vio ningún test escrito antes.

6. **`se_contradice` comparaba palabras exactas.** «todos los **nodos** responden» contra «ningún
   **nodo** responde» —la contradicción más obvia que existe— **no se veía**. Se compara por raíz.

Y un séptimo, de criterio:

1. **El veredicto se calculaba con la ablación equivocada.** Usaba «alguna ablación degrada», y la de
   una sola célula siempre degrada poco (37 → 35) porque mide el **pool**. Eso declaraba `efecto_real`
   a un método que no hace nada. Ahora decide **solo** la ablación que quita el verificador, y el
   resultado es el honesto: **`fragil`**.

## Lo que se falsó, con su tabla

| predicción | criterio | medido | veredicto |
| --- | --- | --- | --- |
| **P1** verificación ≥ consenso + 0,05 en matemáticas | Δ < +0,02 → no hay efecto | **18 vs 18 → Δ 0** | **falsada** |
| **P2** versatilidad 0,0000 → 0,5000 | sigue en 0 → hace falta mejor pool | **0,2 (1 de 5)** | **no cumplida** |

**P1 falsada con Δ 0, no negativo.** El método no empeora: no mejora. Es la diferencia con la ronda 88,
que concluyó «el cuello no está en cómo se agrega» contra su propia tabla. Ahora la tabla dice algo
distinto y más útil: **verificar tampoco basta con este pool**, y el cuello se mueve en vez de cerrarse.

## La decisión, en una línea

**Se adopta el mecanismo y no la afirmación.** El código queda, con su control de oráculo y su control
de R95 probados a la inversa; lo que no se declara es que mejore la resolución, porque la ablación que
decide dice que no.

## Lo que la ronda 90 hereda

Un pool donde **dos células afirmen el mismo tipo de resultado**. Hoy en 97 de 100 tareas
`celulas_contrastadas == 1`: no es que el método falle, es que no hay con qué contrastar. Eso es fase 3
—el pool medido por célula— y **no se compra hardware** (R41).

## Verificación

```bash
.venv/Scripts/python.exe scripts/check-fase.py 2
.venv/Scripts/python.exe scripts/check-constancia.py --orden
.venv/Scripts/python.exe scripts/check-rules.py --solo-verificacion-celulas
.venv/Scripts/python.exe -m pytest tests/python/test_verificador_v89.py -q
bash scripts/preflight.sh
```
