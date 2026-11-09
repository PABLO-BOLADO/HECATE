# Acta de la fase 4 · Que el efecto se reproduzca en los cuatro bancos (T52–T62)

- **Ronda**: 89
- **Fase**: 4 de 6
- **Tickets**: 11 (T52–T62), todos `cerrado`
- **Estimado**: 8 h · **Real**: 4,5 h (−44 %)

## Lo que se hizo

Medir la verificación **donde el ítem la necesita**: sobre los cuatro bancos compuestos que deciden
`confirman / 4`. **Cero generaciones nuevas**: las piezas de los cuatro bancos existen en volcados ya
publicados.

## Los artefactos, uno por uno

| ticket | estado | artefacto | qué es | est. h | real h | desvío |
| --- | --- | --- | --- | --- | --- | --- |
| **T52** · los cuatro bancos, caracterizados | `cerrado` | [`banco-compuesto-v89.md`](../benchmarks/banco-compuesto-v89.md) | tareas, `p`, genealogía y cobertura de piezas | 0,75 | 0,5 | −33 % |
| **T53** · la estrategia sobre `v78-p1` | `cerrado` | [`banco-compuesto-v89.json`](../../examples/banco-compuesto-v89.json) | **8/61** contra 7 publicado | 0,75 | 0,5 | −33 % |
| **T54** · ídem sobre `v78-val-p1` | `cerrado` | [`banco-compuesto-v89.json`](../../examples/banco-compuesto-v89.json) | **1/49**, empata | 0,75 | 0,25 | −67 % |
| **T55** · ídem sobre `ciego-1` | `cerrado` | [`banco-compuesto-v89.json`](../../examples/banco-compuesto-v89.json) | **4/50** contra 3 | 0,75 | 0,25 | −67 % |
| **T56** · ídem sobre `ciego-2` | `cerrado` | [`banco-compuesto-v89.json`](../../examples/banco-compuesto-v89.json) | **2/59** contra 1 | 0,75 | 0,25 | −67 % |
| **T57** · las cuatro confirmaciones | `cerrado` | [`banco-compuesto-v89.md`](../benchmarks/banco-compuesto-v89.md) | **1 de 4**, y 0 de 4 con su test | 0,50 | 0,5 | 0 % |
| **T58** · contraste de P3 y P4 | `cerrado` | [`banco-compuesto-v89.md`](../benchmarks/banco-compuesto-v89.md) | **P3 no cumplida · P4 falsada** | 0,75 | 0,75 | 0 % |
| **T59** · falsación con tabla | `cerrado` | [`0172`](../adr/0172-banco-compuesto-v89.md) | 3 de 4 no es un efecto: `p = 0,50` | 0,75 | 0,5 | −33 % |
| **T60** · el valor del ítem | `cerrado` | [`rampa-ticks-v89.md`](rampa-ticks-v89.md) | **0,032787**, con la rampa al lado | 0,50 | 0,25 | −50 % |
| **T61** · el documento del banco | `cerrado` | [`banco-compuesto-v89.md`](../benchmarks/banco-compuesto-v89.md) | las tres políticas y el test de signos | 0,50 | 0,5 | 0 % |
| **T62** · consolidar la fase 4 | `cerrado` | [`fase-4-closures-v89.md`](fase-4-closures-v89.md) | acta, preflight, commit y push | 0,50 | 0,25 | −50 % |

## Las cifras de la fase

| medición | valor |
| --- | --- |
| bancos medidos | **4 de 4** |
| tareas medidas | **219** |
| piezas cubiertas | **39/39 · 35/35 · 49/49 · 49/49** |
| **generaciones nuevas** | **0** |
| `seleccion` / `consenso` / **`verificacion`** | **13 / 10 / 15** |
| `resueltas_con_2_o_mas_celulas` | **7** |
| bancos que confirman (ítem) | **1 de 4** |
| bancos que confirman (test de la verificación) | **0 de 4** |
| valor del ítem | **0,032787** (antes 0,028689) |

## El resultado, en una línea

**La verificación bate al consenso en los cuatro bancos y a la selección en tres**, y **no confirma en
ninguno**: con uno o dos pares discordantes por banco, `p` bilateral es `0,50` y ninguna diferencia se
distingue del azar.

## Lo que se falsó, con su tabla

| predicción | criterio | medido | veredicto |
| --- | --- | --- | --- |
| **P3** · el ítem 0,029 → ≥ 0,10 | < 0,05 → no basta | **0,032787** | **no cumplida** |
| **P4** · el efecto en ≥2 de 4 bancos | 1 de 4 → R38 imposible por esta vía | **1 de 4** (0 de 4 con su test) | **falsada** |

**Con P4 falsada, la ruta C no llega:** `1,7910` de techo más un ítem que no se mueve. **La release
será `v4.3.7`**, y se decide en la fase 5 con la tabla delante.

## Las tres cosas que sí cambiaron, y son reales

1. **La verificación bate al consenso en los cuatro bancos** (15 contra 10). Con el pool ancho de los
   bancos compuestos, votar pierde y verificar no.
2. **Bate al tejido publicado en dos bancos** (`v78-p1` 8 contra 7, `ciego-1` 4 contra 3) y **no queda
   por debajo en ninguno**.
3. **El ítem sube** de 0,028689 a 0,032787, porque la base pasa de 7/61 a 8/61. Es real y es pequeño.

## Los defectos del instrumento

1. **El denominador estaba mal en la primera pasada.** Medí las **98** tareas del banco ciego y comparé
   con un `tejido_resuelve` de **50**: dos cosas con el mismo nombre y distinto conjunto. Es
   exactamente el defecto de la ronda 88 —un número que sube al cambiar de banco—. Se acotó a las
   tareas que el ítem cuenta, leídas de su artefacto publicado.
2. **No se comprobaba la cobertura de piezas.** Ahora el script **aborta** si falta una: una pieza
   ausente daría la tarea por «no resuelta» por el motivo equivocado, y el instrumento contaría una
   ausencia como un fallo del método.

## Una desviación declarada del procedimiento

Durante la puerta de la fase 3 se escribieron los ficheros de la fase 4 **en el árbol de trabajo**, con
la puerta corriendo. R122 exige que la puerta verifique el commit, no el árbol móvil.

**Lo que se comprobó después:** `git status --porcelain` no muestra **ningún fichero versionado
modificado**; todo son ficheros **nuevos sin seguimiento**. Añadir ficheros no puede hacer pasar una
puerta que hubiera fallado: solo añade comprobaciones. Y `docs_count` cuenta ficheros versionados, así
que las cifras no se movieron.

**Se declara porque una desviación no declarada es lo que la ronda 87 encontró tres veces.** Lo que
salvó el caso es que la escritura fue de solo adición; si hubiera tocado un fichero versionado, el
resultado de la puerta no valdría y habría que repetirla.

## Lo que la fase 5 hereda

1. **Los cuatro ejes**, con la coherencia re-medida.
2. **La decisión de release**: `v4.3.7`, con la tabla de P3/P4 al lado.
3. **La ganancia por categoría** (R115), sin mover el criterio de ≥3 con ≥+6.
4. **La cascada del corpus**, después del último `.md`.
5. **Las 21 etiquetas humanas** (R125), que siguen siendo un hueco declarado si no hay persona.

## Verificación

```bash
.venv/Scripts/python.exe scripts/measure-banco-compuesto-v89.py
.venv/Scripts/python.exe scripts/check-fase.py 4
.venv/Scripts/python.exe scripts/check-constancia.py --orden
bash scripts/preflight.sh
```
