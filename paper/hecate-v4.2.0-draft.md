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

En un banco de **61 tareas compuestas** construidas para que ninguna célula individual las resuelva,
el tejido resuelve **7** y la mejor célula **0** (test de pares discordantes, `p = 0,0078`). El
control negativo —barajar la etiqueta de capacidad de cada paso, 20 veces— alcanza un máximo de **3**
frente a los 7 reales. Sin embargo:

- en un **segundo banco de 49 tareas** del mismo pool, el resultado **no se reproduce** (1 de 49,
  `p = 0,50`);
- la **banda alta** de calidad (0,70) queda en **1 de 61**;
- y la composición por concatenación **resta** en **51 de 61** tareas respecto a la media de sus
  partes (holgura mediana −0,1619).

Concluimos que **la emergencia medida depende del banco**, que la política de composición es la causa
identificada del techo, y que la afirmación fuerte no está sostenida por estos datos.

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

1. **Que el tejido tenga una ventaja estable.** No se reproduce en un segundo banco.
2. **Que la ventaja venga de componer conocimiento.** Es compatible con una ganancia **de formato**:
   concatenar dos respuestas de estilo distinto se parece más a una referencia que también son dos
   textos distintos.
3. **Que la banda 0,70 sea alcanzable con este pool.** Hay una tarea; una no es un resultado.

### 7.4 · Por qué se publica igualmente

Porque las tres afirmaciones de §7.2 son **negativas o pequeñas**, y las tres son **informativas**:
refutan una intuición de diseño (especializar siempre), identifican la política de composición como
el cuello, y dan a quien venga después un instrumento que **sabe decir que no** — acaba de producir
`p = 0,5` sobre el mismo código que produjo `p = 0,0078`.

---

## 8 · Trabajo futuro

1. **P2 · seleccionar por paso en vez de concatenar** (M). El cuello está identificado en la
   política, no en el pool: el pool tiene material de 0,70 en 30 de 122 pasos, con máximo 1,0000.
2. **Un banco de formato homogéneo** (S): dos pasos con el **mismo** estilo de respuesta. Si el
   tejido sigue ganando ahí, la composición es real; si deja de ganar, la ganancia era de formato.
3. **Más especialistas en el pool** (M): con un solo especialista, A vale 0 y la comparación A/C no
   informa. Es la medición más informativa que falta.
4. **Hardware real y auto-organización sin coordinador** (L): el trabajo actual mide la composición,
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

---

*Repositorio: `github.com/PABLO-BOLADO/HECATE`. Todas las cifras de este borrador se reproducen con
`python scripts/measure-collective-intelligence.py --por-par 6 --sufijo v77`,
`python scripts/measure-collective-intelligence.py --por-par 5 --desde 6 --invertir-pares --sufijo
v77-val`, `python scripts/measure-specialization-matrix.py` y
`python scripts/measure-band070-cause.py`.*
