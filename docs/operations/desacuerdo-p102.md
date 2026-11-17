# Round 102 · the disagreement between the brief and the tree

**Written before the first commit of the round, as T2 asks.** Every row is a figure the brief states,
the figure the tree returns, and the command that produced it. Where the two disagree **the tree
wins** (R177), and the divergence is published here instead of being silently corrected in the brief.

**Ten divergences. Three are arithmetic, six are conceptual and one is a branch the brief never
names.** None of them moves the capacity: all thirteen figures of the baseline reproduce.

## 1 · The baseline, reproduced one by one (T1)

| # | figure | brief | tree | command |
| ---: | --- | ---: | ---: | --- |
| 1 | version in `Cargo.toml` | 4.3.18 | **4.3.18** | `examples/metrics.json` → `version` |
| 2 | next version | 4.4.0 | **4.4.0** | idem → `next_version` |
| 3 | control-plane crates | 10 | **10** | idem → `control_plane_crates` |
| 4 | Rust tests | 1432 (1426 + 6) | **1432 / 1426 / 6** | idem → `rust_tests`, `rust_tests_run_default`, `rust_tests_ignored` |
| 5 | Python tests | 967 | **967** | idem → `python_tests` |
| 6 | gate steps | 176 | **176** | idem → `verify_steps` |
| 7 | the other three numbers | 171 / 169 / 164 | **171 / 169 / 164** | `171` is published; `169 = 176 − 7` and `164 = 176 − 5 − 7` are **derived** by `verify.sh:199-204` |
| 8 | documents | 1050 | **1051** | idem → `docs_count` · **see D-01** |
| 9 | ADRs | 251 | **251** | idem → `adr_count` |
| 10 | quality-bench tasks | 140 | **140** | idem → `quality_bench_tasks` |
| 11 | last rule · next ADR | R198 · — | **R198 · 0261** | `grep -oE 'regla 19[0-9]' scripts/check-rules.py` · `ls docs/adr/0*.md` |
| 12 | capacity | 70.44 | **70.44** | `scripts/compute-capacity.py --json` |
| 13 | system delta | −1.21 | **−1.21** | `scripts/check-capacity-delta.py --json` |

**Twelve of thirteen reproduce exactly.** The thirteenth is D-01, and its cause is this round's own
act, not a defect.

**The gate arithmetic, executed (R133):**

$$\text{falta para R38} = 70{,}92 - 70{,}44 = \mathbf{0{,}48}$$

$$\text{techo cobrable} = 29{,}56 - 4{,}00 - 3{,}00 - 2{,}00 = \mathbf{20{,}56}$$

$$\text{margin of the two with a retired judge} = 1{,}3196 + 1{,}8980 = \mathbf{3{,}2176}$$

The three execute to the brief's own numbers. `scripts/check-capacity-delta.py --json` returns
`delta_sistema: -1.21`, `delta_definicion: 6.91`, `linea_base: v4.1.0`, `cumple: false`.

## 2 · The ten divergences

### D-01 · `docs_count` is 1051, not 1050 — and this round caused it

| | |
| --- | --- |
| **brief** | 1050 |
| **tree** | **1051** |
| **class** | count |
| **command** | `examples/metrics.json` → `docs_count`, after `bash scripts/count-tests.sh` |
| **cause** | T12 added `docs/operations/integracion-p102.md`. The brief's §2.3 predicted exactly this: *"the only figure that can have changed between round 101's close and this opening is `docs_count`"* |
| **verdict** | **not a defect.** The count is right; the brief was written before the act. Published so the next reader does not think a document went missing |

**1051 is the value at the moment T1 ran.** Phase 0 then adds three more documents — this one,
`docs/operations/fase-0-closures-v102.md` and `docs/operations/cadencia-v102.md` — so `docs_count`
closes the phase at **1054**. The row is left at the figure that was measured, with this note, rather
than rewritten to match a later state: a snapshot that follows the tree is not a snapshot.

| moment | `docs_count` | what added it |
| --- | ---: | --- |
| round 101's close | 1050 | — |
| T12, `integracion-p102.md` | **1051** | the branch state, published |
| T2, `desacuerdo-p102.md` | 1052 | this document |
| T7, `fase-0-closures-v102.md` | 1053 | the phase act |
| the cadence document | **1054** | `cadencia-v102.md`, which R128 reads |

### D-02 · the unpublished count was 19 at the open and is 21 at the close of T13

| | |
| --- | --- |
| **brief** | 19 commits unpublished |
| **tree** | **19** at the open (`6ee57a6..9e29d42`), **21** after this round's `c8bd5f4` and `06ea194` |
| **class** | count |
| **command** | `git rev-list --count 6ee57a6..9e29d42` → `19`; `git rev-list --count 6ee57a6..HEAD` → `21` |
| **cause** | the brief's 19 is round 100 + round 101. This round added two commits before its own push |
| **verdict** | **both figures are right, at different moments.** The publishable one is 21 |

### D-03 · `robustez_en_dificil` is 0,5255, not 0,5254

| | |
| --- | --- |
| **brief** | state **0,5254** (§3.2, and the closing block) |
| **tree** | state **0,5255**, `aporta 0,02102`, `margen 1,898` |
| **class** | count |
| **command** | `scripts/compute-capacity.py --json` → the `robustez_en_dificil` entry |
| **cause** | `examples/intelligence-scaling.json`'s point `n = 3` publishes `robustez: 0.5255`. The brief rounded down to 0,5254 and the artefact never said 0,5254 |
| **verdict** | **the tree wins.** 0,5255 is the figure. The margin (1,898) and the contribution (0,02102) are identical either way, so **the capacity does not move**: this is a digit in a table, not a measurement |

### D-04 · the budget's declared total is 1 060, not 1 040 — and there is no `margen` block

| | |
| --- | --- |
| **brief** | total **1 040**: A/B 560 + concurrencia 280 + tokens 140 + **margen 60** |
| **tree** | total **1 060**: 560 + 280 + 140 + **40 + 40** |
| **class** | arithmetic |
| **command** | `sum(b['declaradas'] for b in examples/presupuesto-v101.json['bloques'])` → `1060` |
| **cause** | the brief's table omits the two blocks **round 101 declared for itself** (40 + 40) and invents a `margen` block of 60 that exists in no artefact |
| **verdict** | **the tree wins.** 1 060 is the declared total, and `1 060 − 40 spent − 940 returned = 80 pending`, which is the pending the brief itself quotes. The brief's own arithmetic (`1 040 − 40 − 940 = 60`) does **not** give 80, which is the tell |

### D-05 · the 80 pending are **not** concurrency and `tokens_por_tarea`

| | |
| --- | --- |
| **brief** | §3.5 and §9: the 80 are *"concurrencia (40)"* and *"`tokens_por_tarea` (40)"* |
| **tree** | both of those closed at **pending 0**. The 80 are **`el especialista nuevo en los dos bancos`** (40) and **`la repeticion de la curva de concurrencia`** (40) |
| **class** | concept |
| **command** | `jq`-equivalent with `.venv/Scripts/python.exe`: the blocks with `pendiente > 0` |
| **cause** | the concurrency block declares `gastadas 40 · devueltas 240 · pendiente 0`; `tokens_por_tarea` declares `devueltas 140 · pendiente 0`. Neither is pending |
| **verdict** | **the tree wins, and this one matters.** Returning the two blocks the brief names would be returning blocks that were **already returned** — which is a block not executed under another name, the exact defect round 100 found in its own table |

### D-06 · the repetition block was already executed, and its own note contradicts its fields

| | |
| --- | --- |
| **brief** | *"`la repeticion de la curva de concurrencia`"*, 40 pending |
| **tree** | `gastadas: 0`, `pendiente: 40`, and its `nota` says *"sus 40 … se gastan"* — while `examples/concurrencia-v101.json` publishes `estabilidad_entre_corridas.corridas: 3` |
| **class** | concept |
| **command** | `examples/concurrencia-v101.json` → `estabilidad_entre_corridas.corridas` |
| **cause** | round 101 ran the repetition inside the concurrency block's 40 and never marked this block spent. **The fields and the note describe two different states** |
| **verdict** | **the block is returned, not spent.** Its purpose is discharged by an artefact that already exists. The contradiction is published rather than repaired, because round 101's ledger is closed and R123 forbids rewriting it |

### D-07 · `versatilidad` still reads `entra_en_la_formula: true`, and no reader opens the file that says `false`

| | |
| --- | --- |
| **brief** | R121 retired the axis: `entra_en_la_formula: false` |
| **tree** | the formula publishes `entra_en_la_formula: true`, `peso 0.02`, `estado 0.0`, `superados: []` |
| **class** | concept |
| **command** | `scripts/compute-capacity.py --json` → the `ejes` block; and `grep -n 'eje-versatilidad' scripts/compute-capacity.py` |
| **cause** | ADR 0257 wrote the decision into **`examples/versatilidad-v101.json`** (`entra_en_la_formula: false`). **No formula reader opens that file.** The registry is a literal at `compute-capacity.py:881` — `"versatilidad": "eje-versatilidad-v87.json"` — and `scripts/techos-v101.py:94` sets `CONTROL = EJ / "eje-versatilidad-v87.json"`, whose own field says `true`. The v87 artefact was never marked `superado_por` (R123), unlike `cobertura_coste`, which has its `superados` block |
| **verdict** | **a real defect, and a control that cannot see it.** `check-rules.py:10197` is only red when `entra_en_la_formula is True` **and** `margen_cobrado is True`; `versatilidad-v101.json` has `margen_cobrado: None`. And R196's `_control_degenerado()` reads `versatilidad-v101.json` — the file the formula ignores. **Green on the wrong file** |
| **what it costs** | **the capacity does not move** (`0,0 × 0,02 = 0` under either flag). What moves is the ceiling: the formula publishes **22,56** while ADR 0257 says **20,56**. T47 and T48 own the repair, and the brief's H2 is therefore **right in the ADR and unreachable from the tree** until it is wired |

### D-08 · a branch the brief never names

| | |
| --- | --- |
| **brief** | `codebis-101` (`ac16c18`), 16 tests |
| **tree** | `codebis-101` at `ac16c18` **and** `codebis-101-referencia` at `ed2410b`, four commits further back |
| **class** | concept |
| **command** | `git branch -a --list '*codebis*'` · `git log --oneline 9e29d42..codebis-101` |
| **cause** | the 16 tests live in the eight commits over `9e29d42`. `ed2410b` is the head of a second branch, *"the closing — seven verdicts, 34 tickets, eight decisions to number"* |
| **verdict** | **published so the merge owner does not find it late.** Neither branch is merged (R202); the count of 16 is counted over `9e29d42..codebis-101` and does not include the reference branch |

### D-09 · the artefacts P3 and P4 name do not exist

| | |
| --- | --- |
| **brief** | P3 measured by `examples/calibracion-v102.json`; P4 by `examples/fiabilidad-v102.json`; T15–T22 run `scripts/fiabilidad-v102.py` |
| **tree** | **`examples/retirados-v102.json`**, written by `scripts/retirados-v102.py` |
| **class** | concept |
| **command** | `ls examples/retirados-v102.json scripts/retirados-v102.py` |
| **cause** | one instrument covers T15 to T22 in a single run, which is what R152 asks for — *the items of the contract are re-measured together* |
| **verdict** | **the tree wins and it is declared.** The seal (P3, P4) cites `examples/retirados-v102.json` as the artefact that decides them. Splitting one measurement across three files would have been a naming comfort, not a measurement |

### D-10 · a figure the brief states that only exists in one place

| | |
| --- | --- |
| **brief** | §3.4: *"notas del banco: media 0,5082"* |
| **tree** | **0,5082** — confirmed, and it is the `estado` of `calidad_del_banco` (`aporta 0,020328`, `peso 0,04`) |
| **class** | count |
| **command** | `scripts/compute-capacity.py --json` → `calidad_del_banco` |
| **cause** | — |
| **verdict** | **reproduces.** Recorded because the percentile the brief claims for `UMBRAL_REVISION = 0.7` against a mean of 0,5082 is **92 %**, and that percentile is computed in T29 against the note distribution, not asserted here |

## 3 · The five open handover items, reproduced (T3)

`docs/operations/traspaso-p102.md` closed round 101 with **five open items**, each with an owner, a
date and a closing criterion (R25, R26, R174). All five are reproduced here, because a handover that
is quoted but never opened is a handover nobody has read.

| # | item | owner | date | criterion | what round 102 did with it |
| ---: | --- | --- | --- | --- | --- |
| 1 | carry the confidence into the contract (`exp(mean logprob)` → `CompletionResponse`) | round 102 | ronda 102 | two different answers publish different `confianza`; an answer without `logprobs` publishes `None`, never 0,5 | **untouched**: it needs `crates/`, which §11.8 of the brief reserves to the 102-BIS. Stays open, owner unchanged |
| 2 | re-measure `calibracion`'s ECE with the live judge and an isotonic fit on the 840 rows | round 102 | ronda 102 | the ECE is published with its fit sample and a holdout | **measured** in `examples/retirados-v102.json`: ECE holdout **0,3928**, so **P3 is falsified** and the item is **not** rewired |
| 3 | the second machine: a `uname -a` pasted by the owner from a real machine | **the holder** | ronda 102 | the line makes `nodos_fisicos` count 2 of 3 | **stays with the holder**, not the agent. A route that needs a machine cannot be closed by measuring a file |
| 4 | close D3 and D4 before connecting: the peer scheme from configuration, and a protocol version | round 102 | ronda 102 | `esquema_de_par()` reads the node's TLS setting; a node rejects a peer whose version is not its own | **untouched**: `crates/`. Round 101 closed D1 and D2 (ADR 0260); D3 and D4 remain |
| 5 | a rule over an AUC artefact | round 102 | ronda 102 | `check-rules.py` demands the interval, the positive rate and the threshold declared before measuring for any artefact publishing an `auc` | **written as R201** in this round's phase 3, with its red demonstrated |

**Two of the five are closed or measured, three stay open with the same owner and the same date.**
Item 3 is the one the brief's §7 already marks as **the holder's**, and it is not the agent's to
close: it is the only row of the five that no measurement can discharge.

## 4 · What this document does not do

- It does **not** correct the brief. The brief is a document of its round; the tree is the truth.
- It does **not** rewrite round 101's ledger or its acts (R123).
- It does **not** move the capacity or the ceiling. D-07 is the only row with a numeric consequence,
  and its consequence is on the **ceiling** (22,56 published against 20,56 decided), not on the
  capacity.
- It does **not** claim the divergences are all defects. **Seven are the brief being older than the
  tree; three are defects in what round 101 wrote to disk** (D-04, D-05, D-06) **and one is a control
  that cannot see the file it should read** (D-07).
