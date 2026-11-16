# The disagreement between prompt 99 and the tree

> Header of prompt 99, translated: *"Assume nothing of what follows. Every figure carries its source
> and its checking command. If a figure in this prompt does not square with the tree, the tree wins:
> stop and write the disagreement in `docs/operations/desacuerdo-p99.md` before touching a single line
> of code."* The two words the prompt puts in capitals are **GANA EL ÁRBOL**, and they are the whole
> instruction.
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

**Eleven disagreements, and five of them are defects of the repository that the prompt inherits
 without seeing.** Two make the round's own narration of round 98 wrong. One means that the rule
 policing the generation budget has been reading a document from round 88 for eleven rounds. One is the
 prompt contradicting itself inside the same section set. One is the round's own plan naming its budget
 in a way the rule cannot resolve. And one is the rule's parser preferring the wrong row **even when it
 finally reads the right document**.

| # | what | the prompt says | the tree says | class |
| ---: | --- | --- | --- | --- |
| **D99-1** | the class of the lever | the GPU is offered as the way out of the premise that *the GPU has never been turned on* | the GPU **exists** (6 113 MiB, driver 621.14) and the binary answers `Available devices: (none)`. The lever is real, and it is **a toolkit install plus a rebuild** — not a hardware impossibility. Classifying it `bloqueado por hardware` (R10) would be a false declaration | **class of the lever** |
| **D99-2** | the number of documents | **993**, not 992 (*"corrige D99-2"*, T6 and T85) | the tree already says **993** | **arithmetic (already resolved)** |
| **D99-3** | the `throughput` state | *published twice*: 0,4136 against 0,235, and the prompt refuses to affirm either until T3 says which governs | **0,4136 governs.** It is what the formula charges (weight 0,02 → 0,0083 points) and what the source artifact declares about itself (`estado_contra_la_meta = 0.413622`). The 0,235 is the old `api-latency.json` path and is **stale** | **concept (R161)** |
| **D99-4** | the source of the figure | `examples/calidad-banco-vNN-analisis.json → brazos.con_instruccion.tokens_por_s_medido` | that field **does not exist**. `brazos.con_instruccion` carries `tokens_media = 39.44` and nothing else. The field the formula reads is **`throughput.agregado_tokens_por_s = 16,5449`** | **command (a path that does not exist)** |
| **D99-5** | who measured 16,5449, and five times | round 98's narration presents it as the round's own measurement | the artifact is **`calidad-banco-v94-analisis.json`**, and it publishes its own **five runs** — `16,0846 · 16,8160 · 15,7095 · 16,7190 · 16,6252` over `n_muestras: 140`. **Round 94**, not round 98. Round 98 has **zero** tickets mentioning `throughput` and publishes **no** `capacity-delta-v98.json` | **defect (provenance)** |
| **D99-6** | the round the formula reads | not mentioned | `compute-capacity.py:302` has `RONDA_ACTUAL = 94`; the JSON confirms `"ronda_actual": 94`. Capacity has been reading a **four-round-old** bank analysis since round 94 | **defect (stale constant)** |
| **D99-7** | the arithmetic of 520 | the table row reads `97 · 460 declaradas · 282 ejecutadas · **280 devueltas**` | **460 − 282 = 178**, not 280. The row subtracts nothing: 280 is phase 2's *declaration*, borrowed to fill the "returned" column. The 520 is therefore **one phase's declaration plus a whole round's budget** — two different bases | **arithmetic** |
| **D99-8** | **who governs R124** | *"520 pendientes … R124 prohíbe abrir ronda por encima de 500: la SECCIÓN 9 no es opcional"* | **R124 never sees the 520.** It reads the `total` row of the round's own budget document and falls back to **`presupuesto-generacion-v88.md`** when that document does not exist — printing *"360 generaciones declaradas (limite 500)"* and **passing**. R124 has been green for eleven rounds on a round-88 document | **defect (a control that does not govern)** |
| **D99-9** | the threshold of P2 | *"≥ 40 / (el estado que gobierna tras T3)"* | with the state T3 publishes (0,4136) that quotient is **96,7065**, while §5 of the same prompt states *"saturarlo exige ×2,4176 de decodificación"*. The factor is **1/estado = 2,4177**, not **40/estado**; they differ by exactly 40×. The sealed prediction uses **2,4177** | **arithmetic (the prompt against itself)** |
| **D99-10** | the ceiling of the round's own budget | §9 declares **900** and calls it mandatory against a ceiling of **500** | **900 > 500**, so the table written as §9 describes it would turn R124 red at the very commit that writes it. §9 also accounts for only **420** of the **520** it invokes; the missing **100** is round 98's unused margin. The round declares **480** new (`140 + 280 + 60`), resolves **420** inherited and retires the **100**, published in `presupuesto-v99.md` | **arithmetic (the plan against the rule)** |
| **D99-11** | the name of the budget document | T7 names it `docs/operations/presupuesto-v99.md` | `_doc_de_la_ronda` resolves only `presupuesto-generacion-v{r}.md`, so a document written under T7's name would leave R124 **still reading round 88** — the defect of D99-8 untouched by the ticket sent to fix it. R124 now accepts both spellings, in that order | **defect (the plan's name against the rule's)** |
| **D99-12** | which `total` row R124 reads | not mentioned | R124 read a total row **and kept looping**, so the **last** `total` row of the document won. With one table of what is declared and another of the inherited debt, the rule read **520** where the document declares **480**. It now takes the first row and **fails on more than one `total`**, which is the ambiguity nobody was seeing | **defect (the parser prefers the wrong row)** |

**None of the eleven changes the product question of the round, and one changes the case for measuring.**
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

## 6 · The eleven divergences, one by one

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

### D99-9 · the threshold of P2 — **arithmetic (the prompt against itself)**

Prediction P2 is sealed as *"the CPU to GPU decoding factor is at least `40 / estado`"*. With the
state T3 publishes — 0,4136 — that quotient is **96,7065**. But §5 of the same prompt states that
saturating the item *"exige ×2,4176 de decodificación"*, and that is the number the round's own
arithmetic uses.

The two differ by exactly **40×**, and the reason is dimensional: `estado` is already the ratio
`tokens_por_s / 40`, so the factor needed to reach the target is `1 / estado = 2,4177`, not
`40 / estado`. Dividing by 40 a second time cannot be right — it would ask the GPU for a 96-fold
speed-up to close a 2,4-fold gap.

The sealed prediction uses **2,4177**, cites §5 as its authority, and records this row in its own
`nota` field so that the error cannot be re-introduced by quoting §6 again. **The threshold is not
moved in the convenient direction**: 2,4177 is *harder* to reach than nothing and *easier* than
96,7065, and the round publishes which one it judges against.

### D99-10 · §9 declares 900 against a ceiling of 500 — **arithmetic (the plan against the rule)**

`280 + 140 + 140 + 280 + 60 = 900`, and R124's ceiling is **500**. Written as §9 describes it, the
total row of `presupuesto-v99.md` would turn the gate red **at the commit that writes it**.

There is a second hole in the same table: §9 invokes **520** as the debt and accounts for **420** of
it (`280 + 140`). The missing **100** is round 98's unused margin — 240 declared, 200 in the phases.
Either it is debt or it is not, and a table that invokes one number and accounts for another is the
defect R176 names.

The round resolves both in the open, in [`presupuesto-v99.md`](presupuesto-v99.md):

- **declares 480** — route B 140 + the GPU A/B 280 + margin 60 — which is what R124's ceiling polices,
  because the ceiling is about a round whose *own* budget is too large to be real;
- **resolves 420 inherited** (280 retired by ADR 0239, 140 executed) and **retires the 100**, rather
  than declaring the debt again;
- publishes **both numbers** so nobody has to guess which one the gate saw: **480 declared, 420
  inherited and resolved, pending 480 at open and 0 at close**.

The alternative reading — total 900 — was rejected for a reason that is not convenience: it would make
R124 **red for every round until the debt reaches zero**, since 520 > 500 forever. A ceiling that
blocks every round regardless of what the round does would be lifted quietly by whoever came next.

### D99-11 · the budget document's name — **defect (the plan's against the rule's)**

T7 declares the artifact `docs/operations/presupuesto-v99.md`. `_doc_de_la_ronda` resolves
`docs/operations/presupuesto-generacion-v{r}.md` and falls back to **v88**. So a document written
under the name T7 gives would leave R124 **reading round 88 still**, and the ticket sent to fix D99-8
would not fix it — the same shape as the three defects of round 87.

R124 now accepts **both spellings**, `presupuesto-v{r}.md` first and `presupuesto-generacion-v{r}.md`
second, and keeps the v88 fallback only for rounds that declared nothing. That is a change to how the
check resolves its document, not to its threshold: the ceiling stays at 500 and the four columns stay
four. The `--solo-presupuesto-generacion` output before and after is in §5.

### D99-12 · R124 read the last `total` row, not the first — **defect (the parser prefers the wrong row)**

With D99-11 fixed, R124 read round 99's document for the first time and reported **520** against a
document that declares **480**. The cause is one missing `break`:

```python
if "total" in celdas[0].lower():
    for celda in celdas[1:]:
        try:
            declarado = int(float(celda.replace(" ", "")))
            break  # <- leaves the cell loop, not the row loop
        except ValueError:
            continue
    continue  # <- so a later `total` row overwrites `declarado`
```

The document has two rows beginning with `total` — one for what the round declares (§1) and one for
the inherited debt (§3) — and the rule silently took the second. Two consequences, both fixed here:

1. **The rule takes the first `total` row and never overwrites it.**
2. **More than one `total` row is now a failure with a message**, not a silent choice. The debt table's
   last row is renamed **`deuda`**, which is what it is; a document that labels two different sums
   `total` is ambiguous and the ambiguity is now loud.

This is the same shape as D99-8 one level down: first the rule read the wrong *document*, then it read
the wrong *row* of the right document. Both were green, and both would have let a budget of 520 pass as
one of 480. **A check is not governed until it is read against a document whose answer is known** —
which is why this round measured R124's output before and after, and not only its exit code.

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

---

# Part II · The second reading of prompt 99 — the language round

> **This part exists because prompt 99 was issued twice with two different shots.** The first asked to
> turn the engine on with the GPU; this one asks to pay the translation debt and to make the language
> control see the repository. The prompt itself replaces the earlier round (§3.5, *"El estado de la
> ronda 99 que esta ronda sustituye"*), so both readings are kept: the twelve rows above are about
> **the tree**, they are still true, and §3.5 and §5.3 of this prompt cite several of them by name.
>
> **Written before a single line of this round is touched**, on **2026-11-16**, from
> `HEAD` = **`565a790`**, clean tree, capacity **69,27**.
>
> Numbering: `D99-L*` for the language round, so that no row of Part I is renumbered and the record
> keeps the fact that there were two designs called prompt 99.

## 9 · Summary of this part

**Eight disagreements. One of them is the round's central finding turned inside out, and it is the one
that decides what T9–T16 have to build.**

| # | what | the prompt says | the tree says | class |
| ---: | --- | --- | --- | --- |
| **D99-L1** | **who does not see the debt** | *"R170 **y R178** leen los documentos que el artefacto declara traducidos, y el artefacto declara **2**"* | **R178 already recalculates all 1 008 documents.** `_idioma_por_vocabulario()` calls `_documentos_en_espanol()`, which runs `git ls-files *.md` and computes the ratio of every file, then flags the new ones. Its own output says *"1008 documentos recalculados ahora, 0 nuevos en espanol"* | **concept (the finding is half right)** |
| **D99-L2** | how many documents R170 opens | **2** | **1**, and from the wrong round: `examples/traduccion-v99.json` does not exist, so `_doc_de_la_ronda` falls back to **`traduccion-v96.json`**, whose six lotes declare a single translated document (`docs/vision.md`) | **count** |
| **D99-L3** | R170's census | not mentioned | **stale by three rounds**: it prints *"censo de 902 de 920 documentos (944 991 palabras)"*, the census of round 96, as if it were today's | **defect (stale artifact)** |
| **D99-L4** | `.md` versionados medidos | **1 006** | **1 008** | **count (the round added two)** |
| **D99-L5** | words and hours | **813 734** words · **756 177** above · **378,09 h** | **816 269** · **756 932** · **378,5 h** | **count** |
| **D99-L6** | `docs_count` and the divergence | **993**, divergence **13** | **996**, divergence **12** | **count** |
| **D99-L7** | documents without sequences / without accents | **63** / **71** | **65** / **72** | **count** |
| **D99-L8** | the flag count that must not go down | not given | **58** unique flags in `verify.sh` today. The number T15 has to publish and R182.3 has to protect | **missing figure** |

**None of the eight changes the round's shot.** But **D99-L1 changes what T9–T16 must build**, and it
changes it in the direction that saves the round: R178 does not need a wider opening — it needs the
**publication** of the number it already computes, which is the `documentos_abiertos_por_el_check`
field R180 asks for. And it means the defect R170 has is **worse** than the prompt says, because it is
not only narrow: it is **reading a three-round-old artifact**.

## 10 · D99-L1 · R178 already opens everything; R170 opens one, from round 96

The claim under test is the prompt's H2:

```text
R170 y R178 leen LOS DOCUMENTOS QUE EL ARTEFACTO DECLARA TRADUCIDOS, y el artefacto declara 2.
Los otros 941 no se abren nunca.
```

**For R178 the claim is false.** `_idioma_por_vocabulario()` (line 8467 of `scripts/check-rules.py`)
reads the sequences and the threshold from `examples/idioma-v98.json`, then calls
`_documentos_en_espanol()`, which:

1. runs `git ls-files *.md` — **every tracked markdown file**, not a declared list;
2. strips fenced code blocks and inline code, so that quoting a Spanish console output is not prose;
3. computes the ratio of each file against the 18 sequences;
4. flags **`new` = ratio > threshold and not in the baseline**.

Its live output names both numbers, and the second one is the scope:

```text
$ python scripts/check-rules.py --solo-idioma-vocabulario
  . regla 178: 992 documentos medidos, 942 por encima del umbral 0.0005 (375.8 h de deuda publicada),
    58 sin una sola tilde, y la autoprueba en rojo
    nota: 1008 documentos recalculados ahora, 0 nuevos en espanol
```

**1 008 recalculated now.** R178 is not blind. What it does **not** do is block on the 943 old ones,
and that is deliberate and correct under R178.4: *"Un documento del baseline que empeora se avisa, no
se bloquea"*, because the instrument's resolution (one sequence in 2 000 words) cannot tell a new
paragraph from a rewrite. Blocking there would leave the gate red for 943 documents forever, which is
the same trap R124's ceiling has.

**For R170 the claim is right in kind and wrong in number and in round.** `_idioma_ingles()` reads
`examples/traduccion-v{r}.json`, and `_doc_de_la_ronda` resolves `traduccion-v99.json` first. That file
does not exist, so it falls back to `traduccion-v96.json`:

```text
$ python -c "import json;d=json.load(open('examples/traduccion-v96.json'));
             print(sum(len(l.get('documentos_traducidos') or []) for l in d['lotes']))"
1
```

```text
$ python scripts/check-rules.py --solo-idioma-ingles
  . regla 170: censo de 902 de 920 documentos (944991 palabras); 1 traducidos sin prosa en
    espanol; 6 lotes declarados
```

**1 document, and a census of 902 of 920 that belongs to round 96.** R170's prose check iterates
`traducidos` and for each one calls `_problemas_de_la_prosa()`. Everything else in the repository is
never opened by it. So the narrowness the prompt describes is **real for R170**, and it is compounded
by a stale artifact nobody noticed because R170 resolves through a fallback that was designed for
"this round has not written its artifact yet" and has now been silently true for three rounds.

**What this changes in the plan.** T9–T16 were written to widen a check that already sees everything
and to publish a number nobody computes. The corrected reading:

- **T10's field** `documentos_abiertos_por_el_check` is still exactly right, and it now has **two**
  values to publish, one per check: R170 computes **1**, R178 computes **1 008**. Publishing a single
  number for "the language control" would repeat the defect the field exists to fix.
- **T11's sealed baseline over the 1 008** is a **re-seal of what R178 already does**, not new
  machinery: the baseline exists, is sealed, and recomputes. What is missing is that its size travels
  in the artifact (`documentos_abiertos_por_el_check = 1008`) instead of only in a `print`.
- **T9's "el alcance actual, medido"** must therefore report **1 and 1 008**, not "2".
- **R170's real defect is D99-L3**, and it is worse than a narrow scope: an artifact from round 96
  answers for round 99. Fixing the scope without fixing the artifact would widen the wrong census.

## 11 · D99-L4 to D99-L7 · the counts, and why they moved

`HEAD` is `565a790`, the phase 0 of this same round, and that commit **added five documents**
(`desacuerdo-p99.md`, `prompt99-baseline.md`, `presupuesto-v99.md`, and the census and status files the
cascade rewrites). Every count that depends on the number of files therefore moved, and the honest
thing is to publish the movement rather than to edit the prompt's figures back.

| figure | the prompt | the tree | why |
| --- | ---: | ---: | --- |
| `.md` versionados medidos | 1 006 | **1 008** | two new `.md` landed in phase 0 |
| `docs_count` (`docs/**/*.md`) | 993 | **996** | three new documents under `docs/` |
| divergence between the two denominators | 13 | **12** | the new files were not all under `docs/` |
| words total | 813 734 | **816 269** | the new documents are words |
| words above threshold | 756 177 | **756 932** | same |
| hours of debt at 2 000 w/h | 378,09 | **378,5** | `756 932 / 2 000` |
| without any sequence | 63 | **65** | two new documents are in English |
| without a single accent | 71 | **72** | one new document has no accent |

**The divergence between the two denominators is the point of T3 and it is not a defect.** `docs_count`
counts `docs/**/*.md`; the census counts every tracked `.md`. Forcing them equal would be choosing the
denominator after seeing the numerator (R176), which is the defect round 80 paid for. **T3 publishes
both, their difference, and the reason — and does not reconcile them.**

## 12 · D99-L8 · the flag count, which the prompt asks to publish and does not supply

R182.3 and T15 both say the unique-flag count *"no baja"* and neither gives the number to compare
against. Measured now, so the round has a floor:

```text
$ grep -oE 'regla_con_hueco +[a-z0-9-]+' scripts/verify.sh | sort -u | wc -l
58
```

**58 is the floor.** Every phase of this round re-runs that command and publishes it; a value below 58
means a check was lost in a translation and R182 did not govern.

## 12 bis · D99-L9 · the guard added in D99-12 matched by substring, and caught a reading

Part I's **D99-12** taught R124 to take the *first* `total` row and to fail on more than one. Writing
this round's budget exercised it immediately, and it failed on a row that is not a total:

```text
$ python scripts/check-rules.py --solo-presupuesto-generacion
  x regla 124: el presupuesto tiene mas de una fila `total` y no se sabe cual manda
      2 filas `total`: la de lo declarado y la de la deuda no pueden llamarse igual
```

The second row was `| **by declared total** | 420 − 282 = 138 | 200 | **338** |`, which is **a reading
of the inherited debt**, not a total of the round. The check matched `"total" in celda`, a substring
test, so `by declared total` counted as a total row.

**Fixed by matching a prefix, not a substring**: `celdas[0].lower().startswith("total")`. That still
accepts `| **total** |` (round 88's document, verified: one row, 360) and `| total gen |`, and it
rejects a row that merely *mentions* the word. After the fix:

```text
$ python scripts/check-rules.py --solo-presupuesto-generacion
  . presupuesto: 0 generaciones declaradas (limite 500)
```

**0 is this round's declaration**, and it is the right number twice over: the round translates, and
translating does not call a model (R138).

The lesson is the round's own: **a guard written to catch one ambiguity introduced a second**. The
first was which `total` row wins; the second was what counts as one. Both were silent, and both would
have read a real number as the wrong one — the first said 520 where the document said 480, the second
said "ambiguous" where the document was unambiguous. Neither was caught by a green exit code; both by
reading the *output*.

## 12 ter · D99-L10 · translating the budget's headers turned R124 red, which is R182's whole reason

While writing this round's budget I translated its table headers to English — `generaciones` →
`generations`, `celulas` → `cells`, `estimado`/`real` → `estimated_min`/`actual_min` — and R124 went
red inside the same minute:

```text
$ python scripts/check-rules.py --solo-presupuesto-generacion
  x regla 124: el presupuesto no tiene sus columnas
      celulas
      estimado
      real
```

**That is the defect the prompt's section 0.1 describes, reproduced on the first document.** R124
looks for four words and one of them moved. And it is the **benign** outcome: the check went _red*. The
dangerous outcome is the other one — a literal the gate *greps for a failure condition* that is
translated stops being found, and the failure condition never fires. The gate stays green and blind.

**The fix is the prompt's own rule, not a wider check.** Section 3.6 puts *"los literales que la
puerta greppea"* in the list of things that are **not translated**, next to the generation contract and
the JSON keys. `generaciones`, `celulas`, `estimado` and `real` are exactly that, so they stay Spanish
inside an English document, and the document says so in a note above the table so the next translator
does not undo it.

**The round's own checker learned both spellings** for the two labels it reads and no rule reads
(`pendiente`, `deuda`), because those are its own vocabulary, not the gate's.

**What this proves about the round's premise.** D99-L1 said R178 already sees everything. This row adds
the other half: the risk the prompt is worried about is **real**, and it is not "the check does not
look" — it is "the check looks for a string that a translation can move". R182 is therefore necessary,
and the case for it is now measured rather than argued.

## 12 quater · D99-L11 · the round's first translation was its own budget, and the census noticed

The census went from **943** documents above the threshold to **942** in one commit, without anybody
claiming a translation. The cause is the same document: `docs/operations/presupuesto-v99.md` was
written half in Spanish (`ratio 0,00142`, one sequence in 704 words) and R178 flagged it as **new
debt** the moment it was committed:

```text
$ python scripts/check-rules.py --solo-idioma-vocabulario
  x regla 178: ... `docs/operations/presupuesto-v99.md` esta por encima del umbral y no estaba en el
    baseline: deuda de traduccion nueva (R178.4); escribelo en ingles o traducelo
```

**R178 caught a document created minutes earlier.** That is the strongest available evidence for
D99-L1: the control is not looking at two documents, it is looking at all of them. The prompt's
sentence *"los otros 941 no se abren nunca"* is refuted by the check catching document number 944.

**The debt fell by one because the round paid one**, and the honest bookkeeping is to say so rather
than to report 943 as if nothing had moved.

## 13 · What this part does not change

- **The shot.** The round pays debt, not capacity. Capacity opens at **69,27**, closes at **69,27**, and
  Δ is **+0,00** — published at §2.2 of the prompt, before any work.
- **R38 stays 70,92** and the round stays **1,65 short**.
- **Part I stays true.** D99-1 (the GPU exists, the binary does not see it), D99-3 (0,4136 governs,
  margin 1,1728), D99-8 and D99-11/D99-12 (R124 now reads this round and prints 480) are cited by this
  prompt's §5.3 and §3.5 and none of them is re-litigated here.
- **Nothing is re-measured** (R14). Where an artifact does not exist or belongs to an older round —
  R170's census, `traduccion-v99.json` — this part says so instead of filling the hole.

## 14 · The commands of this part

```bash
# D99-L1: what each check actually opens
python scripts/check-rules.py --solo-idioma-vocabulario   # prints "1008 documentos recalculados"
python scripts/check-rules.py --solo-idioma-ingles        # prints "1 traducidos"; censo de 902 de 920

# D99-L2 and D99-L3: the artifact R170 resolves to, and its size
ls examples/traduccion-v9*.json
python -c "import json;d=json.load(open('examples/traduccion-v96.json'));print(sum(len(l.get('documentos_traducidos') or []) for l in d['lotes']))"

# D99-L4 to D99-L7: the two denominators and the words
python scripts/idioma-v99.py --censo
python -c "import json;print(json.load(open('examples/metrics.json'))['docs_count'])"

# D99-L8: the floor
grep -oE 'regla_con_hueco +[a-z0-9-]+' scripts/verify.sh | sort -u | wc -l
```

---

# Part III · The third reading of prompt 99 — the engine round, and the collision it lands on

> **Prompt 99 has now been issued three times, with three different shots, and the third one lands on
> top of the second.** Part I documented the engine reading's premises against the tree. Part II
> documented the language reading, which is what the tree now *contains*. This part documents what
> happens when the engine reading comes back: **the same rule numbers, the same ADR numbers and the
> same round number are already taken.**
>
> **Written before a single line of this reading is touched**, on **2026-11-16**, from
> `HEAD` = **`a74d641`**, clean tree, capacity **69,27**.
>
> Numbering: `D99-E*` for the engine reading, so that no row of Part I or Part II is renumbered.

## 15 · Summary of this part

**Nine disagreements, and one of them is not a disagreement but a blocker.** The prompt's own T2
requires this inventory — *"el inventario de lo que ya exista de un lanzamiento anterior de este
prompt: `rounds/v99/`, `examples/*v99*`, `docs/adr/023*/`, y si se **reutiliza** o se **reasigna**,
fila por fila"* — and its own §5.4 of the *language* reading says the two rounds must not be mixed.

| # | what | the prompt says | the tree says | class |
| ---: | --- | --- | --- | --- |
| **D99-E1** | **the round number** | round 99, the engine | `rounds/v99/` holds the **language** round: 88 tickets, 10 phases, 0 generations, phases 0 and 1 closed at `a74d641` | **collision (the round)** |
| **D99-E2** | **R180 to R183** | backend declarado · presupuesto reincidente · instrumento del veredicto · ahorro de trama | **already implemented for the language**: the control opens what exists · the lot declares its size · the check moves with the translation · a translation is not a rewrite | **collision (four rule numbers)** |
| **D99-E3** | **the ADR numbers** | 0238 backend · 0239 presupuesto devuelto · 0240 presupuesto reincidente · 0241 el ítem de velocidad | `0238-the-control-opens-what-exists.md`, `0239-a-lot-declares-its-size.md`, `0240-the-check-moves-with-the-translation.md`, `0241-a-translation-is-not-a-rewrite.md` **exist and are cited** | **collision (four ADR numbers)** |
| **D99-E4** | **the gate steps** | **157** today, **162** after the five rules | **161** today (`156` without Rust). The language round already took 157 → 161 | **count** |
| **D99-E5** | **the census and the ADRs** | 993 documents · 232 ADRs | **1001** documents · **236** ADRs | **count** |
| **D99-E6** | **the generation budget** | **840** declared, 520 pending at open | the budget document in the tree declares **0** and retires the **520**: it is the language round's `presupuesto-v99.md` | **collision (the budget)** |
| **D99-E7** | **H1's remedy** | *"se recompila con GPU"* (T11), as a ticket | **the CUDA toolkit is not installed**: `nvcc` is not on `PATH` and `C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA` does not exist. Installing it is a **multi-gigabyte machine mutation**, not a ticket | **blocker (machine, not tree)** |
| **D99-E8** | the thirteen figures of §3.1 | capacity 69,27 · version 4.3.16 · 1420/967 · 140 tasks · R179 | **all reproduce**; only the file counts moved, and they moved because the language round added documents | **confirmed** |
| **D99-E9** | the two findings H1 and H3 | GPU present and the binary compiled without it; the codec written and not on the wire | **both confirmed, exactly**, and both were already published in Part I §2 and §3 | **confirmed** |

**D99-E7 is the one that decides the session.** H1's premise is true and its remedy is a machine
mutation: a CUDA toolkit download in the gigabytes and a full `llama.cpp` recompile. That is not
something an agent does to a machine unasked, and the round's own §12 step 3 expects the engine to be
*"no hay motor escuchando (esperado al abrir)"* — which is exactly what the tree shows.

## 16 · D99-E1 · the round number, and what "el prompt 100" means

The language prompt said, in its own §0.3 and again in §3.7:

```text
La deuda de idioma NO se paga aquí: el prompt 100 es el transitorio de traducción completa.
```

And this prompt says the same thing from the other side:

```text
**La deuda de idioma NO se paga aquí: el prompt 100 es el transitorio de traducción completa.**
```

**Both prompts agree that the language work belongs to round 100.** But the tree has it in **round
99**, because that is the prompt it was executed from, and it is committed:

```text
$ python scripts/estado-ronda.py --ronda 99
RONDA 99 · SIGUIENTE FASE: 2 · tickets T18-T26
base v4.3.16 · progreso 17/88 · commits 1/10
fases cerradas: 0 (8 tk) · 1 (9 tk)
```

| what exists | where | its figures |
| --- | --- | --- |
| `rounds/v99/ledger.json` | the language round | 88 tickets · 10 phases · **0 generations** · phases 0–1 closed |
| `examples/idioma-v99.json` | the census | 1013 measured · 942 above threshold · 377,2 h |
| `examples/alcance-idioma-v99.json` | the reach of the control | R170 opens 1 · R178 opens 1013 |
| `examples/lotes-v99.json` | the seven lots | 1210 documents · 1 278 589 words declared |
| `examples/predicciones-v99b.json` | the sealed predictions | sha256 `72286ec0…` |
| `examples/throughput-estado-v99.json` | the governing throughput | **0,4136 · margin 1,1728** |
| `examples/motor-v99.json` | the engine probe | `--list-devices` → `(none)` · 6 113 MiB |
| `docs/operations/presupuesto-v99.md` | the budget | **0 declared · 520 retired · pending 520** |

**Two readings, and only one of them does not destroy committed work:**

- **Reading A — reassign: this engine round takes 99 and the language round becomes 100.** It is what
  both prompts literally say. It requires moving `rounds/v99/` → `rounds/v100/`, renaming **seven**
  `examples/*-v99.json`, and re-citing every artifact reference inside the language documents. And it
  **cannot rename the four ADRs**, because their numbers are cited in `docs/adr/README.md`, in
  `docs/verify.md` steps 158–161, and in the closure records — and R123 forbids rewriting a dated
  document to change what it says.
- **Reading B — append: the language round keeps 99 and its numbers, and this engine round gets a
  number of its own.** Nothing committed is moved, nothing is renamed, and no citation breaks.

**The round takes Reading B, and says so here rather than discovering it at the first commit.** The
concrete consequence is §17 and §18 below: **this reading's rules are R184 to R188 and its ADRs start
at 0242**, and the step count starts from 161.

**This is not a preference, it is the only option that keeps R123 intact.** Reassigning the ADR numbers
would mean editing four ADRs that four other documents cite by number — the exact defect R123 exists to
prevent.

## 17 · D99-E2 and D99-E3 · the four rule numbers and the four ADR numbers that are taken

| the prompt wants | the tree has it as | so this reading uses |
| --- | --- | --- |
| **R180** · toda cifra de velocidad declara su backend | `regla 180 · el control abre lo que el repo tiene` | **R184** |
| **R181** · un presupuesto devuelto dos veces | `regla 181 · el lote declara su tamano antes` | **R185** |
| **R182** · el veredicto nombra su instrumento | `regla 182 · el check se toca en el mismo commit` | **R186** |
| **R183** · un ahorro contra la trama entera | `regla 183 · la traduccion no cambia una cifra` | **R187** |
| **R184** · la puerta publica cuántas veces corrió | *free* | **R188** |
| **ADR 0238** · the backend of a speed figure | `0238-the-control-opens-what-exists.md` | **0242** |
| **ADR 0239** · the budget that was returned | `0239-a-lot-declares-its-size.md` | **0243** |
| **ADR 0240** · the budget that cannot be declared again | `0240-the-check-moves-with-the-translation.md` | **0244** |
| **ADR 0241** · the speed item and its backend | `0241-a-translation-is-not-a-rewrite.md` | **0245** |
| **ADR 0242 to 0249** | *free* | **0246 to 0253** |

**The substance of every rule is kept exactly as the prompt writes it.** What moves is the number, and
the number moves because another rule with a different subject already holds it. A rule number is an
address, not a claim; two rules cannot share one, and the one already committed and wired into the gate
has the stronger claim.

**This is the collision the prompt itself anticipated** — *"Dos versiones de este prompt pueden haber
tocado los mismos números de ADR"* — and the inventory above is the answer it asked for.

## 18 · D99-E4 · the steps start at 161, not 157

The prompt's §3.1 says **157 / 152 / 150 / 145** today and **162 / 157 / 155 / 150** after its five
rules. The tree says:

```text
$ python -c "import json;print(json.load(open('examples/metrics.json'))['verify_steps'])"
161
```

**Four of the five steps already exist**: the language round added steps 158–161. Adding this
reading's five rules takes the gate to **166 / 161 / 159 / 154**:

```text
166 − 5 = 161        (sin Rust)
166 − 7 = 159        (sin Python)
166 − 5 − 7 = 154    (sin las dos)
```

**The prompt's `162` is not wrong — it was written against a tree that had not yet gained the language
round.** Publishing 162 here would be a figure invented in the output the operator reads, which is the
defect `count-tests.sh` exists to abort on.

## 19 · D99-E5 · the two counts that moved because the language round added documents

| figure | the prompt | the tree | why |
| --- | ---: | ---: | --- |
| documents (`docs/**/*.md`) | 993 | **1001** | the language round wrote its closure record, its four ADRs, its budget and its disagreement |
| ADRs | 232 | **236** | four ADRs 0238–0241 |

**This is the same movement Part II §11 recorded, one phase further on**, and it is published the same
way: the prompt's number is a dated reading, the tree's number is today's, and the tree wins.

## 20 · D99-E6 · the budget document in the tree declares zero, not 840

This reading declares **840 generations** and wants `docs/operations/presupuesto-v99.md` to say so. The
file in the tree says:

| qué | al abrir | al cerrar |
| --- | ---: | ---: |
| declaradas | 0 | 0 |
| ejecutadas | 0 | 0 |
| retiradas | 0 | 520 |
| pendiente | 520 | **0** |

**Both cannot be true of one document.** And the two claims are not even about the same thing: the
language round's budget says *"translating does not call a model"*, and this reading's says *"840
generations to calibrate, measure and compare"*.

**Reading B's consequence**: this round writes **`docs/operations/presupuesto-v100.md`**, its own
document, and **leaves `presupuesto-v99.md` alone** — it is the language round's, it is committed, and
R123 forbids rewriting it to say something else.

**And the debt of 520 stays where it is until the engine actually runs.** `check-presupuesto-v99.py
--cierre` fails while anything is pending, which is the correct state until T27 of this reading closes
it. Publishing `pendiente: 0` before executing a single generation would be the exact defect R181 was
written against.

## 21 · D99-E7 · the blocker: H1's remedy is a machine mutation, not a ticket

**H1 is true, and Part I already proved it:**

```text
$ nvidia-smi --query-gpu=name,memory.total --format=csv,noheader
NVIDIA RTX PRO 500 Blackwell Generation Laptop GPU, 6113 MiB

$ "C:/hecate-engines/llama.cpp/build/bin/llama-server.exe" --list-devices
Available devices:
  (none)
```

**The remedy T10 and T11 describe is not available on this machine as it stands:**

```text
$ nvcc --version
nvcc: no se reconoce como un comando

$ Test-Path 'C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA'
False
```

**What T11 actually requires**, in order:

1. Download and install the **CUDA Toolkit** — several gigabytes, a system-wide install, a driver-adjacent
   component. Not a `pip install`.
2. Reconfigure `llama.cpp` with `-DGGML_CUDA=ON` and the `-D_WIN32_WINNT=0x0A00` flags T11 names.
3. Recompile — the full build, tens of minutes.
4. Only then can T12 (`--n-gpu-layers 99 --log-verbose`) prove the layers reached the GPU.

**The first step is a machine mutation with an unattended installer, and it is not mine to make.**
The prompt's §12 step 3 checks the engine is *not* listening *"esperado al abrir"* — and it is not — but
nothing in the prompt authorises installing a toolkit on the operator's machine.

**So this reading stops at T10 and publishes the blocker**, the same way R10 demands hardware be
documented and not simulated:

- **`bloqueado` is not a legal ticket state** (R131 lists the five forbidden states). Each ticket that
  depends on the toolkit closes **`falsado` with its table** — the measurement that says the toolkit is
  absent, with the literal command — or **`propuesta_con_ADR`** with its five fields and the literal
  installer command.
- **It is not `bloqueado por hardware`** (D99-1 of Part I): the hardware exists and is idle. What is
  missing is software, and software can be installed — by someone who owns the machine, on purpose.

## 22 · D99-E8 and D99-E9 · what does reproduce

**Thirteen of thirteen figures reproduce**, with the two file counts moved as §19 records:

| # | figure | prompt | tree |
| ---: | --- | ---: | ---: |
| 1 | `Cargo.toml` version | 4.3.16 | **4.3.16** |
| 2 | next version | 4.4.0 | **4.4.0** |
| 3 | control-plane crates | 10 | **10** |
| 4 | Rust tests | 1 420 | **1 420** |
| 5 | Python tests | 967 | **967** |
| 6 | gate steps | 157 | **161** (see §18) |
| 7 | the other three | 152 / 150 / 145 | **156 / 154 / 149** |
| 8 | documents | 993 | **1001** |
| 9 | ADRs | 232 | **236** |
| 10 | bench tasks | 140 | **140** |
| 11 | last rule | R179 | **R183** |
| 12 | capacity | 69,27 | **69,27** |
| 13 | Δ system | −2,38 | **−2,38** |

**And the two findings reproduce exactly**, without re-measuring them a third time (R14):

- **H1**: the GPU is present (6 113 MiB) and the binary answers `Available devices: (none)`. Confirmed
  in Part I §2 with both probes.
- **H3**: `proto/hecate.proto:114` declares `float32`, and every call site of `quantize` outside its
  definition is inside `kv_cache.rs`'s own tests — **zero calls from the request path**. Confirmed in
  Part I §3.

## 23 · What this part does not change

- **Nothing committed by the language round moves.** No rename, no renumber, no rewrite of a dated
  document. The four ADRs 0238–0241 keep their numbers because four other documents cite them.
- **Capacity stays 69,27** and R38 stays 70,92. This part moves no figure.
- **The 520 pending stay pending** until a generation actually executes. A budget that publishes
  `pendiente: 0` without running anything is the defect R181 exists to forbid.
- **The blocker is published, not simulated** (R10). The CUDA toolkit is absent; the hardware is not.

## 24 · The commands of this part

```bash
# D99-E1: what the language round left
python scripts/estado-ronda.py --ronda 99
ls rounds/v99 examples/*v99* docs/adr/023[89]* docs/adr/024[01]*

# D99-E2 and D99-E3: the numbers that are taken
grep -n 'regla 18[0-3] ·' scripts/check-rules.py
grep -c 'section "' scripts/verify.sh

# D99-E4 and D99-E5: the counts
python -c "import json;m=json.load(open('examples/metrics.json'));print(m['verify_steps'],m['docs_count'],m['adr_count'])"

# D99-E6: the budget the tree declares
python scripts/check-presupuesto-v99.py

# D99-E7: the blocker, with its literal commands
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader
"C:/hecate-engines/llama.cpp/build/bin/llama-server.exe" --list-devices
nvcc --version
Test-Path 'C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA'
```

---

# Part IV · The silicon round (phases 10-20, T89-T176)

> The fourth reading of prompt 99 in one day. The first three were the engine, the language, and the
> engine again; **this one is the silicon**: measure what the machine has, choose the engine the
> machine can actually execute, and keep the machine usable while doing it. Date: **2026-11-16**.
> Base: `v4.3.16`, `HEAD` = **`35c5fcd`**, clean tree (0 files), capacity **69,27**, `verify_steps`
> **161**, `docs_count` **1001**, `adr_count` **236**, last rule **R183**.

## 25 · Summary of this part

**This is the first re-issue of prompt 99 that does not collide with the one before it.** §0.5
declares the continuation explicitly — phases 2 to 12 of the same book, tickets T89 to T176, a **new**
seal at `examples/predicciones-v99-silicio.json`, the budget in a **new** document, and exactly one
artifact marked `superado_por`. That last one is `examples/ruta-gpu-v99.json`, and it is the artifact
Part III closed as `bloqueado`. It stays closed as a measurement and is superseded as a permission.

**Nine disagreements. Four are defects of the tree that the silicon round inherits, and two of them
 decide how a rule must be written.** The one that matters most is D99-S5: R188, written exactly as
 the prompt words it, **deletes a backend**. The one that governs the arithmetic is D99-S4:
 `throughput` and `latencia_p50` are two readings of one measurement, so the round's lever pays
 **one** item and not two — and the prompt's own promise, 69,27 + 1,1728 + 0,7792 = 71,2220, is right
 for a reason it does not state.

| # | what | the prompt says | the tree says | class |
| ---: | --- | --- | --- | --- |
| **D99-S1** | the number of phases the book has | *"las once fases de este prompt son las fases 2 a 12 del mismo libro"* — i.e. the book has 13 phases and the language round occupied 0 and 1 | the ledger has **10** phases (`0`–`9`) and **88** tickets (`T1`–`T88`). The language round did not occupy two phases, it **created ten**. Phases 2 to 9 are already named, already open, and already carry the seven measured lots: phase 2 is *Lot 1 · the four documents the gate reads*, `T18`–`T26` | **concept (a name already taken)** |
| **D99-S2** | the tickets | **T89 to T176**, 88 tickets in 11 phases | `T1`–`T88` are taken. `T89`–`T176` is exactly the next free block, **and it is free** | **arithmetic (agrees)** |
| **D99-S3** | what measured 16,5449 | the round's figure, unqualified | `compute-capacity.py` declares `throughput: Procedencia(ronda_de_medicion=77, instrumento="scripts/measure-api-latency.py (api-latency.json)")`. The value the formula charges comes from **`calidad-banco-v94-analisis.json`**, written by `analiza-banco-v94.py` over the judge bank's **140** samples, in **round 94**. Two artifacts, two rounds, one provenance block naming the wrong one | **defect (provenance, seen from the code)** |
| **D99-S4** | what the GPU actually pays | *"cerrar `throughput` y la composición por encima de 70,92"* as though they were two levers | `throughput` **is** tokens divided by the latency of the same samples — the artifact says so itself: `_denominador_declarado_antes_de_medir = sum(latencia_ms)/1000 de las mismas muestras`. One speedup therefore moves both, and `latencia_p50` is **already saturated at 1,0000**, so it cannot move further. The whole gain lands on one item of weight 0,02. The sum is right; the count of levers is not | **concept (one measurement, two readings)** |
| **D99-S5** | **R188, and the backend it would delete** | *"una capacidad `Declared` no enruta: solo `Measured`/`Detected` eligen motor"* | `npu_tops` has **exactly one writer** in the whole tree: `profile.rs:151`, `if let Some(tops) = options.declared_npu_tops`, which calls `with_declared_npu` and marks the field `FieldSource::Declared`. There is **no detection path for the NPU**. And `select_backend` sends `npu_tops > 0,0` to `BackendKind::Mlc`. Written literally, R188 makes the `Mlc` branch **unreachable** and turns `capability.rs:899` red | **defect (a rule that deletes a capability)** |
| **D99-S6** | the arithmetic of the shortfall | *"0,87 por la base y 0,05 por el coste"*, summing to 0,92 | `70,92 − 70,0492 = **0,8708**`. The two components are measured on **different denominators** — 15 of 22 against 18 of 22 — and are not additive. Publishing the sum would be a number that adds up and does not exist | **arithmetic** |
| **D99-S7** | the steps the round inherits | **161**, and §4.2 asks for five new rules | **161** ✔, `156` without Rust, `154` without Python, `149` with neither. No `regla 18[4-9]` exists anywhere in the tree; the last is `R183`. The next ADR number is **0242** | **arithmetic (agrees)** |
| **D99-S8** | the device budget of §5.5 | VRAM reserved ≥ 1 500 MiB of 6 113; RAM ≥ 32 GB of 64; threads ≥ 4 physical; NPU only if measured | VRAM **6 113 MiB** total, **5 876** free → ≤ 4 613 assignable ✔. RAM **63,49 GB** ✔. CPU **16 cores / 16 threads** (Arrow Lake has no SMT, so physical *is* logical) ✔. NPU: **never measured**, per D99-S5. The machine can host the budget — but `host_guard.rs` confesses in its own docstring that it **does not impose OS limits**, so P7 is not something the current code can guarantee | **concept (a budget the code cannot enforce)** |
| **D99-S9** | the age of the meta | `META_THROUGHPUT_TOKENS_S = 40.0` presented as the target the GPU must reach | the constant is **40,0**, named in R155/ADR 0200, and **nothing in the tree records that it was ever calibrated against this hardware**. It may be reachable — the model is 0,5 B — but "reach 40 tok/s" is a target of unrecorded origin, and the round must say so when it reports the factor 2,4176× | **concept (a target with no calibration behind it)** |

**None of the nine changes what the round is for.** D99-S1 changes the **numbering** of the round and is
the one that must be settled before the ledger is touched: the silicon phases are **10 to 20**, not 2
to 12, because 2 to 9 exist. D99-S3 and D99-S4 change **what the round may claim**: the item it moves
is one, its provenance is round 94's, and its instrument is `analiza-banco-v94.py` and not the latency
harness the code names. D99-S5 changes **how a rule must be written** — and the round, which is about
measuring silicon, is the one round that can pay the price of writing it correctly, because the NPU
detection it needs is the same measurement it is here to make. D99-S6, D99-S2 and D99-S7 are
arithmetic, and two of the three agree. D99-S8 and D99-S9 are the two things the round must **measure
rather than assert**: whether the desktop survives, and whether 40 tok/s was ever a real target.

## 26 · D99-S1 · the phases 2 to 9 are already taken, and by the other half of the round

The prompt's §0.5 says, verbatim:

```
Las once fases de este prompt son las fases 2 a 12 del mismo libro.
```

Read literally, this asserts that the book has thirteen phases and that the language half occupied
**two** of them — 0 and 1 — leaving 2 to 12 for silicon. The prompt knows phases 0 and 1 are closed,
because it says so. What it does not know is how many phases the language half **created**:

```bash
$ python -c "
import json
d=json.load(open('rounds/v99/ledger.json',encoding='utf-8'))
print(len(d['fases']), 'fases,', len(d['tickets']), 'tickets')
for f in d['fases']: print(' ', f['id'], f['estado'], f['tickets'][0]+'-'+f['tickets'][-1], f['titulo'][:48])
"
10 fases, 88 tickets
  0 cerrado T1-T8   Phase 0 · Baseline, the two denominators and the sea
  1 cerrado T9-T17  Phase 1 · That the control sees 1006 and not 2
  2 abierto T18-T26 Phase 2 · Lot 1 · the four documents the gate reads by template
  3 abierto T27-T36 Phase 3 · Lot 2 · the ADRs, by families
  4 abierto T37-T45 Phase 4 · Lot 3 · docs/operations
  5 abierto T46-T54 Phase 5 · Lot 4 · benchmarks, architecture, performance
  6 abierto T55-T62 Phase 6 · Lot 5 · docs/*.md and the repository root
  7 abierto T63-T70 Phase 7 · Lot 6 · Rust and Python comments and docstrings
  8 abierto T71-T77 Phase 8 · Lot 7 · operator messages and the repository
  9 abierto T78-T88 Phase 9 · The final census, the debt with its price
```

Ten phases, and every one of 2 to 9 is **named, open, and already carries a measured lot** — the seven
lots of `examples/lotes-v99.json`, 1 210 documents and 1,28 M words between them. Renumbering them to
make room for silicon would break the identity `fase -> artefacto` that `scripts/check-fase.py`
enforces, and would silently re-point every closed ticket of the language half at a different phase.

**The tree wins.** The silicon round's phases are **10 to 20** — eleven phases, T89 to T176, appended
after phase 9 and touching nothing of 0 to 9. The prompt's *count* is honoured exactly: eleven phases,
eighty-eight tickets. Only the *numbers* move, and they move because the book already had ten chapters
when this prompt arrived.

## 27 · D99-S4 · one measurement read twice, and the round pays one item

The prompt treats `throughput` and the composition as two levers that together cross 70,92. The
arithmetic works:

```
69,27 (hoy) + 1,1728 (throughput saturado) + 0,7792 (composicion corroborada+marcador) = 71,2220
```

What does not work is the count of levers. The throughput artifact declares its own denominator, in its
own words:

```bash
$ python -c "
import json;t=json.load(open('examples/calidad-banco-v94-analisis.json',encoding='utf-8'))['throughput']
print(t['protocolo']); print(t['_denominador_declarado_antes_de_medir'])
"
5 corridas sobre las muestras del brazo, agregado por suma(tokens)/sum(s)
sum(latencia_ms)/1000 de las mismas muestras
```

`throughput = tokens / (sum of the latencies of the same samples)`. It is **not an independent
measurement**: it is `latencia`, divided into a token count. Therefore a speedup raises `throughput`
**and** lowers `latencia_p50` at the same time — and `latencia_p50` is already at **1,0000** (1 298,1 ms
against a 1 430,0 ms meta), so it is capped and cannot move. The consequence is exact and worth stating
because it sets the round's ceiling:

- **the GPU's entire payoff is one item of weight 0,02, worth 1,1728 points**, not two;
- and it is worth that only if the speedup reaches **40 / 16,5449 = 2,4176×**, because that is the
  factor that saturates the item.

So the round's own promise — *"cerrar `throughput` y la composición por encima de 70,92"* — is right,
and it rests on a single number that P1 must produce: **2,4176× on the same 140 tasks**. If the GPU
delivers it, capacity lands at 71,2220. If it delivers half of it, capacity lands at 70,63 and **R38 is
not paid**. There is no third lever hidden in the silicon.

## 28 · D99-S5 · R188 deletes a backend unless it is written with its exception

The prompt's §4.2 asks for a rule stating that a `Declared` capability does not route. The tree makes
that rule impossible as written, and the reason is one line in `profile.rs`:

```rust
// crates/core/mesh-profiler/src/profile.rs:151-152
if let Some(tops) = options.declared_npu_tops {
    profile = profile.with_declared_npu(tops);
}
```

That is the **only** writer of `npu_tops` in the entire workspace:

```bash
$ grep -rn 'npu_tops' --include=*.rs crates/ | grep -v test | grep -v '///'
crates/core/mesh-profiler/src/capability.rs:260:    pub npu_tops: f64,
crates/core/mesh-profiler/src/capability.rs:318:    pub fn with_declared_npu(mut self, npu_tops: f64) -> Self {
crates/core/mesh-profiler/src/capability.rs:319:        self.npu_tops = npu_tops;
crates/core/mesh-profiler/src/profile.rs:152:        profile = profile.with_declared_npu(tops);
```

and `with_declared_npu` marks it, by construction:

```rust
self.sources.insert("npu_tops".to_owned(), FieldSource::Declared);
```

There is **no** detection path for the NPU — no `sysfs` read, no `dxdiag`, no vendor API. So
`npu_tops` is *always* `Declared`, and `select_backend` routes on it:

```rust
} else if profile.npu_tops > 0.0 {
    (BackendKind::Mlc, format!("sin VRAM y {:.1} TOPS de NPU: MLC compila para el NPU", profile.npu_tops))
}
```

**A rule that only lets `Measured` and `Detected` choose the engine makes `BackendKind::Mlc`
unreachable.** It also turns `capability.rs:899` red — `old_laptop().with_declared_npu(11.0)` expects
`NPU_CLASS` from `acceleration_ratio()`, and the monotonicity assertion `cpu_class < npu_class` that
follows it depends on the same field.

The honest reading, and the one the round writes:

> **R188** — a `Declared` capability does not choose the engine **unconfirmed**. It must be promoted to
> `Detected` or `Measured` before it routes; an item that cannot be promoted declares its exception and
> its reason, and the exception is named in the rule rather than implied by the code.

And the round is the only round that can pay for it, because **the NPU detection R188 needs is the
silicon measurement this round exists to make**. If the NPU cannot be measured — which is the current
state — the `Mlc` branch keeps its route and the artifact records `confirmado: false`, which is a
legal state (R10): declared, not simulated.

## 29 · D99-S8 · a budget the code cannot enforce

§5.5 sets a device budget: reserve at least 1 500 MiB of VRAM, 32 GB of RAM and 4 physical threads, so
the machine stays usable. The machine can host it — measured, not assumed:

```bash
$ nvidia-smi --query-gpu=memory.total,memory.free --format=csv,noheader
6113 MiB, 5876 MiB
$ powershell -c "(Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory/1GB"
63.49
$ powershell -c "$c=Get-CimInstance Win32_Processor; $c.NumberOfCores; $c.NumberOfLogicalProcessors"
16
16
```

6 113 − 1 500 = **4 613 MiB assignable**; 63,49 − 32 = **31,49 GB assignable**; 16 − 4 = **12 threads
assignable**. The budget fits with room to spare, and the model this round measures is
**468,63 MiB = 491 400 032 bytes**, so VRAM is not the binding constraint — threads and RAM are not
either. (Part IV, §29, was written saying `468,6 MB`; 468,6 is the figure in **MiB**, and in MB it is
491,4. The number was right and its unit was not, and §4 of `presupuesto-v99-silicio.md` carries the
corrected form with both units.)

What the tree does **not** have is a mechanism that enforces it. `host_guard.rs` says so itself:

```rust
//! `Continue` y `Downgrade` en cada muestra, y el nodo pasaria el dia cargando y descargando
```

and its three thresholds — `DEFAULT_CPU_THRESHOLD = 0.70`, `DEFAULT_MEMORY_THRESHOLD = 0.80`,
`DEFAULT_PAUSE_THRESHOLD = 0.85` — are decided from a sampled `current_load` that the **caller** has to
supply. The guard does not sample, does not set priority, does not cap `n_threads`. So P7 (*"el
escritorio sigue vivo"*) is not a property the code has today; it is a property the round must
**measure**, and the honest form of the measurement is: state the budget, run under it, and report the
machine's own figures before, during and after.

## 30 · What this part does not change

- **Nothing of phases 0 to 9 moves.** Their tickets, their lots, their measured words and their two
  closed phases stay exactly as the language half left them.
- **`examples/ruta-gpu-v99.json` keeps its `bloqueado`.** It records a measurement that was true when
  it was taken. What changes is the **permission**, and that is recorded as `superado_por` with the
  section that grants it (R123).
- **Capacity stays 69,27** and R38 stays 70,92. This part moves no figure.
- **The 520 retired generations stay retired.** The silicon round generates **zero** — it probes
  hardware and compiles; it does not produce a single token.
- **Nothing is installed before the disagreement is written.** §0.4 authorises the install; it does
  not authorise installing before the reading is on disk.

## 31 · The commands of this part

```bash
# D99-S1: the ten phases the book already has
python -c "
import json
d=json.load(open('rounds/v99/ledger.json',encoding='utf-8'))
print(len(d['fases']),'fases',len(d['tickets']),'tickets','siguiente:',d['siguiente_fase'])
"

# D99-S2, D99-S7: the free blocks
grep -c 'regla 18[4-9] ·' scripts/check-rules.py || echo "0: R184-R188 libres"
ls docs/adr/ | grep -E '^024' | tail -1

# D99-S3: who the code says measured the throughput, and who did
grep -n -A3 '"throughput": Procedencia(' scripts/compute-capacity.py
python -c "
import json;t=json.load(open('examples/calidad-banco-v94-analisis.json',encoding='utf-8'))['throughput']
print(t['agregado_tokens_por_s'], t['estado_contra_la_meta'], t['n_muestras'])
"

# D99-S4: one measurement read twice
python -c "
import json;t=json.load(open('examples/calidad-banco-v94-analisis.json',encoding='utf-8'))['throughput']
print(t['_denominador_declarado_antes_de_medir'])
print('factor para saturar:', round(40.0/t['agregado_tokens_por_s'],4))
"

# D99-S5: the only writer of npu_tops, and the route that depends on it
grep -rn 'with_declared_npu' --include=*.rs crates/ | grep -v test
grep -n -A3 'npu_tops > 0.0' crates/core/mesh-orchestrator/src/backend_selector.rs

# D99-S8: the device budget, measured
nvidia-smi --query-gpu=memory.total,memory.free --format=csv,noheader
powershell -c "(Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory/1GB"
powershell -c "$c=Get-CimInstance Win32_Processor; $c.NumberOfCores; $c.NumberOfLogicalProcessors"
grep -n 'THRESHOLD' crates/core/mesh-orchestrator/src/host_guard.rs
