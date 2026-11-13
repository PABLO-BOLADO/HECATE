# Las reglas de la ronda 94, enumeradas y contrastadas (T3)

> **Ronda 94** · fuente: `scripts/check-rules.py` (paso 23 de `verify.sh`) y `scripts/verify.sh`.

## 1 · Tres números distintos que el prompt confunde en uno

El §3 del prompt 94 dice «se enumeran las **158** reglas» y la ronda 93 publicó «**70 de 158**
gobiernan». Los tres números que aparecen son distintos y solo uno es un recuento:

| número | qué es | cómo se obtiene |
| ---: | --- | --- |
| **162** | techo de **numeración** (la más alta es R158; R159–R162 son las nuevas) | `grep -oE 'R[0-9]+' scripts/check-rules.py \| sort -u -V \| tail` |
| **111** | identificadores `R<n>` **citados** en `check-rules.py`, incluidos comentarios | recuento de `\bR(\d+)\b` |
| **70** | comprobaciones que la **puerta ejecuta** de verdad | `grep -oE '\-\-solo-[a-z0-9-]+' scripts/verify.sh \| sort -u` |

**El recuento honesto es el tercero.** «158» no es cuántas reglas hay: es hasta qué número se ha
numerado. Decir «las 158 reglas» y comprobar 70 es la misma clase de defecto que H2 —una cifra que
se publica y no se lee—, esta vez sobre el propio inventario de reglas.

## 2 · Las reglas que la puerta ejecuta, una por bandera

| # | bandera `--solo-…` | reglas que cita |
| ---: | --- | --- |
| 1 | `ablacion` | R106 |
| 2 | `agregacion-compone` | R95 |
| 3 | `backlog` | (sin cita) |
| 4 | `banco-componible` | R116 |
| 5 | `banco-creatividad` | R114 |
| 6 | `bancos-ciegos` | R91 |
| 7 | `banda070-causa` | R66 |
| 8 | `bandas` | R63 |
| 9 | `bus-cableado` | R83 |
| 10 | `calentamiento` | R47 |
| 11 | `capacidad-4ejes` | R88 |
| 12 | `capacidad-compuesta` | R67 |
| 13 | `capacidad-remide` | R118 |
| 14 | `capacidad-v81` | R86 |
| 15 | `ciego` | R72 |
| 16 | `cierre` | R51 |
| 17 | `cobertura` | R79 |
| 18 | `coherencia` | R80 |
| 19 | `coherencia-supervivientes` | R93 |
| 20 | `colectiva` | R57 |
| 21 | `composicion` | R69 |
| 22 | `composicion-bancos` | R117 |
| 23 | `comunicacion` | R77 |
| 24 | `control-negativo` | R92 |
| 25 | `creatividad-medida` | R119 |
| 26 | `diagnostico-antes` | R97 |
| 27 | `doble-naturaleza` | R62 |
| 28 | `dos-bancos` | R107 |
| 29 | `errata` | R98 |
| 30 | `especialistas` | R71 |
| 31 | `especializacion` | R54 |
| 32 | `estabilizacion` | R50 |
| 33 | `estimacion` | R56 |
| 34 | `estimaciones` | R60 |
| 35 | `formula-respeta-control` | R121 |
| 36 | `ganancia-categoria` | R115 |
| 37 | `genealogia` | R74 |
| 38 | `horas` | R55 |
| 39 | `huerfanos` | (sin cita) |
| 40 | `imputado` | R49 |
| 41 | `instrumento` | R70 |
| 42 | `inteligencia-holistica` | R78 |
| 43 | `intercalado` | R48 |
| 44 | `juez-correccion` | R96 |
| 45 | `juez-final` | R111 |
| 46 | `juez-fp` | R120 |
| 47 | `juez-multi` | R84 |
| 48 | `manifestacion-v81` | R87 |
| 49 | `matriz` | R64 |
| 50 | `objetivo` | R0 |
| 51 | `paper` | R65 |
| 52 | `pareto` | R52 |
| 53 | `pasos` | R112 |
| 54 | `perfil` | R53 |
| 55 | `pool-specialist` | R76 |
| 56 | `pool-v81` | R85 |
| 57 | `potencia` | R73 |
| 58 | `proyeccion-v86` | R113 |
| 59 | `r38-reformulada` | R38, R90 |
| 60 | `remedicion` | R14, R58 |
| 61 | `roles` | R61 |
| 62 | `ruta-artefacto` | R89 |
| 63 | `sintesis-tipo` | R105 |
| 64 | `specialist-distinto` | R94 |
| 65 | `superioridad` | R82 |
| 66 | `umbral` | R46 |
| 67 | `validacion-independiente` | R68 |
| 68 | `veredicto` | R59 |
| 69 | `veredicto-79` | R75 |
| 70 | `versatilidad` | R81 |

**70 comprobaciones.** `scripts/todas-las-reglas-v93.py` las corre todas y las
publica en verde; es lo que la puerta hace en sus pasos 24–137 sin los tests.

## 3 · Contraste con el §3 del prompt 94

| bloque | reglas citadas | en este prompt |
| --- | ---: | :---: |
| 3.1 · Integridad | 6 | sí |
| 3.2 · Método experimental | 10 | sí |
| 3.3 · Los instrumentos | 15 | sí |
| 3.4 · El release y la cadencia | 14 | sí |
| 3.5 · Nuevas de esta ronda | 4 | sí |
| **total citadas** | **49** | |

**De las 49 citadas, 32 existen en
`check-rules.py`** y las demás son nuevas (R159–R162) o no tienen comprobación todavía.

### 3.1 · Reglas que existen y el prompt **no** cita

**79 reglas** de las 111 citadas en `check-rules.py` no aparecen en el §3:

R8 · R21 · R41 · R46 · R47 · R48 · R49 · R50 · R52 · R53 · R54 · R55 · R56 · R57 · R58 · R59 · R60 · R61 · R62 · R63 · R64 · R65 · R66 · R67 · R68 · R69 · R70 · R71 · R74 · R76 · R77 · R78 · R79 · R80 · R81 · R82 · R83 · R84 · R85 · R86 · R87 · R88 · R89 · R90 · R91 · R92 · R93 · R94 · R95 · R96 · R97 · R98 · R105 · R107 · R112 · R113 · R114 · R115 · R118 · R119 · R120 · R129 · R130 · R131 · R134 · R135 · R137 · R138 · R139 · R140 · R141 · R143 · R145 · R146 · R147 · R148 · R150 · R151 · R157

**No se añaden al §3 y no se para la ronda**, y el motivo es que el §3 del prompt no es un
inventario: es la lista de las que **esta ronda puede violar**. Las que faltan son de rondas
cerradas y siguen gobernando por la puerta, que es donde tienen que gobernar. Lo que R133 exige
—«toda cifra del prompt se ejecuta»— se cumple aquí con el recuento de §2, no con una lista de
158 filas copiada a mano.

### 3.2 · Reglas que el prompt cita y no tienen comprobación

R2 · R5 · R109 · R110 · R12 · R11 · R4 · R25 · R26 · R27 · R28 · R29 · R103 · R159 · R160 · R161 · R162 — son las cuatro nuevas (R159–R162) más las de integridad que se comprueban por el propio `verify.sh` (R2, R4, R5, R109, R110) y no por una bandera con nombre.

**Las cuatro nuevas se escriben con comprobación en esta ronda** (T12 R161, T18 R160, T40 R159,
T70 R162). Una regla sin comprobación es un control que existe y no gobierna: no se añade.

## 4 · El comando

```bash
grep -oE '--solo-[a-z0-9-]+' scripts/verify.sh | sort -u | wc -l   # las que gobiernan
grep -oE '\bR[0-9]{1,3}\b' scripts/check-rules.py | sort -u | wc -l  # las citadas
.venv/Scripts/python.exe scripts/todas-las-reglas-v93.py            # las 70 en verde
```

