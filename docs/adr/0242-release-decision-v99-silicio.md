# ADR 0242 · The silicon round emits a patch, not a minor, and the reason is the same one as round 88

- **Status:** accepted
- **Date:** 2026-11-16
- **Round:** 99, silicon half (phases 10 to 20)
- **Supersedes:** nothing. Cites ADR 0159 (round 88's identical decision) and R38.

## The decision

**The silicon round emits `v4.3.17`, not `v4.4.0`.**

Capacity went from **69,27** to **70,44**. That is **Δ +1,17**, and R38 asks for **≥ +2,00** before a
minor. The round is **0,83 short of the threshold** and **0,48 short of the objective**, and it
publishes both.

## Why this is worth an ADR and not a line in a changelog

Round 88 had exactly this shape: a round that did real work, moved the figure by less than the
threshold, and emitted a patch. It wrote ADR 0159 to say so, because the alternative — calling it a
minor because the work felt large — is how a version number stops meaning anything. The rule is not
"a minor when a lot happened"; it is **+2,00 or a patch**.

**The temptation is stronger this round than it was in round 88**, and that is why the ADR exists.
This round turned on a GPU that had never been used, for the first time in the project's history,
and the engine's speed went up **10,49×**. That *feels* like a major event, and in one sense it is:
the product can do something it could not do before. But R38 is not a measure of how interesting the
round was. It is a measure of **how much capability the formula can demonstrate**, and the formula
says 1,17.

A minor here would buy a version number with the *feeling* of the round and would leave the next
round's baseline 0,83 points further from honesty.

## The arithmetic, so it can be re-derived

```bash
$ python scripts/compute-capacity.py | tail -1
CAPACIDAD: 70.44
$ python scripts/check-capacity-delta.py --json
{"capacidad_vigente": 70.44, "capacidad_con_umbrales_base": 63.53, "linea_base": 64.74,
 "linea_base_de": "v4.1.0 (docs/operations/real-progress.md en 6ca7ba0)",
 "delta_sistema": -1.21, "delta_definicion": 6.91, "minimo": 2.0, "cumple": false}
```

| figure | value |
| --- | ---: |
| capacity at open | 69,27 |
| capacity at close | **70,44** |
| Δ of the round | **+1,17** |
| R38 threshold for a minor | +2,00 |
| short of the threshold | **0,83** |
| R38 objective | 70,92 |
| short of the objective | **0,48** |

`delta_sistema` moved from **−2,38** to **−1,21**, which is the first improvement in that column for
several rounds and is worth naming: the system is still below the `v4.1.0` baseline R38 measures
against, and this round closed 1,17 of that gap.

## What would have paid it, and what it would have cost

| route | would give | cost | state |
| --- | ---: | --- | --- |
| `confianza+marcador` wired | 72,5853 | a round: `confianza` in `CompletionResponse` (R149) | not started, and the document says so |
| `corroborada+marcador` wired | 71,2192 | **forbidden**: destroys 7 of the 11 hits the cells already had | refused by R172 |
| a second speed item | — | does not exist: `latencia_p50` is saturated at 1,0000 | measured, not assumed |

**The round declines all three and says why.** A capacity bought by destroying seven correct answers
is not capacity; it is a different set of answers with a higher score.

## Consequences

1. **The version is `v4.3.17`.** `examples/metrics.json` keeps `next_version: 4.4.0`, which is the
   version that will be emitted when a round moves +2,00, not the one this round emits.
2. **The next round opens at 70,44** and needs **+2,00** to reach 72,44 for a minor, with R38's
   objective at 70,92 still 0,48 away. The cheapest honest route is the contract change, and it is a
   round of its own.
3. **The GPU stays on.** Nothing about this decision turns the card back off: the 1,17 is real, it
   is in the formula, and it stays there. What is refused is the *label*, not the work.
4. **The ledger publishes `r38_pagado: false`** next to the round's arithmetic, so a future agent
   reads the answer rather than inferring it from a version number.

## What this ADR does not do

- It does not lower R38's threshold. 70,92 and +2,00 are unchanged.
- It does not reopen the composition's falsification. R172 stands.
- It does not decide the next round. It records that the next round's cheapest lever is a contract
  change of about one round's size.
