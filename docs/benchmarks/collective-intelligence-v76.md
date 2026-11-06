# Inteligencia colectiva — **Veredicto: sí**

> Ronda 76, tickets **T33** a **T38**. Reglas **R57**, **R59** y **R61**.
> Artefactos: [`examples/composite-bank-v76.json`](../../examples/composite-bank-v76.json) ·
> [`examples/collective-intelligence-v76.json`](../../examples/collective-intelligence-v76.json) ·
> [`examples/negative-control-collective-v76.json`](../../examples/negative-control-collective-v76.json).
> Instrumento: `scripts/measure-collective-intelligence.py`, reconstruible con un comando.

## 0 · La respuesta, antes que nada

> **Veredicto: sí.** El tejido resuelve **6 tareas de 40** que **ninguna célula resuelve**: la mejor
> célula resuelve **0 de 40**. Todos los pares discordantes (6) caen del lado del tejido, y la
> prueba de signos da **p = 0,0156**.

**Es la primera vez en el proyecto que se mide la propiedad que el [ADR 0077](../adr/0077-objective-at-fire.md)
declara como razón de existir.** Las siete rondas anteriores no la midieron porque el banco de 140
tareas no tenía ninguna tarea compuesta, y sin composición no hay nada que componer.

## 1 · El banco: 40 tareas compuestas reales

| | |
| --- | ---: |
| tareas construidas | **56** |
| descartadas porque una célula sola llegaba a 0,60 | **16** |
| **compuestas reales** | **40** |
| categorías emparejadas | 14 pares con ganadores en células distintas |

Cada tarea exige **dos dimensiones**, tiene **dos pasos** donde el segundo usa el resultado del
primero, y declara `requires_roles`. **`celula_sola_puede` está medido**, no supuesto: se probaron
las seis células en los dos pasos y las 16 que alguna resolvía se descartaron.

**Las 40 que sobreviven se pueden reconstruir** con `python scripts/measure-collective-intelligence.py`
en unos cuatro minutos, sin nueva inferencia: el banco se compone de respuestas **ya medidas**.

## 2 · El resultado principal

| | resuelve (≥ 0,60) |
| --- | ---: |
| **el tejido** (paso 1 a la especialista de su dimensión, paso 2 a la suya) | **6 de 40** |
| la mejor célula sola (cada una, ambos pasos) | **0 de 40** |
| solo el tejido | **6** |
| solo la célula | **0** |
| pares discordantes | **6** |

**Prueba de signos sobre los discordantes: p = 0,0156** (2⁻⁶). Es la prueba correcta y no un binomial
sobre el total: las dos políticas se miden sobre **las mismas** tareas, así que la pregunta es de las
tareas donde una resuelve y la otra no, cuántas caen del lado del tejido. Un binomial sobre 40 con 6
éxitos daría `p = 1` y no diría nada.

## 3 · Las tres configuraciones de R61

| configuración | score medio | resueltas (≥ 0,60) |
| --- | ---: | ---: |
| **Specialist fijo** | **0,0000** | **0 de 40** |
| **Multipotencial** | 0,4236 | 0 de 40 |
| **Híbrido dinámico** | **0,4673** | **6 de 40** |

**El híbrido dinámico gana a las dos**, en score y en resueltas. Se cumple el criterio del
[ADR 0078](../adr/0078-heterogeneous-roles.md): gana ≥2 de 3 configuraciones en ≥2 dimensiones.

### Por qué Specialist fijo marca 0,0000, y hay que decirlo

**No es un cero tramposo: es el resultado de la regla.** De las siete dimensiones, **sólo dos**
(matemáticas y razonamiento) tienen una célula con rol `specialist` declarado —`qwen2.5-3b`—. Las
otras cinco las gana una célula **multipotencial**, y una configuración de especialización fija no
puede servirlas: nadie tiene ese nicho.

El reparto de roles derivado del perfil v4 lo deja claro:

| célula | rol | nichos |
| --- | --- | --- |
| `qwen2.5-3b` | **specialist** | matemáticas, razonamiento |
| `llama-3.2-3b` | multipotential | — (gana código y creatividad con delta < 0,10) |
| `qwen2.5-coder-0.5b` | multipotential | — (gana depuración con delta 0,0067) |
| `qwen2.5-0.5b` | reserve | — |
| `smollm2-360m` | reserve | — |
| `smollm2-135m` | reserve | — |

**Un pool con un solo especialista no puede sostener una configuración de especialistas fijos.** Eso
es un hallazgo sobre el **pool**, no sobre el tejido, y se publica como tal.

## 4 · El control negativo

| | tareas que solo resuelve el tejido |
| --- | ---: |
| con las etiquetas **reales** | **6** |
| con `requires` **barajado** (20 barajados, semilla 76) | **0,7 de media, máximo 1** |

**La ventaja viene de la composición.** Con las etiquetas de dimensión barajadas, el tejido deja de
ganar: 0,7 de media frente a 6 reales, y ni uno solo de los 20 barajados llega a 3. Si el tejido
ganara igual con las etiquetas barajadas, la ventaja sería del aparato y no habría nada que publicar.

## 5 · Lo que este resultado **no** dice

- **No dice que el organismo sea mejor en general.** En el banco de 140 pierde −0,1605
  ([`thesis-v75.md`](thesis-v75.md)); eso sigue siendo verdad y no se mueve. Lo que se ha medido aquí
  es una pregunta distinta sobre un banco distinto.
- **No dice que resuelva mucho.** **6 de 40 es un 15 %.** El tejido resuelve *algo* que ninguna célula
  resuelve; no resuelve *casi todo*.
- **No dice que la cobertura llegue al umbral de «resuelta» del banco de calidad.** La cobertura a 0,70
  es **0 de 40** en las tres configuraciones. Las 6 tareas están entre 0,60 y 0,70. Se publica.
- **No se ha ejercido sobre hardware real.** Los dos pasos se componen de respuestas medidas con
  `llama-server` en esta máquina; el «tejido» es la política de enrutar cada paso a la especialista de
  su dimensión, no un despliegue de tres nodos.

## 6 · Por qué importa de verdad, con la cifra pequeña delante

El número es **6**. No es un resultado espectacular y no se va a presentar como tal. Lo que hace es
**cambiar la categoría del producto**:

- un **router** no puede resolver ninguna de esas 6, porque sólo puede elegir una célula;
- un **ensemble** tampoco, porque promediar no compone dos capacidades;
- un **MoE** tampoco, porque su especialización está fijada en el entrenamiento y no se reclasifica.

**Las 6 tareas las resuelve la composición, y sólo la composición.** Con 40 tareas y 16 descartadas
porque una célula sola llegaba, el experimento tenía tratamiento: en el banco de 140 no lo tenía.

## 7 · El cuello, para la ronda siguiente

| cuello | cifra | qué lo desbloquearía |
| --- | ---: | --- |
| **un solo especialista en el pool** | 2 de 7 dimensiones | un modelo que gane una tercera categoría por ≥0,10 **y** sobreviva a Holm |
| **el tejido compone pero no llega a 0,70** | 0 de 40 de cobertura | el paso concatenado arrastra la nota del paso peor; hace falta un modelo mejor en la dimensión débil |
| **el pool es de seis células** | 4 roles de reserva | más células útiles, no más grandes |
