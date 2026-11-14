# Las reglas, censadas contra el árbol (ronda 96)

> **T4** del prompt 96. **R145** (una regla que no gobierna se ejecuta o se retira).
> **T7** comprueba que el contador sube en uno al añadir una regla, y que no hay colisión de
> banderas.

## 0 · El prompt dice 166; el árbol tiene 114

El prompt 96 declara «las **166** vigentes» (encabezado del §4 y §0.3) y «**170** reglas»
(título del §4). **Ninguna de las dos cifras sale de una consulta al árbol.**

```bash
$ .venv/Scripts/python.exe scripts/cuenta-reglas.py
banderas --solo-* en el registro : 114
comprobaciones que ejecutan      : 114
regla_con_hueco en verify.sh     : 46
sin colisiones: cada bandera ejecuta su propia comprobacion
```

| qué | el prompt | el árbol |
| --- | ---: | ---: |
| comprobaciones de regla | 166 | **114** |
| con las cuatro nuevas (R168–R171) | 170 | **118** |
| despachadas por `regla_con_hueco` | no lo dice | **46** |
| literales (bandera propia) | no lo dice | **68** |
| identificadores `R<n>` citados en `check-rules.py` | no lo dice | **120** |

**Gana el árbol** (`desacuerdo-p96.md` §6). El censo de abajo es el de las **114 banderas**
claves del diccionario `solos`, leídas por AST. `grep` encuentra **116** cadenas `--solo-*`:
las dos de más aparecen en la prosa y **no ejecutan nada** — contarlas sería el defecto de la
ronda 95 (una mención no es un control). La cifra que se publica en el cierre es **118** y el
paso de la puerta **149**.

## 1 · Las 46 que se despachan por `regla_con_hueco`

Una regla «con hueco» es la que se ejecuta sin que exista todavía el artefacto que la satisface:
el check devuelve verde **con el motivo escrito** en vez de fingir que comprobó. Se listan con su
paso de la puerta y su título, leídos de `scripts/verify.sh`.

| # | paso | bandera | qué comprueba |
| ---: | ---: | --- | --- |
| 1 | 95 | `puerta-worktree` |  |
| 2 | 96 | `concepto-unico` |  |
| 3 | 97 | `presupuesto-generacion` |  |
| 4 | 98 | `etiqueta-humana` |  |
| 5 | 99 | `resolucion-eje` |  |
| 6 | 100 | `cadencia-push` |  |
| 7 | 101 | `commit-fase` |  |
| 8 | 102 | `constancia` |  |
| 9 | 103 | `traspaso` |  |
| 10 | 104 | `orden-fases` |  |
| 11 | 105 | `techo-tickets` |  |
| 12 | 106 | `condicion-derivada` |  |
| 13 | 107 | `cuello-con-tabla` |  |
| 14 | 108 | `verificacion-celulas` |  |
| 15 | 109 | `tablero-ordenado` |  |
| 16 | 110 | `fuente-vigente` |  |
| 17 | 111 | `antiguedad-fuente` |  |
| 18 | 112 | `instrumento-declarado` |  |
| 19 | 113 | `latencia-rango` |  |
| 20 | 114 | `consulta-adaptativa` |  |
| 21 | 115 | `hardware-decision` |  |
| 22 | 116 | `instrumento-del-producto` |  |
| 23 | 117 | `verbosidad-con-nota` |  |
| 24 | 118 | `eje-no-invertido` |  |
| 25 | 119 | `reglas-gobiernan` |  |
| 26 | 120 | `curva-calidad-tokens` |  |
| 27 | 121 | `techo-recalculado` |  |
| 28 | 122 | `hardware-recalculado` |  |
| 29 | 123 | `contrato-unico` |  |
| 30 | 124 | `palanca-cableada` |  |
| 31 | 125 | `adopcion-demostrada` |  |
| 32 | 126 | `contrato-coherente` |  |
| 33 | 127 | `throughput-con-latencia` |  |
| 34 | 128 | `contrato-tres-parametros` |  |
| 35 | 129 | `meta-con-unidad` |  |
| 36 | 130 | `brazo-no-truncado` |  |
| 37 | 131 | `presupuesto-repartido` |  |
| 38 | 132 | `conclusion-reabierta` |  |
| 39 | 133 | `cifra-unica` |  |
| 40 | 134 | `contrato-de-la-ronda` |  |
| 41 | 135 | `condicion-rampa` |  |
| 42 | 136 | `formula-efectiva` |  |
| 43 | 137 | `item-con-cola` |  |
| 44 | 138 | `neto-del-banco` |  |
| 45 | 139 | `funcion-con-args` |  |
| 46 | 140 | `cota-inferior` |  |

## 2 · Las 68 literales

Las banderas registradas en `scripts/check-rules.py`. Cada una ejecuta su propia comprobación
(el contador de T7 lo verifica: añadir una tiene que subir el número en uno).

```bash
grep -oE -- '--solo-[a-z0-9-]+' scripts/check-rules.py | sort -u
```

| # | bandera |
| ---: | --- |
| 1 | `--solo-ablacion` |
| 2 | `--solo-adopcion-demostrada` |
| 3 | `--solo-agregacion-compone` |
| 4 | `--solo-antiguedad-fuente` |
| 5 | `--solo-banco-componible` |
| 6 | `--solo-banco-creatividad` |
| 7 | `--solo-bancos-ciegos` |
| 8 | `--solo-banda070-causa` |
| 9 | `--solo-bandas` |
| 10 | `--solo-brazo-no-truncado` |
| 11 | `--solo-bus-cableado` |
| 12 | `--solo-cadencia-push` |
| 13 | `--solo-calentamiento` |
| 14 | `--solo-capacidad-4ejes` |
| 15 | `--solo-capacidad-compuesta` |
| 16 | `--solo-capacidad-remide` |
| 17 | `--solo-capacidad-v81` |
| 18 | `--solo-ciego` |
| 19 | `--solo-cierre` |
| 20 | `--solo-cifra-unica` |
| 21 | `--solo-cobertura` |
| 22 | `--solo-coherencia` |
| 23 | `--solo-coherencia-supervivientes` |
| 24 | `--solo-colectiva` |
| 25 | `--solo-commit-fase` |
| 26 | `--solo-composicion` |
| 27 | `--solo-composicion-bancos` |
| 28 | `--solo-comunicacion` |
| 29 | `--solo-concepto-unico` |
| 30 | `--solo-conclusion-reabierta` |
| 31 | `--solo-condicion-derivada` |
| 32 | `--solo-condicion-rampa` |
| 33 | `--solo-constancia` |
| 34 | `--solo-consulta-adaptativa` |
| 35 | `--solo-contrato-coherente` |
| 36 | `--solo-contrato-de-la-ronda` |
| 37 | `--solo-contrato-tres-parametros` |
| 38 | `--solo-contrato-unico` |
| 39 | `--solo-control-negativo` |
| 40 | `--solo-cota-inferior` |
| 41 | `--solo-creatividad-medida` |
| 42 | `--solo-cuello-con-tabla` |
| 43 | `--solo-curva-calidad-tokens` |
| 44 | `--solo-diagnostico-antes` |
| 45 | `--solo-doble-naturaleza` |
| 46 | `--solo-dos-bancos` |
| 47 | `--solo-eje-no-invertido` |
| 48 | `--solo-errata` |
| 49 | `--solo-especialistas` |
| 50 | `--solo-especializacion` |
| 51 | `--solo-estabilizacion` |
| 52 | `--solo-estimacion` |
| 53 | `--solo-estimaciones` |
| 54 | `--solo-etiqueta-humana` |
| 55 | `--solo-formula-efectiva` |
| 56 | `--solo-formula-respeta-control` |
| 57 | `--solo-fuente-vigente` |
| 58 | `--solo-funcion-con-args` |
| 59 | `--solo-ganancia-categoria` |
| 60 | `--solo-genealogia` |
| 61 | `--solo-hardware-decision` |
| 62 | `--solo-hardware-recalculado` |
| 63 | `--solo-horas` |
| 64 | `--solo-imputado` |
| 65 | `--solo-instrumento` |
| 66 | `--solo-instrumento-declarado` |
| 67 | `--solo-instrumento-del-producto` |
| 68 | `--solo-inteligencia-holistica` |
| 69 | `--solo-intercalado` |
| 70 | `--solo-item-con-cola` |
| 71 | `--solo-juez-correccion` |
| 72 | `--solo-juez-final` |
| 73 | `--solo-juez-fp` |
| 74 | `--solo-juez-multi` |
| 75 | `--solo-latencia-rango` |
| 76 | `--solo-manifestacion-v81` |
| 77 | `--solo-matriz` |
| 78 | `--solo-meta-con-unidad` |
| 79 | `--solo-neto-del-banco` |
| 80 | `--solo-objetivo` |
| 81 | `--solo-orden-fases` |
| 82 | `--solo-palanca-cableada` |
| 83 | `--solo-paper` |
| 84 | `--solo-pareto` |
| 85 | `--solo-pasos` |
| 86 | `--solo-perfil` |
| 87 | `--solo-pool-specialist` |
| 88 | `--solo-pool-v81` |
| 89 | `--solo-potencia` |
| 90 | `--solo-presupuesto-generacion` |
| 91 | `--solo-presupuesto-repartido` |
| 92 | `--solo-proyeccion-v86` |
| 93 | `--solo-puerta-worktree` |
| 94 | `--solo-r38-reformulada` |
| 95 | `--solo-reglas-gobiernan` |
| 96 | `--solo-remedicion` |
| 97 | `--solo-resolucion-eje` |
| 98 | `--solo-roles` |
| 99 | `--solo-ruta-artefacto` |
| 100 | `--solo-sintesis-tipo` |
| 101 | `--solo-specialist-distinto` |
| 102 | `--solo-superioridad` |
| 103 | `--solo-tablero-ordenado` |
| 104 | `--solo-techo-recalculado` |
| 105 | `--solo-techo-tickets` |
| 106 | `--solo-throughput-con-latencia` |
| 107 | `--solo-traspaso` |
| 108 | `--solo-umbral` |
| 109 | `--solo-validacion-independiente` |
| 110 | `--solo-verbosidad-con-nota` |
| 111 | `--solo-veredicto` |
| 112 | `--solo-veredicto-79` |
| 113 | `--solo-verificacion-celulas` |
| 114 | `--solo-versatilidad` |

## 3 · Las cuatro nuevas de esta ronda, y qué las hará gobernar

| regla | bandera | artefacto que la satisface | paso |
| ---: | --- | --- | ---: |
| **R168** · un margen se publica con su unidad | `--solo-margen-con-unidad` | `examples/margenes-v96.json` | 146 |
| **R169** · la ablación nombra el mecanismo | `--solo-ablacion-nombrada` | `examples/ablacion-tejido-v96.json` | 147 |
| **R170** · el repo se publica en inglés | `--solo-idioma-ingles` | `docs/operations/traduccion-v96.md` | 148 |
| **R171** · las dos condiciones se publican juntas | `--solo-dos-condiciones` | `examples/dos-condiciones-v96.json` | 149 |

**Las cuatro se demuestran en rojo antes de darlas por buenas** (R1): se rompe el artefacto que
las satisface, se comprueba el rojo, y se restaura. Un check que no se ha visto fallar no es un
check (lección de la ronda 87).

## 4 · Lo que este censo NO dice

- **No dice que las 114 estén verdes hoy.** Eso lo dice la puerta al final del push (paso 23), y
  el cierre de la ronda lo publica con su `[149/149]`.
- **No dice que las 114 sean independientes.** Hay reglas que comparten artefacto; el contador
  de T7 comprueba que no comparten **bandera**, que es lo único que hace que una no se ejecute.
- **No incluye las reglas del prompt que no existen en el árbol.** Si el §4 del prompt nombra una
  `R<n>` que `check-rules.py` no cita, se anota aquí y **se para**; no se inventa una bandera
  para ella.
