# Handover · round 101 → round 102

**Round 101 closed at capacity 70,44 · R38 needs 70,92 · missing 0,48 · release is a patch.**
Everything below has an owner, a date and a closing criterion (R25, R26, R174). **Five open items,
under the ceiling of fifteen.**

## The five open items

| # | what | owner | date | closing criterion | if it fails |
| ---: | --- | --- | --- | --- | --- |
| 1 | **Carry the confidence into the contract**: `exp(mean logprob)` from the engine to `CompletionResponse` | round 102 | ronda 102 | two different answers publish different `confianza`, and an answer without `logprobs` publishes `None`, never 0,5 | the 1,3196 of `calibracion` leaves the collectable ceiling and is published as debt |
| 2 | **Re-measure `calibracion`'s ECE** with the live judge and an isotonic fit on the 840 rows | round 102 | ronda 102 | the ECE is published with its fit sample and a holdout; a fit on the same rows it scores is not a measurement | the item stays measured with the retired judge and **R136 keeps failing** |
| 3 | **The second machine**: a `uname -a` pasted by the owner from a real machine | **the holder** | ronda 102 | the line makes `nodos_fisicos` count 2 of 3 | the route closes `falsado` with its table; the 3,3333 leaves the collectable ceiling; **not deferred again** (R174) |
| 4 | **Close D3 and D4 before connecting**: the peer scheme from configuration, and a protocol version | round 102 | ronda 102 | `esquema_de_par()` reads the node's TLS setting, and a node rejects a peer whose version is not its own | the second machine is not connected: two nodes that cannot talk is worse than one |
| 5 | **A rule over an AUC artefact** (T44's gap) | round 102 | ronda 102 | `check-rules.py` demands the interval, the positive rate and the threshold declared before measuring for any artefact publishing an `auc` | a 0,8021 without its interval stays indistinguishable from a number someone liked |

## What round 101 proved, so round 102 does not re-measure it (R14)

1. **The versatility axis is retired by its own control** (ADR 0257). The tissue loses **2 of 2**
   categories — `matematicas` −0,1967 and `razonamiento` −0,1903, both wider than the instrument's own
   resolution — and the shuffled control lands at **−0,1904** against a real **−0,3029**. `R121` retires
   it and the weight is **not** redistributed.
2. **The mean log-probability is the confidence** (ADR 0259). **AUC 0,8021 [0,7683, 0,8361]** over 840
   rows, and length **anti-predicts** at **0,3822**. Zero generations. What is missing is the wire, not
   the signal.
3. **The aggregate saturates at four concurrent requests.** 34,36 → 85,80 → **140,25** → 109,77 tok/s,
   with `p95` going 1 367,75 → **3 496,62** ms between levels 4 and 8. That difference is **2 128,9 ms**
   against a declared resolution of **368,307 ms** — the only one of the three comparisons the round
   asserts.
4. **Two of the four two-node defects are closed** (ADR 0260): replicated-read ids carry a per-process
   salt, and the sidecar's interpreter is resolved at run time per platform. The other two — a hardcoded
   `http://` and a versionless protocol — are why there is still one machine.
5. **A hung sidecar no longer holds a Tokio thread** (ADR 0258): a 30 s deadline, `spawn_blocking`, one
   score instead of three, and a reviewer chosen by declared skill instead of alphabet.

## The two things round 102 must not do

- **Do not re-measure a falsified prediction** without reopening its ADR (R14). P1, P2, P5, P6 and P7
  are falsified with their tables; the next round inherits the verdicts, not the questions.
- **Do not touch the seal.** `f968f3082fbe5ff309a1a974d8f236d9d962a3df8f537cb01b23e597ca8875e5`
  still verifies, and the verdicts live **outside** it in
  `examples/predicciones-v101-resultado.json`, which cites it.

## Budget carried into round 102 (R124, R166)

| concept | value |
| --- | ---: |
| inherited pending at the open | 980 |
| this round's own declaration | 80 |
| spent | **40** |
| returned with a written reason | **940** |
| **pending at the close** | **80** |

R124 forbids opening a round with **more than 500** pending: 80 clears it. The 80 stay because their
question is still open, not because nobody looked.

## The state of the tree at the handover

- Gate: **176 steps** — **176 / 171 / 169 / 164**, the fourth **derived** (`176 − 5 − 7`).
- Rules: **R194–R198** added, each with its `--solo-*` flag and each **demonstrated red** (5 of 5).
- ADRs: **0257, 0258, 0259, 0260** written this round, each with its mechanism in the title (R169).
- Capacity **70,44**; collectable ceiling **22,56 → 20,56**; software ceiling 89,6674; hardware 73,7733.
- Release: **patch** (`4.3.18`), because 70,44 is 0,48 under R38's 70,92 and the threshold does not move.
