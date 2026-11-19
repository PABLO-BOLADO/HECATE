<!-- R216 · the gate reads this block. The keys are not translated (R170.2): a translated search
     string does not turn a step red, it leaves the step blind. -->
<!-- estado
version = 4.3.20
capacidad = 70.43
puerta = 197/192/190/185
ultima_regla = R217
ejes_retirados = cobertura_coste, coherencia, versatilidad
-->

# Instructions for agents · HECATE

> It lives inside the repository for the same reason as [ADR 0040](../docs/adr/0040-non-negotiable-rules.md):
> an instruction that only exists in an external prompt is invisible to a new agent.
> **R216 makes this the only document whose figures a gate checks against the tree.**

## State in five lines

1. Version **`4.3.20`** in `Cargo.toml`; 10 crates. Rust + Tokio is the control plane, Python +
   PyTorch the data plane, Protobuf the contract.
2. Capacity **`70.43 %`**. R38's base is 68,92, its target **70,92**, so **0,49 is missing**. Round
   103 moved it by **−0,0128 `puntos_de_capacidad`** and published the drop: a retired judge stopped
   being charged (R214, ADR 0266).
3. **The tissue's superiority is a theorem, not a hypothesis** (R82): sum + interstice. What is
   measured is **how much it shows** in four axes, each with its **declared resolution** (R126).
   Today: capability 0,5000 (**not measurable**: 11 of the 83 that `n = 140` demands) · coverage
   0,6714 · coherence **retired by its own control** · versatility **retired** (ADR 0257).
4. **Σ resolutions = 1,79 < 2,00 = R38.** One minimum step per axis **does not pay a minor**. The
   named item to reach 70,92 is **`tareas_compuestas_resueltas`** (margin +3,89; today 0,029;
   condition `0,029 → 0,53`) and it is **not** blocked by hardware.
5. **Hardware is blocked at 0 %**: ARM64 has never been compiled, the Docker lab does not run, and
   there is no second machine. `nodos_fisicos` publishes **1 of 3**, and until round 103 it counted
   *documents*, not machines (R215, ADR 0268).

## The gate, and how it is paid

**`bash scripts/verify.sh`**, **197 steps**, local: **197 / 192 / 190 / 185** (the last three omit Rust, Python, and both: −5, −7 and −5−7). **The four figures travel together**: adding a step
without renumbering all four is an invented figure in the output the operator reads. The fourth is
**derived**: `197 − 5 − 7 = 185`, and `count-tests.sh` aborts if `STEP_TOTAL` disagrees with the
`section` calls, so the subtraction is no longer written by hand anywhere the gate reads.

From round 88 the process changed **cadence**, not content (R127, ADR 0158): one commit per ticket,
`preflight.sh` before every commit (< 90 s), **one push per phase**, and the gate verifies **the
commit**, not the moving tree (R122). `HECATE_FAST=1` is legitimate locally and **`verify.sh` aborts
if it runs with `VERIFY_HOOK=1`**: the step it skips is always the one that was needed.

## The four axes, with their verdict

| axis | state | enters | verdict |
| --- | ---: | --- | --- |
| capability | 0,5000 | **yes**, declared in its artifact | `not measurable` — 11 of 83 required |
| coverage | 0,6714 | no | retired by its control |
| coherence | 0,3750 | no | retired (ADR 0149) |
| versatility | 0,0000 | no | `fragile`; retired (ADR 0257) |

**No axis enters by omission** (R212): an artifact that does not declare `entra_en_la_formula`
contributes **0** and turns step 192 red naming the file.

## What round 103 changed, in three facts

1. **The formula now reads the round from the tree.** `RONDA_ACTUAL = 94` is gone; the round comes
   from `examples/ronda-vigente.json`, written by a declared generator (ADR 0265). All 25 items now
   read `stale`, because the previous reading measured against a stopped clock.
2. **A figure is charged with the current instrument or not charged** (R214). `calibration` and
   `robustness_in_hard` read the round-102 remeasurement with its interval and its verdict;
   **`no_separable` is a verdict, not a zero**.
3. **The machine item counts machines** (R215): the tuple `(hostname, machine)` of a real
   `uname -a`. Copying the line into a second file no longer raises the score.

## What 103-bis proved, and what is therefore not re-measured

1. The three MoE do not reach the ceiling: 59 / 53 / 52 / 42 of 140.
2. Different architectures, the same answers: two pairs above 0,80 overlap.
3. The order by diversity, as written, **loses**: B − A = −9, interval [−16, −3]. `artifact`.
4. The two-cell ceiling is justified by this pool's own curve: 59, 61, 59, 54, 54, 59.
5. A green test without the real judge is not green: 1468/1 became 1466/3.

The seal `e39bd03d…f2b04` is not touched; verdicts live in
`examples/predicciones-v103bis-resultado.json`.

## The nine open items, and who owns each

From [`traspaso-p104.md`](../docs/operations/traspaso-p104.md); this round **inherits, distributes
and does not consume** them:

| # | item | owner |
| ---: | --- | --- |
| 1 | an order by diversity that does not start from the weakest cell | 104 |
| 2 | smoke of the segmentation cell (`sam2-hiera-tiny`) | 104 |
| 3 | smoke of the action cell (`openvla-7b`) | holder |
| 4 | smoke of the concept cell (`sonar-lcm`) | 104 |
| 5 | the remote cell (`MiniMax-M3.1-Flash`) | holder |
| 6 | the vision-language cell (`qwen2.5-vl-3b`) | 104 |
| 7 | which experts a task activates | 104 |
| 8 | the ablation of experts, 96 generations apart | holder |
| 9 | whether the confidence contract is collectable (3,00) | 104 |

## The lessons that have cost the most

- **An instrument without a declared resolution does not measure.** Ten identical runs give `ttft`
  **226,15 ms** with a **13,45 %** range: the minimum detectable Δ is **30,4 ms** (ADR 0097).
- **A number that rises when the bank changes is not a number that rises.** Compare **on the
  intersection**, and declare the denominator in the ADR **before** measuring.
- **A bank built knowing the answer finds the answer.** The seven banks were supersets of one
  another (`40 ⊆ 61 ⊆ 76`). The bank is sealed **before** measuring or it is not blind (R72).
- **A control that exists and does not govern is not a control.** Round 87 found three in one week,
  and all three left the figure **high**.
- **A harness that breaks nothing is indistinguishable from a check that checks nothing.** Round
  103's step 195 was green on the defect it targets until its fixture was real (ADR 0268).

## What to read before touching anything

- `docs/vision.md` — what this is, what it is not, what `v4.0` and `v5.0` demand.
- `docs/operations/real-progress.md` — the canonical figure, a source per row.
- `docs/adr/0040-non-negotiable-rules.md` — the rules, their reason, their command.
- `docs/verify.md` — the 197 steps and what each one checks.
- `docs/operations/resolucion-ejes-v88.md` — how much one step of each axis moves, why Σ < 2,00.
- `docs/operations/maquinas-v103.md` — what a second machine buys, and who owns it.

## The rules, one per line

R1 · **Zero stubs.** No `todo!()`, no `unimplemented!()`, no green that compares with nothing.
R2 · **Zero cloud CI.** `scripts/verify.sh` is the only gate.
R3 · **Interleaved A/B.** Both variants in the same session; never one session per variant.
R4 · **One atomic commit per ticket**, with an explicit pathspec.
R5 · **Clean tree before coding.** Empty `git status --porcelain`.
R6 · **The NCM is not touched as a compressor**; new uses are an entropy model.
R7 · **The organism is the product, not the orchestrator.** No new router.
R8 · **Activation, not shipment.** A ticket counts if it changes the binary's answer.
R9 · **A flaky test is fixed, not marked.** Median or relative threshold; never `skip`.
R10 · **Blocked hardware is documented, not simulated.**
R11 · **The real percentage is recomputed with evidence**; a drop is published.
R12 · **Falsifiable hypothesis before coding**, predictions written in the baseline.
R14 · **A falsation is not re-measured** without reopening its ADR.
R25 · **At most fifteen open items**, each with owner, date and closing criterion.
R26 · **A ticket with no owner does not exist.**
R27 · **What is abandoned is documented with an ADR**, it does not vanish.
R28 · **The release ships with the backlog managed**, not with one path fulfilled.
R29 · **Zero orphans**: every ticket has a shell command that backs it.
R38 · **Capacity ≥ +2,00 or no minor.** Base 68,92; target 70,92.
R51 · **Every ticket closes** `closed`, `falsified` with a table, or `proposal_with_ADR`.
R72 · **Blind construction is demonstrated, not declared.** The seal precedes measuring.
R73 · **Power is computed before concluding.** `P(X ≥ 5)`, not `1 − (1 − p₀)ᴺ`.
R75 · **Either `real effect`, or `fragile`, or `artifact`.** No fourth verdict.
R78 · **Tissue intelligence is measured in four axes**, not one.
R82 · **Superiority is by construction**; the global `artifact` verdict is forbidden.
R83 · **The bus wired in `ingress` or it does not count.**
R106 · **Only ablation validates composition.** Shuffling order or task does not.
R109 · **`git push` is the gate.** Never run `verify.sh` by hand *and* push.
R110 · **`EXIT=0` only counts with the last step green.** The log ends at `[N/N]`.
R116 · **Composable banks**: ≥3 pieces, none alone solves the task, sealed before measuring.
R117 · **The pieces come from the bank**, never from a heuristic over the statement.
R121 · **An axis adds only if its control allows it.** A retired weight is not redistributed.
R122 · **The gate runs on the commit**, not on the moving working tree.
R123 · **One concept, one figure.** A superseded artifact is marked and stops being read.
R124 · **The generation budget is declared and executed**, or it is a `proposal_with_ADR`.
R125 · **A human label is not set by the system.**
R126 · **Every axis declares its resolution**; nothing is asserted below it.
R127 · **Preflight per commit, push per phase.** `HECATE_FAST` forbidden in the push.
R168 · **A margin is published with its unit**: `margen_puntos` or `margen_estado`.
R169 · **A product change is measured against the ablation**, and its verdict names the mechanism.
R170 · **The repo is published in English, and translating changes no figure.**
R171 · **The release condition and the purchase condition are two**, published together.
R172 · **A composition cannot lose what its cells already get right.**
R173 · **The pool declares which models it is**, and its ceiling travels alongside.
R174 · **A software path closes with a date and a criterion**, with its four fields.
R175 · **A cell that contributes nothing is not fired**, and its non-contribution is measured.
R176 · **A cost is published with the scope of its application**, numerator and denominator.
R177 · **No working document lives outside the repo**; commit messages go to `%TEMP%`.
R178 · **Language is measured by what is written**, not by accents.
R179 · **Retiring a category does not raise coverage.**
R180–R210 · **read from the register**, not paraphrased here (§4 of the round says the same: a
paraphrased rule is an invented rule). `python scripts/check-rules.py --solo-<name>` names each.
R211 · **The instrument's round is read from the tree**, not from a constant.
R212 · **No axis enters the formula by omission.**
R213 · **An axis retired by its control is retired in the artifact too.**
R214 · **A figure is charged with the current instrument or not charged.**
R215 · **The machine item counts machines, not documents.**
R216 · **The document a new agent reads is checked against the tree.**
R217 · **A superseded artifact without a written reason is red.**

Every one of them has its check in `scripts/check-rules.py`, which is step 23 of `verify.sh`.

## The lesson of prompt 62, still in force

**The bar is in the code, not in the documents.** Prompt 61 shipped four capabilities and the
papers said «4/4 shipped»; only one was on the request path. The difference between a module that
exists and one that activates is one line in `crates/core/hecate-node/src/ingress.rs`, and it is
measured: **+10,68 points, −51,3 % tokens**. The question to ask before writing any code:

> Does this change what the binary answers, and which number moves?

If the answer is «none», the ticket closes by **falsifying the hypothesis with a measurement**.

## How the work is checked

```bash
bash scripts/preflight.sh                 # < 90 s, before every commit (R127)
git commit -F /c/tmp/msg.txt -- <paths>   # atomic, explicit pathspec, never git add -A
bash scripts/check-fase.py <phase>        # every ticket of the phase has its artifact
git push                                  # the push IS the gate (R109); one per phase
```

And the figure cascade **after the last `.md`**, in this exact order:

```bash
git add -A
bash scripts/count-tests.sh            # recomputes examples/metrics.json
python scripts/build-corpus-split.py   # NCM corpus split
python scripts/sync_metrics.py         # propagates figures to the documentation
python scripts/check_metrics.py
```

Details that cost an hour when discovered halfway:

- **`CARGO_TARGET_DIR`** points outside the repository. Without it the tree fills with artifacts.
- **A worktree inherits neither the `.venv` nor `target` junctions**: pass `PYTHON=<real venv>`.
- **Line endings are not content.** `.gitattributes` forces LF in the blob; the disk may hold CRLF.
- **PowerShell breaks heredocs** when a line starts with spaces: write a temporary `.py` file.
- **`jq` is not installed**: use `.venv/Scripts/python.exe -c`.
- **Editing is forbidden while the gate runs** (R93/R122): a 60-minute run is lost whole.

## What is not done

- **A hole is not filled with a number.** `medido: false` is a legal state; repeating it three
  rounds with the same excuse is not (R124).
- **No threshold moves.** R38 at +2,00 · per-category gain ≥3 with ≥+6 · correct at 0,70.
- **A dated document is not rewritten** (R123): the new version goes alongside.
- **The gate is not weakened to go faster** (R127).
- **A release is not tagged without running `verify.sh` again.**