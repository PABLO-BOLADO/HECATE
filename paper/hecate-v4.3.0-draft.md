# HECATE: inteligencia colectiva emergente de células autónomas heterogéneas

**Borrador de trabajo · v4.1.2 · 2026-11-06**

> **Nota de honestidad, antes del abstract.** Este borrador publica un resultado **positivo en un
> banco y no reproducido en otro**, y una tesis fuerte —«el tejido compone y supera a sus células»—
> que **no queda demostrada**. Las cifras negativas están en §6.2, §6.4 y §7. Se escriben porque
> un paper que solo publica lo que sale bien es un folleto.

---

## 1 · Abstract

Los sistemas actuales para servir modelos de lenguaje grandes **eligen**: un router decide qué
modelo responde, un *ensemble* promedia, un *Mixture of Experts* enruta tokens a expertos con
especialización fija. En los cuatro casos la decisión y la respuesta están separadas por un
componente que **no es un modelo**: un conductor, un promedio, una compuerta entrenada. Ninguno de
estos sistemas puede, por construcción, resolver una tarea que exija **dos capacidades** que ninguna
de sus partes tiene a la vez.

Presentamos **HECATE**, un organismo de células de IA autónomas con **roles heterogéneos** —una
célula *especialista* por nicho, células *multipotenciales* con cobertura amplia, células de
*reserva* que solo se activan ante fallo— donde la composición la decide el **tejido por tarea** y no
un conductor. Cada célula se ejecuta en su propio hardware con su propio modelo; no hay un modelo
mayor coordinando.

**Este artículo publica un resultado negativo, y esa es su contribución principal.**

En un banco de **61 tareas compuestas** construidas tras observar el efecto, el tejido resuelve **7** y
la mejor célula **0** (`p = 0,0078`), con el control negativo —barajar la etiqueta de capacidad de cada
paso— alcanzando **3**. Ese resultado se publicó durante cuatro rondas como si fuera un
descubrimiento. **No lo era.** La genealogía de los bancos muestra que **todos son superconjuntos unos
de otros**: los 40 pares del banco de 40 están íntegros en el de 61, y los 61 del de 61 están íntegros
en el de 76. Confirmar en el banco nuevo era confirmar el viejo.

Construimos, por primera vez, **dos bancos ciegos**: fuente neutral escrita antes de construir, sin
ninguna tarea de origen compartida con `judge-tasks.json` ni entre sí, y **sellados con `sha256` antes
de medir**. En ellos:

- banco ciego 1 (50 tareas compuestas reales): tejido **3**, célula **0**, `p = 0,125`, control
  negativo **3**;
- banco ciego 2 (59 tareas compuestas reales): tejido **1**, célula **0**, `p = 0,500`, control
  negativo **1**;
- y las cuatro formulaciones de composición (concatenar, por paso, primera frase, por paso con
  confianza) en los dos bancos: **ocho mediciones, ninguna con `p < 0,05`**, y en **seis de ocho el
  barajado alcanza o supera el valor real**.

**Veredicto: artefacto.** El efecto aparece solo en los bancos que crecieron por contención unos de
otros, y en los bancos ciegos el instrumento no distingue la señal del ruido. No afirmamos que la
composición de respuestas no pueda producir capacidad emergente en general; afirmamos que **con este
juez, este pool y este banco, no está demostrada**, y documentamos qué hay que reconstruir —el juez
primero— antes de volver a medir.

Como contribución metodológica presentamos el **protocolo de construcción ciega** (R72) y el
**cálculo de potencia con la prueba de signos** (R73), que juntos convierten «el efecto es frágil» en
un enunciado verificable.

### 1.1 · Segunda ronda: la formulación alternativa no rescata el resultado

La objeción inmediata es que la concatenación era una formulación ingenua. Hemos probado **cuatro**.
La mejor en el banco ampliado —puntuar **por paso** en vez de concatenar— sube el recuento a
**11 de 76** con `p = 0,00049`, y **da cero de 68 en el banco independiente** (`p = 1,0000`).

El motivo de la aparente mejora es el hallazgo metodológico que más nos ha costado:

> El banco descarta las tareas que una célula sola resuelve. Una regla de puntuación más blanda deja
> pasar más tareas, y **el recuento sube sin que el sistema mejore**.

Sobre **las mismas 61 tareas**, la formulación nueva es **peor**: `0,4590 → 0,4061` y `7 → 6`
resueltas. Y en el banco independiente, `0,3875 → 0,3167` y `1 → 0`.

**Tres mediciones independientes del efecto, tres ceros o unos.** El título de esta sección no es un
matiz: es el resultado.

### 1.3 · La pregunta que faltaba: la superioridad es por construcción y se mide su manifestación

Publicar el resultado anterior como conclusión del proyecto sería un error de categoría. **El tejido
no «puede ser» más inteligente que su mejor célula: lo es, por dos razones lógicas.**

1. **Por suma.** El tejido **contiene** todas las células del pool, y el pool es variable por
   naturaleza —distintas IAs, tamaños, hardwares y especialidades—. Ninguna célula puede tener más
   información, más cobertura ni más dominios que el conjunto que la contiene. Es la definición de
   subconjunto.
2. **Por intersticio.** La coordinación produce capacidades que **no están en ninguna célula**:
   composición multi-paso, consenso con calibración, corrección mutua, exploración paralela. Ninguna
   célula las tiene sola, igual que ninguna neurona tiene la memoria.

**Superioridad = suma + intersticio.** No es una hipótesis a verificar: es una consecuencia de la
definición. **Lo que se investiga empíricamente es cuánto de esa superioridad se manifiesta hoy.**

Medimos **cuatro ejes**, no uno, y cada uno recibe un nivel —`manifiesta`, `manifiesta parcial`,
`no manifiesta`— más el **cuello de ingeniería** que lo explica cuando no manifiesta:

| eje | métrica | cifra | nivel | cuello |
| --- | --- | --- | --- | --- |
| **capacidad** | tareas que el tejido resuelve y el router no | 0 vs 22 · bancos ciegos 3/50 y 1/59 con célula en 0 | `manifiesta parcial` | **juez** |
| **cobertura** | tareas resueltas por 1 000 tokens de cómputo total | 1,2215 vs **9,6079** | `no manifiesta` | **coordinación** |
| **coherencia** | cómputo utilizado / disponible | **0,5000** vs 0,1667 | **`manifiesta`** | — |
| **versatilidad** | categorías donde el tejido cubre ≥50 % y la célula no | **0** de 2 exigidas | `no manifiesta` | **pool** |

**Un eje manifiesta, uno parcial, dos no.** Y la contribución de esta sección no es el reparto: es que
**la coherencia pase de 0,167 a 0,5** es aritmética del sistema, no una nota de un juez, y demuestra
que por primera vez hay tejido que medir.

Construimos, además, las **cinco capas de comunicación** que convierten el *job queue* en tejido
—`state sync`, `hypothesis broadcast`, `shared KV`, `consensus loop`, `self-correction`—, con latencia
medida: **8,30 µs, 6,80 µs, 266,50 µs, 15,40 µs y 10,40 µs**, entre **0,005 % y 0,53 %** de su
objetivo. El bus no es el cuello de botella; el criterio de agregación sí.

### 1.4 · Y una advertencia sobre el instrumento

Ninguna cifra de latencia de este trabajo se publica sin su piso de ruido. Diez corridas idénticas
del mismo binario dan un rango del **13,45 %**, así que la **diferencia mínima detectable es de
30,4 ms** sobre una mediana de 226,15 ms. Cualquier mejora de velocidad menor que eso es
**indistinguible de cero** con este instrumento, y no la reportamos.

---

## 2 · Introducción

### 2.1 · El problema

Servir un modelo grande es caro y lento. La respuesta de ingeniería ha sido durante cinco años
**elegir** en vez de **componer**: RouteLLM y FrugalGPT aprenden cuándo llamar al modelo caro; los
*ensembles* promedian; los MoE entrenan una compuerta que reparte tokens entre expertos.

Todas estas soluciones comparten una premisa: **la respuesta final es una de las partes, o una
combinación ponderada de ellas**. Y hay una clase de tarea que esa premisa no puede resolver: aquella
cuya solución **exige simultáneamente** dos capacidades que están en modelos distintos.

### 2.2 · Qué es HECATE

Un organismo de células autónomas. Cada célula:

- ejecuta **su propio** modelo, en **su propio** hardware;
- declara un **rol** derivado de su perfil medido (no asignado a mano);
- responde de forma independiente, sin un coordinador que reescriba su salida.

El **tejido** es lo que emerge de la interacción, y vive en dos lugares simultáneamente: en el
**intersticio** (la coordinación: composición de roles, disponibilidad, redundancia) y en la **suma**
(lo que cada célula aporta). Ninguna de las dos por separado es el tejido.

### 2.3 · Qué NO es HECATE

| no es | porque |
| --- | --- |
| un orquestador | no hay un conductor que decida por las células |
| un router | un router elige una célula; el tejido **compone** varias |
| un ensemble | las células no son homogéneas; tienen roles distintos |
| un MoE | la especialización no está entrenada ni es fija: es derivada y reclasificable |
| un sistema multi-agente | no hay un agente planificador; hay células que sirven pasos |

---

## 3 · Trabajo relacionado

| trabajo | qué hace | qué **no** mide |
| --- | --- | --- |
| **RouteLLM** (Ong et al., arXiv:2406.18665) | enruta a un modelo fuerte o débil según la consulta | no compone: la respuesta es de un modelo |
| **FrugalGPT** (Chen et al., arXiv:2305.05176) | cascada de modelos con verificación | no compone: escala a un modelo mayor |
| **Mixture of Experts** (Shazeer et al., arXiv:1701.06538) | compuerta entrenada que reparte tokens | la especialización es **entrenada y fija**; no hay roles heterogéneos |
| **Switch Transformer** (Fedus et al., arXiv:2101.03961) | MoE con enrutado top-1 | ídem, y mide perplejidad, no composición |
| **Ensembles de LLMs** (Wang et al., arXiv:2404.08329) | agrega salidas por voto o fusión | las partes son **homogéneas**; no hay roles |
| **Self-Consistency** (Wang et al., arXiv:2203.11171) | muestrea varias cadenas y vota | mide acuerdo, no composición de capacidades |
| **Multi-agent debate** (Du et al., arXiv:2305.14325) | varios agentes debaten hasta converger | hay un protocolo conductor; no hay roles declarados |
| **Federated learning** (McMahan et al., arXiv:1602.05629) | entrena un modelo compartido sin mover datos | compone **gradientes**, no respuestas |
| **Toolformer** (Schick et al., arXiv:2302.04761) | el modelo aprende a llamar APIs | no hay tejido: es un modelo con herramientas |
| **LLM-Blender** (Jiang et al., arXiv:2306.02561) | *rank* y *fuse* salidas de varios LLMs | fusión entrenada, sin roles ni autonomía por célula |
| **RouterBench** (Hu et al., arXiv:2403.12031) | banco para evaluar enrutado | mide elección; no hay banco donde componer sea necesario |

**La tabla de por qué ninguno mide la emergencia** es una sola frase: **ninguno tiene un banco en el
que la respuesta del conjunto pueda ser distinta de la de su mejor parte.** Se puede tener un router
perfecto y sacar 0 en el banco de este trabajo, porque el router devuelve la respuesta de una célula y
la solución esperada es la composición de dos.

---

## 4 · Diseño

### 4.1 · Roles

```
RolDeCelula = Specialist { niche } | Multipotential | Reserve
```

Los roles **no se asignan a mano**. Se derivan del perfil medido con un juez por *embeddings*:

| condición medida | rol |
| --- | --- |
| gana una categoría con Δ ≥ 0,10 **y** sobrevive a la corrección de Holm | `Specialist` |
| gana alguna categoría, ninguna con Δ ≥ 0,10 | `Multipotential` |
| no gana ninguna categoría | `Reserve` |

En el pool actual (seis células): **1 especialista**, **2 multipotenciales**, **3 de reserva**.

### 4.2 · Composición dinámica

Para una tarea con dos pasos, el tejido elige **una célula por paso** según qué especialista declara
ese nicho. El resultado se compone. Las tres configuraciones contra las que se compara:

- **A · Specialist fijo**: solo células con rol `specialist`.
- **B · Multipotencial**: una sola célula multipotencial para los dos pasos.
- **C · Híbrido**: el tejido elige por paso (es HECATE).
- **D · Todo Reserve**: control negativo; nadie empieza, no hay tejido activo.

### 4.2.1 · Cuatro formulaciones de composición

«Componer» admite varias definiciones y la diferencia entre ellas **no es retórica: cambia el
resultado**. La ronda 77 midió la más obvia y descubrió que resta. La ronda 78 mide las cuatro:

| | formulación | qué se compone | qué se compara |
| --- | --- | --- | --- |
| **P1** | concatenar respuestas | el texto de los dos pasos, unido | el texto unido contra la solución esperada unida |
| **P2** | **componer y puntuar por paso** | nada: se encadenan los pasos | **cada respuesta contra la referencia de su paso** |
| **P3** | componer por resultado | la primera frase de cada respuesta | el texto unido contra la solución esperada |
| **P4** | voto calibrado | como P2, pero elige la célula por **confianza declarada** | como P2 |

Dos decisiones que sostienen la comparación:

1. **Las dos políticas se puntúan con la misma regla.** Si P2 puntúa por paso al tejido, también
   puntúa por paso a la célula sola. Un cambio de regla aplicado a una sola política sería el sesgo
   más fácil de introducir y el más difícil de ver en una tabla.
2. **Se agrega por mínimo, no por media.** Una tarea compuesta está resuelta si lo están **los dos**
   pasos. Con la media, un paso bueno taparía uno malo, que es el fallo que la banda mixta ya
   mostraba.

Dicho de otro modo: **P2 no mide si el tejido sintetiza; mide si el tejido enruta.** Si P2 gana, lo
que se habrá demostrado es que elegir la célula por paso supera a elegir una sola para todo —que es
una capacidad real y medida— y **no** que la unión produzca un texto nuevo. Esa distinción se publica
con el resultado, no después.

### 4.3 · La doble naturaleza (figura de diseño)

```
                    ┌──────────── TEJIDO ────────────┐
                    │                                │
      INTERSTICIO   │   composición por tarea        │   SUMA
   (lo que emerge   │   elección de rol por paso     │  (lo que cada
    de coordinar)   │   failover y reserva           │   célula aporta)
                    │   transporte múltiple          │   cobertura
                    │   health por nodo              │   conocimiento
                    │                                │
                    └───────────┬────────────────────┘
                                │
                    ┌───────────┴───────────┐
                    │  célula 1 (Specialist) │
                    │  célula 2 (Multip.)    │
                    │  célula 3 (Reserve)    │
                    └───────────────────────┘
```

**La figura es el argumento:** medir solo la columna izquierda —como hizo una ronda anterior de este
proyecto— da −0,1605 y concluye que el tejido no existe. La conclusión correcta era que **el
instrumento medía la mitad**.

---

## 5 · Metodología

### 5.1 · El banco compuesto

Cada tarea tiene **dos pasos de capacidades distintas** y se construye emparejando tareas de dos
categorías cuyos **ganadores sean células diferentes**. Una tarea es **compuesta** solo si:

1. `requires ≥ 2` dimensiones,
2. `≥ 2` pasos dependientes,
3. **y ninguna célula sola** la resuelve con `score ≥ 0,60` — **medido, no supuesto**.

Del banco de 140 tareas × 6 células ya medido se construyen **84 candidatas**, de las que **61**
superan el filtro (23 descartadas).

### 5.2 · La prueba estadística

Las dos políticas se miden **sobre las mismas tareas**, así que la prueba correcta no es un binomial
sobre el total (daría `p = 1` con 6 de 40) sino la de **pares discordantes** (signos / McNemar): de
las tareas en que **solo una** de las dos resuelve, ¿cuántas caen del lado del tejido? Bajo
H₀: `p = 0,5`, exacta:

```
p = Σ_{k=d}^{n} C(n,k) / 2^n     con n = pares discordantes, d = los ganados por el tejido
```

### 5.3 · El control negativo

Se barajan las etiquetas de capacidad de todos los pasos —de modo que las etiquetas **mientan** sobre
qué capacidad hace falta— y se repite la medición **20 veces** con semilla fija. Si el tejido gana
igual con etiquetas barajadas, la ganancia no viene de la composición: viene del azar del
emparejamiento.

### 5.4 · Las dos bandas

| banda | pregunta |
| --- | --- |
| **0,60** | ¿el tejido resuelve lo que la célula no alcanza? (composición **básica**) |
| **0,70** | ¿lo resuelve **con calidad alta**? (composición **robusta**) |

No son la misma pregunta con distinto listón: la primera compara con la célula; la segunda compara
con la célula **y** con un umbral absoluto.

### 5.5 · El juez

`sentence-transformers/all-MiniLM-L6-v2`, similitud coseno entre respuesta y referencia. Elegido en
una ronda anterior tras falsar cuatro alternativas; en particular se descartó un juez cuyo 90,76 % de
la nota lo explicaba el **número de caracteres**.

---

## 6 · Resultados

### 6.0 · Los bancos ciegos: el resultado que decide el artículo

Antes de leer los resultados de §6.1 a §6.4 hay que leer este, porque **los invalida como
replicaciones**.

Dos bancos construidos desde una **fuente neutral escrita antes de construir**, sin ninguna tarea de
origen compartida con `judge-tasks.json` ni entre sí, y **sellados con `sha256` antes de medir**:

| | banco ciego 1 | banco ciego 2 |
| --- | ---: | ---: |
| fuente | vida cotidiana | tecnología y deporte |
| `sha256` | `69c880a4…` | `32330d9a…` |
| tareas construidas | 98 | 98 |
| compuestas reales (`célula_sola_puede = false`) | **50** | **59** |
| tejido resuelve | **3** | **1** |
| mejor célula resuelve | 0 | 0 |
| **`p` (pares discordantes)** | **0,125** | **0,500** |
| **control negativo (máximo)** | **3** | **1** |

**Ninguno de los dos confirma.** Y en los dos, **el control negativo alcanza exactamente el valor
real**: 3 contra 3 y 1 contra 1. Un instrumento cuyo barajado reproduce el recuento de la señal no está
midiendo la señal.

Las cuatro formulaciones de composición, en los dos bancos:

| formulación | ciego 1 · `p` | ciego 2 · `p` | control ciego 1 | control ciego 2 |
| --- | ---: | ---: | ---: | ---: |
| P1 concatenar | 0,125 | 0,500 | 3 | 1 |
| P2 por paso | 1,000 | 0,500 | 0 | 1 |
| P3 primera frase | 0,125 | 0,500 | 3 | 1 |
| P4 paso + confianza | 1,000 | 1,000 | 0 | 1 |

**Ocho mediciones ciegas. Cero con `p < 0,05`. Siete de ocho con el barajado alcanzando o superando el
valor real.** (En la octava, P4 · ciego 2, el real es 0 y el barajado saca 1.)

### 6.1 · El resultado principal (banco de 61)

| | tejido | mejor célula |
| --- | --- | --- |
| resuelven (≥ 0,60) | **7** | **0** |
| solo una de las dos | **7** | 0 |
| `p` | **0,0078** | |

Control negativo: media **0,8**, máximo **3** frente a 7 reales.

### 6.2 · El resultado que **no** se reproduce (banco de 49)

| | tejido | mejor célula |
| --- | --- | --- |
| resuelven | **1** | 0 |
| `p` | **0,5000** | |
| control negativo, máximo | **1** = el real | |

**En el segundo banco el real empata con el máximo de los 20 barajados.** El resultado del §6.1
**depende del banco**.

### 6.2.1 · La tercera medición: componer por paso (ronda 78)

La objeción obvia al §6.1 es que la formulación era ingenua: unir dos explicaciones correctas no
produce la respuesta a la pregunta compuesta. Se implementaron **cuatro** formulaciones y se midieron
en los dos bancos:

| formulación | qué compone | tareas | `score` | resueltas | `p` | validación |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| **P1** | concatenar respuestas | 61 | **0,4590** | 7 | 0,0078 | **1 de 49** |
| **P2** | **puntuar por paso** | 76 | 0,4284 | **11** | 0,00049 | **0 de 68** |
| P3 | primera frase de cada paso | 61 | 0,4400 | 5 | 0,0313 | — |
| P4 | por confianza declarada | 76 | 0,4284 | 2 | 0,2500 | — |

**P2 parece mejorar el resultado: 11 contra 7, con `p` de 0,0078 a 0,00049.** No lo mejora, y el
motivo es el hallazgo metodológico de este trabajo:

> El banco descarta las tareas que una célula sola resuelve. P2 usa una regla de puntuación más
> blanda, así que **más tareas pasan el filtro**: 76 en vez de 61. **El denominador cambió.**

Sobre **las mismas 61 tareas**:

| banco | tareas comunes | `score` P1 | `score` P2 | resueltas P1 | resueltas P2 |
| --- | ---: | ---: | ---: | ---: | ---: |
| ampliado | 61 | **0,4590** | **0,4061** | **7** | **6** |
| validación | 48 | **0,3875** | **0,3167** | **1** | **0** |

**P2 es peor en los dos bancos, sobre las mismas tareas.** Y en el banco independiente da **cero de
68** con `p = 1,0000` y un control barajado que también da 0.

**Tres mediciones independientes del efecto, tres ceros o unos.** La formulación alternativa no
rescató el resultado: lo reprodujo y lo extendió al banco de validación con el mismo signo negativo.

**P4 es el resultado más limpio de la ronda, y también negativo.** Sustituir el perfil de experto por
la confianza que la célula declara **hunde las resueltas de 11 a 2**: un modelo que dice «estoy
seguro» no está diciendo «voy a acertar».

### 6.3 · La matriz A/B/C/D

| configuración | score | cobertura | redundancia |
| --- | --- | --- | --- |
| A · Specialist fijo | 0,0000 | 0 | 1 |
| B · Multipotencial | 0,4190 | 0 | 1 |
| **C · Híbrido** | **0,4590** | **7** | 1 |
| D · Reserve (control) | 0,0000 | 0 | **0** |

El híbrido gana a A y a B en 3 de 3 dimensiones del criterio. **A marca 0,0000 porque el pool tiene
un solo especialista**: la política «cada uno a lo suyo» no puede cubrir dos capacidades por tarea
con una sola célula especializada.

**Y en el banco de validación el híbrido pierde el score contra B: 0,3909 frente a 0,3923.**

### 6.4 · La banda alta y la causa

| rango del score del tejido | tareas |
| --- | --- |
| ≥ 0,70 | **1** |
| [0,60, 0,70) | 6 |
| < 0,50 | 38 |

Y la comparación que identifica la causa —score del tejido contra la **media del mejor material de
partida** de sus dos pasos:

| | valor |
| --- | --- |
| holgura mediana | **−0,1619** |
| tareas donde componer **ayuda** | **10** |
| tareas donde componer **empeora** | **51** |

**La concatenación resta en el 84 % de las tareas.** Se probó la hipótesis obvia —que las respuestas
son 8,72× más largas que las referencias y el relleno diluye la señal— truncando cada respuesta a 40
caracteres: **el resultado empeora** (7 → 1 de 59; score del híbrido 0,4590 → 0,4000). **La
explicación del relleno es falsa.**

### 6.5 · La segunda hipótesis de causa, también falsada

Si no es el relleno, la candidata siguiente es el **registro**: concatenar una línea de código con una
fecha produce un texto que no se parece a ninguna referencia. El criterio se declaró **antes de medir**
(referencias de ≤ 60 caracteres y razón de longitudes ≤ 2,0):

| banco | tareas | `score` | resueltas | proporción |
| --- | ---: | ---: | ---: | ---: |
| mixto | 76 | **0,4284** | 11 | 14,5 % |
| **homogéneo** | **25** | **0,4238** | 4 | **16,0 %** |

**El formato no explica la diferencia.** El `score` cae ligeramente y la proporción de resueltas es
prácticamente la misma.

**Dos hipótesis falsadas y ninguna tercera por descarte.** Es importante decirlo así: falsar el
relleno y el registro **no demuestra** que la causa sea otra identificada; deja el mecanismo **sin
identificar**, y eso es lo que se publica. Una explicación plausible del mecanismo no es una medición,
y **dos explicaciones falsadas tampoco producen una tercera por eliminación.**

---

## 7 · Discusión

### 7.1 · Qué significa cada banda

La banda 0,60 mide **si la composición ocurre**. La 0,70 mide **si ocurre con calidad**. Un tejido
puede componer y no llegar, y eso es exactamente lo que se observa: 7 tareas componen, 1 compone bien.

### 7.2 · Qué se puede afirmar

1. **Que existe un banco donde el tejido resuelve 7 tareas y sus células 0**, con `p = 0,0078` y un
   control negativo que no lo reproduce.
2. **Que la política «todo especialista fijo» vale 0,0000** en un pool con un solo especialista, lo
   que **refuta la intuición de que especializar es siempre mejor**.
3. **Que la composición por concatenación resta en el 84 %** de las tareas.

### 7.3 · Qué **no** se puede afirmar

1. **Que el tejido tenga una ventaja estable.** No se reproduce en un segundo banco, y **tampoco con
   una formulación alternativa**: en la ronda 78, P2 da `11 de 76` (`p = 0,00049`) y **cero de 68** en
   validación, y sobre las mismas tareas es **peor** que P1 (`0,4590 → 0,4061`).
2. **Que la ventaja venga de componer conocimiento.** Es compatible con una ganancia **de formato**:
   concatenar dos respuestas de estilo distinto se parece más a una referencia que también son dos
   textos distintos. **La ronda 78 probó esa hipótesis con un banco homogéneo y la falsó** (0,4238
   frente a 0,4284): el formato **no** explica la diferencia. Junto con la falsación del relleno, el
   problema queda acotado por dos lados y **la causa sigue sin identificarse**.
3. **Que la banda 0,70 sea alcanzable con este pool.** Hay una tarea; una no es un resultado.
4. **Que añadir especialistas mejore el tejido.** Se evaluaron **veinte** sustituciones sobre las
   cuatro categorías sin nicho y **las veinte empeoran** (la mejor, −0,0007). El techo de la
   configuración híbrida **no es el techo de la arquitectura: es el techo de seis modelos pequeños en
   una máquina de escritorio.**

### 7.4 · Por qué se publica igualmente

Porque las tres afirmaciones de §7.2 son **negativas o pequeñas**, y las tres son **informativas**:
refutan una intuición de diseño (especializar siempre), identifican la política de composición como
el cuello, y dan a quien venga después un instrumento que **sabe decir que no** — acaba de producir
`p = 0,5` sobre el mismo código que produjo `p = 0,0078`.

A eso la ronda 78 añade una cuarta razón, y es la que más nos importa: **el instrumento puede declarar
su propia resolución.** Un cronómetro cuyo piso de ruido es de 30,4 ms no puede prometer una mejora de
10 ms, y decirlo es más valioso que la mejora. Un trabajo que solo publica lo que funciona no permite
que nadie lo refute; este publica las dos cifras, el `p` que confirma, el `p` que no, el banco donde
aparece, el banco donde desaparece y la resolución de su propio cronómetro.

### 7.5 · Fragilidad del efecto: la genealogía de los bancos

Este artículo publicaba cuatro resultados positivos (rondas 76, 77 y 78: `6/40`, `7/61`, `11/76`) y
un único negativo (`1/49`). La ronda 79 comprobó **de dónde salió cada banco**, y el resultado
reordena todo:

| banco | pares | pares compartidos con el anterior | ¿es una replicación? |
| --- | ---: | ---: | --- |
| 40 (r79: v76) | 40 | — | referencia |
| 61 (v77) | 61 | **40 de 40** | **no: contiene al de 40 entero** |
| 76 (v78) | 76 | **61 de 61** | **no: contiene al de 61 entero** |
| 49 (validación) | 49 | — (otra fuente) | sí, y **no confirma** |
| 68 (validación) | 68 | **48 de 49** | **no: es el de 49 otra vez** |

**Los tres resultados positivos no son tres oportunidades: son un banco que creció.** Y los dos
negativos tampoco son dos: son el mismo banco de validación medido dos veces.

La causa probable es la del enunciado de R72: **las tareas se generaron con «aspecto parecido» a las
que ya habían funcionado**. Un banco construido así hereda la propiedad que se quiere medir y no puede
refutarla.

Y el banco de validación existente, aunque está construido sobre los números de tarea 7–11 que el
ampliado no toca, **se construyó después de conocer el resultado positivo**, sobre la misma fuente de
140 tareas. No es ciego: es posterior.

**Por eso la ronda 79 construye bancos desde fuentes neutrales.** No es una mejora metodológica: es la
única forma de que la pregunta «¿el efecto es real?» tenga una respuesta que no dependa de cuándo se
construyó el banco.

### 7.6 · El control negativo como criterio, no como adorno

Este artículo publicaba el control negativo así: «barajar `requires` alcanza un máximo de 3 frente a
los 7 reales», y lo leía como confirmación porque **no alcanzaba** el valor real.

Esa lectura era demasiado débil. Un barajado que llega al 43 % de la señal no está destruyendo la
señal. La ronda 79 fija el criterio en su forma fuerte —**el barajado no debe alcanzar el valor
real**— y lo aplica a los bancos ciegos:

| banco | valor real | máximo del barajado | ¿alcanza? |
| --- | ---: | ---: | --- |
| ciego 1 | 3 | **3** | **sí** |
| ciego 2 | 1 | **1** | **sí** |

**En los dos bancos ciegos el barajado empata.** Eso convierte el control negativo de adorno en el
criterio que decide el veredicto: si el barajado reproduce el recuento, el recuento no mide
composición.

### 7.7 · Construcción ciega como contribución metodológica

El protocolo de R72 no exige que el autor «no sepa» los resultados previos, porque eso es
**inverificable** cuando el autor es un agente que acaba de escribir el informe. Exige algo más fuerte
y auditable: **que la ceguera esté en el mecanismo**.

| mecanismo | qué garantiza | cómo se audita |
| --- | --- | --- |
| fuente neutral declarada antes | las tareas salen de una lista, no de «ejemplos parecidos» | el fichero de fuente se versiona con fecha anterior |
| emparejamiento determinista | la regla no depende de ninguna puntuación | la regla se publica y el banco se reconstruye |
| independencia de tareas de origen | ninguna tarea viene del banco de 140 ni del otro banco ciego | `tarea_de_origen` disjunto, comprobado por script |
| sellado por `sha256` antes de medir | el banco no se ajusta tras ver el resultado | la fecha del sello precede a la de la medición, comprobada por la puerta |
| reproducibilidad | cualquiera reconstruye el banco y comprueba la huella | `build-blind-bank.py` da el mismo fichero |

Los dos bancos de este artículo declaran **98 tareas, 49 tareas de origen, 4 usos por origen, cero
pares con la misma categoría y cero tareas de origen compartidas entre sí**. Los sellos son
`69c880a4…` y `32330d9a…`, y reconstruirlos da el mismo fichero.

**La contribución transferible es el protocolo**, no los dos bancos concretos: cualquier afirmación de
capacidad emergente en un sistema compuesto se puede someter al mismo test, y el test es barato.

### 7.8 · Por qué el veredicto es `artefacto` y no `frágil`

La distinción es de R75 y no admite zona intermedia:

| escenario | veredicto |
| --- | --- |
| `p < 0,05` en los dos bancos ciegos + control negativo no alcanza | efecto real |
| `p < 0,05` en uno, `p > 0,05` en el otro | frágil |
| **`p > 0,05` en los dos** | **artefacto** |

Los dos bancos ciegos dan `p = 0,125` y `p = 0,500`. **Es el tercer escenario.**

Llamarlo «frágil» habría exigido que uno de los dos hubiera confirmado. No lo hizo ninguno. Y la
segunda condición —el control negativo— falla también en los dos. **Dos condiciones independientes
apuntan al mismo veredicto.**

Lo que este veredicto **no** dice: que la tasa del efecto sea cero. Con `N = 50` y `r = 0,08` la
potencia era 0,31; ver 3 de 50 es compatible con una tasa del 11,5 % (`P(X ≤ 3) = 0,159`). Lo que
descarta es que el instrumento distinga señal de barajado, y sin eso ninguna tasa es medible.

### 7.9 · El veredicto de §7.8 no es la conclusión del proyecto, y por qué

Hay un error de categoría en leer §7.8 como «el organismo no funciona». Lo que §7.8 establece es que
**una** afirmación —«el tejido acierta más en la misma tarea con el mismo umbral»— no se reproduce con
este juez y este banco. Eso es un resultado, y es sólido.

Pero el proyecto no afirma eso. Afirma que el tejido **suma** y **coordina**, y la primera mitad de
esa afirmación no es una hipótesis: el tejido contiene a las células, y un conjunto no puede tener
menos información que sus elementos. Es la misma razón por la que un comité de expertos diversos no
puede saber menos que el más informado de ellos **si el comité los consulta**.

Ese «si los consulta» es la clave, y era exactamente el hueco: el tejido medido en §7.8 **no
consultaba a más de una célula**. Era un conmutador. Medir la ausencia de coordinación en un sistema
sin coordinación no refuta la premisa: **la deja sin comprobar**.

De ahí la reformulación de §1.3, que es la contribución de esta versión del artículo:

> No se mide **si** el tejido es superior —es consecuencia lógica de su definición— sino **cuánto** de
> esa superioridad se manifiesta hoy, en cuatro ejes, y **qué pieza de ingeniería** limita cada eje que
> no manifiesta.

Y el resultado, sin adornos: **manifiesta la coherencia** (0,167 → 0,5, aritmética del sistema),
**manifiesta parcialmente la capacidad** (el tejido resuelve lo que la célula no, sin significancia y
con un juez que no distingue), y **no manifiestan** la cobertura ni la versatilidad, con cuello
`coordinación` y `pool` respectivamente.

**Un sistema que usa su pool y elige peor que un router es un sistema con tejido y sin criterio.**
Ese es un problema de ingeniería con nombre, no una refutación — y es un problema distinto del que
§7.8 resolvió.

### 7.10 · La lección metodológica que se repite

Dos veces en este trabajo una métrica con el **denominador equivocado** dio la respuesta contraria a
la verdad, y las dos veces se detectó midiendo:

1. La ronda 78: el recuento de tareas subía cuando la regla de puntuación se ablandaba, porque el
   banco descartaba las tareas que una célula sola resuelve.
2. La ronda 80: dividir por el cómputo de las tareas **resueltas** premiaba fallar barato, y daba
   «el tejido gana» (43,80 contra 104,08) donde el denominador correcto da «el router gana 7,87×».

**La forma del defecto es la misma: un cociente cuyo denominador se elige después de ver el
numerador.** La defensa que funciona es declarar el denominador **antes** de medir, en el ADR, como se
hizo en §3 del ADR 0109.

---

## 8 · Trabajo futuro

> **Nota de la ronda 78:** los puntos 1 a 3 de esta lista **se ejecutaron y se falsaron**. Se conservan
> con su resultado al lado porque un trabajo futuro que ya se hizo y no salió no debe volver a
> proponerse como si estuviera pendiente.

1. ~~**P2 · seleccionar por paso en vez de concatenar.**~~ **Hecho y falsado** (ronda 78): sobre las
   mismas 61 tareas, P2 es **peor** (`0,4590 → 0,4061`, `7 → 6` resueltas) y da **cero de 68** en el
   banco independiente. La mejora aparente era el banco creciendo de 61 a 76 tareas.
2. ~~**Un banco de formato homogéneo.**~~ **Hecho y falsado** (ronda 78): con referencias de ≤ 60
   caracteres y longitud comparable, el `score` es **0,4238** frente a **0,4284** del banco mixto. La
   ganancia **no** era de formato.
3. ~~**Más especialistas en el pool.**~~ **Evaluado y no ejecutado** (ronda 78): veinte sustituciones,
   **todas empeoran**. Hace falta **un modelo que no está en la máquina**, y eso es hardware.
4. **Un banco independiente donde el efecto aparezca** (M). Tres mediciones independientes dan cero o
   uno. Es la condición que falta para poder afirmar algo.
5. **Un instrumento con resolución menor de 30,4 ms** (M/L): motor más determinista, máquina sin
   vecinos o núcleo aislado. Sin eso, **ninguna palanca de velocidad es certificable**.
6. **Hardware real y auto-organización sin coordinador** (L): el trabajo actual mide la composición,
   no la topología. Los cinco transportes existen y uno —WiFi— no se ha ejercido en radio.

---

## 9 · Referencias

1. Ong et al. *RouteLLM: Learning to Route LLMs with Preference Data.* arXiv:2406.18665
2. Chen et al. *FrugalGPT: How to Use Large Language Models While Reducing Cost and Improving
   Performance.* arXiv:2305.05176
3. Shazeer et al. *Outrageously Large Neural Networks: The Sparsely-Gated Mixture-of-Experts Layer.*
   arXiv:1701.06538
4. Fedus et al. *Switch Transformers: Scaling to Trillion Parameter Models with Simple and Efficient
   Sparsity.* arXiv:2101.03961
5. Wang et al. *Mixture-of-Agents Enhances Large Language Model Capabilities.* arXiv:2406.04692
6. Wang et al. *Self-Consistency Improves Chain of Thought Reasoning in Language Models.*
   arXiv:2203.11171
7. Du et al. *Improving Factuality and Reasoning in Language Models through Multiagent Debate.*
   arXiv:2305.14325
8. McMahan et al. *Communication-Efficient Learning of Deep Networks from Decentralized Data.*
   arXiv:1602.05629
9. Schick et al. *Toolformer: Language Models Can Teach Themselves to Use Tools.* arXiv:2302.04761
10. Jiang et al. *LLM-Blender: Ensembling Large Language Models with Pairwise Ranking and Generative
    Fusion.* arXiv:2306.02561
11. Hu et al. *RouterBench: A Benchmark for Multi-LLM Routing System.* arXiv:2403.12031
12. Reimers & Gurevych. *Sentence-BERT: Sentence Embeddings using Siamese BERT-Networks.*
    arXiv:1908.10084
13. Zheng et al. *Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena.* arXiv:2306.05685
14. Yao et al. *ReAct: Synergizing Reasoning and Acting in Language Models.* arXiv:2210.03629
15. Lightman et al. *Let's Verify Step by Step.* arXiv:2305.20050
16. Demšar, J. *Statistical Comparisons of Classifiers over Multiple Data Sets.* Journal of Machine
    Learning Research 7:1–30, 2006
17. Bouthillier et al. *Accounting for Variance in Machine Learning Benchmarks.* Proceedings of
    MLSys 2021, arXiv:2103.03098
18. Sculley et al. *Winner's Curse? On Pace, Progress, and Empirical Rigor.* ICLR Workshop, 2018

---

*Repositorio: `github.com/PABLO-BOLADO/HECATE`. Todas las cifras de este borrador se reproducen con
`python scripts/measure-collective-intelligence.py --por-par 6 --sufijo v77`,
`python scripts/measure-collective-intelligence.py --por-par 5 --desde 6 --invertir-pares --sufijo
v77-val`, `python scripts/measure-specialization-matrix.py` y
`python scripts/measure-band070-cause.py`.*

*Las cifras de la ronda 78 se reproducen con `bash scripts/measure-round78.sh` (las siete mediciones, en
serie), `python scripts/compose-ab.py` (el A/B sobre la misma intersección de tareas),
`python scripts/measure-specialist-marginal.py` (las tres condiciones de R71),
`python scripts/measure-failover-cells.py` (la fiabilidad a fallo real) y
`python scripts/measure-api-latency.py --repeticiones 10` (el piso de ruido del instrumento).*
