# Round 101 · phase 6 · the closure: the seven verdicts, the counter, and a patch release

**Phase range:** T65–T72 · 8 tickets · estimated 6 h · **0 generations** · base `v4.3.17`
(`3a87168`) · this act · `examples/predicciones-v101-resultado.json` ·
`examples/release-v101.json` · `docs/operations/traspaso-p102.md`.

## 1 · The round in one paragraph

The round set out to answer whether the tissue loses to a single cell in both categories and whether
its control had ever been exercised. **Both answers are yes and neither one is comfortable:** the
tissue loses `matematicas` by **−0,1967** and `razonamiento` by **−0,1903**, both wider than the
instrument's own resolution, and the shuffled control sits at **−0,1904** against a real **−0,3029** —
so `R121` retires the axis. Against that, the round found the confidence the contract needs
(**AUC 0,8021**, **zero generations**), measured where concurrency stops paying (**four slots**), and
closed two of the four defects that keep a second machine away. Capacity does not move: **70,44**,
**0,48** under R38. **The release is a patch.**

## 2 · The seven predictions, one per row (R12, R73, R75)

Read from their artefacts. The verdict lives **outside** the seal, in
`examples/predicciones-v101-resultado.json`, which cites
`f968f3082fbe5ff309a1a974d8f236d9d962a3df8f537cb01b23e597ca8875e5`. Injecting it inside would change
the hash and destroy the proof that the predictions were written first — `--autoprueba` demonstrates
exactly that.

| # | prediction | measured | verdict |
| ---: | --- | --- | --- |
| **P1** | the tissue wins ≥ 1 of 2 categories | 0 of 2: −0,1967 and −0,1903, both past the resolution | **falsada** |
| **P2** | the control separates: real > 0 and shuffled = 0 | real **−0,3029**, shuffled **−0,1904** | **falsada** |
| **P3** | the node does not hang on a mute sidecar | 30,0 s deadline, falls to Jaccard, `caidas = 1`, `servidas = 0` | **cumplida** |
| **P4** | the mean log-probability separates with AUC ≥ 0,65 | **0,8021** [0,7683, 0,8361] | **cumplida** |
| **P5** | the four multi-node defects reproduce with two simulated nodes | 0 of 4 at node level; 4 of 4 verified in code; 2 closed with test | **falsada** |
| **P6** | closing capacity ≥ 70,92 and `v4.4.0` | **70,44**, missing 0,48 | **falsada** |
| **P7** | the 980 pending close at 0 | 40 spent, 940 returned with reason, **80 pending** | **falsada** |

**2 cumplidas · 5 falsadas · 0 indeterminadas.** The five falsations are published with their tables,
which is what R11 asks for and what a round that only counted wins would have hidden.

## 3 · The three falsations that were instructive rather than disappointing

- **P2 falsified on both halves** and it is the most valuable result of the round. The prediction
  expected the real signal to be positive and the shuffled one to be zero. The real signal is
  **negative** and the shuffled one is **not zero**: the axis was not merely absent, it was
  **inverted**, and the control caught it. That is a control doing its job.
- **P5 falsified as a consequence of honesty.** A second process on this host shares clock, PID space
  and filesystem, so it cannot exhibit a scheme mismatch or a protocol disagreement. Simulating what
  it cannot reach would have been the inverse of R10.
- **P7 falsified at 80, not at 900.** The distinction matters: a round that returned 940 blocks with a
  written reason reduced the debt by **96 %** and still did not reach zero, and R124's ceiling of 500
  is cleared.

## 4 · The tickets

| ticket | state | artefact | what was done | figure |
| --- | --- | --- | --- | --- |
| **T65** | cerrado | `examples/predicciones-v101-resultado.json` | the seven predictions one per row, read from their artefacts, with the seal cited and untoched | 2 cumplidas / 5 falsadas |
| **T66** | cerrado | `rounds/v101/ledger.json` | the counter: 7 phases, 72 tickets, every phase `cerrado` with its act and its `--verificado-con` | 72 of 72 |
| **T67** | cerrado | `docs/operations/real-progress.md` | the language census **measured, not touched** (R170): the round added no Spanish document above the threshold and no figure changed with the language | 0 nuevas por encima |
| **T68** | cerrado | `examples/release-v101.json` | capacity at close **70,44**, shortfall **0,48**, and the decomposition of a delta that is exactly zero | 70,44 / 70,92 |
| **T69** | cerrado | `scripts/verify.sh` | the four gate numbers in the same commit and the fourth **derived** | 176 / 171 / 169 / 164 |
| **T70** | cerrado | `docs/operations/traspaso-p102.md` | the handover with **five** items, each with owner, date and closing criterion | 5 open, ceiling 15 |
| **T71** | cerrado | `examples/release-v101.json` | the release decision with the arithmetic in front, and the **purchase** condition published beside it (R171) | patch `4.3.18`, not `v4.4.0` |
| **T72** | cerrado | `examples/release-v101.json` | the tag is checked with `git ls-remote`, never with a pipeline's exit code | 0 tags created this round |

**Totals: 8 `cerrado` · 0 `falsado` · 0 `propuesta_con_ADR` · 0 `abierto` · 0 `prohibido`.**

## 5 · Why the delta is zero, and why that is three different zeroes

Publishing «Δ = 0,00» alone would hide that three separate things happened and none of them touched
the formula. The decomposition:

| what | points | why zero |
| --- | ---: | --- |
| the versatility axis retired by its control | **0,00** | it already read `entra_en_la_formula: false` since round 88: it could not fall further |
| the log-probability identified as the confidence | **0,00** | the AUC is measured and **not wired**: `calibracion` reads an ECE, not an AUC. Wiring it in the round that measures it is self-certification (R169) |
| two multi-node defects closed | **0,00** | no item counts closed defects; `nodos_fisicos` is still 1 of 3 |

**A round can be useful and pay nothing.** The 0,48 that R38 needs is not in this round's artefacts:
it is in a `uname -a` and in a wire that does not exist yet.

## 6 · The two conditions, published together (R171)

| | release | purchase |
| --- | --- | --- |
| rule | R38: ≥ 68,92 + 2,00 = **70,92** for `v4.4.0` | ADR 0061 condition A: **≥ 80 %** |
| measured | **70,44** | **70,44** |
| missing | **0,48** | **9,56** |
| met | no | no |
| decision | **patch** `4.3.18` | **do not buy**, except by condition B |

Neither condition is relaxed, and the purchase condition is not lowered because the release condition
happened to be close.

## 7 · The closing checks

- `bash scripts/verify.sh` → **176 steps**, the four numbers travelling together, the fourth derived.
- `python scripts/predicciones-v101.py --verifica` → exit 0, seal intact, verdict outside it.
- `python scripts/check-fase.py N` → green for phases **0 through 6**.
- `python scripts/logprob-v101.py --escribe` → reproducible: seed 101, 2 000 bootstrap replicas.
- `python scripts/concurrencia-v101.py --mide` → reproducible within the declared **368,307 ms** band.
- `cargo test -p hecate_node --bins -- ident_ficador_de_replica` → 3 passed;
  `cargo test -p mesh_quality --lib -- lado mudo plazo` → 2 passed;
  `cargo clippy` on both crates → **0 warnings**.
- `python scripts/rojo-reglas-v101.py` → **5 of 5** rules bite.

## 8 · Budget (R124, R166)

| concept | value |
| --- | ---: |
| inherited pending at the open | 980 |
| declared by this round | 80 |
| spent | **40** |
| returned with a written reason | **940** |
| **pending at the close** | **80** |
| R124's ceiling | 500 — cleared |
