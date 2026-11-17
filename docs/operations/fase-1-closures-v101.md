# Phase 1 · The tissue against the best cell — closing record

> **Round 101 · PROMPT 101.** T9–T24. Rules R3, R11, R106, R121, R126, R142, R169, R173, R175.4,
> R184, R196.
> **40 generations** (20 `matematicas` + 20 `razonamiento`, the new cell's answers).
>
> Verification: `python scripts/check-fase.py 1`

## 1 · What the phase asked, in one line

Can the tissue beat `llama-3.2-3b` in one of the two categories **without the bar rising with it** —
and, win or lose, **does its negative control separate**?

## 2 · The answer, in one line

**No, and no.** The tissue loses in both categories (`0 of 2`), and the control — exercised for the
first time in the round's history — comes out **`artefacto`**: shuffling the task label makes the
tissue look **better**, so part of the deficit belongs to the bank's pairing and not to the
composition. R121 retires the axis and its 0,02 weight **is not redistributed** (ADR
[0257](../adr/0257-the-versatility-axis-is-retired-by-its-own-control.md)).

## 3 · The tickets

| ticket | estado | artefacto | what | figure |
| --- | --- | --- | --- | --- |
| **T9** | falsado | `examples/versatilidad-v101.json` | the ablation, re-measured before adding anything | `llama-3.2-3b` **is** still the best cell, but its note is **0,7157**, not round 88's 0,7446 |
| **T10** | falsado | `examples/versatilidad-v101.json` | the starting delta, with its resolution | Δ **−0,1967** / **−0,1903** · minimum detectable **0,1995** / **0,2003**: round 88's deltas did not reach theirs |
| **T11** | cerrado | `examples/nicho-v101.json` | the specialist's niche, declared before it is built | `qwen2.5-coder-1.5b` · niche: **arithmetic written as an expression** |
| **T12** | cerrado | `examples/pool-v101.json` | the specialist in the pool, with its models | **7 cells · 7 models · 3 families · 0 repeated quantisations** (R173) |
| **T13** | cerrado | `examples/generaciones-matematicas-v101.json` | its 40 answers in the two banks | **40** · `backend: cuda` · `n_gpu_layers: 99` (R184) |
| **T14** | falsado | `examples/versatilidad-v101.json` | the tissue recomposed, with and without the new cell | without **0,5190 / 0,3153** · with **0,3160 / 0,2995** |
| **T15** | cerrado | `examples/versatilidad-v101.json` | who is the best cell now | `llama-3.2-3b`, **0,7157** and **0,5057**, and **it is not the new one** |
| **T16** | falsado | `examples/versatilidad-v101.json` | the delta per category and the count of wins | `ganadas: []` · state **0,0000** · the item's 2,00 points are **not** collected |
| **T17** | falsado | `examples/versatilidad-v101.json` | the negative control, exercised for the first time | real **−0,3029** · shuffled **−0,1904** · drop **−0,1125** → **`artefacto`** |
| **T18** | cerrado | `examples/versatilidad-v101.json` | R121 decides | **`retirado_por_su_control`** · `entra_en_la_formula: false` · weight **not** moved |
| **T19** | cerrado | `docs/adr/0257-the-versatility-axis-is-retired-by-its-own-control.md` | the axis ADR, with its table | mechanism in the title · 2 rows · control with its three numbers |
| **T20** | cerrado | `examples/rojo-reglas-v101.json` | the R196 check, demonstrated red | **5/5 `EXIT=1`**, `todas_muerden: true` |
| **T21** | cerrado | `docs/operations/real-progress.md` | the canonical figure, with the fall if there is one | capacity **70,44 → 70,44** · ceiling **22,56 → 20,56** |
| **T22** | cerrado | `docs/operations/fase-1-closures-v101.md` | the mechanism's name, in the act's row | §5, and it is not «the tissue improved» |
| **T23** | falsado | `examples/versatilidad-v101.json` | the partial: P1 holds and P2 does not | **P1 falsified · P2 falsified**: the axis did not measure what it claimed |
| **T24** | cerrado | `docs/operations/fase-1-closures-v101.md` | the phase publishes its own shortfall | §6, with the date and what would close it |

## 4 · The measurement, in full

Twenty tasks per category, six existing cells' answers from round 88's sealed dump, one new cell
generated here. Same judge, same bank, one session — the two rows are **interleaved**, which is R3.

| category | best cell | note | tissue **without** | tissue **with** | Δ without | Δ with | resolution |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `matematicas` | `llama-3.2-3b` | 0,7157 | 0,5190 | 0,3160 | **−0,1967** | **−0,3997** | 0,1995 / 0,1256 |
| `razonamiento` | `llama-3.2-3b` | 0,5057 | 0,3153 | 0,2995 | **−0,1903** | **−0,2062** | 0,2003 / 0,1335 |

## 5 · What made the tissue lose — named, not excused (R169)

Two mechanisms, and neither is «the tissue is worse in general»:

1. **The composition dilutes.** The rule is self-consistency: the most repeated answer wins, and
   without a majority the most confident one does. A seventh voter with a different answer
   distribution **breaks majorities that six voters used to reach**. Adding the cell made the tissue
   fall from **0,5190 to 0,3160** in `matematicas` — a fall of **0,2030**, larger than the
   resolution. A cell that cannot win alone can still destroy a majority.
2. **The bar did not rise, and that is the phase's one success.** The trap declared at open was that
   adding a cell improves the best cell, so a win could be bought by lifting the bar. The new cell is
   1,5B against the bar's 3B and `llama-3.2-3b` stays exactly at **0,7157** and **0,5057** with the
   pool at seven. The loss is the composition's, not the bar's.

## 6 · The phase's own shortfall (T24, R174)

**0 of 2 categories, and 2,00 points of margin not collected.** What would close it, with a date:

| what | criterion | date | what happens if it fails | cost |
| --- | --- | --- | --- | --- |
| a **bank whose pairing cannot be shuffled** | shuffled signal collapses to ≈ 0 by construction, real signal stays readable | round 102, phase 1 | the axis stays retired and its 2,00 stay outside the collectable ceiling | 40 h |
| a composition rule that **preserves the majority** when a voter is added | the tissue with the 7th cell ≥ the tissue with 6, in both categories | round 102, phase 1 | the pool stays at six and the specialist answers to a different consumer | 16 h |

The first is the one that matters. On the current banks, **the shuffled signal is not zero for any
composition**, so no amount of cell-building can make this axis pay: the brake is in the instrument
and not in the product.

## 7 · What the control said, in plain words

* Real signal: **−0,3029**. The tissue is 0,3029 below the best cell on average.
* Shuffled signal: **−0,1904**. With the answer–task pairing destroyed, it is 0,1904 below.
* Drop: **−0,1125**. Destroying the pairing **improves** the tissue's position.

So of the 0,3029 deficit, about **0,1125** belongs to the pairing the bank imposes — a task whose
keywords reward a particular phrasing regardless of which answer produced it — and **0,1904** is what
is left when that is removed. Neither number is zero, which is why R75 has no fourth verdict and the
row is `artefacto`.

## 8 · What the phase changed in the tree

1. **A rule that was green with nothing inside.** R196 read
   `examples/eje-versatilidad-v101.json`, a file that does not exist, and passed by declaring a
   **gap** — a green that compares with nothing, which is the exact defect R1 and R110 exist to
   catch. The seal named `examples/versatilidad-v101.json`, so the **constant** was fixed and not
   the artefact: a sealed prediction cannot be edited to match a typo (R72).
2. **The same typo in the red proof.** `rojo-reglas-v101.py` injected the R196 defect into the same
   non-existent path, so its `EXIT=1` came from an empty file and not from the defect. After the fix
   it bites for the right reason: **5/5**.
3. **The engine needs the CUDA runtime on `PATH`.** Without it the binary exits with `0xC0000135`
   in milliseconds and the only symptom is a `/health` that never answers. Half an hour, written down
   in the script so it costs nobody else.

## 9 · What this phase does not do

* It does not move the capacity: **70,44**, and R38 still needs **70,92**.
* It does not redistribute the retired axis's 0,02 (R121).
* It does not reopen round 88's ADR (R14): its conclusion holds and strengthens, and what is added is
  that its magnitude was overstated and its control was vacuous.
* It does not touch `capacidad_solo_tejido`'s 3,00 points, which is a different item with a different
  instrument.
