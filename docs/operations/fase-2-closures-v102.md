# Round 102 · phase 2 · the review that fires on everything and sends nothing

**Phase range:** T31–T44 · 14 tickets · estimated 14 h · **0 generations** · base `v4.3.18`
(`a17c120`) · this act · `examples/umbral-v102.json` · `docs/operations/propuesta-102bis-v102.md`.

## 1 · The phase in one paragraph

Layer 5 asks another cell to review an answer of low confidence. Measured over the **840** stored
answers with **zero generations**: it fires on **840 of 840** and sends **zero** requests to the peer.
Today's rate is **1,000 by arithmetic**, not by sampling — `revisar_capa5` runs **before** the answer is
scored, so it compares `CONFIANZA_DESCONOCIDA = 0,5` against `UMBRAL_REVISION = 0,7`, which is true for
every answer. Read with the live judge's note it would fire **635 (0,756)**; with the engine's
confidence, **391 (0,4655)**, so the waste is **449 of 840 = 53,45 %**. And the threshold is not one
number badly placed: **the percentile it occupies depends on the cell that answers** — 94,29 in
`smollm2-135m`, 60,00 in `llama-3.2-3b` — which is why an absolute cannot be right for a
heterogeneous pool. **Capacity does not move: 70,44**, and the constant is not touched.

## 2 · The fourteen tickets, one per row (R51, R127)

| ticket | estado | artefacto | what it closes |
| --- | --- | --- | --- |
| **T31** | cerrado | `examples/umbral-v102.json` | the opportunities, counted: **840 of 840** |
| **T32** | cerrado | `examples/umbral-v102.json` | today's rate: **840 = 1,000**, with its arithmetic |
| **T33** | cerrado | `examples/umbral-v102.json` | the rate reading the live judge's note: **635 = 0,756** |
| **T34** | cerrado | `examples/umbral-v102.json` | the rate with the log-probability: **391 = 0,4655** (P5: < 0,60 ✔) |
| **T35** | cerrado | `examples/umbral-v102.json` | the waste: `(840 − 391) / 840 = 0,5345` |
| **T36** | cerrado | `examples/umbral-v102.json` | the curve, threshold by threshold, with coverage, risk and percentile |
| **T37** | cerrado | `examples/umbral-v102.json` | the turning point, with the rule declared **before** the curve |
| **T38** | cerrado | `examples/umbral-v102.json` | what the review does **not** send: **0**, with the ticket that closes it |
| **T39** | cerrado | `examples/umbral-v102.json` | the cost on the wire: bytes per request and the CPU to build them |
| **T40** | cerrado | `examples/umbral-v102.json` | the cost that is **not** measured, with the command that would measure it |
| **T41** | cerrado | `examples/umbral-v102.json` | the five figures, each with its denominator |
| **T42** | cerrado | `scripts/check-rules.py` | the red of R199, demonstrated — see §6 |
| **T43** | cerrado | `docs/operations/propuesta-102bis-v102.md` | the proposal with the four fields of R150/R174 |
| **T44** | cerrado | `docs/operations/propuesta-102bis-v102.md` | the verdict on the **threshold**, with its mechanism named |

**14 cerrado · 0 falsado · 0 propuesta_con_ADR.**

## 3 · The five figures that did not exist in any document of this project

| figure | value | denominator | how it is obtained |
| --- | ---: | ---: | --- |
| opportunities | **840** | 840 | an answer with at least one known peer; the dump is 6 cells × 140 tasks, so every row has five peers **by construction** |
| fire rate today | **1,000** | 840 | `0,5 < 0,7`, read from the source with its file and line |
| fire rate, node's note | **0,756** | 840 | `nota < 0,7` with the **live** `TaskJudge` |
| fire rate, log-probability | **0,4655** | 840 | `confianza < 0,7` with `exp(mean logprob)` |
| waste | **0,5345** | 840 | `(840 − 391) / 840`; **449** reviews the threshold does not justify |

**The minimum detectable difference is one response.** These are counts over 840, not estimates, so the
artefact publishes **391 of 840** and not a rounded percentage (R126, R155).

## 4 · Two divergences with the brief, published instead of corrected

### 4.1 · The 773 uses the retired judge

The brief quotes **773 (0,920)** for the node's own note. That column is `embeddings` — the cosine of
`all-MiniLM-L6-v2`, the judge R84/R96 retired. Measured with the live judge it is **635 (0,756)**.

> The retired instrument was **harsher**: it scored 773 answers below 0,7 where the live one scores
> 635, so reading it fired **138 more reviews**. A threshold justified against that judge was justified
> against the wrong distribution.

Both are published, each with its instrument, and **the live one governs** — a retired instrument does
not come back because its numbers were friendlier (R11).

### 4.2 · The percentile is 75,60 for the set, and 94,29 in one cell

The brief states the threshold is *"above the 92nd percentile of the notes"*. Measured:

| cell | `n` | percentile of 0,7 | class (R200) |
| --- | ---: | ---: | --- |
| `llama-3.2-3b` | 140 | **60,00** | calibrado |
| `qwen2.5-3b` | 140 | 68,57 | calibrado |
| `qwen2.5-0.5b` | 140 | 74,29 | calibrado |
| `qwen2.5-coder-0.5b` | 140 | 76,43 | calibrado |
| `smollm2-360m` | 140 | 80,00 | calibrado |
| **`smollm2-135m`** | 140 | **94,29** | **`mal_calibrado`** |
| **the set** | 840 | **75,60** | calibrado |

**The 92 does not exist as a figure of the whole bank:** it is the neighbourhood of one cell. The
`0,5082` the brief quotes as *"the bank's mean note"* is the mean of **one 140-task arm** of the
quality bank, not of these 840 rows, whose mean is **0,4380**.

**And this makes the round's argument stronger, not weaker.** The threshold is not merely high; it is
**the same absolute number applied to six distributions that are not the same**, so it is
mal-calibrated in one cell and roughly right in another. R200 now demands the percentile and a derived
class precisely because a mean hides this, and the fact that the set average (75,60) looks acceptable
is the best evidence that the average is the wrong place to look.

## 5 · What the review does not send, and what it does not cost

`revisar_capa5` calls `pedir_revision`, and the request it builds reaches no peer: the bus has no send
wired in `ingress` (R83). **840 firings, 0 requests.** The ticket that closes it is `BIS-08`, and its
owner is the 102-BIS, because the fix is `crates/`.

The cost that **is** measurable is local: the bytes of the `PeticionRevision` per answer and the CPU
spent building them, published with its repetitions so the figure is not one sample. The cost that is
**not** measurable here is the peer's, and it is published as **`no medido`** with the literal command
that would measure it — `python scripts/laboratorio-v100.py --dos-procesos --tareas 140`, which yields
**0,341×** over one node and **is not a second node** (R10). `null` is forbidden for a resource that is
present (R194), so the CPU is a number and the peer is a sentence with a command, never a blank.

## 6 · The red of R199, demonstrated

```
ok  R199 sin `tasa_de_disparo`        quitar tasa_de_disparo: EXIT=1
ok  R199 con la tasa mal calculada    declarar 0,123 donde el cociente da 1,0: EXIT=1
```

The rule recalculates the rate from its two integers, so a **hand-written percentage is red even when
it is the right percentage**. And a layer that fires on everything with no contrasting reading is red
too: a 100 % without a second number is an `if` nobody reads.

## 7 · The verdict, on the threshold and not on the layer (R75, R169)

**`efecto_real`, and the mechanism is named: the threshold was compared against a constant that is not
a note.**

`revisar_capa5` runs before the score exists and falls to `CONFIANZA_DESOCONOCIDA = 0,5`, so the
comparison it makes every time is `0,5 < 0,7`: a **constant against a threshold**, not a measurement
against a distribution. That is why the rate is exactly 1,000 and not "very high". Moving the call
after the score is a real effect but a small one (**−67 reviews, 0,0798**), and using the engine's
confidence is the large one (**−449, 0,5345**) — so the layer's problem is not its order, and saying
otherwise would have produced a round that "fixed" 8 % and called it a day.

The rule's own check does not fail, because a threshold that always fires is not a violation of R199;
it is a violation of **R200**, and that is the rule this round writes for it.

## 8 · The proposal to the 102-BIS, with its four fields (R150, R174)

Two changes, both in `crates/`, both with their cost and their failure mode:

| what | `criterio` | `fecha` | `que_pasa_si_falla` | `coste` |
| --- | --- | --- | --- | --- |
| move the review after the score | the rate drops from **1,000** to **0,756** and the waste from 0,5345 to 0,0798 | ronda 102-BIS | the rate stays at 1,000 and R200 keeps publishing `mal_calibrado` for one cell | 1 ticket, `ingress.rs` |
| make the threshold a percentile of the note | the rate with log-probability is **0,4655** and the curve's turning point is published | ronda 102-BIS | a 0,7 absolute keeps firing on 100 % of the smallest cell; the curve is already published and can be read without re-measuring | 1 ticket, `cableado.rs` |

**Neither is applied here.** `UMBRAL_REVISION` lives in `cableado.rs`, which the round's own §11.9
reserves to the 102-BIS; this phase publishes the curve and passes it over.

## 9 · What this phase does not claim

- It does **not** change the threshold. It publishes the percentile and the curve.
- It does **not** move the capacity. **70,44**.
- It does **not** measure the peer's cost, and says which command would.
- It does **not** claim the 92nd percentile. It publishes the per-cell table and the real 75,60.
- It does **not** spend a generation.
