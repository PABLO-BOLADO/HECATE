# Apertura v103 — the tree as it was opened

Round 103, prompt 103. Base `v4.3.20`. This document freezes the state **before** any edit so the
delta of the round can be demonstrated and an inherited defect can be told apart from a new one.

Round: **103**. Base commit: **`e0cefc6`**. Capacity at opening: **70,44**.

## 1. The six values (T1)

| what | value | command |
| --- | --- | --- |
| `HEAD` | `e0cefc69faebc16c71c10f0727b4f77b90a4914e` | `git rev-parse HEAD` |
| `origin/main` | `e0cefc69faebc16c71c10f0727b4f77b90a4914e` | `git ls-remote origin refs/heads/main` |
| tag | `v4.3.20` | `git describe --tags` |
| branches | one (`main`) | `git branch -vv` |
| worktrees | one | `git worktree list` |
| working tree | clean (0 lines) | `git status --porcelain` |

`.git` is a 42-byte pointer to `C:/Users/josep/Projects/hecate-git` (`git rev-parse --git-dir`).

### Literal outputs

```
$ git rev-parse HEAD
e0cefc69faebc16c71c10f0727b4f77b90a4914e

$ git ls-remote origin refs/heads/main
e0cefc69faebc16c71c10f0727b4f77b90a4914e        refs/heads/main

$ git describe --tags
v4.3.20

$ git branch -vv
* main e0cefc6 [origin/main] chore(metrics): the cascade of prompt 103-bis -- v4.3.20, 190 steps, 1487 Rust tests, 1031 Python tests, 1076 docs

$ git worktree list
C:/Users/josep/Projects/hecate-git  e0cefc6 [main]

$ git status --porcelain
            (no output — 0 lines)
```

## 2. `examples/metrics.json`

| field | value |
| --- | ---: |
| `version` | `4.3.20` |
| `next_version` | `4.4.0` |
| `rust_tests` | 1487 |
| `python_tests` | 1031 |
| `verify_steps` | 190 |
| `verify_steps_without_rust` | 185 |
| `docs_count` | 1076 |
| `adr_count` | 255 |
| `control_plane_crates` | 10 |
| `quality_bench_tasks` | 140 |

## 3. The capacity, frozen

`examples/capacidad-v103-apertura.json` is the verbatim `--json` output of
`scripts/compute-capacity.py` at opening.

```
capacidad = 70.44
ronda_actual = 94
suma_pesos = 1.0
n_items = 25
```

The five items this round touches, exactly as the formula charges them:

| item | weight | state | contributes | fuente |
| --- | ---: | ---: | ---: | --- |
| `capacidad_solo_tejido` | 0,06 | 0,5000 | 0,0300 | `examples/eje-capacidad-v95.json` — **`[sin flag: cuenta como true]`** |
| `nodos_fisicos` | 0,05 | 0,3333 | 0,016667 | `docs/operations/jetson-formateado.md + laptop-formateado.md (uname -a real)` |
| `calibracion` | 0,04 | 0,6701 | 0,026804 | `examples/intelligence-scaling.json -> N=3 …calibracion` |
| `robustez_en_dificil` | 0,04 | 0,5255 | 0,021020 | `examples/intelligence-scaling.json -> N=3 …robustez` |
| `versatilidad` | 0,02 | 0,0000 | 0,000000 | `examples/eje-versatilidad-v87.json -> banco … (banco ciego sellado)` |

## 4. The gate, counted (T3)

```
$ grep -nE 'STEP_TOTAL=' scripts/verify.sh
108: STEP_TOTAL=190
201: STEP_TOTAL=$((STEP_TOTAL - STEPS_DE_RUST))
204: STEP_TOTAL=$((STEP_TOTAL - STEPS_DE_PYTHON))

STEPS_DE_RUST=5
STEPS_DE_PYTHON=7
```

The four numbers travel together and the fourth is derived:

$$190 \;;\quad 190-5=185 \;;\quad 190-7=183 \;;\quad 190-5-7=\mathbf{178}$$

`docs/verify.md` has **190** numbered rows (`grep -c '^| *[0-9]+'`), matching the 190 steps.

## 5. The rules and the ADRs (T5)

- Distinct rules registered in `scripts/check-rules.py` (by docstring `"""R<n>:`): **136**.
- Highest rule number: **R210**. Next free: **R211**.
- Last ADR: `0264-release-decision-v103-a-patch-because-the-capacity-did-not-move.md`.
- Next free ADR: **0265**.
- `verify.sh` runs **91** distinct `--solo-*` rule flags.

## 6. The three facts of the round, reproduced before touching a line

Each is reproduced with its command; the evidence is in `docs/operations/hallazgos-v103.md`.

| fact | reproduced | evidence |
| --- | --- | --- |
| **H1** the formula's clock is stopped at 94 | yes | `scripts/compute-capacity.py:302` → `RONDA_ACTUAL = 94`; `--json` → `ronda_actual: 94` |
| **H2** an axis enters the formula by omission | yes | `eje-capacidad-v95.json` has no `entra_en_la_formula`; source prints `[sin flag: cuenta como true]`; `eje-versatilidad-v87.json` declares `true` with `desenlace: fragil` |
| **H3** the machine item counts documents, and names a file that does not exist | yes | `nodos_fisicos()` counts `jetson-formateado.md + laptop-formateado.md`; `laptop-formateado.md` does not exist; `jetson-formateado.md` has 0 `uname -a` matches; state is 1 of 3 |

## 7. Registry state

- `rounds/` stops at `v99`: **six rounds without a ledger** (100, 101, 102, 103-bis, and this 103).
- `docs/operations/traspaso-p104.md` exists (written by 103-bis) and is **not** edited this round (R123).
- `.github/copilot-instructions.md` still describes version `4.3.6`, capacity `68,92`, rules up to
  `R179`, and «165+6 = 171» — four rounds stale. See `hallazgos-v103.md`.
