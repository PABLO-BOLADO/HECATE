# Push cadence · round 103 · the clock, the flag and the count

> **R127** ([ADR 0158](../adr/0158-push-cadence.md)), **R128**
> ([ADR 0160](../adr/0160-commit-per-phase.md)) and **R132**
> ([ADR 0164](../adr/0164-ticket-ceiling.md)). **R109** and **R110** stay intact: `git push`
> **is** the gate, and `EXIT=0` only counts with the last step green.
>
> **Round 103 · 19 November 2026 · base `v4.3.20` (`e0cefc6`).**

## 1 · What the round keeps

One commit per ticket (R4), the gate from a worktree over the commit (R122), `preflight.sh` before
every commit (R127), and a `sha` in the ledger written **after** the push (R129, obligation 5).
Three pushes: after phase 3, after phase 6, and the release push.

**The ledger is written by a declared generator, not by hand.** `rounds/v103/ledger.json` is written
by `scripts/ronda-v103-ledger.py` (`--escribe`, `--cierra-fase N --sha X --real-h H`, `--check`) and
read by `scripts/estado-ronda.py --ronda 103`, which prints the phase, the ticket and the literal
next command. **The ledger wins over memory**: when the context runs out, §6.15 of the round says to
update the ledger before committing and then ask the reader, not to remember.

**`HECATE_FAST=1` is legitimate locally and `verify.sh` aborts if it runs with `VERIFY_HOOK=1`: the
step it skips is always the one that was needed.**

> **The rule, in the words the gate greps for** (R170.2: a gate literal is not translated — a
> translated search string does not turn a step red, it leaves it **blind**):
>
> **R127 · `HECATE_FAST` prohibido.** `verify.sh` refuses to run with `VERIFY_HOOK=1` and
> `HECATE_FAST=1` together, because that combination means someone tried to push with the shortcut.

## 2 · The nine phases

| fase | tickets | work | est. h | real h | sha | preflight (ms) |
| --- | --- | --- | ---: | ---: | --- | ---: |
| **Fase 0** | 6 | open without believing anything: inventory, frozen capacity, sealed predictions, ledger | 5 | 0.01 | `4858c41` | 3222 |
| **Fase 1** | 6 | the formula reads the round from the tree: derived round, constant removed, age republished | 6 | 0.9 | `c69c892` | 3105 |
| **Fase 2** | 6 | no axis enters by omission: capability and versatility artifacts declare the flag, absence is red | 6 | 0.7 | `622e56d` | 3289 |
| **Fase 3** | 6 | the 0,08 charged with a retired judge: audit, rewire to round 102, publish the drop | 6 | 1.1 | `b23dc26` | 3347 |
| **Fase 4** | 5 | the item that counts machines, not documents: tuple by `uname -a`, source names only real files | 4 | 0.9 | `12b89eb` | 3551 |
| **Fase 5** | 7 | the document a new agent reads: rewrite, step 196, its red, the shape, `docs/verify.md` | 8 | 1.4 | `b63b046` | 3829 |
| **Fase 6** | 6 | superseded, orphan and the split: reasons, frozen artifacts, reusable ledger, the nine open items | 6 | 1.2 | `0f1be21` | 3385 |
| **Fase 7** | 5 | does the engine return confidence: the probe, its instrument, the proposal or the falsation | 5 | 0.6 | `0f1be21` | 3385 |
| **Fase 8** | 5 | close: cascade, language, the gate on the commit, the patch release, the closing block | 6 | 0.35 | `b53dd1b` | 3436 |
| **total** | **52** | | **52** | — | | |

`real_h` is the git clock between the phase's first and last commit. **Phase 0 reads 0.01 h because
its two commits landed 25 s apart**: the wall time of the session is not in that instrument, and it
is published as it is rather than replaced by the estimate (R129, obligation 4).

## 3 · Why this document exists before the first push

The round 91 and 92 both died in the gate's step 106 because `docs/operations/cadencia-v<N>.md`
did not exist yet. R127 needs it to have **one row per phase the ledger declares**, so writing it
at phase 0 is cheaper than discovering it 40 minutes into a push.

## 4 · The order of the cascade

After the **last** `.md` of a phase, in this order and never in another:

```
git add -A
bash scripts/count-tests.sh
.venv/Scripts/python.exe scripts/build-corpus-split.py
.venv/Scripts/python.exe scripts/sync_metrics.py
.venv/Scripts/python.exe scripts/check_metrics.py
.venv/Scripts/python.exe scripts/alcance-idioma-v99.py --mide
```

Skipping `build-corpus-split.py` is what killed the round 100's gate: the corpus manifest is another
artifact and nothing crosses it with the tree except two tests.
