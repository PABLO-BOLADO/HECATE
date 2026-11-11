# Fase 3 · la palanca, aplicada y medida (T33–T44)

> Cierra la fase 3 de la ronda 91. La fase 1 encontró la palanca (la instrucción de brevedad, 2,83×);
> la fase 2 la midió y **se falsó P2**; esta fase la aplica, la mide con resolución declarada y
> decide. Y en el camino encuentra que la fase 2 había juzgado con el banco a medias.

## 0 · Lo que esta fase cambia en el titular de la ronda

| afirmación publicada en la fase 2 | lo que dice la fase 3 | por qué |
| --- | --- | --- |
| «la corrección **sube** al acortar» (+0,0179) | **baja** (−0,0596) | la fase 2 juzgó sin `keywords` (§2) |
| neto de la variante corta **+4,415** | **+4,115** | ley de latencia medida + nota corregida |
| la nota del formato largo **0,4729** | **0,5948** | idem |

Las tres se publican en la misma ronda en que se descubren. La conclusión de P2 **no cambia** (se
falsó entonces y se falsa ahora, más lejos); lo que cambia es **de dónde sale el neto**.

## 1 · T33 · la ablación que decide (R106)

**No se vuelve a correr.** La comparación largo contra corto **ya está hecha** con las condiciones
que R106 exige, y volver a hacerla sería gastar generaciones para obtener el mismo número.

| condición de R106 | dónde está cumplida |
| --- | --- |
| mismas tareas | las 140 de `examples/judge-tasks.json`, las tres variantes |
| misma semilla | `semilla = 7` |
| mismo proceso | un solo `llama-server`, cargado una vez |
| intercalado (R3) | por cada tarea, las tres variantes **seguidas** |

Artefacto: `examples/verbosidad-corto-v91.json` (420 filas, `completo: true`).
Lo que falta no es la ablación: es **la cuarta política** y **la latencia medida**, y eso sí se ha
corrido en esta fase (`examples/fase3-medicion-v91.json`).

## 2 · El defecto que esta fase encuentra: el juez de la fase 2 puntuó sin `keywords`

`scripts/puntua-verbosidad-v91.py` leía las tareas del **volcado**:

```python
tareas = {str(k): v for k, v in volcado["tareas"].items()}  # trae categoria y referencia
```

y el volcado no guarda `keywords` —solo `categoria` y `referencia`—, así que `ref.get("keywords")`
devolvía `[]` en las 140 tareas y el `TaskJudge` puntuaba **con el banco a medias**. El banco
canónico (`examples/judge-tasks.json`) sí los trae, y es el que usa el juez de verdad (T25, el de las
840 respuestas).

**El diagnóstico se hizo antes de corregir, y reproduce al cuarto decimal:**

| variante | publicado (fase 2) | juzgado **sin** `keywords` | juzgado **con** `keywords` |
| --- | ---: | ---: | ---: |
| larga | 0,4729 | **0,4729** | 0,5948 |
| corta | 0,3760 | **0,3760** | 0,4592 |
| corta con razonamiento | 0,4237 | **0,4237** | 0,5310 |

Que la columna «sin» reproduzca lo publicado **exactamente** es lo que convierte la sospecha en
diagnóstico: no había otra diferencia. Y el efecto no es cosmético — **cambia el signo** de la mitad
de la nota que la fase 2 usó para explicar la ronda 90:

| componente | larga | corta | Δ |
| --- | ---: | ---: | ---: |
| corrección | 0,6438 | 0,5842 | **−0,0596** ↓ |
| razonamiento | 0,5458 | 0,3341 | **−0,2117** ↓ |

Con `keywords`, **las dos mitades de la nota bajan**. La corrección sube o baja según se mida; con el
banco completo **baja**, y por eso el titular «la corrección sube al acortar» era un artefacto del
instrumento, no una propiedad del formato.

Corregido en la raíz: `puntua-verbosidad-v91.py` lee el banco de `judge-tasks.json` y deja escrito
por qué. `examples/verbosidad-v91.json` se ha regenerado y **no queda ninguna cifra vieja en pie**.

## 3 · T34 · los tokens, en la misma unidad del ítem (R123)

El ítem es `tokens_por_tarea`, cuya meta es `META_TOKENS = 15,0` y cuyo estado es `min(1, 15/x)`.
La unidad se comprueba **antes** de comparar: los tokens de las cuatro variantes son tokens de
**salida** (`usage.completion_tokens`), la misma magnitud que el ítem mide.

| variante | tokens/tarea | `min(1, 15/x)` | ¿saturado? |
| --- | ---: | ---: | --- |
| larga | 47,26 | 0,3174 | no |
| corta con razonamiento | 22,36 | 0,6708 | no |
| `una_frase` | 15,56 | 0,9640 | no |
| **corta** | **10,25** | **1,0000** | **sí, por debajo de la meta** |

Por debajo de 15 tokens el ítem **no puede mejorar más**: pasar de 10,25 a 8 tokens no da ni un
punto. Eso acota lo que la palanca puede pagar, y está dicho antes de mirar el neto.

## 4 · T35 · la latencia, medida con R139

La fase 2 **estimó** el p50 con `p50 = tokens × 171,55`, un cociente que la fase 1 había calculado
como `p50 / tokens` sobre el producto entero. **Ese cociente no es una tasa**: lleva dentro el coste
fijo, y por eso sobre-predice las respuestas cortas. Esta fase lo mide.

Cinco pasadas, 20 tareas, las dos variantes **intercaladas** en el mismo proceso:

| variante | p50 por pasada (ms) | mediana | rango | Δ mínima | tokens |
| --- | --- | ---: | ---: | ---: | ---: |
| larga | 2 884,2 · 2 945,3 · 2 988,2 · 2 958,7 · 2 957,2 | **2 957,2** | 3,52 % | 103,9 ms | 28,80 |
| corta | 779,2 · 780,7 · 764,6 · 784,6 · 758,8 | **779,2** | 3,32 % | 25,9 ms | 3,05 |

$$\Delta = 2\,178{,}0\ \text{ms} \quad\text{frente a}\quad \Delta_{\min} = 103{,}9\ \text{ms} \;=\; 21{,}0\times$$

**Es medible, y por 21 veces la resolución del instrumento.** No hace falta aplicar R126 con
guantes: la diferencia no está cerca del borde.

Dos puntos dan una recta, y la recta tiene ordenada en el origen — que es justo lo que el cociente
de la fase 2 se comía:

$$p50(\text{tokens}) = 521{,}2 + 84{,}58 \times \text{tokens}$$

**Lo que esta ley no es.** Se ajustó con dos puntos medidos, 3,05 y 28,80 tokens; los puntos de la
curva con más de 28,80 tokens son **extrapolación**, y el artefacto lo declara
(`extrapolada_por_encima_de_tokens: 28.8`). Y sus 84,58 ms/token no contradicen los 171,55 de la
fase 1: miden **otro camino** — 171,55 es el cociente del producto entero (petición cruda, sin
plantilla), 84,58 es la pendiente de `/v1/chat/completions`. Comparar los dos como si fueran la misma
tasa sería el error de unidades que R123 prohíbe.

## 5 · T36 · la aritmética cerrada

Con la ley medida, el p50 de cada variante y su estado en el ítem:

| variante | tokens | p50 (ms) | `min(1, 1430/p50)` | procedencia |
| --- | ---: | ---: | ---: | --- |
| larga | 47,26 | 4 518,5 | 0,3165 | extrapolada |
| corta con razonamiento | 22,36 | 2 412,4 | 0,5928 | interpolada |
| `una_frase` | 15,56 | 1 837,3 | 0,7783 | interpolada |
| corta | 10,25 | 1 388,1 | 1,0000 | `min` saturado |

Con la ley vieja (`tokens × 171,55`) la larga habría dado 8 107,5 ms y estado 0,1764. La medición
directa, sobre las mismas tareas, da **2 957,2 ms** con 28,80 tokens: la estimación no era un poco
alta, era **un modelo equivocado** de la latencia. Se corrige y se dice.

## 6 · T37 · las cuatro políticas de entrega (R146)

Cuatro puntos, misma semilla, mismo proceso, mismo banco. Los sumandos son puntos de capacidad;
la base es `larga`.

| punto | tokens | nota | corrección | razonamiento | latencia | tokens | nota | **neto** |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| larga | 47,26 | 0,5948 | 0,6438 | 0,5458 | 0,000 | 0,000 | 0,000 | **0,000** |
| corta con razonamiento | 22,36 | 0,5310 | 0,6574 | 0,4045 | +1,658 | +1,060 | −0,957 | **+1,761** |
| `una_frase` | 15,56 | 0,4604 | 0,6174 | 0,3033 | +2,771 | +1,940 | −2,016 | **+2,695** |
| **corta** | **10,25** | 0,4592 | 0,5842 | 0,3341 | **+4,101** | +2,048 | −2,034 | **+4,115** |

Artefacto: `examples/curva-calidad-tokens-v91.json`.

El neto es **monótono**: acortar paga en los cuatro puntos. La curva no tiene máximo interior.

## 7 · T38 · el óptimo, marcado en la curva

El artefacto declara `optimo: "corta"`, `optimo_dentro_del_rango_medido: true` y —esto es lo que
importa— **`optimo_en_el_borde: true`** con su explicación escrita:

> el neto crece al acortar en los cuatro puntos: el «óptimo» es el borde del banco medido, no un
> máximo interior. No hay ningún punto donde acortar haya dejado de pagar.

Un «óptimo» en el borde leído en silencio se tomaría por una recomendación («10,25 es lo mejor»),
cuando lo que dice el dato es otra cosa: **no se ha encontrado el punto donde el trade se agota**, y
como el ítem de tokens satura en 15 (§3), por debajo de 10,25 no hay nada que ganar. El borde no es
donde la curva se dobla; es donde se acaba el banco.

## 8 · T39 · la calidad con el formato ganador, con sus tres componentes

Compromiso de la fase 2, §6.1, escrito **antes** de ver este resultado: la decisión publica los tres
componentes por separado y dice cuál sube y cuál baja. Aquí están:

| componente | larga | corta | Δ | dirección |
| --- | ---: | ---: | ---: | --- |
| **corrección** | 0,6438 | 0,5842 | **−0,0596** | **baja** |
| **razonamiento** | 0,5458 | 0,3341 | **−0,2117** | **baja** |
| **calibración** | — | — | — | repartida: el volcado no trae confianzas |

**Las dos mitades medibles de la nota bajan.** No hay ningún componente de calidad que suba. Lo que
sube es la eficiencia, y solo la eficiencia:

$$\text{neto} = \underbrace{+4{,}101}_{\text{latencia}} + \underbrace{+2{,}048}_{\text{tokens}} \underbrace{- 2{,}034}_{\text{nota}} = +4{,}115$$

## 9 · T40 · los dos bancos ciegos (R91)

El banco partido en dos mitades **disjuntas** por índice de tarea. No es una partición al azar: es
la que impide que el resultado salga de una mitad.

| mitad | n | nota de la ganadora | nota de la larga | Δ | veredicto |
| --- | ---: | ---: | ---: | ---: | --- |
| pares | 70 | 0,4471 | 0,6097 | **−0,1626** | la larga gana la nota |
| impares | 70 | 0,4712 | 0,5799 | **−0,1087** | la larga gana la nota |

**La desventaja de nota del formato corto aparece en las dos mitades**, con el mismo signo y tamaño
comparable. Eso es lo que se buscaba: no es una mitad afortunada. Lo que la mitad no puede decidir es
el **neto**, porque la latencia se midió sobre 20 tareas y no sobre las mitades; se declara.

## 10 · T41 · la robustez, tarea por tarea

Agregado escondido el problema: **solo 19 de 140 tareas (13,6 %) mejoran la corrección** al acortar,
y las mismas 19 mejoran la nota. El resto pierde.

Las cinco que más pierden:

| tarea | categoría | Δ nota | Δ corrección | tokens corto → largo |
| --- | --- | ---: | ---: | --- |
| `h01` | uso de herramientas | −0,9000 | −1,0000 | 45 → 62 |
| `h07` | uso de herramientas | −0,8600 | −1,0000 | 53 → 64 |
| `m07` | matemáticas | −0,8600 | −1,0000 | 29 → 64 |
| `r06` | razonamiento | −0,8600 | −1,0000 | 51 → 64 |
| `m15` | matemáticas | −0,6667 | −1,0000 | 33 → 64 |

El patrón no es aleatorio: son las tareas donde la respuesta **es** el procedimiento —herramientas y
matemáticas— y donde la referencia aparece al final. Acortar no las hace peores por escribir menos,
sino porque **corta el paso que la referencia premia**.

## 11 · T42 · ¿el prompt gobierna?

| variante | cumplimiento | respuestas que ignoran la instrucción |
| --- | ---: | ---: |
| corta | **98,0 %** | 2,0 % |
| corta con razonamiento | 92,0 % | 8,0 % |

El criterio escrito antes de medir: si más del 20 % ignora la instrucción, el prompt no gobierna y
P1 se falsa. **2,0 % está muy por debajo.** El prompt gobierna: la palanca de la fase 1 es una
instrucción que el modelo obedece, no un deseo.

## 12 · T43 · la decisión

**Se adopta la variante corta**, y se adopta con la cifra y sus dos mitades delante.

| criterio | valor | ¿a favor? |
| --- | --- | --- |
| neto en puntos de capacidad | **+4,115** | sí |
| sensibilidad a 0,10 / 0,20 / 0,25 de peso de nota | +4,793 / +3,437 / +2,759 | sí, en las cuatro |
| peso de nota que **anularía** el neto | **0,4535** | tres veces el declarado (0,15) |
| corrección | −0,0596 | **no** |
| razonamiento | −0,2117 | **no** |
| la nota pierde en las dos mitades | −0,1626 / −0,1087 | **no** |

El neto sobrevive hasta un peso de la nota de **0,4535**, que es casi tres veces el declarado y más
que el bloque entero de calidad de la fórmula (0,16). Por eso la decisión es adoptar: **no depende
del peso elegido**.

Pero se adopta **sabiendo qué se compra y qué se paga**, y eso va escrito y no se resume: se compran
6,15 puntos de eficiencia y se pagan 2,03 de nota, con las **dos** mitades de la nota bajando y con
la nota perdiendo en las dos mitades ciegas del banco. Si en la fase 4 el ítem de calidad de la
fórmula no se mueve con la corrección —es decir, si la nota del juez no es un buen proxy de los
ítems de calidad—, entonces este neto estará sobrevalorando la ganancia neta, y la fase 4 lo mide.

**Lo que NO se decide aquí:** si el coste de honestidad se carga a la capacidad. Eso es T50.

## 13 · T44 · consolidación

```bash
.venv/Scripts/python.exe scripts/measure-fase3-v91.py --seco      # 349
.venv/Scripts/python.exe scripts/measure-fase3-v91.py             # 698 reales, dos corridas
.venv/Scripts/python.exe scripts/analiza-fase3-v91.py             # la curva y la decisión
.venv/Scripts/python.exe scripts/puntua-verbosidad-v91.py         # el neto con el banco completo
bash scripts/preflight.sh
```

| artefacto | qué contiene |
| --- | --- |
| `examples/fase3-medicion-v91.json` | la cuarta política (140) y la latencia (5 × 20 × 2) |
| `examples/curva-calidad-tokens-v91.json` | los cuatro puntos, el óptimo, las dos mitades, la decisión |
| `examples/verbosidad-v91.json` | el neto de R143, corregido con el banco completo |
| `docs/operations/presupuesto-generacion-v91.md` | el presupuesto de la fase, con el real duplicado |

## 14 · Estado de las predicciones

| predicción | veredicto en esta fase |
| --- | --- |
| **P1** · el formato corto baja de 14 tokens | **cumple**: 10,25 (−83,5 % sobre el producto) |
| **P2** · la nota no cae más de 0,02 y llega a 0,5065 | **falsada**, y más lejos: 0,4592 < 0,48 |
| **P3** · el instrumento mide algo distinto | falsada en la fase 1 |
| **P4** | no se toca en esta fase |
| **P5** · la honestidad cuesta −1,07 ± 0,30 | falsada en la fase 1 (−3,699) |
| **P6, P7** | pendientes |

## 15 · Lo que esta fase deja dicho para no repetirlo

1. **Un juez que lee sus datos de un volcado parcial mide el banco a medias.** El volcado guardaba
   lo que hacía falta para leer la respuesta, no para puntuarla. La lección no es «faltaban
   keywords»: es que el artefacto que se puntúa y el banco contra el que se puntúa son dos ficheros
   y hay que comprobar que el segundo llega entero. Leyó `ref.get("keywords") or []`, que convierte
   un campo ausente en una lista vacía y **no falla**.
2. **Dos errores que se compensan dan un total plausible.** La nota alta de más (sin `keywords`) y
   la latencia estimada de más dejaron el neto casi igual —+4,415 publicado, +4,115 bueno— mientras
   **cambiaban el signo** de la mitad de la nota que explicaba la ronda 90. El total cuadraba y las
   dos piezas estaban mal.
3. **Un «óptimo» que cae en el borde del banco no es un óptimo.** Se declara o se lee como consejo.
4. **El gasto real se publica también cuando es culpa de uno.** El medidor se lanzó dos veces: 698
   generaciones donde había 349. Va en la tabla.
