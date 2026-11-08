# Diagnóstico del eje de coherencia · ronda 83

- **Ticket**: T8 del prompt 83
- **Reglas**: R75, R92, R93, R97
- **ADR que fija la definición vigente**: [`0125-coherence-vs-random.md`](../adr/0125-coherence-vs-random.md)
  (R93) · [`0127-aggregation-composes.md`](../adr/0127-aggregation-composes.md) (R95)
- **Sustituye a la lectura de**: [`manifestacion-v82.md`](../benchmarks/manifestacion-v82.md) §coherencia
- **Artefactos que se citan**: `examples/eje-coherencia-v82.json`, `examples/ejes-ciegos-v82.json`,
  `examples/pool-v81.json`, `examples/emergence-raw-v2.json`

## 1 · El hallazgo, en una frase

**La coherencia de la ronda 82 no midió aprovechamiento del cómputo. Midiío el tamaño de la clase de
acuerdo mayor, y su control negativo no es un barajado de ese estadístico sino otra distribución con
otra media.** La conclusión publicada —«el tejido usa su cómputo peor que el azar»— **no se sostiene
sobre ese instrumento**.

**El bug raíz no es la política de selección.** En el camino medido **no hay ninguna función de coste**:
`elegir_del_tejido` es self-consistency, mayoria por recuento con desempate por confianza declarada.
La ronda 82 atribuyó el resultado a «la política de coste» sin que ese código exista en la ruta medida.

## 2 · De dónde salen los 90 y los 240

`scripts/measure-ejes-v82.py`, en el bucle de `puntuar_banco`:

```python
consulta = disponibles[:CONSULTADAS]  # CONSULTADAS = 3
elegida = elegir_del_tejido(candidatas)
textos = [normalizar(f["respuesta"]) for _, f in candidatas]
usadas += sum(1 for t in textos if t == normalizar(elegida["respuesta"]))
```

Y `elegir_del_tejido`:

```python
conteo = Counter(normalizar(fila["respuesta"]) for _, fila in candidatas)
favorita, repeticiones = conteo.most_common(1)[0]
if repeticiones > 1:
    return next(f for _, f in candidatas if normalizar(f["respuesta"]) == favorita)
return max(candidatas, key=lambda par: float(par[1]["confianza"]))[1]
```

**Las dos ramas devuelven una fila de `candidatas`.** Por tanto la respuesta elegida aparece en `textos`
al menos una vez, **siempre**:

$$\text{usadas} \ge 1 \ \text{por tarea} \quad\Longrightarrow\quad
\text{coherencia} = \frac{\text{usadas}}{\text{consultadas}} \ge \frac{1}{3} = 0{,}3333$$

| banco | tareas | consultadas | usadas | por tarea | cociente | exceso sobre el suelo |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| ciego-1 | 80 | 240 | 90 | **1,125** | 0,3750 | +0,0417 |
| ciego-2 | 60 | 180 | 70 | **1,167** | 0,3889 | +0,0556 |

Lo que el eje mide, con esas palabras: **cuántas de las tres respuestas consultadas son idénticas a la
elegida**. Es una **tasa de redundancia del pool**. Un pool con tres modelos idénticos la lleva a
$\mathbf{1{,}0000}$; un pool de tres modelos distintos la deja cerca de $\mathbf{0{,}3333}$.

**La cifra baja cuando el pool mejora.** Ese es el defecto.

## 3 · El control negativo no baraja el mismo estadístico

```python
if barajado == "uso":
    usadas += generador.randint(0, len(consulta))  # len(consulta) == 3
```

`randint(0, 3)` tiene **media 1,5**; el estadístico real tiene **suelo 1,0** y media 1,125.
No son la misma variable aleatoria, así que la resta `real − barajado` **no estima un efecto**: estima la
distancia entre dos definiciones.

Con la semilla 82 el control da $125/80 = 1{,}5625$, es decir **0,5208**, que es exactamente la cifra
publicada. La reproducimos con el mismo generador:

```
control uso = randint(0, len(consulta)) con len=3
  media teorica  = 1.5  -> 0.5000
  media simulada = 1.562 -> 0.5208     <- el artefacto declara 0.520833
```

**Para superar 0,5208 el tejido necesitaría una repetición media de 1,5625 de 3**: que en la mayoría de
las tareas dos células den el mismo texto exacto. Eso no lo consigue un pool diverso: lo consigue un pool
duplicado.

> **R93 y R94, escritas a la vez en este prompt, apuntan en direcciones opuestas con este instrumento.**
> R94 exige modelos distintos; con esta métrica, modelos distintos **bajan** el eje que R93 exige subir.

**Desenlace de R75 para el eje de la ronda 82: `artefacto`.** No por el tejido: por el instrumento.
R82 prohíbe `artefacto` como veredicto de la **tesis**; no lo prohíbe para una métrica que no mide lo
que dice medir.

## 4 · El defecto real, medido

Con las 840 respuestas ya volcadas en `examples/emergence-raw-v2.json` —**sin llamar a ningún modelo**—
se evalúan cinco políticas de agregación sobre los dos bancos ciegos, con el mismo juez de tres
componentes. `contribuciones` cuenta cuántas respuestas consultadas **sobreviven en la respuesta final**.

| política | ciego-1 resueltas | generaciones | tokens | cobertura | ciego-2 resueltas | cobertura |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `router` (1 generación) | 42 | 80 | 3 214 | **13,0678** | 15 | **5,8320** |
| `seleccion` (lo de hoy) | 41 | 240 | 7 461 | 5,4952 | 17 | 3,0368 |
| `rango_ponderado` 1/0,6/0,6 | 42 | 240 | 7 461 | 5,6293 | 15 | 2,6795 |
| `competencia` (nota global) | 42 | 240 | 7 461 | 5,6293 | 15 | 2,6795 |
| `adaptativa` (consulta condicional) | 42 | 160 | 5 422 | 7,7462 | 15 | 3,1997 |

**Tres hechos, y ninguno es interpretable:**

1. **Ninguna política bate al router en cobertura.** La mejor, `adaptativa`, alcanza 0,59× y 0,55× de la
   cobertura del router.
2. **Todas pagan entre 1,69× y 2,32× los tokens del router por entre −1 y +2 tareas resueltas.**
3. **Las contribuciones que sobreviven son 1 en todas las políticas.** El tejido consulta tres células y
   usa la respuesta de una. **El coste se paga entero; la composición no ocurre.**

El hecho 3 es el bug raíz, y es el que el prompt 83 llama Bug #4 (la agregación elige, no compone).
**Los hechos 1 y 2 son su consecuencia aritmética.** No hay un segundo bug de selección que buscar.

## 5 · La coherencia, con la definición que R80 escribió

R80 define coherencia como `utilizado / disponible`. Con `DISPONIBLES = 6`:

$$\text{coherencia} = \frac{\text{contribuciones supervivientes}}{\text{células disponibles}}
= \frac{1}{6} = 0{,}1667$$

para **cualquier** política de voto, porque solo una respuesta sobrevive. Ese **0,1667** es exactamente
el valor que el proyecto publicó como coherencia del router en la ronda 80. El eje estaba bien definido
allí; la ronda 82 lo cambió por `usadas / consultadas` llamándolo «un instrumento mejor».

Los umbrales de R80 encajan sin retocar: **0,3 router** y **0,5 manifiesta**. El suelo de selección
$1/6 = 0{,}1667$ está por debajo de 0,3; para llegar a 0,5 hacen falta **3 de 6** contribuciones
supervivientes, que es lo que una agregación que compone produciría y una que elige no puede.

## 6 · Qué se corrige, y qué no

| afirmación del prompt 83 | veredicto | evidencia |
| --- | --- | --- |
| Bug #1 · la política de selección prioriza el coste bajo | **falsado** | no hay función de coste en la ruta medida; `elegir_del_tejido` es self-consistency |
| Bug #1 · «coherencia peor que el azar» | **`artefacto`** | métrica de redundancia con control de otra distribución |
| Bug #2 · los dos `Specialist` son `qwen2.5-3b` | **falsado** | `pool-v81.json`: `llama-3.2-3b` (matemáticas, 0,727) y `qwen2.5-3b` (conocimiento, 0,6404) |
| Bug #3 · el juez mide acuerdo, no corrección | **abierto** | el juez es de tres componentes, pero la corrección no verifica el hecho |
| Bug #4 · la agregación elige, no compone | **confirmado** | contribuciones supervivientes = 1 en las cinco políticas |

**Dos de los cuatro «bugs» del prompt no existen tal y como se describen.** El proyecto no los adopta
porque el prompt los afirme: los mide. Si el diagnóstico no se sostiene, se dice.

## 6 bis · La causa raíz, declarada

**La causa raíz de que la coherencia del `v4.3.1` pareciera «peor que el azar» es doble y ninguna de
las dos es la que el prompt declaraba:**

1. **En el instrumento**: `usadas` cuenta respuestas **idénticas a la elegida**, y la elegida es
   siempre una de las consultadas, así que el cociente tiene **suelo `1/3`**. Su control no baraja
   ese estadístico: lo sustituye por `randint(0, 3)`, de media 1,5. **La comparación no era entre el
   tejido y el azar: era entre dos definiciones distintas.**
2. **En la arquitectura**: la agregación **elige una respuesta** de las tres consultadas, así que
   `supervivientes = 1` y la coherencia vale exactamente `1/3` — **la selección está en el suelo de
   la escala, no por debajo de ella**.

**No hay una tercera causa.** No hay función de coste mal ponderada, no hay caché devolviendo
respuestas obsoletas y no hay registro de contribución mal medido: **esos tres candidatos que el
prompt enumeraba no existen en la ruta medida**, y se comprobó leyendo `elegir_del_tejido` y el bucle
de `puntuar_banco` línea por línea.

**La cifra del fix esperado, declarada antes de aplicarlo**: con `consenso_numerico` la coherencia
sube de `0,3333` a **`0,5500`** en el banco 1 y a `0,4167` en el banco 2, **con el mismo número de
aciertos y los mismos tokens**. Se alcanzó: `examples/coherencia-v83.json` lo publica.

## 7 · Fix, con su cifra esperada

1. **Coherencia pasa a `supervivientes / consultadas`** (R93, ADR 0125). Suelo **0**, y el rango es
   `0 · 1/3 · 2/3 · 1`. Medido: la selección da **0,3333 exacto** en los dos bancos, que es el suelo
   estructural, y `consenso_numerico` sube a **0,5500** en el banco 1 **sin gastar un token más**.
2. **El control negativo que vale es la ablación.** Se probaron tres y **sólo uno discrimina**:

| control | banco 1 | banco 2 | desenlace |
| --- | ---: | ---: | --- |
| **ablación** (se vuelve a selección) | 0,5500 → **0,3333** | 0,4389 → **0,3333** | **`efecto real`** |
| orden barajado | 0,5500 → 0,5500 | 0,4389 → 0,4389 | `artefacto` |
| respuestas de otra tarea | 0,5500 → 0,5500 | 0,4389 → 0,4389 | `artefacto` |

   **Los dos que fallan, fallan por la misma causa estructural:** la coincidencia entre células es una
   propiedad **del par**, no de la tarea ni del orden. Dos modelos que coinciden en una tarea coinciden
   en otra. **El control que el prompt proponía —barajar el orden— no funciona**, y aquí queda la cifra
   que lo demuestra.

3. **Lo que no se arregla con esto**: la cobertura **no sube**. `consenso_numerico` da 5,4952 frente a
   5,4952 de la selección en el banco 1 —idéntico— y `union_corroborada` **baja** a 2,6795 en el banco
   2 perdiendo dos tareas. **Componer corrobora el error igual que el acierto.** Subir la cobertura
   exige **síntesis**, que cuesta una generación por tarea y se declara como `propuesta_con_ADR` con su
   medición, no como éxito.

## 8 · La lectura que queda escrita

> **Un eje que baja cuando el pool mejora no mide aprovechamiento: mide redundancia.** Y un control que
> sustituye el estadístico por otro con distinta media no estima un efecto: estima la distancia entre dos
> definiciones. La ronda 82 publicó «el tejido usa su cómputo peor que el azar» y lo que había era un
> cociente cuyo suelo es 1/3 comparado con una uniforme de media 1/2.

Lo que sí queda demostrado, y es peor para el tejido que lo que decía la ronda 82: **consulta tres
células, usa una, y paga las tres.** La cobertura del tejido es **0,42× y 0,52× la del router** con el
mismo juez y el mismo banco. El cuello no está en la selección: está en que **no hay composición**, y
mientras no la haya, cada célula consultada de más es un impuesto sin contrapartida.
