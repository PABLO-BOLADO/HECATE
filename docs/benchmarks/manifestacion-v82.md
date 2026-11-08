# Los cuatro ejes, con dos bancos ciegos y control negativo · ronda 82

> **⚠ ERRATA PUBLICADA · la fila de `coherencia` de esta tabla no es válida.** La cifra `0,3750`
> frente a `0,5208` que se lee más abajo **era un artefacto del instrumento**: `usadas / consultadas`
> tiene suelo `1/3` por construcción y su control no barajaba ese estadístico. La retractación, con la
> cita del código y la aritmética, está en
> [`errata-coherencia-v83.md`](errata-coherencia-v83.md) y la definición vigente es
> [`ADR 0125`](../adr/0125-coherence-vs-random.md) (R93). **Las otras tres filas siguen vigentes.**
>
> **T43.** La tabla que pide R91 y R92 junta: `eje | banco 1 | banco 2 | control negativo | nivel |
> cuello`. Las cifras salen de `examples/ejes-ciegos-v82.json` y `examples/control-negativo-v82.json`,
> producidos por `scripts/measure-ejes-v82.py` sobre las respuestas ya volcadas, **sin llamar a ningún
> modelo**.

## 1 · La tabla

| eje | banco 1 (80) | banco 2 (60) | control negativo (banco 1) | nivel | cuello |
| --- | ---: | ---: | --- | --- | --- |
| **capacidad** | **0,4444** (4/9) | **0,5714** (8/14) | `efecto real`: 0,4444 → **0,0000** al barajar la tarea | **`manifiesta parcial`** | el **juez** no distingue acuerdo de corrección |
| **cobertura/coste** | **0,4205** | **0,5207** | `efecto real`: 0,4205 → **0,0000** | **`no manifiesta`** | la **coordinación** consulta 3 y no resuelve más que 1 |
| **coherencia** | **0,3750** | **0,3889** | **`efecto real (negativo)`**: 0,3750 real contra **0,5208** del azar | **`manifiesta`** | — |
| **versatilidad** | **0,0000** | **0,0000** | `fragil`: 0,0000 → 0,0000 (no hay victorias que perder) | **`no manifiesta`** | el **pool** tiene un solo `Specialist` |

**Los dos bancos coinciden en las cuatro señales**: capacidad por debajo del empate en los dos,
cobertura con el tejido por debajo del router en los dos, coherencia en 0,375-0,389 en los dos, y
versatilidad en cero en los dos. **No hay un banco que salve al otro.**

## 2 · Qué significa cada cifra, sin traducción amable

### Capacidad · `0,4444` y `0,5714`

De las 80 tareas del banco 1, **solo 9 permiten comparar**: el tejido gana 4, el router gana 5. Las
otras 71 las resuelven las dos, las fallan las dos, o no son del mismo tipo.

$$\text{capacidad} = \frac{4}{4+5} = 0{,}4444 \qquad \frac{8}{8+6} = 0{,}5714$$

**Los dos por debajo o cerca del empate (0,5)**, y **ninguno cruza `p < 0,05`**: `p = 1,0000` y
`p = 0,7905`. En el banco 1 el tejido **pierde**; en el banco 2 gana por poco. **La suma no es una
victoria.**

### Cobertura/coste · `0,4205` y `0,5207`

Tareas resueltas por **1 000 tokens**, con el denominador declarado en el ADR antes de medir:

| | banco 1 | banco 2 |
| --- | ---: | ---: |
| tejido | **5,4952** tareas/1 000 tok | **3,0368** |
| router | **13,0678** tareas/1 000 tok | **5,8320** |
| cociente | **0,4205** | **0,5207** |

El router **duplica** al tejido en cobertura por unidad de cómputo. Es la consecuencia directa de que
el tejido gaste **7 461 tokens** donde el router gasta **3 214** para un número parecido de aciertos
(41 contra 42).

### Coherencia · `0,3750` y `0,3889`, y este es el hallazgo

La fórmula es `usadas / consultadas`: de cada 3 aportaciones del bus, cuántas se acaban usando:

| | banco 1 | banco 2 |
| --- | ---: | ---: |
| usadas | 90 | 70 |
| consultadas | 240 | 180 |
| **coherencia** | **0,3750** | **0,3889** |

**Y el control negativo da 0,5208.** Es decir: **barajar el uso de las aportaciones produce MÁS
coherencia que el uso real.** El tejido no solo desaprovecha el bus — lo desaprovecha **peor que el
azar**.

> **Llamar `artefacto` a esto sería retirar el eje justo cuando ha encontrado lo que buscaba.** R82 lo
> prohíbe y el ADR 0122 lo razona: el eje manifiesta, y manifiesta **en negativo**. Es un defecto
> real del sistema, no un defecto del instrumento.

### Versatilidad · `0,0000` en los dos

**0 de 2 categorías exigidas.** Los `categorias_ganadas` de los dos bancos son **listas vacías**. Y no
es que el tejido empate: es que **pierde en todas las categorías donde se compara**:

| categoría | tejido | mejor célula | n |
| --- | ---: | ---: | ---: |
| `matematicas` | 0,7903 | **0,8452** | 20 |
| `codigo` | 0,7235 | **0,8044** | 20 |
| `creatividad` | 0,3382 | **0,4126** | 20 |
| `uso_herramientas` | 0,6538 | **0,7004** | 20 |
| `conocimiento` | 0,6225 | **0,6858** | 20 |
| `razonamiento` | 0,6187 | **0,6721** | 20 |
| `depuracion` | 0,5622 | **0,6785** | 20 |

**7 categorías, 7 derrotas.** El cuello es el **pool**: con un solo `Specialist` activo, el tejido no
tiene de dónde sacar una célula mejor que la mejor célula. R85 pide dos con nichos distintos.

## 3 · Los cuatro controles, y qué se barajó en cada uno

El banco de control es `ciego-1-v82.json`, con semilla **82** y una caída mínima de **0,05** para
declarar que la señal desaparece.

| eje | qué se barajó | real | barajado | desenlace |
| --- | --- | ---: | ---: | --- |
| capacidad | **la tarea**: cada tarea se empareja con las respuestas de **otra** tarea | 0,4444 | 0,0000 | `efecto real` |
| cobertura/coste | **la tarea**, igual | 0,4205 | 0,0000 | `efecto real` |
| coherencia | **el uso**: `usadas += rng.randint(0, len(consulta))` | 0,3750 | **0,5208** | **`efecto real (negativo)`** |
| versatilidad | **la categoría**: `sample` de categorías | 0,0000 | 0,0000 | `fragil` |

**Los tres primeros barajados fallaron antes de llegar a estos** y están documentados en el
[ADR 0122 §7](../../adr/0122-negative-control-v82.md):

1. **Intercambiar tokens entre arquitecturas** dio 1,00. **Un intercambio no es un barajado**: reparte
   lo mismo entre las dos partes y el cociente no se mueve.
2. **La coherencia como `consultadas / disponible`** valía 3/6 = 0,5, una **constante de diseño** que
   ningún barajado podía mover. Se cambió a `usadas / consultadas`.
3. **La versatilidad en 0 no puede caer.** Su control hubo que **invertirlo**: `artefacto` solo si el
   barajado **sube** más de 0,05; si no, `fragil`.

> **Una constante no puede ser el estado de un eje. Un eje que vale cero no puede bajar.**

## 4 · Cómo entra esto en la capacidad

Los cuatro ejes pesan **0,15** en la fórmula de 25 ítems (R88, ADR 0118), y **aportan 0,0547**:

| eje | peso | estado | aporta |
| --- | ---: | ---: | ---: |
| capacidad | 0,06 | 0,4444 | 0,0267 |
| cobertura/coste | 0,04 | 0,4205 | 0,0168 |
| coherencia | 0,03 | 0,3750 | 0,0112 |
| versatilidad | 0,02 | 0,0000 | 0,0000 |
| | | | **0,0547** |

El detalle del reparto y su efecto (capacidad **74,41 % → 70,38 %**) está en
[`capacity-v82.md`](../operations/capacity-v82.md).

## 5 · Cómo se comprueba

```bash
.venv/Scripts/python.exe scripts/measure-ejes-v82.py          # regenera las cifras
.venv/Scripts/python.exe scripts/check-rules.py --solo-bancos-ciegos
.venv/Scripts/python.exe scripts/check-rules.py --solo-control-negativo
```

`--solo-control-negativo` exige los cuatro ejes, un desenlace dentro del vocabulario
`{efecto real, efecto real (negativo), fragil, artefacto, sin control}`, el campo
`senal_con_barajado` publicado, los cuatro documentos `control-negativo-<eje>-v82.md`, y que un eje
`artefacto` **no** pueda llevar `entra_en_la_formula: true`.

## 6 · Lo que este documento no hace

- **No suaviza la coherencia.** 0,3750 contra 0,5208 de azar es un defecto, y se publica como defecto.
- **No declara `artefacto` en ningún eje.** R82 lo prohíbe, y aquí además sería falso: los controles
  distinguen señal de ruido en los cuatro.
- **No promete que los ejes suban.** Nombra los cuellos —juez, coordinación, pool— y los dos ataques
  de la fase 4 los atacaron y no los movieron
  ([`eje-capacidad-v82-final.md`](eje-capacidad-v82-final.md)).
