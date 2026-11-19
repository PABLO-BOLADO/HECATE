# 0271 · The confidence route, for round 104

> **Status:** `proposal_with_ADR` · **Round:** 103 → executed in **104** · **Rule:** R174 (four
> fields), R124 (budget), R121 (a retired weight is not redistributed)
> **Gate step:** none — this ADR proposes, it does not wire.
> **Generations spent on this proposal: 3** (the precondition probe, T43).

## 1 · What was measured, and what is still unknown

**Measured in round 103** ([`confianza-v103.md`](../operations/confianza-v103.md)):

| prompt | confidence |
| --- | ---: |
| `Name the capital of France in one word.` | **0,738676** |
| `Write a long sentence about the colour blue.` | **0,531803** |
| the first prompt, no `n_probs` | **`null`** |

The engine (`llama-server` 0.7.0-dev, commit 19cce69, `n_gpu_layers = 0`) **does** return
`completion_probabilities` with a per-token `logprob`, the two answers are distinguished, and the
absence is representable as `null` rather than a zero.

**Still unknown, and this is the point:** whether a base ordered by that confidence makes the tissue
beat the router on the **140-task bank**. The axis's own resolution says **83 of 140** are needed
(0,5929) and today **11** are achieved. The precondition being true does not make the axis payable.

## 2 · The five fields (R174 + R124)

| field | value |
| --- | --- |
| **what is measured** | `capacidad_solo_tejido`: does the tissue win ≥ 83 of 140 tasks when the aggregation is ordered by the engine's own `confianza`? |
| **date** | round **104**, closing criterion dated 2026-12-09 in [`traspaso-p104.md`](../operations/traspaso-p104.md) |
| **criterion** | 140 tasks × 2 cells = **280 generations**; a win counts only with the interval excluding 0 and against the shuffled control |
| **what happens if it fails** | the item stays at **0,5000** and the 3,00 are **not** claimed; `capacidad_solo_tejido` closes `falsado` with its table, and the axis is not re-measured (R14) |
| **cost** | **280 generations**, declared and executed in round 104; nothing is spent in round 103 beyond the 3 the probe used |

## 3 · What this ADR explicitly refuses

1. **It does not cable anything.** Round 103 measured a precondition; cabling what you have just
   measured is self-certification, and §11.8 of the round forbids it in those words.
2. **It does not claim the 3,00.** The capacity stays at **70,43**.
3. **It does not recalculate the axis.** The axis's `estado` is 0,5000 before and after.
4. **It does not redistribute any weight** (R121): `cobertura_coste`, `coherencia` and `versatilidad`
   stay retired and their 9,00 points stay retired.

## 4 · Why this is a proposal and not a closure

Round 103's job was to make the formula honest, not to make it bigger. Item 9 of the handover said
*«whether the confidence contract is collectable»* — a question, and this round answered **it**.
R51 allows a ticket to close `proposal_with_ADR`, and that is the honest close: the door is now known
to be unlocked, and walking through it is a round of its own.

## 5 · The risk, stated plainly

The most likely way round 104 fails is **not** the field: it is that the confidence is *available*
and the tissue still loses 72 tasks. The probe says the information exists, not that it helps. If
round 104 arrives and the tissue wins 12 of 140 with confidence order instead of 11 with the current
order, the verdict is `fragile`, the 3,00 stay unclaimed, and that is a legitimate result to publish.
