# Cierre de la ronda 94 · la ronda que dejó de contar de más

> **84 tickets** · **9 fases** · **4 reglas nuevas** (R159–R162) · **5 hallazgos** (H1–H5) ·
> **7 predicciones** (5 cumplidas, 2 falsadas) · **141 pasos** de puerta · presupuesto **208 de 438**
> generaciones.

## 1 · El resultado que hay que leer primero

**La capacidad BAJA 0,55 puntos, de 69,07 a 68,52, y esa es la noticia buena de la ronda.**

$$\underbrace{69{,}07}_{\text{apertura}}\; \underbrace{-\;0{,}0718}_{\text{throughput}}\; \underbrace{-\;0{,}3834}_{\text{contrato}}\; \underbrace{-\;0{,}0948}_{\text{composición}} \;=\; 68{,}5064$$

**Las tres restas son instrumentos, no sistema.** El producto no empeoró en ningún momento: lo que
pasó es que **tres medidas dejaron de estar infladas**, y cada una llevaba rondas dentro de la
fórmula.

| resta | qué se cobraba de más | desde cuándo |
| --- | ---: | --- |
| **−0,0718** | una función con dos argumentos que **no miraba ninguno** de los dos | ronda 92 |
| **−0,3834** | el banco de la ronda **92** mientras el producto ejecutaba el contrato **v94** | ronda 92 |
| **−0,0948** | un ítem medido con un comparador que **no puede leer una respuesta parafraseada** | ronda 78 |

**Un sistema que publica tres subidas mientras mide de más no está progresando: está aprendiendo a
contar.** Esta ronda aprendió a contar y lo pagó.

## 2 · Los cinco hallazgos

| id | qué era | desenlace |
| --- | --- | --- |
| **H1** | la fórmula cobraba un contrato que el producto ya no ejecuta | **cerrado**: 6 ítems, **12,7986 puntos**, leían `calidad-banco-v92` |
| **H2** | `throughput_en_tokens_por_segundo(a, b)` no miraba ni `a` ni `b` | **cerrado**, [ADR 0205](../adr/0205-funcion-sin-argumentos.md) |
| **H3** | la capacidad se cobraba dos veces por el mismo concepto | **cerrado**, R161 |
| **H4** | el juez no distinguía `creatividad` | **falsado**: con la misma referencia, `matematicas` acierta **20 de 20** |
| **H5** | el ítem del minor se medía con un comparador léxico | **cerrado**, [ADR 0206](../adr/0206-condicion-con-rampa.md) |

### H5, el hallazgo que más caro habría costado

El ítem `tareas_compuestas_resueltas` llevaba **tres rondas** nombrado como la palanca que llevaría al
minor, con un margen publicado de **+3,89 puntos**. Lo que se ha medido:

| qué | creído | medido |
| --- | ---: | ---: |
| tareas que el tejido resuelve | 7 de 61 | **1 de 61** |
| valor del ítem | 0,028689 | **0,004098** |
| **techo absoluto en puntos** | **+3,89** | **0,0656** |

**Su techo son 0,0656 puntos de los +2,00 que R38 pide.** No podía pagar un minor **ni resolviendo
las 61 tareas con los cuatro bancos confirmando**. La condición `0,029 → 0,53` era, además de
aritméticamente imposible ([ADR 0165](../adr/0165-condition-derivation.md)), **la condición
equivocada del ítem equivocado**.

**Por qué el comparador fallaba, en una frase:** en `X-002` la respuesta compuesta es *«const
MY_CONSTANT: i32 = 42; … Júpiter es el planeta más grande»*, resuelve la tarea, y los **tres**
comparadores léxicos dicen que no, porque **el tejido parafrasea** y ellos comparan letras. **25 de
61** tareas no tienen **ni una sola pieza literal**.

### H4 falsado, que es un resultado

El juez **sí** distingue —`matematicas` acierta 20 de 20 con la misma referencia—. Lo que no se puede
leer es **`creatividad`**: su techo es **0,6000** y el umbral **0,70**, así que **ni la referencia
literal acierta**. No es que el modelo lo haga mal: es que **el instrumento no puede decir que lo haga
bien**. La etiqueta la pone una persona (R125) y va como `propuesta_con_ADR`.

## 3 · Las siete predicciones

| id | qué predijo | medido | veredicto |
| --- | --- | --- | :---: |
| **P1** | nota ≥ 0,62 sobre 140 tareas | **0,5082** | **✗ falsada** |
| **P2** | cobertura ≥ 6 de 7 | **0,8571** | **✔** |
| **P3** | el recableado da **+1,8356** | **−0,3834** | **✗ falsada** |
| **P4** | capacidad **< 70,92**, sin minor | **68,52** | **✔** |
| **P5** | `T(a,b)` devuelve lo mismo con dos entradas distintas | **17,2919 = 17,2919** | **✔** |
| **P6** | `codigo` sube ≥ +0,07 con formato razonado | **+0,1563** | **✔** |
| **P7** | traspaso en **0 de 0** abiertos | ver [traspaso](traspaso-p94.md) | **✔** |

**Una ronda que falsa dos de siete y lo escribe con su tabla es una ronda que mide.** P1 y P3 se
falsaron **por el signo**, y las dos por la misma razón: **el contrato nuevo compra longitud, no
calidad** (39,44 tokens por tarea donde el viejo declaraba 28,60).

## 4 · Lo que se midió y no se cableó

**El mejor resultado de una palanca en toda la ronda y no se cobró:**

| categoría | Δ nota | neto |
| --- | ---: | ---: |
| `codigo` | **+0,1563** (acierto 0,40 → **0,85**) | **−0,002111** |
| `matematicas` | +0,0388 | −0,000144 |
| `conocimiento` | +0,0042 | −0,000069 |

**Un punto de nota cuesta dos de eficiencia**, porque `tokens_por_tarea` está en **0,3803** contra una
meta de 15 y el formato escribe cinco veces más. Cablear la categoría que gana y publicar que el
sistema pierde sería el error de la ronda 80 otra vez.

**Y no se mueve la meta para que gane:** sería cambiar la regla de medida después de ver el
resultado (R14). Se deja escrito para que la ronda 95 lo decida **antes** de medir.

## 5 · Las cuatro reglas nuevas

| regla | qué exige | sabe fallar |
| --- | --- | :---: |
| **R159** | un artefacto que existe y no se lee no ha medido nada | sí |
| **R160** | una función de conversión depende de sus argumentos, **con test** | sí |
| **R161** | una sola cifra en el documento canónico | sí |
| **R162** | la condición de un ítem se escribe con la **rampa medida**, no con el margen | **sí, demostrado en rojo** |

**R159 se cazó a sí misma:** su bandera, `fuente-vigente`, **ya era la de R136**. Dos reglas con la
misma bandera no son dos comprobaciones — `regla_con_hueco` ejecuta la registrada y la otra se queda
**sin ejecutar** mientras el recuento no sube. Lo cazó el contador: los pasos fueron 139 → 140 y las
reglas **siguieron en 110**. Renombrada a `contrato-de-la-ronda`: **112 en verde**.

## 6 · El estado

| qué | valor |
| --- | ---: |
| versión | **`v4.3.12`** (parche) |
| capacidad | **68,52 %** |
| base de R38 / objetivo | 68,92 / **70,92** |
| falta | **+2,40** |
| techo | **31,39** (alcanzable **21,05**) |
| Σ pasos mínimos de los ejes | **0,7750** (R38 pide 2,00) |
| puerta | **141 pasos** · **112 reglas** |
| tickets | **84** · **9 fases** |
| presupuesto | **208 de 438** generaciones |

## 7 · Las lecciones que la ronda 95 no debe pagar otra vez

1. **Una bandera de regla duplicada no ejecuta la regla.** Si añades una y el recuento no sube, está
   colisionando con otra.
2. **La `a` de una condición sale de una rampa, no del margen que hace falta.** Escribir el objetivo
   en el campo de la condición ha costado dos rondas (ADR 0159 → 0165 → 0206).
3. **Un comparador léxico no puede medir una respuesta parafraseada.** Si el sistema reescribe, el
   comparador tiene que ser semántico.
4. **Una tabla de resolución se ejecuta, y hay que mirar el número absurdo.** La primera versión dio
   `p = 1,0` para 6 de 8 — un acierto claro salía «no significativo» — y publicarlo al lado de los
   otros fue lo que lo cazó.
5. **El neto se calcula con la latencia medida, no estimada desde los tokens.** En `codigo` el
   formato gasta 2,7× tokens y **3,5× tiempo**: suponer proporcionalidad habría maquillado el neto.

## 8 · La pregunta que hay que hacerse en cada ticket

> ¿Esto cambia lo que responde el binario, y qué número se mueve?

Si la respuesta es «ninguno», el ticket se cierra **falsando la hipótesis con una medición**, no con
«no aplica».

---

## El bloque de cierre

```
[HECATE v4.3.12 · 84/84 · 84 cerrados, 0 abiertos, 0 prohibidos
 PREMISA: superioridad por construccion (suma + intersticio) — VIVA
 CUELLO: el instrumento. Tres medidas infladas, las tres corregidas esta ronda
 CAPACIDAD: 68,52 % (base 68,92, objetivo 70,92) delta -0,55 frente a v4.3.11 — R38 NO
   las tres restas: -0,0718 throughput · -0,3834 contrato · -0,0948 composicion
   ninguna es una mejora del sistema: las tres son instrumentos que dejaron de mentir
 H1 CERRADO: 6 items, 12,7986 puntos, leian calidad-banco-v92
 H2 CERRADO: T(a,b) no miraba ni a ni b -> 17,2919 constante (ADR 0205)
 H3 CERRADO: una cifra, un concepto (R161)
 H4 FALSADO: el juez SI distingue; creatividad tiene techo 0,6000 < umbral 0,70
 H5 CERRADO: item sobrevalorado 7x (7 de 61 -> 1 de 61); techo 0,0656 puntos (ADR 0206)
 PREDICCIONES: 5 cumplidas, 2 falsadas (P1 por el banco, P3 por el signo), 0 sin contrastar
 REGLAS NUEVAS: R159 R160 R161 R162 — las cuatro con comprobacion que sabe fallar
 PUERTA: 141 pasos (136 sin Rust, 134 sin Python, 129 sin los dos) · 112 reglas
 PRESUPUESTO: 208 de 438 generaciones ejecutadas
 ABIERTO: 8 con dueno y criterio (2 sin fecha: ARM64 y el laboratorio Docker — hardware)]
```
