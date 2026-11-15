# The disagreement between prompt 97 and the tree

> Header of prompt 97, verbatim: *"No asumas nada de lo que sigue. Cada cifra lleva su fuente y su
> comando de comprobación. Si una cifra de este prompt no cuadra con el árbol, **gana el árbol**: se
> para y se documenta el desacuerdo en `docs/operations/desacuerdo-p97.md` antes de tocar una sola
> línea."*
>
> **This document is written before a single line of code is touched.** Date: **2026-11-14**.
> Base: `v4.3.14` (`e243854`), `HEAD == origin/main`, clean tree (0 files), capacity **69.27**,
> `verify_steps` **149**, `adr_count` **212**.
>
> **Language:** in English, because **R170** is already in force when this round opens — unlike
> `desacuerdo-p96.md`, which belonged to the state *before* the rule existed and said so. R170.1 of
> the round-96 roll-up: everything new is written in English; the prompt and the session stay
> Spanish. The quoted prompt lines stay Spanish inside code blocks, where the R170 check does not
> look.

## 0 · Summary

**Nine disagreements: three of count, three of command, two enumerations and one of arithmetic.**
**The three facts of §0 of the prompt are confirmed, all three**, with their command (§2). The
conclusion of the round does not change — 17 of 22 does not cross, 18 does; composing destroys hits;
the pool is the ceiling — but **the size of the round does**: 82 tickets, not 86, and the criterion
of the closing figure must be 18 of 22 *and* the arithmetic of 18 must be stated correctly.

| # | what | the prompt says | the tree says | class |
| ---: | --- | --- | --- | --- |
| **D1** | tickets and phases | **86 tickets · 10 phases** (§0.3, §7 header, closing line) | **82 tickets · 9 phases** (T1–T82, phases 0–8) | count |
| **D2** | estimated hours | **42 h** (§7 header, T81) | **59 h** — the sum of the nine phase headers | count |
| **D3** | the language census | **899 of 920** (§3.7, T49) | **900 of 923**, 943 226 words, 471.6 h | count |
| **D4** | the axis at 18 of 22 | **71.1784** (T2 criterion) | **71.1791** | arithmetic |
| **D5** | the census command | `rg -l '…' docs/ --glob '*.md'` | **`rg` is not installed** on this machine | command |
| **D6** | the lote of ADRs "in Spanish" | **4**: `0217`, `0218`, `0220`, `0221` | **2** with Spanish prose; the other two have Spanish *filenames* and English prose | count |
| **D7** | the ledger generator | `estado-ronda.py --iniciar 97 --fases 10 --tickets 86` | the script is **read-only**: zero occurrences of `--iniciar`, `--fases`, `--tickets` | command |
| **D8** | the last phase index | `check-fase.py 10` (T72) | there are **9 phases**: 0–8, so `check-fase.py 8` | command |
| **D9** | the phases of the close | `(fases 6–9)` (§0.3, point 5) | phases are **0–8** | enumeration |

**None of the nine changes the product question of the round.** D1 and D2 change what the ledger
declares; D3 changes the denominator of a census that was already moving on its own; D4 is a typo in
a criterion whose correct value the prompt itself prints two sections earlier; D5–D9 are commands and
indices that name something that does not exist. All nine are published here, and the round proceeds
on the tree's numbers.

## 1 · The three facts, confirmed

### H1 · 17 of 22 gives 70.91, not 71.19

```bash
$ .venv/Scripts/python.exe -c "print('17/22 ->', round(69.27+(17/22-0.5)*6,4)); print('18/22 ->', round(69.27+(18/22-0.5)*6,4)); print('falta para 70.92:', round(70.92-69.27,4))"
17/22 -> 70.9064
18/22 -> 71.1791
falta para 70.92: 1.65
```

**Confirmed.** 17 of 22 gives **70.9064**, which does **not** cross 70.92 — it falls short by
**0.0136**. 18 of 22 gives **71.1791**, which crosses by **0.2591**. §0.2 of the prompt prints
`+1,636 → 70,91` and `+1,909 → 71,18`, both correct to two decimals. The round's closing criterion is
**18 of 22**, not 17.

### H2 · composing destroys hits

```bash
$ .venv/Scripts/python.exe -c "…examples/ablacion-tejido-v96.json…"
seleccion            tejido= 11 router= 11 ventaja= +0 ambas= 47 disc= 22 tokens=2366
consenso_numerico    tejido= 10 router= 10 ventaja= +0 ambas= 48 disc= 20 tokens=2459
consenso_textual     tejido= 11 router= 11 ventaja= +0 ambas= 47 disc= 22 tokens=2381
union_corroborada    tejido=  8 router= 19 ventaja=-11 ambas= 39 disc= 27 tokens=1879
fusion_conclusion    tejido=  7 router= 14 ventaja= -7 ambas= 44 disc= 21 tokens=7442
```

**Confirmed.** `union_corroborada` resolves **8** where the router resolves **19**; the material it
starts from resolves **58** (47 "both" + 11 "tissue only"). `fusion_conclusion` resolves **7**.

### H3 · the pool is the ceiling

```bash
$ .venv/Scripts/python.exe -c "…examples/diagnostico-empate-v96.json…"
{"n": 140, "discordantes": 22, "solo_tejido": 11, "solo_router": 11, "ambas": 47,
 "ninguna": 71, "estado": 0.5}
```

**Confirmed** — and `el_eje` is the field name the prompt predicts, so no renaming is needed.
**71 of 140** tasks no cell resolves; the axis can only move on **22**.

## 2 · D1 · 82 tickets in 9 phases, not 86 in 10

**The defect.** §7 of the prompt declares, verbatim:

> `Reparto: 8 + 8 + 12 + 10 + 10 + 10 + 8 + 8 + 6 + 6 = 86.`

Those ten addends are right. **The ten phases they claim to describe are not in the prompt.** The
written phases are nine:

| phase | tickets | count | header's own hours |
| ---: | --- | ---: | ---: |
| 0 | T1–T8 | 8 | 5 |
| 1 | T9–T16 | 8 | 4 |
| 2 | T17–T28 | 12 | 10 |
| 3 | T29–T38 | 10 | 8 |
| 4 | T39–T48 | 10 | 7 |
| 5 | T49–T58 | 10 | 9 |
| 6 | T59–T66 | 8 | 5 |
| 7 | T67–T74 | 8 | 6 |
| 8 | T75–T82 | 8 | 5 |
| **total** | **T1–T82** | **82** | **59** |

The last two addends of the declared reparto, `6 + 6`, were merged into a single phase 8 of eight
tickets. **The tree wins: `tickets_declarados: 82`, `fases_declaradas: 9`.** The ledger records both
counts in `reparto_declarado_en_el_prompt` so the difference is visible and not smoothed over.

**This is the fourth round in a row with the same defect** (94, 95, 96, 97): a declared reparto whose
sum is computed over phases that were never written. It is the cheapest kind of wrong number — it
never reaches an artifact, so no gate can see it.

## 3 · D2 · 59 estimated hours, not 42

**The defect.** §7 declares:

> `sin él serían 82 h; se declaran 42 h`

and T81 asks for *"las horas reales contra las 42 estimadas"*. **The nine phase headers sum 59 h**
(table above). Neither 82 nor 42 comes from the headers; 42 = 82 × 0.51, while the factor the same
paragraph states is **0.20** (round 96: 78 h estimated, 15.7 h real). Round 96's ledger summed the
headers — `[7, 6, 14, 12, 12, 8, 6, 7, 6] = 78` — and that is the series the project compares against
real hours.

**The tree wins for consistency with the series: `est_h` sums 59.** The declared 42 is recorded in the
ledger's `nota_de_conteo` next to the 82, so the deviation is published rather than chosen after
seeing the real time (the round-80 lesson: a denominator picked after the numerator gives the
opposite answer).

## 4 · D3 · The census is 900 of 923, and it moved without anybody translating

**The defect.** §3.7 and T49 fix the census at **899 of 920**. The artifact the rule reads says
**902 of 920**. The tree, counted with the artifact's own function, says **900 of 923**:

```bash
$ .venv/Scripts/python.exe -c "…import scripts/traduccion-v96.py; _md_versionados() + ESPANOL…"
md versionados: 923  con espanol: 900
palabras en los que tienen espanol: 943226 -> horas a 2000/h: 471.6
```

**Three numbers for one quantity, and all three are defensible**: the prompt froze the figure when it
was written, the artifact froze it when it was generated, and the tree is what exists. **The tree
wins: 900 of 923.** The denominator grew by three because round 96 closed by *writing* three more
Spanish documents — the census went **up** while nobody translated, which is the finding round 96
published and this round must not hide: **the census is not a measure of progress in translation, it
is a measure of how much writing outpaces translating.**

The artifact will be regenerated in phase 5, and then the three figures will be one.

## 5 · D4 · 18 of 22 is 71.1791, not 71.1784

**The defect.** The T2 criterion says:

> `Criterio: H1 imprime 70.906 y 71.1784`

**70.906 is right** (70.9064 rounded to three decimals). **71.1784 is wrong by 0.0007**: the
expression gives **71.1791**. The prompt is right everywhere else — §0.2 prints `+1,909 → 71,18` and
§5.2 prints `18 → +1,909 → 71,18` — so the criterion's fourth decimal is a typo in one line out of
three.

**The tree wins: 71.1791.** Recorded because a criterion is what a round is judged against, and a
criterion that cannot be met *exactly* is a criterion that gets quietly relaxed. The criterion of this
round is written as **`≥ 71.1791`**, which is the same as "≥ 70.92 crossed" — but it is stated as the
number the formula produces.

## 6 · D5 · `rg` is not installed

```bash
$ which rg
which: no rg in (…)
rg NO instalado
```

T49's command uses `rg -l '[áéíóúñ¿¡]' docs/ --glob '*.md' | wc -l`. The equivalent on this machine
is the artifact's own `_md_versionados()` + `ESPANOL` regular expression, which is what produced
900 of 923. **The tree wins: the census is counted with `scripts/traduccion-v96.py`'s function, not
with `rg`.** This is the same class of defect as round 96's `jq`: a command in a prompt that the
machine cannot run, which would have been "verified" by pasting the expected output.

## 7 · D6 · Two ADRs are in Spanish, not four

**The defect.** T51 says:

> `los cuatro ADR de las rondas 95–96 que están en español (0217, 0218, 0220, 0221)`

**Two of the four have Spanish prose.** Counted by lines carrying an accented character:

| ADR | lines with accents | prose language | filename language |
| --- | ---: | --- | --- |
| `0217-el-margen-en-estado.md` | 42 | **Spanish** | Spanish |
| `0218-la-etiqueta-era-la-que-mentia.md` | 72 | **Spanish** | Spanish |
| `0219-publishing-in-english.md` | 0 | English | English |
| `0220-dos-condiciones.md` | 0 | **English** | Spanish |
| `0221-el-cuello-era-la-agregacion.md` | 0 | **English** | Spanish |
| `0222-release-decision.md` | 2 | English (contract vocabulary) | English |

**The tree wins: the lote is `0217` and `0218`, plus the operations README.** `0220` and `0221` were
written in English in round 96 (their prose has zero accented characters) and only their **filenames**
are Spanish; renaming them is not translation and R170 does not ask for it. §3.7 of the prompt is
right about all four — it says "español en el título", which is true — and T51 misreads its own table
as "español" tout court.

## 8 · D7 · The ledger generator does not exist, for the fourth round

```bash
$ grep -n "def main" -A15 scripts/estado-ronda.py | grep -c "iniciar\|--fases\|--tickets"
0
```

`scripts/estado-ronda.py` is **read-only**. Its `main()` takes no writing argument. Rounds 94, 95 and
96 each hit this and each wrote its own script; round 96 replaced the three with the generic
**`scripts/inicia-ledger.py`**, whose `PLANES` dictionary is a datum per round. **The tree wins: the
ledger for round 97 is written by `scripts/inicia-ledger.py --ronda 97`**, after adding the round-97
plan to `PLANES` — which is the change T3 actually requires.

## 9 · D8 and D9 · Two indices that name a phase that does not exist

- **D8.** T72 asks for `check-fase.py 10`. There are **nine phases (0–8)**; `check-fase.py 8` is the
  last one. Round 96 published the same defect (`check-fase.py 10` with nine phases).
- **D9.** §0.3, point 5, closes with *"(fases 6–9)"*. Phases are **0–8**; the close is **6–8**.

Both are recorded and both are executed with the tree's index. Neither changes a figure: an index
that points past the last phase would have made `check-fase.py` pass **vacuously**, which is exactly
the "a control that exists and does not govern" of round 87.

## 10 · What does **not** disagree

Verified one by one against the tree, with the command that produces them:

| claim | the prompt says | the tree says | source |
| --- | ---: | ---: | --- |
| version | 4.3.14 | **4.3.14** | `grep '^version' Cargo.toml` |
| crates of the control plane | 10 | **10** | `ls crates/core/` |
| Rust tests | 1420 | **1420** | `rust_tests` |
| Python tests | 949 | **949** | `python_tests` |
| gate steps | 149 | **149** | `verify_steps` |
| without Rust / Python / both | 144 / 142 / 137 | **144 / 142 / 137** | derived |
| documents | 923 | **923** | `docs_count` |
| ADRs | 212 | **212** | `adr_count` |
| last rule | R171 | **R171** | `grep -oE 'R1[0-9][0-9]' … \| sort -u -V` |
| last ADR | 0222 → 0223 free | **0222**, 0223 free | `ls docs/adr/02*.md` |
| capacity | 69.27 | **69.27** | `compute-capacity.py --json` |
| `delta_sistema` | −2.38 | **−2.38** | `check-capacity-delta.py --json` |
| backlog | 9 of 15 | **9 of 15** | `--solo-backlog` |
| rules declared | 171 | **171** | 121 `COMPROBACIONES` + 50 prose |
| `COMPROBACIONES_*` | 121 | **121** | `grep -cE "^COMPROBACIONES"` |
| `--solo-*` flags | 120 | **120** | `grep -cE "\"--solo-"` |
| gate invocations | 50 | **50** | `grep -c "regla_con_hueco "` |
| roof, gross / reachable | 30.73 / 20.4002 | **30.7335 / 20.4002** | `techo-v96.md` |
| Σ minimum steps | 0.6727 < 2.00 | **0.6727 < 2.00** | `resolucion-ejes-v96.md` |
| `tareas_compuestas_resueltas` margin | 0.0492, not 3.9836 | **0.0492** | `margenes-v97.json` / R168 |
| the two conditions | 72.6033 crosses release, not purchase | **72.6033** | `dos-condiciones-v96.json` |

**Every figure that decides something is right.** The nine that were wrong are counts of what was
written, commands that name a script that cannot do what is asked, and one fourth decimal.

## 11 · What this document changes in the execution of the round

1. The ledger declares **82 tickets in 9 phases**, with the prompt's `86 / 10` kept in
   `reparto_declarado_en_el_prompt` and in `nota_de_conteo`.
2. `est_h` sums **59 h**, with the declared 42 h recorded next to it.
3. The census at the opening of the round is **900 of 923**; phase 5 publishes the opening number and
   the one after the lote.
4. The criterion is **18 of 22 = 71.1791 ≥ 70.92**, written as the number the formula produces.
5. The lote of phase 5 is **`0217`, `0218`** and the operations README.
6. The ledger is written by **`scripts/inicia-ledger.py --ronda 97`**.
7. The last phase is **8**; `check-fase.py 8`.
8. **Nothing else changes.** The three hypotheses stand, the four rules stand, the four routes stand,
   the seven predictions stand, and the gate still goes from **149 to 152** with the four numbers
   travelling together: **152 / 147 / 145 / 140**.

---

*Written before the first line of code. Round 97 · 2026-11-14 · base `v4.3.14` (`e243854`).*
