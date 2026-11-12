# Ronda 92 · acta de la fase 0 — baseline, el contrato y las reglas

> **Fase 0 cerrada: 9 de 9 tickets.** Base `v4.3.9` (`bf546a7`). Estimado **7,0 h**; real **2,0 h**
> de una sola sesión (reloj de pared, con la ida y vuelta de cinco corridas de `preflight` por el
> formato de `ruff`).
>
> La puerta pasa de **127 a 132 pasos** con cinco reglas nuevas, y las cinco se han probado **a la
> inversa** (R1).

## 1 · Los nueve tickets

| ticket | estado | artefacto | qué |
| --- | --- | --- | --- |
| **T1** | cerrado | `docs/operations/prompt92-baseline.md` | baseline físico, las doce cifras y las siete predicciones |
| **T2** | cerrado | `docs/operations/prompt92-baseline.md` | la divergencia, demostrada con dos comandos (§4) |
| **T3** | cerrado | `docs/adr/0192-one-generation-contract.md` | ADR 0192 · R149, el contrato de generación es uno solo |
| **T4** | cerrado | `docs/adr/0193-non-wired-lever-debt.md` | ADR 0193 · R150, la palanca no cableada es deuda |
| **T5** | cerrado | `docs/adr/0194-adoption-end-to-end.md` | ADR 0194 · R151, la adopción se demuestra con un test |
| **T6** | cerrado | `docs/adr/0195-contract-coherence.md` | ADR 0195 · R152 y R153, contrato coherente y `throughput` |
| **T7** | cerrado | `scripts/check-rules.py + scripts/verify.sh` | cinco reglas y la puerta 127 → 132 |
| **T8** | cerrado | `rounds/v92/ledger.json + examples/palancas-v92.json` | libro de obra y el artefacto de palancas |
| **T9** | cerrado | `docs/operations/fase-0-closures-v92.md` | la prueba de traspaso (R130), §5 |

## 2 · La puerta: 132 pasos, y el cuarto número lo escribió mal el prompt otra vez

| constante | antes | ahora | cómo se obtiene |
| --- | ---: | ---: | --- |
| `STEP_TOTAL` | 127 | **132** | escrito, una sola vez |
| sin Rust | 122 | **127** | `132 − STEPS_DE_RUST(5)` |
| sin Python | 120 | **125** | `132 − STEPS_DE_PYTHON(7)` |
| los dos | 115 | **120** | `132 − 5 − 7` |

**El §6 del prompt 92 dice `132 / 127 / 125 / 119`.** La resta da **120**. Es la **tercera ronda
seguida** con el mismo error en el mismo número: la 90 escribió 107 donde eran 108 y tumbó un push;
la 91 escribió 114 donde eran 115; la 92 escribe 119 donde son 120. Por eso el cuarto **se deriva** y
no se escribe, y así lo declara el comentario de `verify.sh`.

Comprobación estática que no necesita correr la puerta:

```bash
grep -cE '^\s*section "' scripts/verify.sh   # 132
grep -m1 '^STEP_TOTAL=' scripts/verify.sh    # STEP_TOTAL=132
```

**132 secciones contadas = 132 declaradas.** El guardián del final compara `STEP` con `STEP_TOTAL`
y no puede discrepar.

## 3 · Las cinco reglas, y su autoprueba a la inversa (R1)

Cada una usa el **diseño de dos ramas**: mientras el artefacto no existe declara su hueco **con el
comando literal**, y en cuanto aparece se vuelve estricta sola.

| paso | regla | hoy | probada a la inversa con |
| --- | --- | ---: | --- |
| 128 | R149 `--solo-contrato-unico` | hueco declarado | `contrato-generacion-v92.json` con instrucción distinta y `sha256` falso → **rojo** |
| 129 | R150 `--solo-palanca-cableada` | **verde, leyendo el artefacto** | `desde_ronda: 90` (2 rondas sin cablear) → **rojo** |
| 130 | R151 `--solo-adopcion-demostrada` | hueco declarado | un `.rs` con 2 tests y `#[ignore]` → **rojo** |
| 131 | R152 `--solo-contrato-coherente` | hueco declarado | dos contratos sin sub-totales → **rojo** |
| 132 | R153 `--solo-throughput-con-latencia` | hueco declarado | 2 corridas, otro arnés, identidad falsa → **rojo** |

**R150 es la única que ya lee un artefacto real.** Y lo hace con una cifra que no está escrita a
mano: la ronda vigente **se deriva del libro de obra** (`max(rounds/v*/ledger.json)`), no de una
constante. Eso arregla, para esta regla, el defecto que el baseline encontró en
`compute-capacity.py` (§7.2 de `prompt92-baseline.md`).

## 4 · Lo que se encontró ejecutando, y no estaba en el enunciado

### 4.1 · El árbol llegó sucio y ensuciaba dos pasos de la puerta

Cuatro documentos de la ronda 91 con **11 separadores de tabla** normalizados a `| --- |` y **cero
líneas de contenido**. Puso **R141** y **R147** en rojo, porque ambas cuentan tablas con
`linea.startswith("|---")`: mide el **estilo** del separador, no la existencia de la tabla.

> **Actualización (ADR 0196, misma ronda).** El contador se arregló después: cuenta tablas en las dos
> formas del separador, con el umbral intacto. Se deja el registro de lo que se encontró al abrir.
**Revertidos** (cero contenido perdido, `HEAD` sin moverse). La fragilidad queda declarada: cualquier
formateador de markdown deja la puerta roja sin tocar una palabra, y `preflight.sh` no lo ve porque
solo corre las 12 reglas básicas — el fallo aparece en el push.

### 4.2 · `check-fase.py` daba verde validando **otra ronda**

La constante estaba en `RONDA_VIGENTE = "v90"` con `ACTAS = (90, 89, 88)`. La ronda 91 **no la
actualizó**, así que su verificación de cierre leyó el libro y el acta de la **90**:

```
$ python scripts/check-fase.py 0        # antes de este acta
  ok T9 · libro de obra: rounds/v90/ledger.json
  ok T10 · prueba de traspaso: docs/operations/traspaso-v90.md
cada ticket de la fase tiene su artefacto en la ruta pedida     ← verde, ronda equivocada
```

Es el defecto del ADR 0186 —*una regla que existe y no gobierna*— aplicado a la herramienta que
gobierna el cierre de fase, y es peor que un rojo: **un verde que afirma haber comprobado la ronda
que no ha mirado**. Corregido a `RONDA_VIGENTE = "v92"` y `ACTAS = (92, 91, 90, 89, 88)`; ahora se
niega a dar verde sin el acta de la ronda vigente y **dice por qué**. La lección ya estaba escrita en
la memoria de la ronda 89 y se repitió igual: **una ronda nueva debe añadirse a esa constante o la
puerta no comprueba nada.**

### 4.3 · `RONDA_ACTUAL = 90` en `compute-capacity.py`

La antigüedad de todas las fuentes está derivada de una constante escrita a mano, y la ronda 92 es la
92: toda antigüedad sale 1–2 rondas corta, y con ella `stale` y `margen_por_antiguedad` (R135, R137).
**No se toca en esta fase**: cambiarlo ahora invalidaría las cifras publicadas en el baseline sin
regenerar el artefacto, que es peor (R123). Se arregla en **T66/T73**, con el artefacto regenerado en
el mismo acto.

## 5 · T9 · La prueba de traspaso (R130)

El libro se generó con un script que **cuenta** los tickets y aborta si el reparto no cuadra:

```
tickets 84 · reparto [9, 8, 9, 8, 9, 8, 9, 8, 8, 8] · suma 84
```

Y se comprobó la reanudación: cerrados T1, T2 y T8 en el libro, `estado-ronda.py` **no** vuelve a T1:

```
RONDA 92 · SIGUIENTE FASE: 0 · tickets T1-T9
base v4.3.9 (bf546a7) · progreso 3/84 · commits 0/10
siguiente ticket: T3 · ADR 0192 · el contrato de generacion es uno solo (R149)
```

**0 repetidos / 0 saltados.** Es la prueba que el §5 del prompt pide en el paso 15: cortar, reabrir y
que la sesión siguiente empiece donde toca.

## 6 · Cifras que la fase mueve, y las que no

| cifra | antes | ahora | por qué |
| --- | ---: | ---: | --- |
| `verify_steps` | 127 | **132** | cinco reglas nuevas |
| `docs_count` | 789 | **795** | 4 ADR + el baseline + este acta (6 ficheros) |
| `adr_count` | 182 | **186** | 0192 a 0195 |
| **capacidad** | 63,46 | **63,46** | **no se mueve**: la fase 0 no cablea nada |

**La capacidad no se toca en esta fase y se dice antes de que nadie la busque.** Cobrar aquí sería
cobrar un documento.

## 7 · Lo que la fase deja abierto, con dueño

| deuda | fase | condición de cierre |
| --- | --- | --- |
| la instrucción en el binario | 2 (T18–T26) | `instruccion_generacion.rs` verde y sin `#[ignore]` |
| `contrato-generacion-v92.json` | 1 (T10–T16) | las dos cadenas iguales y su `sha256` recalculado |
| `RONDA_ACTUAL` derivada | 7 (T66) | `compute-capacity.py` publica `contrato_de_generacion` |
| `throughput` con R153 | 5 (T46) | `throughput-v92.json` con 5 corridas y la identidad a ±15 % |
| R141/R147 miden estilo, no tablas | ronda 93 | un contador de tablas que acepte las dos formas |

## 8 · Verificación de la fase

```bash
python scripts/estado-ronda.py        # RONDA 92 · progreso 9/84
python scripts/check-constancia.py
python scripts/check-fase.py 0
bash scripts/preflight.sh             # verde en 8,0 s
.venv/Scripts/python.exe scripts/check-rules.py   # las 12 en verde
```

**Publicada en `d065aaa`** con la puerta completa en **`[132/132]` + TODO EN VERDE + «push autorizado»**,
leído en la salida del propio push (R110). `origin/main == HEAD == d065aaa`, árbol limpio.

**La fase necesitó dos commits, y fue la puerta quien lo exigió.** El primero (`cc1437c`) corrió los
**105 primeros pasos en verde** y murió en el **106**: *«el documento de cadencia no tiene una fila por
fase — fases sin fila: 6, 7, 8, 9»*. **R128 exige `cadencia-v<N>.md` y ese fichero no está en la lista
de artefactos del prompt.** La ronda 91 murió en el **mismo paso y por el mismo motivo**: es la segunda
ronda seguida. `un push por fase no significa un commit por fase` — lo que R128 prohibe es un push por
ticket — así que la corrección viaja en el mismo push.

**Ningún umbral se ha movido.** R38 sigue en +2,00, la ganancia por categoría en ≥3 con ≥+6, la
correcta en 0,70 y R71 intacta.
