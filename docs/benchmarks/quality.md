# Banco de calidad: **140 tareas** con respuesta de referencia

> Lo que este documento zanja: si **elegir por puntuación** acierta más que **elegir al azar**.
> Lo que **no** zanja: si el enjambre es más listo que un nodo único. Está escrito abajo por qué.

Implementación: `crates/core/mesh-quality/src/benchmark_quality.rs`. Hasta la `v3.2.0` vivía en
`hecate-node/src/` y estaba **compilado sólo bajo `cfg(test)`**: es un instrumento de medida, no
código de producción. Un evaluador que sólo sabe puntuar un conjunto fijo de preguntas no puede ser
el juez del camino de la petición. Desde la `v3.3.0` es un crate de biblioteca (`mesh-quality`) para
poder usarlo desde `tests/` —lo que exige cerrar la fila 25 de `divergences.md`— y la garantía es
más débil pero explícita: **el binario no importa `benchmark_quality` en ningún sitio salvo en sus
tests**. Está escrito en el `//!` del crate.
Instrumento: `cargo test -p mesh_quality benchmark_quality`.

---

## 1. Qué se añadió y qué no se sustituyó

Un ticket anterior pedía «reemplaza el `MockEvaluator` heurístico por un `BenchmarkEvaluator` que
use este conjunto de tareas para puntuar **cualquier** respuesta». Las dos mitades se contradicen:
un evaluador construido sobre un conjunto fijo **sólo sabe puntuar ese conjunto**. Ante un prompt
que no está en él no hay referencia contra la que comparar, y la única respuesta honesta es cero —
que en el camino real significa que `--evaluate-quality` puntúa a todos los candidatos igual y el
agregador `quality` elige por índice, justo lo que se quería dejar atrás.

Así que **no se reemplaza, se añade**:

| Evaluador | Dónde | Con qué prompts funciona | Para qué sirve |
| --- | --- | --- | --- |
| `MockEvaluator` | `mesh_quality::quality`, juez del camino de la petición | **Cualquiera** | Ordenar candidatos en tráfico real |
| `TaskSetEvaluator` | `mesh_quality::benchmark_quality`, instrumento | **Sólo las 140 tareas** | Medir si un juez sirve |

## 2. El conjunto: 140 tareas, veinte por categoría y siete categorías

Cada tarea lleva `id` estable (`m01`, `c07`, `r13`…), `prompt`, `referencia`, `keywords` y
`categoria`.

| Categoría | Prefijo | Cuántas | Ejemplo | Naturaleza de la referencia |
| --- | --- | --- | --- | --- |
| Matemáticas | `m` | 20 | «Cuanto es 7 por 6?» → `42` | **Única** |
| Código | `c` | 20 | «Escribe un bucle for en Python del 0 al 9» → `for i in range(10):` | **Única en forma** |
| Conocimiento | `k` | 20 | «Cual es la capital de Francia?» → `Paris` | **Única** |
| Creatividad | `x` | 20 | «Inventa un nombre para un gato negro» → `noche` | **Una de muchas** |
| Razonamiento | `r` | 20 | «Todos los hombres son mortales. Socrates es hombre.» → `Socrates es mortal` | **Única** |

Esa última columna cambia lo que significa una puntuación baja: en matemáticas un 0,2 es un fallo;
en creatividad puede ser una respuesta buena que no se parece a la referencia elegida. El promedio
de las cinco categorías mezcla cosas distintas, y por eso el desglose existe.

### Las keywords son datos verificados, no una convención

`keywords` es **exactamente el conjunto de tokens de la referencia**, y el test
`las_keywords_de_cada_tarea_son_los_tokens_de_su_referencia` lo comprueba para las cien. Sin esa
comprobación, un error tipográfico en una lista haría que esa tarea no pudiera puntuar 1,0 contra
su propia referencia, y el fallo aparecería disfrazado de problema del scorer.

## 3. La puntuación

Índice de **Jaccard** sobre palabras clave, sin dependencias externas:

$$J = \frac{|\text{keywords} \cap \text{candidata}|}{|\text{keywords} \cup \text{candidata}|}$$

Sustituye a la F1 sobre multiconjuntos de la `v3.0.0`. **La sustitución tiene un coste y se dice**:
al dividir por la unión, una respuesta correcta pero verbosa baja mucho —`42` contra «la
multiplicacion de siete por seis da 42» da **0,125**—, mientras que la F1 la puntuaba por encima de
cero sin castigarla tanto. Se acepta porque el uso previsto es **ordenar candidatas entre sí**, y en
una comparación todas sufren el mismo castigo. Para dar una nota absoluta no serviría, y el test
`jaccard_castiga_la_verbosidad_y_eso_esta_documentado` fija la propiedad para que nadie la descubra
por sorpresa.

Las tareas de **creatividad** no usan Jaccard: no tienen una respuesta única. Puntúan por longitud
con un mínimo de **diez palabras** (`MIN_PALABRAS_CREATIVAS`), **condicionado a que aparezca
alguna palabra de la referencia**. Sin la condición, cualquier frase de diez palabras valía 1,0 y una
respuesta corta y buena (`noche`) puntuaba por debajo de un relleno largo; el desglose por categoría
lo destapó con la creatividad a 0/20. Con la condición la nota sigue midiendo **productividad y no
calidad** —diez palabras con una sola en común sacan 1,0— pero deja de premiar al que ignora la
pregunta.

## 4. El resultado medido

| Configuración de candidatas | Aciertos del juez | Aciertos del azar | ¿Gana el juez? |
| --- | --- | --- | --- |
| 100 tareas × 2 candidatas (la referencia y la cadena vacía) | **100/100** | 50,00 | **Sí** |
| 100 tareas × 3 candidatas **idénticas** (la referencia tres veces) | 100/100 | **100,00** | **No** |

Las cifras están **fijadas como aserciones** en
`el_juez_que_ordena_bate_al_azar_cuando_hay_una_candidata_buena` y en
`cuando_todas_las_candidatas_son_iguales_el_juez_gana_lo_mismo_que_el_azar`: si el conjunto o el
scorer cambian, el test falla y obliga a actualizar este informe. Una tabla publicada que nadie
comprueba es una tabla que caduca en silencio.

La segunda fila es el hallazgo, no un caso de borde.

### Qué cuenta como acierto, y por qué esto se corrigió

La `v3.0.0` contaba como acierto «el juez eligió una candidata con la puntuación máxima». Eso es
**siempre cierto** —el máximo se define como el mayor valor alcanzado—, así que el contador daba
`tareas/tareas` pasara lo que pasara: no podía fallar, y una prueba que no puede fallar no mide
nada.

El desglose por categoría lo destapó: la creatividad daba 20/20 mientras el juez prefería relleno de
diez palabras a la respuesta buena. Ahora el acierto se mide **contra la referencia**: se acierta si
la elegida puntúa lo mismo que la referencia de la tarea, y la línea base del azar es la probabilidad
de sacar una candidata que empate con ella (`empatadas / n`), que resuelve bien los dos casos
extremos —una buena entre tres distractores da 1/3; tres copias de la referencia da 3/3 = siempre—.

## 5. Lo que esto dice del enjambre, y lo que no

**Lo que sí.** Un juez que ordena por referencia bate al azar **cuando las candidatas difieren**. Es
la condición de `docs/targets.md` §W1 para poder llamar «verificador» a un verificador: *«a number
showing the selected answer wins more often than a random pick from the same N»*. Está medido y se
cumple sobre 140 tareas.

**Lo que no.** No hay comparación «enjambre de 3 nodos contra nodo único» medida sobre texto real, y
no es un olvido: **con el mismo backend en todos los nodos la selección es un empate por
construcción**, porque los tres devuelven la misma respuesta. La fila 2 de §4 es ese caso, medido.

El `MockBackend` (`crates/core/mesh-worker-net/src/backend/mock.rs`) genera siempre
`t0 t1 t2 …` con tantos tokens como palabras tenga el prompt: **es determinista y no tiene
semilla**, así que tres nodos con `--mock-backend` son tres copias exactas. Montar ese test y
presentarlo como una comparación sería medir el andamio. Para que `k > 1` aporte algo hacen falta
nodos que respondan **distinto** —modelos distintos de verdad—, y eso exige servir modelos distintos,
que este repositorio todavía no ha medido en un clúster físico.

## 6. Reproducir

```bash
cargo test -p hecate_node benchmark_quality
```

Catorce pruebas, todas en milisegundos: el conjunto tiene 140 tareas y no hay modelo de por medio.

| Prueba | Qué fija |
| --- | --- |
| `el_conjunto_tiene_cien_tareas_y_veinte_de_cada_categoria` | El tamaño y el reparto |
| `los_identificadores_son_unicos_y_el_prefijo_coincide_con_la_categoria` | Que `m01` sea de matemáticas |
| `ningun_prompt_se_repite_porque_el_emparejamiento_es_por_texto` | Que el emparejamiento por enunciado sea inyectivo |
| `las_keywords_de_cada_tarea_son_los_tokens_de_su_referencia` | Que los datos estén bien escritos |
| `la_referencia_de_una_tarea_no_creativa_puntua_uno` | Que cada referencia se puntúe contra sí misma |
| `una_respuesta_vacia_puntua_cero_en_las_cinco_categorias` | El caso trivial |
| `cada_categoria_tiene_su_forma_de_puntuar_y_se_distingue_de_las_demas` | Que las cinco categorías se comporten distinto |
| `la_creatividad_puntua_por_longitud_con_un_minimo_de_diez_palabras` | El umbral creativo |
| `jaccard_castiga_la_verbosidad_y_eso_esta_documentado` | La propiedad de Jaccard |
| `un_prompt_fuera_del_conjunto_no_inventa_puntuacion` | Por qué no puede ser el juez de producción |
| `la_puntuacion_es_acotada_y_no_depende_del_orden_de_las_keywords` | El rango y el orden |
| `el_juez_que_ordena_bate_al_azar_cuando_hay_una_candidata_buena` | La fila 1 de §4 |
| `cuando_todas_las_candidatas_son_iguales_el_juez_gana_lo_mismo_que_el_azar` | La fila 2 de §4 |
| `el_azar_compara_contra_la_media_no_contra_el_peor` | Que la línea base sea honesta |
