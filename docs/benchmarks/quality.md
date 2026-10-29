# Banco de calidad: veinte tareas con respuesta de referencia

> Lo que este documento zanja: si **elegir por puntuación** acierta más que **elegir al azar**.
> Lo que **no** zanja: si el enjambre es más listo que un nodo único. Está escrito abajo por qué.

Implementación: `crates/core/hecate-node/src/benchmark_quality.rs`, **compilado sólo bajo
`cfg(test)`**: es un instrumento de medida, no código de producción. Un evaluador que sólo sabe
puntuar veinte preguntas no puede ser el juez del camino de la petición, y `cfg(test)` lo hace
imposible de enchufar por error en vez de dejarlo a la disciplina de quien lea el módulo.
Instrumento: `cargo test -p hecate_node benchmark_quality`.

---

## 1. Qué se añadió y qué no se sustituyó

El ticket pedía «reemplaza el `MockEvaluator` heurístico por un `BenchmarkEvaluator` que use este
conjunto de tareas para puntuar **cualquier** respuesta». Las dos mitades se contradicen: un
evaluador construido sobre veinte tareas concretas **sólo sabe puntuar esas veinte**. Ante un
prompt que no está en el conjunto no hay referencia contra la que comparar, y la única respuesta
honesta es cero — que en el camino real significa que `--evaluate-quality` puntúa a todos los
candidatos igual y el agregador `quality` elige por índice, justo lo que se quería dejar atrás.

Así que **no se reemplaza, se añade**:

| Evaluador | Dónde | Con qué prompts funciona | Para qué sirve |
| --- | --- | --- | --- |
| `MockEvaluator` | `quality.rs`, juez del camino de la petición | **Cualquiera** | Ordenar candidatos en tráfico real |
| `TaskSetEvaluator` | `benchmark_quality.rs`, instrumento | **Sólo las 20 tareas** | Medir si un juez sirve |

## 2. El conjunto

Veinte tareas, cinco por categoría, con la referencia declarada por tarea:

| Categoría | Cuántas | Ejemplo | Naturaleza de la referencia |
| --- | --- | --- | --- |
| Matemáticas | 5 | «Cuanto es 7 por 6?» → `42` | **Única** |
| Código | 5 | «Escribe un bucle for en Python del 0 al 9» → `for i in range(10): print(i)` | **Única en forma** |
| Conocimiento | 5 | «Cual es la capital de Francia?» → `Paris` | **Única** |
| Creatividad | 5 | «Inventa un nombre para un gato negro» → `noche` | **Una de muchas** |

Esa última columna cambia lo que significa una puntuación baja: en matemáticas un 0,2 es un
fallo; en creatividad puede ser una respuesta buena que no se parece a la referencia elegida. El
promedio de las cuatro categorías mezcla dos cosas distintas, y por eso el informe las separa.

## 3. La puntuación

F1 sobre **multiconjuntos de tokens** normalizados (minúsculas, separados por lo que no sea
alfanumérico), sin dependencias externas:

$$\mathrm{F1} = \frac{2 \cdot |\text{comunes}|}{|\text{esperados}| + |\text{obtenidos}|}$$

**Por qué F1 y no precisión ni cobertura solas.** Precisión sola premia una respuesta de una
palabra que acierta el número: `4` contra `4` daría 1,0 y una explicación correcta de tres líneas
bajaría. Cobertura sola premia a quien repite el prompt entero. F1 castiga las dos cosas.

Cuenta multiconjuntos, no conjuntos: repetir una palabra no sube la nota.

**Qué no es.** No es una métrica semántica. Dos respuestas que dicen lo mismo con sinónimos
puntúan bajo. Es determinista, explicable en veinte líneas y suficiente para la pregunta de §4.

## 4. El resultado medido

| Configuración de candidatas | Aciertos del juez | Aciertos del azar | Puntuación juez | Puntuación azar | ¿Gana el juez? |
| --- | --- | --- | --- | --- | --- |
| 20 tareas × 3 candidatas **distintas** (referencia, prosa, vacía) | **20/20** | 6,67 | 1,00 | 0,33 | **Sí** |
| 20 tareas × 3 candidatas **idénticas** | 20/20 | **20,00** | 1,00 | 1,00 | **No** |

Las cuatro cifras están **fijadas como aserciones** en el test
`el_juez_que_ordena_bate_al_azar_cuando_hay_una_candidata_buena`: si el conjunto de tareas o el
scorer cambian, el test falla y obliga a actualizar este informe. Una tabla publicada que nadie
comprueba es una tabla que caduca en silencio.

La segunda fila es el hallazgo, no un caso de borde.

### Por qué el azar de la primera versión estaba mal

El instrumento contaba `1/n` como probabilidad de acertar al azar. Con candidatas idénticas eso da
6,67 de 20 y el juez «gana» — una victoria inventada justo en el caso que interesa medir. Elegir
al azar entre tres copias de la misma respuesta acierta **siempre**: la probabilidad es
`empates / n`. Corregido; el test `cuando_todas_las_candidatas_son_iguales_el_juez_gana_lo_mismo_que_el_azar`
lo fija.

## 5. Lo que esto dice del enjambre, y lo que no

**Lo que sí.** Un juez que ordena por referencia bate al azar **cuando las candidatas difieren**.
Es la condición de `docs/targets.md` §W1 para poder llamar «verificador» a un verificador: *«a
number showing the selected answer wins more often than a random pick from the same N»*. Está
medido y se cumple.

**Lo que no.** No hay ninguna comparación «enjambre de 3 nodos contra nodo único» medida sobre
texto real, y no es un olvido de este informe: **con el mismo backend en todos los nodos la
selección es un empate por construcción**, porque los tres devuelven la misma respuesta. La fila 2
de §4 es ese caso, medido. Para que `k > 1` aporte algo hacen falta nodos que respondan
**distinto** —modelos distintos de verdad— y eso exige servir modelos distintos, que es
exactamente lo que este repositorio todavía no ha medido en un clúster físico.

El `--mock-backend` de los tests devuelve la misma cadena en todos los nodos, así que un test de
extremo a extremo con tres nodos mediría la fila 2 y no la 1. Se dice en vez de montarlo y
presentarlo como si midiera otra cosa.

## 6. Reproducir

```bash
cargo test -p hecate_node benchmark_quality
```

Diez pruebas, todas en milisegundos: el conjunto tiene veinte tareas y no hay modelo de por medio.
