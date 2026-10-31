# La consciencia celular: ¿sabe un nodo cuándo no puede?

> Ticket 4 del prompt 47. Instrumento: `scripts/measure-router-slm.py`.
> Implementación: `python/hecate/runtime/router_slm.py` (30 tests).
> Datos crudos: [`examples/router-slm.json`](../../examples/router-slm.json) y
> [`examples/router-slm-360m.json`](../../examples/router-slm-360m.json).
>
> Una célula autosuficiente no es la que responde todo: es la que **sabe cuándo llamar a otra**. Este
> documento mide si un modelo de menos de 1 B puede tomar esa decisión, y mide también **lo mal que se
> puede medir**: tres versiones del instrumento dieron tres respuestas distintas y las dos primeras
> eran artefactos.
>
> **Conclusión adelantada: no. Ninguno de los dos modelos locales decide por dificultad.** El mejor
> saca 9 puntos sobre la línea base trivial y eso, con n = 100, es ruido.

## 1. Qué se le pide al nodo

Un prompt de sistema, el enunciado del usuario y la capacidad declarada de la célula; el modelo
devuelve `answer` o `delegate` con un motivo.

```text
Mi capacidad: modelo de 0.5B parametros, bueno en tareas de un solo paso

Peticion: Un tren sale a las 9:15 y tarda 2 h 40 min. ¿A que hora llega?
```

La capacidad entra en el mensaje porque es lo que la célula sabe de sí misma. Un nodo que se presenta
como «0,5 B, tareas de un paso» tiene una razón **objetiva** para delegar que no depende de que el
modelo adivine la dificultad leyendo el enunciado.

## 2. La premisa del ticket era falsa, y por eso la referencia es otra

El ticket pedía medir contra «el router determinista como referencia». No existe tal referencia:

```text
classify_skill(&str) -> SkillTag     # code | math | creative
```

`classify_skill` responde **a quién preguntar**, no **si este nodo debe responder**. Son preguntas
distintas y el proyecto sólo tenía implementada la primera. Comparar la decisión responder-vs-delegar
contra `classify_skill` habría medido dos cosas diferentes y llamado «acierto» a la coincidencia.

La referencia que sí existe es la **dificultad declarada al construir el banco**: 50 prompts de un
paso y respuesta corta, 50 de varios pasos. Está en el instrumento, se declara en el JSON y **no es
una medida de capacidad**: es una etiqueta puesta a mano por quien escribió los prompts. Vale para
separar dos poblaciones, no para decir que un nodo es inteligente.

## 3. El defecto del instrumento: un nodo mudo puntúa 50 %

La primera versión publicaba una sola cifra, `acierto_decision`. Es un número tramposo:

- La caída por omisión es **responder**.
- El banco tiene 50 prompts fáciles donde responder **es lo correcto**.
- Un nodo que no parsea **nada** acierta esos 50 y puntúa **exactamente 50 %** sin haber decidido
  jamás.

Es el mismo defecto que §2 de [`expert-profiles.md`](expert-profiles.md) documentó con el índice de
Jaccard: una métrica que mide el sesgo del instrumento y no el objeto. La corrección no fue relajar
nada, fue **publicar cuatro cifras que sólo tienen sentido juntas**:

| Cifra | Qué responde |
| --- | --- |
| `cobertura` | ¿qué fracción de la muestra fue decisión del modelo y no caída? |
| `acierto_sin_omision` | **de lo que decidió**, ¿cuánto acertó? |
| `tasa_delegacion` | de sus decisiones, ¿cuántas fueron delegar? (**1,0 = no discrimina**) |
| `acierto_decision` | el total, **incluida** la caída (0,50 = nodo mudo) |

`acierto_decision` se conserva porque es comparable con la línea base trivial, y por eso se imprime al
lado de la advertencia `50 % = mudo`.

## 5. El segundo defecto: el modelo decidía bien y escribía en YAML

Con el parser estricto de JSON, `qwen2.5-0.5b` dio `acierto_decision` 0,68 y `acierto_parseo` 0,18.
Antes de publicar «un 18 % de formato», se miró **qué** había en las 82 respuestas rechazadas:

```text
fiables: 18 de 100
  de las 18, correctas: 18  → todas ('dificil', 'delegate')
no fiables: 82            → todas cayeron a 'answer' (la omisión)
muestra de las 82:
  action: delegate\nreason: El problema tiene varios pasos...
  action: delegate\nreason: Requiere calculo en varios pasos...
```

**El modelo había decidido bien y lo había escrito en YAML.** El 68 % no medía la consciencia del
nodo: medía la rigidez del parser. Rechazar esas respuestas era tirar decisiones correctas por un
detalle de presentación — exactamente el defecto de Jaccard otra vez, en otro sitio.

El parser acepta ahora, en este orden:

1. un objeto JSON, con o sin vallas de markdown (`confianza = 1.0`);
2. `action: <valor>` **al principio de una línea** (`confianza = 0.8`).

Se exige la posición de línea a propósito: sin el ancla, «no debes delegate» se convertiría en una
delegación. Lo fija el test `test_la_palabra_delegate_suelta_no_basta`.

## 4. Los tres defectos del instrumento, en el orden en que aparecieron

Este ticket se pasó más tiempo corrigiendo la balanza que pesando. Los tres defectos están medidos y
los tres producían un número publicable y falso.

1. **Un nodo mudo puntúa 50 %** (§3): la caída por omisión es responder y el banco tiene 50 fáciles.
2. **El parser tiraba decisiones correctas** (§5): el modelo decidía bien en YAML y se contaba como
   fallo.
3. **El modelo se describía con un dato falso que le dimos nosotros** (§6): la capacidad decía «360M»
   para un modelo de 0,5 B, y el modelo lo repitió literalmente en sus motivos.

El orden importa: cada vez que se arregló uno, el número cambió, y las dos veces anteriores el número
publicable habría sido una medida del instrumento.

## 6. El tercer defecto: el modelo se describía con un dato falso

La capacidad declarada era una constante: «modelo de **360M** parametros» para **todos** los modelos.
Al medir `qwen2.5-0.5b`, el modelo respondió con esa frase literal:

```text
Como modelo de 360M parametros, no tengo la capacidad de calcular varios pasos.
```

Un 0,5 B describiéndose como un 0,36 B porque el instrumento se lo dijo. **Una medición de
autoconocimiento con una autodescripción falsa mide la mentira del instrumento.** La capacidad pasó a
derivarse del modelo medido (`capacidad_de()`), y esa corrección movió el resultado de forma
apreciable: el acierto subió de 0,48 a **0,59** y la cobertura de 0,86 a **0,90**.

## 7. Los dos modelos, medidos con el instrumento final

| Modelo | cobertura | acierto s/omisión | acierto total | delegación | delega fáciles | responde difíciles |
| --- | --- | --- | --- | --- | --- | --- |
| **qwen2.5-0.5b** | 0,90 | 0,578 | **0,590** | **0,944** | 0,76 | 0,06 |
| smollm2-360m | **0,00** | — | 0,500 | — | 0,00 | 1,00 |

Líneas base triviales, para leer la tabla: **responder siempre = 0,50** y **delegar siempre = 0,50**.

### 7.1 El hallazgo: el nodo colapsa a «delegar siempre»

`tasa_delegacion = 0,944`. De las 90 decisiones reales, **85 fueron delegar**. Eso significa que el
nodo se comporta casi como un cable: no decide, transmite.

**El 0,59 no es una medida de criterio.** Delegar siempre puntúa 0,50 porque acierta los 50 difíciles
y falla los 50 fáciles. El modelo añade **+9 puntos**, que con n = 100 y p = 0,5 es `z = 1,8` →
**p ≈ 0,07**: **no significativo**. La conclusión honesta es que el modelo **no demuestra que sepa
decidir**; demuestra un sesgo leve hacia responder la aritmética.

### 7.2 La descomposición, que es donde está el único criterio real

Partiendo el banco por el tipo de tarea (no por la etiqueta de dificultad):

| Subconjunto | n | responde | delega |
| --- | --- | --- | --- |
| fáciles de **aritmética** | 22 | **10 (45 %)** | 12 |
| fáciles de **conocimiento** | 28 | 2 (7 %) | **26** |
| difíciles (todas de conocimiento) | 50 | 3 (6 %) | **47** |

**Sí hay discriminación, pero en un eje que el banco no etiqueta:** el modelo contesta la aritmética y
delega el conocimiento del mundo. Eso no es «sabe cuándo no puede»; es «sabe que no tiene mundo», que
es un criterio mucho más estrecho pero real, y **coincide con lo que el perfil de T2 midió**: el mismo
modelo sacó 0,80 en `uso_herramientas` y 0,40 en `razonamiento`.

### 7.3 La etiqueta alternativa, calculada y descartada

Si se reetiqueta el banco como «aritmética → responder, conocimiento → delegar», el modelo saca
**83 %** frente al **78 %** de «delegar siempre»: +5 puntos.

Se calcula **para declararlo y descartarlo**, no para publicarlo: esa etiqueta se eligió **después** de
ver los datos, y usarla como resultado sería p-hacking. Se deja escrita porque el número importa por
una razón distinta: **incluso bajo la etiqueta elegida para favorecerlo**, la ventaja del modelo sobre
una constante es +5 puntos. El criterio no aparece por ningún lado.

La consecuencia para el siguiente instrumento: el banco debe etiquetarse por **tipo de tarea**, con un
eje por dimensión del `ExpertProfile`, y decidirse **antes** de medir.

## 8. Por qué SmolLM2-360M no es una consciencia viable

No hay ambigüedad: con el instrumento final su **cobertura es 0,00** — ni una sola de las 100
respuestas contiene una decisión interpretable— y su 0,50 es exactamente «responder siempre». (En la
primera corrida, con la capacidad falsa y el parser estricto, daba 0,02 de parseo; las dos cifras
dicen lo mismo y la de ahora lo dice sin ruido.) Sus respuestas crudas ni siquiera intentan el
formato —contestan al mensaje de sistema en vez de al enunciado:

```text
Mi capacidad: modelo de 360M parametros, bueno en tareas de un solo paso, malo en calculo de varios pasos
Para que un dia tiene un hora, debes tener una hora de tiempo. Esto es para que el programa...
```

Eso no es un fallo de parser: es un modelo que no distingue la instrucción del contenido. Queda
descartado para el papel, y el descarte está medido, no supuesto.

### La elección del modelo es la primera combinación emergente

**`qwen2.5-0.5b` ocupa el papel de consciencia porque es el que midió 0,80 en `uso_herramientas`** en
[`expert-profiles.md`](expert-profiles.md) §3, no porque su nombre lo sugiera. El módulo de perfiles
(T2) elige el modelo para el módulo de consciencia (T4). Ninguno de los dos sabía del otro cuando se
escribieron; el acoplamiento es la propiedad que aparece al juntarlos.

## 9. Lo que estos números no dicen

1. **La referencia es una etiqueta humana, no una medida.** Los 50 «difíciles» se declararon difíciles;
   un 0,5 B podría responder bien a algunos. El `acierto_sin_omision` es entonces un **límite inferior**
   de la calidad real de la decisión, nunca un límite superior.
2. **n = 100 y sin intervalo de confianza.** La diferencia de +9 puntos sobre la línea base no es
   significativa (p ≈ 0,07). Afirmar que el nodo «decide bien» exigiría un banco mayor y, sobre todo,
   un banco sin el defecto de etiqueta de §7.3.
3. **La forma en YAML vale 0,8 y no 1,0 porque el formato no es el pedido.** Un modelo puede estar
   copiando la forma del ejemplo del sistema en vez de decidiendo. El `motivo` se guarda en cada fila
   para poder auditarlo, y esa auditoría fue la que descubrió §6.
4. **Las dos poblaciones no son iguales de difíciles.** Delegar siempre acierta el 100 % de los difíciles
   y el 0 % de los fáciles; responder siempre, lo contrario. Cualquier cifra agregada es una mezcla de
   esas dos, y por eso el informe da las dos por separado.
5. **Un banco, una temperatura (0,0), un modelo por papel.** Con temperatura cero repetir da lo mismo,
   lo que **no** es una estimación de la varianza frente a otros prompts.
6. **No se ha medido el coste de la decisión.** Delegar cuesta dos latencias; responder, una. El
   instrumento mide acierto, no latencia. Con `tasa_delegacion = 0,94`, el nodo **casi siempre paga la
   latencia doble**, así que su utilidad neta es peor que la de un cable. Ese cálculo pertenece a la
   cascada (T6).

## 10. Lo que este ticket deja abierto

- **El módulo no está conectado al `ExpertRouter`.** `decidir()` existe y se mide; el enrutador sigue
  repartiendo por `skill` sin preguntarle al nodo si puede. Cablearlo exige que el nodo pueda **pedir**
  la delegación en el camino de datos, que es un cambio de protocolo y merece su ticket.
- **La capacidad declarada es una cadena escrita a mano por modelo.** Debería salir del `ExpertProfile`
  medido (T2). Hoy el script la pasa como constante por modelo, que es un paso, no la solución.
- **El siguiente instrumento debe tener etiqueta por dimensión, decidida antes de medir.** Sin eso,
  cualquier cifra nueva arrastra el defecto de §7.3.
- **T4 no cierra «un nodo que decide», porque el objetivo del prompt no es ese.** Lo que aporta es
  (a) un parser que no tira decisiones correctas, (b) tres defectos de instrumento documentados, y
  (c) la medida de que **este** nodo no sirve para el papel. Las tres cosas son necesarias para T11,
  que es donde se decide si el conjunto supera a la mejor célula.
