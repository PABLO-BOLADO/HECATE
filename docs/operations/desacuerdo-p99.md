# The disagreement between prompt 99 and the tree

> Header of prompt 99, verbatim: *"No asumas nada de lo que sigue. Cada cifra lleva su fuente y su
> comando de comprobación. Si una cifra de este prompt no cuadra con el árbol, **gana el árbol**: se
> para y se documenta el desacuerdo en `docs/operations/desacuerdo-p99.md` ANTES de tocar una sola
> línea de código."*
>
> **This document is written before a single line of code is touched.** Date: **2026-11-16**.
> Base: `v4.3.16`, `HEAD == origin/main` = **`efdcf20`**, clean tree (0 files), capacity **69,27**,
> `verify_steps` **157**, `adr_count` **232**, `docs_count` **993**.
>
> **Language:** in English (R170). The quoted prompt lines stay Spanish inside code blocks, where the
> R170 check does not look.

## 0 · Summary

**The baseline reproduces exactly: thirteen of thirteen figures.** No figure of §3 disagrees with the
tree. That is the first round since 95 in which the header needs no arithmetic correction.

**The three findings of §5 are confirmed, and two are confirmed for a reason the prompt does not
 give.** H1 (*el motor lleva dos rondas apagado y su ficha dice «CPU»*) is true, and the tree adds the
 fact that decides the class of the round's lever: **the GPU exists and the binary was compiled without
 CUDA**. H2 (*la composición ya no destruye y el contrato no lleva la base*) is true and is not
 re-litigated here. H3 (*el payload viaja en `float32`*) is true, with the codec present and never
 called outside its own module — and it **agrees with the prompt line for line**, so it is not a row of
 this table.

**Eight disagreements, and three of them are defects of the repository that the prompt inherits
 without seeing.** Two make the round's own narration of round 98 wrong. One means that the rule
 policing the generation budget has been reading a document from round 88 for eleven rounds.

| # | what | the prompt says | the tree says | class |
| ---: | --- | --- | --- | --- |
| **D99-1** | the class of the lever | the GPU is offered as the way out of *"la GPU no se ha encendido nunca"* | the GPU **exists** (6 113 MiB, driver 621.14) and the binary answers `Available devices: (none)`. The lever is real, and it is **a toolkit install plus a rebuild** — not a hardware impossibility. Classifying it `bloqueado por hardware` (R10) would be a false declaration | **class of the lever** |
| **D99-2** | the number of documents | **993**, not 992 (*"corrige D99-2"*, T6 and T85) | the tree already says **993** | **arithmetic (already resolved)** |
| **D99-3** | the `throughput` state | *"está publicado dos veces"*: 0,4136 against 0,235, and *"hasta que lo publique [T3] este prompt no afirma ninguna de las dos"* | **0,4136 governs.** It is what the formula charges (weight 0,02 → 0,0083 points) and what the source artifact declares about itself (`estado_contra_la_meta = 0.413622`). The 0,235 is the old `api-latency.json` path and is **stale** | **concept (R161)** |
| **D99-4** | the source of the figure | `examples/calidad-banco-vNN-analisis.json → brazos.con_instruccion.tokens_por_s_medido` | that field **does not exist**. `brazos.con_instruccion` carries `tokens_media = 39.44` and nothing else. The field the formula reads is **`throughput.agregado_tokens_por_s = 16,5449`** | **command (a path that does not exist)** |
| **D99-5** | who measured 16,5449, and five times | round 98's narration presents it as the round's own measurement | the artifact is **`calidad-banco-v94-analisis.json`**, and it publishes its own **five runs** — `16,0846 · 16,8160 · 15,7095 · 16,7190 · 16,6252` over `n_muestras: 140`. **Round 94**, not round 98. Round 98 has **zero** tickets mentioning `throughput` and publishes **no** `capacity-delta-v98.json` | **defect (provenance)** |
| **D99-6** | the round the formula reads | not mentioned | `compute-capacity.py:302` has `RONDA_ACTUAL = 94`; the JSON confirms `"ronda_actual": 94`. Capacity has been reading a **four-round-old** bank analysis since round 94 | **defect (stale constant)** |
| **D99-7** | the arithmetic of 520 | the table row reads `97 · 460 declaradas · 282 ejecutadas · **280 devueltas**` | **460 − 282 = 178**, not 280. The row subtracts nothing: 280 is phase 2's *declaration*, borrowed to fill the "returned" column. The 520 is therefore **one phase's declaration plus a whole round's budget** — two different bases | **arithmetic** |
| **D99-8** | **who governs R124** | *"520 pendientes … R124 prohíbe abrir ronda por encima de 500: la SECCIÓN 9 no es opcional"* | **R124 never sees the 520.** It reads the `total` row of the round's own budget document and falls back to **`presupuesto-generacion-v88.md`** when that document does not exist — printing *"360 generaciones declaradas (limite 500)"* and **passing**. R124 has been green for eleven rounds on a round-88 document | **defect (a control that does not govern)** |

**None of the eight changes the product question of the round, and one changes the case for measuring.**
 D99-3 and D99-5 change **what the round is allowed to say it moved**: an item that no ticket of round
 98 touched cannot have moved there, and the delta table at `real-progress.md:163-171` has **no
 artifact behind it**. D99-4 changes a command a future agent will paste and fail: it returns `None`,
 which reads as *"the throughput is not measured"* — the opposite of the tree. D99-6 is a prerequisite
 for T3. D99-7 and D99-2 are arithmetic. **D99-8 is the one the round was not expecting**: §9 is not
 mandatory because a gate forbids opening the round, it is mandatory because 520 generations were
 promised, twice, and not taken — which is exactly what R181 codifies. D99-1 governs the plane of the
 whole round, and §2 states it with both commands.

## 1 · The thirteen figures of §3, one by one

Every one of them reproduces. Source: `examples/metrics.json`, regenerated by
`bash scripts/count-tests.sh`, plus the two scripts named per row.

| # | figure | prompt | tree | command |
| ---: | --- | --- | --- | --- |
| 1 | `Cargo.toml` version | 4.3.16 | **4.3.16** | `grep -m1 '^version' Cargo.toml` |
| 2 | next version | 4.4.0 | **4.4.0** | `metrics.json::next_version` |
| 3 | control-plane crates | 10 | **10** | `metrics.json::control_plane_crates` |
| 4 | Rust tests | 1 420 (1 414 + 6) | **1 420 = 1 414 + 6** | `metrics.json::rust_tests{,_run_default,_ignored}` |
| 5 | Python tests | 967 | **967** | `metrics.json::python_tests` |
| 6 | gate steps | 157 | **157** | `metrics.json::verify_steps` |
| 7 | the other three | 152 / 150 / 145 | **152 / 150 / 145** | derived: `157−5`, `157−7`, `157−5−7` |
| 8 | documents | 993 (not 992) | **993** | `metrics.json::docs_count` |
| 9 | ADRs | 232 | **232** | `metrics.json::adr_count` |
| 10 | quality-bench tasks | 140 | **140** | `metrics.json::quality_bench_tasks` |
| 11 | last rule / free ADR | R179 / 0238 | **R179 / 0238** | `scripts/check-rules.py`, `docs/adr/02*.md` |
| 12 | capacity | 69,27 | **69,27** | `python scripts/compute-capacity.py --json` |
| 13 | Δsystem | −2,38 | **−2,38** | `python scripts/check-capacity-delta.py --json` |

The fourth number of row 7 is still derived and not written by hand anywhere the gate reads
(`157 − 5 − 7 = 145`), which is the property that round 88 established.

## 2 · H1 — the GPU exists and the engine does not see it

Two independent probes, both run before this document was written.

**The hardware is there.**

```
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv
name, memory.total [MiB], driver_version
NVIDIA RTX PRO 500 Blackwell Generation Laptop GPU, 6113 MiB, 621.14
```

`Get-CimInstance Win32_VideoController` lists the same adapter beside an `Intel(R) Arc(TM) Pro 140T`,
so the adapter is not a phantom of the driver stack.

**The engine does not see it.**

```
C:/hecate-engines/llama.cpp/build/bin/llama-server.exe --list-devices
Available devices:
  (none)

C:/hecate-engines/llama.cpp/build/bin/llama-server.exe --version
version: 0.7.0-dev (build 1, commit 19cce69)
built with GNU 16.2.0 for Windows AMD64
```

`commit 19cce69` is the commit the prompt names, and the seven GGUFs on disk include
`qwen2.5-0.5b-instruct-q4_k_m.gguf` at **468,60 MB**, the size the prompt names. The binary is
**CPU-only** and it says so itself: `Available devices: (none)`, zero `.dll` beside it, no `nvcc` on
`PATH`, and no `C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA`.

**What that changes.** The ficha's row, `docs/benchmarks/llama-cpp-setup.md:118`, reads *"no hay CUDA
toolkit en esta máquina"*, and it is exact. But **the prompt's premise and the ficha's wording point at
two different remedies**:

- `bloqueado por hardware` (R10) implies *there is nothing to do on this machine*, which would make
  T10–T12 unexecutable and force phases 1 and 3 to be re-scoped with an ADR.
- The tree says the opposite: **the hardware is present and idle**, and what is missing is a
  **software install** — the CUDA toolkit — plus a reconfigure with `-DGGML_CUDA=ON` and a rebuild.

The second reading is the one the tree supports, and it is the one this round adopts (D99-1). The
consequence is that the round carries a real cost the prompt does not budget: a toolkit download in
the gigabytes and a full recompile of `llama.cpp`, with its own failure modes. **That cost is declared
in `presupuesto-v99.md` and it is not a generation cost**, which is why it does not enter the 900.

## 3 · The `throughput` state, published twice, and only one of them is the formula's

The prompt names the conflict: `real-progress.md:170` says **0,4136**, `real-progress.md:363` says
**0,235**. Both are in the same document, both are tables, and neither says it supersedes the other.

**The command that decides it is the formula, not the prose.** `scripts/compute-capacity.py` prints:

```
Velocidad              throughput                       0.02   0.414   0.0083
```

So the item the formula charges is **0,414**, it carries weight **0,02**, and it contributes
**0,0083 points**. The chain is:

1. `compute-capacity.py:1096` calls `estado_por_meta_inversa(thr_tokens, META_THROUGHPUT_TOKENS_S)`
   with `META_THROUGHPUT_TOKENS_S = 40.0` (line 91).
2. `thr_tokens` comes from `medido_thr`, line 997: `datos["throughput"]["agregado_tokens_por_s"]`, and
   the comment above it states the precedence — *"convertir los datos viejos no puede ganar a medir los
   nuevos"*.
3. The only artifact that publishes that field is
   **`examples/calidad-banco-v94-analisis.json` → `"agregado_tokens_por_s": 16.5449`**.
4. `16,5449 / 40 = 0,4136`. ✔ reproduces to four decimals.

**0,4136 governs.** The 0,235 at line 363 is the older path — `api-latency.json::throughput_t_s = 9,4`
— read at line 791 and divided by the same 40. It is exactly the defect ADR 0200 documented and did
not finish paying: the two readings were renamed apart (`throughput_t_s` vs
`throughput_tareas_por_s`) but the **duplicate publication in the prose was never retired**. Per R123
the 0,235 row is marked `superado_por` and stops being read.

`examples/throughput-estado-v99.json` (phase 0, T3) publishes the decision with this chain and the
literal command.

## 4 · The two provenance defects that the duplicate exposes

Fixing the duplicate is not enough, because the surviving figure carries two false claims.

**D99-5 — round 98 did not measure `throughput`.** Round 98's delta table
(`real-progress.md:163-171`) lists `throughput` as moving from 0,3794 to 0,4136, `+0,0359`, and line
174 attributes it to *"el throughput honesto —16,5449 tok/s sobre 140 tareas, medido cinco veces—"*.
Two checks:

- `rounds/v98/ledger.json` contains **zero** tickets whose text mentions `throughput` (recursive scan
  over every phase and ticket).
- There is **no `examples/capacity-delta-v98.json`**; the last two are `-v92` and `-v93`. The delta
  table at lines 163-171 is **hand-written prose with no artifact behind it**.

The 16,5449 is a **round-94** measurement, and the item could not have moved in a round that never
re-measured it. The correction is not to the figure — 0,4136 is correct *as the current state* — but to
the **narration**: it is the state that was already charged, not a movement of round 98.

**D99-6 — the formula reads round 94.** `compute-capacity.py:302` declares `RONDA_ACTUAL = 94`, and
the capacity output confirms it (`"ronda_actual": 94`). `examples/calidad-banco-v9*-analisis.json`
exists for 92, 93, 94 and 95 only, so the constant is not the sole obstacle; but it means the canonical
capacity figure has been reading a **four-round-old** bank since round 94, and `throughput` with it.

T3 publishes the state **and** the constant. Raising it is **not** automatic: moving it to 99 without a
`calidad-banco-v99-analisis.json` would make `throughput` fall to `fuente_ausente`, which is a **drop**
in capacity and must be published as such (R11), not hidden by leaving the constant at 94. The round
decides it in T3, in the open.

## 5 · The budget of 520, and the rule that does not read it

The arithmetic of the carry-over reproduces, and it reproduces **three ways**, which is exactly why it
must be published with its scope (R176). The ledger does not store one number but two fields, and the
prompt adds them across a boundary they do not share.

| reading | 97 | 98 | total | source |
| --- | ---: | ---: | ---: | --- |
| **by phase** (the prompt's) | **280** (phase 2, declared and not executed) | **240** (the round's whole budget) | **520** | `ledger.fases[].generaciones_declaradas` — **mixed bases** |
| **by declared total** | 420 − 282 = **138** | 200 − 0 = **200** | **338** | `generaciones_declaradas_total`, `generaciones_ejecutadas_total` |
| **by declared budget with its margin** | 460 − 282 = **178** | 240 − 0 = **240** | **418** | `presupuesto_declarado`, `margen_declarado` |

The three differ because round 97's phase 3 **overran**: it declared **140** and executed **282**, so
phase 2's 280 came back whole while phase 3 ran a deficit of 142. Mixing "one phase's declaration" with
"a whole round's budget" is what produces 520, and it is the same defect R176 exists to name.

**But none of the three is what R124 measures, and this is the finding of the baseline.**

### D99-8 · R124 reads a document from round 88

`scripts/check-rules.py:4467` resolves the budget document through
`_doc_de_la_ronda("docs/operations/presupuesto-generacion-v{r}.md",
"docs/operations/presupuesto-generacion-v88.md")`. On this tree:

- `presupuesto-generacion-v94.md` — **does not exist** (`{r}` is `_ronda_vigente()`, and the capacity
  constant is still 94).
- `presupuesto-generacion-v98.md` — **does not exist**.
- `presupuesto-generacion-v88.md` — **exists**, and is the fallback.

Run alone, the rule says what it is reading:

```
$ python scripts/check-rules.py --solo-presupuesto-generacion
presupuesto de generacion À ADR 0155 (R124)
  . presupuesto: 360 generaciones declaradas (limite 500)

las 1 comprobaciones en verde
```

**360 is round 88's total.** R124 has been green for eleven rounds by reading the declaration of the
round that created it. It has never seen the 520, the 418 or the 338, and it will not see the 900 that
§9 declares unless a `presupuesto-v99.md` is written.

This is the definition of the defect ADR 0149 named — *a control that exists and does not govern* — and
it is the third time in three rounds that the same shape appears (a published field nobody reads, a
tolerance eleven times too wide, an ADR condition written from the proposal). The direction is the one
that matters: **the rule does not read the number, so the number cannot be high.**

**What the round does with it.** Two consequences, both mandatory and both cheap:

1. **The round writes `docs/operations/presupuesto-v99.md`** (T7), which is what makes `{r}` resolve to
   99 (once `rounds/v99/ledger.json` exists) and R124 start reading this round. From that commit on,
   R124 governs round 99 or the gate is red. That is the point of §9.
2. **The `total` row counts *pending* generations, and the ceiling is 500.** So the 900 of capacity
   cannot be written in the total row as if it were pending. The round resolves the carry-over the way
   the prompt says — the 280 retired with an ADR, the 140 of calibration executed — and only what
   remains *pending* travels in the total row. **At close, pending = 0**, which is a far stronger
   statement than "≤ 500" and the one R124 was written to force.

A side effect worth stating before it happens: the moment `{r}` moves from 94 to 99, any rule that
resolves through `_ronda_vigente()` starts reading round 99's artifacts. That is correct and intended,
but it means **phase 0 must create the artifacts before the ledger**, or the gate will look for files
that the ledger's existence made mandatory.

## 6 · The eight divergences, one by one

### D99-1 · the class of the central lever — **class of the lever**

Covered in §2. The GPU exists; the toolkit does not. The round adopts the second reading, declares the
rebuild's cost outside the generation budget, and **any step that cannot be executed because the
toolkit install fails is published as `bloqueado` with its command and its error, not simulated**
(R10). What is forbidden is the opposite claim in either direction: it is neither
`bloqueado por hardware` nor *"encendido"* until `--list-devices` answers something other than `(none)`.

### D99-2 · the number of documents — **arithmetic (already resolved)**

The prompt asks for 993 *"no 992 (corrige D99-2)"*, in T6 and again in T85. The tree already says 993
(`metrics.json::docs_count`), so the correction is applied before it is claimed. This is the first
header figure in four rounds that needs no correction, and it is recorded here so that the round does
not silently take credit for fixing something that was never broken.

### D99-3 · `throughput` governs at 0,4136 — **concept (R161)**

Covered in §3. 0,235 is marked `superado_por` in `docs/operations/real-progress.md` and in
`examples/throughput-estado-v99.json`. The margin is **1,1728 points**, not 1,53 — which is the figure
the prompt's own §2 arithmetic already uses.

### D99-4 · the field the prompt names — **command**

Covered in §3. The path `brazos.con_instruccion.tokens_por_s_medido` does not exist;
`throughput.agregado_tokens_por_s` does. `scripts/margenes-v99.py` reads the real one and prints the
literal command that decides it.

### D99-5 · the provenance of 16,5449 — **defect**

Covered in §4. The figure stands; the narration that attributes it to round 98 does not. The five runs
belong to the v94 artifact, and they hand the round its declared resolution for free: range
**15,7095 → 16,8160**, spread **1,1065 tok/s**, i.e. **6,7 %** of the aggregate. Any A/B that moves
`throughput` by less than that cannot claim the move (T32, R126).

### D99-6 · `RONDA_ACTUAL = 94` — **defect**

Covered in §4. T3 publishes the constant beside the state. Raising it is **not** automatic: moving it
to 99 without a `calidad-banco-v99-analisis.json` would make `throughput` disappear into
`fuente_ausente`, which is a **drop** in capacity and must be published as such (R11).

### D99-7 · the arithmetic of 520 — **arithmetic**

Covered in §5. Three readings — **520 by phase**, **418 by budget with margin**, **338 by declared
total** — each with its denominator. The round publishes all three and says which one it uses for what:
**520 is the size of the debt**, **338 is what the ledgers subtract**, and **pending = 0** is the
closure condition.

### D99-8 · R124 governs a round-88 document — **defect (a control that does not govern)**

Covered in §5. The prompt's premise — *"520 > 500, luego R124 bloquea la ronda"* — is **false in both
halves**: R124 does not read the 520, and it is not blocking anything; it is green on the 360 of round
88. The remedy is not to argue about 520: it is to **write the round's own budget document**, which is
what T7 does, and from that commit on the rule reads this round or goes red.

This changes nothing about **whether** the round should measure instead of declaring. §9 is still
mandatory, and for a better reason than the prompt gives: not because a rule blocks it, but because
**520 generations declared and not executed is 520 measurements the project already promised and did
not take**, and a third round of the same promise is the habit R124 was written against — which is
exactly what R181 codifies.

## 7 · What this document does not change

- **R38 stays at 70,92** and capacity stays at **69,27**. The round opens **1,65 points short**, and no
  row of this document moves that.
- **The gate stays at 157 steps** going in, with the four numbers travelling together (**157 / 152 /
  150 / 145**). The five new rules R180–R184 raise it to **162** by the end of the round, and the four
  numbers are renumbered in the same commit that adds the steps.
- **Nothing here is a re-measurement.** Per R14, the figures quoted are the ones the artifacts publish;
  where an artifact does not exist (D99-5's delta, D99-6's v99 bank) this document says so instead of
  filling the hole with a number.
- **The round's product question is untouched**: *does the engine, with the GPU on, move a metric that
  is in the formula?* That question is asked in phase 1 and answered with `--list-devices` and a
  measured tokens/s, not with a plan.

## 8 · The commands, so that every line above can be re-derived

```bash
# the thirteen figures of section 3, plus the two header counts
python -c "import json;print(json.load(open('examples/metrics.json')))"
python scripts/compute-capacity.py --json
python scripts/check-capacity-delta.py --json

# H1: the hardware and the engine
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv
"C:/hecate-engines/llama.cpp/build/bin/llama-server.exe" --list-devices
"C:/hecate-engines/llama.cpp/build/bin/llama-server.exe" --version

# D99-3, D99-4, D99-5, D99-6
python scripts/compute-capacity.py | grep throughput
grep -rn 'agregado_tokens_por_s' examples/*.json
grep -n '^RONDA_ACTUAL' scripts/compute-capacity.py
python -c "import json;d=json.load(open('examples/calidad-banco-v94-analisis.json'));print(d['throughput']['corridas'],d['throughput']['n_muestras'])"

# H3, without re-measuring it
grep -n 'float32' proto/hecate.proto
grep -rn 'quantize(' crates/core/*/src/*.rs | grep -v 'fn quantize'

# D99-7 and D99-8
python -c "import json;d=json.load(open('rounds/v97/ledger.json'));print(d['presupuesto_declarado'],d['generaciones_declaradas_total'],d['generaciones_ejecutadas_total'])"
python -c "import json;d=json.load(open('rounds/v98/ledger.json'));print(d['presupuesto_declarado'],d['generaciones_declaradas_total'],d['generaciones_ejecutadas_total'])"
python scripts/check-rules.py --solo-presupuesto-generacion
```
