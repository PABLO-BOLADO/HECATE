# Fase 0 · la base, la puerta y el contador (T1–T8)

> Ronda 96. Ocho tickets, **0 generaciones**. Cierra con la puerta en verde sobre el commit y el
> `sha` en el libro de obra.

## 1 · Lo que esta fase hace

Pone la base de la ronda **antes de medir nada**: las trece cifras con su fuente, los tres hechos
del prompt con su comando, el libro de obra, el censo de reglas, las siete predicciones selladas, la
puerta cronometrada y sabiendo fallar, el contador de reglas probado, y el ADR de la errata.

**Y para en cuanto el prompt y el árbol discrepan.** Pasó: **siete desacuerdos**, tres de ellos
aritméticos, en [`desacuerdo-p96.md`](desacuerdo-p96.md). Los tres hechos, en cambio, se
confirmaron los tres.

## 2 · T1 · El baseline con las trece cifras

**`docs/operations/prompt96-baseline.md`** §1. Trece cifras, cada una con su comando.

```bash
git describe --tags                                  # v4.3.13
git rev-parse --short HEAD                           # d954cff
git status --porcelain                                # 0 líneas
.venv/Scripts/python.exe scripts/compute-capacity.py --json
.venv/Scripts/python.exe scripts/check-capacity-delta.py --json
```

| cifra | valor |
| --- | ---: |
| capacidad | **69,27** |
| delta de **sistema** (el que cuenta) | **−2,38** |
| delta de definición | **+6,91** |
| tests Rust · Python | **1420 · 949** |
| pasos · documentos · ADR | **145 · 896 · 206** |
| comprobaciones de regla | **114** |

**`check-capacity-delta.py --json` → `{"delta_sistema": -2.38, "delta_definicion": 6.91, "cumple":
false}`.** R38 exige **+2,00 de sistema**: no hay lectura que lo cumpla hoy.

## 3 · T2 · Los tres hechos, con su comando

**Los tres se confirman.** La tabla y las salidas están en
[`desacuerdo-p96.md`](desacuerdo-p96.md) §8.

| hecho | qué dice | salida |
| --- | --- | --- |
| **H1** | el margen del ítem está en estado, no en puntos | `3,9836` publicado · **0,0492** real · techo **0,0656** |
| **H2** | el tejido empata con el router | `140 22 11 11 0.5 1.0 False` |
| **H3** | el software no llega y el hardware sí | `72.6033 True False` |

**H2 es el resultado científico de la ronda 95 y su cierre no lo nombró:** la cifra subió **+0,75**
porque se cobró la cobertura entera (R167, correcto), y **lo que se cobró fue un empate**.

## 4 · T3 · El libro de obra

**`rounds/v96/ledger.json`**, generado por **`scripts/inicia-ledger.py`**.

**El comando del prompt no existe** (D5 del desacuerdo): `estado-ronda.py` es de solo lectura y no
acepta `--iniciar`, `--fases` ni `--tickets`. Es la **tercera** ronda con el mismo comando
inexistente, así que esta vez el generador es **genérico**: el plan de cada ronda es un **dato**
(`PLANES`), y para la 97 basta añadir una entrada. **No se escribió otro script por ronda.**

```bash
.venv/Scripts/python.exe scripts/inicia-ledger.py --ronda 96
#   escrito rounds/v96/ledger.json
#   fases 9 · tickets 86 · generaciones 420 + 40
```

| qué | valor |
| --- | ---: |
| tickets | **86** (no 88 — D4) |
| fases | **9** (0–8, no 10) |
| reparto | `8+8+12+12+12+10+8+8+8 = 86` |
| presupuesto | **460** = 420 de fases + 40 de margen |

**El generador se niega a escribir si los tres enteros no cuadran**, y se probó: la primera corrida
salió con código 1 (`las generaciones suman 420 != 460`) porque el margen no era un dato. **Se
arregló el dato, no el guardián.**

## 5 · T4 · El censo de reglas

**`docs/operations/reglas-p96.md`**, generado leyendo el árbol.

| qué | el prompt | **el árbol** |
| --- | ---: | ---: |
| comprobaciones de regla | **166** | **114** |
| con las cuatro nuevas | **170** | **118** |
| despachadas por `regla_con_hueco` | — | **46** |
| literales (bandera propia) | — | **68** |
| identificadores `R<n>` | — | **120** |

**`grep` da 116 banderas y el registro tiene 114:** dos cadenas aparecen en la **prosa** del fichero
y no son claves del diccionario `solos`. Contarlas sería el defecto de la ronda 95 con otro nombre
—una mención no es un control—, así que el censo se lee por **AST**.

## 6 · T5 · Las siete predicciones, selladas

**`prompt96-baseline.md` §7**, con su criterio de falsación y **su `p` de potencia declarada
antes** (R73).

- `sha256` del baseline sin la sección del sello: **`2ffbd4a4b733a354809fe3ded625d23801bb62377647a1e21e81e9356a049384`**
- Se calcula **sobre el fichero normalizado a LF**, porque el fin de línea no es contenido.

**P2 se corrigió contra el prompt:** pedía «≥ 40 de 140», que **no es alcanzable en un eje de 22
discordantes**. Se escribe en el `n` del eje: **17 de 22**, el umbral de significancia
(`p = 0,0169`). Es **más exigente en proporción** (77 % frente a 29 %) y **más barato en puntos**
(+1,64 frente a un techo de +3,00).

## 7 · T6 · La puerta, cronometrada y sabiendo fallar

```bash
bash scripts/preflight.sh
```

```text
  ✔ ruff check                    149 ms
  ✔ ruff format --check           145 ms
  ✔ cargo fmt --check             757 ms
  ✔ check-rules.py                403 ms
  ✔ check_metrics.py              278 ms
  ✔ audit-tickets.py             1363 ms

preflight en verde en 3444 ms (< 90 s es el criterio de P1)
```

**Y sabe fallar:** la primera pasada salió **en rojo** con `PLR0911` en `inicia-ledger.py`
(siete `return` en `main`). Se arregló sacando la validación a `_validar(plan) -> list[str]`, que es
la salida limpia para todo check que itera sobre filas — la misma lección de la ronda 95 con
`_problemas_de_palanca`.

## 8 · T7 · El contador de reglas

**El contador tiene que subir en uno, y una bandera duplicada tiene que ponerlo rojo.** Las dos
cosas, en la misma prueba sobre `scripts/check-rules.py` (restaurado desde git al terminar):

```text
1. de partida                       : 114
2. con una bandera nueva            : 115  (esperado 115)
3. con una bandera duplicada        : 115  · rojo: True
     banderas --solo-* en el registro : 115
     comprobaciones que ejecutan      : 114
     aviso: 1 bandera(s) sin constante legible: []
4. restaurado                       : 114

T7 EN VERDE
```

**Es el defecto que la ronda 94 pagó** (R159 nació con la bandera de R136, el paso subió y el número
de reglas no). Aquí se demuestra **antes** de añadir las cuatro nuevas, no después.

## 9 · T8 · ADR 0217 · la errata del margen y la causa del bucle

**`docs/adr/0217-el-margen-en-estado.md`**, con sus cinco secciones y su fila en `docs/adr/README.md`.

**Las tres cifras del ADR:**

| qué | cifra |
| --- | ---: |
| margen publicado para el ítem del minor | **3,9836** (estado) |
| margen real | **0,0492** (puntos) |
| sobrevaloración | **81,0×** |
| techo del ítem aunque fuera perfecto | **0,0656** puntos |

**Y el segundo error de unidad, en el eje:** el prompt da cuatro cifras para la misma palanca y
ninguna sale de ejecutar la fórmula; el eje compara **22 discordantes**, no 140; su umbral son **17
de 22** (`p = 0,0169`), y el margen en puntos es **+1,64 (17/22) a +3,00 (22/22)**.

**La causa del bucle, con nombre:** el release pide **70,92** (R38) y la compra **80 %** (ADR 0061
A). Con hardware la capacidad es **72,6033**: **cruza el release con 1,6833 de holgura y no la
compra** (−7,3967). Cinco rondas esperando al 80 % para algo que bastaba con 72,60.

## 10 · El resumen de los ocho tickets

| # | estado | artefacto | qué se hizo | cifra |
| --- | --- | --- | --- | --- |
| **T1** | cerrado | `docs/operations/prompt96-baseline.md` | el baseline con trece cifras | **69,27 · sistema −2,38** |
| **T2** | cerrado | `docs/operations/desacuerdo-p96.md` | los tres hechos con su comando | **los tres confirmados** |
| **T3** | cerrado | `rounds/v96/ledger.json` | el libro de obra | **86 tickets · 9 fases** |
| **T4** | cerrado | `docs/operations/reglas-p96.md` | el censo de reglas | **114, no 166** |
| **T5** | cerrado | `docs/operations/prompt96-baseline.md` | las siete predicciones, selladas | `2ffbd4a4…` |
| **T6** | cerrado | `scripts/preflight.sh` | la puerta, cronometrada y sabiendo fallar | **3 444 ms** |
| **T7** | cerrado | `scripts/cuenta-reglas.py` | el contador sube y caza la colisión | **114 → 115 → rojo → 114** |
| **T8** | cerrado | `docs/adr/0217-el-margen-en-estado.md` | la errata y la causa del bucle | **0,0492 vs 3,9836** |

## 11 · Lo que la fase 0 deja dicho

1. **Los tres hechos se confirman; el prompt se equivoca en siete cosas.** Confirmar los hechos no
   exime de contrastar la aritmética que los acompaña: el eje tenía cuatro cifras incompatibles y la
   suma de pasos mínimos publicaba un sumando de la ronda 88.
2. **Una errata que el documento citado ya contenía no es un accidente, es un método.** Se lee la
   mitad del número que interesa y no la advertencia que lo desmiente. R168 lo cierra con el nombre
   del campo.
3. **`estado-ronda.py --iniciar` no existe por tercera ronda.** El generador ahora es genérico y el
   plan es un dato: la 97 no necesita uno nuevo.
4. **La ronda ataca el único cambio de producto que queda** —que el tejido gane en vez de empatar— y
   **dice al abrir que puede no llegar**: sin la firma humana, el escenario medio queda en
   **70,9064**, a 0,0136 del objetivo.
