# Dos bancos ciegos para un umbral que se elige mirando (v90 · T48)

> **Artefacto de T48.** El umbral de T41 se eligió barriendo. Un umbral elegido mirando los datos y
> validado con esos mismos datos no está validado: está descrito. Este documento parte las 140
> tareas en dos mitades **antes** de medir, las sella, y exige que el umbral sea máximo en las dos.

## 1 · El reparto, y por qué así

| | |
| --- | --- |
| regla | `sha256(identificador de la tarea)` par → banco **B**; impar → banco **A** |
| banco A | **65** tareas |
| banco B | **75** tareas |
| sello A | `sha256(json(banco_a))` publicado en el artefacto |
| sello B | `sha256(json(banco_b))` publicado en el artefacto |

No se reparte por categoría ni por índice: el reparto por categoría ya se usó en los bancos de la
ronda 82 (`ciego-1`, `ciego-2`), y reutilizar el mismo eje de partición convertiría dos bancos en uno
disfrazado. El `sha256` del identificador es **independiente de todo lo que se mide** y se puede
recalcular por cualquiera.

**El sello se publica** por el mismo motivo que el del banco de creatividad: un reparto que no se
puede recalcular no se puede auditar, y sin auditoría «elegí en A y confirmé en B» es una frase
(R72).

## 2 · El resultado del barrido, banco a banco

| banco | `n` | resueltas máximas | umbrales que las alcanzan |
| --- | ---: | ---: | --- |
| A | 65 | **26** | 0,87 – 1,00 |
| B | 75 | **38** | 0,85 – 0,87 |
| total | 140 | **64** | 0,87 |

La intersección es **un solo punto: 0,87**.

## 3 · Lo que confirma, y lo que no

**Confirma** que el umbral no es un artefacto de un banco concreto: los dos lo contienen entre sus
máximos. Un umbral que solo fuera máximo en A y no en B habría quedado como una elección declarada.

**No confirma** que el umbral sea único en cada banco: en A hay **catorce** umbrales que alcanzan el
máximo (0,87 a 1,00), y en B hay **tres** (0,85 a 0,87). El barrido tiene una meseta ancha en A. Por
eso la intersección —y no el «centro» de un intervalo— es lo que se publica: el centro de A sería
0,935 y el de B 0,86, y **el centro de A no está en el conjunto de B**. Dos criterios razonables que
dan umbrales distintos es exactamente la situación en la que hay que decir cuál se usó.

## 4 · El tamaño de la muestra, en su resolución

| banco | resolución de `resueltas` | diferencia máxima observada |
| --- | ---: | ---: |
| A (65 tareas) | 1 tarea | 2 tareas (24 → 26) |
| B (75 tareas) | 1 tarea | 3 tareas (35 → 38) |

Con 65 y 75 tareas, una diferencia de **una** tarea está en el borde y **no se afirma**. Las dos
diferencias que se afirman aquí (2 y 3) superan la resolución, pero por poco: este documento no
sostiene que el umbral 0,87 sea el mejor de los catorce de A. Sostiene lo que se puede sostener —
que está en el conjunto de máximos de los dos bancos.

## 5 · Lo que este documento no afirma

- **No afirma** que 0,87 sea el umbral óptimo del sistema. Es el umbral **identificado** con 140
  tareas y dos mitades.
- **No afirma** que los dos bancos sean independientes del orden de consulta. El orden
  (`ranking_por_aciertos_solos`) se calculó sobre las **140** tareas en la ronda 89, así que las dos
  mitades comparten el orden. Es una fuga conocida y se declara: quitar esa fuga exige recalcular el
  orden dentro de cada banco, y eso es una medición del pool que no está hecha.
- **No usa** los bancos `ciego-1`/`ciego-2` de la ronda 82: son de otro banco de tareas (80 y 60) y
  de otro corpus. Mezclarlos daría dos cifras para un concepto (R123).

## 6 · Reproducirlo

```bash
.venv/Scripts/python.exe scripts/measure-consulta-adaptativa-v90.py
```

Los dos sellos y los dos recuentos quedan en `examples/consulta-adaptativa-v90.json` → `bancos`.
