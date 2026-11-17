# Phase 19 · The ceilings, recomputed — closing record

> **Round 99 · the silicon half.** T159–T168. Rule R126 (each axis declares its resolution, and the
> sum of margins is not a simultaneous maximum) and R176 (a cost with the scope of its application).
> **Zero generations.** Verification: `python scripts/check-fase.py 19` ·
> `python scripts/techos-v99.py --veredicto`

## 1 · What the phase asked, in one line

Recompute the ceilings with the card inside the formula, say what the gap between software and
hardware means, and publish the distance to both conditions **without hiding the larger one**.

## 2 · The yardstick, and why it is not a new one

`techo = 100 − capacidad`, with the gross margin split into three blocks **declared before summing**:

| block | what it means | items | sum |
| --- | --- | --- | ---: |
| **not collectible** | no work and no purchase moves them | `cobertura_coste`, `coherencia` | **7,0000** |
| **needs hardware** | only moves by buying or powering machine | `nodos_fisicos` | **3,3333** |
| **needs software** | payable with work | 12 items | **17,2274** |

**The classification is in the generator's constants, written before any margin is read.** Classifying
after seeing the margin is choosing the denominator after the numerator (R176).

## 3 · The two ceilings

| ceiling | capacity | margin added | total | crosses 70,92 | crosses 80,00 |
| --- | ---: | ---: | ---: | :---: | :---: |
| **software** | 70,44 | 17,2274 | **87,6674** | **yes** | **yes** |
| **hardware** | 70,44 | 3,3333 | **73,7733** | yes | no |

**The gap is 13,8941 and it runs the other way**: the software ceiling is **above** the hardware one.
That reads well and it is published with its own refutation next to it — see §4.

**The hardware ceiling's margin is one item**, and it is the one this machine cannot buy its way out
of: `nodos_fisicos`. The card is already in use, so `throughput` sits at 1,0000 and contributes
nothing to either ceiling — it is already **in** the capacity those ceilings start from.

## 4 · The ceiling is a bound, not a plan (R126)

**Every item is measured with the rest still.** Raising `tokens_por_tarea` costs quality;
raising `calidad_del_banco` usually costs tokens. The formula does not model that competition, so
**17,2274 is an upper bound and nothing more**. Publishing it as a roadmap would be the round-78
defect with a different name, and the artefact says so in its own verdict:

```text
$ python scripts/techos-v99.py --veredicto
veredicto: fragil
  fragil y no artefacto: el techo de software cruza R38 y la condicion A, asi que el trabajo
  pendiente es pagable sin comprar maquina. Lo que no se puede medir es **cuanto de esa suma
  es simultaneo**: los items compiten por los mismos tokens y la formula no lo modela
```

## 5 · The composition ceiling, and the contract that is missing

| path | capacity | can it be wired? | why not |
| --- | ---: | :---: | --- |
| `corroborada+marcador` — the best **wirable** | **71,2192** | **no** | destroys **7 of 11** hits that already existed (R172) |
| `confianza+marcador` — the one that preserves all | **72,5853** | **no** | the contract does not carry the confidence |

**`cableables que cruzan y preservan: []`** — the empty set, again, and it is the phase's result.

**What would unlock it:** `confianza: Option<f32>` in `CompletionResponse`, propagated through
`PromptResponse`. Optional, so an old client keeps reading the old contract. **It is not a router**: the
confidence is what the cell declares about *this* answer and it varies per task (0,8445 → 0,9995), not a
history of hits. The two rejected candidates are named with their reason — `PeerReliability::calidades()`
is the history, and `evaluator.score()` is the oracle the round 81 paid with 6/0 and `p = 0,031`.

## 6 · The comparison with round 98, and the delta that is not an advance

| path | round 98 | round 99 | delta |
| --- | ---: | ---: | ---: |
| starting capacity | 69,27 | **70,44** | **+1,17** |
| best wirable base | 70,0492 | **71,2192** | **+1,17** |
| software ceiling | 71,5603 | **87,6674** | **+16,1071** |
| hardware ceiling | 72,6033 | **73,7733** | **+1,17** |

**Three of the four deltas are +1,17 and they are the silicon.** The fourth is +16,11 and **it is not
work** — it is a change of yardstick: this round's software block counts `capacidad_solo_tejido` (3,00)
and `tareas_compuestas_resueltas` (3,98), which round 98 classified elsewhere. The artefact publishes a
`lo_que_seria_comparable` figure and states that **presenting it as progress would be the round-78
defect**. The comparable figure is **72,7303**.

## 7 · The two conditions, published together and neither one lowered

| condition | threshold | today | missing |
| --- | ---: | ---: | ---: |
| **R38 · emits a minor** | 70,92 | **70,44** | **0,48** |
| **ADR 0061 · condition A** | **80,00** | **70,44** | **9,56** |

**R38 asks +2,00 over its base and the round gave +1,52** (68,92 → 70,44). **No minor is emitted.**
Condition A keeps its 80,00: the purchase decision is raised to the holder (R171), not lowered by an
agent, and the larger distance is published next to the smaller one instead of being omitted.

## 8 · What the ceilings do not say

- **They do not say the work will succeed.** They say it is payable without buying machine.
- **They do not say a category can be retired to raise coverage** (R179): the denominator is the one the
  bank declares.
- **They do not move any threshold**: R38 stays at 70,92 and condition A at 80,00.

## 9 · The ten tickets

| ticket | estado | artefacto | what it settled, with its figure |
| --- | --- | --- | --- |
| **T159** | cerrado | examples/techos-v99.json | software ceiling **87,6674** (70,44 + 17,2274), crosses both thresholds |
| **T160** | cerrado | examples/techos-v99.json | hardware ceiling **73,7733** (70,44 + 3,3333); the card is already inside |
| **T161** | cerrado | examples/techos-v99.json | the gap **13,8941**, and it runs the other way: the work is payable, not purchasable |
| **T162** | cerrado | examples/techos-v99.json | best wirable **71,2192** and it cannot be wired; the one that preserves reaches **72,5853** |
| **T163** | cerrado | examples/techos-v99.json | the contract change: `confianza: Option<f32>`, **+2,1453** today, a round not a ticket |
| **T164** | cerrado | examples/techos-v99.json | condition A keeps **80,00**, unchanged and raised to the holder |
| **T165** | cerrado | examples/techos-v99.json | R38: **0,48 missing**, the round put **+1,52** of the +2,00 → **no minor** |
| **T166** | cerrado | examples/techos-v99.json | the distance to condition A (**9,56**) published beside R38's, not hidden |
| **T167** | cerrado | examples/techos-v99.json | four paths against round 98: **three +1,17**, one **+16,11** that is the yardstick |
| **T168** | cerrado | docs/operations/techos-v99.md | verdict **`fragil`**: the simultaneous part of that sum is **not measurable** here |
