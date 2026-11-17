# Handover · round 102 → round 103

**Round 102 closed at capacity 70,44 · R38 needs 70,92 · missing 0,48 · release is a patch.**
Everything below has an owner, a date and a closing criterion (R25, R26, R174). **Five open items,
under the ceiling of fifteen.**

## The five open items

| # | what | owner | date | closing criterion | if it fails |
| ---: | --- | --- | --- | --- | --- |
| 1 | **Carry the confidence into the contract**: `exp(mean logprob)` from the engine to `CompletionResponse` | **102-BIS** | ronda 102-BIS | two different answers publish different `confianza`; an answer without `logprobs` publishes `None`, never 0,5 | the 3,00 of `capacidad_solo_tejido` stays out of the collectable ceiling and is republished as debt |
| 2 | **Rewire `calibracion` and `robustez_en_dificil`** with a calibration that generalises | round 103 | ronda 103 | the holdout ECE is **≤ 0,15** with its `n` and its interval, on a half that did not fit it | the two stay charged against the retired judge, and the current ECE **0,3928** is republished |
| 3 | **The second machine**: a `uname -a` pasted by the owner from a real machine | **the holder** | ronda 103 | the line makes `nodos_fisicos` count 2 of 3 | the route closes `falsado` with its table; the 3,3333 leaves the collectable ceiling; **not deferred again** (R174) |
| 4 | **The eight red tests of `codebis-101`**, `BIS-01` to `BIS-08` | **102-BIS** | ronda 102-BIS | each one passes and `verify.sh:605` (`cargo test --workspace --locked`) stays green with them merged | they stay on the branch, unmerged, and `tests_retenidos` stays at 16 |
| 5 | **The threshold as a percentile of the note**, in `cableado.rs` | **102-BIS** | ronda 102-BIS | the fire rate with the log-probability is published and the per-cell percentile stops being `mal_calibrado` | `UMBRAL_REVISION = 0.7` keeps firing on 100 % of the smallest cell; the curve is published and does not need re-measuring |

## What round 102 proved, so round 103 does not re-measure it (R14)

1. **The two retired-judge items reproduce under the live judge** (ADR 0261). `calibracion` **0,6483**
   [0,6192, 0,6783] against 0,6701 and `robustez_en_dificil` **0,5441** [0,4712, 0,6098] against
   0,5255, both **`no_separable`**, sum **−0,0032**. Zero generations.
2. **The calibration does not generalise** (ADR 0261). Holdout ECE **0,3928** [0,3451, 0,4393] against
   a sealed maximum of 0,15. **P3 falsified**, and the two items are **not** rewired.
3. **The review fires on 840 of 840 and sends zero requests.** Today **1,000**; with the live judge's
   note **0,756**; with the engine's confidence **0,4655**. Waste **449/840 = 53,45 %**.
4. **The threshold's percentile depends on the cell that answers**: 94,29 in `smollm2-135m`, 60,00 in
   `llama-3.2-3b`, 75,60 over the set. An absolute cannot serve a heterogeneous pool (R200).
5. **`codebis-101` is 3 green / 8 red / 5 without a seam** against its own base and **8 green / 8 red**
   against the crate sources `main` has, proved by `git diff fd8ab28..9e29d42 -- crates/` being empty.

## The three things round 103 must not do

- **Do not re-measure a falsified prediction** without reopening its ADR (R14). P3, P4 and P6 are
  falsified with their tables; the next round inherits the verdicts, not the questions.
- **Do not touch the seal.** `7573cdf2020aabdf84b172b3445fb7e81c80dec60d548bff61092ec1fddd71b7`
  still verifies, and the verdicts live **outside** it in `examples/predicciones-v102-resultado.json`.
- **Do not merge `codebis-101` to see what happens.** Eight tests fail by design and step 11 goes red.

## Budget carried into round 103 (R124, R166)

| concept | value |
| --- | ---: |
| pending at the open | 80 |
| this round's own declaration | 0 |
| spent | **0** |
| returned with a written reason | **80** |
| **pending at the close** | **0** |

**Round 103 opens with zero pending**, which is the first time in several rounds. R124 forbids opening
with more than 500, so any declaration the next round makes is legal.

## The state of the tree at the handover

- Gate: **181 steps** — **181 / 176 / 174 / 169**, the fourth **derived** (`181 − 5 − 7`).
- Rules: **R199–R203** added, each with its `--solo-*` flag and each **demonstrated red** (7 of 7).
- ADRs: **0261, 0262** written this round, each with its mechanism in the title (R169).
- Capacity **70,44**; collectable ceiling **20,56**; software 89,6674; hardware 73,7733.
- Documents: **1063** under `docs/`, census **1075 of 1075** with **0 new in Spanish**.
- Release: **patch** (`4.3.19`), because 70,44 is 0,48 under R38's 70,92 and the threshold does not move.

## The first sentence of prompt 103, generated from the ledger

The sentence is delivered as a literal to paste, in a fenced block, so that no transcription sits
between this document and the prompt that uses it:

```text
el tejido dispara la revisión en todas las respuestas y no envía ninguna, y los dos ítems
que se cobran con un juez retirado resultan ser el mismo número dos veces
```

**Where it comes from**, so it is not taken on trust: `rounds/v102/ledger.json` counts
**45 cerrado · 23 abierto** at the moment this sentence was generated, and the two clauses come from
the phase-2 act (`840 firings, 0 requests`) and from ADR 0261 (`calibracion = 1 − ECE`, so a state of
0,6483 and an error of 0,3928 are the same figure twice). Neither clause is a wish: both are measured
and both are already published.
