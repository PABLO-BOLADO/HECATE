# Baseline de la ronda 95 · «la nota se paga en estructura, no en tokens»

> **Ronda 95** · base `v4.3.12` (`d3b30ab`) · capacidad **68,52** · objetivo R38 **70,92** ·
> falta **+2,40**.
>
> **R12** (hipótesis falsable antes de codificar) y **R72** (el sello va antes de medir). Este
> documento se escribe **antes de la primera generación**; cambiarlo después invalida las
> predicciones, no las mejora.

## 1 · Las doce cifras de T1, y su resultado

| qué | el prompt dice | el árbol dice | ¿cuadra? | fuente |
| --- | ---: | ---: | :---: | --- |
| `git describe --tags` | `v4.3.12` | **`v4.3.12`** | sí | tag anotado |
| `version` en `Cargo.toml` | `4.3.12` | **`4.3.12`** | sí | `[workspace.package]` |
| `git status --porcelain` | 0 líneas | **0** | sí | R5 |
| `verify_steps` | 141 | **141** | sí | `examples/metrics.json` |
| `verify_steps_without_rust` | 136 | **136** | sí | idem |
| `verify_steps_without_python` | 134 | **134** | sí | derivado `141 − 7` |
| pasos con las dos | 129 | **129** | sí | derivado `141 − 5 − 7` |
| `rust_tests` | 1420 | **1420** (1414 + 6 ignorados) | sí | idem |
| `python_tests` | 937 | **937** | sí | idem |
| `docs_count` | 868 | **868** | sí | idem |
| `adr_count` | 197 | **197** | sí | idem |
| `capacidad` | 68,52 | **68.52** | sí | `compute-capacity.py --json` |
| crates del plano de control | 10 | **10** | sí | `ls crates/core/ \| wc -l` |
| último ADR | 0207 | **0207** (`0208` libre) | sí | `ls docs/adr/02*.md` |
| última regla | R162 | **R162** | sí | `check-rules.py` |
| backlog | 8 de 15 | **8** | sí | `traspaso-p94.md` §3 |

**Las diecisiete cuadran.** La ronda arranca sobre la base que el prompt describe y **no hay
`desacuerdo-p95.md` por base falsa**: el que hay es una errata de transcripción con consecuencia
aritmética, documentada en §3 de este baseline y en su propio fichero.

## 2 · Los tres hechos, con su comando y su salida

### H1 · el coste está en dos categorías

```text
categoria            n    nota    acierto   tokens   tokens_tot
codigo              20   0.6465    0.40      91.35      1827.0
conocimiento        20   0.4475    0.15      12.85       257.0
creatividad         20   0.2190    0.00      15.25       305.0
depuracion          20   0.6415    0.40     112.00      2240.0
matematicas         20   0.7122    0.90      14.20       284.0
razonamiento        20   0.4546    0.30       7.95       159.0
uso_herramientas    20   0.4359    0.30      22.45       449.0
-----------------------------------------------------------------
total 5521.0   media 39.4357   cuota codigo+depuracion 0.7366
```

**Confirmado:** `0.7366` = **73,7 %** del gasto en el 28,6 % de las tareas (40 de 140). El prompt
dice 73,7 %; el árbol da 73,66 %. **Cuadra.**

Ratio de nota por token: `0,7122 / 14,20 = 0,05016` frente a `0,6415 / 112,00 = 0,005728`
→ **8,76×**. El prompt dice 8,8×. **Cuadra.**

### H2 · el presupuesto declarado y el no ejecutado

```text
docs/operations/traspaso-p94.md:70: | presupuesto ejecutado | **148 + 60 = 208** de **438** | fases 4 y 7 |
docs/operations/resolucion-ejes-v94.md:77: **No se paga, y se dice por qué:** el presupuesto de la ronda 94 (**438**) está gastado en las fases
```

**Confirmado literalmente.** Declarado **438**, ejecutado **208**, quedaron **230**, y el trabajo
aplazado (el eje) costaba **140**: cabía **1,64 veces**. El documento dice «está gastado».
**No lo estaba.** Es R166.

### H3 · la nota efectiva y las dos categorías ilegibles

```text
0.5*0.6056 + 0.5*0.4108 = 0.5082        <- publicado: 0.5082
brazo con_instruccion: nota 0.5082 · acierto 0.35 · correccion 0.6056 · razonamiento 0.4108
                       tokens 39.44 · latencia_p50 940.4 · truncadas 0 · comparable True

techo_del_instrumento (respondiendo la referencia literal):
  codigo            0.8333  3 de 20 correctas   legible True
  conocimiento      0.7500  5 de 20            legible True
  creatividad       0.6000  0 de 20            legible False
  depuracion        0.6000  0 de 20            legible False
  matematicas       0.7500  20 de 20           legible True
  razonamiento      0.7500  10 de 20           legible True
  uso_herramientas  0.7500  10 de 20           legible True
```

**Confirmado, y con la contradicción:** `depuracion` publica en `por_categoria`
`acierto 0.40`, **`correctas 8`** — y el techo del mismo artefacto dice **0 correctas** respondiendo
la referencia. **Una de las dos cifras es falsa.** T19 la diagnostica.

## 3 · El desacuerdo con el árbol

**Un solo desacuerdo, y no es de base: es una errata de transcripción con consecuencia
aritmética.** El prompt asigna a `capacidad_solo_tejido` un **peso 0,03**; el árbol le da **0,06**
(`scripts/compute-capacity.py:217`). Se documenta entero en
[`desacuerdo-p95.md`](desacuerdo-p95.md), y sus tres consecuencias son:

| cifra del prompt | cifra vigente (árbol) | dónde |
| ---: | ---: | --- |
| margen de `capacidad_solo_tejido` **1,8750** | **3,7500** | §1.1 |
| Σ pasos mínimos **0,7750** | **1,1500** | §1.2 |
| ruta B **±0,675** | **±1,350** | §1.3 |
| suma honesta **70,90** («faltan 0,04») | **71,571** («sobran 0,651 en el techo») | §1.4 |

**Y una consecuencia que hay que decir:** con el peso real, **dos pasos mínimos en cada eje suman
2,30 y SÍ cruzan R38**, mientras el prompt §2.4 afirma que no lo harían (1,55). La conclusión
«un paso mínimo no paga el minor» **sobrevive** (1,15 < 2,00); la de «ni dos» **no**.

**Y un comando inexistente, por segunda ronda:** el §5 y el T3 mandan
`estado-ronda.py --iniciar 95 --fases 10 --tickets 86` y `--hecho`. Ese script es de **solo
lectura** —su `main()` solo mira `--ronda` y `--json`— y ya quedó anotado en
`rounds/v94/ledger.json` (`nota_hallazgo_ledger`). El libro se escribe con
`scripts/inicia-ledger-v95.py`, que se deja en el árbol porque **es la segunda vez** (R21, R145).

## 4 · Las siete predicciones, escritas ANTES de medir

**Fecha: 2026-11-13.** Cada una lleva su criterio de falsación. Ninguna se reescribe después de
ver el número (R14): si se falsa, se publica falsada.

| # | predicción | criterio de falsación | cómo se contrasta |
| --- | --- | --- | --- |
| **P1** | `codigo` + `depuracion` suman **≥ 70 %** de los tokens del banco | `< 60 %` → el coste es global y la ruta A no existe | §2 · **0 generaciones**, con las 140 respuestas en disco |
| **P2** | el mejor formato corta **≥ 35 %** de los tokens de esas dos categorías | `< 15 %` → el formato no toca el gasto | fase 4 · T39 |
| **P3** | ese formato cuesta **≤ 0,04** de nota en esas dos categorías | `> 0,08` → la prosa lleva la nota y el formato se falsa | fase 4 · T39 |
| **P4** | `razonamiento` sube **≥ +0,06** con **≤ +15 tokens** en el formato estructurado | `< +0,03` **o** `> +30 tokens` → la estructura no se compra barata | fase 4 · T40 |
| **P5** | el **neto del banco entero** del ganador es **> 0** y la capacidad sube **≥ +0,30** | `≤ 0` → no se cablea, se publica con su signo (R164) | fase 5 · T52 |
| **P6** | la capacidad cierra **< 70,92** y **no** se emite `v4.4.0` | `≥ 70,92` → sí hay minor y R38 se cumple | fase 9 · T82 |
| **P7** | el eje de capacidad se mide con **140 generaciones** y **publica su `p`** | no se mide → `propuesta_con_ADR` **con las generaciones disponibles escritas** (R166) | fase 3 · T31 |

**P3 y P4 son la prueba del instrumento.** Si P3 falla, la nota de esas dos categorías es de prosa
y no de contenido. Si P4 falla, el juez no premia estructura y lo que premia es longitud — que es
el defecto del `MockEvaluator` de la ronda 56 con otro nombre.

## 5 · El presupuesto, declarado antes (R124, R157, R166)

| fase | qué | generaciones | prioridad |
| --- | --- | ---: | --- |
| 3 · T28 | el eje de capacidad sobre 140 tareas | **140** | **1** (cierra la excusa de 4 rondas) |
| 4 · T36 | `codigo` × 3 formatos | **60** | **2** (decide la ruta A) |
| 4 · T37 | `depuracion` × 3 formatos | **60** | 2 |
| 5 · T48 | el ganador sobre las 140 canónicas | **140** | **3** (R152, los seis ítems) |
| — | margen para repeticiones y fallos de red | **40** | — |
| **total** | | **440** | techo 500 |

**Orden de sacrificio, declarado antes (R157.3):** si el presupuesto no llega, se recorta **la fase
5**, que cierra `propuesta_con_ADR` con su comando literal, y **el formato no se cablea**. **No se
recorta la fase 3**: es la que la ronda 94 ya aplazó una vez y la única cuyo aplazamiento ya está
escrito (V94-2).

**R166 se aplica a esta misma tabla:** al cerrar, se publican `declarado` y `ejecutado` por fase, y
si `ejecutado / declarado < 0,90` se dice **cuántas quedaban** y por qué.

## 6 · Los sellos de los bancos, antes de medir (R72)

| banco | fichero | sha256 |
| --- | --- | --- |
| canónico de 140 tareas | `examples/judge-tasks.json` | *(se sella en T26, antes de la primera generación de la fase 3)* |
| banco ciego 1 | `examples/blind-bank-1.json` | *(idem)* |
| banco ciego 2 | `examples/blind-bank-2.json` | *(idem)* |

**Se sellan en T26 con `separators=(",", ":")` y claves ordenadas**, que es lo que la ronda 87
aprendió a costa del banco de creatividad: un sello que no se puede recalcular no sella.

## 7 · Lo que la ronda declara al abrir, y no al cerrar

1. **La ronda baja o sube, y las dos se publican.** Las tres últimas bajaron por honestidad
   (−1,55, −0,55). Una cuarta no sería un fracaso: sería el mismo patrón.
2. **El escenario realista es 69,5 – 70,2 y sin minor** (§4.3 del prompt). Con el peso real del eje,
   **el techo sube a 71,571** y hay **una** configuración que cruza; **ninguna de sus cuatro rutas
   está garantizada**.
3. **La única palanca medida que cruza 70,92 sola es comprar dos nodos** (`+3,3333` → 71,85), y
   **no** satisface la condición A del ADR 0061 (exige 80 %; faltan 11,48). **La decisión es del
   titular**, y la ronda se la deja con el número, no con la compra hecha.
4. **Dos categorías no pueden aprobar ni con la respuesta de oro.** Si no hay persona que etiquete
   (R125), el hueco **sigue**, y se dice.

## 8 · El sello de este documento

**Se calcula sobre todo lo anterior, sin esta sección.** Así es recalculable: un sello que se
recalcula con el fichero dentro no sella nada.

- `sha256` de este fichero **sin esta sección**: `114010fede3d3acf4055437a579a01a9523a762e199dea645986c40ca246881d`

```bash
# recalcular: todo menos las lineas desde '## 8 · El sello'
sed '/^## 8 · El sello/,$d' docs/operations/prompt95-baseline.md | sha256sum
```
