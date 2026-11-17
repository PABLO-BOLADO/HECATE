# ADR 0250 · The laboratory declares its split and the oversubscription cost

- **Status:** Accepted
- **Date:** 2026-11-17
- **Round:** 100 (phase 3)
- **Rules:** R192, R11, R164, R176

## 1 · The decision

**Every parallelism experiment publishes, per arm, `tokens_s_individual`, `tokens_s_agregado`,
`n_celulas`, `reparto` and `sobrecoste_pct` against the sum of the individual rates.** If the
aggregate goes down, the drop is published (`R11`) and **nothing is wired** (`R164`).

## 2 · The defect it closes

«Run the models in parallel» can make the aggregate **worse**. Two processes competing for the same
VRAM, the same memory bus and the same cores split a resource that was already exhausted, and the
aggregate alone cannot tell that apart from a win — because there is no aggregate without the
individuals to compare it to.

## 3 · What it obliges

- The five figures per arm, present and **`null`** before measuring: a `null` is a declared absence, a
  missing key is a check that cannot see it.
- The arms are declared **before** powering any of them, including a **negative control** that is
  expected to lose.
- `sobrecoste_pct = 100 × (sum of individuals − aggregate) / sum of individuals`.

## 4 · Verification

`python scripts/laboratorio-v100.py --declara` writes the arms with their five nulls;
`--dos-procesos`, `--concurrencia` and `--tres-celulas` fill them;
`python scripts/check-rules.py --solo-laboratorio` fails when an arm has no `sobrecoste_pct`.

## 5 · The measured result

| arm | aggregate against the best alone | oversubscription cost |
| --- | ---: | ---: |
| two processes, GPU + CPU | **0,341×** | 72,13 % |
| three cells of different shapes | — | 76,05 % |
| eight requests in flight, **one** engine | **3,834×** | — |

**Adding processes to this machine subtracts; adding requests in flight multiplies.** The rule is the
same in both cases: publish the individual next to the aggregate, or the number cannot tell you which
one you got.

## 6 · What it does not decide

It does not set a threshold for adopting parallelism. It requires the comparison to exist before the
decision is argued.
