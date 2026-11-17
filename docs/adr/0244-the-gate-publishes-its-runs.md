# ADR 0244 · The gate publishes how many times it runs per push

- **Status:** Accepted
- **Date:** 2026-11-17
- **Round:** 100 (phase 3)
- **Rules:** R186, R110

## 1 · The decision

**The repository publishes `cuantas_corridas_por_push` with the launch path it used, and the path
that costs two runs is named.** A prohibition on `HECATE_FAST` cannot be audited afterwards; a
declaration of the run can.

## 2 · The defect it closes

`scripts/gate-worktree.sh --push` runs the gate in the worktree **and** leaves the `pre-push` hook to
run it again. Round 99 measured **65 + 65 minutes** per push, and the second run adds no check the
first one did not do. Meanwhile `.github/copilot-instructions.md` told the operator to use exactly
that path.

A gate is not only what it checks: it is also **what it costs**, because a gate that costs two hours
per push is a gate that gets skipped.

## 3 · What it obliges

- `examples/corridas-puerta-v100.json` publishes both paths with their number of runs.
- The last measured run publishes its **last numbered step** and whether it reached `[N/N]`
  (`R110`): `EXIT=0` on a log that stopped at step 156 is not a green.
- The instruction the repository gives the operator names the path with **one** run:
  `git push` on a clean tree.

## 4 · Verification

`python scripts/corridas-puerta-v100.py --log <log>` prints the path, the run count and the step the
log reached. `python scripts/check-rules.py --solo-corridas-de-la-puerta` reads the artefact.

## 5 · What it does not decide

It does not remove the worktree: `R122` requires the gate to run on the **commit** and not on the
moving working tree, and that is still true. What it removes is running the gate **twice** for one
push.
