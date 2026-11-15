# ADR 0226 · The decision with a date, and the software ceiling

- **Date:** 2026-11-15
- **Status:** Accepted
- **Round:** 97 (phase 4)
- **Rules:** R38, R125, R171, R174, R103
- **Related:** [0224](0224-route-a-closes-falsado.md) (route A closes `falsado`, route D enters into
  force), [0225](0225-the-pool-was-the-ceiling.md) (route B closes `propuesta_con_ADR`),
  [0220](0220-dos-condiciones.md) (the two conditions), [0061](0061-hardware-deferred.md) (condition A)

## Context

Round 97 opened four routes to the minor and closed two of them by measuring:

| route | what the round found |
| --- | --- |
| **A · the non-destructive composition** | it **converts** (9 of 11) and **pays for it in tokens** (×4,93): net **+0,7270** → capacity **69,9970**, which does not cross |
| **B · the pool** | the seventh cell resolves **2 of the 71** nobody resolves, where chance predicts **23,8** (`p = 1,0000`) |
| **C · the human signature** | the blind sheet is emitted and sealed; **0 of 20** rows signed by a person |
| **D · the hardware** | untouched, waiting for the titular since round 94 |

Capacity **opens and closes at 69,27** (Δ release **+0,00**, Δ base **+0,35**). Nothing crossed, so
nothing is charged.

## The decision

> **The round publishes the two conditions together, the state of the four routes with their dates,
> and elevates to the titular the only decision that remains open. It does not recommend buying and
> it does not recommend not buying. And it adds the figure that had never been computed: the software
> ceiling, which crosses and is not reachable.**

## 1 · The two conditions, with this round's figure

| condition | requires | today | with the purchase |
| --- | ---: | ---: | ---: |
| **release** (R38) | **70,92** | 69,27 | **72,6033** ✔ |
| **purchase** (ADR 0061 A) | **80,00** | 69,27 | **72,6033** ✘ |

`72,6033 >= 70,92` (margin **+1,6833**) and `72,6033 < 80,00` (short by **7,3967**).

**The purchase condition is not lowered.** `80,0` and `70,92` live in `scripts/check-rules.py`, not in
the artifact that is checked, and a red demonstrates it: lowering the purchase row to `72,60` in
`examples/dos-condiciones-v97.json` turns step 149 red with *"la condicion de compra vale 72.6 y son
80.0: no se rebaja (R171.4)"*.

**What the purchase does not unlock:** it does **not** satisfy the purchase condition, so it neither
authorises the next purchase nor closes the hardware debt. It unlocks **the release and only the
release**.

## 2 · The software ceiling, computed for the first time (T44)

If some mechanism resolved **all 71** tasks that no cell resolves, and resolved them on the tissue's
side, the axis would go from **11 of 22** to **82 of 93**:

| | today | with the 71 |
| --- | ---: | ---: |
| tissue-only wins | 11 | **82** |
| discorant tasks | 22 | **93** |
| axis state | 0,5000 | **0,8817** |
| points | +0,0000 | **+2,2903** |
| capacity | 69,2700 | **71,5603** |

**The perfect software crosses** the release by **+0,6403**. And it is **not reachable**: the round
measured the best candidate at **2 of 71** with `p = 1,0000`. A ceiling that crosses and a route that
does not arrive is not a contradiction — it is the difference between what the axis could pay and what
the pool can supply.

**And it pays less than the hardware.** `71,5603` is **1,0430** below `72,6033`. Even a software
mechanism that invented what six cells do not know would pay **less** than two physical nodes. That
figure had never been written, and it is the one that makes the elevation honest: the hardware is not
a shortcut around a solvable problem, it is the larger of the two ceilings.

## 3 · The state of the four routes, each with its date

| route | state | date | figure |
| --- | --- | --- | --- |
| **A** | **`falsado`** | round 97 | converts 9 of 11, loses 3 → 17 of 22 = +1,6364 points; **×4,93 tokens** → −0,9094; net **+0,7270** → **69,9970** |
| **B** | **`propuesta_con_ADR`** | round 97 | `modelos_distintos` **3** ✔ · **2 of 71** ✘ (`p = 1,0000`) |
| **C** | **open, pays 0** | round 97 | sheet emitted and sealed (`a1ff3099…`), **0 of 20** signed |
| **D** | **in force** | the titular | **72,6033**, 360 USD, 2 nodes |

**Three of the four are closed by measurement; the fourth was never a software route.** R174.2 is
satisfied: A closed `falsado` **with its table** and D entered into force **without being postponed**.

## 4 · What is elevated, and to whom

The titular decides, and the round does not:

- **D crosses the release and does not cross the purchase condition.** Both figures travel together.
- **No fifth software route is opened.** R174.3 forbids naming the same route two rounds running
  without a new criterion, and five strategies have already returned zero. What enters the backlog is
  not "another strategy": it is a **model of a family absent from the pool** (ADR 0225) and a
  **token budget for the composition that already converts** (ADR 0224) — two criteria that were not
  tried.
- **Route C needs a person, not a decision.** Twenty rows, ~2 h, and it pays nothing until it happens.

## 5 · What the round does with the debt it creates

Two entries go into `docs/operations/backlog.md` with owner, date and closure criterion, which takes
the backlog from **9 to 11 of 15**:

| id | what | closes when |
| --- | --- | --- |
| `V97-1` | a model of a **family absent from the pool** (7B Mistral or Phi), not another size | it resolves **≥ 1 of the 71** with `p < 0,05` |
| `V97-2` | the composition that **already converts** takes **×4,93** tokens | it converts ≥ 7 of 11 with **≤ +15 %** of tokens, so its net turns positive |

**Neither is the same route twice.** `V97-1` changes what the pool *is*; `V97-2` changes what
composing *costs*. A third round of "one more aggregation strategy" would be the route A of round 96
with a new name, and this ADR does not open it.

## Consequences

- Capacity **69,27**, unchanged: **no route crossed and nothing is charged**.
- The two conditions are published together and the purchase is **not** authorised by this round.
- The software ceiling is published **with its unreachability**, and it is **lower** than the hardware.
- The round closes without a minor and without a fifth route: release decision belongs to phase 7.
- Route **C** remains open paying **0,0000** — the honest state when the label depends on a person.
