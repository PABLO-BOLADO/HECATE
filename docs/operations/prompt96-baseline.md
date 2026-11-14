# Prompt 96 · baseline

> **R12** (hipótesis falsable antes de codificar), **R72** (el sello va antes de medir), **R73** (la
> potencia se declara antes), **R124/R157/R166** (el presupuesto se declara y se devuelve) y **R133**
> (la condición se deriva ejecutando la fórmula).
>
> **Este documento se escribe antes de la primera generación.** Las siete predicciones del §7 se
> sellan al final (§9) y no se retocan: si una se falsa, se publica falsada con su tabla (R108).

## 0 · Qué es este documento y qué manda

Trece cifras con su fuente, los tres hechos del prompt 96 con su comando, la aritmética del eje
**ejecutada** y las siete predicciones escritas antes de medir.

**El árbol manda.** Donde este documento y el prompt 96 discrepan, manda el árbol y el desacuerdo
está en [`desacuerdo-p96.md`](desacuerdo-p96.md): siete puntos, tres de ellos aritméticos. Las
cifras que se usan de aquí en adelante son las de este baseline, no las del prompt.

## 1 · Las trece cifras, con su fuente

| # | cifra | valor | fuente / comando |
| ---: | --- | ---: | --- |
| 1 | versión | **4.3.13** | `Cargo.toml` → `[workspace.package] version` |
| 2 | `HEAD` | **`d954cff`** | `git rev-parse --short HEAD` |
| 3 | `origin/main` | **`d954cff`** (= `HEAD`) | `git rev-parse --short origin/main` |
| 4 | árbol | **limpio, 0 ficheros** | `git status --porcelain` |
| 5 | capacidad vigente | **69,27** | `compute-capacity.py --json` |
| 6 | capacidad con umbrales de la `v4.1.0` | **62,36** | `check-capacity-delta.py --json` |
| 7 | **delta de sistema** (el que cuenta para R38) | **−2,38** | idem · línea base **64,74** |
| 8 | delta de definición | **+6,91** | idem (no cuenta para R38) |
| 9 | tests Rust | **1420** | `examples/metrics.json` → `rust_tests` |
| 10 | tests Python | **949** | idem → `python_tests` |
| 11 | pasos de la puerta | **145** · 140 / 138 / 133 | idem → `verify_steps` |
| 12 | documentos · ADR | **896** · **206** | idem → `docs_count`, `adr_count` |
| 13 | comprobaciones de regla · última regla · último ADR | **114** · **R167** · **0216** | `cuenta-reglas.py` · `check-rules.py` · `ls docs/adr` |

**Los cuatro números de la puerta viajan juntos:** 145 / 140 / 138 / 133. Al añadir las cuatro
reglas nuevas (R168–R171) pasan a **149 / 144 / 142 / 137**, y se renumeran **los cuatro** en el
mismo commit o la salida que lee el operador es una cifra inventada.

**`adr_count` 206 no es el número de ADR listados en `docs/adr/README.md`:** es el recuento de
ficheros versionados bajo `docs/adr/`. El último número es **0216**; **0217 está libre** y es el de
esta ronda.

## 2 · Los tres hechos, con su comando y su salida

### H1 · el margen del ítem del minor está en estado, no en puntos

```bash
grep -n "margen" docs/operations/traspaso-p95.md | head -3
#   | 1 | **La rampa de `tareas_compuestas_resueltas`** | el agente | ronda 96 |
#       una fila de 4 de 4 ejecutada; margen **3,9836**, no bloqueada por R10 |

grep -n "0,0656\|margen de puntos" docs/adr/0206-condicion-con-rampa.md
#   72:  | **4** | 1,00 | **0,016393** | **0,0656** |
#   78:  **Y el techo absoluto del ítem son 0,0656 puntos** ...
#   125: | margen **+3,89** | el margen de **estado** es 3,99, pero el de **puntos** es **0,0656** |

.venv/Scripts/python.exe -c "print(round((0.016393-0.004098)*0.04*100, 5))"
#   0.04918
```

**Confirmado.** El traspaso 95 publica **3,9836**; el ADR 0206 §6 ya tenía la errata escrita; el
margen de **puntos** es **0,04918**. El ítem, siendo perfecto, aporta **0,0656** puntos: **no puede
pagar un minor ni ganando las 61 tareas.**

### H2 · el tejido empata con el router

```bash
.venv/Scripts/python.exe -c "import json;d=json.load(open('examples/eje-capacidad-v95.json'));print(d['n'],d['discordantes'],d['solo_tejido'],d['solo_router'],d['estado'],d['p'],d['medible'])"
#   140 22 11 11 0.5 1.0 False
```

**Confirmado.** **140 tareas**, **22 discordantes**, **11 contra 11**, `estado 0,5000`,
`p = 1,0000`, `medible: false`. Es el reparto más compatible con el azar que existe: exactamente la
mitad. **La cifra subió 0,75 en la ronda 95 porque se cobró la cobertura entera (R167), y lo que se
cobró fue un empate.**

### H3 · el software no llega a los 1,65 y el hardware sí

```bash
.venv/Scripts/python.exe -c "import json;d=json.load(open('examples/hardware-decision-v95.json'));print(d['capacidad_con_el_hardware_comprado'], d['alcanza_el_objetivo_del_minor']['alcanza'], d['condicion_a_del_adr_0061']['cumple_con_hardware'])"
#   72.6033 True False
```

**Confirmado, y con las dos condiciones delante (R171):**

| condición | exige | hoy | con la compra | ¿cruza? | quien decide |
| --- | ---: | ---: | ---: | :---: | --- |
| **release** (R38) | 70,92 | 69,27 | **72,6033** | **sí**, holgura 1,6833 | la ronda |
| **compra** (ADR 0061 · condición A) | 80,00 | 69,27 | **72,6033** | **no**, faltan 7,3967 | **el titular** (condición B) |

La condición A está en **3 de 4**: solo falla la capacidad (`las_cuatro_en_a`).

## 3 · La aritmética del eje, ejecutada (D1 del desacuerdo)

**El eje no compara 140 contra 140: compara los 22 pares discordantes**, y hoy gana 11 y 11.
`estado = solo_tejido / (solo_tejido + solo_router)`; `resolucion-ejes-v95.py:77` declara el paso
como `1/22 = 0,045455`.

| k de 22 | estado | Δ puntos | `p` (dos colas) | ¿significativo? |
| ---: | ---: | ---: | ---: | :---: |
| **11 (hoy)** | 0,5000 | **0,00** | 1,0000 | no |
| 15 | 0,6818 | +1,0909 | 0,1338 | no |
| **17** | **0,7727** | **+1,6364** | **0,0169** | **sí** |
| 20 | 0,9091 | +2,4545 | 0,0004 | sí |
| **22 (todas)** | 1,0000 | **+3,0000** | 0,0000 | sí |

**Umbrales binomiales exactos, por `n`** (dos colas, `p₀ = 0,5`):

| `n` | hacen falta | `p` | qué banco es |
| ---: | ---: | ---: | --- |
| 8 | 8 | 0,007812 | el banco estrecho de la ronda 88 |
| **22** | **17** | **0,016901** | **los discordantes del eje de hoy** |
| 61 | 39 | 0,039617 | el banco compuesto |
| 140 | 83 | 0,034236 | **el banco entero — no el `n` del eje** |

**El prompt mezcla los dos `n`.** El «83 de 140» es correcto **para 140**, y el eje no tiene 140
pares que comparar: tiene **22**. La resolución que se declara (R126) es **17 de 22**.

**Lo que esto vale para el minor:** con **17 de 22** el eje paga **+1,6364**, a **0,0136** de los
1,65 que faltan; sumado a la firma humana (**+0,2858**):

$$69{,}27 + 1{,}6364 + 0{,}2858 = \mathbf{71{,}1922}$$

**Cruza con 0,2722 de holgura.** Sin la firma: **70,9064**, a **0,0136**. **No se promete:** se
publica la tabla y la fase 2 mide cuántas de las 22 gana el mecanismo.

## 4 · Los ítems, con estado **leído** y estado **medido** (D3 del desacuerdo)

**La fórmula lee `calidad-banco-v94-analisis.json`** (`RONDA_ACTUAL = 94`): la nota medida en la
ronda 95 (**0,5605**) todavía **no** entra. Las dos columnas van separadas o la fila miente.

| ítem | peso | estado **leído** | margen (del leído) | estado medido | ¿disponible? |
| --- | ---: | ---: | ---: | ---: | --- |
| `nodos_fisicos` | 0,05 | 0,3333 | **3,3333** | — | **sí**: 360 USD, decide el titular |
| `capacidad_solo_tejido` | 0,06 | 0,5000 | **3,0000** | — | **sí**, exige ganar 17 de 22 |
| `cobertura_de_categorias` | 0,02 | 0,8571 | **0,2858** | — | **sí**, exige firma humana (R125) |
| `calidad_del_banco` | 0,04 | **0,5082** | **1,9672** | 0,5605 → 1,758 | **no**: `fuente_retirada` |
| `tokens_por_tarea` | 0,03 | 0,3803 | **1,8590** | — | **no**: `fuente_retirada` |
| `cobertura_coste` | 0,04 | 0,0000 | 4,0000 | — | **no**: retirado por su control |
| `coherencia` | 0,03 | 0,0000 | 3,0000 | — | **no**: retirado por su control |
| `versatilidad` | 0,02 | 0,0000 | 2,0000 | — | **no**: 0 de 5 en cinco rondas |
| `tareas_compuestas_resueltas` | 0,04 | 0,0041 | **3,9836 estado · 0,0492 puntos** | — | techo **0,0656** puntos |
| `latencia_p50` | 0,06 | 1,0000 | 0,0000 | — | saturado |
| los otros 15 | 0,58 | — | — | — | tabla completa en la fase 1 (T16) |

**Dos unidades en la misma columna es el defecto que R168 cierra.** El margen de
`tareas_compuestas_resueltas` es **3,9836 en estado** y **0,0492 en puntos**; el de los demás es
**solo de puntos**. Desde esta ronda, todo margen lleva su unidad en el nombre del campo.

## 5 · El presupuesto, declarado antes (R124, R157, R166)

| fase | qué | generaciones | prioridad |
| --- | --- | ---: | --- |
| 2 · T21 | línea base: tejido actual contra router, 140 tareas | **140** | **1** (la ruta del producto) |
| 2 · T23 | el mecanismo nuevo, sobre las 140 | **140** | **1** |
| 3 · T31 | `calidad_del_banco` con el juez completo | **70** | **2** |
| 3 · T32 | `tokens_por_tarea` con el juez vigente | **70** | 2 |
| 2 · T24 | la ablación | **0** (misma tanda que T23) | 1 |
| — | margen para repeticiones y fallos de red | **40** | — |
| **total** | | **460** | techo 500 |

**Reparto por prioridad (R157):** prioridad 1 = **280**, prioridad 2 = **140**, margen = **40**.

**Orden de sacrificio, declarado antes (R157.3):** si el presupuesto no llega, se recorta **la
fase 3**, que cierra `propuesta_con_ADR` con su comando literal. **No se recorta la fase 2**: es el
único cambio de producto de la ronda, y sin él la 96 es otra ronda de instrumento — la sexta de
cinco.

**R166 se aplica a esta misma tabla:** al cerrar se publican `declarado` y `ejecutado` por fase; si
`ejecutado / declarado < 0,90` se dice cuántas quedaban, por qué no se usaron, y **se devuelven**.

## 6 · Los sellos de los bancos, antes de medir (R72)

| banco | fichero | sha256 | cuándo |
| --- | --- | --- | --- |
| canónico de 140 tareas | `examples/judge-tasks.json` | `6146a9c9…` (ronda 95, T47) | ya sellado |
| banco ciego 1 | `examples/blind-bank-1.json` | *(se re-sella en T20)* | antes de la primera generación de la fase 2 |
| banco ciego 2 | `examples/blind-bank-2.json` | *(idem)* | idem |
| banco compuesto | `examples/composite-bank-v78-p1.json` | *(idem)* | idem |

**Se sellan con `separators=(",", ":")` y claves ordenadas**, que es lo que la ronda 87 aprendió a
costa del banco de creatividad: un sello que no se puede recalcular no sella. **El sello va antes de
la primera generación, no después.**

## 7 · Las siete predicciones, escritas ANTES de medir (R12, R73)

**No se retocan.** Si una se falsa, se publica falsada con su tabla (R108) y **no se re-mide** sin
reabrir el ADR (R14).

| # | predicción | criterio de falsación | con qué se contrasta |
| --- | --- | --- | --- |
| **P1** | el margen de puntos de `tareas_compuestas_resueltas` es **0,0492 ± 0,002** | fuera de banda → la rampa o la base están mal, y H1 se retira con su medición | T9 (0 generaciones) |
| **P2** | el mecanismo nuevo hace que el tejido gane **≥ 17 de los 22 discordantes** | `< 11` → el mecanismo **empeora** el empate; se publica y **no se cablea** (R164) | T25 |
| **P3** | el mecanismo **no** sube los tokens más de **+15 %** | `> +30 %` → gana por escribir más, que es el juez de longitud de la ronda 56 con otro nombre | T26 |
| **P4** | la ablación **nombra la causa** y el delta de nota entre tejido y ablación es **≥ 0,10** | `< 0,05` → el mecanismo no produce la diferencia; se nombra la causa real | T27 |
| **P5** | las dos fuentes re-medidas dan `fuente_retirada: false` y **al menos una** conserva **≥ 1,0** de margen | las dos pierden margen → se publica la bajada entera (R11) | T34 |
| **P6** | la capacidad cierra **< 70,92** y **no** se emite `v4.4.0` | `≥ 70,92` → sí hay minor y R38 se cumple | T72 |
| **P7** | el censo de documentos en español tiene cifra medida y **≥ 40 lotes** posibles | sin censo → no hay traducción y se declara el hueco | T41 |

**P2 se corrige contra el prompt**: el prompt pide «≥ 40 de 140», que no es alcanzable en un eje de
22 discordantes (D1). El umbral se escribe **en el `n` del eje**: **17 de 22**, que es el 50 % más
lo que exige la binomial. **Es más exigente en proporción** (17/22 = 77 % frente a 40/140 = 29 %) y
**más barato en puntos** (+1,64 frente a un techo de +3,00).

**P3 y P4 son la prueba del producto.** Si P2 se falsa, el tejido no compone y se dice. Si P3 se
falsa, gana por longitud. Si P4 se falsa, el mecanismo no es el que produce la diferencia.

**Potencia de P2, declarada antes (R73):** con `n = 22` y `p₀ = 0,5`, `P(X ≥ 17) = 0,0084`. **La
potencia es baja por construcción: el eje tiene 22 pares.** Se declara y no se disfraza.

## 8 · Lo que la ronda declara al abrir, y no al cerrar

| escenario | qué exige | capacidad | ¿minor? |
| --- | --- | ---: | --- |
| **pesimista** | el tejido sigue empatando (11 de 22) | **69,27 + 0,0492 = 69,32** | **no** |
| **medio** | gana **17 de 22** y **no** llega la firma humana | 69,27 + 1,6364 = **70,9064** | **no**, a 0,0136 |
| **optimista** | gana **17 de 22** y llega la firma humana | 69,27 + 1,6364 + 0,2858 = **71,1922** | **sí**, holgura 0,2722 |
| **con hardware** | se compran los dos nodos | 69,27 + 3,3333 = **72,6033** | **sí**, holgura 1,6833 |

**Se dice al abrir: la ruta de software cruza solo si (a) el tejido gana 17 de los 22 pares —lo que
hoy es 11— y (b) una persona firma la hoja de `creatividad`.** Las dos cosas a la vez, y la segunda
depende de una persona (R125), no de la ronda. **La ruta de hardware cruza sola.** El prompt **no
promete minor**.

## 9 · El sello de este documento

**Se calcula sobre todo lo anterior, sin esta sección.** Así es recalculable: un sello que no se
puede recalcular no sella (ronda 87, ADR 0150).

- `sha256` de este fichero **sin esta sección**: `2ffbd4a4b733a354809fe3ded625d23801bb62377647a1e21e81e9356a049384`

**Se calcula sobre el fichero normalizado a LF**, porque el fin de línea no es contenido: `.gitattributes`
fuerza LF en el blob y el disco puede tener CRLF, así que una huella tomada con CRLF no reproduce el
blob que se publica. La ronda 95 pagó esto con el sello de creatividad.

```bash
# recalcular: todo menos las líneas desde '## 9 · El sello', normalizando a LF
sed '/^## 9 · El sello/,$d' docs/operations/prompt96-baseline.md | tr -d '\r' | sha256sum
```
