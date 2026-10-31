# El perfil multidimensional de una célula

> Ticket 2 del prompt 47. Instrumento: `scripts/measure-expert-profiles.py`.
> Datos crudos: [`examples/expert-profiles.json`](../../examples/expert-profiles.json).
>
> **Una célula no tiene una sola función.** El `ExpertCatalog` distinguía «sabe matemáticas» de «sabe
> código» con una etiqueta, y no distinguía un experto que razona bien pero escribe mal de uno que
> hace lo contrario. Este documento mide si esa distinción existe en los modelos que el proyecto
> tiene.

## 1. Qué se mide y con qué

Cuatro dimensiones, cinco tareas con referencia cada una, los tres modelos del catálogo, contra un
`llama-server` real por el endpoint de chat (que aplica la plantilla del modelo).

| Dimensión | Qué se le pide |
| --- | --- |
| `razonamiento` | aritmética y deducción de un paso |
| `codigo` | escribir una función corta |
| `depuracion` | la causa de un fallo dado el síntoma y el código |
| `uso_herramientas` | un JSON con una forma exacta |

**La nota es la contención**: fracción de tokens de la referencia que aparecen en la respuesta. Se
eligió después de medir la alternativa, y esa historia es la parte útil de este documento (§2).

## 2. El primer instrumento medía la métrica, no los modelos

La primera versión usaba `/completion` con el enunciado crudo y puntuaba con **Jaccard**, el mismo
índice que `mesh_quality::ReferenceEvaluator`. El resultado, medido:

| Modelo | razonamiento | código | depuración | uso_herramientas |
| --- | --- | --- | --- | --- |
| qwen2.5-0.5b | 0,05 | 0,05 | 0,03 | 0,09 |
| qwen2.5-coder-0.5b | 0,03 | 0,02 | 0,00 | 0,00 |
| smollm2-360m | 0,00 | 0,11 | 0,00 | 0,00 |

Todo entre 0,00 y 0,11: **el perfil no discriminaba nada**. Antes de escribir «los tres modelos son
malos» había que descartar el instrumento, y había dos defectos:

1. **`/completion` no aplica la plantilla de chat.** Los modelos no estaban en modo instrucción. La
   prueba está en las respuestas crudas: a «cuánto es 17 + 25» con `qwen2.5-0.5b` la respuesta fue
   *«- YouTube\n0:00 / 1:04\n0:00 / 1:04…»*, que es continuación de texto, no una respuesta. Se pasó
   a `/v1/chat/completions`, que es además el camino que usa el plano de datos.
2. **El Jaccard divide por la unión, así que castiga la verbosidad por definición.** Con referencia
   `"42"` y respuesta «17 + 25 = 42. Solo el numero.», el índice es `1/6 = 0,167` para una respuesta
   **correcta**. La penalización es una propiedad real del índice y está documentada en el código,
   pero para decidir «¿esta célula puede con la tarea?» mide la cosa equivocada: mide cuánto habla,
   no si acierta.

**La corrección no fue relajar el criterio, fue separar dos preguntas.** La contención responde
«¿está lo que hacía falta?», que es la pregunta de capacidad. La verbosidad se sigue midiendo —en
`tokens_respuesta_medio`— porque en un tejido cada token de más se paga en la célula siguiente. Las
dos cifras están en el JSON; sólo una entra en el perfil.

## 3. Los perfiles medidos

| Modelo | razonamiento | código | depuración | uso_herramientas | p50 | tokens |
| --- | --- | --- | --- | --- | --- | --- |
| **qwen2.5-0.5b** | **0,40** | 0,58 | **0,47** | 0,80 | 4 108 ms | 118 |
| **qwen2.5-coder-0.5b** | 0,20 | 0,59 | 0,38 | 0,60 | 1 455 ms | 60 |
| **smollm2-360m** | 0,20 | **0,72** | 0,20 | **0,80** | 2 039 ms | 54 |

### La observación que el ticket pedía: sí, hay especialización real

**Dos modelos ganan en una dimensión y pierden en otra**, y no en la que el nombre sugiere:

- **`smollm2-360m` gana `codigo` (0,72)** y es **el peor en `depuracion` (0,20)** — menos de la mitad
  que `qwen2.5-0.5b` (0,47).
- **`qwen2.5-0.5b` gana `razonamiento` (0,40) y `depuracion` (0,47)**, y pierde `codigo` contra
  SmolLM2.
- **`qwen2.5-coder-0.5b` no gana ninguna dimensión.** Es el hallazgo incómodo: un modelo entrenado
  específicamente en código empata en código con el generalista (0,59 frente a 0,58) y **pierde
  claramente contra un modelo de 360 M** (0,72). Su ventaja real es la latencia —1 455 ms frente a
  4 108—, que es una dimensión de coste, no de capacidad.

La consecuencia para el reparto es directa y contraintuitiva: **si el organismo elige por nombre de
modelo («es el coder, que escriba el código») elige peor que si elige por perfil medido.** Eso es
exactamente lo que `shortfall_matching` evita.

### Lo que estos números no dicen

1. **Cinco tareas por dimensión son pasos de 0,2.** Un perfil con 0,72 frente a 0,59 son dos tareas
   de diferencia sobre cinco. Sirve para separar `smollm2` de `qwen2.5-0.5b` en código, no para
   ordenar dos modelos que difieren en una sola.
2. **Una tanda, una temperatura (0,0), un contexto.** No hay intervalo de confianza. Los modelos son
   deterministas con temperatura cero, así que repetir da lo mismo; eso **no** es una estimación de
   la varianza frente a otras tareas.
3. **Diez tareas de las veinte son de formato muy concreto** (JSON con claves pedidas, funciones de
   una línea). Un modelo puede sacar 0,80 en `uso_herramientas` por saber copiar la forma del
   enunciado. Es una dimensión real —la obediencia de formato es lo que rompe una cascada— pero no es
   «inteligencia».
4. **`qwen2.5-0.5b` tarda 4 108 ms de mediana y los otros dos la mitad.** No se investigó por qué; el
   mismo binario, el mismo contexto, la misma máquina. Se declara como anomalía sin explicación en vez
   de inventar una.

## 4. `shortfall_matching`: elegir por carencia, no por media

```text
requisitos  = estimar(enunciado)          # heurística de palabras clave
elegida     = la célula MÁS BARATA que cumpla todos los mínimos con margen
```

**Por qué la más barata y no la mejor.** Si dos células cumplen, la cara sólo se justifica si la
barata no llega. Ordenar por media premia al experto con mejor promedio aunque falle justo en la
dimensión que la tarea necesita.

Ese defecto no es teórico: está medido como test. Con la tarea pidiendo código ≥ 0,70, el orden por
media elige `grande` (media 0,8825) y el orden por carencia elige `programador`, que cumple y **cuesta
un tercio**. El test `ordenar_por_media_elegiria_peor_que_por_carencia` fija la discrepancia.

**Por qué con margen.** Los requisitos salen de una heurística sobre el enunciado, así que están mal
por construcción. Sin margen, una célula que mide exactamente 0,40 para un requisito de 0,40 gana por
un empate que no significa nada. El margen por omisión es 0,05 y **se declara en cada reparto**, para
que un informe pueda reproducir la decisión sin repetirla.

**Un dimensión sin medir no es un cero.** `None` significa «no se sabe si cumple», y una célula con
una dimensión sin medir **no puede ganar** un reparto que la exija. Confundir «no medido» con «mide
cero» haría que un experto nuevo perdiera siempre contra uno medido, que es lo contrario de lo que
un catálogo debe permitir.

## 5. Lo que este ticket deja abierto

- **El perfil no está conectado al `ExpertCatalog` del plano de control.** El módulo existe, tiene 22
  tests y mide; el catálogo sigue indexando por `skill`. Cablearlo exige que el anuncio de gossip
  lleve el perfil, que es un cambio de contrato y merece su ticket.
- **Las 20 tareas viven en el script, no en `mesh_quality`.** El banco de 100 tareas del proyecto no
  está etiquetado por dimensión, así que reutilizarlo habría exigido etiquetarlo a ojo. Es deuda
  declarada: hoy hay dos bancos, y el de perfiles no lo usa el juez de producción.
- **Sólo tres modelos.** Todo lo que este documento dice sobre especialización está medido sobre tres
  modelos de menos de 1 B. Con modelos mayores el perfil puede aplanarse —todos saben todo— y la
  multi-dimensionalidad dejar de aportar. No se ha medido.
