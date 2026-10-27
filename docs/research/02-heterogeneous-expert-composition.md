# 02 · Composición de expertos heterogéneos

> **Pregunta que responde este documento:** ¿se pueden mezclar expertos que vienen de modelos
> distintos, y en qué condiciones? ¿Hay que entrenar IAs propias o basta con el ecosistema open
> source?
>
> **Aviso sobre las citas.** Los papers que se nombran vienen del resumen de investigación del
> encargo (`[BRIEFING]`) y **no se han podido verificar bibliográficamente en esta sesión**. Todo
> lo que se afirma sobre el repositorio va marcado `[REPO]` con ruta y línea. **Ninguna cita
> `[BRIEFING]` debe publicarse como si estuviera verificada.**

---

## 1. La respuesta corta

**Sí se pueden mezclar expertos de modelos distintos, pero no promediando pesos a ciegas.** Lo que
se puede o no se puede depende de una sola variable: **si los expertos comparten arquitectura**.

- **Misma arquitectura, checkpoints distintos** → se puede, con fusión *layer-aware* y alineación
  funcional. Es el caso barato.
- **Familias arquitectónicas distintas** → se puede, pero cada cruce necesita un adaptador
  entrenado. Es el caso caro.
- **Expertos congelados + router aprendido** → se puede sin tocar los expertos, entrenando solo
  las *stitch layers*. Es el caso intermedio.

Y la conclusión operativa: **no hace falta entrenar modelos desde cero.** El ecosistema open
source es el insumo; lo que hay que construir es el **router** que decide quién atiende qué.

---

## 2. Los tres regímenes

| Régimen | Referencia `[BRIEFING]` | Requisito técnico | Coste | Riesgo principal |
| --- | --- | --- | --- | --- |
| **A. Misma arquitectura, checkpoints dispares** | Symphony-MoE (AAAI 2026) | Backbone compartido por fusión *layer-aware* + **alineación funcional basada en activaciones**. Sin entrenamiento inicial | Entrenamiento post-hoc del router | **Promediar pesos sin alinear degrada severamente.** La alineación no es opcional |
| **B. Familias arquitectónicas distintas** | NinaXander (sep 2026) | Un **adaptador latente compartido por cada cruce de familia**, entrenado con los dos modelos congelados | Un adaptador por par de familias | El adaptador es un cuello de botella; hay que entrenarlo y validarlo por tarea |
| **C. Expertos congelados + router aprendido** | BTS / Nexus (ACL 2025) | *Stitch layers* entre cada experto congelado y un **seed model** común | Entrenamiento ligero de las stitch layers | Requiere un seed model común; los expertos no se tocan |

### 2.1 Por qué el régimen A es el barato

Si todos los expertos vienen de la misma familia (por ejemplo Qwen2.5), las capas homólogas
tienen las mismas formas y la misma semántica posicional. La fusión *layer-aware* puede construir
un backbone compartido y la alineación funcional corrige el desalineamiento de parámetros **sin
entrenamiento inicial**. `[BRIEFING]`

El riesgo concreto, y es el que mata proyectos: **dos checkpoints de la misma arquitectura pueden
tener sus neuronas permutadas**. La capa $i$ del modelo A y la capa $i$ del modelo B no
representan lo mismo; promediarlas da un modelo peor que cualquiera de los dos. La alineación
funcional basada en activaciones es lo que detecta y corrige esa permutación. Sin ella, «mezclar»
es un error silencioso: el modelo arranca, responde, y es peor. `[BRIEFING]` + `[HIPÓTESIS]` sobre
la magnitud en HECATE.

### 2.2 Por qué el régimen B es caro pero real

Con familias distintas las formas no coinciden, así que no hay nada que promediar. El adaptador
latente compartido conecta las capas de los modelos congelados. Funciona, pero **cada cruce de
familia añade un adaptador que hay que entrenar**: con $F$ familias, el número de adaptadores
crece como $O(F^2)$ si se quieren todos los pares, o $O(F)$ si se adopta una familia como *hub*.

**Para HECATE esto se traduce en una regla de producto:** cross-family solo si hay un caso de uso
que lo justifique, y en ese caso la topología debe ser de estrella (una familia hub), no de malla.

### 2.3 Por qué el régimen C es el más conservador

Los expertos no se tocan. Lo único que se entrena son las stitch layers que los conectan a un seed
model. Es el régimen con menos riesgo de degradación y el más fácil de auditar, porque cada
experto sigue siendo **byte a byte** el publicado. `[BRIEFING]`

---

## 3. Qué existe hoy en HECATE `[REPO]`

Esta sección es la que separa «research» de «diagnóstico». El repositorio ya tiene **tres** formas
de combinar modelos, y **ninguna es la de los tres regímenes de arriba**.

| Mecanismo | Dónde | Qué hace exactamente | ¿Es composición de expertos distintos? |
| --- | --- | --- | --- |
| **Composición de salidas** | `python/hecate/growth/compose.py:60-90`, `:125-170` | $\hat{y} = \sum_i w_i \cdot f_i(x)$ con $w_i \propto 1/\text{error}_i$ (suelo `DEFAULT_FLOOR = 0.05`, `:34`). La cabecera del módulo lo dice: «**Componer no es fusionar** … se combinan sus **salidas**, no sus pesos» (`:1-19`) | **Sí, pero sin router:** pesos fijos calculados en una tarea de calibración, aplicados a todas las consultas |
| **MoE por promedio de logits** | `python/hecate/telomerase/growth.py:124-200` | `substrate(x)` una vez, luego $\sum_i \text{expert}_i(h)\cdot w_i$; pesos uniformes si no se pasan (`:151-152`), normalizados si sí (`:154-158`) | **Sí, pero denso:** se evalúan todos los expertos siempre. No hay gate ni top-k |
| **Media de adaptadores LoRA** | `python/hecate/telomerase/merge.py:107-163` | $\Delta = \sum_i w_i (B_i A_i)$, refactorizado por SVD truncada (`:166-192`), con informe de degradación por tarea | **No:** exige el **mismo** `base_model`, los **mismos** nombres de tensor (`:135-137`) y las **mismas** formas (`:138-141`) |
| **FedAvg de adaptadores** | `python/hecate/telomerase/federated.py:40-75`, `:78-163` | Media ponderada por `samples`; **rechaza** explícitamente `base_model` distinto (`:100-107`) | **No:** es lo contrario, prohíbe mezclar bases |

Y lo que **no** existe, con evidencia negativa:

| Capacidad | Búsqueda | Resultado |
| --- | --- | --- |
| Fusionar pesos de dos checkpoints | `merge_models\|model_merge\|slerp\|ties\|dare\|weight_average` | 0 coincidencias en `python/hecate/**` |
| Stitching / empalme de capas entre modelos | `stitch\|splice` | 0 coincidencias en `python/hecate/**` ni en `crates/core/**` |
| Adaptador entre familias | — | **bloqueado por comprobación** en `federated.py:100-107` |
| Router condicionado por la consulta | `embedding\|classifier\|intent` en `crates/core/**` | solo etiquetas de tarea del catálogo (`model_zoo.rs:158,399,471,485`) |

### 3.1 El diagnóstico en una frase

> HECATE **ya sabe combinar modelos distintos a nivel de salida** (suma ponderada, con un informe
> de si la composición supera al mejor especialista, `compose.py:162-168`) y **sabe fusionar
> adaptadores del mismo modelo** con criterio de aceptación. Lo que **no** sabe es (a) decidir por
> consulta a quién preguntar y (b) fusionar o conectar pesos de modelos distintos. El régimen A y
> el C del capítulo 2 son precisamente esos dos huecos.

### 3.2 Un dato medido que hay que mirar dos veces

`docs/benchmarks/growth.md:48-52` reporta composición **1,054** frente al mejor especialista
**1,110** (especialistas en 1,182 / 1,270 / 0,977). Es decir: **la composición es peor que el
mejor especialista**. El resultado está publicado con honestidad, y es exactamente lo que la
literatura de MoE predice cuando no hay gate: sumar expertos sin saber cuál toca diluye al bueno.
Ese número es el mejor argumento interno a favor de un router condicionado, y conviene citarlo
como tal en lugar de esconderlo.

---

## 4. La pregunta de las IAs propias

**No hace falta entrenar modelos desde cero.** `[BRIEFING]`

La formulación de BTS/Nexus citada en el encargo es literal: un ecosistema open source donde cada
usuario **ensambla continuamente su propio MoE-mix** a partir de multitud de modelos densos. Lo que
sí hace falta es un **router que sepa qué experto atiende qué consulta**.

El argumento de Skill-MoE / Symbolic-MoE (ICML 2026) `[BRIEFING]`: selección **a nivel de
instancia** por *skills* inferidas, **gradient-free**, 16 expertos en una sola GPU, **+8,15 %
absoluto**. Tres cosas de ahí importan para HECATE:

1. **A nivel de instancia**, no de tarea. La unidad de decisión es la consulta concreta, no la
   etiqueta «chat» o «embedding» que hoy usa `selector.rs:143` (`TaskSpec.task`).
2. **Gradient-free.** Se puede añadir un experto sin reentrenar el router. Para un sistema que ya
   tiene `GrowthAction::AddExpert` (`growth.rs:56-64`), eso es la pieza que falta para que añadir
   un experto sea seguro.
3. **Batch por experto.** Con 16 expertos en una GPU, el truco es agrupar peticiones por experto
   para no recargar modelos. Es un requisito de **planificación**, no de modelado: encaja con
   `mesh-scheduler`, no con el plano de datos.

> **Hipótesis a validar `[HIPÓTESIS]`:** un router gradient-free por skills, aplicado al
> `MixtureOfExperts` de `growth.py:124`, debe superar el 1,054 actual en la misma tarea de
> `growth.md:48`. Si no lo supera, el router no aporta y hay que decirlo.

---

## 5. Tabla de decisión (la que el usuario tiene que aprobar)

| Caso | Política propuesta | Referencia | Coste | Riesgo | ¿Recomendada por defecto? |
| --- | --- | --- | --- | --- | --- |
| Todos los expertos de la misma familia (Qwen2.5) | **Symphony-MoE**: backbone compartido + alineación funcional por activaciones | `[BRIEFING]` | Medio | Alinear mal degrada en silencio | **Sí** |
| Expertos de familias distintas | **NinaXander**: un adaptador latente por cruce, topología en estrella | `[BRIEFING]` | Alto | $O(F)$ adaptadores que entrenar y validar | Solo con caso de uso |
| Expertos congelados + router aprendido | **BTS**: stitch layers sobre un seed model | `[BRIEFING]` | Bajo-medio | Necesita seed model común | Sí, como **paso previo** al régimen A |
| Composición de salidas (lo que ya hay) | Mantener como *baseline* medido | `[REPO]` `compose.py:125` | Nulo | Es peor que el mejor especialista (1,054 vs 1,110) | Como suelo, no como objetivo |

### Recomendación por defecto

**Misma familia + Symphony-MoE**, con BTS como paso intermedio si se quiere añadir valor antes de
tocar pesos. Justificación en tres puntos:

1. **Es el régimen con menos adaptadores nuevos.** Cero para el caso homogéneo, frente a $O(F)$
   del cross-family. En un proyecto de un solo desarrollador con un solo equipo medido, el coste
   de mantenimiento manda.
2. **El repositorio ya está preparado para el caso homogéneo.** `model_zoo` trabaja con variantes
   del **mismo** modelo (`catalog.py:130-236`), y `merge.py` ya exige mismo `base_model` y mismas
   formas. La familia única es la hipótesis que el código ya asume.
3. **El cross-family exige un adaptador entrenado por par, y HECATE no tiene ni un segundo modelo
   cargado.** `docs/benchmarks/final.md:53,65` declara que vLLM y MLC no están instalados y que
   ningún perfil está medido. Prometer cross-family hoy sería prometer algo que no se puede
   ni empezar a medir.

### Condición de reapertura para el cross-family

Se adopta NinaXander cuando **se cumpla todo**:

1. Exista al menos un segundo modelo de **familia distinta** servido por un nodo real (no un
   perfil declarado).
2. Haya una tarea medida en la que el experto de la otra familia gane al de la familia base por
   **más margen que el coste del adaptador**.
3. Exista una medición de la degradación del adaptador por tarea, con la misma disciplina que
   `telomerase/merge.py:226` (informe con `MAX_DEGRADATION = 0.05`).

Sin las tres, cross-family es un ADR prematuro y se queda como `Abierto`.
