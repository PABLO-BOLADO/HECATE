# Errata · the cost of composing was measured in words and charged in tokens

> **T13 of prompt 98**, and it is **bigger than the ticket asks**: the ticket asks for the erratum of
> the **scope** (69,9970 → 70,7069); what the tree shows is an erratum of the **scope and the unit**,
> and the second one takes the crossing away.
>
> Round 98 · 15 November 2026 · base `v4.3.15` (`2a3e7ef`) · **0 generations**, everything below is
> derived from `examples/preservacion-v97.json` and `examples/emergence-raw-v2.json`.

## 1 · What round 97 published

| what | figure |
| --- | ---: |
| tokens of the ablation on the 22 | **298** |
| tokens of the composition on the 22 | **1 468** |
| factor | **×4,9262** |
| `tok` in the formula | `39,44 × 4,9262 = 194,30` |
| Δ of the tokens item | **−0,9094 points** |
| capacity | **69,9970** |
| verdict | *the composition works and does not pay* |

## 2 · The scope, which the prompt saw

`4,9262` is measured on the **22 discordant tasks**. `39,44` is the mean over the **140**. Multiplying
one by the other charges the composition to every task in the bank, and the product only composes
where the cells disagree. **Declared in ADR 0229 and in `desacuerdo-p98.md`.**

## 3 · The unit, which the prompt did not see

`scripts/preservacion-v97.py`, `_mide_estrategia()`:

```python
tokens += len(texto.split())
```

**That counts words of the output text.** And `TOKENS_POR_TAREA_HOY = 39,44` is `tokens_media` of the
v94 instrument — **tokens**. Reproduced by executing the bank:

| what | the artifact says | measured | unit |
| --- | ---: | ---: | --- |
| the ablation on the 22 | 298 | **298** | **words** |
| the composition on the 22 | 1 468 | **1 468** | **words** |
| the same 22, six cells, in `tokens` | — | **2 458** | tokens |
| the 118 remaining, in `tokens` | — | **10 601** | tokens |

**So `factor_de_tokens = 4,9262` is a ratio of words carrying the name of a ratio of tokens** — R161
and R163 in their purest form: one concept, one figure; an item measures what its name says.

## 4 · And the prompt's own correction mixes the two

The prompt computes

$$\text{condicional} = \frac{5\,223{,}6 + 1\,468}{140} = 47{,}797$$

and **`5 223,6 = 5 521,6 − 298`** subtracts **298 words** from a total of **5 521,6 tokens**, then adds
**1 468 words** to the result. Two unit errors that partly cancel, and they cancel **in the direction
that flatters the composition**.

Verified: `(5 521,6 − 298 + 1 468)/140 = 47,797` reproduces the prompt's figure **exactly**. It is not
a typo; it is the arithmetic.

## 5 · Five readings, one unit each

The calibration comes from the dump itself — **1,7456 tokens per word** over the 840 rows — so a word
count can be carried into tokens without importing a constant:

| reading | `tok` | Δ tokens | `g = 17` | `g = 18` | crosses 70,92? |
| --- | ---: | ---: | ---: | ---: | :---: |
| **uniform**, round 97 | 194,289 | −0,9094 | 69,9970 | 70,2697 | **no** |
| **the prompt's**, mixed units | 47,797 | −0,1995 | 70,7069 | **70,9796** | **yes** |
| **incremental** over the instrument | **54,028** | −0,3081 | 70,5983 | **70,8710** | **no** |
| consistent, by words | 51,546 | −0,2680 | 70,6384 | **70,9111** | **no** |
| consistent, by the three cells | 59,925 | −0,3900 | 70,5163 | **70,7891** | **no** |

**Four of the five say 18 of 22 does not cross.** The one that says it does is the one with two unit
errors. And **the two consistent readings bracket the threshold**: 51,546 misses by **0,0089** and
54,028 misses by **0,0490**.

## 6 · What governs, and why

**The incremental reading governs**: `tok = 54,028`. Its reasons, in order:

1. **It keeps the baseline the formula is built on.** The state `0,380325` *is* `15 / 39,44`; throwing
   away the instrument's 39,44 breaks the item it feeds.
2. **It charges only what the composition adds.** The bank costs what it costs with the best single
   answer; composing 22 tasks adds `1 468 words × 1,7456 − 298 words × 1,7456 = 2 042 tokens`.
3. **It does not extrapolate the cost of composing to tasks where nothing is composed** — the whole of
   R176.

## 7 · What this does to the round

| the prompt's plan | what stands |
| --- | --- |
| 17 of 22 → **70,7069**, short 0,21 | **70,5983**, short **0,3217** |
| 18 of 22 → **70,9796**, crosses by 0,06 | **70,8710**, **short by 0,0490** |
| the threshold is `tok ≤ 51,03` | the threshold is right; the cost is **54,028**, so the margin is **−3,00 tokens**, not +3,23 |
| **the real objective is 19 of 22** | **it is**, and for a bigger reason: `g ≥ 18,18` at 54,028 tokens |

> **The round's headline claim does not survive its own instrument.**
> **`g = 19` is the number, not 18**: with 54,028 tokens, 18 lands at **70,8710** and 19 at
> **71,1437**. Reducing the destroyed hits from **3 to 1** — not to 2 — is what pays.

## 8 · The power of this finding (R73)

P1 declared, **before measuring**, that the conditional cost is `47,80 ± 1,5 tok` and that landing
outside that band means *"the fraction of tasks that pay is not 22/140 and H1 is withdrawn"*.

| reading | inside `[46,30 · 49,30]`? |
| --- | :---: |
| the prompt's, mixed units | **yes** — 47,797 |
| incremental | **no** — 54,028 |
| by words | **no** — 51,546 |
| by cells | **no** — 59,925 |

**P1 is falsified by its own criterion.** And the criterion says what to do: the fraction is not the
problem, the **unit** is, and H1 cannot be settled from the artifacts. **It has to be measured in the
binary** — phase 3, 60 generations, with P5 as the gate.

## 9 · What is *not* being said

- **It is not being said that composing is expensive.** It is being said that **nobody has measured
  how expensive**, because the only figure that exists is a word count wearing a token's name.
- **It is not being said that round 97 lied.** It published its factor with a `factor_de_tokens` label
  and a `_mide_estrategia` that counts words; the defect is in the instrument, and the round published
  the instrument.
- **It is not being said that the route is dead.** `g = 19` crosses under the governing reading. The
  cost of getting there is what phase 2 measures and phase 3 settles.

## 10 · The rule this erratum writes

**R176** (the scope) was the prompt's. This erratum adds the half the prompt did not ask for, and it
goes into the same rule as clause 5:

> **R176.5 · A factor is published with its unit, and the unit of the factor is the unit of the
> quantity it multiplies.** A ratio computed on `len(texto.split())` is a ratio of **words** and cannot
> be multiplied by a mean of **tokens**; if the conversion exists, it is measured and published, and if
> it does not, the cost is not computed.

---

*Errata · round 98 · T13 · 0,3081 points of the cost, and the crossing gone · `g = 19`, not 18.*
