# Las reglas de la ronda 95, con su comprobación

> **T4 del prompt 95.** El §3 del prompt enumera las reglas una por una; este documento
> contrasta esa lista con el árbol y **añade las que el prompt omite**, que es lo que el
> ticket pide. La lista canónica vive en `scripts/check-rules.py`, que es el paso 23 de
> `verify.sh`.

## 1 · El inventario

| qué | cuántas |
| --- | ---: |
| números de regla distintos en el árbol | **127** |
| con etiqueta `regla N · título` | **123** |
| ejecuciones `regla_con_hueco` en `verify.sh` | **44** |
| enumeradas en el §3 del prompt 95 | **120** |
| **de esas, con control en la puerta** | **108** |
| **de esas, sin control en la puerta** | **12** |
| **omitidas por el prompt** | **21** |
| nuevas de esta ronda (R163-R166) | **4** |

**Hallazgo del T4, y no es cosmético:** de las reglas que el prompt enumera,
**12 no las ejecuta la puerta** y solo las citan ADRs u otros
R145 prohíbe («una regla que no gobierna se ejecuta o se retira»). Son:
**R12, R15, R36, R42, R99, R100, R101, R102, R103, R104, R108, R109**. Quedan como deuda con dueño en el
traspaso (fase 7), **no se arreglan en esta fase**: arreglarlas es escribir **12** comprobaciones y esta ronda tiene un presupuesto de generación, no de ingeniería de controles.

**El número que tiene que subir cuando se añade una regla es el de comprobaciones que
imprime `check-rules.py`, no el de números distintos.** T7 lo comprueba rompiendo el
contador a propósito: es la trampa del traspaso de la ronda 94, donde una bandera
duplicada hizo que la regla nueva **no se ejecutara** y el recuento no subiera.

## 2 · Las que el prompt enumera

| regla | título en el árbol | dónde se ejecuta | en el §3 del prompt |
| ---: | --- | --- | :---: |
| **R0** | el objetivo a fuego | registro | sí |
| **R1** | cero stubs | registro | sí |
| **R2** | cero CI en la nube | registro | sí |
| **R3** | A/B intercalado | registro | sí |
| **R12** | *(sin etiqueta en el registro)* | **sin_control_mecanico** | sí |
| **R14** | *(sin etiqueta en el registro)* | puerta | sí |
| **R15** | *(sin etiqueta en el registro)* | **sin_control_mecanico** | sí |
| **R21** | *(sin etiqueta en el registro)* | puerta | sí |
| **R36** | *(sin etiqueta en el registro)* | **sin_control_mecanico** | sí |
| **R41** | *(sin etiqueta en el registro)* | puerta | sí |
| **R42** | *(sin etiqueta en el registro)* | **sin_control_mecanico** | sí |
| **R44** | *(sin etiqueta en el registro)* | puerta | sí |
| **R46** | umbral imposible renegociado | registro | sí |
| **R47** | calentamiento obligatorio | registro | sí |
| **R48** | A/B en el arnes | registro | sí |
| **R49** | la metrica no inventa repartos | registro | sí |
| **R50** | la ronda cierra al 85 % | registro | sí |
| **R55** | horas declaradas por ticket | registro | sí |
| **R56** | estimacion de hardware revisada | registro | sí |
| **R57** | banco compuesto | registro | sí |
| **R58** | la tesis falsada no se re-mide | registro | sí |
| **R59** | veredicto si o no | registro | sí |
| **R60** | estimaciones con fuente | registro | sí |
| **R61** | roles heterogeneos medidos | registro | sí |
| **R62** | doble naturaleza intersticio+suma | registro | sí |
| **R63** | dos bandas declaradas | registro | sí |
| **R64** | matriz A/B/C/D | registro | sí |
| **R65** | paper con las ocho secciones | registro | sí |
| **R66** | banda 0,70 por causa | registro | sí |
| **R67** | el banco compuesto en la capacidad | registro | sí |
| **R68** | validacion independiente | registro | sí |
| **R69** | composicion por paso | registro | sí |
| **R70** | instrumento de latencia | registro | sí |
| **R71** | especialistas con criterio | registro | sí |
| **R72** | construccion ciega | registro | sí |
| **R73** | potencia declarada | registro | sí |
| **R74** | genealogia de bancos | registro | sí |
| **R75** | veredicto sin cuarto escenario | registro | sí |
| **R76** | pool con especialistas | registro | sí |
| **R82** | superioridad por construccion | registro | sí |
| **R83** | bus cableado en el camino | registro | sí |
| **R84** | juez multi-componente | registro | sí |
| **R85** | dos Specialist activos | registro | sí |
| **R86** | capacidad con arquitectura | registro | sí |
| **R87** | veredicto es cuanto | registro | sí |
| **R88** | ejes en la formula | registro | sí |
| **R89** | ruta pedida vs artefacto | registro | sí |
| **R90** | R38 reformulada | registro | sí |
| **R91** | T29 | registro | sí |
| **R92** | control negativo por eje | registro | sí |
| **R93** | coherencia con supervivientes | registro | sí |
| **R94** | Specialist con modelo distinto | registro | sí |
| **R95** | agregacion que compone | registro | sí |
| **R96** | juez de correccion | registro | sí |
| **R97** | diagnostico antes de atacar | registro | sí |
| **R98** | errata publicada | registro | sí |
| **R99** | *(sin etiqueta en el registro)* | **sin_control_mecanico** | sí |
| **R100** | *(sin etiqueta en el registro)* | **sin_control_mecanico** | sí |
| **R101** | *(sin etiqueta en el registro)* | **sin_control_mecanico** | sí |
| **R102** | *(sin etiqueta en el registro)* | **sin_control_mecanico** | sí |
| **R103** | *(sin etiqueta en el registro)* | **sin_control_mecanico** | sí |
| **R104** | *(sin etiqueta en el registro)* | **sin_control_mecanico** | sí |
| **R105** | sintesis por tipo | registro | sí |
| **R106** | la ablacion decide | registro | sí |
| **R107** | efecto en los dos bancos | registro | sí |
| **R108** | *(sin etiqueta en el registro)* | **sin_control_mecanico** | sí |
| **R109** | *(sin etiqueta en el registro)* | **sin_control_mecanico** | sí |
| **R110** | *(sin etiqueta en el registro)* | puerta | sí |
| **R111** | el juez lee la respuesta final | registro | sí |
| **R112** | composicion por pasos | registro | sí |
| **R113** | proyeccion verificada | registro | sí |
| **R114** | banco de creatividad | registro | sí |
| **R115** | ganancia por categoria | registro | sí |
| **R116** | banco componible | registro | sí |
| **R117** | composicion desde el banco | registro | sí |
| **R118** | capacidad re-medida | registro | sí |
| **R119** | creatividad medible | registro | sí |
| **R120** | juez auditado | registro | sí |
| **R121** | la formula respeta el control | registro | sí |
| **R122** | la puerta corre en un worktree | registro | sí |
| **R123** | un concepto, una cifra | registro | sí |
| **R124** | presupuesto de generacion | registro | sí |
| **R125** | etiqueta humana | registro | sí |
| **R126** | resolucion de los ejes | registro | sí |
| **R127** | cadencia de push | registro | sí |
| **R128** | un commit por fase | registro | sí |
| **R129** | libro de obra | registro | sí |
| **R130** | traspaso probado | registro | sí |
| **R131** | orden de fases | registro | sí |
| **R132** | techo de tickets | registro | sí |
| **R133** | condicion derivada | registro | sí |
| **R134** | cuello con tabla | registro | sí |
| **R135** | tablero por producto | registro | sí |
| **R136** | fuente vigente | registro | sí |
| **R137** | antiguedad de la fuente | registro | sí |
| **R138** | instrumento declarado | registro | sí |
| **R139** | latencia con rango | registro | sí |
| **R140** | consulta adaptativa | registro | sí |
| **R141** | decision de hardware | registro | sí |
| **R142** | instrumento del producto | registro | sí |
| **R143** | verbosidad con nota | registro | sí |
| **R144** | eje no invertido | registro | sí |
| **R145** | reglas que gobiernan | registro | sí |
| **R146** | curva calidad/tokens | registro | sí |
| **R147** | techo recalculado | registro | sí |
| **R148** | hardware recalculado | registro | sí |
| **R149** | contrato unico | registro | sí |
| **R150** | palanca cableada | registro | sí |
| **R151** | adopcion demostrada | registro | sí |
| **R152** | contrato coherente | registro | sí |
| **R153** | throughput con latencia | registro | sí |
| **R154** | contrato de tres parametros | registro | sí |
| **R155** | meta con unidad | registro | sí |
| **R156** | brazo no truncado | registro | sí |
| **R157** | presupuesto repartido | registro | sí |
| **R158** | conclusion reabierta | registro | sí |
| **R159** | la formula lee la ronda vigente | registro | sí |
| **R160** | la funcion depende de sus argumentos | registro | sí |
| **R161** | una sola cifra en el canonico | registro | sí |
| **R162** | condicion con rampa medida | registro | sí |

## 3 · Las que el prompt omite, y que este documento añade

**Ninguna se ha añadido al prompt: se añaden aquí**, que es lo que el T4 manda. Cada una
tiene su comprobación en el registro o su hueco declarado en `verify.sh`; una regla sin
comprobación no se añade (sería un control que existe y no gobierna).

| regla | título en el árbol | por qué importa en esta ronda |
| ---: | --- | --- |
| **R4** | commit y push | commit atómico por ticket: la cadencia de R127/R128 lo presupone |
| **R5** | arbol limpio | árbol limpio antes de codificar: es la primera comprobación del §11 |
| **R6** | la NCM no se toca | la NCM no se toca como compresor, y esta ronda no la toca |
| **R7** | organismo, no orquestador | ningún router nuevo: el organismo es el producto |
| **R8** | activacion, no envio | activación, no envío: la pregunta de cada ticket |
| **R9** | flaky se arregla | un test flaky se arregla, no se marca |
| **R10** | hardware bloqueado | hardware bloqueado se documenta, no se simula: nodos y ARM64 |
| **R11** | porcentaje con evidencia | si una métrica baja, se publica la bajada: es lo que hizo la ronda 94 |
| **R29** | cero tickets huerfanos | cero huérfanos: `audit-tickets.py` |
| **R38** | *(sin etiqueta en el registro)* | capacidad ≥ 68,92 + 2,00 o no hay minor: 70,92 |
| **R51** | cada ticket se cierra | los tres estados de cierre, con su tabla o sus cinco campos |
| **R52** | la tesis se mide con Pareto | Pareto como instrumento de la tesis |
| **R53** | el perfil usa el mismo instrumento | el perfil usa el mismo instrumento |
| **R54** | especializado vs multipotencial medido | la especialización se mide, no se declara |
| **R77** | comunicacion entre celulas | el eje de capacidad tiene su control |
| **R78** | cuatro ejes | cuatro ejes, no uno |
| **R79** | cobertura por coste | el tejido contra la mejor célula, por categoría |
| **R80** | coherencia medida | el denominador del cociente, declarado |
| **R81** | versatilidad medida | la resolución del eje, declarada |
| **R163** | la cola de latencia se publica | comprobación del registro |
| **R165** | la formula efectiva viaja con la cifra | comprobación del registro |

## 4 · Las cuatro nuevas (R163-R166)

| regla | qué obliga | comprobación |
| ---: | --- | --- |
| **R163** | la latencia publica `p50` **y** `p95` por categoría; la cola
 que el ítem no cobra se publica igual | `check-rules.py --solo-item-con-cola` |
| **R164** | una palanca medida en un subconjunto no se cablea sin el **neto del banco entero** y su signo; `neto ≤ 0` bloquea | `check-rules.py --solo-neto-del-banco` |
| **R165** | la nota publica la **fórmula efectiva**, el componente ausente y el peso repartido; los pesos suman 1,00 | `check-rules.py --solo-formula-efectiva` |
| **R166** | el presupuesto declarado se ejecuta o se devuelve; si `ejecutado / declarado < 0,90`, el cierre por presupuesto es rojo | `check-rules.py --solo-presupuesto-ejecutado` |

**Las cuatro, con su comprobación que sabe fallar** (R1, y la lección de la ronda 87: un
control que no se ha visto fallar no es un control). Se demuestran en rojo en T7 y T19
del prompt.

## 5 · El recuento, y el aviso

El árbol tiene **127** números de regla distintos y **123**
etiquetas; `verify.sh` ejecuta **44** comprobaciones por `regla_con_hueco` y
las literales. **El número de comprobaciones es el que manda**, y es el que T7 rompe.

**Aviso heredado de la ronda 94:** una bandera de `regla_con_hueco` **duplicada** hace
que solo se ejecute una de las dos reglas y que el recuento **no suba**. Si al añadir
el número no se mueve, la bandera está colisionando; se renombra.
