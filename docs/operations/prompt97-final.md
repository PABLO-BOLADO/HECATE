# Round 97 · the closing block, with every figure and its source

> **PROMPT 97 · «composing cannot lose what its cells already get right».**
> Base `v4.3.14` (`e243854`) · capacity at opening **69,27** · R38 target **70,92**.
> Release emitted: **`v4.3.15`** (patch). **282 generations executed** of 460 declared.
> Nine phases and 82 tickets, not ten and 86: the tree wins, recorded in
> [`desacuerdo-p97.md`](desacuerdo-p97.md) §D1 and §D9.

## 1 · The closing block

```text
┌──────────────────────────────────────────────────────────────────────────────────┐
│ ROUND 97 · CLOSING                                                               │
├──────────────────────────────────────────────────────────────────────────────────┤
│ version emitted            : v4.3.15                                             │
│ capacity at opening        : 69,27                                              │
│ capacity at closing        : 69,27                                              │
│ Δ against the previous release (v4.3.14) : +0,00                                 │
│ Δ against the R38 base (68,92)           : +0,35                                 │
│ Δ of SYSTEM vs v4.1.0 (the one that counts) : −2,38                              │
│ objective 70,92            : MISSING 1,65                                        │
│ is a minor emitted?        : NO  (R38)                                           │
├──────────────────────────────────────────────────────────────────────────────────┤
│ H1 17 ≠ 18                     : CLOSED (17 → 70,9064 · 18 → 71,1791)           │
│ H2 composing destroys          : CLOSED (preserves 8 of 11 · converts 9 of 11)   │
│ H3 the pool is homogeneous     : CLOSED (modelos_distintos = 3 · ceiling 22/140) │
├──────────────────────────────────────────────────────────────────────────────────┤
│ P1 the axis +1,636 / +1,909    : ✔ 70,9064 / 71,1791                             │
│ P2 preserves ≥ 90 %            : ✗ falsified (0,7273)                            │
│ P3 converts ≥ 7 of 11          : ✔ 9 of 11 (p = 0,0327)                          │
│ P4 tokens ≤ +15 %              : ✗ falsified (×4,9262)                           │
│ P5 modelos_distintos ≥ 2       : ✔ 3                                             │
│ P6 closes < 70,92              : ✔ 69,27                                         │
│ P7 lote with identical numbers : ✔ 329 → 329 (178→178 · 151→151)                 │
├──────────────────────────────────────────────────────────────────────────────────┤
│ tissue vs router           : 11 / 22 victories · p = 1,0000 · caused by `composicion` │
│ ROUTE A (software)         : CLOSED falsified · criterion 18/22 · achieved 17/22 │
│ ROUTE B (pool)             : 7 distinct models · candidate qwen2.5-coder-1.5b    │
│ ROUTE D (hardware)         : 72,6033 crosses R38 · decision of the HOLDER        │
│ composition wired          : NO (bank net: +0,7270, negative once tokens enter)   │
| translation                : 950 docs at the close · 911 with Spanish · 481,1 h   |
│ gate steps                 : 152/152 · 152 / 147 / 145 / 140                     │
│ generations                : 460 declared · 282 executed  (R166)                 │
│ tickets                    : 82 closed · 0 falsified · 0 con_ADR  (82 filas)     │
│ new ADRs                   : 0223 … 0228                                         │
├──────────────────────────────────────────────────────────────────────────────────┤
│ TRIGGER MET: partially · did it move closer to the objective? YES, 0,35 since base │
│ IS THE SOFTWARE ROUTE CLOSED? YES · with the phase-2 table                       │
│ FIRST SENTENCE OF PROMPT 98: the tissue converts and cannot afford it            │
└──────────────────────────────────────────────────────────────────────────────────┘
```

## 2 · The three facts, closed with their figure

| fact | what it was | what it is after the round |
| --- | --- | --- |
| **H1** 17 ≠ 18 | the handover promised 71,19 with 17 of 22 | **17 → 70,9064** and **18 → 71,1791**; the criterion is **18**, written before measuring (ADR 0223) |
| **H2** composing destroys | `union_corroborada` resolved 8 where the router resolves 19 | **`preservacion_sin_descarte` converts 9 of 11 and loses 3**, at ×4,9262 tokens → net **+0,7270 → 69,9970** (ADR 0224) |
| **H3** the pool is the ceiling | 71 of 140 resolved by nobody; in `creatividad` 19 of 20 | **7 cells, 7 distinct models, 0 re-quantised**; the seventh resolves **2 of the 71** where chance predicts 23,8 (ADR 0225) |

**The mechanism was fixed and the bill arrived with it.** That is the sentence this round adds to the
diagnosis, and it is the first time in five rounds that a composition **converts** with a `p` a coin
does not explain.

## 3 · The falsified predictions, with their table (R108)

**Two predictions failed, and they are the two that decide.** A round that publishes only the five that
passed would be publishing the half that flatters it.

| # | criterion written before measuring | measured | how far off |
| --- | --- | ---: | --- |
| **P2** | a non-destructive composition **preserves ≥ 90 %** of the pool hits | **0,7273** (loses **3** of 11) | **−0,1727** below the bar |
| **P4** | its tokens rise **≤ +15 %** over the ablation | **×4,9262** (**+392,62 %**) | **3,8×** over the ceiling |

| what P2 and P4 cost together | figure |
| --- | ---: |
| the axis with the 17 of 22 the composition reaches | **+1,6364 points** → 70,9064 |
| the tokens in the same formula (`15/tok`, ×4,9262) | **−0,9094 points** |
| **net** | **+0,7270** → **69,9970** |
| missing for 70,92 with the net | **0,9230** |

**Why it is not wired** (R164, R143): the net of the whole bank is positive in points and **negative
once the tokens it costs are charged in the same formula**, and the ceiling of the lever is +15 %. A
lever measured on a subset is not wired without the net of the whole bank and its sign; here it was
measured on the whole bank, it has its sign, and the sign is what blocks it.

## 4 · The one prediction whose power matters (R73)

The baseline declared, **before measuring**, that a coin converts 7 of 11 **27,44 %** of the time, so
`≥ 7` is a bar and not evidence. Measured: **9 of 11**, `P(X ≥ 9 | 11, p₀ = 0,5) = 3,27 %`.

**The figure crosses and this time the evidence does too.** That distinction travelled separately all
round and it is the whole of R73: the same 9 conversions would have been worthless if the bar had been
7 and the result had landed exactly on it.

## 5 · What the round found in its own instruments

| defect | how it was caught | figure |
| --- | --- | --- |
| the seal of the seven predictions **covered** the verdict fields, contrary to its docstring | executed, not read | sealed `909256ed…`, without the three fields `ef44b2a7…`, with P1 filled `2dc3f0a4…` |
| **nobody read** `predicciones-v97.json` (R159) | searched `verify.sh` and `check-rules.py` | 0 references → `regla_72_construccion_ciega()` now reads it |
| the four gate numbers were **ungoverned** in 8 places | wrote the regulated figure and watched nothing fail | `152 / 147 / 145 / 140` vs `151 / 146 / 144 / 139` |
| `check_metrics.py` did not govern `docs/verify.md` nor `.github/copilot-instructions.md` | `grep` on the rules table | 6 new rules; `sync_metrics.py` now propagates them |
| R126 read the `v88` document instead of the round's | read the function | the ADR-0149 defect, again |
| `_rama_ausente()` crashed with a list | first red that reached that branch | `AttributeError: 'list' object has no attribute 'strip'` |

### And the four the closing phase found, all of them green

| defect | how it was caught | figure |
| --- | --- | --- |
| **this block announced 74 closed · 4 falsified · 4 `propuesta_con_ADR`** | read against the ledger | the ledger says **82 · 82 · 0 · 0**: the four-and-four were **routes**, counted as tickets |
| R172–R174 governed in the gate and **were missing from `.github/copilot-instructions.md`** | `grep -c copilot-instructions scripts/check-rules.py` | **0** — fixed, and the gap published because it can reopen |
| R51 and R55 had been reading **round 82's** closure | `--solo-cierre` answered *«60 tickets»* about a round that wrote none | **fifteen rounds**; fixed by emitting `round-closure-v97.json`, no code change needed |
| `generaciones` was **one field with two meanings** | summing the phases gave **562 over a budget of 460** | declared vs executed split (R161) |
| the phase-5 census published **939** where its own commit counts **941** | `git ls-tree -r 2f10793 -- docs` | measured before its own phase finished |
| `ejes-v97.py` wrote *«chance predicts 31»* where 31 is the **minimum detectable** | read the generated document against the artifact | chance predicts **23,8**; corrected in the generator and regenerated |

**Six more, and every one of them left a figure high or a check blind.** That is the pattern the round
keeps meeting: **the instrument fails in the direction that flatters it.**

## 6 · The two conditions, side by side (R171)

| condition | requires | today | with the purchase | crosses? |
| --- | ---: | ---: | ---: | :---: |
| **release** (R38) | 70,92 | 69,27 | **72,6033** | **yes** |
| **purchase** (ADR 0061 A) | 80,00 | 69,27 | **72,6033** | **no** |

`72.6033 >= 70.92 (holgura +1.6833) y 72.6033 < 80.00 (faltan 7.3967)`.
**The round does not recommend buying.** The decision is the holder's, and the two figures travel
together so that neither can be quoted alone.

## 7 · The first sentence of prompt 98

> **The tissue converts and cannot afford it: 9 of 11 converted, 3 hits destroyed, ×4,93 tokens. The
> next round has one question to answer — whether a composition can convert without carrying three
> cells' content, or whether the pool is the only door left.**

It is not a wish. It follows from the two falsified predictions: P2 says the mechanism still destroys,
P4 says it pays in tokens, and the 71 tasks nobody resolves say no composition can invent what no cell
knows.

---

*Round 97 · closing · 2026-11-15 · `v4.3.15` · capacity 69,27 · **82 tickets, 82 closed, 0 falsified,
0 `propuesta_con_ADR`** — the ledger's own count, from `examples/round-closure-v97.json`.*

> **What this block said before the closing phase, and what the tree says.** The draft announced
> **74 closed · 4 falsified · 4 `propuesta_con_ADR`**, and nobody had derived it: the four-and-four were
> the **states of the routes** (A `falsado`, B `propuesta_con_ADR`, C open, D in force), counted as if
> they were tickets. The ledger and the nine phase records agree on **82 tickets, all `cerrado`** —
> `python scripts/check-rules.py --solo-cierre` now prints *«82 tickets, 82 cerrados, 0 falsados»*.
> **A figure typed into a closing block is the same defect as a field published and never read**, and it
> is worse here, because the closing block is the only page some readers will read.
