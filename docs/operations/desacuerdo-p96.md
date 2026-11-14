# Desacuerdo entre el prompt 96 y el árbol

> Protocolo del prompt 96, encabezado: *«No asumas nada de lo que sigue. Cada cifra lleva su fuente
> y su comando de comprobación. Si una cifra de este prompt no cuadra con el árbol, **gana el
> árbol**: se para y se documenta el desacuerdo en `docs/operations/desacuerdo-p96.md` antes de
> tocar una sola línea.»*
>
> **Este documento se escribe antes de tocar una sola línea de código.** Fecha: **2026-11-14**.
> Base: `v4.3.13` (`d954cff`), `HEAD == origin/main`, árbol limpio (0 ficheros), capacidad
> **69,27**.
>
> **Idioma:** en español, como `desacuerdo-p95.md` y el resto de artefactos de ronda. La regla
> **R170** que esta ronda introduce (§4 del prompt) exige inglés para lo nuevo, y su propio
> apartado 4 exige que **la traducción y la actualización del check que rompe vayan en el mismo
> commit**. `check-rules.py` busca literales en español (`medido`, `veredicto`, `recomendacion`)
> en los documentos de ronda, así que escribir este diagnóstico en inglés **antes** de traducir los
> checks sería exactamente lo que R170 prohíbe. Este documento pertenece al estado previo a la
> traducción y lo declara.

## 0 · Resumen

**Siete desacuerdos: tres aritméticos, dos de recuento y dos de comando inexistente.** Los tres
hechos del §0 del prompt **se confirman los tres**, con su comando (§2). La conclusión de la ronda
no cambia —el tejido empata, el software disponible no llega a 1,65 y el hardware sí—, pero **la
aritmética del eje sí**, y por eso se publica antes de medir nada.

| # | qué | el prompt dice | el árbol dice | clase |
| ---: | --- | --- | --- | --- |
| **D1** | los puntos que da el eje al ganar | **+0,30 a +2,57** (§2.2) · **+0,93** a 60/140 y **+1,65** a 83/140 (§5.2) · **+2,57** y **+3,00** (§0.2) | **+1,64** en el umbral de significancia (17 de 22) y **+3,00** con las 22 | **aritmético** |
| **D2** | Σ pasos mínimos, sus sumandos | `0,3750 + 0 + 0 + 0,4000 = 0,6727` | `0,27273 + 0 + 0 + 0,4000 = 0,67273` | **aritmético** |
| **D3** | `calidad_del_banco`, estado | **0,5605** con margen **1,9672** | estado **0,5082** con margen **1,9672** | **aritmético** |
| **D4** | tickets y fases | **88 tickets · 10 fases** | **86 tickets · 9 fases** (T1–T86, fases 0–8) | recuento |
| **D5** | el generador del libro de obra | `estado-ronda.py --iniciar 96 --fases 10 --tickets 88` | el script es **de solo lectura**: cero apariciones de `--iniciar`, `--fases` y `--tickets` | comando |
| **D6** | reglas vigentes | **166** (y «170» en el título del §4) | **114 comprobaciones** (46 vía `regla_con_hueco`) · **121** identificadores `R<n>` | recuento |
| **D7** | el índice de la última fase | `check-fase.py 10` | hay **9 fases**: 0–8 | comando |

## 1 · D1 · Los puntos del eje, con la fórmula ejecutada

**El defecto.** El prompt da **cuatro cifras distintas** para la misma palanca y **ninguna** sale
de ejecutar la fórmula del artefacto:

| dónde | qué dice |
| --- | --- |
| §0.2 | `gana 60/140 → 0,929 → +2,57` y `gana 83/140 → 1,000 → +3,00` |
| §2.2 (traza) | margen **3,0000**, puntos esperados **+0,30 a +2,57** |
| §5.1 (cuello) | **+0,30 a +2,57** |
| §5.2 | `Δ = (g/140 − 0,5000) × 0,06 × 100` → `g=11 → 0,00` · `g=40 → +0,30` · `g=60 → +0,93` · `g=83 → +1,65` |

**La fórmula del §5.2, ejecutada, no da lo que el prompt dice.** `(11/140 − 0,5) × 6 = −2,53`, no
`0,00`. El propio caso base de la tabla se falsa a sí mismo.

**Por qué:** el eje **no compara 140 tareas contra 140**. Compara **22 discordantes** —las tareas
donde el tejido y el router dan respuestas distintas—, y hoy gana **11 y 11**. El `estado` es
`solo_tejido / (solo_tejido + solo_router)`, y el artefacto lo declara así:

```text
examples/eje-capacidad-v95.json
  n = 140 · discordantes = 22 · solo_tejido = 11 · solo_router = 11 · estado = 0.5 · p = 1.0
scripts/resolucion-ejes-v95.py:77
  paso_por_discordante = round(1 / ancho["discordantes"], 6)   -> 1/22 = 0,045455
```

**La tabla correcta, ejecutada** (`estado = k/22`, peso 0,06):

| k de 22 | estado | Δ puntos | `p` (dos colas) |
| ---: | ---: | ---: | ---: |
| **11 (hoy)** | 0,5000 | **0,00** | 1,0000 |
| 15 | 0,6818 | +1,0909 | 0,1338 |
| **17 (umbral p<0,05)** | 0,7727 | **+1,6364** | **0,0169** |
| 20 | 0,9091 | +2,4545 | 0,0004 |
| **22 (todas)** | 1,0000 | **+3,0000** | 0,0000 |

**Y el «83 de 140» no es alcanzable en este eje.** Es el umbral binomial para `n = 140`, que es el
tamaño del banco, **no** el de los pares que el eje compara. Para `n = 22`, el umbral es **17 de
22** (`p = 0,0169`). Las dos cifras son correctas **cada una en su `n`**, y el prompt las mezcla:

| n | hacen falta | `p` | fuente |
| ---: | ---: | ---: | --- |
| 8 | 8 | 0,007812 | ronda 88 (banco estrecho) |
| **22 (el eje de hoy)** | **17** | **0,016901** | `ejes[0].resolucion` y `1/22` |
| 61 | 39 | 0,039617 | banco compuesto |
| **140 (el banco entero)** | **83** | **0,034236** | §3.4 del prompt; **no es el `n` del eje** |

**Consecuencia, y va a favor de la ronda, no en contra.** Con **17 de 22** el eje paga
**+1,6364**, a **0,0136** de los 1,65 que faltan; con la firma humana (`+0,2858`) cruza con
**0,27** de holgura. El escenario «medio» del §2.4 del prompt (`gana 40/140 → 69,86`) queda
**69,27 + 1,64 = 70,91**, a **0,01** del objetivo, y **cruza** si además llega la firma. **No se
promete nada:** se publica la tabla y el escenario se reescribe con ella.

**Qué se hace:** la traza (§2.2) y el cuello (§5.1) se publican con **+1,64 a +3,00**, el
`techo_puntos` del eje es **3,0000** y su `resolucion` es **17 de 22**. La fórmula del §5.2 **no se
usa**; en su lugar va `estado = k/22`. Se demuestra en la rampa de T9 y en el ADR 0217.

## 2 · D2 · Σ pasos mínimos: la suma es correcta y los sumandos no

**El prompt (§3.4):** `0,3750 + 0 + 0 + 0,4000 = 0,6727`.

**El árbol (`examples/resolucion-ejes-v95.json` → `pasos_minimos`):**

```text
capacidad      peso 0.06  resolucion 0.045455  paso_en_el_estado 0.045455  paso_en_puntos 0.27273
cobertura      peso 0.04  retirado True      paso_en_puntos 0.0
coherencia     peso 0.03  retirado True      paso_en_puntos 0.0
versatilidad   peso 0.02  resolucion 0.2     paso_en_el_estado 0.2      paso_en_puntos 0.4
suma = 0.67273
```

**La suma publicada (0,6727) es correcta; sus tres primeros sumandos no.** `0,3750` es el paso de
la **ronda 88** (`1/8 × 0,06 × 100 = 0,75`… en realidad el `0,3750` del banco de 8), no el de hoy.
Y el prompt mezcla **estado** (0,3750) con **puntos** (0,4000 de versatilidad): los dos primeros
sumandos están en unidades distintas del tercero. La suma correcta en puntos es
`0,27273 + 0 + 0 + 0,4000 = 0,67273`.

**Es el defecto de R168 en el propio prompt que lo enuncia:** un margen sin unidad, y una suma que
no la reproducen sus sumandos.

**Qué se hace:** `resolucion-ejes-v96.md` publica los cuatro pasos **en puntos** y los cuatro **en
estado**, en dos columnas separadas. La cifra 0,6727 se mantiene, con sus sumandos correctos.

## 3 · D3 · `calidad_del_banco`: el estado publicado no es el que la fórmula lee

**El prompt (§3.3):** `calidad_del_banco | 0,04 | 0,5605 | 1,9672`.

**El árbol (`compute-capacity.py --json`):**

```text
clave calidad_del_banco  peso 0.04  estado 0.5082  margen 1.9672  aporta 0.020328
fuente: examples/calidad-banco-v94-analisis.json -> 140 tareas ... contrato v94
```

**El margen `1,9672` pertenece a `0,5082`** — `(1 − 0,5082) × 0,04 × 100 = 1,9672` —, así que la
fila del prompt mezcla **la nota medida en la ronda 95** (`0,5605`, que vive en
`calidad-banco-v95-analisis.json` y **la fórmula no lee**, porque `RONDA_ACTUAL` sigue en 94) con
**el margen de lo que la fórmula sí lee**. Con la nota nueva el margen sería
`(1 − 0,5605) × 0,04 × 100 = **1,758**`.

**Es la misma clase que D1 y que H1: dos fuentes en la misma fila sin decir cuál manda.**

**Qué se hace:** la tabla de ítems de la ronda publica **estado leído** y **estado medido** en
columnas separadas, y el margen se calcula del **leído** hasta que la fase 3 re-mida y cablee. La
cifra que se cita para «lo que puede pagar hoy» es **1,9672**.

## 4 · D4 · 88 tickets y 10 fases declarados; 86 y 9 escritos

**El prompt declara** `tickets_declarados: 88` (R132), «10 fases», y el reparto
`8 + 8 + 12 + 12 + 10 + 10 + 8 + 8 + 6 + 6 = 88`.

**Las fases escritas en §7 son nueve, y sus rangos suman 86:**

| fase | rango | tickets |
| ---: | --- | ---: |
| 0 | T1–T8 | 8 |
| 1 | T9–T16 | 8 |
| 2 | T17–T28 | 12 |
| 3 | T29–T40 | 12 |
| 4 | T41–T52 | 12 |
| 5 | T53–T62 | 10 |
| 6 | T63–T70 | 8 |
| 7 | T71–T78 | 8 |
| 8 | T79–T86 | 8 |
| **total** | **T1–T86** | **86** |

El reparto declarado tiene **diez** sumandos y el escrito **nueve**; los dos que no coinciden son
`12` (la fase 4 real) frente a `10`, y `8` (la fase 8 real) frente a `6`. El timeline del §10
tiene el mismo desfase: nueve filas que suman 86 y un total que dice 88. Y §8 titula «el bloque de
cierre (**T86**)», que es coherente con 86, no con 88.

**Qué se hace:** **gana el árbol y gana el texto escrito**, que coinciden entre sí: **86 tickets,
9 fases**. `tickets_declarados` en el libro de obra se escribe **86**, y R132 se cumple porque el
techo (90) se declara antes. El reparto se publica como el de la tabla de arriba, con su suma
comprobada. Un `tickets_declarados` que no cuadra con la lista es el defecto nº5 de la casa.

## 5 · D5 · `estado-ronda.py --iniciar` no existe (tercera ronda)

**El prompt (§6 paso 1, §7 T3, §12):** `estado-ronda.py --iniciar 96 --fases 10 --tickets 88` y
`estado-ronda.py --hecho <Tn>`.

**El árbol:**

```bash
grep -c -- "--iniciar" scripts/estado-ronda.py   -> 0
grep -c -- "--hecho"   scripts/estado-ronda.py   -> 0
grep -c -- "--fases"   scripts/estado-ronda.py   -> 0
grep -c -- "--tickets" scripts/estado-ronda.py   -> 0
grep -c "add_argument"  scripts/estado-ronda.py   -> 0
```

El script **solo imprime el estado**; no acepta ningún flag de escritura. La ronda 94 lo documentó
en su libro, la 95 tuvo que escribir `scripts/inicia-ledger-v95.py` para poder empezar, y la 96 lo
vuelve a encontrar. Es el defecto de §7.8 de la memoria de la casa: **una instrucción que existe y
no se ejecuta**, esta vez en el prompt en lugar de en la fórmula.

**Qué se hace:** se **reutiliza** el generador de la ronda anterior, sin escribir otro:
`scripts/inicia-ledger-v96.py` deriva de `inicia-ledger-v95.py` con la ronda, las fases y los
tickets como argumentos, y **se declara en el ledger** para que la 97 lo reutilice. Un script
nuevo por ronda con el mismo cuerpo es deuda disfrazada de herramienta.

## 6 · D6 · 166 reglas declaradas; 114 comprobaciones ejecutadas

**El prompt:** «las **166** vigentes» (§4, encabezado y §0.3) y «**170** reglas» (título de §4,
que son las 166 más las cuatro nuevas).

**El árbol**, con el contador de la ronda anterior:

```text
$ .venv/Scripts/python.exe scripts/cuenta-reglas.py
banderas --solo-* en el registro : 114
comprobaciones que ejecutan      : 114
regla_con_hueco en verify.sh     : 46
sin colisiones: cada bandera ejecuta su propia comprobacion
```

**114 comprobaciones, no 166.** Y **120** identificadores `R<n>` distintos citados en
`check-rules.py` (la numeración va de R0 a **R167** con huecos: no existen R13, R16–R20, R22–R24,
R29–R35, R37–R40, R43, R45, R51–R54, R77–R81…). El «166» no sale de ninguna consulta al árbol.

**Y `grep -oE -- '--solo-[a-z0-9-]+'` da 116, no 114:** dos cadenas aparecen en la **prosa** del
fichero y no son claves del diccionario `solos`. Contarlas sería el defecto de la ronda 95 con otro
nombre —una mención no es un control—, así que el censo se lee por **AST**, no por `grep`.

**Qué se hace:** `reglas-p96.md` se enumera contra el **árbol**: **114 comprobaciones**, con su
bandera y su paso. El recuento de la ronda **sube a 118** (114 + R168, R169, R170, R171) y el paso
de la puerta a **149** (145 + 4). El título de §4 del prompt se corrige a **118 reglas**, que es
166/170 mal contadas por dos vías distintas.

## 7 · D7 · `check-fase.py 10`

**El prompt (T76):** `check-fase.py 10`.

**El árbol:** hay **9 fases** (0–8) y `check-fase.py` recibe el índice de la fase. El último ticket
(T86) vive en la **fase 8**.

**Qué se hace:** `check-fase.py 8`. Si se numeran las fases de 1 a 9 en lugar de 0 a 8, el script
se niega, y ese rechazo es correcto.

## 8 · Lo que sí cuadra (los tres hechos, con su comando)

Los tres hechos del §0 del prompt **se confirman, con la salida del comando delante**.

### H1 · el margen del ítem del minor está en estado, no en puntos

```bash
$ grep -n "margen" docs/operations/traspaso-p95.md | head -3
  | 1 | **La rampa de `tareas_compuestas_resueltas`** | ... | margen **3,9836**, no bloqueada por R10 |

$ grep -n "0,0656\|margen de puntos" docs/adr/0206-condicion-con-rampa.md
  72:  | **4** | 1,00 | **0,016393** | **0,0656** |
  78:  **Y el techo absoluto del ítem son 0,0656 puntos**, aunque el tejido resolviera las 61 tareas...
  125: | margen **+3,89** | el margen de **estado** es 3,99, pero el de **puntos** es **0,0656** |

$ .venv/Scripts/python.exe -c "print(round((0.016393-0.004098)*0.04*100, 5))"
  0.04918
```

**Confirmado.** El traspaso publica 3,9836; el ADR 0206 §6 ya tenía la errata escrita; el margen de
puntos es **0,04918**.

### H2 · el tejido empata con el router

```bash
$ .venv/Scripts/python.exe -c "import json;d=json.load(open('examples/eje-capacidad-v95.json'));print(d['n'],d['solo_tejido'],d['solo_router'],d['estado'],d['p'],d['medible'])"
  140 11 11 0.5 1.0 False
```

**Confirmado.** 140 tareas, **11 contra 11**, `estado 0,5000`, `p = 1,0000`, `medible: false`. El
reparto más compatible con el azar que existe.

### H3 · el software no llega a los 1,65 y el hardware sí

```bash
$ .venv/Scripts/python.exe -c "import json;d=json.load(open('examples/hardware-decision-v95.json'));print(d['capacidad_con_el_hardware_comprado'], d['alcanza_el_objetivo_del_minor']['alcanza'], d['condicion_a_del_adr_0061']['cumple_con_hardware'])"
  72.6033 True False
```

**Confirmado, y con más detalle del que el prompt usa:** `69,27 + 3,3333 = 72,6033` cruza R38 con
**1,6833** de holgura y **no** cruza la condición A (`72,6033 < 80,00`, faltan **7,3967**). La
condición A está en **3 de 4** (`cuantas_cumplen: 3 de 4`): solo falla la capacidad.

### Lo demás que cuadra, con su cifra

| qué | prompt | árbol | ✔ |
| --- | ---: | ---: | :---: |
| capacidad | 69,27 | **69,27** | ✔ |
| versión | 4.3.13 | **4.3.13** | ✔ |
| tests Rust | 1420 | **1420** | ✔ |
| tests Python | 949 | **949** | ✔ |
| pasos de la puerta | 145 | **145** | ✔ |
| documentos | 896 | **896** | ✔ |
| ADR | 206 | **206** | ✔ |
| último ADR | 0216 | **0216** (0217 libre) | ✔ |
| última regla | R167 | **R167** | ✔ |
| `tareas_compuestas_resueltas` | 0,004098 · 3,9836 | **0,0041 · 3,9836** | ✔ |
| `capacidad_solo_tejido` | 0,5000 · 3,0000 | **0,5000 · 3,0000** | ✔ |
| `nodos_fisicos` | 0,3333 · 3,3333 | **0,3333 · 3,3333** | ✔ |
| `cobertura_de_categorias` | 0,8571 · 0,2858 | **0,8571 · 0,2858** | ✔ |
| `tokens_por_tarea` | 0,3803 · 1,8590 | **0,3803 · 1,8590** | ✔ |
| `versatilidad` | 0,0000 · 2,0000 | **0,0000 · 2,0000** | ✔ |
| techo · alcanzable | 30,73 · 20,4002 | **30,73 · 20,4002** | ✔ |
| margen bruto (25 ítems) | 30,73 | **30,7335** | ✔ |
| no cobrable | 10,3333 | **10,3333** | ✔ |
| `69,27 + 3,3333` | 72,6033 | **72,6033** | ✔ |
| condición A | 3 de 4 | **3 de 4** | ✔ |
| R41 «hoy 3 de 4» | 3 de 4 | **3 de 4** | ✔ |

## 9 · Las cifras del prompt que se sustituyen

| concepto | el prompt | **la cifra que se usa** | de dónde sale |
| --- | ---: | ---: | --- |
| puntos del eje al ganar | +0,30 a +2,57 | **+1,64 (17/22) a +3,00 (22/22)** | `estado = k/22` sobre `eje-capacidad-v95.json` |
| resolución del eje | 83 de 140 | **17 de 22** (`p = 0,0169`) | binomial exacta, `n = 22` |
| paso del eje en puntos | 0,3750 | **0,27273** | `resolucion-ejes-v95.json` → `paso_en_puntos` |
| Σ pasos mínimos | `0,3750+0+0+0,4000` | **`0,27273+0+0+0,4000 = 0,67273`** | idem, `suma` |
| `calidad_del_banco` (estado) | 0,5605 | **0,5082 leído · 0,5605 medido** | `compute-capacity.py --json` |
| su margen | 1,9672 | **1,9672 (del leído) · 1,758 (del medido)** | aritmética |
| tickets | 88 | **86** | §7 del prompt, T1–T86 |
| fases | 10 | **9** (0–8) | §7 del prompt |
| reglas vigentes | 166 / 170 | **114 comprobaciones** → **118** con las nuevas | `cuenta-reglas.py` |
| el libro de obra | `estado-ronda.py --iniciar` | **`inicia-ledger-v96.py`** | `estado-ronda.py` es de solo lectura |
| la última fase | `check-fase.py 10` | **`check-fase.py 8`** | 9 fases, 0–8 |

## 10 · Qué NO cambia

- **La conclusión de la ronda no se mueve.** El tejido **empata** (11-11, `p = 1,0`); el software
  disponible con instrumento válido no llega a 1,65; el hardware **cruza R38 (72,60) y no la
  condición A (80 %)**. D1 mueve **cuánto pagaría** el eje, no si hoy lo paga.
- **Los tres hitos no se tocan**: R38 = 70,92 · condición A = 80 % · base 68,92.
- **Ninguna cifra de H1, H2 ni H3 se corrige:** los tres se confirman tal como el prompt los
  escribe.
- **D1 no se usa para prometer un minor.** Publica un techo (**+3,00**) y un umbral de
  significancia (**17 de 22**) más favorables que los del prompt; el escenario realista se
  reescribe con ellos y **sigue sin prometer** (`70,91` sin la firma humana, `70,91 + 0,2858 =
  71,20` con ella).
