# Round 102 · phase 0 · the branch state, published and not merged

**Phase range:** T1–T3 · 3 tickets · **0 generations** · base `v4.3.18` (`9e29d42`) · the push of
`main` · `codebis-101` (`ac16c18`) · `examples/bis-dosier-v101ter.json`.

**The correction this document obeys.** Phase 0 no longer integrates `codebis-101`. The branch stays
out of `main` and its single merge happens at the end. Phase 0 does three things and **none of them
writes under `crates/`**: push, publish the branch state, and continue with T15.

## 1 · What this document does, and what it does not

It publishes **what the branch contains, what it measures and why none of it enters `main` today**.
It does not merge, it does not cherry-pick and it does not adopt the branch's documents. Every figure
below is either a command whose output is quoted or a field read from
`examples/bis-dosier-v101ter.json`, which the branch generated with `scripts/bis-dosier.py` from a
real `cargo` run. Where a figure is read and not re-measured, it says so.

## 2 · The push: two readings and no third (R110, R186)

`main` was 19 commits ahead of `origin/main`, which still sat at `6ee57a6` (round 99's closing). Two
whole rounds were unpublished. One `git push`, therefore **one gate run**, published as one:

| reading | value |
| --- | --- |
| last step in the log | `[176/176] un defecto que cuelga se cierra con el test que lo reproduce (R198)` |
| the verdict line | `TODO EN VERDE — plano de datos (Python) y plano de control (Rust) verificados` |
| the authorisation | `la rama puede publicarse (hook pre-push satisfecho)` |
| the transfer | `6ee57a6..9e29d42  main -> main` |
| `git ls-remote origin main` | `9e29d42397cad203a3d409fdb43583be2ad9eefb` |
| `git rev-parse HEAD` | `9e29d42397cad203a3d409fdb43583be2ad9eefb` |

The remote hash **is** `HEAD`, which is the criterion the correction asks for. The shell reported
`RC_PUSH=False` for that same command: it was PowerShell's `$?`, which has now lied **four times** in
this repository and is never a source for this figure. The log and `git ls-remote` are.

## 3 · The branch, as measured

`codebis-101` sits on `ac16c18`, with its own worktree at
`C:/Users/josep/OneDrive/Escritorio/hecate-bis`. **Eight commits** stand over `9e29d42`, and they
include a second branch the round's brief never mentions:

| commit | what it is |
| --- | --- |
| `ac16c18` | `docs(ter-101)`: the review fires on 840 of 840 and sends none; the dossier runs the reds |
| `ff06c3b` | `test(ter-101)`: a watchdog longer than every deadline; every seam-dependent red says so |
| `8f62d63` | `test(ter-101)`: the branch becomes tests only; the review layer gets its two instruments |
| `76ace0c` | `chore(ter-101)`: seven predictions sealed before the first edit |
| `ed2410b` | `docs(bis-101)`: the closing — seven verdicts, 34 tickets, eight decisions to number |
| `bb0694e` | `test(bis-101)`: four defects reproduced by tests that are red on purpose |
| `aaff3e9` | `feat(bis-101)`: the judge gets a deadline and leaves the runtime — kept as a reference |
| `5f30c0c` | `chore(bis-101)`: the seven predictions are sealed before the first edit |

`ed2410b` is the head of a **separate branch, `codebis-101-referencia`**. The brief for round 102
does not name it; this document does, so that the merge owner does not discover it late.

The branch adds **11 test files and one shared helper** across two crates, and deletes the ad-hoc
Python prop it replaces:

```
crates/core/hecate-node/tests/bis_comun/mod.rs      (A, helper)
crates/core/hecate-node/tests/fallback_jaccard.rs   (A)
crates/core/hecate-node/tests/health_colgado.rs     (A)
crates/core/hecate-node/tests/hedge_ids.rs          (A)
crates/core/hecate-node/tests/juez_colgado.rs       (A)
crates/core/hecate-node/tests/puntuacion_unica.rs   (A)
crates/core/hecate-node/tests/revisor.rs            (A)
crates/core/hecate-node/tests/tasa_de_revision.rs   (A)
crates/core/hecate-node/tests/version.rs            (A)
crates/core/mesh-quality/tests/juez_divergente.rs   (A)
crates/core/mesh-quality/tests/sidecar_mudo.rs      (A)
scripts/sidecar_mudo_para_el_test.py                (D)
```

**16 test functions**, counted from the branch and not from the dossier: `hedge_ids` 2,
`puntuacion_unica` 3, `revisor` 2, `tasa_de_revision` 2, `sidecar_mudo` 2, and one each in
`fallback_jaccard`, `health_colgado`, `juez_colgado`, `version` and `juez_divergente`.

## 4 · The classification: `3 / 8 / 5`, and the run that governs

**The three figures R202 asks for, as fields and not as prose:**

```
tests_integrados  : 0
tests_retenidos   : 16
tests_sin_costura : 5
merged_into_main  : 0        (by decision, §5)
dueno_de_los_retenidos : 102-BIS
```

`tests_retenidos` counts the sixteen the branch brings; `tests_sin_costura` is how many of them
cannot run against the **branch's own base** because the seam they need does not exist there. The two
are not disjoint figures that should be added: the sixteen divide **3 verde / 8 rojo / 5 sin costura**
against `1e1df9f`, and the same sixteen divide **8 verde / 8 rojo** against round 101's source.

The branch ran its own tests twice, and both columns are published because they answer different
questions.

| test | target | vs `1e1df9f` (branch base) | vs `fd8ab28` (round 101 source) |
| --- | --- | --- | --- |
| `un_sidecar_mudo_no_cuelga_la_puntuacion_y_la_caida_se_cuenta` | `sidecar_mudo` | defect reproduced | **verde** |
| `el_mismo_falso_cuando_contesta_sirve_la_nota` | `sidecar_mudo` | verde | verde |
| `el_jaccard_de_reserva_vale_lo_que_el_guion_supone` | `juez_divergente` | verde | verde |
| `una_peticion_puntuada_vuelve_aunque_el_sidecar_enmudezca` | `juez_colgado` | seam missing | **verde** |
| `health_contesta_mientras_el_juez_esta_colgado` | `health_colgado` | seam missing | **verde** |
| `una_respuesta_local_puntuada_viaja_una_vez` | `puntuacion_unica` | seam missing | **verde** |
| `con_nota_y_tap_encendidos_cada_peticion_viaja_una_vez_al_juez` | `puntuacion_unica` | seam missing | defect reproduced |
| `ninguna_combinacion_de_banderas_cuesta_mas_de_un_viaje` | `puntuacion_unica` | seam missing | defect reproduced |
| `con_tres_celulas_las_revisiones_no_van_todas_a_la_misma` | `revisor` | defect reproduced | defect reproduced |
| `un_nodo_sin_pares_no_finge_una_revision` | `revisor` | verde | verde |
| `dos_origenes_recien_arrancados_no_mandan_los_mismos_ids` | `hedge_ids` | defect reproduced | **verde** |
| `dos_peticiones_en_vuelo_con_el_mismo_id_siguen_siendo_dos_cancelables` | `hedge_ids` | defect reproduced | defect reproduced |
| `sin_venv_el_juez_cae_a_jaccard_y_health_tiene_que_decirlo` | `fallback_jaccard` | defect reproduced | defect reproduced |
| `un_campo_desconocido_no_se_acepta_en_silencio` | `version` | defect reproduced | defect reproduced |
| `una_respuesta_que_el_juez_aprueba_no_pide_revision` | `tasa_de_revision` | defect reproduced | defect reproduced |
| `una_revision_contada_es_una_revision_enviada` | `tasa_de_revision` | defect reproduced | defect reproduced |
| **totals** | | **3 verde · 8 red · 5 seam missing** | **8 verde · 8 red** |

**The `3 / 8 / 5` the correction publishes is the branch measured against its own base.** It is the
honest description of the branch as it stands. But the run that governs the merge decision is the
second one, and it is better news and worse news at once:

- **Better:** five of the sixteen are green the moment the files land on `main`. The "seam missing"
  column is not a defect of the tests; it is a missing seam in the **old** base. Round 101 built that
  seam (`rutas_del_sidecar()` in `embedding_judge_rpc.rs`, and the hedge identifiers in `ingress.rs`),
  so three of the five pass and two become reachable.
- **Worse:** the eight reds stay red. They are real defects with no fix on either branch.

**And the second column does govern `main` today**, by proof rather than by assertion:
`git diff --name-only fd8ab28..9e29d42 -- crates/` is **empty**. Round 101's last commit touched ten
files and not one of them is Rust source, so the crate sources at `fd8ab28` are byte-identical to
`main`. Applying the eleven test files to `9e29d42` produces **8 green and 8 red**.

## 5 · Why none of it enters `main`, in four measured reasons

**1 · The gate would go red, and that is a hard stop.** `scripts/verify.sh:605` is step 11:

```bash
section "cargo test · suite del plano de control (Rust + Tokio)"
"$CARGO_BIN" test --workspace --locked
```

`--workspace` collects every integration test under `tests/`. Eight of the sixteen fail **by
design** — their own commit message says so: *"four defects reproduced by tests that are red on
purpose"*. Merged as they are, step 11 fails and `verify.sh` refuses to end green, so the push stops.
A red test is not a stale test here; it is the instrument, and it only becomes green when its defect
is fixed.

**2 · A wholesale merge deletes the round's documents, including the one R128 reads.** Measured with
`git diff --name-status 9e29d42..codebis-101`, the branch **removes**:

```
docs/adr/0257-the-versatility-axis-is-retired-by-its-own-control.md
docs/adr/0258-a-hung-judge-sidecar-was-holding-a-tokio-thread.md
docs/adr/0259-the-mean-log-probability-separates-resolved-answers.md
docs/adr/0260-two-of-the-four-two-node-defects-are-fixed.md
docs/operations/fase-1-closures-v101.md   …   fase-6-closures-v101.md
docs/operations/cadencia-v101.md
docs/operations/traspaso-p102.md
```

`cadencia-v101.md` is the document R128 greps for the seven phase rows. Deleting it is **exactly the
failure that stopped this round's gate at step 106** an hour before the push. Merging this branch
would reintroduce it on purpose.

**3 · It deletes round 101's instruments.** Same diff: `scripts/logprob-v101.py`,
`scripts/concurrencia-v101.py`, `scripts/versatilidad-v101.py`, `scripts/juez-v101.py` and
`scripts/sidecar_mudo_para_el_test.py` are removed. Those five scripts produced the round's four
artefacts. The branch is a snapshot of an earlier `main`, not a superset of it.

**4 · R202 has no owner to name yet.** The rule asks that a retained test carry a ticket and an
owner. The owner of these sixteen is the **102-BIS**, which does not exist as a ledger until it
opens. Naming an owner that has not started is the defect R26 exists to stop.

## 6 · The eight red tests, as the 102-BIS ticket list (R202)

| provisional ticket | test | defect it pins | owner | closes when |
| --- | --- | --- | --- | --- |
| `BIS-01` | `puntuacion_unica/con_nota_y_tap_encendidos…` | a request is scored more than once when note and tap are both on | 102-BIS | the test passes and the trip count is published |
| `BIS-02` | `puntuacion_unica/ninguna_combinacion…` | some flag combination costs more than one judge trip | 102-BIS | same, over every combination |
| `BIS-03` | `revisor/con_tres_celulas…` | the reviewer is the first key of the map, i.e. the alphabet | 102-BIS | `tissue.bus.reviews_by_cell` exists and is not degenerate |
| `BIS-04` | `hedge_ids/dos_peticiones_en_vuelo…` | two in-flight requests with the same id are one cancellable, not two | 102-BIS | both survive and both cancel |
| `BIS-05` | `fallback_jaccard/sin_venv_el_juez…` | without a venv the judge falls to Jaccard and `/health` does not say so | 102-BIS | `/health` publishes the fallback |
| `BIS-06` | `version/un_campo_desconocido…` | `protocol_version: 999` plus an unknown field is answered 200 in silence | 102-BIS | the node rejects or reports it |
| `BIS-07` | `tasa_de_revision/una_respuesta_que_el_juez_aprueba…` | an answer the judge approves still asks for a review | 102-BIS | approved answers ask for none |
| `BIS-08` | `tasa_de_revision/una_revision_contada_es_una_revision_enviada` | a review is counted but never sent — **840 firings, 0 requests** | 102-BIS | count and send agree |

**The eight, one per row, each with its ticket and its owner.** `tests_retenidos: 16` above counts the
whole branch; the eight below are the subset that stays **red** and therefore needs an owner. The
identifiers are **provisional** and say so: they are numbered `BIS-nn` here so that no row is
anonymous, and they take their final ids when the 102-BIS ledger opens. Nothing in this table is
merged.

## 7 · A correction to the round's figures: the base is 176, not 181

The brief for round 102 states the gate has **181** steps in its base. It has **176**:

```
scripts/verify.sh:108   STEP_TOTAL=176
```

The five new rules — R199 to R203 — are written **by this round**, so they cannot already be steps.
The four numbers that travel together are therefore, today, `176 / 171 / 169 / 164`; and on the
commit that adds the five rules they become `181 / 176 / 174 / 169`, with `docs/verify.md` growing
five rows **in the same commit**. The fourth number stays **derived**, never written by hand:
`verify.sh:199-204` subtracts `STEPS_DE_RUST = 5` and `STEPS_DE_PYTHON = 7` from `STEP_TOTAL`, so
`181 − 5 − 7 = 169` is arithmetic the gate performs, not a figure anyone types. `count-tests.sh`
aborts if `STEP_TOTAL` disagrees with the number of `section "` invocations, which is what stops the
five rules from being announced and not built.

## 8 · What this document does not claim

- It does **not** claim the sixteen tests were run by round 102. They were run by the branch, and the
  counts above are read from `examples/bis-dosier-v101ter.json`; the sixteen were recounted from the
  branch's files, which is a different operation and is labelled as such.
- It does **not** claim the five seam-missing tests will pass on `main` **as tests**; it claims the
  seam exists and that they passed against the same crate sources `main` has. The verification is the
  merge, and the merge is one, at the end.
- It does **not** move any figure of the product. Capacity stays **70,44**, R38 stays at **70,92**,
  the missing margin stays **0,48**, and the collectable ceiling stays where the formula publishes it.
- It does **not** open the 102 ledger, seal its predictions or spend a generation. **0 generations.**

## 9 · The gate round 102-BIS may branch from (T14)

**`main` local, not `origin/main`.** That sentence is the whole section, and it exists because the
first attempt at the parallel round stopped waiting for a remote that was not moving. An agent that
branches from `origin/main` at `6ee57a6` starts at **round 99** and inherits neither round 100 nor
round 101.

| what the 102-BIS needs | value |
| --- | --- |
| branch from | **`main`** local, at the commit this phase publishes |
| `origin/main` before this round's push | `6ee57a6` — **two whole rounds behind**; do not use it |
| commits it inherits that the remote does not have | **19** (round 100 and round 101) |
| gate state at that commit | **`[176/176]`**, `TODO EN VERDE` |
| does it need to wait for anything? | **no.** Not for the remote, not for this round's phases 1–4 |

### 9.1 · Files that already have an owner, and therefore are not the 102-BIS's to move

The brief's §11.8 reserves `crates/`, `proto/` and `tests/` for the 102-BIS. Four artefacts inside
those trees are the reason this round does not touch them, and each one is named so that two agents
do not both edit it:

| file | what the 102-BIS owns there | why round 102 stays out |
| --- | --- | --- |
| `crates/core/hecate-node/src/cableado.rs` | `UMBRAL_REVISION = 0.7` (line 40) — phase 2 publishes the curve and **passes it over**, it does not change the constant | the brief's §11.9 says so explicitly |
| `crates/core/hecate-node/src/ingress.rs` | the firing site, and `hedge_id` (round 101's D1 fix) | it is where the review fires before scoring |
| `crates/core/mesh-quality/src/embedding_judge_rpc.rs` | `rutas_del_sidecar()`, the seam round 101 added | it is the seam five of the sixteen tests need |
| `tests/` and `proto/` | the eight red tests of `codebis-101`, as `BIS-01` to `BIS-08` | R202: they are retained with an owner, and the owner is the 102-BIS |

### 9.2 · What this round hands the 102-BIS as measurements, not as code

Three things the parallel round no longer has to measure, because they are published with their
artefacts:

1. **The review fires on 840 of 840 and sends none.** `docs/operations/integracion-p102.md` §4 and
   round 101's act publish the count; phase 2 of this round publishes the three rates and the curve.
2. **`UMBRAL_REVISION = 0.7` sits at the 92nd percentile** of a note distribution whose mean is
   **0,5082**. The threshold is wrong because it was compared against a constant that was not a note,
   not because of the order of the calls — the order is the 102-BIS's, the calibration is this
   round's.
3. **The confidence has signal and lacks a wire**: **AUC 0,8021** [0,7683, 0,8361] over 840 rows,
   zero generations (ADR 0259). The wire is `CompletionResponse`, which is `crates/`.

### 9.3 · What this section does not promise

It does not promise the 102-BIS a green gate on arrival. Eight of the sixteen tests it inherits
**fail by design**, and its own first push will have to decide whether they stay red (and the gate
stays red with them) or whether each one gets its fix in the same round. Merging them to see what
happens is the one move R202 forbids.
