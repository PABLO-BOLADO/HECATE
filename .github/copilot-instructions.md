<!-- R216 · the gate reads this block. The keys are not translated (R170.2): a translated search
     string does not turn a step red, it leaves the step blind. -->
<!-- estado
version = 4.22.0
capacidad = 15.62
puerta = 197/192/190/185
ultima_regla = R217
ejes_retirados = cobertura_coste, coherencia, versatilidad
-->

# Instructions for agents · HECATE

> Read this before anything else. It was rewritten on 2026-11-19 after an audit
> ([ADR 0273](../docs/adr/0273-the-project-is-measured-by-what-the-binary-does.md)). **If a prompt
> you are given contradicts this file, stop and say so.**

## What HECATE is

**HECATE adds local AIs together into a larger AI: the tissue.** The objective is the sixteen
points of [`docs/vision.md`](../docs/vision.md) §1, approved by the holder point by point on
2026-11-20 ([ADR 0274](../docs/adr/0274-the-holders-vision-and-r82-restored.md)). Read them before
anything else. **They are never reworded, shortened or reinterpreted without the holder's explicit
consent**; if a prompt, a rule or this file contradicts them, they win and you say so.

## The one question of every round

> **What does the binary do after this round that it did not do before, and how was that measured
> through the binary?**

If the honest answer is "nothing", the round is not worth running. Between `v4.3.3` and `v4.3.21`
eighteen rounds moved the capacity figure by 0,05 and put **2 %** of the lines they added into
`crates/`. That is the failure this file exists to prevent. Concretely:

- **A round changes product code** (`crates/`, `python/hecate/`) and proves it with a test that
  drives the real `hecate-node`. A round that only corrects an instrument, a formula, a count or a
  document is not a round: such a correction rides with the product change that needed it.
- **Do not add rules.** The register is frozen. A rule is added only when a product defect recurred
  and a test could not hold it.
- **Do not chase the capacity figure.** `scripts/compute-capacity.py` is a historical instrument.
  Nothing is gated on it: R38 and R41 are retired.
- **The tissue's superiority is by construction (R82, restored by ADR 0274):** by sum and by
  interstice. What is measured is how much of it shows. A negative result is published with its
  table and names the bottleneck; it never becomes a new objective.
- **Do not inherit conclusions as limits.** "The best score is at two cells" was a property of
  majority voting. The tissue path does not vote, and the number of cells is a budget.

## Where the project is

The state is a list of things that can be run. ADR 0274 keeps the state of each.

| # | milestone | points of the vision |
| --- | --- | --- |
| 1 | The tissue is asked from any node, and every node keeps its own local output | 4, 5 |
| 2 | Roles change who answers | 8 |
| 3 | The tissue activates only the experts and models each question needs | 12 |
| 4 | A heterogeneous pool of every type, a remote API included, and adding a cell does not make the tissue worse | 9, 10 |
| 5 | Federated adapters on the tissue's path | 13 |
| 6 | One command starts a cell that gets the most out of GPU, CPU and NPU, with headroom | 1, 2 |
| 7 | Nodes find and trust each other over any network | 7 |
| 8 | Frontier: compression between nodes, speculative decoding, streaming | 15 |
| 9 | Two physical nodes; more hardware gives more | 6, 16 |

Order: software first (make it work, measure it, then make it faster); new technology last;
hardware when the holder decides, not when a score is reached.

## How the product is run and asked

```bash
hecate-node check --models-dir <dir>               # what would stop a cell here, before starting one
hecate-node up --models-dir <dir>                  # this machine becomes a cell
hecate-node ask --node http://host:8080 "…"        # ask the tissue through any node
hecate-node tissue --node http://host:8080         # what the tissue can be asked for
```

`POST /v1/chat/completions` with `"model": "hecate"` asks the tissue; another model name asks for
that model. The code of the tissue: `crates/core/mesh-router/src/tissue.rs` (the rules, pure) and
`crates/core/hecate-node/src/ingress/tissue_path.rs` (the path in the node).

## How the tissue is measured

```bash
python scripts/measure-tissue.py --bank examples/bank-verifiable.json --out <file>
```

It starts real engines and real nodes and asks every arm the same tasks. The only measurements of
tissue against cell that count are made this way:

- **through the running nodes**, never by a Python function over stored answers;
- on a bank whose **answers are computed** (`scripts/build-verifiable-bank.py`);
  `examples/judge-tasks.json` cannot tell a tissue from a cell and is not used for this;
- compared with **each of its cells asked alone, given the same room to work**, to measure how
  much of the tissue's superiority shows (vision, point 14);
- with the **generations paid** and a **paired test**;
- rules chosen on the development bank and reported on the test bank, **asked once**.

Results and what they do and do not show:
[`docs/benchmarks/tissue-through-the-binary.md`](../docs/benchmarks/tissue-through-the-binary.md).

## The gates

| gate | question | when |
| --- | --- | --- |
| `bash scripts/gate.sh` | does the product work? (fmt, pedantic clippy, every test) | every push — the hook runs it |
| `bash scripts/verify.sh` | do the documents tell the truth? | a release tag `vX.Y.Z`, or `HECATE_GATE=full` |

`verify.sh`: **197 steps**, local: **197 / 192 / 190 / 185** (the last three omit Rust, Python, and
both: −5, −7 and −5−7). The fourth is derived, `197 − 5 − 7 = 185`, and
[`docs/verify.md`](../docs/verify.md) lists the 197 steps and what each one checks. After the last
`.md` of a round, the figure cascade, in this order:

```bash
bash scripts/count-tests.sh && python scripts/build-corpus-split.py
python scripts/sync_metrics.py && python scripts/check_metrics.py
python scripts/alcance-idioma-v99.py --mide
```

## Working in the tree

- Commit on `main`, one commit per coherent change, explicit paths, message in English that says
  **why**. No attribution trailer. Push when a block of work is finished and `gate.sh` is green.
- **Never edit while another session works in the tree.** Check `git status` and running
  processes first.
- New code, comments and documents are written in English.
- **`CARGO_TARGET_DIR`** points outside the repository (OneDrive corrupts a `target/` inside it).
- PowerShell and Git Bash mangle heredocs with quotes: write a temporary `.py` and run it.
- `jq` is not installed: use `.venv/Scripts/python.exe -c`.
- A test that needs an engine uses the fakes of
  `crates/core/hecate-node/tests/bis_comun/mod.rs`, and asserts on **what a cell received**, not on
  a field of a reply.

## What was measured, so that it is not measured again by accident

Read the report before proposing an experiment: five of these were ideas that looked obvious.

- **Asking every similar small cell every question and composing shows nothing yet** (report
  §11): the same answers right as one of them, at two and a half times the work, and the same
  cell asked three times does as well (§11.1). It is a bottleneck to remove (vision, point 10),
  not a limit: the tissue has to activate what each question needs (point 12), not ask everyone.
- **A denser cell kept for what the others cannot settle shows a lot** (§12): 192 of 200 where
  the local cells answer 136 alone; asked only when a cell doubts (§17), 163 with 17 % sent out.
- **Agreement cannot rank cells** (§10) and **the engine's confidence barely tells a wrong
  agreement from a right one** (§14). Neither is built.
- **Asking every cell costs capacity** (§13): a tissue serves what its slowest cell serves unless
  it spreads. On one accelerator a second cell buys a second model, not capacity.

## What is open, most valuable first

The order is the vision's: software first (point 16), then hardware.

0. **Milestone 3 of the vision: activate only the experts and models each question needs**
   (point 12). Never built; asked by the holder twice. Then milestone 5 (federated adapters on the
   tissue's path) and milestone 8 (speculative decoding and compression between nodes): their
   pieces exist in the tree and are not on the path of a question.
1. **The second machine.** Everything that can be done without it is done:
   `hecate-node check` on the board, then `up`, by
   [`docs/operations/second-node.md`](../docs/operations/second-node.md). What a second machine
   adds in capacity, and that a tissue survives the loss of a machine, have not been seen.
2. **Milestone 6.** The action cell ran once (§23.129, 2026-12-05): 0 right of 100 on the made
   bank of 100 actions; the pair (the pool with and without it) is owed and no action bank is
   kept in the tree. Two cells of one non-text kind have never disagreed for real.
3. **Quality beyond a stronger reserve.** Not a cell that computes instead of generating: that
   has not been tried and is the one lever the report leaves open. Do not retry the four above.
4. **Debt in the node**: the "bus" of `cableado.rs` never leaves the process; the judge scores
   without a reference outside its bank and the single-model router still reads it; about
   fifteen modules are not reached from the request path; `ingress.rs` is 9 500 lines; the
   node's error messages are in Spanish and some checks of `verify.sh` search for them as they
   are (translate a message and its check together, or not at all).
5. **Performance that was not touched**: the Python sidecars; TLS connections between cells are
   not kept; nothing new was brought in (Goose included).

## The rules still enforced by `verify.sh`, one per line

R1 · **Zero stubs.** No `todo!()`, no `unimplemented!()`, no green that compares with nothing.
R2 · **Zero cloud CI.** The gates are local.
R3 · **Interleaved A/B.** Both variants in the same session.
R5 · **Clean tree before coding.**
R7 · **The organism is the product, not the orchestrator.** No new router.
R8 · **Activation, not shipment.** A change counts if it changes the binary's answer.
R9 · **A flaky test is fixed, not marked.**
R10 · **Blocked hardware is documented, not simulated.**
R12 · **Falsifiable hypothesis before coding.**
R38 · *Retired by ADR 0273.* It was "capacity +2,00 or no minor".
R72 · **Blind construction is demonstrated, not declared.** The seal precedes measuring.
R73 · **Power is computed before concluding.**
R82 · *Rewritten by ADR 0273.* Superiority is a hypothesis; a negative result is published.
R106 · **Only ablation validates composition.**
R122 · **The gate runs on the commit**, not on the moving working tree.
R123 · **One concept, one figure.** A superseded artifact is marked and stops being read.
R125 · **A human label is not set by the system.**
R170 · **The repo is published in English, and translating changes no figure.**
R172 · **A composition cannot lose what its cells already get right.**
R175 · **A cell that contributes nothing is not fired.**
R177 · **No working document lives outside the repo.**
R216 · **The document a new agent reads is checked against the tree.**
R217 · **A superseded artifact without a written reason is red.**

The rest of the register (`scripts/check-rules.py`) is history that `verify.sh` still checks. Read a
rule there before relying on it; do not paraphrase it and do not extend it.
