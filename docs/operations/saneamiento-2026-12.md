# Saneamiento 2026-12: what the audit found and what is done about it

This is the single working document of the cleanup started on 2026-12-21 on commit `dc5fdd3f`
(`v4.22.0`, round 104). It lists what was found in a read-only audit, with the path and the
number that proves it, and the state of each repair. Nothing here rewrites history: dated
artifacts stay in the tree (R123), and the repairs either fix the live code or mark the old
figure as historical.

The audit ran without the eGPU, so nothing that needs the accelerator (Rust/Python test suites
against real engines, new measurements) was run here. The phases below stop before that line.

## Verdict

No sabotage was found: no hidden route, no stubbed product code (`todo!()` and
`unimplemented!()` are 0 by R1), no malicious dependency. What was found is a set of claims the
tree cannot support, one historical metric that pays for stale and retired sources, dead
scripts, tests that only print, and broken links. That is debt, not sabotage, and it is
repaired below.

## What was found

| # | where | what the tree said | what the tree proves | phase |
| --- | --- | --- | --- | --- |
| F1 | `README.md:129-131`, `.github/copilot-instructions.md:158` | "the action cell has never run / No bank holds an action" | `docs/benchmarks/tissue-through-the-binary.md` §23.129: the action cell ran once (2026-12-05) on the made bank of 100 actions and got 0 right of 100; the 50 actions told in words were refused (sidecar 400, node 502). The pair (the pool with and without it) is still owed. The bank file is not in `examples/`. | 1.1 |
| F2 | `README.md:681` | example runs `orchestrate --topology examples/topology.json` | `examples/topology.json` is not in the tree | 1.2 |
| F3 | `docs/benchmarks/tissue-through-the-binary.md` | (checked) the earlier scan reported a citation to `examples/teach-verifiable.json` | not a defect: the report cites `examples/teach-verifiable.jsonl` (the name appears inside the `.jsonl` one), and that file exists | 1.3 |
| F4 | `examples/tissue-runs/README.md:3` | "the output ... for every table" of the report | the README lists 24 files (sections 3 to 25.2); the folder holds 136 data files, 112 of them not in the README; 122 of the 150 report sections cite no stored run, and every section from 23.86 to 23.150 has none | 1.4, 3 |
| F5 | `docs/operations/real-progress.md:1` | "70,43 % — los cuatro ejes, medidos sobre bancos ciegos" | 22 of 25 items are stale (measured 10 or more rounds before round 104) and carry 64,43 of the 70,43 points; 1 item declares a retired source and pays (`latencia_p50`, 6 points); 3 items are literals (`tests_en_verde`), tautologies (`falsaciones_con_artefacto` = `falsado/max(falsado,1)`) or source-only (`interfaces_de_primera` = 5/5 from `impl TransportStream for`, including WiFi, Bluetooth and movil whose medium was never exercised) | 1.5, 2 |
| F6 | `README.md:36` | "1867 Rust tests and 1170 Python tests green" | 1867 defined, 1860 run by default, 7 `#[ignore]` (`examples/metrics.json`); 1176 collected after the new capacity tests. 18 of the 1860 default-run tests could not fail (F10) | 1.6, 4.2 |
| F7 | `docs/benchmarks/tissue-through-the-binary.md` §23.143 | run hashes `02869bfe…`, `a2fc27e6…`, `cc3d9f6d…`, `095d7bb9…`, `0a6486e1…` | no file in the tree holds any of those hashes; they appear only in the report | 3 |
| F8 | `docs/benchmarks/tissue-through-the-binary.md` | about 90 mentions of "three apart" / "outside models" / "blind audit" | no stored record of those decisions; the decision artifacts were not kept | 3 |
| F9 | `scripts/` | 11 scripts are named nowhere else: `_pool_count.py`, `board/oled-status.py`, `build-diagnostico-ejes-v82.py`, `cierra-fase-v93.py`, `cierra-fase.py`, `compara-mismas-tareas-v93.py`, `cuenta-reglas-detalle.py`, `diagnostica-depuracion-v95.py`, `preflight-sabe-fallar.py`, `progreso-medida-v93.py`, `sha-fase-v93.py` | the only hit for each name is the script itself | 4.1 |
| F10 | `crates/core/hecate-node/tests/four_metrics.rs` (17), `routing_audit.rs` (1), `crates/core/mesh-router/tests/goose_kernel.rs` (1, `#[ignore]`) | tests counted as green | 18 default-run tests (17 in `four_metrics.rs` and `auditoria_del_reparto`) contained no assertion: they `println!` a table. In `four_metrics.rs`, 37 tests called `cargar()` and silently passed when `examples/emergence-raw-v2.json` was missing (`let Some(volcado) = cargar() else { return };`). The goose timing test is `#[ignore]` (not in the 1860). The four `tissue_composes.rs`, two `ingress.rs` and `main.rs` tests flagged by the first scan are false positives: they call helpers that assert. | 4.2 |
| F11 | `docs/`, `README.md`, ADRs | documentation links | 102 of the local links in `docs/`, `README.md`, `.github/` and the top-level markdown pointed to nothing: **96 were corrected** (wrong relative depth, mostly `../../adr/` from `docs/benchmarks/` instead of `../adr/`, or an old ADR title: the ADR number exists with another name). **6 remain**: 3 targets are not in the tree (`docs/benchmarks/cobertura-dos-definiciones-v88.md`, `docs/operations/censo-v103.md`, `docs/benchmarks/cost-incremental-v40.md`); the other 3 are in `docs/adr/0018-transport-frame-length.md` and `docs/benchmarks/netem.md`, whose text is hashed in `examples/ncm-entropy.json`, so changing them would invalidate the published bits/byte figure (the release gate says it: the NCM figure has to describe the repository) | 4.3 |
| F12 | `examples/` | three pairs of artifacts | exact duplicates (same sha256): `margenes-v96.json` == `margenes-v97.json` (`7b3fac1b7f80…`); `composite-bank-v77.json` == `composite-bank-v78-p1.json` (`b551ee9d2a85…`); `composite-bank-v77-val.json` == `composite-bank-v78-val-p1.json` (`bb9271061852…`). The suite reads both names on purpose (`check-rules.py` reads `v77` for R68 and the v94 scripts read `v78-p1`), so neither artifact is rewritten (R123) nor removed; the canonical names are the `v77` ones and the `v78-p1` ones are the same bytes | 4.3 |
| F13 | `scripts/check-rules.py` | rules R136, R214, R121, R216 | R136 required a retired source to be named in an ADR but did not stop it from paying; R214 only reads the `juez` field, not `fuente_retirada`; R121 accepts any figure below 70,47, so a lower figure always passes; R216 reads the capacity from `real-progress.md`, so the document and the agent file agree with each other even when both are stale. R136 and R137 now also read the formula's JSON and fail if a retired or stale item pays; the other two observations stay written here (R121's threshold and R216's source are existing rule definitions and the register is frozen) | 4.4 |
| F14 | `scripts/check_docker_lab.py` | step 18 of `verify.sh` | `_bash_funciona` accepted the WSL launcher `bash.exe` (it returns 0 to `bash -c true` but reads no Windows path) and `check_syntax` passed backslash paths to bash, so the step failed with `No such file or directory` accusing a correct script. Fixed: the probe also checks that the candidate bash reads a file of the tree, and the path is passed POSIX | 4.4 |

## Phases

| phase | what | needs eGPU | state |
| --- | --- | --- | --- |
| 0 | bundle and copies out of OneDrive in `C:\Users\josep\Projects\hecate-saneamiento-20261221`; this document | no | done |
| 1 | correct the claims that cannot be supported (F1 to F6) | no | done |
| 2 | repair the capacity formula: no literal, no tautology, retired/unmeasured/stale items pay 0, interfaces count only exercised media | no | done |
| 3 | declare the evidence that was not kept (`evidencia-faltante.md`), mark the report sections without a run, and correct the runs README | no | done |
| 4.1 | move the 11 orphan scripts to `scripts/legacy/` (one ruff per-file ignore moved with its script) | no | done |
| 4.2 | make the 18 print-only tests able to fail (load the dataset or fail, assert the matrix and the invariants; stop the silent skip) and the ignored timing test compare its two counts | no | done |
| 4.3 | fix the 96 links whose target exists under another path or old ADR title; list the 6 that remain (3 absent targets and 3 in the two NCM-hashed documents) and the 3 duplicate pairs (the ADR index already carries a Estado column) | no | done |
| 4.4 | R136 and R137 also read the formula's JSON and fail when a retired or stale item pays; `docs/verify.md` documents the fast mode (`HECATE_FAST=1`, local only, forbidden with `VERIFY_HOOK=1`) next to `SKIP_RUST` and `SKIP_PYTHON`; `check_docker_lab.py` no longer accepts a bash that cannot read the tree | no | done |
| 5 | re-measure with the eGPU (real engines, Rust/Python suites, new capacity sources) | yes | not started |

## How the capacity figure changed (phase 2)

The formula published 70.43 while:

- `tests_en_verde` returned the literal `1.0` (0,05 of weight) instead of reading a measurement;
- `falsaciones_con_artefacto` divided `falsado` by `max(falsado, 1)`, which is `1.0` whenever
  there is any falsation;
- `latencia_p50` kept a `retirada` source in `PROCEDENCIA` (round 51) and still paid 0,06 through
  `calidad-banco-v94-analisis.json`;
- 22 items were measured between rounds 51 and 94 against a tree in round 104 (`stale`, more than
  three rounds old);
- `eje-capacidad-v103.json` declared `medible: false` with `entra_en_la_formula: true` and paid
  0,06 × 0,5;
- `interfaces_de_primera` paid 5/5 for `impl TransportStream for` in source files, while its own
  docstring cited a `radio_ejercida()` function that does not exist and the medium of WiFi,
  Bluetooth and movil was never exercised.

After the repair the formula keeps the 25 items and the weights (R67 and R88 require them), but
an item pays nothing when its source is retired, declared `medible: false`, or older than
`ANTIGUEDAD_STALE` rounds, unless its value is computed from the live tree on every run
(`Procedencia.viva`). `tests_en_verde` now reads `examples/tests-verdes.json` instead of the
literal; a file that says `medido: false` or that is older than `ANTIGUEDAD_STALE` rounds pays 0.
`scripts/verify.sh` writes the measurement to `target/tests-verdes.json` after the test steps
(outside the versioned tree, so it does not dirty git); to publish it, copy it to
`examples/tests-verdes.json` and commit it, which is the same flow every other measurement
artifact follows. `examples/tests-verdes.json` is versioned with `medido: false` and the reason,
so the absence is declared and not a silent zero; the gate that would write it needs the eGPU, so
the item pays 0 until that run is published.
`falsaciones_con_artefacto` is `falsado / total`. `interfaces_de_primera` counts the interfaces
whose medium is exercised (`ethernet`, `loopback`), and says so.

`test_capacity.py` gained a negative control for each new rule (a stale item pays 0, a live source
does not expire, a retired source pays 0, a `medible: false` artifact pays 0, and only the two
exercised interfaces count; `tests-verdes.json` absent, unmeasured or old gives 0).

The resulting figure is **CAPACIDAD: 15.62** (see `real-progress.md`), not because the product
lost capability, but because 19 of the 25 items were not re-measured in the last three rounds or
are retired or declared unmeasurable. The previous 70.43 is kept in `real-progress.md` as a
historical figure, marked as such.

## What is deliberately not done here

- No rule is added to `scripts/check-rules.py` (the register is frozen).
- No dated artifact is rewritten; superseded ones are marked.
- Nothing is run that needs the eGPU; phase 5 lists what waits for it.
