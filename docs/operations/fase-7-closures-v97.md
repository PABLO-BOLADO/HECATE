# Phase 7 · The cascade and the release — closing record

> **Round 97 · PROMPT 97.** T67–T74. Rules R38, R87, R103, R108, R122, R127, R145, R159, R166, R170.
> **Zero generations**: this phase publishes what phases 1–6 measured and does not measure again.
>
> Verification: `python scripts/check-fase.py 7`

## 1 · What the phase asked, in one line

Run the figure cascade in its exact order after the last `.md`, decide the release with the measured
capacity, publish the seven predictions one per row — **including the two that failed** — and put the
four gate numbers under a check instead of under good intentions.

## 2 · The tickets

| ticket | estado | artefacto | what | figure |
| --- | --- | --- | --- | --- |
| **T67** | cerrado | `examples/metrics.json` | the cascade, in order, after the last `.md` | `verify_steps` **152** · `docs_count` **944** · `adr_count` **217** |
| **T68** | cerrado | `docs/adr/0228-release-decision.md` | the release decision | **69,27 < 70,92** → **`v4.3.15`**, no `v4.4.0` |
| **T69** | cerrado | `examples/predicciones-v97-resultado.json` | the seven predictions, one per row | **5 met · 2 falsified** |
| **T70** | cerrado | `docs/operations/prompt97-final.md` | the falsified ones, with their table (R108) | P2 **0,7273** · P4 **×4,9262** |
| **T71** | cerrado | `docs/operations/prompt97-final.md` | the final document of the round | closing block + first sentence of prompt 98 |
| **T72** | cerrado | `docs/operations/fase-7-closures-v97.md` | this record | 8 tickets, 8 artefacts |
| **T73** | cerrado | `scripts/check_metrics.py` | the four numbers, **governed** | **152 / 147 / 145 / 140** |
| **T74** | cerrado | `docs/adr/0228-release-decision.md` | the tag, after the gate is green | `v4.3.15` |

## 3 · T67 · the cascade, executed in its exact order

```bash
git add -A                                 # count-tests.sh aborts on unversioned docs/
bash scripts/count-tests.sh                # verify_steps 152 · docs_count 944 · adr_count 217
.venv/Scripts/python.exe scripts/build-corpus-split.py
.venv/Scripts/python.exe scripts/sync_metrics.py
.venv/Scripts/python.exe scripts/check_metrics.py
```

**`build-corpus-split.py` is never skipped** after the last `.md`: skipping it leaves the split of the
NCM corpus describing a tree that no longer exists, and nothing else notices.

## 4 · T68 · the release decision

| what | figure |
| --- | ---: |
| capacity at opening (`v4.3.14`) | **69,27** |
| capacity at closing | **69,27** |
| Δ against the previous release | **+0,00** |
| Δ against the R38 base (68,92) | **+0,35** |
| **Δ of SYSTEM vs `v4.1.0`** (the one that counts) | **−2,38** |
| objective 70,92 | **missing 1,65** |

**R38 requires +2,00 of system per release or no minor.** There is no reading of the rule that turns
−2,38 into +2,00, so the round emits **`v4.3.15`**, a patch. The `C1` condition of ADR 0069
(system capacity ≥ 70,00) measures **62,36** and is not met either; `C2` and `C3` are.

## 5 · T69–T70 · the seven predictions, with the two that failed

The seal was applied **before measuring** and the verdicts live **beside** it, in a file that cites the
seal it derives from (§6 explains why).

| # | criterion written before measuring | measured | verdict |
| --- | --- | --- | --- |
| **P1** | the axis gives +1,636 with 17 of 22 and +1,909 with 18 | **70,9064** and **71,1791** | **cumplida** |
| **P2** | preserves **≥ 90 %** of the pool hits | **0,7273** | **falsada** |
| **P3** | converts **≥ 7** of the router's 11 | **9**, `p = 0,0327` | **cumplida** |
| **P4** | tokens rise **≤ +15 %** | **×4,9262** | **falsada** |
| **P5** | `modelos_distintos ≥ 2` | **3** | **cumplida** |
| **P6** | closes **< 70,92** and no `v4.4.0` | **69,27** | **cumplida** |
| **P7** | one lote with an identical multiset of numbers | **329 → 329** | **cumplida** |

**The two falsified are the two that decide**, and they are published with their table:

| what P2 and P4 cost together | figure |
| --- | ---: |
| the axis with 17 of 22 | **+1,6364 points** → 70,9064 |
| the tokens in the same formula (`15/tok`, ×4,9262) | **−0,9094 points** |
| **net** | **+0,7270** → **69,9970** |
| missing for 70,92 with the net | **0,9230** |

**And the one whose power matters** (R73): the baseline declared before measuring that a coin converts
7 of 11 **27,44 %** of the time, so `≥ 7` is a bar and not evidence. What was measured is **9 of 11**,
`P(X ≥ 9) = 3,27 %`. **This time the evidence crosses with the figure.**

## 6 · The defect this phase found in its own seal

`scripts/predicciones-v97.py` documented that the seal did **not** cover `medido`, `veredicto` and
`donde`. **It does.** Measured, not read:

```text
sello publicado             : 909256ed…d0ab
sello recalculado tal cual  : 909256ed…d0ab   <- matches
sello sin los tres campos   : ef44b2a7…        <- different
sello con P1 rellenada      : 2dc3f0a4…        <- different
```

Filling the verdict in after measuring **breaks the seal**, and re-sealing after seeing the result is
exactly what R72 forbids. Three things were done instead of one — the fourth being to stop:

1. The verdicts live in `examples/predicciones-v97-resultado.json`, which **cites**
   `sello_del_que_se_deriva` and is regenerated from the artefacts, never typed.
2. The sealed file **is not touched**; it stays exactly as it was sealed.
3. **`regla_72_construccion_ciega()` now reads it** — until this phase it was an artefact that existed
   and nobody read, which is R159's defect in its purest form.

## 7 · T73 · the four numbers, governed

The prompt asks for the four numbers to travel together: **152 / 147 / 145 / 140**. Measured before
touching anything:

| document | it said | the tree says |
| --- | --- | --- |
| `.github/copilot-instructions.md` | **151 / 146 / 144 / 139** | **152 / 147 / 145 / 140** |
| `docs/verify.md` | **151 / 146 / 144 / 139** | **152 / 147 / 145 / 140** |

**Eight places, none of them governed.** `check_metrics.py` had rules for `STATUS.md`, `README.md`,
`CITATION.cff`, `docs/roadmap.md`, `docs/benchmarks/quality.md`, `docs/targets.md` and `CHANGELOG.md` —
and none for the two documents that publish how many steps the gate has.

Six rules were added, and the two derived numbers are **read from `verify.sh`** (`STEPS_DE_RUST = 5`,
`STEPS_DE_PYTHON = 7`) instead of being a fourth copy of the arithmetic. `sync_metrics.py` corrected
both documents in one run:

```text
  * docs/verify.md: los cuatro números juntos, la resta del cuarto, escrita, SKIP_RUST deja,
    SKIP_PYTHON deja, los dos SKIP dejan
  * .github/copilot-instructions.md: los pasos de la puerta, sin ninguno de los dos,
    la resta del cuarto, en las instrucciones, el recuento del documento de la puerta
```

**No gate step was added**: `check_metrics.py` was already step 25 of the cascade and of
`preflight.sh`. What was missing were the rules, not the step — and adding a step to check a step would
have been the same error with a bigger number.

`docs/verify.md` also gained the **step 152** row it was missing: the gate had 152 steps and the
document described 151.

## 8 · What the phase does **not** do

- **It does not buy hardware.** 360 USD, 108 USD/point, crosses R38 and not condition A, **7,3967**
  short. The decision is the holder's (R171).
- **It does not lower condition A** of ADR 0061 so the purchase fits.
- **It does not move R38.** 70,92 is 70,92.
- **It does not fill the blind sheet.** **0 of 20** signed; only a person writes that label (R125).
- **It does not name «one more strategy».** Route A closed `falsado` in phase 2; R174.3.
- **It does not weaken the gate.** The steps went **up**, 149 → **152**.

---

*Round 97 · phase 7 · T67–T74 · 0 generations · capacity 69,27 · release `v4.3.15` · 152/152.*
