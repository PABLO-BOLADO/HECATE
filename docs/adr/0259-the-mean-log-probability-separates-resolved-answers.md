---
id: 0259
title: The mean log-probability separates resolved from unresolved answers, and length anti-predicts them
status: accepted
date: 2026-11-18
round: 101
rules: [R73, R75, R126, R159, R160, R197]
supersedes: null
superseded_by: null
---

# 0259 · The mean log-probability separates resolved from unresolved answers, and length anti-predicts them

## The mechanism, in the title (R169)

**`exp(mean logprob)` over the 840 stored answers orders resolved above unresolved with AUC 0,8021
[0,7683, 0,8361], while the answer's length orders them *backwards* (AUC 0,3822).** The confidence
the contract needs already exists in the dump; the product does not carry it, and that is round
102's work, not this one's.

## Why this was the only lever left, and why it cost nothing

The formula carries two items measured with a **retired judge** — `calibracion` (weight 0,04, margin
**1,3196**) and `robustez_en_dificil` (0,04, margin 1,8980). Their `Procedencia` says
`ronda_de_medicion=72, instrumento="juez de 1 componente (all-MiniLM-L6-v2)"`. Re-scoring the stored
answers with the live judge costs **zero generations**, which is what makes this affordable in a
round whose budget closed at 80 pending.

And the signal was already in the file. `scripts/measure-emergence.py` asks `llama-server` for
`logprobs: true, top_logprobs: 1` and stores `confianza = exp(mean logprob)`. So the measurement is a
read, not a generation:

```text
examples/emergence-raw-v2.json   840 rows · 6 cells × 140 tasks · confianza = exp(mean logprob)
```

## What was measured

| candidate | AUC | 95 % interval | what it means |
| --- | ---: | --- | --- |
| **mean log-probability** | **0,8021** | **[0,7683, 0,8361]** | the confidence carries real information |
| the judge's own note | 1,0000 | [1,0, 1,0] | **tautology**: `resuelta` *is* the note above the threshold, published so the tautology is visible |
| the answer's length | **0,3822** | [0,3312, 0,4311] | **anti-predictive**: longer answers are *less* likely resolved |

Base rate: **205 of 840 resolved = 0,2440**. Bootstrap over rows, 2 000 replicas, seed 101.

**The length row is the important one.** `MockEvaluator` was `0,9076 R²` on length, and the whole
round-62 correction existed because a judge that was really a ruler published a number nobody could
use. An AUC of 0,3822 says the failure mode is not merely absent — it is **reversed**. A confidence
that grows with verbosity would score *below* chance on this bank.

## The risk-coverage curve, which is what a threshold would buy

| coverage | rows kept | minimum confidence | accuracy there | lift over the base rate |
| ---: | ---: | ---: | ---: | ---: |
| 10 % | 84 | 0,9826 | **0,7262** | **2,98×** |
| 20 % | 168 | 0,9440 | 0,5952 | 2,44× |
| 30 % | 252 | 0,8907 | 0,5159 | 2,11× |
| 50 % | 420 | 0,7344 | 0,3976 | 1,63× |
| 70 % | 588 | 0,4932 | 0,3282 | 1,35× |
| 100 % | 840 | 0,0002 | 0,2440 | 1,00× |

The curve is **monotone**, which is what makes the confidence usable: every extra point of coverage
costs accuracy, so a consumer can choose. At 10 % coverage the answer is right **72,6 %** of the time
against a base rate of **24,4 %**.

## P4, and what its verdict is worth

> **P4** · the mean log-probability separates resolved from unresolved with **AUC ≥ 0,65**.

**Confirmed: 0,8021 against a sealed threshold of 0,65, and the lower bound of the interval (0,7683)
is still 0,18 above it.** The falsation criterion — «< 0,65 → `n_probs` is not the confidence the
contract needs and 102 changes mechanism» — did not fire, and it cannot fire from a resampling
artefact either, because the whole interval clears the bar.

## What this ADR does **not** claim, and it matters

1. **It does not say the product uses this confidence.** `llama_cpp.rs:71-79` sends
   `{messages, max_tokens, temperature, stream, seed}` and no `n_probs`. `CONFIANZA_DESCONOCIDA =
   0.5` is what the request path carries today. This measurement says the signal **exists and is
   good**; carrying it is a contract change (`confianza: Option<f32>` in `CompletionResponse`,
   propagated through `PromptResponse`), and that is round 102's, exactly as round 99's ADR 0242 left
   it.
2. **It does not say `calibracion` is paid.** The AUC is a property of the **ordering**; the item
   reads an ECE, which is a property of the **values**. `exp(mean logprob)` is the geometric mean of
   per-token probabilities and it is **not** a calibrated `P(correct)`: 0,94 of confidence does not
   mean 94 % of those answers are right. The risk-coverage table shows the gap — at coverage 20 %
   the mean confidence is around 0,9440 and the observed accuracy is 0,5952. Paying `calibracion`
   requires an isotonic or temperature fit **on this bank** and a holdout, and this round does not
   do it. The 1,3196 stays where it is.
3. **It does not touch round 72's numbers.** They are cited, not rewritten (R123). What is added is
   that their instrument is retired and their replacement is measurable at zero cost.

## The resolution, declared before comparing (R126)

840 rows, 205 positive. The AUC's standard error at this size is small enough that the two decimals
are stable across seeds; the artefact publishes the bootstrap interval so the claim is not a point
estimate dressed as a fact. The base rate of 0,2440 is published beside the AUC because an AUC on a
24 % positive class reads differently from one on a balanced set.

## What would reopen it

A bank where the answers' confidences come from a **different** sampler or a different temperature:
the AUC is a property of the pair (model, decoding settings), and 840 rows from one configuration do
not establish it for another. The artefact says so in `lo_que_esto_no_dice`.
