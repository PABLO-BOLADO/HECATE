# The rules, censused against the tree · round 97

> **T4** of prompt 97, and it is the same census rounds 94, 95 and 96 wrote, for the fourth time.
> **R145**: a rule that does not govern is executed or retired. **R159**: an artifact that exists and
> is not read has measured nothing.
>
> **Round 97 · 14 November 2026 · `v4.3.14` (`e243854`).** Every number below is produced by a
> command; none is written by hand.

## 0 · The prompt says 171; the tree says 118 flags and 121 tuples

The §4 of the prompt is titled *"LAS 174 REGLAS, UNA POR UNA"* and says, verbatim:

> `En T3 se enumeran las 171 vigentes y se contrasta que este prompt no omita ninguna`

**171 is not a census. It is the ceiling of the numbering.** `R0` reads *"the objective is set in
fire"* and `R171` reads *"the release condition and the purchase condition are two"*; the numbers in
between are not all implemented, and **41 of the 173 numbers between them are not written anywhere in
the §4** — the prompt spells out **132 of them, one line each**, and groups the rest.

That is not a defect of this prompt: it is how the rule book has worked since round 88. **The defect
is calling the ceiling a count**, because a count of 171 invites the reader to believe 171 checks run,
and **50 do**.

| what | the prompt | the tree | source |
| --- | ---: | ---: | --- |
| rules **declared** (ceiling of the numbering, `R0`–`R171`) | **171** | **171** | `.github/copilot-instructions.md`, max `R<n>` |
| rules **spelled out** in §4, one line each (incl. the 3 new) | — | **132** | `python c:/tmp/cuenta-reglas-p97.py` |
| numbers between `R0` and `R174` with **no line in §4** | — | **41** | idem |
| `^COMPROBACIONES_*` tuples implemented | 121 | **121** | `grep -cE "^COMPROBACIONES" scripts/check-rules.py` |
| `--solo-*` flags **registered and dispatched** | 120 | **118** | `python scripts/cuenta-reglas.py` |
| `--solo-*` strings in the file (2 live in prose, execute nothing) | — | **120** | `grep -cE '"--solo-'` |
| **gate invocations** (`regla_con_hueco`) | 50 | **50** | `grep -c "regla_con_hueco " scripts/verify.sh` |
| **green today** | 50 of 50 | **50 of 50** | `python c:/tmp/todas-las-reglas-p96.py` |

**50 rules govern for real**: they have a flag, a step in `verify.sh`, and a demonstrated red.

## 1 · Why 121 tuples do not dispatch 121 flags

Three of the tuples are **grouped**: `COMPROBACIONES_CALENTAMIENTO` and two others return more than
one `(etiqueta, funcion)` pair from a single flag, so the tuple count and the flag count are different
quantities and neither is "the number of rules". Publishing one of them as *the* count is the round-87
defect — a field that is published and not read — in its counting form.

The only number that measures **governance** is the last row of the table above: **50 invocations in
the gate, 50 green**. That is the number this round must keep at 50 and then raise to **53** with
R172, R173 and R174 (T13, T28, T37).

## 2 · The 19 rules the §4 writes that `check-rules.py` does not name

Of the 132 spelled out, **113 are named inside `check-rules.py`** and **19 are not**. The 19 are not
automatically prose — some govern from `verify.sh` or from a generator — and saying which is the
useful part:

| rule | what it says | where it governs, if anywhere |
| ---: | --- | --- |
| R2 | zero CI in the cloud | `verify.sh` **is** the gate: satisfied by construction |
| R12 | falsifiable hypothesis before coding | `scripts/release-v96.py` reads the sealed list |
| R15 | blocked hardware is documented, not simulated | `compute-capacity.py` declares `medido: false` |
| R36 | measured before/after, or reverted | `measure-motor-levers.py` |
| R42 | no feature without an impact measurement | **nowhere**: pure prose |
| R44 | five latency layers | `verify.sh` (step 9), `measure-cascada-v82.py` |
| R99 | coherence | **nowhere**: the axis was withdrawn by its own control (R121) |
| R100 | `Specialist` with a different model | **nowhere**: it is what R173 makes checkable |
| R101 | the aggregation composes | `ablacion-tejido-v96.py` cites it; **no check** |
| R102 | the judge verifies correctness | **nowhere**: pure prose |
| R103 | Δ against release **and** against base | `ejes-v96.py`, `release-v96.py` |
| R104 | synthesis of fragments is the documented lever | `ablacion-tejido-v96.py` |
| R108 | `falsado` closes with a table | `release-v96.py`, `inicia-ledger.py` |
| R109 | `git push` is the gate | `gate-worktree.sh` |
| R110 | `EXIT=0` only counts with the last step green | `verify.sh` |
| R166 | the declared budget is executed or returned | `inicia-ledger.py`; **no check** |
| R172 | a composition cannot lose a hit a cell had | **added this round** (T28, step 150) |
| R173 | the pool declares its homogeneity | **added this round** (T37, step 151) |
| R174 | a software route closes with a date and a criterion | **added this round** (T13, step 152) |

**Four of the nineteen govern nowhere**: R42, R99, R100 and R102. R99 is honest — the axis was
withdrawn and the rule is its tombstone, which R27 requires. **R42, R100 and R102 are debt**: they
are criteria the project states and does not check. This round closes R100 *by making it checkable*
(R173 counts `modelos_distintos`), and leaves R42 and R102 as declared debt with a date — phase 8
carries them.

## 3 · The 132 rules the §4 spells out, one per row

`script` means the rule is named inside `scripts/check-rules.py`; `prose` means it is not, and §2
says where it governs if it does.

| # | regla | comprobacion en `check-rules.py` |
| ---: | --- | --- |
| 0 | **Objetivo a fuego.** | si |
| 1 | **Cero stubs.** | si |
| 2 | **Cero CI en la nube.** | prosa |
| 3 | **A/B intercalado** | si |
| 12 | **Hipótesis falsable antes de codificar.** | prosa |
| 14 | **Una falsación no se re-mide** | si |
| 15 | **Hardware bloqueado se documenta, no se simula.** | prosa |
| 21 | **Script roto es un bug.** | si |
| 36 | **Medido antes/después o revertido** | prosa |
| 41 | **Hardware aparcado por política.** | si |
| 42 | **Ninguna feature sin medición de impacto** | prosa |
| 44 | **Cinco capas de latencia** | prosa |
| 46 | **Umbral imposible se renegocia con ADR** | si |
| 47 | **Calentamiento obligatorio** | si |
| 48 | **A/B intercalado en el arnés.** | si |
| 49 | **Prohibido `resto / N`** | si |
| 50 | **Estabilización ≥ 85 %** | si |
| 55 | **Horas por ticket y por fase declaradas antes** | si |
| 56 | **Estimación de hardware revisada cada ronda.** | si |
| 57 | **Inteligencia colectiva en banco compuesto** | si |
| 58 | **No re-medir la tesis del banco de 140** | si |
| 59 | **Tres niveles por eje** | si |
| 60 | **Errores de estimación contra reales** | si |
| 61 | **Roles heterogéneos** | si |
| 62 | **Doble naturaleza** | si |
| 63 | **Dos bandas** | si |
| 64 | **Matriz A/B/C/D** | si |
| 65 | **El paper** | si |
| 66 | **La banda 0,70 ataca la causa.** | si |
| 67 | **El banco compuesto entra en la capacidad** | si |
| 68 | **Banco de validación independiente.** | si |
| 69 | **Composición por paso (P2) sustituye a la concatenación (P1).** | si |
| 70 | **Instrumento antes de optimizar** | si |
| 71 | **Especialista con criterio** | si |
| 72 | **Construcción ciega** | si |
| 73 | **Potencia declarada antes del experimento** | si |
| 74 | **Genealogía de cada banco** | si |
| 75 | **Manifestación, no artefacto** | si |
| 76 | **≥ 2 `Specialist` distintos** | si |
| 82 | **La superioridad es por construcción.** | si |
| 83 | **El bus cableado en `ingress` o no cuenta.** | si |
| 84 | **El juez tiene tres componentes** | si |
| 85 | **Dos `Specialist` con modelo distinto.** | si |
| 86 | **Operación sin red.** | si |
| 87 | **Release con la cifra publicada** | si |
| 88 | **Los 4 ejes en la fórmula** | si |
| 89 | **Ruta del artefacto o ADR de consolidación.** | si |
| 90 | **R38 contra el release anterior con cambio real.** | si |
| 91 | **Dos bancos ciegos disjuntos** | si |
| 92 | **Control negativo por eje.** | si |
| 93 | **Coherencia = `supervivientes / consultadas`** | si |
| 94 | **`Specialist` = par (modelo, nicho) único.** | si |
| 95 | **La agregación compone, no elige** | si |
| 96 | **El juez verifica corrección** | si |
| 97 | **Diagnóstico antes de atacar** | si |
| 98 | **Errata formal** | si |
| 99 | **Coherencia** | prosa |
| 100 | **`Specialist` con modelo distinto.** | prosa |
| 101 | **La agregación compone.** | prosa |
| 102 | **El juez verifica corrección.** | prosa |
| 103 | **Δ de capacidad frente al release y frente a la base** | prosa |
| 104 | **La síntesis de fragmentos es la palanca documentada.** | prosa |
| 105 | **Tres estados por categoría** | si |
| 106 | **Solo la ablación valida composición.** | si |
| 107 | **El diagnóstico por categoría decide la palanca.** | si |
| 108 | **Los `falsado` se cierran con tabla** | prosa |
| 109 | **`git push` es la puerta.** | prosa |
| 110 | **`EXIT=0` solo cuenta con el último paso en verde** | prosa |
| 111 | **El juez lee la respuesta completa.** | si |
| 112 | **Composición por pasos** | si |
| 113 | **La proyección se verifica.** | si |
| 114 | **El banco de creatividad tiene 20 tareas componibles** | si |
| 115 | **La ganancia se mide total y por categoría.** | si |
| 116 | **Bancos con piezas etiquetadas** | si |
| 117 | **Composición solo sobre piezas declaradas.** | si |
| 118 | **El eje capacidad se re-mide** | si |
| 119 | **El banco de creatividad se mide.** | si |
| 120 | **Cero falsos positivos** | si |
| 121 | **La fórmula respeta el control negativo** | si |
| 122 | **La puerta corre en un worktree limpio** | si |
| 123 | **Un concepto, una cifra.** | si |
| 124 | **El presupuesto se declara y se ejecuta** | si |
| 125 | **La etiqueta humana no la pone el sistema.** | si |
| 126 | **Cada eje declara su resolución** | si |
| 127 | **Preflight por commit, push por fase.** | si |
| 128 | **Un commit y un push por fase** | si |
| 129 | **Libro de obra.** | si |
| 130 | **Traspaso probado** | si |
| 131 | **Ninguna fase se salta ni se cierra con trabajo abierto.** | si |
| 132 | **El techo de tickets se declara antes** | si |
| 133 | **La condición de un ítem se deriva ejecutando su fórmula.** | si |
| 134 | **El cuello se nombra con su tabla** | si |
| 135 | **El tablero se ordena por margen × antigüedad de la fuente.** | si |
| 136 | **Ningún ítem se alimenta de un instrumento retirado.** | si |
| 137 | **La antigüedad de una fuente se declara y se mide.** | si |
| 138 | **Re-medir con el instrumento vigente no es re-medir una falsación.** | si |
| 139 | **La latencia se mide con 5 repeticiones** | si |
| 140 | **El tamaño de la consulta lo decide el tejido** | si |
| 141 | **El camino al hardware se decide con cifra.** | si |
| 142 | **El instrumento mide la configuración que el producto ejecuta.** | si |
| 143 | **La verbosidad es una palanca con control** | si |
| 144 | **Un ítem que premia acertar menos está invertido** | si |
| 145 | **Una regla que no gobierna se ejecuta o se retira.** | si |
| 146 | **El trade calidad/tokens se decide con la curva completa.** | si |
| 147 | **El techo se recalcula cada ronda que mueve un margen.** | si |
| 148 | **El hardware se decide con la cifra de esta ronda.** | si |
| 149 | **El contrato de generación es uno solo.** | si |
| 150 | **Una palanca medida y no cableada es deuda con precio publicado.** | si |
| 151 | **La adopción se demuestra con un test de extremo a extremo del binario** | si |
| 152 | **Los ítems de un mismo contrato se re-miden juntos** | si |
| 153 | **El `throughput` se mide con el protocolo de la latencia** | si |
| 154 | **El contrato tiene tres parámetros** | si |
| 155 | **La meta declara su unidad** | si |
| 156 | **Un brazo truncado no es un brazo** | si |
| 157 | **El presupuesto se reparte por prioridad declarada** | si |
| 158 | **Una conclusión sobre un instrumento defectuoso se reabre con su precio.** | si |
| 159 | **Un artefacto que existe y no se lee no ha medido nada.** | si |
| 160 | **Una función de conversión depende de sus argumentos** | si |
| 161 | **Una sola cifra en el documento canónico.** | si |
| 162 | **La condición de un ítem se escribe con la rampa medida** | si |
| 163 | **Un ítem mide lo que su nombre dice** | si |
| 164 | **Una palanca medida en un subconjunto no se cablea sin el neto del banco entero y su signo.** | si |
| 165 | **La nota publica la fórmula efectiva del juez.** | si |
| 166 | **El presupuesto declarado se ejecuta o se devuelve.** | prosa |
| 167 | **El eje se cobra con la cobertura del banco entero.** | si |
| 168 | **Un margen se publica con su unidad** | si |
| 169 | **Un cambio de producto se mide contra la ablación** | si |
| 170 | **El idioma del repo es el inglés** | si |
| 171 | **La condición del release y la de compra son dos** | si |
| 172 | **Una composición no puede perder un acierto que una célula tenía** | prosa |
| 173 | **El pool declara su homogeneidad, y una célula nueva exige un modelo distinto** | prosa |
| 174 | **Una ruta de software se cierra con fecha y criterio, o no es una ruta** | prosa |

## 4 · What round 97 adds, and it must run

| rule | step | flag | artifact | red that must demonstrate it |
| --- | ---: | --- | --- | --- |
| **R172** · a composition cannot lose a hit a cell already had | **150** | `--solo-composicion-preserva` | `examples/preservacion-v97.json` | a strategy `cableada: true` with `preserva_los_aciertos < 1,00` and no explanation |
| **R173** · the pool declares its homogeneity | **151** | `--solo-pool-heterogeneo` | `examples/pool-v97.json` | two cells with the same model counted as two, or `pool_homogeneo: true` with a document still claiming interstice |
| **R174** · a software route closes with a date and a criterion | **152** | `--solo-ruta-con-fecha` | `docs/operations/rutas-v97.md` | a route with no `fecha`, or a route that already failed named again with the same criterion |

Each gets its red in `scripts/rojo-reglas-v97.py`, **demonstrated and restored**, the same way round
96 did with R168–R171. A rule that has not been seen failing is not a rule (R1).

## 5 · The counter, tested in both directions (T7)

The prompt's T7 asks to add a test rule and see the number move by one. Step 23 of the gate runs
`check-rules.py` with no flag (the twelve basic checks) and each of the 50 flags one at a time. This
round, R172–R174 are added **one at a time**, and after each one:

1. `python scripts/cuenta-reglas.py` goes **118 → 119 → 120 → 121** flags;
2. `grep -c "regla_con_hueco " scripts/verify.sh` goes **50 → 51 → 52 → 53**;
3. `STEP_TOTAL` goes **149 → 150 → 151 → 152**, and the four numbers travel together:
   **152 / 147 / 145 / 140**.

If any of the three does not move, that rule is declared and does not govern, and it is retracted
rather than published. The demonstration lives in `docs/operations/fase-0-closures-v97.md` (the test
rule) and in each phase's own closures document (the three real ones).

---

*Round 97 · T4 · the four numbers travel together: 152 / 147 / 145 / 140.*
