# Phase 14 · The device budget, and the desktop that survives it — closing record

> **Round 99 · the silicon half.** T119–T126. Rules R126 (a resolution is declared), R11 (a fall is
> published) and R188 (a `Declared` field does not decide).
> **Zero generations**: everything here is a host measurement, not an inference.
>
> Verification: `python scripts/check-fase.py 14`

## 1 · What the phase asked, in one line

Declare what the machine keeps for itself before a cell gets anything, then **measure whether the
machine actually survives** an engine that saturates its share — instead of assuming it does because
`host_guard.rs` has thresholds.

## 2 · The budget, with the subtraction executed

| resource | the machine | reserved | assignable | the subtraction |
| --- | ---: | ---: | ---: | --- |
| VRAM | 6 113 MiB | **1 500 MiB** | **4 613 MiB** | `6113 − 1500 = 4613` |
| RAM | 63,49 GB | **32,0 GB** | **31,49 GB** | `63,49 − 32,0 = 31,49` |
| threads | **16 physical** | **4** | **12** | `16 − 4 = 12` |

**`lo_impone_algun_codigo: false`, and the artifact says why**: `host_guard.rs` decides
`Continue`/`Downgrade`/`Pause` from a `current_load` that its caller supplies, with thresholds
0,70 / 0,80 / 0,85, and its own docstring records that it imposes **no operating-system limit**
(`cgroups`, `Job Objects`, `nice`). **The budget is measured, not guaranteed**, and pretending
otherwise would be the exact defect this project keeps finding.

## 3 · The three moments, measured

The engine ran on the card (`--n-gpu-layers 99`, `--threads 12`, `--parallel 4`) while 48 requests
were issued at it. **48 answered, 2 304 tokens, 183,25 tok/s aggregated.**

| figure | before | during | after |
| --- | ---: | ---: | ---: |
| RAM in use | 35,10 GB | **35,96 GB** | 34,68 GB |
| VRAM in use | 0 MiB | **508 MiB** | 0 MiB |
| VRAM free | 5 876 MiB | **5 369 MiB** | 5 876 MiB |
| CPU load | 0,4678 | **0,5543** | — |
| fixed work, median | 15,58 ms | **18,49 ms** | — |

**The engine's own footprint: 0,86 GB of RAM, 508 MiB of VRAM, +0,087 of CPU load.** And it gave the
VRAM back when it stopped: 5 369 → **5 876 MiB**, the same as before.

## 4 · P7 fails, and the mechanism is not the cell

```text
$ python scripts/dispositivo-v99.py --veredicto
  P7: no_cumple · ['la RAM libre bajo de la reserva: 27.53 GB < 32.0 GB']
```

**The clause that fails is RAM free below the 32 GB reserve — and it was already failing before the
engine started.** 28,39 GB free at baseline with the operator's desktop, this agent's editor and its
browser open: **35,10 GB already in use.** The reserve was declared against the machine's *total* RAM,
not against what a working machine leaves free.

| reading | criterion | verdict |
| --- | --- | --- |
| **P7 as declared** | RAM free ≥ 32 GB **and** VRAM free ≥ 1 500 MiB **and** the fixed work stretches < 50 % | **`no_cumple`** — RAM free 27,53 GB |
| **the marginal cost of the cell** | the cell does not consume more than its reserve | **`cumple`** — 0,86 GB of RAM, 508 MiB of VRAM |

**Both are published and the second does not replace the first.** The reserve stays at 32 GB and the
P7 verdict stays `no_cumple`; lowering the threshold now would be moving the bar after seeing the
number, which is the defect R11 and R176 exist to prevent. What the decomposition says is the
diagnosis: **the cell did not break the reserve — it found it broken.**

**The consequence is published with its price:** this machine has no RAM headroom for three cells at
the declared reserve, and that is a finding about the **budget**, not about the engine. The next round
that wants three cells in parallel either raises the machine or measures the reserve against
*available* memory at baseline instead of against total.

## 5 · The proxy for "the desktop answers", and its resolution

"The desktop survives" cannot be measured — it is a person's experience (R125). What was measured is
the **scheduling latency of a fixed piece of work**: 400 000 integer operations, five times idle and
three times under load.

```text
idle      : median 15.58 ms · min 15.35 · max 15.82 · range 3.09 %
under load: median 18.49 ms · min 18.40 · max 19.50 · range 5.94 %
resolution declared: 0.47 ms (the spread of the idle runs, R126)
stretch measured   : 2.91 ms = 18.68 %
threshold declared : 50 % of the idle median
```

**The stretch is real and it is published**: **+18,68 %** of scheduling latency, which is **6,2 times**
the instrument's resolution — so it is an effect and not noise.

**The threshold is policy and it says so.** A desktop that loses more than **half** its scheduling
speed is not answering; below that it is background load. It is written in the generator as
`UMBRAL_DEL_ESCRITORIO_PCT = 50.0`, with the measured percentage published beside it, **so a reader
can disagree with the threshold without having to recompute it** — which is the difference between a
declared policy and a number chosen to pass. 18,68 % < 50 % → the clause passes.

**The first version of this criterion was nearly unfalsifiable** and it is worth writing down: it
demanded the stretch be smaller than the *idle median itself*, i.e. the machine would have to be twice
as slow to fail. 18,68 % would have passed against a bar that no plausible load could cross. The
criterion was tightened **before** the verdict was published, and the tightening made the test
stricter, not laxer — which is the only direction in which changing a threshold after seeing a number
is allowed.

**What this proxy does not measure, in the artifact's own words:** a thread doing integer arithmetic
is not a desktop. It does not measure the browser, the compositor, disk latency or the keyboard. It
measures **scheduling latency of one CPU task**, which is the only part of "the machine still
answers" that can be timed without a person in the chair.

## 6 · What `host_guard` would have decided, with the figures measured

| threshold (`host_guard.rs`) | value | measured under load | would fire? |
| --- | ---: | ---: | :---: |
| cpu downgrade | 0,70 | **0,5543** | no |
| memory downgrade | 0,80 | **0,5664** | no |
| cpu pause | 0,85 | 0,5543 | no |
| memory pause | 0,90 | 0,5664 | no |

**Verdict: `Continue`.** The guard would not have throttled, and with these figures it is right: the
engine took one twelfth of the threads and 508 MiB. **The guard was never the mechanism that kept the
machine alive** — the `--threads 12` reserve was. That is the phase's useful finding: the concession
that works is the one applied **before** the engine starts, not the one decided while it runs.

## 7 · The threads, and why the physical ones

| | value |
| --- | ---: |
| physical cores | **16** |
| logical processors | **16** |
| SMT | **false** |
| to the engine | **12** |
| to the operator | **4** |

`hal.rs` says *"hilos de CPU utilizables (núcleos físicos, no lógicos)"*, and on this 255H the two
counts coincide, so the distinction costs nothing today — and it is still the right field, because the
next machine will have SMT and giving an engine the logical count is the mistake that makes it slower.

## 8 · What this phase does not claim

- **It does not claim P7 passed.** It failed, and the failure is published with its cause.
- **It does not claim the budget is enforced.** `lo_impone_algun_codigo: false`; no `Job Object`, no
  `cgroup`, no `nice`. What keeps the machine alive is the flag passed to the engine.
- **It does not claim capacity moved.** Capacity is **70,44** at the opening and at the closing of this
  phase: `presupuesto_dispositivo` is not one of the 25 items of the formula.
- **It does not claim three cells fit.** The marginal reading says one cell fit in its budget; the
  strict reading says the machine has no headroom for three.

## 9 · The eight tickets

Every row cites the artifact that exists on disk. **T126 closes `falsado`, and that is the honest
state**: the ticket asked whether the budget was respected, and the answer measured is no — with its
table in §4. A reserved figure that turns out to be unsatisfiable is a finding, not a failure of the
work, and R51 allows it to close falsified as long as the measurement travels with it.

| ticket | estado | artefacto | what it settled, with its figure |
| --- | --- | --- | --- |
| **T119** | cerrado | examples/presupuesto-dispositivo-v99.json | the three reserves as constants, subtraction executed: **6113−1500=4613 MiB** · **63,49−32,0=31,49 GB** · **16−4=12 threads** |
| **T120** | cerrado | examples/presupuesto-dispositivo-v99.json | the machine before: RAM **35,10 GB in use**, VRAM **0 MiB**, CPU **0,4678**, fixed work **15,58 ms** |
| **T121** | cerrado | examples/presupuesto-dispositivo-v99.json | the machine during, 48 requests saturating it: RAM **35,96 GB**, VRAM **508 MiB**, CPU **0,5543**, fixed work **18,49 ms** |
| **T122** | cerrado | examples/presupuesto-dispositivo-v99.json | the machine after: RAM **34,68 GB**, VRAM **0 MiB** — the card was given back, **5 876 MiB free** |
| **T123** | cerrado | examples/presupuesto-dispositivo-v99.json | P7 measured: the desktop answered, **+18,68 %** of scheduling latency against a declared 50 % bar |
| **T124** | cerrado | examples/presupuesto-dispositivo-v99.json | threads: **16 physical, 16 logical, no SMT**; **12** to the engine, **4** to the operator |
| **T125** | cerrado | examples/presupuesto-dispositivo-v99.json | the guard against the measurement: cpu **0,5543 < 0,70**, memory **0,5664 < 0,80** → it would say **Continue** |
| **T126** | falsado | examples/presupuesto-dispositivo-v99.json | the verdict: **`no_cumple`** — RAM free **27,53 GB < 32,0 GB reserved**, and it was already failing at baseline with **28,39 GB** |
