# Phase 2 · H2, the composition that does not destroy — closing record

> **Round 97 · PROMPT 97.** T17–T28. Rules R72, R95, R97, R106, R143, R164, R167, R169, R172.
> **Zero generations of the 280 declared**, and the reason travels with the figure.
>
> Verification: `python scripts/check-fase.py 2`

## 1 · What the phase asked, in one line

Build a composition that **cannot** lose a hit a cell already had, and find out whether it also
**converts** — because preserving ties the router and only converting pays points.

## 2 · The tickets

| ticket | estado | artefacto | what | figure |
| --- | --- | --- | --- | --- |
| **T17** | cerrado | `docs/operations/fase-2-closures-v97.md` | the 22 tasks, one by one | **11 tissue · 11 router · 22 discordant** |
| **T18** | cerrado | `docs/operations/fase-2-closures-v97.md` | the diagnosis of the destruction (R97) | `union_corroborada` converts **0**, loses **4** |
| **T19** | cerrado | `docs/operations/fase-2-closures-v97.md` | the conversion hypothesis, declared first | use the disagreement **without discarding** |
| **T20** | cerrado | `examples/preservacion-v97.json` | the ablation, defined before measuring | `seleccion` is the floor |
| **T21** | cerrado | `examples/preservacion-v97.json` | the seals, before measuring | `a64c19bf…` · `40b883d4…` |
| **T22** | cerrado | `examples/preservacion-v97.json` | the baseline reproduced | **11-11** exactly |
| **T23** | cerrado | `python/hecate/runtime/agregacion.py` | `preservacion_sin_descarte` | base cell **entire**, last |
| **T24** | cerrado | `examples/preservacion-v97.json` | measure it on the 22 | converts **9**, loses **3** |
| **T25** | cerrado | `examples/preservacion-v97.json` | the ablation measured (R106) | Δ eje **+1.6364** · Δ tokens **−0.9094** |
| **T26** | cerrado | `examples/preservacion-v97.json` | the artifact of R172 | 6 strategies with all their columns |
| **T27** | cerrado | `docs/operations/fase-2-closures-v97.md` | P2, P3 and P4 | **P2 ✗ · P3 ✔ · P4 ✗** |
| **T28** | cerrado | `scripts/check-rules.py` | R172 with its red | step **151** · `--solo-composicion-preserva` · **4 reds** |

## 3 · T18 · the diagnosis, with the mechanism named

`union_corroborada` requires **two** cells to say a fragment before it enters. On the 22 discordant
tasks of round 96:

- it **converts 0** of the 11 that only the router gets, and
- it **loses 4** of the 11 that only the tissue had.

**The mechanism is a discard rule, not a fragment problem.** A correct answer stated by one cell and
not by the other two does not enter, and the answer of a cell that had it is thrown away. That is why
the fix is code and not "one more strategy": the rule has to stop being a filter.

## 4 · T19 · the hypothesis, written before coding

> **If the composition emits the answer of the most confident cell *entire*, and adds from the others
> only the sentence that the base does not already say, then it cannot lose a hit the base had, and
> it can convert the ones where another cell knew something the base did not.**

Two falsifiable halves: **it cannot lose** (the base text is literally one of the inputs, so no
discard rule can remove its conclusion) and **it can convert** (what the others know and the base
does not enters). The cost is the third half: three cells' content, deduplicated, is more tokens.

## 5 · T24 and T25 · the measurement, on the intersection

**Everything is counted on the same 22 tasks** of round 96 (R167). A new strategy produces its own
set of discordant tasks — 36, not 22 — and dividing by 36 to compare against an 11/22 **picks the
denominator after seeing the numerator**, which is how round 78 published "the tissue wins" where the
router won 7.87×.

| estrategia | convierte | pierde | estado/22 | Δ eje | tok × | Δ tokens | **neto** | capacity |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `seleccion` (ablation) | 0 | 0 | 0.5000 | +0.0000 | 1.00 | — | — | 69.27 |
| `consenso_numerico` | 0 | 0 | 0.5000 | +0.0000 | 1.04 | −0.0432 | −0.0432 | 69.23 |
| `consenso_textual` | 0 | 0 | 0.5000 | +0.0000 | 1.01 | −0.0072 | −0.0072 | 69.26 |
| `union_corroborada` | 0 | 4 | 0.3182 | −1.0909 | 0.59 | +0.8021 | −0.2888 | 68.98 |
| `fusion_conclusion` | 5 | 7 | 0.4091 | −0.5455 | 4.89 | −0.9078 | −1.4533 | 67.82 |
| **`preservacion_sin_descarte`** | **9** | **3** | **0.7727** | **+1.6364** | **4.93** | **−0.9094** | **+0.7270** | **69.9970** |

**It converts 9 of 11 and loses 3.** Net **17 of 22 = 0.7727 → +1.6364 → 70.9064** — which is
**exactly the number the errata of T10 said**, and it does not cross 70.92. The handover's 71.19 was
never reachable by this route.

**And the tokens decide it.** The state of `tokens_por_tarea` is `15 / tok`; multiplying the tokens by
**4.93** moves that state from 0.3803 to 0.0772, which is **−0.9094 points**. Net over the whole
formula: **+0.7270 → 69.9970**. It does not cross.

**The two cifras are published together because R164 and R143 say so**: a lever measured on a subset
does not get wired without the net of the whole bank and its sign, and verbosity is a lever **with a
control**.

## 6 · T27 · the three predictions, each with its figure

| # | criterion | measured | veredicto |
| --- | --- | ---: | --- |
| **P2** | preserves **≥ 90 %** of its own hits | **72.7 %** (loses 3 of 11) | **falsada** |
| **P3** | converts **≥ 7** of the router's 11 | **9** | **cumplida** |
| **P4** | tokens **≤ +15 %** | **+393 %** (×4.93) | **falsada** |

**P2 and P3 were two different questions and the round got two different answers.** *Does it stop
destroying?* **Not entirely** — it loses 3. *Does it start converting?* **Yes** — 9 of 11, above the
bar of 7. And the question that decides whether it can be wired, P4, is falsated by a factor of 26.

**The power, computed before concluding (R73):** a coin converts 9 of 11 **6.54 %** of the time
(two tails), and 7 of 11 **27.44 %**. So the conversion is **not** a coincidence — but the round
still does not wire it, because it does not pay.

## 7 · The defect of method this phase caught in its own numbers

The first run divided by the strategy's **own** discordant count (36) instead of the 22, and that
gave `estado 0.8889` and **"it crosses: 71.60"**. It looked like the round had found the minor.

**It had not.** The axis compares **the same 22 tasks** or it is not the same axis (R167). Published
with the wrong denominator the round would have declared a minor on a denominator chosen after
seeing the numerator — the exact error of round 78, which cost a whole round and a rewrite of the
coverage rule.

**What it teaches:** a new strategy changes the set of discordant tasks, so the denominator has to be
fixed **before** measuring, and it has to be the one the axis already had.

## 8 · What the phase closes, and what it hands to phase 4

**Route A is closed `falsado` with this table** (R174.2). The composition does convert — 9 of 11,
above its bar — and it costs **4.93×** the tokens, which takes the same points off the formula that
it puts on the axis. **Preserving ties; converting pays; and converting by concatenating pays for it
in tokens.**

**The exit that enters into force is route D**, and phase 4 elevates it with the two conditions in
the same table (R171): **72.6033 crosses the release (70.92) by +1.6833 and does not cross the
purchase condition (80.00), short by 7.3967**. The decision is the titular's.

**Generations: 0 of 280, returned** (R166). The 840 answers were on disk since round 79; what changed
is the aggregation strategy, not the generation (R138). Spending 280 re-asking what was already asked
would have been buying the same answer twice.

---

*Round 97 · phase 2 · 12 tickets · 0 of 280 generations · R172 at step 151 with four demonstrated
reds.*
