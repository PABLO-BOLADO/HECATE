# Composición por paso: el progreso era el banco, no la fórmula

- **Fecha:** 2026-11-06
- **Regla:** R69 · [ADR 0094](../../adr/0094-composition-by-step.md) · [ADR 0098](../../adr/0098-homogeneous-format-bank.md)
- **Reproducir:** `bash scripts/measure-round78.sh` y después `python scripts/compose-ab.py`
- **Artefacto:** [`examples/composition-ab-v78.json`](../../../examples/composition-ab-v78.json)

## 1 · El resultado, en una línea

**Ninguna de las cuatro formulaciones gana.** Y el motivo por el que parecía que P2 ganaba es el
hallazgo de la ronda: **P2 conserva 76 tareas donde P1 conserva 61**, y la mejora aparente estaba
entera en las 15 tareas extra.

## 2 · La tabla del A/B, con el tamaño de cada banco delante

| formulación | tareas | `score` tejido | resueltas ≥ 0,60 | cobertura ≥ 0,70 | `p` | control máx |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **P1** · concatenar | **61** | **0,4590** | 7 | **1** | 0,00781 | 3 |
| **P2** · por paso | **76** | 0,4284 | 11 | 0 | **0,00049** | 3 |
| **P3** · primera frase | 61 | 0,4400 | 5 | 0 | 0,03125 | 3 |
| **P4** · por confianza | 76 | 0,4284 | 11 | 0 | 0,25000 | 3 |

**Leer esa tabla sin mirar la columna «tareas» lleva a la conclusión contraria a la verdadera.** P2
tiene más resueltas (11 contra 7) porque tiene **más tareas**. La pregunta correcta es otra.

**Aviso sobre la fila de P4, porque se puede leer mal.** La columna «resueltas» sale de la
configuración `hibrido`, que **siempre enruta por perfil de experto**; lo que cambia con
`--formulacion` es cómo se **puntúa**. P4 es la excepción: además cambia **quién elige la célula**
—la confianza declarada— y por eso su tejido propio resuelve **2**, no 11. Los 11 de la fila son el
enrutado por perfil con la puntuación de P4. **La cifra que mide P4 es 2**, y es la que se usa en §5.

## 3 · La comparación que vale: sobre las mismas tareas

| banco | tareas comunes | `score` P1 | `score` P2 | resueltas P1 | resueltas P2 |
| --- | ---: | ---: | ---: | ---: | ---: |
| ampliado | **61** | **0,4590** | **0,4061** | **7** | **6** |
| validación | 48 | **0,3875** | **0,3167** | **1** | **0** |

**Sobre las mismas tareas, P2 es PEOR en los dos bancos.** En el ampliado pierde 0,0529 de `score` y
una tarea resuelta; en validación pierde 0,0708 y la única tarea que P1 resolvía.

### Por qué los bancos tienen tamaños distintos, y por qué eso no es un detalle

El arnés descarta las tareas que **alguna célula sola** resuelve, porque ahí no hay nada que medir.
P2 es una regla de puntuación más **blanda** —puntúa cada paso contra su referencia en vez de exigir
que un texto único se parezca a dos referencias a la vez—, así que **más tareas superan el filtro**:
76 en vez de 61.

Eso **no es una mejora, es un cambio de denominador.** Y es exactamente el tipo de cosa que hace que
un número suba sin que el sistema mejore. Se publica la comparación pareada justamente para que nadie
pueda leer el 11 contra el 7 y creer que hay progreso.

## 4 · Por qué P2 no gana aunque tenga el mejor `p`

`p = 0,00049` es, con diferencia, el mejor de los cuatro. **Y no significa lo que parece.**

La prueba es de **signos sobre pares discordantes**: de las tareas en que una política resuelve y la
otra no, cuántas caen del lado del tejido. En P2, `discordantes = 11` y `solo_tejido = 11`: **todas
las discordantes caen del mismo lado**, de ahí el `p` minúsculo.

Pero **P2 mide 76 tareas y su mejor célula sola resuelve 0**. Es decir: el `p` solo dice «cuando una
de las dos resuelve, es el tejido», y eso es cierto en P2 y en P1. Lo que **no** dice es que el tejido
sea mejor que en P1, porque son bancos distintos. **Un `p` pequeño sobre un denominador que cambió no
es evidencia de mejora.**

## 5 · P3 y P4

| | qué hace | resultado | lectura |
| --- | --- | --- | --- |
| **P3** | pasa la primera frase de cada paso | 0,4400 · 5 resueltas · `p = 0,03125` | **mejor que P2 en `score`**, peor que P1, y con una sola tarea por encima de 0,70 menos |
| **P4** | elige la célula por **confianza declarada** | **2 resueltas** de 76 · `p = 0,25` | la confianza **no es señal de enrutado**: 2 frente a 11 eligiendo por perfil |

**P4 es el resultado más limpio de la ronda, y es negativo.** Sustituir el perfil de experto por la
confianza que la célula declara **hunde las resueltas de 11 a 2**. Un modelo que dice «estoy seguro»
no está diciendo «voy a acertar», y aquí se mide: la confianza como criterio de enrutado vale **una
quinta parte**.

## 6 · El banco de formato homogéneo (F4): la hipótesis del registro, falsada

Criterio declarado antes de medir ([ADR 0098](../../adr/0098-homogeneous-format-bank.md)): referencias
de **≤ 60 caracteres** y razón de longitudes **≤ 2,0**.

| banco | tareas | `score` | resueltas | `p` |
| --- | ---: | ---: | ---: | ---: |
| **mixto** (P2, ampliado) | 76 | **0,4284** | 11 | 0,00049 |
| **homogéneo** (P2) | **25** | **0,4238** | 4 | 0,06250 |

**El formato no explica la diferencia.** El `score` cae ligeramente (0,4284 → 0,4238) y la proporción
de resueltas es prácticamente la misma: **4 de 25 = 16 %** frente a **11 de 76 = 14,5 %**.

Junto con que la ronda 77 ya falsó la explicación del relleno, esto **acota el problema por dos
lados**: no es el relleno, no es el registro. **La concatenación resta por algo que sigue sin
identificarse, y eso es lo que se publica.** Una explicación plausible del mecanismo no es una
medición, y dos explicaciones falsadas tampoco producen una tercera por descarte.

## 7 · Por tipo de tarea: dónde compone y dónde no

Tareas resueltas (≥ 0,60) por pareja de categorías, sobre las 61 tareas comunes:

| pareja | n | P1 | P2 |
| --- | ---: | ---: | ---: |
| creatividad + depuración | 11 | **2** | 1 |
| código + razonamiento | 10 | 1 | 1 |
| creatividad + razonamiento | 10 | 1 | 1 |
| creatividad + uso_herramientas | 10 | 1 | 1 |
| depuración + razonamiento | 10 | 1 | 1 |
| conocimiento + depuración | 10 | 1 | **0** |
| código + depuración | 10 | 0 | **1** |
| código + matemáticas | 10 | 0 | **1** |
| código + uso_herramientas | 8 | 0 | **1** |
| creatividad + matemáticas | 9 | 0 | **1** |
| depuración + matemáticas | 9 | 0 | **1** |
| depuración + uso_herramientas | 11 | 0 | **1** |
| código + conocimiento | 9 | 0 | 0 |
| conocimiento + creatividad | 10 | 0 | 0 |

**Seis parejas van a favor de P2 y dos a favor de P1**, pero el total empata a 7 contra 6 porque la
única pareja con dos aciertos en P1 (creatividad + depuración) pesa más.

**Las dos parejas en cero en las dos formulaciones son informativas:** `código + conocimiento` y
`conocimiento + creatividad` no componen de ninguna manera. Son 19 tareas de 61 —**el 31 % del
banco**— donde la composición no aporta **nada**, ni por concatenación ni por paso.

## 8 · El veredicto, y qué se adopta

**No se adopta ninguna formulación nueva.** El criterio escrito antes de medir era
`score(P2) > score(P1) + 0,03` **y** no bajar resueltas **y** no empeorar en validación. Las tres
condiciones fallan:

| condición | resultado |
| --- | --- |
| Δ `score` ≥ +0,03 | **−0,0529** (falla) |
| las resueltas no bajan | 7 → **6** (falla) |
| no empeora en validación | 0,3875 → **0,3167** (falla) |

**P1 sigue siendo la formulación activa**, no por preferencia sino porque las alternativas se midieron
y no ganaron. Y **P2 queda implementada y publicada** para que la próxima ronda pueda partir de ella
en vez de reescribirla.

## 9 · Lo que este informe NO dice

- **No dice que P2 sea mala idea.** Dice que **no supera a P1 en estos dos bancos**. La formulación
  mide enrutado, no síntesis, y el enrutado por perfil ya lo hace P1.
- **No dice que el tejido no componga.** Dice que, con la regla de puntuación que se le aplique,
  **no supera a la mejor célula sola** en el banco independiente —igual que en la ronda 77—.
- **No dice que el formato o el relleno sean irrelevantes en general.** Dice que **en este banco y con
  este juez**, ninguno de los dos explica la resta. Las dos hipótesis se falsaron con cifras.
