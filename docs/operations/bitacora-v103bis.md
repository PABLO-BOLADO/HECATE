# Prompt 103-bis · log of the round

> «the pool was a single architecture disguised as three families, and the tissue only consulted two
> cells because a constant from another round told it to»

Everything below is the measurement of whether that sentence was true.

**What changes in what the binary answers.** After the consolidation, `main` answers with an optional
`confianza`, refuses a `protocol_version` it does not speak with `400`, reports `ignored_fields`, and
spreads the reviews of tied reviewers by the request instead of sending all of them to one cell. On
this branch, so far, one more thing changes: an OpenAI-compatible backend whose engine asks for a key
and has none answers `sin_credencial` and sends nothing. The rest of this branch is data plane and
declarations; nothing else in the node's replies has moved yet.

**Branch:** `codebis-103` · **worktree:** `C:/hecate-bis103` · **base:** `main` at `67f3f73`
(`v4.3.19`).

## 1 · The consolidation, as it was actually done

The brief asked for the tree to be consolidated by merging (`git merge --no-ff codebis-102`), then
deciding `codebis-101` by its diff. The holder ordered something else during the session, and that is
what was done:

- the eight commits of `codebis-101` (`5f30c0c` … `ac16c18`) were **inserted** into `main` between
  `1e1df9f` and the old `3ce00b5`;
- the nine commits of `codebis-102` (`2cffaf4` … `9197127`) were **inserted** between the old `9e29d42`
  and the old `c8bd5f4`;
- four closing commits went on top: the reviewer tie and the review tests, the path R177 refused, the
  round-102 script that was left untracked, and the metrics cascade;
- the `Co-Authored-By` trailer was removed from the 19 commits that carried it, by the holder's order;
- `main` was force-pushed once the gate was green, and the tags `v4.3.18` and `v4.3.19` were created
  and pushed.

| reading | value |
| --- | --- |
| last gate step of the push of `main` | `[181/181] un eje retirado por su control no vuelve gratis (R203)` |
| verdict | `TODO EN VERDE — plano de datos (Python) y plano de control (Rust) verificados` |
| transfer | `+ 0a7fdcb...67f3f73 main -> main (forced update)` |
| `git rev-parse HEAD` | `67f3f7313789099d734bbec44271bdb31040608d` |
| `git ls-remote origin main` | `67f3f7313789099d734bbec44271bdb31040608d` |
| tags pushed | `v4.3.18` → `75cf25c`, `v4.3.19` → `67f3f73`; 78 tags local and remote |
| branches left | `main` (and this one) |

Every commit of `main` after `1e1df9f` has a new hash. Documents of rounds 101 and 102 that cite
`9e29d42`, `0a7fdcb` or the other old hashes name commits that are no longer in the history of `main`;
they are dated and are not rewritten.

### What the consolidation found that nobody had measured

The figure "1468 green, 1 red" published for `codebis-102` was measured in a worktree **without a
`.venv`**, where the embedding sidecar cannot start and the node scores with its Jaccard reserve. In
the main tree the real judge runs, and the same code gave **1466 green, 3 red**:

| test | in the worktree (Jaccard) | in the main tree (embedding judge) | cause |
| --- | --- | --- | --- |
| `revisor::con_tres_celulas…` | red: 36 of 36 reviews to one cell | red: 28 reviews for 30 answers | the tie, and a count that assumed a judge |
| `revision_envia` (2 tests) | green | green alone (14,7 s), red under the whole workspace | a 20 s client deadline, shorter than the node's own 30 s judge deadline |

After the fix: **1470 passed, 0 failed, 6 ignored**, reviews by cell 11 / 15 / 8 over 34.

## 2 · Where the tree and the prompt disagreed (the tree won)

| # | the brief says | the tree says | command and output |
| ---: | --- | --- | --- |
| 1 | the consolidation is a merge of `codebis-102` | the holder ordered two insertions in the middle of `main` | section 1 |
| 2 | three conflicts are expected (`verify.sh`, `metrics.json`, `docs/operations/*`) | none: the branch never touched those files | `git merge-tree --write-tree main codebis-102` → a tree, no conflict |
| 3 | the gate worktree is `C:/hecate-gate-worktree` | `C:/Users/josep/Projects/hecate-gate-worktree` | `git worktree list` |
| 4 | session 102 is closed when part A starts | it was live: it committed and pushed `6d05721` and `0a7fdcb` during part A | `git status --porcelain` showed its files; `git log` |
| 5 | the version is the one round 102 closed, 4.3.18 in the brief's table of facts | 4.3.19 | `Cargo.toml` |
| 6 | 1432 Rust tests, 1063 documents | 1476 and 1068 once the branches are in | `examples/metrics.json` |
| 7 | ADRs up to 0262, "253 files" is not said | 253 files, last number 0262 | `ls docs/adr`, `examples/metrics.json` |
| 8 | the ceiling is read from `techos-v101.json` | `techos-v102.json` republished it; same value, 20,56 | `examples/techos-v102.json`, `techo_cobrable` |
| 9 | the predictions are "section 11" | they are section 4 of the brief | the brief |
| 10 | T13 seals P1–P8 before the first edit of production code | P1 and P2 were already observed: the consolidation edits code and comes first | `docs/operations/predicciones-v103bis.md` |
| 11 | T7 adds gate step 182 during the consolidation | not done there: the consolidation was limited to what the holder ordered; the step belongs to this branch | `scripts/verify.sh`, `STEP_TOTAL=181` |
| 12 | T6 moves eight old pool files to `examples/historico/` | not moved: 43 scripts read them by path | `grep -rl "pool-v101\|pool-v9\|pool-marginal" scripts` |
| 13 | T16: "`api_key` and pass the header. Nothing else" | the backend client refuses `https://`, so a remote API behind TLS is out of reach with or without a key | `Endpoint::parse` in `backend/http.rs`: `no es http:// (este cliente no habla TLS)` |
| 14 | the pool has "12 cells, 8 types, 8 brands" and also says "eleven cells" in the title of T15 | 12 cells: three kept, eight that enter, and the concept cell | `python scripts/pool-v103.py --valida` |
| 15 | the commit message carries the tool's co-author line | the holder forbade it for every commit | the holder's order of 2026-11-18 |

## 3 · The tickets so far

| ticket | state | evidence |
| --- | --- | --- |
| T1 | cerrado | the inventory was taken before acting; its figures are in section 1 and in the push table |
| T2 | cerrado | the guard fired: the main tree was busy and part A stopped until session 102 pushed |
| T3 | cerrado | `fix(bis-103): a tie between reviewers rotates on the request…`; 12 reviews over three tied cells → 4 / 6 / 2, max 0,50 |
| T4 | falsado | not a merge: an insertion, by the holder's order (contradiction 1) |
| T5 | falsado | `codebis-101` was not decided by its diff: it was inserted whole, by the holder's order |
| T6 | cerrado in part | branches, worktrees and Desktop folders are gone; the old pool files stay (contradiction 12) |
| T7 | open | the gate step for `confianza` is not written yet |
| T8 | cerrado | one green reading and one push; table in section 1 |
| T9 | cerrado | `git -C C:/hecate-bis103 rev-parse --abbrev-ref HEAD` → `codebis-103` |
| T10 | cerrado | `docs/operations/baseline-v103bis.md` |
| T11 | open | |
| T12 | open | |
| T13 | cerrado | seal `e39bd03d7ed28a624f419541f91b466d1952f164f9080517deb93672b17f2b04`; P1 and P2 published as already observed |
| T14 | cerrado | `python/hecate/runtime/pool.py`; an invented type fails the validator (`test_pool_v103.py`) |
| T15 | cerrado | `examples/pool-v103.json`: 12 cells, 8 types, 7 architectures, 8 brands, 3 MoE |
| T16 | cerrado | `crates/core/mesh-worker-net/tests/credencial.rs`, 5 of 5; without a key, 0 requests reach the engine |
| T17 | open | handlers and sidecar written and tested without models; **no smoke task has run** |
| T18 | cerrado | a type without a handler fails the validator and the message names it: `llama_cpp:SAM` |
| T19 | cerrado | every declared cell has its four route fields; one missing fails the validator |
| T20 | falsado | the old pools are not frozen (contradiction 12) |
| T21 | open | |
| T22 | cerrado | `docs/operations/pool-v103.md` |
| T23–T44 | open | no generation has been spent |

## 4 · The budget

| concept | declared | spent |
| --- | ---: | ---: |
| smoke of the four new adapters | 12 | 0 |
| observation of expert use | 40 | 0 |
| the three MoE on the sealed bank | 420 | 0 |
| **total declared at the opening** | **472** | **0** |

The 96 generations of the ablation by mask are a separate declaration and need the holder's
authorisation; without it T26 closes as a proposal.

## 5 · What this machine cannot do today

| what | why | what it blocks |
| --- | --- | --- |
| run any MoE | none of the three GGUF is on disk | T23, T24, T25, T32, P5, P7 |
| run SAM, LAM or LCM | the shared environment has no Pillow, no `AutoModelForVision2Seq`, and a processor-only `torch` | the smoke of T17, P4 |
| reach the remote cell | `HECATE_MINIMAX_API_KEY` is not set, and the backend client does not speak TLS | the smoke of T16, P4 |

## 6 · The measurements, and the tickets they close

This section was added after sections 3 to 5 were written; where it disagrees with them, it is the
newer one. The detail and every table are in `docs/operations/expertos-tejido-v103.md`.

| ticket | state | evidence |
| --- | --- | --- |
| T17 | falsado | the code path is tested against fakes (handlers, sidecar, Rust client); **0 of 9 smoke tasks ran**, because the shared environment has no Pillow, no `AutoModelForVision2Seq` and a processor-only `torch` |
| T23 | cerrado | `examples/expertos-v103.json`: 64/8, 40/8, 60/4 plus one shared expert, read from the GGUF |
| T24 | falsado | no expert use was observed: the engine does not expose the routing. The 40 generations were not spent |
| T25 | falsado as defined, cerrado as measured | the Jaccard of expert sets across models is not a measurement; the functional overlap of the three MoE pairs is 0,6786, 0,7797 and 0,6102, under the 0,80 declared beforehand: none is retired |
| T26 | propuesta | the ablation is not authorised; its five fields are below |
| T27 | cerrado | `examples/solapamiento-v103.json`: two pairs at or above 0,80, both a MoE with `llama-3.2-3b` |
| T28 | open | |
| T29 | open | the constant 2 has no new curve yet |
| T30 | cerrado | `orden_por_diversidad`, 6 tests; measured in the A/B, where it loses |
| T31 | cerrado | `docs/operations/expertos-tejido-v103.md` |
| T32 | cerrado | `examples/moe-v103.json`: 420 generations, 0 errors, `n = 140` per cell |
| T33 | cerrado | the best cell recomputed is still `llama-3.2-3b`, 59 of 140 |
| T34 | cerrado | A 61, B 52, B − A = −9 with interval [−16, −3] |
| T35 | cerrado | A destroys 4 and creates 0; B destroys 0 and creates 0; B is not wired |
| T36 | cerrado | the one extra variant gives 48; verdict `artefacto` |
| T37 | cerrado | B 52 against twenty shuffles 56,70 (42–63): the order does not matter |
| T38 | cerrado | tokens per task 70,77 for A and 134,81 for B, over 140 of 140; milliseconds published and declared not comparable |
| T7, T11, T12, T21, T39–T44 | open | no gate step, rule, release decision or cascade has been written on this branch, and nothing has been pushed |

### The ablation, as a proposal (T26)

| field | value |
| --- | --- |
| `criterio` | mask groups of experts of one MoE and re-measure 12 tasks per mask; an expert group is specialised if masking it lowers one category by more than the resolution of 12 tasks and leaves the others inside it |
| `fecha` | 2026-12-09 |
| `que_pasa_si_falla` | the claim "the experts are specialised" is not made, and the expert is not treated as a unit of the tissue |
| `coste` | 96 generations (8 masks × 12 tasks), declared apart, plus a way to mask experts that the engine does not offer today |
| `dueno` | the holder, who has to authorise it |

### The budget, as spent

| concept | declared | spent |
| --- | ---: | ---: |
| smoke of the four new adapters | 12 | 0 |
| observation of expert use | 40 | 0 |
| the three MoE on the sealed bank | 420 | 420 |
| **total** | **472** | **420** |

The 52 that were not spent are returned: neither block could be run on this machine.

### The predictions

Source: `examples/predicciones-v103bis-resultado.json`. One holds (P3), one holds in its first half
(P8: capacity is still 70,44), four are falsified (P4, P5, P6, P7) and two were observed before the
seal (P1, P2).

### What the opening sentence turned out to be

«the pool was a single architecture disguised as three families» — true of pool v101: seven dense
language models. «and the tissue only consulted two cells because a constant from another round told
it to» — true, and still true. What the round adds is the part the sentence does not say: giving the
pool three more architectures did not give it different answers. A mixture of experts from one brand
and the dense model that holds the ceiling get right the same tasks to four parts in five, and across
the six cells measured there are 8 tasks to be gained over the best one.

## 7 · The closing

Newer than section 6; where the two disagree, this one governs.

| ticket | state | evidence |
| --- | --- | --- |
| T7 | cerrado | step 182, `--solo-confianza-en-el-contrato`: the optional field of the contract and its two tests |
| T11 | falsado | not evaluated: the confidence was not checked with the real engine behind the node, so `capacidad_solo_tejido` is not claimed and capacity stays 70,44 |
| T12 | cerrado | `python scripts/alcance-idioma-v99.py --mide`, run in the cascade; every document this prompt adds is in English |
| T21 | cerrado | step 183, `--solo-pool-documentado`, and steps 185 and 186 for the validator and the counts; the gate is 190 steps |
| T26 | propuesta | `examples/ablacion-expertos-v103.json`, with its five fields; guarded by R210 |
| T28 | cerrado | every variant of `examples/ab-v103.json` publishes cells fired, cells that contributed and experts fired |
| T29 | cerrado | `cuantas_celulas` and `examples/consulta-v103.json`: 59, 61, 59, 54, 54, 59; the constant 2 stays, justified by this curve |
| T39 | cerrado | R204–R210, `examples/autoprueba-reglas-v103.json`: 7 of 7 red |
| T40 | cerrado | `python scripts/compute-capacity.py` → `CAPACIDAD: 70.44`; it did not fall |
| T41 | cerrado | ADR 0264: a patch, `4.3.20` |
| T42 | cerrado | the cascade, run after the last document |
| T43 | cerrado | this log |
| T44 | cerrado | `docs/operations/traspaso-p104.md`, nine open items; the push readings are in the commit that follows this one |

Three more contradictions between the brief and the tree, found at the closing:

| # | the brief says | the tree says |
| ---: | --- | --- |
| 16 | the closing push is `gate-worktree.sh --push` | a plain `git push` runs the gate once in the pre-push hook; `--push` would run it twice |
| 17 | R204 is about two cells that activate the same set of experts | that overlap cannot be measured across models; R204 is written over the functional overlap and keeps a clause for an expert overlap if one is ever measured |
| 18 | the branch is merged into `main` | `main` is fast-forwarded to it: the holder asked for a single trunk without merge commits |
