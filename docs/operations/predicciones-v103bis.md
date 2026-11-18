# Prompt 103-bis · the eight predictions, sealed before the first edit of production code

**Date of the seal:** 2026-11-18 · **branch:** `codebis-103` · **base:** `main` at `67f3f73`
(`v4.3.19`) · **seal:** `examples/predicciones-v103bis-sello.json` · **verdicts:**
`examples/predicciones-v103bis-resultado.json`, outside the seal (R12, R72).

The eight predictions are the brief's own, translated and not reworded: translating does not change
a figure. The seal is the SHA-256 of this file with line endings normalised to LF.

## What was already known when this was sealed

The brief seals the predictions in its ticket T13, **after** the consolidation of the tree (T1–T9).
The holder ordered the consolidation first and by hand, so two of the eight were observed before the
seal existed. They are published here as what they are, and they are not counted as predictions:

| id | already observed | what was observed |
| --- | --- | --- |
| P1 | yes | the two branches entered `main` by insertion, not by merge; `cargo test --workspace --locked --no-fail-fast` gave 1470 passed, 0 failed, 6 ignored |
| P2 | yes | 12 reviews over three tied cells: 4 / 6 / 2, the same on repetition |

P3 to P8 were sealed before any file under `crates/`, `python/` or `scripts/` was edited on this
branch.

## The predictions

**P1.** The merge of `codebis-102` leaves `cargo test --workspace --locked` **green with zero reds**,
and the count goes from 1468 to ≥ 1469 once `revisor` is closed.

**P2.** After D6, no cell receives more than **0,60** of the reviews in 12 reviews, and the
distribution is stable when the same seed is repeated.

**P3.** Pool v103 declares **≥ 8 types and ≥ 7 brands**, with **3 MoE**, and `cumple_r173` is still
`true`.

**P4.** The four new adapters (API with a key, `py_torch` for SAM, `py_torch` for LAM, encoder MLM)
answer **3 of 3** smoke tasks each: 12 of 12.

**P5.** At least **2 of the 3 MoE** beat `smollm2-135m` on the bank, and at least **1** stays within
3 points of `llama-3.2-3b`.

**P6.** Composition B (diversity + fusion by support) beats A (majority, k = 2) by **≥ 2 tasks** on
the 140, and the confidence interval of the difference **does not include 0**.

**P7.** The expert overlap between `olmoe-1b-7b` and `granite-3.0-3b-a800m` is **< 0,80**; if it is
not, one of the two is retired and publishes `duplicada_por`.

**P8.** Capacity **does not fall below 70,44**, and if the confidence contract turns out to be
collectable, it rises to 73,44.

## How each one is falsified

| id | falsified when | measured by |
| --- | --- | --- |
| P3 | the pool file declares fewer than 8 types, fewer than 7 brands, a number of MoE other than 3, or `cumple_r173: false` | the pool validator over `examples/pool-v103.json` |
| P4 | any adapter answers fewer than 3 of its 3 smoke tasks, **or cannot be run at all** | the smoke run, `n = 3` per adapter |
| P5 | fewer than 2 MoE beat `smollm2-135m`, or none is within 3 points of `llama-3.2-3b` | `examples/moe-v103.json`, `n = 140` per cell |
| P6 | B − A < 2 tasks, or the interval of the difference includes 0 | the interleaved A/B on the 140 tasks |
| P7 | overlap ≥ 0,80 and neither cell is retired | `examples/expertos-uso-v103.json`, 40 of 140 tasks |
| P8 | `python scripts/compute-capacity.py` prints less than 70,44 | the formula, unchanged |

A prediction that cannot be measured in this round is not left open: it closes `falsado` with the
reason and the dated route, and it is not measured again without reopening its decision (R14).
