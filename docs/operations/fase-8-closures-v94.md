# Cierre de la fase 8 · ronda 94 · H5

- **Ronda:** 94 · **Fase:** 8 · **Tickets:** T65–T76
- **Presupuesto:** **0 generaciones**. Los volcados y las notas ya estaban; la fase es aritmética y
  lectura de artefactos.
- **Reglas:** R11, R14, R116, R121, R123, R126, R133, R162 · **ADR:**
  [0206](../adr/0206-condicion-con-rampa.md) (nuevo)

## 1 · Qué se cierra

| ticket | estado | artefacto | qué se cierra |
| --- | --- | --- | --- |
| **T65** | cerrado | [rampa-compuestas-v94.json](../../examples/rampa-compuestas-v94.json) | condición **`0,004098 → 0,016393`** con 4 de 4, derivada de la rampa |
| **T66** | cerrado | [0206](../adr/0206-condicion-con-rampa.md) | sustituto nombrado: **`calidad_del_banco`**, margen **1,9672** |
| **T67** | cerrado | [comparador-compuesto-v94.json](../../examples/comparador-compuesto-v94.json) | tercer comparador escrito: **A=8, B=0, C=0** |
| **T68** | cerrado | [comparador-semantico-v94.json](../../examples/comparador-semantico-v94.json) | instrumento válido: **1 de 61**, no 7 |
| **T69** | cerrado | [0206](../adr/0206-condicion-con-rampa.md) | **los tres discrepan**: ADR de qué mide el ítem |
| **T70** | cerrado | `scripts/check-rules.py` | **R162** con su paso de puerta y los **cuatro números** a 141 |
| **T71** | cerrado | `scripts/check-rules.py` | R162 **en rojo** con `0,53`: verde → rojo → verde |
| **T72** | cerrado | [resolucion-ejes-v94.json](../../examples/resolucion-ejes-v94.json) | tabla de resolución **ejecutada**, no copiada |
| **T73** | cerrado | [resolucion-ejes-v94.json](../../examples/resolucion-ejes-v94.json) | 140 tareas: **no se paga**, con su precio (140 generaciones) |
| **T74** | cerrado | [resolucion-ejes-v94.md](resolucion-ejes-v94.md) | los cuatro ejes con nivel, resolución y paso en puntos |
| **T75** | cerrado | [palancas-v94.json](../../examples/palancas-v94.json) | 4 palancas medidas, **0 cableadas**, con sus tres piezas |
| **T76** | cerrado | [real-progress.md](real-progress.md) | **H5 cerrada** con su tabla |

## 2 · H5, cerrada con sus tres cifras

| qué | antes | ahora | cifra |
| --- | --- | --- | --- |
| **la condición** | `0,029 → 0,53` (del margen) | **`0,004098 → 0,016393`** (de la rampa) | techo **0,0656 puntos** |
| **el ítem** | `tareas_compuestas_resueltas` | **`calidad_del_banco`** | margen **1,9672** puntos |
| **el comparador** | léxico (`acierta()`, 7 de 61) | **semántico** (1 de 61) | sobrevalorado **7×** |

**Los tres, con cifra, y los tres en contra del ítem.** H5 no se cierra porque el ítem se haya
arreglado: se cierra porque **se ha medido qué era**, y lo que era no servía.

## 3 · El defecto de fondo: el tejido parafrasea y el comparador compara letras

En `X-002` la respuesta compuesta es:

> «En Rust, se declara una constante con la palabra clave `const` antes de la definición del valor.
> Por ejemplo: `const MY_CONSTANT: i32 = 42;`. Júpiter es el planeta más grande del sistema solar.»

**Resuelve la tarea** y los tres comparadores léxicos la suspenden:

| comparador | qué mide | X-002 |
| --- | --- | :---: |
| `A_publicado` | la última cifra coincide | no |
| `B_contencion` | la referencia entera aparece literal | no |
| `C_compuesto` | todas las piezas literales + final correcto | no |

**25 de 61** tareas del volcado de la ronda 89 y **29 de 61** del de la 93 **no tienen ni una sola
pieza literal**. No es rigor: es que se compara texto contra texto, y **un tejido compone
reescribiendo**.

**El instrumento que sí puede ya estaba pagado**: la nota semántica del banco, medida con
`EmbeddingJudge · sentence-transformers/all-MiniLM-L6-v2`. Con ella, `resuelta` exige tres cosas —
nota ≥ 0,70, **ganar a la mejor célula sola** (R116) y que ninguna célula sola resuelva la tarea.

## 4 · La rampa con el instrumento válido (T65)

$$\text{valor} = \text{base} \times \frac{\text{confirman}}{4}, \qquad \text{peso } 0{,}04$$

| `k` | factor | valor | aporta (puntos) |
| ---: | ---: | ---: | ---: |
| 1 (hoy) | 0,25 | **0,004098** | **0,0164** |
| 2 | 0,50 | 0,008197 | 0,0328 |
| 3 | 0,75 | 0,012295 | 0,0492 |
| **4** | 1,00 | **0,016393** | **0,0656** |

**El techo absoluto son 0,0656 puntos**, y R38 pide **+2,00**. El ítem **no puede pagar un minor ni
siendo perfecto**, y eso es lo que R162 obliga a escribir en la condición.

## 5 · R162, y por qué sabe fallar (T70 y T71)

**R162 · La condición de un ítem se escribe con la rampa medida, no con el margen.**

La comprobación lee `rampa-compuestas-v94.json` y exige que la `a` publicada **sea** el valor de la
fila de 4 de 4, que la `de` sea el valor de hoy y que el techo en puntos esté escrito. Tres cosas, y
las tres son la misma: **una condición sin rampa es una intención**.

**Y se demuestra en rojo**, que es lo único que convierte un control en un control:

| paso | condición en el artefacto | `rc` |
| --- | --- | ---: |
| 1 | `0,016393` (derivada) | **0** |
| 2 | **`0,53`** (el margen que pedía el minor) | **1** |
| 3 | `0,016393` (restaurada) | **0** |

**Sin el paso 2, R162 sería un control que existe y no gobierna** — el defecto que la ronda 87
encontró tres veces en una semana.

## 6 · La resolución de los ejes (T72, T73 y T74)

| eje | nivel | ¿medible? | resolución | paso mínimo |
| --- | ---: | :---: | --- | ---: |
| capacidad | **0,3750** | **no** (`p = 0,7266`) | **1 de 8** | **0,3750** pts |
| cobertura | 0,4410 | **no** (retirada, R121) | — | **0,0000** |
| coherencia | — | **no** (retirada, R121) | — | **0,0000** |
| versatilidad | **0,0000** | sí | **1 de 5** | **0,4000** |
| | | | **Σ** | **0,7750** |

**Σ = 0,7750 < 2,00 = R38.** Un paso mínimo en cada eje **no paga un minor**, y dos tampoco (1,55):
hacen falta **más de cinco pasos** o **un ítem que no sea un eje**.

**La tabla de resolución está ejecutada, no copiada.** El prompt traía «6 de 8, 10 de 14, 20 de 28»
y, ejecutados, solo el tercero da `p < 0,05` (0,2891 / 0,1796 / **0,0357**): los mínimos de verdad
son **8, 12 y 20**.

**Y hubo un error propio, que se corrige aquí:** la primera versión sumaba solo la cola inferior de la
binomial y daba `p = 1,0` para 6 de 8 — un acierto claro salía «no significativo». Es el defecto de
la tabla tecleada a mano del prompt 89 **en dirección contraria**, y lo cazó publicar el número
absurdo al lado de los otros.

## 7 · ¿El eje sobre 140 tareas? (T73)

| opción | resolución | precio | ¿se paga? |
| --- | --- | ---: | :---: |
| hoy (un banco ciego, 8 tareas) | 1 de 8 | **0** | — |
| los dos bancos ciegos (140) | 1 de 140 | **140 generaciones** | **no** |

**No se paga, y con una razón que no es «no hay tiempo»:** el presupuesto de la ronda (**438**) está
gastado en las fases 4 y 7, y **140 generaciones para un solo eje son una ronda entera** (R124,
R157). Hacerlo a medias daría `p` entre 0,05 y 0,30: una cifra que **parece** medida y no lo está.
Va como `propuesta_con_ADR` con su comando literal.

## 8 · La cifra

| paso | capacidad | Δ | causa |
| --- | ---: | ---: | --- |
| apertura de la ronda | 69,07 | — | cifra publicada en la ronda 93 |
| fase 3 | 68,9982 | −0,0718 | la función de throughput mira sus argumentos |
| fase 5 | 68,6148 | −0,3834 | el contrato se lee de la ronda vigente |
| **fase 8** | **68,5200** | **−0,0948** | el ítem tenía 7× más base de la que tiene |
| fases 6 y 7 | 68,5200 | 0,0000 | midieron y no cobraron |
| **publicado** | **68,52** | **−0,55** | **0,00 de mejora, 0,55 de instrumento** |

**Las tres bajadas son instrumentos, no sistema.** Una ronda que arregla tres instrumentos y publica
una subida no ha arreglado nada: ha cambiado la regla de medida a su favor (R11, R14).

## 9 · La puerta

| cifra | valor |
| --- | ---: |
| pasos | **141** |
| `STEP_TOTAL` | **141** |
| reglas en verde | **112** (70 + 42) |
| con `SKIP_RUST=1` | **136** |
| con `SKIP_PYTHON=1` | **134** |
| con las dos | **129** |

## 10 · El comando

```bash
.venv/Scripts/python.exe scripts/comparador-compuesto-v94.py
.venv/Scripts/python.exe scripts/comparador-semantico-v94.py
.venv/Scripts/python.exe scripts/rampa-compuestas-v94.py
.venv/Scripts/python.exe scripts/resolucion-ejes-v94.py
python scripts/check-rules.py --solo-condicion-rampa
python scripts/check-fase.py 8
```
