# Cierre de la fase 7 · ronda 94 · el formato que gana la categoría y pierde el sistema

- **Ronda:** 94 · **Fase:** 7 · **Tickets:** T55–T64
- **Presupuesto:** **60** declaradas · **60 ejecutadas** · **20 ahorradas** por techo conocido
  (`creatividad`, fase 6) → **80** de las 80 disponibles.
- **Reglas:** R11, R12, R63, R73, R142, R153 · **ADR:** ninguno nuevo (el formato **no se cablea**)

## 1 · Qué se cierra

| ticket | estado | artefacto | qué se cierra |
| --- | --- | --- | --- |
| **T55** | cerrado | [baseline-formato-v94.md](../benchmarks/baseline-formato-v94.md) | baseline **escrito antes de medir**, con las 140 tareas |
| **T56** | cerrado | [contrato-generacion-v94-razonado.json](../../examples/contrato-generacion-v94-razonado.json) | sello **`71bd241d…`** con la receta **verificada contra el vigente** |
| **T57** | cerrado | [formato-codigo-v94.json](../../examples/formato-codigo-v94.json) | `codigo`: nota **0,6465 → 0,8028** (+0,1563) · **P6a cumplida** |
| **T58** | cerrado | [formato-matematicas-v94.json](../../examples/formato-matematicas-v94.json) | `matematicas`: **+0,0388** · **P6b cumplida** |
| **T59** | cerrado | [formato-conocimiento-v94.json](../../examples/formato-conocimiento-v94.json) | `conocimiento`: **+0,0042** · **P6c falsada** · `creatividad` no se mide (techo) |
| **T60** | cerrado | [formato-por-categoria-v94.json](../../examples/formato-por-categoria-v94.json) | neto **−0,002111** en `codigo`, **negativo en las tres** |
| **T61** | cerrado | [formato-por-categoria-v94.json](../../examples/formato-por-categoria-v94.json) | la latencia y el throughput salen **medidos**, no estimados |
| **T62** | **falsado** | [formato-por-categoria-v94.json](../../examples/formato-por-categoria-v94.json) | **no se cablea**: el neto resta y R38 exige que sume |
| **T63** | cerrado | [formato-por-categoria-v94.json](../../examples/formato-por-categoria-v94.json) | las cuatro categorías, una de ellas con `medida: false` |
| **T64** | cerrado | [formato-por-categoria-v94.json](../../examples/formato-por-categoria-v94.json) | veredicto de P6 y el neto, publicados |

## 2 · Las tres categorías medidas

| categoría | nota antes | nota ahora | Δ nota | acierto | tokens | p50 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **`codigo`** | 0,6465 | **0,8028** | **+0,1563** | 0,40 → **0,85** | 91,3 → **244,4** | 4 270 → **15 037 ms** |
| **`matematicas`** | 0,7122 | **0,7510** | **+0,0388** | 0,90 → **0,95** | 14,2 → 27,1 | 251 → 913 ms |
| **`conocimiento`** | 0,4475 | **0,4517** | **+0,0042** | 0,15 → 0,15 | 12,9 → 15,1 | 802 → 946 ms |

**El formato funciona donde tenía que funcionar.** En `codigo` sube **+0,1563** de nota y **+9
tareas correctas de 20** (de 8 a 17). Es el mejor resultado de una palanca en toda la ronda: **4,5
veces** la predicción de P6a.

## 3 · Las predicciones, una por una

| id | categoría | pedía | midió | veredicto |
| --- | --- | ---: | ---: | --- |
| **P6a** | `codigo` | ≥ +0,07 | **+0,1563** | **cumplida** |
| **P6b** | `matematicas` | ≥ 0,00 (se falsa < −0,03) | **+0,0388** | **cumplida** |
| **P6c** | `conocimiento` | ≥ +0,05 (se falsa < +0,02) | **+0,0042** | **falsada** |
| **P6d** | `creatividad` | techo ≤ 0,6000 | **no se mide**: techo ya conocido | **no aplica, con razón** |

**P6c falsada, y por poco.** La hipótesis era que los 12,8 tokens de `conocimiento` eran una
respuesta **cortada** y no una respuesta breve, y que pedir razonamiento la completaría. **No era
eso:** el formato añade **2,2 tokens** de media y **0 aciertos**. La categoría estaba en 3 de 20 y
sigue en 3 de 20. La respuesta corta **no era el problema**.

## 4 · El neto, y por qué esto decide la fase (T60 y T61)

El formato se aplica **a una categoría** y se recalcula el banco de 140 con la fórmula del contrato:

| categoría | nota global | tokens | p50 | throughput | **neto** |
| --- | ---: | ---: | ---: | ---: | ---: |
| solo `codigo` | 0,5082 → 0,5305 | 39,44 → **61,29** | 940 → 943 | 16,54 → **16,10** | **−0,002111** |
| solo `matematicas` | 0,5082 → 0,5137 | 39,44 → 41,28 | 940 → 962 | 16,54 → 16,55 | **−0,000144** |
| solo `conocimiento` | 0,5082 → 0,5088 | 39,44 → 39,75 | 940 → 962 | 16,54 → 16,54 | **−0,000069** |

**Las tres restan. Ninguna suma.** El desglose de `codigo`, con su signo:

| ítem | peso | antes | después | aporta |
| --- | ---: | ---: | ---: | ---: |
| `calidad_del_banco` | 0,04 | 0,508200 | 0,530500 | **+0,000892** |
| `acierto_del_banco` | 0,02 | 0,350000 | 0,414300 | **+0,001286** |
| `cobertura_de_categorias` | 0,02 | 0,857100 | 0,857100 | 0,000000 |
| `tokens_por_tarea` | 0,03 | 0,380325 | **0,244655** | **−0,004070** |
| `latencia_p50` | 0,06 | 1,000000 | 1,000000 | 0,000000 |
| `throughput` | 0,02 | 0,413622 | 0,402500 | **−0,000222** |
| **total** | | | | **−0,002111** |

**El intercambio es claro y lo dice la aritmética:** `codigo` gana **0,002178** puntos por nota y
acierto, y pierde **0,004292** por tokens y throughput. **Un punto de nota cuesta dos de eficiencia.**

**La causa es la meta de 15 tokens por tarea.** La media del banco es **39,44**, así que
`tokens_por_tarea` está en **0,3803** y cualquier formato que escriba más lo hunde. Con 244 tokens
en 20 tareas, la media global sube a **61,29** y el ítem cae a **0,2447**.

**Y la latencia no se estimó desde los tokens (T61).** En `codigo` el formato gasta **2,7× tokens** y
**3,5× tiempo**: el coste por token **también sube**, porque la respuesta larga tiene más
recuperación y más *attention* sobre un contexto que crece. Suponer proporcionalidad habría dado
**2,7×** en lugar de **3,5×** y habría maquillado el neto.

## 5 · La decisión: no se cablea (T62)

**T62 se cierra FALSADO.** El ticket decía «si P6 se cumple, cablear el formato por categoría», y
**P6 se cumple** en su letra (+0,1563 ≥ +0,07). Pero cablearlo **bajaría la capacidad 0,0021
puntos**, y eso choca de frente con dos reglas que no se mueven:

| regla | qué exige | qué pasaría |
| --- | --- | --- |
| **R38** | la capacidad **sube** ≥ +2,00 o no hay minor | cablear la **baja** |
| **R11** | el porcentaje real se recalcula con evidencia; si baja, se publica | se publicaría una bajada **autoinfligida** |
| **R8** | un ticket cuenta si **mueve una métrica** | mueve la nota de una categoría y **baja** la del sistema |

**Cablear la categoría que gana y publicar que el sistema pierde sería exactamente el error de la
ronda 80**: el cociente que daba «el tejido gana» porque el denominador se eligió después de ver el
numerador. Aquí el numerador es la nota de `codigo` y el denominador es **el banco entero**.

**Lo que sí queda:** el contrato `razonado_breve` sellado, las 60 generaciones ejecutadas y el
artefacto con las tres categorías. Si en la ronda 95 se mueve la meta de tokens o se mide una
categoría con respuestas más cortas, **la medición ya está hecha** y no hay que repetirla.

## 6 · Lo que esta fase deja a la vista, y es un defecto de la fórmula

**`tokens_por_tarea` y `calidad_del_banco` tiran en direcciones opuestas** y la meta de 15 tokens es
tan baja que **cualquier mejora de calidad que cueste tokens sale perdiendo**. Con el banco actual:

| si la nota sube… | cuesta… | ¿compensa? |
| --- | --- | --- |
| +0,10 en las 140 tareas (+0,004 puntos) | +1 token/tarea (−0,0007) | **sí, 5,7×** |
| +0,10 en **20** tareas (+0,00057) | +153 tokens/tarea (−0,0041) | **no, 7× en contra** |

**No se toca la meta en esta ronda.** Moverla para que el formato ganara sería cambiar la regla de
medida después de ver el resultado, que es lo que R14 prohíbe. Se deja escrito para que la ronda 95
lo decida **antes** de medir, no después.

## 7 · La cifra

| qué | valor |
| --- | ---: |
| capacidad antes de la fase | **68,61** |
| capacidad después de la fase | **68,61** |
| **Δ** | **0,0000** |

**La fase mueve 0,00 y se dice sin adornos.** Se gastaron 60 generaciones para aprender que un
formato que sube la nota de una categoría 0,1563 **no sube la del sistema**, y que el cuello está en
`tokens_por_tarea` (0,3803 de 1,0). Esa es la información que faltaba, y no se compra con
conjeturas.

## 8 · La puerta

| cifra | valor |
| --- | ---: |
| pasos | **140** |
| reglas en verde | **111** |

## 9 · El comando

```bash
.venv/Scripts/python.exe scripts/measure-banco-v94.py \
  --contrato examples/contrato-generacion-v94-razonado.json \
  --brazos razonado_breve --categoria codigo \
  --salida examples/formato-codigo-v94.json
.venv/Scripts/python.exe scripts/formato-por-categoria-v94.py
python scripts/check-fase.py 7
```
